from __future__ import annotations

import unittest
from datetime import date

import pandas as pd

from core.availability_simple_parser import (
    _parse_blob_dates,
    _parse_preferred_blob_dates,
    preferred_night_dates_from_simple,
    unavail_from_simple,
)


class LegacyRequestDateParsingTests(unittest.TestCase):
    def test_weekday_labels_do_not_change_unavailability_dates(self) -> None:
        text = "02/08/2026 יום א', 04/08/2026 יום ג'"

        self.assertEqual(
            _parse_blob_dates(text, default_year=2026),
            [date(2026, 8, 2), date(2026, 8, 4)],
        )

    def test_important_marker_applies_only_to_its_preceding_date(self) -> None:
        text = (
            "02/08/2026 יום א', "
            "03/08/2026 יום ב' (חשוב), "
            "04/08/2026 יום ג'"
        )

        self.assertEqual(
            _parse_preferred_blob_dates(text, default_year=2026),
            [
                (date(2026, 8, 2), 1),
                (date(2026, 8, 3), 2),
                (date(2026, 8, 4), 1),
            ],
        )

    def test_hodaya_shir_email_resolves_to_roster_name(self) -> None:
        requests = pd.DataFrame(
            [
                {
                    "חותמת זמן": "10/09/2026",
                    "כתובת אימייל": "hodayashir.hs@gmail.com",
                    "שם": 'ד"ר הודיה שיר',
                    "לילות בהם אינכם יכולים לעשות תורנות/כוננות": "01/10/2026 יום ה'",
                    "בחירת ימי חופש - כולל ימי שישי": "",
                    "תאריכים מועדפים": "14/10/2026 יום ד'",
                }
            ]
        )

        unavailable = unavail_from_simple(requests, target_month="2026-10")
        preferred = preferred_night_dates_from_simple(
            requests,
            target_month="2026-10",
        )

        self.assertEqual(
            unavailable[("שיר", "2026-10-01")],
            [("לא זמין לתורנות", "טופס זמינות")],
        )
        self.assertEqual(preferred[("שיר", date(2026, 10, 14))], 1)
        self.assertFalse(any(name == 'ד"ר הודיה שיר' for name, _ in unavailable))


if __name__ == "__main__":
    unittest.main()
