from __future__ import annotations

from datetime import date
import unittest
from unittest.mock import patch

import pandas as pd
from openpyxl import Workbook

from core.availability_simple_parser import (
    preferred_night_dates_from_simple,
    submitted_names_from_simple,
    unavail_from_simple,
)
from core.elig_utils import is_senior
from core.export.excel import (
    TORANUT_RESIDENTS,
    TORANUT_SENIORS,
    _build_month_summary_table,
    _build_sheet_ovdim,
    _build_sheet_toranut,
    _build_toranut_summary_table,
)


class WorkerIdentityAndRoleTests(unittest.TestCase):
    def test_glinskaya_is_senior_with_all_night_capabilities_disabled(self) -> None:
        capability = {
            ("גלינסקיה", shift): False
            for shift in ("ת.מיון", "ת.מיון 2", "כונן מיון", "בכיר מיון")
        }
        self.assertTrue(is_senior("גלינסקיה", capability))
        self.assertFalse(any(capability.values()))
        self.assertFalse(is_senior("דלל", {}))
        self.assertTrue(is_senior("Other Senior", {("Other Senior", "כונן מיון"): True}))

    def test_new_role_and_worker_keep_summary_names_colors_and_formulas_aligned(self) -> None:
        self.assertIn("גלינסקיה", TORANUT_SENIORS)
        self.assertNotIn("גלינסקיה", TORANUT_RESIDENTS)
        self.assertEqual(TORANUT_RESIDENTS[-2:], ["שיר", "דלל"])

        duty_ws = Workbook().active
        _build_toranut_summary_table(duty_ws, first_day_row=4, last_day_row=33)
        month_ws = Workbook().active
        _build_month_summary_table(month_ws, month="2026-11", refs_by_metric={}, friday_ref_groups=[])

        for ws, column, start_row in ((duty_ws, 9, 5), (month_ws, 10, 4)):
            rows = {
                ws.cell(row, column).value: row
                for row in range(start_row, ws.max_row + 1)
                if ws.cell(row, column).value is not None
            }
            self.assertEqual(ws.cell(rows["גלינסקיה"], column).fill.fgColor.rgb[-6:], "CDEBF7")
            self.assertEqual(ws.cell(rows["דלל"], column).fill.fgColor.rgb[-6:], "C6EFCE")
            self.assertEqual(rows["דלל"], rows["שיר"] + 1)
            self.assertEqual(len(rows), len(TORANUT_SENIORS) + len(TORANUT_RESIDENTS))
        duty_dalal_row = next(row for row in range(5, duty_ws.max_row + 1) if duty_ws.cell(row, 9).value == "דלל")
        self.assertEqual(
            duty_ws.cell(duty_dalal_row, 17).value,
            f"=J{duty_dalal_row}+K{duty_dalal_row}+L{duty_dalal_row}",
        )

        workers_ws = Workbook().active
        _build_sheet_ovdim(workers_ws)
        names = [workers_ws.cell(row, 1).value for row in range(1, workers_ws.max_row + 1)]
        self.assertEqual(names[names.index("שיר") + 1], "דלל")

    def test_promoted_senior_remains_blocked_from_on_call_and_resident_pool(self) -> None:
        ws = Workbook().active
        roster = pd.DataFrame(columns=["Date", "Shift", "Assigned"])

        def reason(name: str, _date: str, _shift: str) -> str | None:
            return "capability" if name in {"גלינסקיה", "דלל"} else None

        with patch("core.export.excel.eligibility_reason", side_effect=reason):
            _build_sheet_toranut(ws, 2026, 11, roster)
        self.assertIn("$I$5:$I$13", ws["G4"].value.text)
        self.assertIn("$I$14:$I$25", ws["H4"].value.text)
        blocked = set(ws["R4"].value.split(", "))
        self.assertTrue({"גלינסקיה", "דלל"} <= blocked)

    def test_dalal_full_form_identity_preserves_blocks_preferences_and_submission(self) -> None:
        frame = pd.DataFrame([{
            "חותמת זמן": "2026-10-14",
            "כתובת אימייל": "  ALONDALAL@gmail.com ",
            "שם": 'ד"ר אלון דלל',
            "לילות בהם אינכם יכולים לעשות תורנות/כוננות": "01/11/2026",
            "בחירת ימי חופש - כולל ימי שישי": "02/11/2026",
            "תאריכים מועדפים": "04/11/2026 (חשוב)",
        }])
        blocked = unavail_from_simple(frame, target_month="2026-11")
        self.assertEqual(set(blocked), {("דלל", "2026-11-01"), ("דלל", "2026-11-02")})
        self.assertEqual(
            preferred_night_dates_from_simple(frame, target_month="2026-11"),
            {("דלל", date(2026, 11, 4)): 2},
        )
        self.assertEqual(submitted_names_from_simple(frame), {"דלל"})


if __name__ == "__main__":
    unittest.main()
