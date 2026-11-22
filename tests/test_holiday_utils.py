from __future__ import annotations

import unittest
from datetime import date
from unittest.mock import patch

import pandas as pd

from core.holiday_utils import (
    effective_weekday_letter,
    holiday_eve_names_from_tables,
    holiday_names_from_tables,
    holiday_no_eve_dates_from_tables,
    is_holiday_eve_date,
)
from core.history_importer import summarize_history
from core.export.excel import _holiday_label
from core import roster as roster_module


class HolidayClassificationTests(unittest.TestCase):
    def _tables(self, rows: list[dict[str, str]]) -> dict[str, pd.DataFrame]:
        return {"holidays": pd.DataFrame(rows)}

    def test_named_eve_is_not_full_holiday_even_if_type_was_entered_as_rest(self) -> None:
        tables = self._tables([
            {"תאריך": "20/09/2026", "חג": "ערב יום כיפור", "סוג": "חופש"},
            {"תאריך": "21/09/2026", "חג": "יום כיפור", "סוג": "חופש"},
        ])

        holidays = holiday_names_from_tables(tables)
        eves = holiday_eve_names_from_tables(tables)

        self.assertNotIn(date(2026, 9, 20), holidays)
        self.assertEqual(holidays[date(2026, 9, 21)], "יום כיפור")
        self.assertEqual(eves[date(2026, 9, 20)], "ערב יום כיפור")
        self.assertEqual(
            effective_weekday_letter(date(2026, 9, 19), holidays, eves),
            "ש",
        )
        self.assertEqual(
            effective_weekday_letter(date(2026, 9, 20), holidays, eves),
            "ו",
        )

    def test_information_row_named_eve_is_explicitly_recognized(self) -> None:
        tables = self._tables([
            {"תאריך": "20/09/2026", "חג": "ערב יום כיפור", "סוג": "מידע"},
            {"תאריך": "21/09/2026", "חג": "יום כיפור", "סוג": "חופש"},
        ])

        self.assertEqual(
            holiday_eve_names_from_tables(tables),
            {date(2026, 9, 20): "ערב יום כיפור"},
        )

    def test_rest_without_eve_keeps_previous_day_regular(self) -> None:
        tables = self._tables([
            {
                "תאריך": "27/10/2026",
                "חג": "יום הבחירות",
                "סוג": "חופש ללא ערב חג",
            },
        ])

        holidays = holiday_names_from_tables(tables)
        eves = holiday_eve_names_from_tables(tables)
        no_eve_dates = holiday_no_eve_dates_from_tables(tables)

        self.assertEqual(holidays, {date(2026, 10, 27): "יום הבחירות"})
        self.assertEqual(eves, {})
        self.assertEqual(no_eve_dates, {date(2026, 10, 27)})
        self.assertEqual(
            effective_weekday_letter(
                date(2026, 10, 26),
                holidays,
                eves,
                no_eve_dates,
            ),
            "ב",
        )
        self.assertEqual(
            effective_weekday_letter(
                date(2026, 10, 27),
                holidays,
                eves,
                no_eve_dates,
            ),
            "ש",
        )
        self.assertFalse(
            is_holiday_eve_date(
                date(2026, 10, 26),
                holidays,
                eves,
                no_eve_dates,
            )
        )
        self.assertEqual(
            _holiday_label(
                date(2026, 10, 26),
                holidays,
                eves,
                holiday_no_eve_dates=no_eve_dates,
            ),
            "",
        )

    def test_regular_rest_still_infers_a_friday_equivalent_eve(self) -> None:
        tables = self._tables([
            {"תאריך": "27/10/2026", "חג": "חג לדוגמה", "סוג": "חופש"},
        ])

        holidays = holiday_names_from_tables(tables)
        eves = holiday_eve_names_from_tables(tables)
        no_eve_dates = holiday_no_eve_dates_from_tables(tables)

        self.assertEqual(no_eve_dates, set())
        self.assertEqual(
            effective_weekday_letter(
                date(2026, 10, 26),
                holidays,
                eves,
                no_eve_dates,
            ),
            "ו",
        )

    def test_no_eve_rest_is_not_counted_as_holiday_eve_history(self) -> None:
        history = pd.DataFrame([
            {"Date": "2026-10-26", "Name": "Resident A", "Shift": "ת.מיון"},
        ])
        summary = summarize_history(
            history,
            "2026-10",
            {date(2026, 10, 27): "יום הבחירות"},
            {date(2026, 10, 27)},
        )

        self.assertEqual(int(summary.iloc[0]["HolidayEveShifts"]), 0)

    def test_roster_uses_monday_requirements_before_no_eve_rest(self) -> None:
        required = pd.DataFrame(
            {"ב": [2], "ג": [3], "ד": [4], "ה": [5], "ו": [6], "ש": [7], "א": [1]},
            index=["מיון"],
        )
        with patch.multiple(
            roster_module,
            _tables={},
            NEEDED_DF=required,
            SHIFT_TYPES=["מיון"],
            POST_DATES=set(),
            HOLIDAY_NAMES={date(2026, 10, 27): "יום הבחירות"},
            HOLIDAY_EVE_NAMES={},
            HOLIDAY_NO_EVE_DATES={date(2026, 10, 27)},
        ):
            roster = roster_module.template_for_month("2026-10")

        monday = roster[
            (roster["Date"] == "2026-10-26") & (roster["Shift"] == "מיון")
        ].iloc[0]
        election_day = roster[
            (roster["Date"] == "2026-10-27") & (roster["Shift"] == "מיון")
        ].iloc[0]

        self.assertEqual(int(monday["Needed"]), 2)
        self.assertEqual(int(election_day["Needed"]), 7)


if __name__ == "__main__":
    unittest.main()
