import unittest
from unittest.mock import patch
import engine.quant_pipeline as pipeline


class PolymarketPaginationTests(unittest.TestCase):
    def test_fetches_all_pages_and_deduplicates_provider_ids(self):
        pages={0:[{"id":str(i)} for i in range(100)],100:[{"id":str(i)} for i in range(99,150)]}
        seen=[]
        def fake(url,timeout=18):
            offset=int(url.rsplit("offset=",1)[1]); seen.append(offset); return pages[offset]
        with patch.object(pipeline,"get_json",side_effect=fake):
            result=pipeline.fetch_polymarket_markets(page_size=100,max_pages=5)
        self.assertEqual(seen,[0,100]); self.assertEqual(len(result),150)
        self.assertEqual(len({x["id"] for x in result}),150)

    def test_stops_after_short_final_page(self):
        seen=[]
        def fake(url,timeout=18):
            seen.append(url); return [{"id":"one"}]
        with patch.object(pipeline,"get_json",side_effect=fake):
            result=pipeline.fetch_polymarket_markets(page_size=100,max_pages=4)
        self.assertEqual(len(result),1); self.assertEqual(len(seen),1)

    def test_invalid_page_fails_closed(self):
        with patch.object(pipeline,"get_json",return_value={"markets":None}):
            with self.assertRaises(RuntimeError): pipeline.fetch_polymarket_markets()


if __name__=="__main__": unittest.main()
