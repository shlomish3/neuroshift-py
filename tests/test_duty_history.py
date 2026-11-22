from __future__ import annotations

import unittest
from datetime import date

import pandas as pd

from core.assign2 import (
    ATTENDING_SHIFT,
    GLINSKAYA_NAME,
    KONEN_MION_SHIFT,
    SHIMON_NAME,
    YOEATZIM_SHIFT,
    _friday_morning_cadence_allows,
    _load_balancing_history,
    _resident_total_fairness_objective,
)


def history_rows(*rows):
    return pd.DataFrame(rows, columns=["Date", "Name", "Shift"])


class DutyHistoryTests(unittest.TestCase):
    def test_two_calendar_months_affect_compensation_across_year_boundary(self):
        history = history_rows(
            ("2026-10-31", "A", "ת.מיון"),
            ("2026-11-06", "A", "ת.מיון"),
            ("2026-11-08", "A", "ת.מיון 2"),
            ("2026-11-07", "Senior", KONEN_MION_SHIFT),
            ("2026-12-04", "A", "ת.מיון"),
            ("2026-12-04", "A", "ת.מיון"),  # Repeated import of the same duty.
            ("2026-12-05", "B", "ת.מיון 2"),
            ("2026-12-05", "Senior", KONEN_MION_SHIFT),
            ("2027-01-01", "B", "ת.מיון"),
        )
        counts = _load_balancing_history(history, pd.DataFrame(), date(2027, 1, 1))
        self.assertEqual(counts.resident_nights, {"A": 3, "B": 1})
        self.assertEqual(counts.resident_weekends, {"A": 2, "B": 1})
        self.assertEqual(counts.senior_weekends, {"Senior": 2})
        self.assertIn(date(2026, 11, 6), counts.resident_night_dates["A"])

        def objective(current):
            rolling = {name: total + counts.resident_nights[name] for name, total in current.items()}
            return _resident_total_fairness_objective(current, rolling, {"A", "B"})

        self.assertLess(objective({"A": 6, "B": 7}), objective({"A": 7, "B": 6}))
        self.assertLess(objective({"A": 6, "B": 7}), objective({"A": 5, "B": 8}))

    def test_summary_fallback_is_used_for_each_month_independently(self):
        history = history_rows(("2026-12-04", "A", "ת.מיון"))
        summary = pd.DataFrame([
            {"Month": "2026-11", "Name": "A", "ResidentNights": 6, "WeekendShifts": 2},
            {"Month": "2026-12", "Name": "A", "ResidentNights": 9, "WeekendShifts": 4},
            {"Month": "2026-11", "Name": SHIMON_NAME, "FridayShifts": 1},
        ]).fillna(0)
        counts = _load_balancing_history(history, summary, date(2027, 1, 1))
        self.assertEqual(counts.resident_nights["A"], 7)
        self.assertEqual(counts.resident_weekends["A"], 3)
        self.assertFalse(counts.shimon_worked_friday)

    def test_cadence_reads_only_last_month_and_only_friday_morning_roles(self):
        history = history_rows(
            ("2026-11-06", GLINSKAYA_NAME, ATTENDING_SHIFT),
            ("2026-12-04", GLINSKAYA_NAME, KONEN_MION_SHIFT),
            ("2026-12-06", GLINSKAYA_NAME, YOEATZIM_SHIFT),
            ("2026-12-04", SHIMON_NAME, KONEN_MION_SHIFT),
        )
        before = _load_balancing_history(history, pd.DataFrame(), date(2027, 1, 1))
        self.assertEqual(before.friday_morning_targets, {GLINSKAYA_NAME: 1})
        self.assertTrue(before.shimon_worked_friday)

        history.loc[len(history)] = [pd.Timestamp("2026-12-11"), GLINSKAYA_NAME, YOEATZIM_SHIFT]
        after = _load_balancing_history(history, pd.DataFrame(), date(2027, 1, 1))
        self.assertEqual(after.friday_morning_targets, {GLINSKAYA_NAME: 0})

    def test_cap_counts_distinct_dates_and_does_not_limit_other_shifts(self):
        friday, next_friday = date(2027, 1, 1), date(2027, 1, 8)
        assignments = {friday: {GLINSKAYA_NAME: {ATTENDING_SHIFT, YOEATZIM_SHIFT}}}
        due = {GLINSKAYA_NAME: 1}
        off = {GLINSKAYA_NAME: 0}

        self.assertTrue(_friday_morning_cadence_allows(GLINSKAYA_NAME, ATTENDING_SHIFT, friday, due, {}))
        self.assertTrue(_friday_morning_cadence_allows(GLINSKAYA_NAME, "EEG", friday, due, assignments))
        self.assertFalse(_friday_morning_cadence_allows(GLINSKAYA_NAME, ATTENDING_SHIFT, next_friday, due, assignments))
        self.assertFalse(_friday_morning_cadence_allows(GLINSKAYA_NAME, ATTENDING_SHIFT, friday, off, {}))
        self.assertTrue(_friday_morning_cadence_allows(GLINSKAYA_NAME, KONEN_MION_SHIFT, friday, off, {}))
        self.assertTrue(_friday_morning_cadence_allows(GLINSKAYA_NAME, ATTENDING_SHIFT, date(2027, 1, 3), off, {}))
        self.assertTrue(_friday_morning_cadence_allows(SHIMON_NAME, ATTENDING_SHIFT, friday, off, {}))


if __name__ == "__main__":
    unittest.main()
