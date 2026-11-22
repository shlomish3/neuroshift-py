"""Focused offline tests. No scheduler imports or Google calls."""
import unittest
from unittest.mock import patch
from datetime import date, timedelta, timezone
from pathlib import Path
import sys
import io
from zipfile import ZipFile
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pilot


class PilotTests(unittest.TestCase):
    def test_final_source_has_three_base_duties_and_optional_stroke_per_date(self):
        records = pilot.extract(pilot.SOURCE)
        self.assertEqual(sum(r['Shift'] != pilot.STROKE_SHIFT for r in records), 90)
        by_date = {}
        for row in records:
            by_date.setdefault(row['Date'], []).append(row['Shift'])
        self.assertEqual(len(by_date), 30)
        for shifts in by_date.values():
            self.assertCountEqual([s for s in shifts if s != pilot.STROKE_SHIFT],
                                  pilot.COLUMNS.values())
            self.assertLessEqual(shifts.count(pilot.STROKE_SHIFT), 1)

    def test_personal_feed_uses_only_that_workers_source_duties(self):
        records = pilot.extract(pilot.SOURCE)
        for name in {r['Name'] for r in records}:
            text = pilot.calendar(name, records, '20261102T120000Z')
            self.assertEqual(text.count('BEGIN:VEVENT'), sum(r['Name'] == name for r in records))
            unfolded = text.replace('\r\n ', '')
            for row in records:
                summary = 'SUMMARY:' + pilot.escape('[בדיקה] ' + row['Shift'] + ' - ' + row['Name'])
                self.assertEqual(summary in unfolded, row['Name'] == name)

    def test_utf8_folding_and_crlf(self):
        text = pilot.calendar('רופא עם שם ארוך מאוד' * 6,
                              [], '20261102T120000Z')
        self.assertNotIn('\n', text.replace('\r\n', ''))
        for line in text.split('\r\n'):
            self.assertLessEqual(len(line.encode('utf-8')), 75)
        self.assertIn('X-WR-CALNAME:NeuroShift TEST - ' + 'רופא עם שם ארוך מאוד' * 6,
                      text.replace('\r\n ', ''))

    def test_month_end_and_stable_event_identity(self):
        records = [dict(Date='2026-11-30', Shift='כונן מיון', Name='כהן', SourceCell='F33')]
        first = pilot.calendar('כהן', records, '20261102T120000Z')
        second = pilot.calendar('כהן', records, '20261103T120000Z')
        self.assertIn('DTSTART:20261130T130000Z', first)
        self.assertIn('DTEND:20261201T060000Z', first)
        uid = lambda text: next(line for line in text.split('\r\n') if line.startswith('UID:'))
        self.assertEqual(uid(first), uid(second))
        self.assertIn('TRANSP:TRANSPARENT', first)
        self.assertNotIn('ATTENDEE:', first)

    def test_escaping(self):
        self.assertEqual(pilot.escape('א,ב;ג\\ד\nה'), 'א\\,ב\\;ג\\\\ד\\nה')

    def test_resident_hours_by_weekday_and_holiday(self):
        cases = [('2026-11-01', {}, 16, 10), ('2026-11-05', {}, 16, 10),
                 ('2026-11-06', {}, 13, 10), ('2026-11-07', {}, 9, 8),
                 ('2026-11-09', {}, 16, 10),
                 ('2026-11-09', {'2026-11-09': 'eve'}, 13, 10),
                 ('2026-11-09', {'2026-11-09': 'holiday'}, 9, 8)]
        for iso, types, hour, end_hour in cases:
            with self.subTest(iso=iso, types=types):
                start, end = pilot.duty_times(date.fromisoformat(iso), types)
                self.assertEqual(start.hour, hour)
                self.assertEqual(end.hour, end_hour)
                self.assertEqual(end.date(), start.date() + timedelta(days=1))

    def test_overnight_dst_conversion_preserves_local_times(self):
        start, end = pilot.duty_times(date(2026, 10, 24))
        self.assertEqual(start.hour, 9)
        self.assertEqual(end.hour, 8)
        self.assertEqual(start.utcoffset(), timedelta(hours=3))
        self.assertEqual(end.utcoffset(), timedelta(hours=2))
        self.assertEqual(end.astimezone(timezone.utc) - start.astimezone(timezone.utc),
                         timedelta(hours=24))

    def test_both_resident_types_use_utc_instants(self):
        for shift in ['ת.מיון', 'ת.מיון 2']:
            text = pilot.calendar('שמואל', [dict(Date='2026-11-03', Shift=shift,
                                                 Name='שמואל', SourceCell='D6')],
                                  '20261102T120000Z')
            self.assertIn('DTSTART:20261103T140000Z', text)
            self.assertIn('DTEND:20261104T080000Z', text)
            self.assertNotIn('VALUE=DATE', text)

    def test_both_on_call_types_use_saturday_and_holiday_override(self):
        for shift in ['כונן מיון', pilot.STROKE_SHIFT]:
            for day, types, hour in [(date(2026, 11, 5), {}, 15),
                                      (date(2026, 11, 6), {}, 15),
                                      (date(2026, 11, 7), {}, 9),
                                      (date(2026, 11, 9), {'2026-11-09': 'holiday'}, 9),
                                      (date(2026, 11, 9), {'2026-11-09': 'eve'}, 15)]:
                with self.subTest(shift=shift, day=day, types=types):
                    start, end = pilot.duty_times(day, types, shift=shift)
                    self.assertEqual(start.hour, hour)
                    self.assertEqual(end.hour, 8)
                    self.assertEqual(end.date(), day + timedelta(days=1))

    def test_both_resident_types_end_saturday_duties_at_eight(self):
        for shift in ['ת.מיון', 'ת.מיון 2']:
            text = pilot.calendar('שמואל', [dict(Date='2026-11-14', Shift=shift,
                                                 Name='שמואל', SourceCell='E17')],
                                  '20261102T120000Z')
            self.assertIn('DTSTART:20261114T070000Z', text)
            self.assertIn('DTEND:20261115T060000Z', text)

    def test_headers_can_move_and_helpers_are_not_duties(self):
        result = pilot.detect_columns({'D': 'ת.מיון 1', 'E': 'ת.מיון 2',
                    'G': 'כ.מיון', 'F': 'כ.שבץ', 'H': 'בכירים פנויים'})
        self.assertEqual(result['G'], 'כונן מיון')
        self.assertEqual(result['F'], pilot.STROKE_SHIFT)
        self.assertNotIn('H', result)
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            pilot.detect_columns({'D': 'ת.מיון', 'E': 'ת.מיון 2',
                                  'F': 'כ.מיון', 'G': 'כונן מיון'})

    def test_workbook_without_stroke_header_still_exports_only_base_duties(self):
        buffer = io.BytesIO()
        with ZipFile(pilot.SOURCE) as source, ZipFile(buffer, 'w') as output:
            wb = ET.fromstring(source.read('xl/workbook.xml'))
            rid = next(s.get(pilot.RID) for s in wb.find('s:sheets', pilot.NS)
                       if s.get('name') == 'תורנויות')
            target = next(r.get('Target') for r in ET.fromstring(
                          source.read('xl/_rels/workbook.xml.rels')) if r.get('Id') == rid)
            target = target.lstrip('/') if target.startswith('/') else 'xl/' + target
            root = ET.fromstring(source.read(target))
            header = root.find('.//s:sheetData/s:row[@r="3"]', pilot.NS)
            for cell in list(header):
                if cell.get('r') == 'G3':
                    header.remove(cell)
            for item in source.infolist():
                output.writestr(item, ET.tostring(root) if item.filename == target
                                else source.read(item.filename))
        buffer.seek(0)
        rows = pilot.extract(buffer)
        self.assertEqual(len(rows), 90)
        self.assertNotIn(pilot.STROKE_SHIFT, {r['Shift'] for r in rows})

    def test_revision_changes_sequence_without_changing_uid(self):
        rows = [dict(Date='2026-11-03', Shift='ת.מיון', Name='שמואל', SourceCell='D6')]
        old = pilot.calendar('שמואל', rows, '20261102T120000Z', sequence=1)
        new = pilot.calendar('שמואל', rows, '20261102T121000Z', sequence=2)
        self.assertIn('SEQUENCE:2', new)
        self.assertEqual(next(x for x in old.split('\r\n') if x.startswith('UID:')),
                         next(x for x in new.split('\r\n') if x.startswith('UID:')))

    def test_external_resave_with_same_duties_is_accepted(self):
        state = {'source_sha256': 'before', 'records': [{'Date': '2026-11-03'}]}
        with patch.object(pilot, 'digest', return_value='after'), \
             patch.object(pilot, 'extract', return_value=state['records']):
            pilot.verify_source(state)
        self.assertEqual(state['latest_equivalent_source_sha256'], 'after')

    def test_changed_duties_block_silent_republication(self):
        state = {'source_sha256': 'before', 'records': [{'Date': '2026-11-03'}]}
        with patch.object(pilot, 'digest', return_value='after'), \
             patch.object(pilot, 'extract', return_value=[{'Date': '2026-11-04'}]):
            with self.assertRaisesRegex(RuntimeError, 'Source duty cells changed'):
                pilot.verify_source(state)


if __name__ == '__main__':
    unittest.main()
