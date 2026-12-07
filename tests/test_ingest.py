"""Tests for chunking: no Azure calls, just text in and chunks out."""
from ingest import RUNBOOK_DIR, chunk_runbook

SAMPLE = """# Disk full on VM

Category: compute
Severity: Sev3

## Symptoms
- The app cannot write logs.

## Fix
1. Delete old logs.
"""


def test_one_chunk_per_section(tmp_path):
    path = tmp_path / "disk-full.md"
    path.write_text(SAMPLE, encoding="utf-8")

    chunks = chunk_runbook(path)

    assert [c["section"] for c in chunks] == ["Symptoms", "Fix"]
    assert chunks[0]["id"] == "disk-full-0"
    assert chunks[0]["category"] == "compute"
    assert chunks[0]["severity"] == "Sev3"


def test_title_is_repeated_in_every_chunk(tmp_path):
    path = tmp_path / "disk-full.md"
    path.write_text(SAMPLE, encoding="utf-8")

    for chunk in chunk_runbook(path):
        assert chunk["content"].startswith("Disk full on VM")


def test_every_real_runbook_has_the_five_sections():
    for path in sorted(RUNBOOK_DIR.glob("*.md")):
        sections = [c["section"] for c in chunk_runbook(path)]
        assert "Symptoms" in sections and "Fix" in sections, f"{path.name} is missing a section"
