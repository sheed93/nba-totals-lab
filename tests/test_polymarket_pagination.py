import unittest
from unittest.mock import patch
import engine.quant_pipeline as pipeline


class PolymarketKeysetTests(unittest.TestCase):
    def test_uses_next_cursor_and_deduplicates_ids(self):
        calls=[]
        def fake(url,timeout=18):
            calls.append(url)
            if len(calls)==1:
                return {"markets":[{"id":"1"},{"id":"2"}],"next_cursor":"cursor+/="}
            return {"markets":[{"id":"2"},{"id":"3"}]}
        with patch.object(pipeline,"get_json",side_effect=fake):
            rows=pipeline.fetch_polymarket_markets(page_size=2,max_pages=4)
        self.assertEqual([x["id"] for x in rows],["1","2","3"])
        self.assertIn("after_cursor=cursor%2B%2F%3D",calls[1])
        self.assertIn("/markets/keyset?",calls[0])
        self.assertIn("tag_id=745",calls[0])
        self.assertIn("sports_market_types=totals",calls[0])
        self.assertIn("closed=false",calls[0])
        self.assertNotIn("active=true",calls[0])

    def test_stops_when_provider_omits_next_cursor(self):
        with patch.object(pipeline,"get_json",return_value={"markets":[{"id":"1"}],"next_cursor":"LTE="}) as get:
            rows=pipeline.fetch_polymarket_markets()
        self.assertEqual(len(rows),1)
        get.assert_called_once()

    def test_malformed_response_fails_closed(self):
        with patch.object(pipeline,"get_json",return_value=[{"id":"1"}]):
            with self.assertRaises(RuntimeError):
                pipeline.fetch_polymarket_markets()

    def test_page_cap_with_remaining_cursor_fails_closed(self):
        responses=[{"markets":[{"id":"1"}],"next_cursor":"cursor-1"},
                   {"markets":[{"id":"2"}],"next_cursor":"cursor-2"}]
        with patch.object(pipeline,"get_json",side_effect=responses):
            with self.assertRaisesRegex(RuntimeError,"incomplete"):
                pipeline.fetch_polymarket_markets(page_size=1,max_pages=2)

    def test_lte_cursor_is_terminal(self):
        with patch.object(pipeline,"get_json",return_value={"markets":[{"id":"1"}],"next_cursor":"LTE="}) as get:
            rows=pipeline.fetch_polymarket_markets()
        self.assertEqual(len(rows),1)
        get.assert_called_once()

    def test_repeated_cursor_fails_closed(self):
        response={"markets":[{"id":"1"}],"next_cursor":"same"}
        with patch.object(pipeline,"get_json",return_value=response):
            with self.assertRaisesRegex(RuntimeError,"did not advance"):
                pipeline.fetch_polymarket_markets(page_size=1,max_pages=3)


if __name__=="__main__": unittest.main()
