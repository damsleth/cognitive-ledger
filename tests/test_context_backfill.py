"""`ledger migrate context`: deterministic + LLM context back-fill."""
from __future__ import annotations

import pytest

from ledger import hubs
from ledger.config import LedgerConfig, reset_config, set_config
from ledger.context_backfill import run
from ledger.parsing.frontmatter import parse_frontmatter_text

_NOTE = """---
created: 2026-06-01T10:00:00Z
updated: 2026-06-01T10:00:00Z
tags: [{tags}]
confidence: 0.7
source: assistant
scope: work
lang: en
---

# {title}

{body}
"""


@pytest.fixture
def notes_dir(tmp_path):
    nd = tmp_path / "notes"
    for folder in ("00_inbox", "01_identity", "02_facts", "03_preferences", "04_goals",
                   "05_open_loops", "06_concepts", "07_projects", "08_indices", "09_archive", "10_people"):
        (nd / folder).mkdir(parents=True)
    (nd / "08_indices" / "timeline.md").write_text("# Timeline\n", encoding="utf-8")
    cfg = LedgerConfig(ledger_root=tmp_path, ledger_notes_dir=nd, source_notes_dir=tmp_path / "source")
    cfg.spheres = {"contoso": {"label": "Contoso", "scope": "personal", "profile": "ct", "aliases": ["cso"]}}
    set_config(cfg)
    hubs.create("projects", "widget", "Widget", fields={"profile": "ct"}, notes_dir=nd)
    hubs.create("people", "kari-nordmann", "Kari Nordmann", fields={"aliases": ["Kari"]}, notes_dir=nd)
    hubs.create("people", "ola-nordmann", "Ola Nordmann", notes_dir=nd)
    yield nd
    reset_config()


def _write(nd, name, tags, body, title="A note"):
    path = nd / "02_facts" / name
    path.write_text(_NOTE.format(tags=tags, title=title, body=body), encoding="utf-8")
    return path


def test_deterministic_backfill_links_hubs_without_touching_updated_or_tags(notes_dir):
    path = _write(
        notes_dir, "fact__widget_cadence.md", "widget, ledger-nudge",
        "Kari Nordmann ships Widget monthly. <private>Ola Nordmann knows why.</private>",
    )
    result = run(apply=True, notes_dir=notes_dir)
    fm, _ = parse_frontmatter_text(path.read_text(encoding="utf-8"))
    assert fm["projects"] == ["widget"]
    assert fm["sphere"] == "contoso"  # through the project hub's profile
    assert fm["people"] == ["kari-nordmann"]  # the private mention is never read
    assert fm["via"] == "nudge"
    assert fm["updated"] == "2026-06-01T10:00:00Z"
    assert fm["tags"] == ["widget", "ledger-nudge"]
    assert fm["scope"] == "work"  # scope correction is 0.6, below the default bar
    assert result["coverage"]["sphere"]["after"] == 1


def test_lone_alias_is_proposed_but_not_written_at_default_confidence(notes_dir):
    path = _write(notes_dir, "fact__kari.md", "misc", "Kari said the window moves.")
    result = run(apply=True, notes_dir=notes_dir)
    fm, _ = parse_frontmatter_text(path.read_text(encoding="utf-8"))
    assert "people" not in fm
    (prop,) = [p for p in result["proposals"] if p["path"].endswith("fact__kari.md")]
    assert prop["fields"]["people"]["confidence"] == {"kari-nordmann": 0.5}


def test_llm_pass_validates_answers_and_never_sees_private_text(notes_dir):
    path = _write(notes_dir, "fact__vague.md", "misc", "The 12V adapter works. <private>Secret Ola Nordmann</private>")
    prompts = []

    def fake_llm(prompt):
        prompts.append(prompt)
        return {"notes": [{"id": 0, "sphere": "cso", "projects": ["widget", "nope"],
                           "people": ["Per Hansen"], "confidence": 0.95, "reason": "hardware"}]}

    result = run(apply=True, llm=True, notes_dir=notes_dir, llm_call=fake_llm)
    assert prompts and "Ola Nordmann" not in prompts[0] and "Secret" not in prompts[0]
    fm, _ = parse_frontmatter_text(path.read_text(encoding="utf-8"))
    assert fm["sphere"] == "contoso"  # alias resolved through the registry
    assert fm["projects"] == ["widget"]  # unknown project dropped
    assert "people" not in fm
    assert result["unresolved_people"] == [("Per Hansen", 1)]


def test_filter_by_context_resolves_aliases_and_hub_names(notes_dir):
    from ledger.note_context import filter_by_context

    hit = _write(notes_dir, "fact__a.md", "widget", "Kari Nordmann ships Widget.")
    miss = _write(notes_dir, "fact__b.md", "misc", "Unrelated.")
    run(apply=True, notes_dir=notes_dir)
    paths = [str(hit), str(miss)]
    assert filter_by_context(paths, sphere="cso", notes_dir=notes_dir) == {str(hit)}
    assert filter_by_context(paths, person="Kari", project="Widget", notes_dir=notes_dir) == {str(hit)}
    assert filter_by_context(paths, person="Ola Nordmann", notes_dir=notes_dir) == set()


def test_block_list_frontmatter_is_skipped_not_corrupted(notes_dir):
    path = _write(notes_dir, "fact__block.md", "widget", "Kari Nordmann ships Widget.")
    text = path.read_text(encoding="utf-8").replace("lang: en\n", "lang: en\nprojects:\n- other\n")
    path.write_text(text, encoding="utf-8")
    result = run(apply=True, notes_dir=notes_dir)
    assert path.read_text(encoding="utf-8") == text
    assert any("fact__block.md" in s for s in result["skipped"])


def test_private_hub_title_never_reaches_llm(notes_dir):
    hub = notes_dir / "07_projects" / "project__secret.md"
    hubs.create("projects", "secret", "placeholder", notes_dir=notes_dir)
    text = hub.read_text(encoding="utf-8").replace("# placeholder", "<private>\n# Hidden Codename\n</private>")
    hub.write_text(text, encoding="utf-8")
    _write(notes_dir, "fact__vague2.md", "misc", "Something vague.")
    prompts = []
    run(llm=True, notes_dir=notes_dir, llm_call=lambda p: prompts.append(p) or {"notes": []})
    assert prompts and "Hidden Codename" not in prompts[0]
