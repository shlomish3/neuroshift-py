// The publisher appends an immutable snapshot. No Google scopes or live Sheet
// reads are needed when a calendar client fetches a published personal feed.
function doGet(e) {
  var key = e && e.parameter && e.parameter.key;
  if (typeof key !== 'string' ||
      !Object.prototype.hasOwnProperty.call(CALENDAR_FEEDS, key)) {
    return ContentService.createTextOutput('Calendar unavailable.');
  }
  return ContentService.createTextOutput(CALENDAR_FEEDS[key])
    .setMimeType(ContentService.MimeType.ICAL);
}
