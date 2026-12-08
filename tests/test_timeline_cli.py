"""`ledger timeline append`: the seam yaams uses to log the digests it files."""

from __future__ import annotations

import json

import pytest

from ledger.cli import main
from ledger.config import LedgerConfig, reset_config, set_config


@pytest.fixture
def cfg(temp_notes_dir):
    cfg = LedgerConfig(
        ledger_root=temp_notes_dir.parent,
        ledger_notes_dir=temp_notes_dir,
        source_notes_dir=temp_notes_dir.parent / "source",
    )
    set_config(cfg)
    yield cfg
    reset_config()


def _events(cfg):
    path = cfg.timeline_path.with_name("timeline.jsonl")
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def test_append_logs_a_note_in_the_corpus(cfg):
    note = cfg.ledger_notes_dir / "00_inbox" / "note__ingest_summary_2026_01_02.md"
    note.write_text("---\ncreated: 2026-01-02T03:04:05Z\n---\n\n# Digest\n", encoding="utf-8")

    assert main(["timeline", "append", "created", str(note), "yaams ingest summary"]) == 0

    [event] = _events(cfg)
    assert event["action"] == "created"
    assert event["path"] == "notes/00_inbox/note__ingest_summary_2026_01_02.md"
    assert event["desc"] == "yaams ingest summary"
    assert event["content_hash"]  # what sync compares against the file


def test_append_refuses_paths_outside_the_corpus(cfg, tmp_path):
    stray = tmp_path / "note__ingest_summary_2026_01_02.md"
    stray.write_text("# Digest\n", encoding="utf-8")

    assert main(["timeline", "append", "created", str(stray)]) == 2
    assert _events(cfg) == []


def test_append_refuses_a_missing_note_unless_removed(cfg):
    gone = cfg.ledger_notes_dir / "05_open_loops" / "loop__gone.md"

    assert main(["timeline", "append", "updated", str(gone)]) == 2
    assert main(["timeline", "append", "archived", str(gone)]) == 0
    assert [e["action"] for e in _events(cfg)] == ["archived"]
