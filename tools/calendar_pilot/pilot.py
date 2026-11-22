"""Isolated, explicitly invoked calendar pilot. Never imports the scheduler.

Reads the final workbook without rewriting it. Imports a private CSV snapshot
into Google Sheets, reads it back, then publishes that snapshot through an
Apps Script web app. Serving the snapshot needs no Google OAuth scopes.
All personal subscription keys and data stay in the ignored .calendar-pilot/.
"""

from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import date, datetime, time, timedelta, timezone
import hashlib
import io
import json
from pathlib import Path
import re
import secrets
from urllib.parse import urlencode, urlsplit
from xml.etree import ElementTree as ET
from zipfile import ZipFile
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
PRIVATE = ROOT / '.calendar-pilot'
STATE_PATH = PRIVATE / 'state.json'
OWNER = 'shamir.neuroshift@gmail.com'
TITLE = 'NeuroShift Calendar TEST 2026-11'
MONTH = '2026-11'
SOURCE = ROOT.parent / 'סידורי עבודה/סידור נובמבר 2026/סידור נובמבר 2026.xlsm'
NS = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
RID = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
COLUMNS = {'D': 'ת.מיון', 'E': 'ת.מיון 2', 'F': 'כונן מיון'}
STROKE_SHIFT = 'כונן שבץ'
SHIFT_HEADERS = {'ת.מיון': 'ת.מיון', 'ת.מיון 1': 'ת.מיון',
                 'ת.מיון 2': 'ת.מיון 2', 'כ.מיון': 'כונן מיון',
                 'כונן מיון': 'כונן מיון', 'כ.שבץ': STROKE_SHIFT,
                 'כונן שבץ': STROKE_SHIFT}
HEADER = ['Date', 'Shift', 'Name', 'SourceCell']
# Verified from the live חגים table on 2026-11-02: the only November entry is
# 09/11 סיגד, סוג=מידע. It does not change working hours. This pilot is locked
# to November; a production exporter must refresh the canonical holiday rules.
NOVEMBER_DAY_TYPES: dict[str, str] = {}
TIMING_POLICY = {'resident_weekday_start': 16, 'resident_friday_eve_start': 13,
                 'resident_next_day_end': 10,
                 'senior_start': 15, 'senior_next_day_end': 8,
                 'saturday_holiday_start': 9, 'saturday_holiday_next_day_end': 8,
                 'timezone': 'Asia/Jerusalem'}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def detect_columns(labels: dict[str, str]) -> dict[str, str]:
    columns = {col: SHIFT_HEADERS[label.strip()] for col, label in labels.items()
               if label.strip() in SHIFT_HEADERS}
    if not set(COLUMNS.values()).issubset(columns.values()):
        raise ValueError('Required duty headers are missing from source row 3')
    if len(set(columns.values())) != len(columns):
        raise ValueError('Duplicate duty headers in source row 3')
    return columns


def extract(path: Path) -> list[dict[str, str]]:
    """Read recognized duty columns by header, never summary/helper columns."""
    records = []
    dates = []
    with ZipFile(path) as z:
        shared = []
        if 'xl/sharedStrings.xml' in z.namelist():
            shared = [''.join(t.text or '' for t in n.findall('.//s:t', NS))
                      for n in ET.fromstring(z.read('xl/sharedStrings.xml'))]
        sheets = ET.fromstring(z.read('xl/workbook.xml')).find('s:sheets', NS)
        sheet = next(x for x in sheets if x.get('name') == 'תורנויות')
        rels = {x.get('Id'): x.get('Target') for x in
                ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
        target = rels[sheet.get(RID)]
        target = target.lstrip('/') if target.startswith('/') else 'xl/' + target

        def value(cell):
            if cell is None:
                return ''
            if cell.find('s:f', NS) is not None:
                raise ValueError(f'Formula in source duty/date cell {cell.get("r")}')
            v = cell.find('s:v', NS)
            raw = v.text if v is not None else ''
            if cell.get('t') == 's':
                return shared[int(raw)]
            if cell.get('t') == 'inlineStr':
                return ''.join(t.text or '' for t in cell.findall('.//s:t', NS))
            return raw

        rows = ET.fromstring(z.read(target)).findall('.//s:sheetData/s:row', NS)
        header = next(row for row in rows if row.get('r') == '3')
        columns = detect_columns({re.sub(r'\d', '', c.get('r')): value(c)
                                  for c in header if c.find('s:f', NS) is None})
        for row in rows:
            cells = {re.sub(r'\d', '', c.get('r')): c for c in row}
            if 'B' not in cells:
                continue
            try:
                day = datetime.strptime(value(cells['B']), '%d/%m/%Y').date()
            except (ValueError, TypeError):
                continue
            if day.strftime('%Y-%m') != MONTH:
                continue
            dates.append(day)
            for col, shift in columns.items():
                name = value(cells.get(col)).strip()
                if not name and shift == STROKE_SHIFT:
                    continue
                if not name or any(c in name for c in '\n\r\t,;/='):
                    raise ValueError(f'Unresolved or ambiguous duty at {col}{row.get("r")}')
                records.append(dict(Date=day.isoformat(), Shift=shift, Name=name,
                                    SourceCell=cells[col].get('r')))
    expected = [date(2026, 11, d) for d in range(1, 31)]
    base_records = [r for r in records if r['Shift'] != STROKE_SHIFT]
    if dates != expected or len(base_records) != 90:
        raise ValueError('Expected 30 November dates and 90 base duties, plus populated stroke duties')
    return records


def csv_text(records: list[dict[str, str]]) -> str:
    output = io.StringIO(newline='')
    writer = csv.DictWriter(output, fieldnames=HEADER, lineterminator='\r\n')
    writer.writeheader()
    writer.writerows(records)
    return output.getvalue()


def escape(text: str) -> str:
    return text.replace('\\', '\\\\').replace('\r\n', '\n').replace('\r', '\n') \
        .replace('\n', '\\n').replace(';', '\\;').replace(',', '\\,')


def fold(line: str) -> str:
    """RFC 5545: at most 75 octets per physical line, preserving UTF-8."""
    result = []
    current = ''
    for char in line:
        if len((current + char).encode('utf-8')) > 75:
            result.append(current)
            current = ' '
        current += char
    result.append(current)
    return '\r\n'.join(result)


def duty_times(day: date, day_types: dict[str, str] | None = None,
               shift: str = 'ת.מיון') -> tuple[datetime, datetime]:
    kind = (NOVEMBER_DAY_TYPES if day_types is None else day_types).get(day.isoformat())
    if shift not in (*COLUMNS.values(), STROKE_SHIFT):
        raise ValueError('Unknown duty type')
    if day.weekday() == 5 or kind == 'holiday':
        hour = TIMING_POLICY['saturday_holiday_start']
        end_hour = TIMING_POLICY['saturday_holiday_next_day_end']
    elif shift in ('כונן מיון', STROKE_SHIFT):
        hour, end_hour = TIMING_POLICY['senior_start'], TIMING_POLICY['senior_next_day_end']
    elif shift in ('ת.מיון', 'ת.מיון 2'):
        hour = TIMING_POLICY['resident_friday_eve_start'] if day.weekday() == 4 or kind == 'eve' else \
            TIMING_POLICY['resident_weekday_start']
        end_hour = TIMING_POLICY['resident_next_day_end']
    else:
        raise ValueError('Unknown duty type')
    zone = ZoneInfo('Asia/Jerusalem')
    return (datetime.combine(day, time(hour), zone),
            datetime.combine(day + timedelta(days=1), time(end_hour), zone))


def calendar(name: str, records: list[dict[str, str]], stamp: str,
             day_types: dict[str, str] | None = None, sequence: int = 1) -> str:
    lines = ['BEGIN:VCALENDAR', 'VERSION:2.0',
             'PRODID:-//NeuroShift//Calendar Pilot//HE', 'CALSCALE:GREGORIAN',
             'METHOD:PUBLISH', 'X-WR-TIMEZONE:Asia/Jerusalem',
             'X-WR-CALNAME:' + escape('NeuroShift TEST - ' + name)]
    for row in records:
        if row['Name'] != name:
            continue
        day = date.fromisoformat(row['Date'])
        uid = hashlib.sha256((row['Date'] + '|' + row['Shift'] + '|' + name)
                             .encode('utf-8')).hexdigest()[:32]
        start, end = duty_times(day, day_types, row['Shift'])
        timing = ['DTSTART:' + start.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ'),
                  'DTEND:' + end.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')]
        lines += ['BEGIN:VEVENT', 'UID:' + uid + '@calendar.neuroshift',
                  'DTSTAMP:' + stamp, 'LAST-MODIFIED:' + stamp, f'SEQUENCE:{sequence}', *timing,
                  'SUMMARY:' + escape('[בדיקה] ' + row['Shift'] + ' - ' + name),
                  'DESCRIPTION:' + escape('לוח בדיקה לפי סידור נובמבר 2026. תאריכי השיבוץ המקוריים.'),
                  'STATUS:CONFIRMED', 'TRANSP:TRANSPARENT', 'END:VEVENT']
    lines.append('END:VCALENDAR')
    return '\r\n'.join(fold(line) for line in lines) + '\r\n'


def save_state(state: dict) -> None:
    PRIVATE.mkdir(exist_ok=True)
    temp = STATE_PATH.with_suffix('.tmp')
    temp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(STATE_PATH)


def load_state() -> dict:
    return json.loads(STATE_PATH.read_text(encoding='utf-8'))


def verify_source(state: dict) -> None:
    current_hash = digest(SOURCE)
    if current_hash != state['source_sha256']:
        if extract(SOURCE) != state['records']:
            raise RuntimeError('Source duty cells changed; review before replacing the pilot snapshot')
        # Excel/Drive can resave unrelated workbook content while the user works.
        # A new file hash is acceptable only after comparing every source duty.
        state['latest_equivalent_source_sha256'] = current_hash


def prepare(*, accept_source_update: bool = False) -> None:
    state = load_state() if STATE_PATH.exists() else {}
    records = extract(SOURCE)
    source_hash = digest(SOURCE)
    records_changed = 'records' in state and records != state['records']
    if records_changed and not accept_source_update:
        raise RuntimeError('Source duties changed; inspect them, then use --accept-source-update')
    if records_changed:
        state.setdefault('source_revisions', []).append({
            'source_sha256': state.get('source_sha256'), 'records': state['records'],
            'replaced_at': datetime.now(timezone.utc).isoformat()})
        state['sheet_roundtrip_verified'] = False
    elif state.get('source_sha256') not in (None, source_hash):
        verify_source(state)
    fingerprint = hashlib.sha256(json.dumps([records, TIMING_POLICY, NOVEMBER_DAY_TYPES],
                                ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()
    changed = state.get('render_fingerprint') != fingerprint
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') if changed else state['published_stamp']
    sequence = state.get('sequence', 1) + int(changed and bool(state.get('deployment_id')))
    names = sorted({r['Name'] for r in records})
    keys = state.get('worker_keys', {})
    for name in names:
        keys.setdefault(name, secrets.token_urlsafe(32))
    state.update(owner=OWNER, source_sha256=source_hash, source_path=str(SOURCE),
                 records=records, worker_keys=keys, published_stamp=stamp,
                 counts=dict(Counter(r['Name'] for r in records)),
                 event_mode='timed', timing_policy=TIMING_POLICY,
                 render_fingerprint=fingerprint, sequence=sequence,
                 holiday_snapshot={'verified': '2026-11-02', 'day_types': NOVEMBER_DAY_TYPES,
                                   'informational': {'2026-11-09': 'סיגד'}})
    save_state(state)
    (PRIVATE / 'duties.csv').write_text(csv_text(records), encoding='utf-8', newline='')
    for name in names:
        (PRIVATE / (name + '.ics')).write_bytes(calendar(name, records, stamp, sequence=sequence).encode('utf-8'))
    print(f'Prepared {len(records)} source duties for {len(names)} workers; source unchanged.')


def session():
    from google.auth.transport.requests import AuthorizedSession, Request
    from google.oauth2.credentials import Credentials
    saved = json.loads((Path.home() / '.clasprc.json').read_text(encoding='utf-8'))
    creds = Credentials.from_authorized_user_info(saved['tokens']['default'])
    creds.refresh(Request())  # Existing authorization only; never rewrite its file.
    client = AuthorizedSession(creds)
    who = checked(client.get('https://www.googleapis.com/drive/v3/about',
                            params={'fields': 'user(emailAddress)'}, timeout=20))
    if who['user']['emailAddress'] != OWNER:
        raise RuntimeError('Refusing to create pilot under a different account')
    return client


def checked(response):
    if not response.ok:
        # Avoid printing access tokens, personal feed URLs, or Google help tokens.
        error = response.json().get('error', {})
        message = error.get('message', '') if isinstance(error, dict) else str(error)
        raise RuntimeError(f'Google HTTP {response.status_code}: {message.split("Help Token:")[0]}')
    return response.json()


def cloud_create() -> None:
    state = load_state()
    verify_source(state)
    client = session()
    if not state.get('sheet_id'):
        boundary = 'neuroshift_' + secrets.token_hex(12)
        metadata = json.dumps({'name': TITLE, 'mimeType': 'application/vnd.google-apps.spreadsheet',
                               'description': 'Isolated calendar pilot; final November duty snapshot only.'})
        body = (f'--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n'
                + metadata + f'\r\n--{boundary}\r\nContent-Type: text/csv; charset=UTF-8\r\n\r\n'
                + csv_text(state['records']) + f'\r\n--{boundary}--\r\n').encode('utf-8')
        created = checked(client.post('https://www.googleapis.com/upload/drive/v3/files',
                          params={'uploadType': 'multipart', 'fields': 'id,name,owners(emailAddress)'},
                          headers={'Content-Type': 'multipart/related; boundary=' + boundary},
                          data=body, timeout=30))
        state['sheet_id'] = created['id']
        save_state(state)
        print('Created private calendar-only Google Sheet:', created['id'])
    meta = checked(client.get('https://www.googleapis.com/drive/v3/files/' + state['sheet_id'],
                   params={'fields': 'id,name,owners(emailAddress),permissions(type,role,emailAddress)'}, timeout=20))
    if [o.get('emailAddress') for o in meta.get('owners', [])] != [OWNER]:
        raise RuntimeError('Unexpected pilot Sheet owner')
    if any(p.get('type') != 'user' or p.get('emailAddress') != OWNER
           for p in meta.get('permissions', [])):
        raise RuntimeError('Pilot Sheet is not owner-only')
    # Publisher reads the private Sheet, rather than bypassing its snapshot.
    response = client.get('https://www.googleapis.com/drive/v3/files/' + state['sheet_id'] + '/export',
                          params={'mimeType': 'text/csv'}, timeout=20)
    if not response.ok:
        checked(response)
    exported = list(csv.DictReader(io.StringIO(response.content.decode('utf-8-sig'))))
    if exported != state['records']:
        raise RuntimeError('Google Sheet readback differs from final workbook duties')
    state['sheet_roundtrip_verified'] = True
    if not state.get('script_id'):
        created = checked(client.post('https://script.googleapis.com/v1/projects',
                          json={'title': TITLE}, timeout=30))
        state['script_id'] = created['scriptId']
        save_state(state)
        print('Created separate Apps Script project:', created['scriptId'])
    state['cloud_created'] = True
    save_state(state)
    print(f'Verified owner-only Sheet and all {len(exported)} source duties after Google readback.')


def sync_sheet() -> None:
    """Replace only the dedicated pilot's raw table, preserving its file ID."""
    state = load_state()
    verify_source(state)
    if not state.get('cloud_created') or not state.get('sheet_id'):
        raise RuntimeError('Create the isolated pilot resources first')
    client = session()
    base = 'https://www.googleapis.com/drive/v3/files/' + state['sheet_id']
    meta = checked(client.get(base, params={'fields': 'name,mimeType,owners(emailAddress),permissions(type,role,emailAddress)'}, timeout=20))
    if (meta.get('name') != TITLE or meta.get('mimeType') != 'application/vnd.google-apps.spreadsheet'
            or [o.get('emailAddress') for o in meta.get('owners', [])] != [OWNER]
            or any(p.get('type') != 'user' or p.get('emailAddress') != OWNER
                   for p in meta.get('permissions', []))):
        raise RuntimeError('Refusing to overwrite a resource other than the private pilot source')
    boundary = 'neuroshift_' + secrets.token_hex(12)
    metadata = json.dumps({'mimeType': 'application/vnd.google-apps.spreadsheet'})
    body = (f'--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n'
            + metadata + f'\r\n--{boundary}\r\nContent-Type: text/csv; charset=UTF-8\r\n\r\n'
            + csv_text(state['records']) + f'\r\n--{boundary}--\r\n').encode('utf-8')
    checked(client.patch('https://www.googleapis.com/upload/drive/v3/files/' + state['sheet_id'],
                         params={'uploadType': 'multipart', 'fields': 'id,mimeType'},
                         headers={'Content-Type': 'multipart/related; boundary=' + boundary},
                         data=body, timeout=30))
    response = client.get(base + '/export', params={'mimeType': 'text/csv'}, timeout=20)
    if not response.ok:
        checked(response)
    actual = list(csv.DictReader(io.StringIO(response.content.decode('utf-8-sig'))))
    if actual != state['records']:
        raise RuntimeError('Updated pilot source readback differs from the workbook')
    state['sheet_roundtrip_verified'] = True
    save_state(state)
    print(f'Updated the same private test Sheet; verified {len(actual)} source duties.')


def publish() -> None:
    state = load_state()
    if not state.get('cloud_created'):
        raise RuntimeError('Create and verify the isolated cloud resources first')
    verify_source(state)
    client = session()
    # Every publish uses a fresh read of the private source snapshot.
    response = client.get('https://www.googleapis.com/drive/v3/files/' + state['sheet_id'] + '/export',
                          params={'mimeType': 'text/csv'}, timeout=20)
    if not response.ok:
        checked(response)
    records = list(csv.DictReader(io.StringIO(response.content.decode('utf-8-sig'))))
    if records != state['records']:
        raise RuntimeError('Pilot Sheet changed; reconcile it with the final workbook before publishing')
    payload = {key: calendar(name, records, state['published_stamp'], sequence=state['sequence'])
               for name, key in state['worker_keys'].items()}
    source = Path(__file__).with_name('Code.js').read_text(encoding='utf-8')
    source += '\nvar CALENDAR_FEEDS = ' + json.dumps(payload, ensure_ascii=False) + ';\n'
    (PRIVATE / 'published-Code.js').write_text(source, encoding='utf-8')
    manifest = {'timeZone': 'Asia/Jerusalem', 'runtimeVersion': 'V8', 'oauthScopes': [],
                'exceptionLogging': 'STACKDRIVER',
                'webapp': {'access': 'ANYONE_ANONYMOUS', 'executeAs': 'USER_DEPLOYING'}}
    base = 'https://script.googleapis.com/v1/projects/' + state['script_id']
    checked(client.put(base + '/content', json={'files': [
        {'name': 'appsscript', 'type': 'JSON', 'source': json.dumps(manifest)},
        {'name': 'Code', 'type': 'SERVER_JS', 'source': source}]}, timeout=30))
    version = checked(client.post(base + '/versions',
                      json={'description': 'Final November TEST snapshot; all duty hours confirmed by user'}, timeout=20))
    state['version'] = version['versionNumber']
    save_state(state)
    config = {'versionNumber': state['version'], 'manifestFileName': 'appsscript',
              'description': 'Private-link calendar compatibility pilot'}
    if state.get('deployment_id'):
        deployed = checked(client.put(base + '/deployments/' + state['deployment_id'],
                           json={'deploymentConfig': config}, timeout=30))
    else:
        deployed = checked(client.post(base + '/deployments', json=config, timeout=30))
    state['deployment_id'] = deployed['deploymentId']
    save_state(state)
    entry = next(e['webApp'] for e in deployed.get('entryPoints', []) if 'webApp' in e)
    if entry['entryPointConfig'] != {'access': 'ANYONE_ANONYMOUS', 'executeAs': 'USER_DEPLOYING'}:
        raise RuntimeError('Unexpected deployment access configuration')
    state['feed_base_url'] = entry['url']
    state['feeds'] = {name: entry['url'] + '?' + urlencode({'key': key})
                      for name, key in state['worker_keys'].items()}
    save_state(state)
    print('Published calendar pilot version', state['version'], '(personal URLs kept in ignored local state).')


def verify() -> None:
    import requests
    state = load_state()
    def one(item):
        name, url = item
        # Anonymous client; no OAuth authorization or browser cookies.
        response = requests.get(url, timeout=35)
        expected = calendar(name, state['records'], state['published_stamp'], sequence=state['sequence']).encode('utf-8')
        mime = response.headers.get('Content-Type', '')
        ok = (response.status_code == 200 and 'text/calendar' in mime.lower()
              and response.content == expected)
        return {'worker': name, 'ok': ok, 'http_status': response.status_code,
                'mime': mime, 'redirect_hosts': [urlsplit(r.url).hostname for r in response.history]
                + [urlsplit(response.url).hostname], 'events': response.content.count(b'BEGIN:VEVENT')}
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(one, state['feeds'].items()))
    for result in results:
        print(json.dumps(result, ensure_ascii=False))
    if not all(r['ok'] for r in results):
        raise RuntimeError('Anonymous feed verification failed; do not call client compatibility verified')
    for suffix in ['', '?' + urlencode({'key': 'invalid-pilot-key'})]:
        response = requests.get(state['feed_base_url'] + suffix, timeout=35)
        if response.status_code != 200 or response.content != b'Calendar unavailable.':
            raise RuntimeError('Missing/invalid key did not fail closed')
    verify_source(state)
    state['anonymous_feed_results'] = results
    state['verified_at'] = datetime.now(timezone.utc).isoformat()
    state.setdefault('calendar_clients', {'Google Calendar': 'not yet tested',
                     'Apple Calendar': 'not tested; no client available',
                     'Outlook': 'not tested; no client available'})
    save_state(state)
    print('Verified all personal feeds, invalid keys and exact source duty match. Workbook was read only.')
    print('Calendar-client refresh timing still requires confirmation; recorded subscription status is preserved.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'cloud-create', 'sync-sheet', 'publish', 'verify'])
    parser.add_argument('--accept-source-update', action='store_true',
                        help='Accept a source-duty change only after reviewing the extracted differences')
    args = parser.parse_args()
    if STATE_PATH.exists() and load_state().get('schema_version', 1) >= 2:
        parser.error('The GUI publisher now manages these calendars. Use NeuroShift > יומנים אישיים to preserve all published months.')
    if args.action == 'prepare':
        prepare(accept_source_update=args.accept_source_update)
    else:
        {'cloud-create': cloud_create, 'sync-sheet': sync_sheet,
         'publish': publish, 'verify': verify}[args.action]()
