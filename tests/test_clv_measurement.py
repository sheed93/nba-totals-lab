"""Business-rule tests for the independent NEPTUNE CLV layer (T-CLV-01..31)."""
import json
import tempfile
import unittest
from pathlib import Path

from engine.clv_measurement import (
    CLVValidationError, append_once, calculate_metrics, create_entry_record,
    entry_window, late_snapshot_summary, market_id_from_identity, parse_utc,
    select_closing_snapshot, select_entry_snapshot, select_forecast, summarize_metric_coverage,
    tipoff_correction_event, validate_forecast,
)

TIP = "2026-12-30T20:00:00Z"
MARKET = {"provider":"polymarket","market_type":"game_total","period":"full_game","scope":"match","overtime_included":True,"settlement_rules":"standard_total_v1"}
MID = market_id_from_identity(MARKET)
BASE = {"game_id":"g1","market_id":MID,"source":"polymarket"}
def snap(at, **extra):
    return {**BASE,"snapshot_id":at,"captured_at":at,"market_line":224.5,**extra}
def entry(**extra):
    s=snap("2026-12-29T20:00:00Z")
    return create_entry_record(s,record_id="e1",game_id="g1",market_id=MID,source="polymarket",tipoff_at=TIP,created_at="2026-12-29T20:01:00Z",**extra)

class CLVMeasurementTests(unittest.TestCase):
    def test_clv_01_identity_fields_are_required(self):
        with self.assertRaises(CLVValidationError): market_id_from_identity({"provider":"x"})
    def test_clv_02_entry_closing_market_must_match(self):
        self.assertNotEqual(MID,market_id_from_identity({**MARKET,"provider":"other"}))
    def test_clv_03_record_ids_are_unique(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"ledger.jsonl"; row={"record_id":"x","v":1}
            self.assertTrue(append_once(p,row)); self.assertFalse(append_once(p,{**row,"v":2}))
            self.assertEqual(json.loads(p.read_text())["v"],1)
    def test_clv_04_forecast_strictly_pre_tipoff(self):
        with self.assertRaises(CLVValidationError):
            validate_forecast({"record_id":"f","game_id":"g","market_id":MID,"source":"polymarket","forecast_captured_at":TIP,"tipoff_at":TIP})
    def test_clv_05_latest_valid_pre_tipoff_forecast(self):
        rows=[{**BASE,"projected_total":220,"forecast_captured_at":"2026-12-29T10:00:00Z"},{**BASE,"projected_total":221,"forecast_captured_at":"2026-12-29T11:00:00Z"},{**BASE,"projected_total":999,"forecast_captured_at":TIP}]
        self.assertEqual(select_forecast(rows,game_id="g1",market_id=MID,source="polymarket",tipoff_at=TIP)["projected_total"],221)
    def test_clv_06_first_valid_entry_snapshot(self):
        rows=[snap("2026-12-29T22:00:00Z"),snap("2026-12-29T21:00:00Z")]
        self.assertEqual(select_entry_snapshot(rows,game_id="g1",market_id=MID,source="polymarket",tipoff_at=TIP)["captured_at"],"2026-12-29T21:00:00Z")
    def test_clv_07_entry_window_inclusive_bounds(self):
        start,end=entry_window(TIP)
        self.assertEqual((start.isoformat(),end.isoformat()),("2026-12-29T20:00:00+00:00","2026-12-30T19:00:00+00:00"))
        self.assertIsNotNone(select_entry_snapshot([snap("2026-12-29T20:00:00Z")],game_id="g1",market_id=MID,source="polymarket",tipoff_at=TIP))
        self.assertIsNotNone(select_entry_snapshot([snap("2026-12-30T19:00:00Z")],game_id="g1",market_id=MID,source="polymarket",tipoff_at=TIP))
        self.assertIsNone(select_entry_snapshot([snap("2026-12-30T19:01:00Z")],game_id="g1",market_id=MID,source="polymarket",tipoff_at=TIP))
    def test_clv_08_no_entry_without_valid_observation(self):
        self.assertIsNone(create_entry_record(None,record_id="e",game_id="g1",market_id=MID,source="polymarket",tipoff_at=TIP,created_at=TIP))
    def test_clv_09_entry_record_is_not_mutated_by_late_snapshots(self):
        e=entry(); before=dict(e); late=snap("2026-12-29T21:00:00Z",received_at="2026-12-29T21:05:00Z")
        late_snapshot_summary(e,[late]); self.assertEqual(e,before)
    def test_clv_10_late_snapshots_are_counted_not_applied(self):
        e=entry(); late=snap("2026-12-29T21:00:00Z",received_at="2026-12-29T21:05:00Z")
        self.assertEqual(late_snapshot_summary(e,[late])["late_snapshot_count"],1)
    def test_clv_11_latency_fields_are_exposed(self):
        result=late_snapshot_summary(entry(),[])
        self.assertIn("entry_is_partial",result); self.assertIn("late_snapshot_count",result); self.assertIn("late_snapshot_detected_at",result)
    def test_clv_12_closing_is_latest_strictly_pre_tipoff(self):
        rows=[snap("2026-12-30T19:30:00Z"),snap(TIP),snap("2026-12-30T20:01:00Z")]
        self.assertEqual(select_closing_snapshot(rows,game_id="g1",market_id=MID,source="polymarket",tipoff_at=TIP)["captured_at"],"2026-12-30T19:30:00Z")
    def test_clv_13_post_tipoff_closing_rejected(self):
        self.assertIsNone(select_closing_snapshot([snap(TIP)],game_id="g1",market_id=MID,source="polymarket",tipoff_at=TIP))
    def test_clv_14_raw_line_movement_formula(self):
        self.assertEqual(calculate_metrics(entry_line=220,closing_line=222,side=None)["line_movement_raw"],2)
    def test_clv_15_favorable_clv_orientation(self):
        self.assertEqual(calculate_metrics(entry_line=220,closing_line=222,side="over")["clv_favorable"],-2)
        self.assertEqual(calculate_metrics(entry_line=220,closing_line=222,side="under")["clv_favorable"],2)
    def test_clv_16_missing_line_keeps_metrics_null(self):
        m=calculate_metrics(entry_line=None,closing_line=222,side="over")
        self.assertIsNone(m["line_movement_raw"]); self.assertIsNone(m["clv_favorable"])
    def test_clv_17_edge_and_accuracy_are_separate(self):
        m=calculate_metrics(entry_line=220,closing_line=222,side="over",projected_total=225,actual_total=230)
        self.assertEqual(m["edge_initial"],5); self.assertEqual(m["accuracy"],-5)
    def test_clv_18_market_metrics_independent_of_projection(self):
        a=calculate_metrics(entry_line=220,closing_line=222,side="under",projected_total=225)
        b=calculate_metrics(entry_line=220,closing_line=222,side="under",projected_total=210)
        self.assertEqual(a["line_movement_raw"],b["line_movement_raw"]); self.assertEqual(a["clv_favorable"],b["clv_favorable"])
    def test_clv_19_calculation_is_idempotent(self):
        args=dict(entry_line=220,closing_line=222,side="under",projected_total=225,actual_total=230)
        self.assertEqual(calculate_metrics(**args),calculate_metrics(**args))
    def test_clv_20_duplicate_append_is_noop(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"ledger.jsonl"
            first={
                "record_type":"entry_record","record_id":"entry-a",
                "game_id":"g1","market_id":MID,
                "entry_captured_at":"2026-12-29T20:00:00Z",
            }
            logical_duplicate={
                **first,"record_id":"entry-b",
                "entry_captured_at":"2026-12-29T20:05:00Z",
            }
            different_market={**first,"record_id":"entry-c","market_id":"another-market"}
            different_game={**first,"record_id":"entry-d","game_id":"g2"}
            self.assertTrue(append_once(p,first))
            # New record_id and a different snapshot time cannot bypass logical uniqueness.
            self.assertFalse(append_once(p,logical_duplicate))
            self.assertTrue(append_once(p,different_market))
            self.assertTrue(append_once(p,different_game))
            self.assertEqual(len(p.read_text().splitlines()),3)
    def test_clv_21_historical_update_is_not_supported(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"ledger.jsonl"; append_once(p,{"record_id":"r","v":1})
            self.assertFalse(append_once(p,{"record_id":"r","v":2}))
            self.assertEqual(json.loads(p.read_text())["v"],1)
    def test_clv_22_excel_is_not_a_ledger_dependency(self):
        import engine.clv_measurement as module
        self.assertFalse(hasattr(module,"load_workbook"))
    def test_clv_23_market_mismatch_has_no_cross_market_comparison(self):
        rows=[snap("2026-12-30T19:30:00Z")]
        self.assertIsNone(select_closing_snapshot(rows,game_id="g1",market_id="other_market",source="polymarket",tipoff_at=TIP))
    def test_clv_24_provider_is_part_of_market_identity(self):
        other=market_id_from_identity({**MARKET,"provider":"bookmaker_x"})
        self.assertNotEqual(MID,other)
    def test_clv_25_tipoff_correction_after_entry_is_historized(self):
        e=tipoff_correction_event(game_id="g1",old_tipoff_at=TIP,new_tipoff_at="2026-12-30T21:00:00Z",corrected_at="2026-12-30T18:00:00Z",entry_exists=True)
        self.assertEqual(e["policy"],"preserve_entry_and_context")
    def test_clv_26_all_missing_metrics_remain_null(self):
        m=calculate_metrics(entry_line=None,closing_line=None,side=None,projected_total=None,actual_total=None)
        self.assertTrue(all(v is None for v in m.values()))
    def test_clv_27_odds_without_line_do_not_create_clv(self):
        m=calculate_metrics(entry_line=None,closing_line=222,side="over")
        self.assertIsNone(m["clv_favorable"])
        row=snap("2026-12-29T21:00:00Z",market_line=None,over_odds=1.91)
        selected=select_entry_snapshot([row],game_id="g1",market_id=MID,source="polymarket",tipoff_at=TIP)
        self.assertIsNotNone(selected)
        probability_only={**BASE,"captured_at":"2026-12-29T21:00:00Z","market_line":None,"over_probability":0.54}
        self.assertIsNotNone(select_entry_snapshot([probability_only],game_id="g1",market_id=MID,source="polymarket",tipoff_at=TIP))
    def test_clv_28_tipoff_correction_before_entry_uses_latest_official_value(self):
        e=tipoff_correction_event(game_id="g1",old_tipoff_at=TIP,new_tipoff_at="2026-12-30T21:00:00Z",corrected_at="2026-12-30T18:00:00Z",entry_exists=False)
        self.assertEqual(e["policy"],"use_latest_official_value_for_future_entry")
    def test_clv_29_tipoff_correction_after_entry_keeps_entry_context(self):
        original=entry(); before=original["tipoff_at"]
        tipoff_correction_event(game_id="g1",old_tipoff_at=TIP,new_tipoff_at="2026-12-30T21:00:00Z",corrected_at="2026-12-30T18:00:00Z",entry_exists=True)
        self.assertEqual(original["tipoff_at"],before)
    def test_clv_30_distinct_providers_cannot_cross_compare(self):
        other=market_id_from_identity({**MARKET,"provider":"bookmaker_x"})
        self.assertIsNone(select_closing_snapshot([snap("2026-12-30T19:30:00Z")],game_id="g1",market_id=other,source="bookmaker_x",tipoff_at=TIP))

    def test_clv_32_raw_movement_and_favorable_clv_have_separate_counts(self):
        rows=[
            {"entry_line":220,"closing_line":222,"side":"over"},
            {"entry_line":221,"closing_line":220,"side":None},
            {"entry_line":None,"closing_line":222,"side":"under"},
        ]
        counts=summarize_metric_coverage(rows)
        self.assertEqual(counts["line_movement_raw_count"],2)
        self.assertEqual(counts["clv_favorable_count"],1)


    def test_clv_35_odds_only_entry_is_flagged_partial(self):
        snapshot = snap("2026-12-29T21:00:00Z", market_line=None, over_odds=1.91)
        created = create_entry_record(
            snapshot, record_id="e-partial", game_id="g1", market_id=MID,
            source="polymarket", tipoff_at=TIP,
            created_at="2026-12-29T21:01:00Z",
            entry_source="live_feed",
        )
        self.assertIsNone(created["entry_line"])
        self.assertTrue(created["entry_is_partial"])

    def test_clv_34_blank_and_non_finite_values_do_not_inflate_coverage(self):
        rows=[
            {"entry_line":"","closing_line":220,"side":"over","projected_total":225,"actual_total":230},
            {"entry_line":221,"closing_line":float("nan"),"side":"under","projected_total":225,"actual_total":230},
            {"entry_line":220,"closing_line":222,"side":None,"projected_total":225,"actual_total":230},
        ]
        counts=summarize_metric_coverage(rows)
        self.assertEqual(counts["line_movement_raw_count"],1)
        self.assertEqual(counts["clv_favorable_count"],0)
        self.assertEqual(counts["edge_initial_count"],2)
        self.assertEqual(counts["accuracy_count"],3)

    def test_clv_33_accuracy_without_market_is_still_counted(self):
        rows=[{"entry_line":None,"closing_line":None,"side":None,"projected_total":225,"actual_total":230}]
        counts=summarize_metric_coverage(rows)
        self.assertEqual(counts["accuracy_count"],1)
        self.assertEqual(counts["line_movement_raw_count"],0)
        self.assertEqual(counts["clv_favorable_count"],0)

    def test_clv_31_utc_storage_is_independent_of_local_rendering(self):
        utc=parse_utc("2026-12-30T20:00:00Z")
        local=parse_utc("2026-12-30T21:00:00+01:00")
        self.assertEqual(utc,local)
        self.assertEqual(iso_utc_for_test(utc),"2026-12-30T20:00:00Z")


def iso_utc_for_test(value):
    return value.isoformat().replace("+00:00","Z")


if __name__ == "__main__":
    unittest.main()
