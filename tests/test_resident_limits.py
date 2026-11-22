from __future__ import annotations

import ast
from collections import Counter
from datetime import date
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import pandas as pd
from openpyxl import Workbook

import core.assign2 as assign
from core.export.excel import (
    _build_sheet_toranut,
    _build_toranut_explanation_sheet,
    _resident_night_candidate_reason,
    _unmet_preferred_request_rows,
)
from core.resident_limits import (
    RESIDENT_NIGHT_CAP_RULE_SHIFT,
    assert_resident_night_caps,
    combined_resident_night_caps,
    combined_resident_night_limits,
    resident_night_cap_reason,
    resident_night_minimums_preserved,
    resident_night_minimum_shortfalls,
)


def rule(name="שיר", maximum=4, **fields):
    return {
        "שם": name, "שיבוץ": RESIDENT_NIGHT_CAP_RULE_SHIFT, "איוש": "משמרת",
        "מכסה מקסימלית בחודש": maximum, "מכסה מינימלית בחודש": 0,
        "תנאי": "חובה", "יום": "", **fields,
    }


class CombinedCapConfigurationTests(unittest.TestCase):
    def parse(self, rows):
        return combined_resident_night_caps(
            pd.DataFrame(rows), defaults={"חדיג'ה": 5}, worker_names={"שיר", "חדיג'ה"},
        )

    def test_sheet_caps_override_defaults_and_do_not_change_individual_shift_rules(self):
        self.assertEqual(self.parse([rule(), rule("חדיג'ה", 3)]), {"חדיג'ה": 3, "שיר": 4})
        self.assertEqual(self.parse([rule(**{"שיבוץ": "ת.מיון"})]), {"חדיג'ה": 5})
        self.assertEqual(self.parse([]), {"חדיג'ה": 5})
        self.assertEqual(self.parse([rule("חדיג'ה", 6)]), {"חדיג'ה": 6})

    def test_zero_and_integral_spreadsheet_numbers_are_valid(self):
        self.assertEqual(self.parse([rule(maximum="0")])["שיר"], 0)
        self.assertEqual(self.parse([rule(maximum="4.0")])["שיר"], 4)
        self.assertEqual(self.parse([rule(), rule()])["שיר"], 4)

    def test_minimum_accepts_blank_and_every_numeric_zero_format(self):
        for value in (None, "", 0, 0.0, "0", "0.0", "0.00", "00", "0e0", "-0.00", "\u200e0.00\u200f"):
            with self.subTest(value=value):
                self.assertEqual(self.parse([rule(**{"מכסה מינימלית בחודש": value})])["שיר"], 4)
        for value in (-1, "0.01", "zero", "NaN", "Infinity"):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "מכסה מינימלית"):
                self.parse([rule(**{"מכסה מינימלית בחודש": value})])

    def test_invalid_caps_and_ambiguous_rows_fail_before_scheduling(self):
        for value in ("", -1, 2.5, "four", "NaN", "Infinity"):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "row 2"):
                self.parse([rule(maximum=value)])
        for fields in ({"יום": "שני"}, {"איוש": "נלווה"}, {"מכסה מינימלית בחודש": 5}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.parse([rule(**fields)])
        with self.assertRaisesRegex(ValueError, "עובדים"):
            self.parse([rule(name='ד"ר הודיה שיר')])
        with self.assertRaisesRegex(ValueError, "conflicting"):
            self.parse([rule(maximum=4), rule(maximum=3)])

    def test_both_resident_shifts_share_one_hard_cap_but_other_shifts_do_not(self):
        caps = self.parse([rule()])
        for shift in ("ת.מיון", "ת.מיון 2"):
            self.assertTrue(assign._resident_night_monthly_cap_allows("שיר", shift, 3, caps=caps))
            self.assertFalse(assign._resident_night_monthly_cap_allows("שיר", shift, 4, caps=caps))
        for shift in ("כונן מיון", "מיון", "מחקר"):
            self.assertTrue(assign._resident_night_monthly_cap_allows("שיר", shift, 4, caps=caps))
        self.assertTrue(assign._resident_night_monthly_cap_allows("Other", "ת.מיון", 20, caps=caps))

    def test_equal_minimum_and_maximum_define_an_exact_monthly_count(self):
        for minimum, maximum in ((5, 5), (3, 5), (0, 0)):
            limits = combined_resident_night_limits(
                pd.DataFrame([rule(maximum=maximum, **{"מכסה מינימלית בחודש": minimum})]),
                defaults={}, worker_names={"שיר"},
            )
            self.assertEqual(limits.minimums, {"שיר": minimum})
            self.assertEqual(limits.maximums, {"שיר": maximum})
        with self.assertRaisesRegex(ValueError, "conflicting"):
            self.parse([rule(**{"מכסה מינימלית בחודש": 2}), rule(**{"מכסה מינימלית בחודש": 3})])


class GenerationCapGateTests(unittest.TestCase):
    """Exercise the real nested gates on tiny state; never call auto_assign."""

    @classmethod
    def setUpClass(cls):
        cls.tree = ast.parse(Path(assign.__file__).read_text(encoding="utf-8-sig"))
        cls.engine = next(node for node in cls.tree.body if isinstance(node, ast.FunctionDef) and node.name == "auto_assign")

    def state(self, count=4, maximum=4):
        namespace = dict(vars(assign))
        namespace.update({
            "resident_night_monthly_caps": {"שיר": maximum},
            "month_counts": Counter({"שיר": count}),
            "worker_names_set": {"שיר", "Other"},
            "daily_assignments": {}, "blocked_next_day": {},
            "allowed_consecutive_resident_nights": set(),
            "eligibility_reason": Mock(return_value=None),
            "_blocked_by_tomorrow_fixed_resident_night": Mock(return_value=False),
            "_last_night_before": Mock(return_value={}),
            "_resident_night_spacing_penalty_for": Mock(return_value=0),
            "_matching_personal_rules": Mock(return_value=[]),
            "_is_senior_name": Mock(return_value=False),
        })
        return namespace

    def load_gate(self, name, namespace):
        fn = next(node for node in self.engine.body if isinstance(node, ast.FunctionDef) and node.name == name)
        module = ast.Module(body=[ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0), fn], type_ignores=[])
        exec(compile(ast.fix_missing_locations(module), assign.__file__, "exec"), namespace)
        return namespace[name]

    def test_initial_fill_and_refill_shared_eligibility_gate_uses_sheet_cap(self):
        for count, expected in ((3, ["שיר", "Other"]), (4, ["Other"])):
            state = self.state(count=count)
            state["_get_eligible_workers"] = Mock(return_value=["שיר", "Other"])
            gate = self.load_gate("get_eligible_workers", state)
            self.assertEqual(gate(shift_type="ת.מיון 2", shift_date=date(2026, 11, 10)), expected)

    def test_preferred_seeding_and_repair_gates_cannot_exceed_cap(self):
        for count, allowed in ((3, True), (4, False)):
            state = self.state(count=count)
            repair = self.load_gate("_can_worker_take_shift", state)
            preferred = self.load_gate("_preferred_seed_candidate_block", state)
            personal = self.load_gate("_personal_under_max", state)
            day = date(2026, 11, 10)
            self.assertEqual(repair("שיר", "ת.מיון 2", day), allowed)
            self.assertEqual(personal("שיר", "ת.מיון", day), allowed)
            self.assertEqual(preferred("שיר", day, "ת.מיון"), None if allowed else "resident-monthly-cap")

    def test_fixed_assignments_stop_at_combined_cap_and_zero_blocks_all(self):
        # Extract only the fixed-name pruning loop, including its real cap gate.
        loop = next(
            node for node in ast.walk(self.engine)
            if isinstance(node, ast.For) and isinstance(node.target, ast.Name)
            and node.target.id == "doc" and ast.unparse(node.iter) == "fx_names"
        )
        for maximum in (0, 2):
            state = self.state(maximum=maximum)
            state.update({
                "fx_names": ["שיר"], "last_night": {},
                "fixed_clinic_dates_by_name": set(), "fixed": {},
                "fixed_resident_night_counts": Counter(),
            })
            kept = []
            for index, shift in enumerate(("ת.מיון", "ת.מיון 2", "ת.מיון")):
                day = date(2026, 11, 2 + index * 3)
                state.update({"row": pd.Series({"Date": day.isoformat(), "Shift": shift}), "key": (day, shift), "pruned": []})
                exec(compile(ast.fix_missing_locations(ast.Module(body=[loop], type_ignores=[])), assign.__file__, "exec"), state)
                kept.extend(state["pruned"])
            self.assertEqual(len(kept), maximum)
            self.assertEqual(state["fixed_resident_night_counts"]["שיר"], maximum)

    def test_zero_cap_does_not_enable_a_worker_even_with_a_preferred_date(self):
        state = self.state(count=0, maximum=0)
        self.assertFalse(self.load_gate("_can_worker_take_shift", state)("שיר", "ת.מיון", date(2026, 11, 10)))


class CombinedMinimumTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        GenerationCapGateTests.setUpClass()
        cls.gates = GenerationCapGateTests()

    def test_minimum_count_is_shared_and_does_not_include_previous_month_history(self):
        namespace = self.gates.state(count=2)
        namespace["daily_assignments"] = {date(2026, 10, 31): {"שיר": {"ת.מיון"}}}
        count = self.gates.load_gate("_personal_rule_current_count", namespace)
        self.assertEqual(count({"name": "שיר", "shift": RESIDENT_NIGHT_CAP_RULE_SHIFT}), 2)
        self.assertEqual(assign._personal_rule_assignment_count(
            {"name": "שיר", "shift": RESIDENT_NIGHT_CAP_RULE_SHIFT},
            {date(2026, 11, 2): {"שיר": {"ת.מיון"}}, date(2026, 11, 6): {"שיר": {"ת.מיון 2"}}},
        ), 2)

    def placement_state(self, donor_minimum=0, fixed=False, hard_legal=True):
        namespace = self.gates.state(count=0, maximum=2)
        namespace["roster"] = pd.DataFrame([
            {"Date": "2026-11-02", "Shift": "ת.מיון", "Assigned": "Other", "Needed": 1, "SoftCap": 1},
            {"Date": "2026-11-06", "Shift": "ת.מיון 2", "Assigned": "Other", "Needed": 1, "SoftCap": 1},
        ])
        namespace.update({
            "resident_night_monthly_minimums": {"שיר": 2, "Other": donor_minimum},
            "fixed_assignment_keys": {(date(2026, 11, 2), "ת.מיון", "Other")} if fixed else set(),
            "mandatory_personal_assignment_keys": set(), "extra_day_off": set(),
            "_rebuild_daily_assignments_from_roster": Mock(),
            "_rebuild_night_state_from_roster": Mock(),
            "get_eligible_workers": Mock(return_value=["שיר"]),
            "_resident_candidate_hard_legal": Mock(return_value=hard_legal),
        })
        def rebuild():
            namespace["month_counts"].clear()
            for cell in namespace["roster"]["Assigned"]:
                namespace["month_counts"].update(assign._name_list(cell))
        namespace["_rebuild_live_counters_from_roster"] = rebuild
        namespace["_personal_under_max"] = lambda name, shift, day: namespace["month_counts"][name] < 2
        rebuild()
        namespace["_personal_rule_current_count"] = lambda item: namespace["month_counts"][item["name"]]
        namespace["_mark_personal_rule_missing"] = Mock()
        namespace["personal_rules"] = [{"name": "שיר", "shift": RESIDENT_NIGHT_CAP_RULE_SHIFT, "staffing": "משמרת", "condition": "חובה", "min": 2, "max": 2}]
        self.gates.load_gate("_to_int", namespace)
        self.gates.load_gate("_personal_rule_rows", namespace)
        self.gates.load_gate("_try_place_personal_shift_rule", namespace)
        return namespace

    def test_existing_personal_rule_placement_reaches_exact_shared_count(self):
        state = self.placement_state()
        apply_rules = self.gates.load_gate("_apply_mandatory_personal_rules", state)
        self.assertEqual(apply_rules(combined_only=True), 2)
        self.assertEqual(state["month_counts"]["שיר"], 2)
        self.assertEqual(state["mandatory_personal_assignment_keys"], set())
        self.assertEqual(set(state["roster"]["Assigned"]), {"שיר"})

    def test_minimum_placement_respects_other_minimums_fixed_assignments_and_safety(self):
        for fields, expected in (({"donor_minimum": 1}, 1), ({"fixed": True}, 1), ({"hard_legal": False}, 0)):
            with self.subTest(fields=fields):
                state = self.placement_state(**fields)
                apply_rules = self.gates.load_gate("_apply_mandatory_personal_rules", state)
                self.assertEqual(apply_rules(combined_only=True), expected)
                self.assertEqual(state["month_counts"]["שיר"], expected)
                state["_mark_personal_rule_missing"].assert_not_called()
                shortfalls = resident_night_minimum_shortfalls(state["month_counts"], state["resident_night_monthly_minimums"])
                self.assertEqual(shortfalls[0]["name"], "שיר")
                self.assertEqual(shortfalls[0]["missing"], 2 - expected)

    def test_balancing_guard_restores_assignments_when_a_fulfilled_minimum_would_be_lost(self):
        for stage, expected in (("total", 0), ("after-duty-cleanup", 1)):
            state = self.placement_state(donor_minimum=2)
            state.update({
                "_fulfilled_resident_preferred_nights": Mock(return_value=set()),
                "_resident_personal_balance_snapshot": Mock(return_value={}),
                "_forget_repair_noops": Mock(),
                "preferred_night_loss_stage": {}, "preferred_night_loss_detail": {},
                "preferred_night_events": {}, "preferred_night_seed_blocks": {},
            })
            def restore(snapshot):
                state["roster"]["Assigned"] = snapshot
                state["_rebuild_live_counters_from_roster"]()
            state["_restore_resident_assignments"] = restore
            def change():
                state["roster"].at[0, "Assigned"] = "שיר"
                return 1
            guard = self.gates.load_gate("_run_tracking_preferred_night_losses", state)
            self.assertEqual(guard(change, expected_stage=stage), expected)
            self.assertEqual(state["roster"].at[0, "Assigned"], "Other" if stage == "total" else "שיר")

    def test_minimum_protection_allows_surplus_transfers_and_unchanged_total_swaps(self):
        self.assertTrue(resident_night_minimums_preserved({"A": 6}, {"A": 5}, {"A": 5}))
        self.assertTrue(resident_night_minimums_preserved({"A": 5}, {"A": 5}, {"A": 5}))
        self.assertFalse(resident_night_minimums_preserved({"A": 5}, {"A": 4}, {"A": 5}))
        self.assertFalse(resident_night_minimums_preserved({"A": 3}, {"A": 2}, {"A": 5}))


class CapAuditAndInvariantTests(unittest.TestCase):
    def test_unfulfilled_minimum_is_reported_without_creating_assignments_or_a_fourth_audit_section(self):
        roster = pd.DataFrame([
            {"Date": "2026-11-02", "Shift": "ת.מיון", "Assigned": "Other"},
        ])
        roster.attrs["resident_night_minimum_shortfalls"] = [{
            "name": "דלל", "minimum": 5, "assigned": 0, "missing": 5,
            "reason": "אין כשירות לתורנויות מתמחים לפי עובדים",
        }]
        ws = Workbook().active
        with patch("core.export.excel.eligibility_reason", return_value="capability"):
            _build_toranut_explanation_sheet(ws, roster, 2026, 11)
        monthly = [row for row in ws.iter_rows(values_only=True) if row[0] == "חודשי"]
        self.assertEqual(len(monthly), 1)
        self.assertIn("דלל: 0/5", monthly[0])
        self.assertIn("אין כשירות", monthly[0][5])
        self.assertEqual(roster.iloc[0]["Assigned"], "Other")
        self.assertEqual(ws.max_column, 6)
        titles = [row[0] for row in ws.iter_rows(values_only=True) if row[0] in {"הסבר שיבוצים בפועל", "תורנויות חסרות", "בקשות מועדפות שלא שובצו"}]
        self.assertEqual(len(titles), 3)

    def test_audit_counts_both_types_in_current_month_only(self):
        assignments = {
            ("2026-10-31", "שיר"): {"ת.מיון"},
            ("2026-11-02", "שיר"): {"ת.מיון"},
            ("2026-11-06", "שיר"): {"ת.מיון 2"},
            ("2026-11-10", "שיר"): {"מחקר"},
        }
        day = date(2026, 11, 20)
        self.assertIsNone(resident_night_cap_reason("שיר", day, "ת.מיון", assignments, {"שיר": 3}))
        with patch("core.export.excel.eligibility_reason", return_value=None):
            self.assertEqual(_resident_night_candidate_reason("שיר", day, "ת.מיון", assignments, monthly_caps={"שיר": 2}), "resident-monthly-cap")
        self.assertIsNone(resident_night_cap_reason("שיר", date(2026, 11, 6), "ת.מיון 2", assignments, {"שיר": 2}, evaluating_current_assignment=True))

    def test_final_invariant_rejects_late_overflow_and_ignores_previous_month(self):
        rows = [("2026-10-31", "ת.מיון", "שיר"), ("2026-11-02", "ת.מיון", "שיר"), ("2026-11-06", "ת.מיון 2", "שיר")]
        assert_resident_night_caps(rows, "2026-11", {"שיר": 2})
        with self.assertRaisesRegex(RuntimeError, "2 > 1"):
            assert_resident_night_caps(rows, "2026-11", {"שיר": 1})

    def test_exported_availability_and_unmet_request_reason_include_cap(self):
        roster = pd.DataFrame([
            {"Date": "2026-11-02", "Shift": "ת.מיון", "Assigned": "שיר"},
            {"Date": "2026-11-06", "Shift": "ת.מיון 2", "Assigned": "שיר"},
        ])
        roster.attrs["resident_night_monthly_caps"] = {"שיר": 2}
        ws = Workbook().active
        with patch("core.export.excel.eligibility_reason", return_value=None):
            _build_sheet_toranut(ws, 2026, 11, roster)
        self.assertIn("שיר", ws["R23"].value)
        with (
            patch("core.export.excel.preferred_night_dates_from_simple", return_value={("שיר", date(2026, 11, 20)): 1}),
            patch("core.export.excel.can_do", return_value={("שיר", "ת.מיון 2"): True}),
            patch("core.export.excel.eligibility_reason", return_value=None),
        ):
            rows = _unmet_preferred_request_rows(roster, 2026, 11, pd.DataFrame([{"dummy": 1}]))
        self.assertEqual(rows[0]["reason_code"], "hard_rule")
        self.assertIn("מכסת תורנויות חודשית", rows[0]["reason"])


if __name__ == "__main__":
    unittest.main()
