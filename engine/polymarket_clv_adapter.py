"""Fail-closed adapter from Polymarket observations to the CLV contract.

The adapter never infers settlement semantics from a question/slug. A reviewed
market contract must explicitly provide all six canonical identity fields.
"""
from __future__ import annotations

import json
import math
from typing import Any

from engine.clv_measurement import CLVValidationError, iso_utc, market_id_from_identity

PROVIDER = "polymarket"


def _number(value: Any, *, positive: bool = False) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(result) or (positive and result <= 0):
        return None
    return result


def _array(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, list) else []
        except (TypeError, ValueError):
            return []
    return []


def _quarantine(reason: str, *, provider_market_id: str | None = None) -> dict[str, Any]:
    return {"status": "quarantined", "provider": PROVIDER,
            "provider_market_id": provider_market_id, "reason": reason, "snapshot": None}


def adapt_polymarket_observation(market: dict[str, Any], *, game_id: str, captured_at: str,
                                 market_line: Any, market_contract: dict[str, Any] | None,
                                 acquisition_method: str = "live_feed") -> dict[str, Any]:
    """Normalize an observation only when its market contract is explicit.

    market_contract must come from a reviewed authoritative mapping. The adapter
    never derives period, scope, OT inclusion or settlement rules from market text.
    """
    provider_market_id = str(market.get("id") or "").strip() or None
    if not provider_market_id:
        return _quarantine("missing_provider_market_id")
    if not str(game_id or "").strip():
        return _quarantine("missing_game_id", provider_market_id=provider_market_id)
    try:
        captured = iso_utc(captured_at)
    except (TypeError, ValueError, CLVValidationError):
        return _quarantine("invalid_capture_timestamp", provider_market_id=provider_market_id)

    contract = dict(market_contract or {})
    contract["provider"] = PROVIDER
    try:
        canonical_market_id = market_id_from_identity(contract, provider_market_id=provider_market_id)
    except (CLVValidationError, TypeError, ValueError):
        return _quarantine("incomplete_or_invalid_reviewed_market_contract", provider_market_id=provider_market_id)
    if not acquisition_method or not isinstance(acquisition_method, str):
        return _quarantine("invalid_acquisition_method", provider_market_id=provider_market_id)

    line = _number(market_line)
    outcomes = _array(market.get("outcomes"))
    prices = _array(market.get("outcomePrices"))
    probabilities = {"over": None, "under": None}
    if len(outcomes) == len(prices):
        for outcome, price in zip(outcomes, prices):
            key = str(outcome).strip().lower()
            if key in ("over", "under"):
                probability = _number(price)
                probabilities[key] = probability if probability is not None and 0 <= probability <= 1 else None
    if line is None and probabilities["over"] is None and probabilities["under"] is None:
        return _quarantine("no_valid_line_or_outcome_prices", provider_market_id=provider_market_id)

    snapshot = {
        "record_type": "market_snapshot", "game_id": str(game_id),
        "market_id": canonical_market_id, "provider_market_id": provider_market_id,
        "source": PROVIDER, "captured_at": captured, "market_line": line,
        "over_probability": probabilities["over"], "under_probability": probabilities["under"],
        "entry_source": acquisition_method,
        "market_identity": {key: contract[key] for key in (
            "provider", "market_type", "period", "scope",
            "overtime_included", "settlement_rules")},
        "market_question": market.get("question"), "market_slug": market.get("slug"),
        "market_url": ("https://polymarket.com/event/" + str(market["slug"])
                       if market.get("slug") else None),
    }
    return {"status": "accepted", "provider": PROVIDER, "reason": None, "snapshot": snapshot}
