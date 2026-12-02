"""Context metadata on notes: sphere registry, hub links, derivation.

A note links to entities and the entities carry the attributes: ``sphere``
(one slug from the ``spheres`` registry in the user config), ``projects`` and
``people`` (hub slugs, see :mod:`ledger.hubs`), plus ``orgs`` / ``repos`` only
when no linked hub or sphere already says it. Customer, repo and scope are
derived from those links instead of being copied onto every note.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any, Iterable

from ledger.config import LedgerConfig, get_config

CONTEXT_FIELDS: tuple[str, ...] = ("sphere", "projects", "people", "orgs", "repos")
_SLUG_RE = re.compile(r"[^a-z0-9æøå]+")


def _registry(config: LedgerConfig | None = None) -> dict[str, dict[str, Any]]:
    cfg = config or get_config()
    return {
        str(slug).strip().lower(): (entry if isinstance(entry, dict) else {})
        for slug, entry in (cfg.spheres or {}).items()
    }


def as_list(value: Any) -> list[str]:
    if value is None or value == "":
        return []
    items = value if isinstance(value, (list, tuple)) else [value]
    return [str(item).strip() for item in items if str(item).strip()]


def sphere_slugs(config: LedgerConfig | None = None) -> list[str]:
    return list(_registry(config))


def resolve_sphere(name: Any, config: LedgerConfig | None = None) -> str | None:
    """Registry slug for a slug, label, owa profile or alias; None when unknown."""
    key = str(name or "").strip().lower()
    if not key:
        return None
    for slug, entry in _registry(config).items():
        keys = {slug, str(entry.get("label", "")).lower(), str(entry.get("profile", "")).lower()}
        keys.update(a.lower() for a in as_list(entry.get("aliases")))
        if key in keys:
            return slug
    return None


def sphere_scope(sphere: str | None, config: LedgerConfig | None = None) -> str | None:
    if not sphere:
        return None
    scope = _registry(config).get(sphere, {}).get("scope")
    return str(scope) if scope else None


def git_repo(cwd: Path | str) -> str | None:
    """``owner/name`` of the origin remote of the repo containing ``cwd``."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(cwd), "remote", "get-url", "origin"],
            capture_output=True, text=True, timeout=2,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    url = proc.stdout.strip().removesuffix(".git") if proc.returncode == 0 else ""
    parts = [p for p in re.split(r"[:/]", url) if p]
    if "_git" in parts:  # Azure DevOps: .../<org>/<project>/_git/<repo>
        i = parts.index("_git")
        parts = parts[max(i - 2, 0):i] + parts[i + 1:]
        return "/".join(parts) if len(parts) >= 2 else None
    return "/".join(parts[-2:]) if len(parts) >= 2 else None


def _hub_sphere(slug: str, notes_dir: Path, config: LedgerConfig) -> str | None:
    from ledger import hubs

    path = hubs.hub_path("projects", slug, notes_dir)
    if not path.is_file():
        return None
    fm, _ = hubs._read(path)
    return resolve_sphere(fm.get("sphere"), config) or resolve_sphere(fm.get("profile"), config)


def guess_sphere(fm: dict[str, Any], notes_dir: Path | None = None, config: LedgerConfig | None = None) -> str | None:
    """Sphere suggested by a note's tags or linked project hubs; None if it has one or none fits."""
    cfg = config or get_config()
    if fm.get("sphere") or not _registry(cfg):
        return None
    for tag in as_list(fm.get("tags")):
        found = resolve_sphere(tag, cfg)
        if found:
            return found
    nd = Path(notes_dir or cfg.ledger_notes_dir)
    for slug in as_list(fm.get("projects")):
        found = _hub_sphere(slug, nd, cfg)
        if found:
            return found
    return None


def resolve_refs(kind: str, refs: Any, notes_dir: Path) -> list[str]:
    """Hub slugs for ``people``/``projects`` refs (list or comma-separated text).

    A person with no hub stays as written (lint flags it); a project with no
    hub becomes a slug, so creating the hub later links it up.
    """
    from ledger import hubs

    items = refs.split(",") if isinstance(refs, str) else as_list(refs)
    out = []
    for ref in (str(r).strip() for r in items):
        if not ref:
            continue
        slug = hubs.resolve(kind, ref, notes_dir)
        if slug is None:
            slug = ref if kind == "people" else _SLUG_RE.sub("_", ref.lower()).strip("_")
        out.append(slug)
    return list(dict.fromkeys(out))


def _in_notes_tree(cwd: Path | str, config: LedgerConfig) -> bool:
    """True when ``cwd``'s repo holds the notes themselves (ledger or source notes).

    Notes filed from there are about something else, so that repo is not context.
    """
    try:
        proc = subprocess.run(
            ["git", "-C", str(cwd), "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, timeout=2,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    if proc.returncode != 0:
        return False
    root = Path(proc.stdout.strip()).resolve()
    for notes in (config.ledger_notes_dir, config.source_notes_dir):
        if not notes:
            continue
        notes = Path(notes).expanduser().resolve()
        if notes == root or root in notes.parents or notes in root.parents:
            return True
    return False


def derive_context(
    *,
    sphere: str | None = None,
    projects: Iterable[str] = (),
    people: Iterable[str] = (),
    orgs: Iterable[str] = (),
    repos: Iterable[str] = (),
    cwd: Path | str | None = None,
    notes_dir: Path | None = None,
    config: LedgerConfig | None = None,
) -> dict[str, Any]:
    """Resolve the context fields for a new note; empty fields are left out.

    Explicit values win. ``cwd`` fills a missing project (``hubs.for_path``) or,
    without one, the repo. The sphere falls back to the first project hub's
    ``sphere``/``profile``. An unknown person stays as written (lint flags it).

    Raises ValueError for a sphere the registry does not know.
    """
    from ledger import hubs

    cfg = config or get_config()
    nd = Path(notes_dir or cfg.ledger_notes_dir)
    project_slugs = resolve_refs("projects", list(projects), nd)
    if cwd and not project_slugs:
        try:
            found = hubs.for_path(cwd, nd)
        except ValueError:  # several hubs claim this repo: leave it to the writer
            found = None
        if found:
            project_slugs.append(found)
    repo_list = as_list(list(repos))
    if cwd and not project_slugs and not repo_list and not _in_notes_tree(cwd, cfg):
        repo = git_repo(cwd)
        if repo:
            repo_list.append(repo)

    resolved = None
    if sphere:
        resolved = resolve_sphere(sphere, cfg)
        if resolved is None:
            if _registry(cfg):
                raise ValueError(f"unknown sphere {sphere!r}; choose from {sphere_slugs(cfg)}")
            resolved = sphere.strip().lower()
    for slug in project_slugs:
        if resolved:
            break
        resolved = _hub_sphere(slug, nd, cfg)

    fields = {
        "sphere": resolved,
        "projects": list(dict.fromkeys(project_slugs)),
        "people": resolve_refs("people", list(people), nd),
        "orgs": list(dict.fromkeys(o.lower() for o in as_list(list(orgs)))),
        "repos": list(dict.fromkeys(repo_list)),
    }
    return {k: v for k, v in fields.items() if v}


def filter_by_context(
    paths: list[str],
    *,
    sphere: str | None = None,
    project: str | None = None,
    person: str | None = None,
    notes_dir: Path | None = None,
    config: LedgerConfig | None = None,
) -> set[str]:
    """The subset of note ``paths`` whose frontmatter matches every given filter.

    Names resolve like ``ledger notes add`` does (registry aliases, hub titles
    and aliases), so ``--person Kari`` finds ``people: [kari-nordmann]``.
    """
    cfg = config or get_config()
    nd = Path(notes_dir or cfg.ledger_notes_dir)
    want_sphere = (resolve_sphere(sphere, cfg) or sphere.strip().lower()) if sphere else None
    want_project = resolve_refs("projects", [project], nd)[0] if project else None
    want_person = resolve_refs("people", [person], nd)[0] if person else None
    from ledger.parsing.frontmatter import parse_frontmatter_text

    kept = set()
    for path in paths:
        try:
            fm, _ = parse_frontmatter_text(Path(path).read_text(encoding="utf-8"))
        except OSError:
            continue
        if want_sphere and str(fm.get("sphere", "") or "").strip() != want_sphere:
            continue
        if want_project and want_project not in as_list(fm.get("projects")):
            continue
        if want_person and want_person not in as_list(fm.get("people")):
            continue
        kept.add(path)
    return kept


def hub_slugs(kind: str, notes_dir: Path) -> frozenset[str]:
    """Hub slugs, cached per folder state so a lint run lists the folder once."""
    from ledger.layout import NOTE_LAYOUTS, note_type_dir

    folder = note_type_dir(notes_dir, kind)
    if not folder.is_dir():
        return frozenset()
    return _hub_slugs(str(folder), NOTE_LAYOUTS[kind].prefix, folder.stat().st_mtime_ns)


_HUB_CACHE: dict[tuple[str, str, int], frozenset[str]] = {}


def _hub_slugs(folder: str, prefix: str, mtime: int) -> frozenset[str]:
    key = (folder, prefix, mtime)
    if key not in _HUB_CACHE:
        _HUB_CACHE[key] = frozenset(
            p.stem.removeprefix(prefix) for p in Path(folder).glob(f"{prefix}*.md")
        )
    return _HUB_CACHE[key]


def context_issues(
    frontmatter: dict[str, Any], notes_dir: Path, config: LedgerConfig | None = None
) -> list[str]:
    """Lint issues for the context fields (``[warning]`` suffix = warning)."""
    cfg = config or get_config()
    issues: list[str] = []
    sphere = str(frontmatter.get("sphere", "") or "").strip()
    if _registry(cfg):
        if not sphere:
            issues.append("missing 'sphere' (context) [warning]")
        elif sphere not in _registry(cfg):
            issues.append(f"unknown sphere: {sphere} (choose from {', '.join(sphere_slugs(cfg))})")
    for kind, label in (("people", "person"), ("projects", "project")):
        known = hub_slugs(kind, notes_dir)
        for ref in as_list(frontmatter.get(kind)):
            if ref not in known:
                issues.append(f"unresolved_{label}: {ref} (no {kind} hub) [warning]")
    return issues
