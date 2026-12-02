"""Tests for the subtraction-model triage TUI (ledger/inbox_triage.py)."""
from __future__ import annotations

import pytest

from ledger.config import LedgerConfig, reset_config, set_config
from ledger.inbox import load_candidates_for_triage
from ledger.inbox_triage import _build_textual

_NOTE = """---
created: 2026-06-18T00:00:00Z
updated: 2026-06-18T00:00:00Z
tags: [test]
confidence: 0.7
source: inferred
scope: personal
lang: en
promoted_by: user
---

# {title}

## Statement
{title} statement body.
"""


def _setup(tmp_path):
    notes_dir = tmp_path / "notes"
    for folder in (
        "00_inbox", "01_identity", "02_facts", "03_preferences",
        "04_goals", "05_open_loops", "06_concepts", "07_projects",
        "08_indices", "09_archive",
    ):
        (notes_dir / folder).mkdir(parents=True)
    (notes_dir / "08_indices" / "timeline.md").write_text("# Timeline\n", encoding="utf-8")
    for i, t in enumerate(["Alpha fact", "Beta fact", "Gamma fact"]):
        (notes_dir / "00_inbox" / f"fact__{i}.md").write_text(_NOTE.format(title=t), encoding="utf-8")
    cfg = LedgerConfig(
        ledger_root=tmp_path,
        ledger_notes_dir=notes_dir,
        source_notes_dir=tmp_path / "source",
    )
    set_config(cfg)
    return notes_dir


@pytest.fixture
def notes_dir(tmp_path):
    nd = _setup(tmp_path)
    yield nd
    reset_config()


def _app(notes_dir):
    cands = load_candidates_for_triage(notes_dir)
    return _build_textual()(cands, notes_dir), cands


def test_default_all_accept(notes_dir):
    app, cands = _app(notes_dir)
    actions = app.build_actions()
    assert len(actions) == 3
    assert all(a.action == "accept" for a in actions)
    assert [a.row for a in actions] == [1, 2, 3]


def test_exclude_becomes_reject(notes_dir):
    app, cands = _app(notes_dir)
    app.excluded.add(1)  # exclude the 2nd (row 2)
    actions = {a.row: a for a in app.build_actions()}
    assert actions[2].action == "reject"
    assert actions[1].action == "accept"
    assert actions[3].action == "accept"


def test_type_override_carries_into_accept(notes_dir):
    app, cands = _app(notes_dir)
    app.types[0] = "concepts"
    actions = {a.row: a for a in app.build_actions()}
    assert actions[1].action == "accept"
    assert actions[1].target_type == "concepts"


def test_pilot_toggle_and_commit(notes_dir):
    """Drive the real TUI: exclude one note, accept the rest, verify the move."""
    import asyncio

    app, cands = _app(notes_dir)

    async def scenario():
        async with app.run_test() as pilot:
            await pilot.press("down")      # move to row 2
            await pilot.press("space")     # exclude it
            assert app.excluded == {1}
            await pilot.press("A")         # commit -> confirm modal
            await pilot.press("y")         # proceed
            await pilot.pause()

    asyncio.run(scenario())
    assert app.summary is not None
    assert app.summary["accepted"] == 2
    assert app.summary["rejected"] == 1
    # two facts promoted, inbox emptied
    assert len(list((notes_dir / "02_facts").glob("*.md"))) == 2
    assert len(list((notes_dir / "00_inbox").glob("*.md"))) == 0


def _run_triage_with_summary(monkeypatch, summary, index_fn):
    """Drive run_interactive_triage past the TUI with a canned summary."""
    import ledger.inbox_triage as triage
    import ledger.maintenance.index as maintenance

    class _FakeApp:
        def __init__(self, *a, **k):
            self.summary = summary

        def run(self):
            pass

    monkeypatch.setattr(triage, "load_candidates_for_triage", lambda _d=None: ["c"])
    monkeypatch.setattr(triage, "_build_textual", lambda: _FakeApp)
    monkeypatch.setattr(triage.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(triage.sys.stdout, "isatty", lambda: True)
    monkeypatch.setattr(maintenance, "_generate_semantic_index", index_fn)
    return triage.run_interactive_triage()


def test_triage_refreshes_index_only_when_notes_were_promoted(monkeypatch):
    calls = []
    summary = {"accepted": 2, "rejected": 0, "failed": 0}
    assert _run_triage_with_summary(monkeypatch, summary, lambda: calls.append(1)) == 0
    assert calls == [1]

    calls.clear()
    summary = {"accepted": 0, "rejected": 3, "failed": 0}
    _run_triage_with_summary(monkeypatch, summary, lambda: calls.append(1))
    assert calls == []


def test_failed_index_refresh_does_not_fail_the_triage(monkeypatch, capsys):
    def boom():
        raise RuntimeError("MPS backend out of memory")

    summary = {"accepted": 1, "rejected": 0, "failed": 0}
    assert _run_triage_with_summary(monkeypatch, summary, boom) == 0
    assert "run `ledger sleep index`" in capsys.readouterr().out


_LOOP = """---
created: 2026-11-30T08:57:21Z
updated: 2026-11-30T08:57:21Z
tags: [orphan]
confidence: 0.7
source: assistant
scope: work
lang: en
status: open
---

# Decide whether to split the widget cache

Decide whether to split the widget cache, or keep one lock for reads and writes.

## Next action

- [ ] Define the next concrete action.
"""


def test_declared_loop_defaults_to_loops_and_promotes_as_loop(notes_dir):
    """A loop__ capture with no loop keywords keeps its type end to end (was: facts)."""
    from ledger.inbox import TriageAction, apply_actions

    (notes_dir / "00_inbox" / "loop__decide_rule_5.md").write_text(_LOOP, encoding="utf-8")
    app, cands = _app(notes_dir)
    row = next(i for i, c in enumerate(cands) if c.filename == "loop__decide_rule_5.md")
    assert app.types[row] == "loops"
    # A batch accept with no type override uses the same default.
    summary = apply_actions(cands, [TriageAction(row=row + 1, action="accept")], notes_dir=notes_dir)
    assert summary["accepted"] == 1, summary
    assert (notes_dir / "05_open_loops" / "loop__decide_rule_5.md").is_file()


def test_sphere_registry_blocks_accept_until_set(notes_dir):
    from ledger.config import get_config
    from ledger.inbox import apply_actions

    get_config().spheres = {"contoso": {"label": "Contoso", "scope": "work"}}
    app, cands = _app(notes_dir)
    assert app._blocked(0)
    summary = apply_actions(cands, app.build_actions(), notes_dir=notes_dir)
    assert summary["accepted"] == 0 and summary["failed"] == 3
    assert len(list((notes_dir / "00_inbox").glob("*.md"))) == 3

    app, cands = _app(notes_dir)
    app.edits[0]["sphere"] = "contoso"
    summary = apply_actions(cands, app.build_actions(), notes_dir=notes_dir)
    assert summary["accepted"] == 1
    promoted = (notes_dir / "02_facts").glob("fact__*.md")
    text = next(promoted).read_text(encoding="utf-8")
    assert "sphere: contoso" in text and "scope: work" in text


def test_sphere_guess_from_tag_is_written_on_plain_accept(notes_dir):
    """Batch/web accepts with no edits take the tag-derived sphere instead of failing."""
    from ledger.config import get_config
    from ledger.inbox import TriageAction, apply_actions

    get_config().spheres = {"contoso": {"scope": "work", "aliases": ["cso"]}}
    note = notes_dir / "00_inbox" / "fact__0.md"
    note.write_text(note.read_text(encoding="utf-8").replace("tags: [test]", "tags: [cso]"), encoding="utf-8")
    cands = load_candidates_for_triage(notes_dir)
    row = next(i for i, c in enumerate(cands) if c.filename == "fact__0.md")
    assert cands[row].sphere_guess == "contoso"
    summary = apply_actions(cands, [TriageAction(row=row + 1, action="accept")], notes_dir=notes_dir)
    assert summary["accepted"] == 1, summary
    assert "sphere: contoso" in next((notes_dir / "02_facts").glob("fact__*.md")).read_text(encoding="utf-8")


@pytest.mark.parametrize("url,expected", [
    ("git@github.com:example/widget.git", "example/widget"),
    ("https://dev.azure.com/contoso/Project/_git/widget-api", "contoso/Project/widget-api"),
])
def test_git_repo_names_github_and_azure_devops_remotes(tmp_path, url, expected):
    import subprocess

    from ledger.note_context import git_repo

    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "remote", "add", "origin", url], check=True)
    assert git_repo(tmp_path) == expected


def test_failed_promotion_restores_original_loop(notes_dir, monkeypatch):
    import ledger.inbox as inbox
    from ledger.inbox import TriageAction, apply_actions

    src = notes_dir / "00_inbox" / "loop__decide_rule_5.md"
    original = _LOOP.replace("status: open", "status: closed").replace("Define the next concrete action.", "Book a slot")
    src.write_text(original, encoding="utf-8")
    monkeypatch.setattr(inbox, "_validate_promoted", lambda p: False)
    cands = load_candidates_for_triage(notes_dir)
    row = next(i for i, c in enumerate(cands) if c.filename == src.name)
    summary = apply_actions(cands, [TriageAction(row=row + 1, action="accept", target_type="facts")], notes_dir=notes_dir)
    assert summary["failed"] == 1
    assert src.read_text(encoding="utf-8") == original


def test_clearing_people_in_triage_persists(notes_dir):
    from ledger.inbox import TriageAction, apply_actions

    note = notes_dir / "00_inbox" / "fact__0.md"
    note.write_text(note.read_text(encoding="utf-8").replace("lang: en\n", "lang: en\npeople: [ola-nordmann]\n"), encoding="utf-8")
    cands = load_candidates_for_triage(notes_dir)
    row = next(i for i, c in enumerate(cands) if c.filename == "fact__0.md")
    apply_actions(cands, [TriageAction(row=row + 1, action="accept", context={"people": []})], notes_dir=notes_dir)
    text = next((notes_dir / "02_facts").glob("fact__*.md")).read_text(encoding="utf-8")
    assert "ola-nordmann" not in text
