"""Tests for the scoring rules in evaluate.py (no Azure calls)."""
from evaluate import CITATION, is_fallback


def test_fallback_detected_with_straight_or_curly_apostrophe():
    assert is_fallback("I don't have a runbook for that. Escalate to the owning team.")
    assert is_fallback("I don’t have a runbook for that. Escalate to the owning team.")
    assert not is_fallback("1. Restart the instance [1]")


def test_citation_pattern():
    assert CITATION.search("Restart it [2]")
    assert not CITATION.search("Restart it")
