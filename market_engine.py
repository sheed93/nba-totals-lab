"""Polymarket market parsing and executable-edge calculations."""
from __future__ import annotations
from typing import Any
import math, json

def _number(value: Any):
    try:
        n=float(value)
        return n if math.isfinite(n) else None
    except (TypeError, ValueError):
        return None

def parse_market(m: dict) -> dict:
    def arr(v):
        if isinstance(v,list): return v
        if isinstance(v,str):
            try: return json.loads(v)
            except Exception: return []
        return []
    outcomes,prices=arr(m.get("outcomes")),arr(m.get("outcomePrices"))
    over=under=None
    if len(outcomes)==len(prices):
        for name,price in zip(outcomes,prices):
            p=_number(price)
            if p is not None and 0<=p<=1:
                if str(name).strip().lower()=="over": over=p
                if str(name).strip().lower()=="under": under=p
    bid=_number(m.get("bestBid",m.get("best_bid")))
    ask=_number(m.get("bestAsk",m.get("best_ask")))
    if bid is not None and not 0<=bid<=1: bid=None
    if ask is not None and not 0<=ask<=1: ask=None
    spread=ask-bid if bid is not None and ask is not None and ask>=bid else None
    return {"market_id":str(m.get("id")) if m.get("id") is not None else None,
            "over_price":over,"under_price":under,"best_bid":bid,"best_ask":ask,
            "spread":spread,"volume":_number(m.get("volume24hr",m.get("volume"))),
            "liquidity":_number(m.get("liquidityNum",m.get("liquidity"))),
            "liquidity_status":"AVAILABLE" if bid is not None and ask is not None else "MISSING_BOOK"}

def calculate_edges(model_probability_over: float | None, market: dict) -> dict:
    p=_number(model_probability_over)
    if p is None or not 0<=p<=1:
        return {"mid_edge":None,"executable_edge":None,"executable_status":"MISSING_MODEL_PROBABILITY"}
    bid,ask=market.get("best_bid"),market.get("best_ask")
    mid=(bid+ask)/2 if isinstance(bid,(int,float)) and isinstance(ask,(int,float)) else market.get("over_price")
    return {"mid_edge":round(p-mid,6) if isinstance(mid,(int,float)) else None,
            "executable_edge":round(p-ask,6) if isinstance(ask,(int,float)) else None,
            "executable_status":"AVAILABLE" if isinstance(ask,(int,float)) else "MISSING_ASK"}


def binary_kelly(model_probability: float | None, ask_price: float | None,
                 bankroll: float = 1.0, min_edge: float = 0.015,
                 quarter_fraction: float = 0.25, max_stake_pct: float = 0.05) -> dict:
    """Binary-contract Kelly for buying YES at ask; conservative capped quarter Kelly."""
    p, ask, bank = _number(model_probability), _number(ask_price), _number(bankroll)
    if p is None or ask is None or bank is None or not (0 <= p <= 1 and 0 < ask < 1 and bank >= 0):
        return {"full_kelly_fraction": None, "stake_pct": 0.0, "stake_amount": 0.0,
                "edge": None, "eligible": False, "status": "INVALID_INPUT"}
    edge = p - ask
    f_star = edge / (1.0 - ask)
    eligible = edge > min_edge and f_star > 0
    stake_pct = min(max_stake_pct, max(0.0, quarter_fraction * f_star)) if eligible else 0.0
    return {"full_kelly_fraction": round(max(0.0, f_star), 8),
            "stake_pct": round(stake_pct, 8), "stake_amount": round(bank * stake_pct, 2),
            "edge": round(edge, 8), "eligible": eligible,
            "status": "ELIGIBLE" if eligible else "EDGE_BELOW_THRESHOLD"}
