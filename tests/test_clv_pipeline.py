import json,tempfile,unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from engine.clv_pipeline import capture_clv_observations
def fixture(t,line=220.5,proj=224):
 return {"id":"espn-1","date":t,"marketMatched":True,"market_id":"poly-1","marketName":"Team A vs Team B Total","marketUrl":"https://polymarket.com/event/team-a-team-b-total","marketLine":line,"marketOutcomes":["Over","Under"],"marketOutcomePrices":["0.54","0.46"],"model":{"available":True,"projected_total":proj,"model_version":"venus-baseline","over_probability_normal_pct":56,"under_probability_normal_pct":44}}
class CLVPipelineTests(unittest.TestCase):
 def test_entry_forecast_snapshot(self):
  with tempfile.TemporaryDirectory() as tmp:
   now=datetime(2026,12,30,14,tzinfo=timezone.utc); r=capture_clv_observations([fixture("2026-12-31T00:00:00Z")],now,Path(tmp))
   self.assertEqual((r["snapshots_appended"],r["forecasts_appended"],r["entries_appended"]),(1,1,1))
   report=json.loads((Path(tmp)/"clv_report.json").read_text())
   self.assertEqual(report["rows"][0]["projected_total"],224)
   self.assertEqual(report["rows"][0]["edge_initial"],3.5)
 def test_entry_immutable_on_retry(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp); now=datetime(2026,12,30,14,tzinfo=timezone.utc)
   capture_clv_observations([fixture("2026-12-31T00:00:00Z",220.5)],now,p)
   r=capture_clv_observations([fixture("2026-12-31T00:00:00Z",222.5)],now+timedelta(minutes=15),p)
   entries=[json.loads(x) for x in (p/"clv_ledger.jsonl").read_text().splitlines() if json.loads(x)["record_type"]=="entry_record"]
   self.assertEqual(len(entries),1); self.assertEqual(entries[0]["entry_line"],220.5); self.assertEqual(r["entries_appended"],0)
 def test_last_pre_tipoff_snapshot_is_closing(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp); tip=datetime(2026,12,31,tzinfo=timezone.utc)
   capture_clv_observations([fixture(tip.isoformat())],tip-timedelta(hours=3),p)
   capture_clv_observations([fixture(tip.isoformat(),222.5)],tip-timedelta(minutes=30),p)
   r=capture_clv_observations([fixture(tip.isoformat(),224.5)],tip+timedelta(minutes=5),p)
   report=json.loads((p/"clv_report.json").read_text())
   self.assertEqual(r["closings_appended"],1); self.assertEqual(report["line_movement_observations"],1); self.assertEqual(report["rows"][0]["closing_line"],222.5)
 def test_market_expiry_still_records_closing_from_prior_snapshots(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp); tip=datetime(2026,12,31,tzinfo=timezone.utc)
   capture_clv_observations([fixture(tip.isoformat())],tip-timedelta(hours=3),p)
   capture_clv_observations([fixture(tip.isoformat(),222.5)],tip-timedelta(minutes=20),p)
   expired=fixture(tip.isoformat(),224.5); expired["marketMatched"]=False; expired["market_id"]=None
   r=capture_clv_observations([expired],tip+timedelta(minutes=3),p)
   report=json.loads((p/"clv_report.json").read_text())
   self.assertEqual(r["closings_appended"],1); self.assertEqual(report["rows"][0]["closing_line"],222.5)
 def test_distinct_provider_markets_get_distinct_clv_identities(self):
  with tempfile.TemporaryDirectory() as tmp:
   now=datetime(2026,12,30,14,tzinfo=timezone.utc)
   games=[fixture("2026-12-31T00:00:00Z"),{**fixture("2026-12-31T00:00:00Z"),"id":"espn-2","market_id":"poly-2"}]
   capture_clv_observations(games,now,Path(tmp))
   rows=[json.loads(x) for x in (Path(tmp)/"clv_market_snapshots.jsonl").read_text().splitlines()]
   self.assertEqual(len({x["market_id"] for x in rows}),2)

 def test_unmatched_market_is_ignored(self):
  with tempfile.TemporaryDirectory() as tmp:
   g=fixture("2026-12-31T00:00:00Z"); g["marketMatched"]=False
   r=capture_clv_observations([g],datetime(2026,12,30,14,tzinfo=timezone.utc),Path(tmp))
   self.assertEqual(r["matched_markets_seen"],0); self.assertEqual(r["ledger_entries"],0)
if __name__=="__main__": unittest.main()
