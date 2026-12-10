from __future__ import annotations

from datetime import date

from ledger import browse
from ledger.config import LedgerConfig, reset_config, set_config
from ledger.context import build_context
from ledger.schema_values import effective_loop_status

_LOOPS = {
    "loop__woken.md": "snooze_until: 2020-01-01\n",
    "loop__sleeping.md": "snooze_until: 2999-01-01\n",
    "loop__undated.md": "",
}


def _seed(notes_dir) -> None:
    for name, extra in _LOOPS.items():
        path = notes_dir / "05_open_loops" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "---\ncreated: 2026-02-01T00:00:00Z\nupdated: 2026-02-01T00:00:00Z\n"
            "tags: [test]\nconfidence: 0.9\nsource: user\nscope: dev\nlang: en\n"
            f"status: snoozed\n{extra}---\n\n# {name}\n\n## Next Action\n\n- [ ] Do it\n",
            encoding="utf-8",
        )


def test_effective_status_wakes_on_the_date_not_before():
    today = date(2026, 12, 17)
    assert effective_loop_status("snoozed", "2026-12-17", today) == "open"
    assert effective_loop_status("snoozed", date(2026, 12, 18), today) == "snoozed"
    assert effective_loop_status("snoozed", "", today) == "snoozed"
    assert effective_loop_status("closed", "2020-01-01", today) == "closed"


def test_boot_context_has_woken_loops_only(tmp_path):
    notes_dir = tmp_path / "notes"
    _seed(notes_dir)

    output = build_context(notes_dir)

    assert "loop__woken.md` (open)" in output
    assert "loop__sleeping.md" not in output
    assert "loop__undated.md" not in output


def test_open_loop_listing_includes_woken_loops(tmp_path):
    config = LedgerConfig(ledger_root=tmp_path)
    set_config(config)
    try:
        _seed(config.ledger_notes_dir)
        open_names = {item.path.rsplit("/", 1)[-1] for item in browse.sorted_items("loops", "open")}
        snoozed_names = {item.path.rsplit("/", 1)[-1] for item in browse.sorted_items("loops", "snoozed")}
    finally:
        reset_config()

    assert open_names == {"loop__woken.md"}
    assert snoozed_names == {"loop__sleeping.md", "loop__undated.md"}
