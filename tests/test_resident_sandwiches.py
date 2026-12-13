from __future__ import annotations

import ast
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
import unittest

import pandas as pd

from core import assign2
from core.assign2 import (
    SANDWICH_PREFERENCE_RULE,
    _parse_personal_rules,
    _resident_actionable_sandwich_pairs_from_dates,
    _resident_night_spacing_penalty,
    _resident_requested_sandwich_endpoints_from_dates,
    _resident_sandwich_penalty,
    _resident_sandwich_pairs_from_dates,
    _resident_type_compensation_distance,
    _resident_type_excess_gap,
)


class ResidentSandwichPairsTests(unittest.TestCase):
    def test_cross_month_pair_is_movable_from_current_endpoint(self) -> None:
        july_31 = date(2026, 7, 31)
        august_2 = date(2026, 8, 2)

        result = _resident_sandwich_pairs_from_dates(
            {"פריאנטה": {july_31, august_2}},
            movable_dates={date(2026, 8, day) for day in range(1, 32)},
        )

        self.assertEqual(result, [("פריאנטה", july_31, august_2)])

    def test_previous_month_only_pair_is_not_offered_for_repair(self) -> None:
        result = _resident_sandwich_pairs_from_dates(
            {"פריאנטה": {date(2026, 7, 4), date(2026, 7, 6)}},
            movable_dates={date(2026, 8, day) for day in range(1, 32)},
        )

        self.assertEqual(result, [])

    def test_middle_night_prevents_sandwich(self) -> None:
        result = _resident_sandwich_pairs_from_dates(
            {
                "פריאנטה": {
                    date(2026, 7, 31),
                    date(2026, 8, 1),
                    date(2026, 8, 2),
                }
            },
            movable_dates={date(2026, 8, day) for day in range(1, 32)},
        )

        self.assertEqual(result, [])

    def test_pair_requested_at_both_endpoints_is_not_actionable(self) -> None:
        first = date(2026, 9, 7)
        second = date(2026, 9, 9)
        requests = {
            ("הסר", first): 1,
            ("הסר", second): 1,
        }

        result = _resident_actionable_sandwich_pairs_from_dates(
            {"הסר": {first, second}},
            preferred_night_requests=requests,
        )

        self.assertEqual(result, [])

    def test_both_requested_endpoints_are_protected_from_sandwich_repairs(self) -> None:
        first = date(2026, 9, 7)
        shared = date(2026, 9, 9)
        third = date(2026, 9, 11)
        requests = {
            ("הסר", first): 1,
            ("הסר", shared): 1,
        }

        endpoints = _resident_requested_sandwich_endpoints_from_dates(
            {"הסר": {first, shared, third}},
            requests,
        )

        self.assertEqual(endpoints, {("הסר", first), ("הסר", shared)})

    def test_requesting_only_one_endpoint_does_not_exempt_pair(self) -> None:
        first = date(2026, 9, 7)
        second = date(2026, 9, 9)

        result = _resident_actionable_sandwich_pairs_from_dates(
            {"הסר": {first, second}},
            preferred_night_requests={("הסר", second): 1},
        )

        self.assertEqual(result, [("הסר", first, second)])

    def test_requested_pair_is_allowed_during_assignment(self) -> None:
        first = date(2026, 9, 7)
        second = date(2026, 9, 9)
        requests = {
            ("הסר", first): 1,
            ("הסר", second): 1,
        }
        daily_assignments = {
            first: {"הסר": {"ת.מיון"}},
        }

        self.assertEqual(
            _resident_night_spacing_penalty(
                "הסר",
                second,
                {"הסר": first},
                preferred_night_requests=requests,
            ),
            0,
        )
        self.assertEqual(
            _resident_sandwich_penalty(
                "הסר",
                second,
                daily_assignments,
                preferred_night_requests=requests,
            ),
            0,
        )

    def test_unrequested_pair_keeps_assignment_penalty(self) -> None:
        first = date(2026, 9, 7)
        second = date(2026, 9, 9)
        daily_assignments = {
            first: {"הסר": {"ת.מיון"}},
        }

        self.assertEqual(
            _resident_night_spacing_penalty(
                "הסר",
                second,
                {"הסר": first},
                preferred_night_requests={("הסר", second): 1},
            ),
            100,
        )
        self.assertEqual(
            _resident_sandwich_penalty(
                "הסר",
                second,
                daily_assignments,
                preferred_night_requests={("הסר", second): 1},
            ),
            100,
        )


class ResidentSandwichPreferenceTests(unittest.TestCase):
    def test_opt_in_requires_preference_and_leaves_the_separate_quota_intact(self):
        preference = {"שם": "Resident A", "שיבוץ": SANDWICH_PREFERENCE_RULE, "תנאי": "אם אפשר"}
        quota = {
            "שם": "Resident A", "שיבוץ": "תורנויות לילה", "תנאי": "חובה",
            "מכסה מינימלית בחודש": "5", "מכסה מקסימלית בחודש": "6",
        }
        parsed = _parse_personal_rules(pd.DataFrame([quota, preference]), worker_names={"Resident A"})
        self.assertEqual((parsed[0]["min"], parsed[0]["max"]), (5, 6))
        self.assertEqual(parsed[1]["shift"], SANDWICH_PREFERENCE_RULE)
        self.assertIsNone(parsed[1]["max"])
        with self.assertRaisesRegex(ValueError, "אם אפשר"):
            _parse_personal_rules(pd.DataFrame([dict(preference, תנאי="חובה")]))
        with self.assertRaisesRegex(ValueError, "leave the quotas"):
            _parse_personal_rules(pd.DataFrame([{**preference, "מכסה מקסימלית בחודש": 2}]))

    def test_real_swap_stage_transfers_a_pair_only_when_checks_pass(self):
        # Run just the real swap stage on four slots, never auto_assign.
        tree = ast.parse(Path(assign2.__file__).read_text(encoding="utf-8"))
        engine = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "auto_assign")
        swap = next(node for node in engine.body if isinstance(node, ast.FunctionDef) and node.name == "_try_resident_priority_swap")
        days = [date(2026, 11, n) for n in (2, 4, 6, 11)]
        start = ["Resident A", "Resident B", "Resident B", "Resident A"]
        morning = date(2026, 11, 5)
        for case in ("legal", "hard block", "next-day work", "fixed", "preferred", "worse balance", "opted out"):
            with self.subTest(case=case):
                roster = pd.DataFrame({"Date": [d.isoformat() for d in days], "Shift": "ת.מיון 2", "Assigned": start})
                assignments, dates = defaultdict(dict), defaultdict(set)

                def rebuild():
                    assignments.clear()
                    dates.clear()
                    for day, name in zip(days, roster["Assigned"]):
                        if name:
                            assignments[day][name] = {"ת.מיון 2"}
                            dates[name].add(day)
                    if case == "next-day work":
                        assignments[morning]["Resident A"] = {"מחלקה"}

                def restore(snapshot):
                    roster["Assigned"] = snapshot
                    rebuild()

                def objective():
                    pairs = assign2._resident_sandwich_pairs_from_dates(dates)
                    altered = case == "worse balance" and roster["Assigned"].tolist() != start
                    return assign2.ResidentNightObjective(
                        assign2.ResidentNightMetrics(
                            0, (0, 8, 0, 8), (1, 1, 1, 1), (0, 0),
                            len(pairs) + int(altered), (1, 1), (0, 0, 0, 0, 0, 0),
                        ),
                        (), 0, (0, 0), (0, 0, 0, 0, 1, 0),
                    )

                rebuild()
                namespace = dict(vars(assign2), **{
                    "roster": roster, "daily_assignments": assignments,
                    "resident_night_dates_by_name": dates, "weekend_night_counts": Counter(),
                    "saturday_night_counts": Counter(),
                    "sandwich_preference_workers": set() if case == "opted out" else {"Resident A"},
                    "_resident_night_objective": objective, "_resident_night_pool": lambda: set(start),
                    "_resident_assignment_is_protected": lambda d, s, n: case == "fixed" and d == days[3],
                    "_preferred_night_strength": lambda n, d: int(case == "preferred" and d == days[3]),
                    "_resident_actionable_sandwich_counts": Counter, "_find_resident_sandwiches": lambda **_: [],
                    "_resident_requested_sandwich_endpoints": set, "_preferred_night_removal_order_cost": lambda *_: 0,
                    "_row_date": days.__getitem__, "_assigned_names": lambda idx: assign2._name_list(roster.at[idx, "Assigned"]),
                    "_rebuild_daily_assignments_from_roster": rebuild, "_rebuild_night_state_from_roster": lambda: None,
                    "_rebuild_live_counters_from_roster": lambda: None, "_restore_resident_assignments": restore,
                    "_resident_candidate_hard_legal": lambda idx, name: case != "hard block",
                    "_personal_under_max": lambda *_: True, "_forget_repair_noops": lambda: None,
                })
                exec(compile(ast.Module(body=[swap], type_ignores=[]), assign2.__file__, "exec"), namespace)
                changed = namespace[swap.name]("sandwich_preference")
                self.assertEqual(changed, case == "legal")
                expected = ["Resident A", "Resident A", "Resident B", "Resident B"] if changed else start
                self.assertEqual(roster["Assigned"].tolist(), expected)


class ResidentShiftTypeFairnessTests(unittest.TestCase):
    def test_even_total_requires_equal_shift_types(self) -> None:
        self.assertEqual(_resident_type_excess_gap(6, 3, 3), 0)
        self.assertEqual(_resident_type_excess_gap(6, 4, 2), 2)

    def test_odd_total_allows_exactly_one_extra_shift_type(self) -> None:
        self.assertEqual(_resident_type_excess_gap(7, 3, 4), 0)
        self.assertEqual(_resident_type_excess_gap(7, 5, 2), 2)

    def test_harder_month_prefers_extra_tmion2(self) -> None:
        self.assertEqual(_resident_type_compensation_distance(7, 3, 4, 2), 0)
        self.assertGreater(_resident_type_compensation_distance(7, 4, 3, 2), 0)
        self.assertEqual(_resident_type_compensation_distance(6, 3, 3, 2), 0)

if __name__ == "__main__":
    unittest.main()
