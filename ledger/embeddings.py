#!/usr/bin/env python3
"""Native embedding helpers for Cognitive Ledger.

This module isolates embedding/index logic from the main CLI script so it can
be reused by query/eval/discovery flows and tested independently.
"""

from __future__ import annotations

from ledger.time_utils import now_iso

import datetime as dt
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.request
from collections import OrderedDict
from pathlib import Path
from typing import Any

import numpy as np
from ledger.layout import (
    ARCHIVE_SUBDIR,
    CONTENT_NOTE_LAYOUTS,
    logical_path,
    note_type_dir,
    typed_archive_notes,
)
from ledger.config import get_config
from ledger.io import append_timeline_entry as append_timeline_entry_safe
from ledger.parsing import extract_title, parse_frontmatter_text, strip_private_tags
from ledger.text import sha1_text

SUPPORTED_BACKENDS = ("local", "openai", "ollama")
SUPPORTED_TARGETS = ("ledger", "source", "both")

DEFAULT_LOCAL_MODEL = "TaylorAI/bge-micro-v2"
DEFAULT_OPENAI_MODEL = "text-embedding-3-small"
DEFAULT_OLLAMA_MODEL = "BAAI/bge-m3"

LEDGER_EMBED_NOTE_TYPES = {
    **{layout.logical_dir.as_posix(): layout.label for layout in CONTENT_NOTE_LAYOUTS},
    f"notes/{ARCHIVE_SUBDIR}": "archive",
}
ARCHIVE_REL_PREFIX = f"notes/{ARCHIVE_SUBDIR}/"
LEDGER_EMBED_LAYOUT_NAMES = tuple(layout.name for layout in CONTENT_NOTE_LAYOUTS)

INDEX_ITEM_FIELDS = (
    "id",
    "rel_path",
    "abs_path",
    "type",
    "scope",
    "status",
    "lang",
    "updated",
    "content_hash",
    "row",
)

_LOCAL_ENCODER_CACHE: dict[str, Any] = {}
_OLLAMA_UNAVAILABLE = False
# Cache key now includes the text template so a query template change
# invalidates cached query vectors.
_QUERY_VECTOR_CACHE: OrderedDict[tuple[str, str, str, str], np.ndarray] = OrderedDict()
_QUERY_VECTOR_CACHE_MAX = 256

SUPPORTED_TEXT_TEMPLATES = ("none", "e5_prefix")


def normalize_text_template(template: str | None) -> str:
    value = (str(template) if template is not None else "none").strip().lower() or "none"
    if value not in SUPPORTED_TEXT_TEMPLATES:
        raise ValueError(
            f"Unsupported embed text template: {template!r}. "
            f"Allowed: {SUPPORTED_TEXT_TEMPLATES}"
        )
    return value


def apply_passage_template(text: str, template: str) -> str:
    template = normalize_text_template(template)
    if template == "e5_prefix":
        return f"passage: {text}"
    return text


def apply_query_template(text: str, template: str) -> str:
    template = normalize_text_template(template)
    if template == "e5_prefix":
        return f"query: {text}"
    return text




def sanitize_model_key(model: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "__", str(model or "").strip())
    return cleaned or "unknown_model"


def default_model_for_backend(backend: str) -> str:
    """Static, hardcoded fallback model for a backend.

    This is the last resort. Prefer ``configured_model_for_backend`` so that
    ``config.embed_model`` stays authoritative.
    """
    backend = str(backend or "").strip().lower()
    if backend == "local":
        return DEFAULT_LOCAL_MODEL
    if backend == "ollama":
        return DEFAULT_OLLAMA_MODEL
    if backend == "openai":
        return DEFAULT_OPENAI_MODEL
    raise ValueError(f"Unsupported embedding backend: {backend}")


def configured_model_for_backend(backend: str, explicit_model: str | None = None) -> str:
    """Resolve the embedding model, treating config.yaml as authoritative.

    Resolution order:
    1. ``explicit_model`` (an explicit CLI ``--model`` / argument), if given
    2. ``config.embed_model`` — but only when the requested ``backend`` matches
       ``config.embed_backend`` (the configured model name is backend-specific)
    3. the static :func:`default_model_for_backend` fallback

    Nothing should hardcode a model name; route every resolution through here.
    """
    backend = str(backend or "").strip().lower()
    if explicit_model:
        return str(explicit_model).strip()
    config = get_config()
    configured = str(getattr(config, "embed_model", None) or "").strip()
    config_backend = str(getattr(config, "embed_backend", "local") or "local").strip().lower()
    if configured and config_backend == backend:
        return configured
    return default_model_for_backend(backend)


def ensure_openai_api_key() -> str:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is required for OpenAI embedding backend")
    return api_key


def corpus_root_for_target(target: str, source_root: Path | None = None) -> Path:
    if target == "ledger":
        return get_config().ledger_notes_dir
    if target == "source":
        default = get_config().source_notes_dir
        return Path(source_root or default).expanduser().resolve()
    raise ValueError(f"Unsupported corpus target: {target}")


def semantic_dir(target: str, backend: str, model: str) -> Path:
    if backend == "ollama" and model == DEFAULT_OLLAMA_MODEL:
        backend = "local"
    return get_config().semantic_root / target / f"{backend}__{sanitize_model_key(model)}"


def semantic_index_path(target: str, backend: str, model: str) -> Path:
    return semantic_dir(target, backend, model) / "index.json"


def semantic_vectors_path(target: str, backend: str, model: str) -> Path:
    return semantic_dir(target, backend, model) / "vectors.npy"


def infer_ledger_note_type(rel_path: str) -> str:
    for prefix, note_type in LEDGER_EMBED_NOTE_TYPES.items():
        if rel_path.startswith(prefix + "/"):
            return note_type
    return "unknown"


def normalize_for_hash(frontmatter: dict[str, Any], body: str, title: str) -> str:
    tags = frontmatter.get("tags")
    if isinstance(tags, list):
        tag_value = ",".join(sorted(str(item).strip() for item in tags if str(item).strip()))
    else:
        tag_value = str(tags or "").strip()

    payload = {
        "title": title.strip(),
        "body": body.strip(),
        "tags": tag_value,
        "scope": str(frontmatter.get("scope", "")).strip(),
        "status": str(frontmatter.get("status", "")).strip(),
        "lang": str(frontmatter.get("lang", "")).strip(),
        "updated": str(frontmatter.get("updated", "")).strip(),
        "confidence": str(frontmatter.get("confidence", "")).strip(),
    }
    return json.dumps(payload, sort_keys=True, ensure_ascii=False)


def ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def append_timeline_entry(action: str, rel_path: str, description: str) -> None:
    cfg = get_config()
    append_timeline_entry_safe(
        timeline_path=cfg.timeline_path,
        action=action,
        note_path=rel_path,
        description=description,
        root_dir=cfg.ledger_root,
        ledger_notes_dir=cfg.ledger_notes_dir,
    )


def iso_from_mtime(path: Path) -> str:
    ts = dt.datetime.fromtimestamp(path.stat().st_mtime, tz=dt.timezone.utc)
    return ts.strftime("%Y-%m-%dT%H:%M:%SZ")


def collect_ledger_notes() -> list[Path]:
    ledger_notes_dir = get_config().ledger_notes_dir
    files: list[Path] = []
    for note_type in LEDGER_EMBED_LAYOUT_NAMES:
        note_dir = note_type_dir(ledger_notes_dir, note_type)
        if not note_dir.is_dir():
            continue
        files.extend(sorted(note_dir.glob("*.md")))
    # Superseded notes too: --as-of widens the candidate pool to the archive,
    # and in semantic modes a note without a vector scores 0 on the semantic
    # arm, so an as-of read could never surface what it exists to surface.
    files.extend(typed_archive_notes(ledger_notes_dir))
    return files


def collect_source_notes(source_root: Path) -> list[Path]:
    if not source_root.exists():
        return []
    return sorted(path for path in source_root.rglob("*.md") if path.is_file())


def build_item_record(path: Path, target: str, source_root: Path | None = None) -> dict[str, Any]:
    abs_path = path.resolve()
    text = abs_path.read_text(encoding="utf-8")
    frontmatter, body = parse_frontmatter_text(text)
    body = strip_private_tags(body)

    if target == "ledger":
        cfg = get_config()
        rel_path = logical_path(
            abs_path,
            ledger_root=cfg.ledger_root,
            ledger_notes_dir=cfg.ledger_notes_dir,
        ).as_posix()
        note_type = infer_ledger_note_type(rel_path)
    else:
        default = get_config().source_notes_dir
        root = Path(source_root or default).expanduser().resolve()
        rel_path = abs_path.relative_to(root).as_posix()
        note_type = "source"

    fallback_title = abs_path.stem.replace("_", " ")
    title = extract_title(body) or fallback_title
    embedding_text = "\n".join([title.strip(), body.strip()]).strip()

    content_hash = sha1_text(normalize_for_hash(frontmatter, body, title))
    updated = str(frontmatter.get("updated", "")).strip() or iso_from_mtime(abs_path)

    return {
        "id": f"{target}:{rel_path}",
        "rel_path": rel_path,
        "abs_path": abs_path.as_posix(),
        "type": note_type,
        "scope": str(frontmatter.get("scope", "")).strip(),
        "status": str(frontmatter.get("status", "")).strip(),
        "lang": str(frontmatter.get("lang", "")).strip(),
        "updated": updated,
        "content_hash": content_hash,
        "embedding_text": embedding_text,
        "row": -1,
    }


def collect_target_items(target: str, source_root: Path | None = None) -> list[dict[str, Any]]:
    if target == "ledger":
        files = collect_ledger_notes()
    elif target == "source":
        default = get_config().source_notes_dir
        files = collect_source_notes(Path(source_root or default))
    else:
        raise ValueError(f"Unsupported target: {target}")

    items = [build_item_record(path, target=target, source_root=source_root) for path in files]
    items.sort(key=lambda item: item["rel_path"])
    return items


def clear_runtime_caches() -> None:
    _LOCAL_ENCODER_CACHE.clear()
    _QUERY_VECTOR_CACHE.clear()


def _resolve_device(device: str | None) -> str | None:
    """Map a device label to what sentence-transformers expects.

    ``None``/``"auto"`` returns ``None`` so sentence-transformers keeps its
    own auto-selection (cuda → mps → cpu). An explicit value (``cpu``,
    ``mps``, ``cuda``) is passed straight through. Forcing ``cpu`` is the
    escape hatch for the spurious MPS allocator OOM on Apple Silicon.
    """
    label = (device or "").strip().lower()
    if not label or label == "auto":
        return None
    return label


def _get_local_encoder(model: str, device: str | None = None) -> Any:
    resolved_device = _resolve_device(device)
    cache_key = (model, resolved_device or "auto")
    encoder = _LOCAL_ENCODER_CACHE.get(cache_key)
    if encoder is not None:
        return encoder

    try:
        from sentence_transformers import SentenceTransformer  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "Local embedding backend requires sentence-transformers. "
            "Install with: ./scripts/setup-venv.sh --embeddings"
        ) from exc

    offline = os.getenv("LEDGER_EMBEDDINGS_OFFLINE", "").strip().lower() in {"1", "true", "yes", "on"}
    kwargs: dict[str, Any] = {}
    if resolved_device is not None:
        kwargs["device"] = resolved_device
    try:
        import huggingface_hub.constants as hub_constants  # ships with sentence-transformers
    except ImportError:
        hub_constants = None

    # Cached weights first: an online load pays Hub round trips (several
    # seconds per CLI call) even when nothing needs downloading.
    # local_files_only alone is not enough: transformers still asks the Hub
    # whether a .bin checkpoint has a safetensors conversion. The hub's offline
    # flag stops that too, so it is raised for the cached attempt only.
    encoder = None
    hub_was_offline = getattr(hub_constants, "HF_HUB_OFFLINE", False)
    if hub_constants is not None:
        hub_constants.HF_HUB_OFFLINE = True
    try:
        encoder = SentenceTransformer(model, local_files_only=True, **kwargs)
    except Exception:
        if offline:
            raise
    finally:
        if hub_constants is not None:
            hub_constants.HF_HUB_OFFLINE = hub_was_offline
    if encoder is None:
        encoder = SentenceTransformer(model, local_files_only=False, **kwargs)
    _LOCAL_ENCODER_CACHE[cache_key] = encoder
    return encoder


def _local_embed_texts(
    texts: list[str],
    model: str,
    device: str | None = None,
    batch_size: int | None = None,
) -> np.ndarray:
    # Fall back to config so both the build path and the query path honor
    # `embed_device` / `embed_batch_size` without each call site repeating it.
    cfg = get_config()
    if device is None:
        device = getattr(cfg, "embed_device", "auto")
    if batch_size is None:
        batch_size = getattr(cfg, "embed_batch_size", 32)

    encoder = _get_local_encoder(model, device=device)
    encode_kwargs: dict[str, Any] = {
        "convert_to_numpy": True,
        "normalize_embeddings": True,
        "show_progress_bar": False,
    }
    if batch_size and int(batch_size) > 0:
        encode_kwargs["batch_size"] = int(batch_size)
    vectors = encoder.encode(texts, **encode_kwargs)
    array = np.asarray(vectors, dtype=np.float32)
    if array.ndim == 1:
        array = array.reshape(1, -1)
    return array


def _ollama_embed_texts(texts: list[str], model: str, device: str | None, batch_size: int | None) -> np.ndarray:
    global _OLLAMA_UNAVAILABLE
    if _OLLAMA_UNAVAILABLE:
        return _local_embed_texts(texts, model, device=device, batch_size=batch_size)
    cfg = get_config()
    size = batch_size or cfg.embed_batch_size
    # bge-m3's sentence-transformers window is 8192 tokens; without
    # num_ctx/num_batch Ollama stops at 2048 and long notes drift from vectors
    # built by the local backend (they share an index dir). Short calls
    # (queries) use 512, the window yaams queries with: Ollama reloads the model
    # whenever num_ctx changes, and 8192 holds ~1 GB instead of ~0.6 GB. Chosen
    # once per call so an index build never flips it between batches; 500 chars
    # stays under 512 tokens even for dense text (URLs, hex, emoji).
    window = 512 if max(len(t) for t in texts) <= 500 else 8192
    batches = []
    try:
        for start in range(0, len(texts), size):
            batch = texts[start:start + size]
            payload = json.dumps({"model": model.split("/")[-1].lower(), "input": batch, "truncate": True,
                                  "options": {"num_ctx": window, "num_batch": window},
                                  "keep_alive": cfg.embed_keep_alive}).encode()
            request = urllib.request.Request(cfg.embed_ollama_host.rstrip("/") + "/api/embed", data=payload,
                                             headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(request, timeout=30) as response:
                vectors = np.asarray(json.load(response)["embeddings"], dtype=np.float32)
            if vectors.ndim != 2 or vectors.shape[0] != len(batch):
                raise ValueError("Invalid Ollama embedding response shape")
            batches.append(_normalize_rows(vectors))
    except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
        print(f"Ollama embeddings unavailable ({exc}); falling back to sentence-transformers", file=sys.stderr)
        _OLLAMA_UNAVAILABLE = True
        return _local_embed_texts(texts, model, device=device, batch_size=batch_size)
    return np.concatenate(batches, axis=0)


def _openai_embed_texts(texts: list[str], model: str) -> np.ndarray:
    api_key = ensure_openai_api_key()
    url = os.getenv("OPENAI_EMBEDDINGS_URL", "https://api.openai.com/v1/embeddings").strip()

    payload = json.dumps({"model": model, "input": texts}).encode("utf-8")
    request = urllib.request.Request(
        url=url,
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            raw = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"OpenAI embeddings request failed ({exc.code}): {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"OpenAI embeddings request failed: {exc}") from exc

    payload_json = json.loads(raw)
    data = payload_json.get("data", [])
    data_sorted = sorted(data, key=lambda item: int(item.get("index", 0)))
    embeddings = [item.get("embedding", []) for item in data_sorted]
    if not embeddings:
        return np.zeros((0, 0), dtype=np.float32)
    vectors = np.asarray(embeddings, dtype=np.float32)
    if vectors.ndim == 1:
        vectors = vectors.reshape(1, -1)
    return vectors


def embed_texts(
    texts: list[str],
    backend: str,
    model: str,
    device: str | None = None,
    batch_size: int | None = None,
) -> np.ndarray:
    backend = str(backend or "").strip().lower()
    if not texts:
        return np.zeros((0, 0), dtype=np.float32)
    if backend == "local":
        return _local_embed_texts(texts, model, device=device, batch_size=batch_size)
    if backend == "ollama":
        return _ollama_embed_texts(texts, model, device, batch_size)
    if backend == "openai":
        return _openai_embed_texts(texts, model)
    raise ValueError(f"Unsupported embedding backend: {backend}")


def embed_query_text(
    query: str,
    backend: str,
    model: str,
    text_template: str = "none",
) -> np.ndarray:
    template = normalize_text_template(text_template)
    cache_key = (
        str(backend or "").strip().lower(),
        str(model or "").strip(),
        template,
        str(query),
    )
    cached = _QUERY_VECTOR_CACHE.get(cache_key)
    if cached is not None:
        _QUERY_VECTOR_CACHE.move_to_end(cache_key)
        return cached

    transformed = apply_query_template(query, template)
    vectors = embed_texts([transformed], backend=backend, model=model)
    _QUERY_VECTOR_CACHE[cache_key] = vectors
    _QUERY_VECTOR_CACHE.move_to_end(cache_key)
    while len(_QUERY_VECTOR_CACHE) > _QUERY_VECTOR_CACHE_MAX:
        _QUERY_VECTOR_CACHE.popitem(last=False)
    return vectors


def _adopt_legacy_index(target: str, backend: str, model: str) -> None:
    """Move this corpus's index from the old ledger_root location, once.

    Only when the new location is empty and the legacy index says it was built
    from *this* notes dir (`source_root`). The old location was shared by every
    corpus run from the checkout, so its files may belong to another one.
    """
    cfg = get_config()
    new_dir = semantic_dir(target, backend, model)
    old_dir = cfg.legacy_semantic_root / target / new_dir.name
    if new_dir.exists() or old_dir == new_dir or not (old_dir / "index.json").is_file():
        return
    try:
        source_root = json.loads((old_dir / "index.json").read_text(encoding="utf-8")).get("source_root")
    except (OSError, ValueError):
        return
    owner = cfg.ledger_notes_dir if target == "ledger" else cfg.source_notes_dir
    if not source_root or Path(source_root).resolve() != Path(owner).resolve():
        return
    new_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(old_dir), str(new_dir))


def load_semantic_index(
    target: str,
    backend: str,
    model: str,
) -> tuple[dict[str, Any] | None, np.ndarray | None]:
    _adopt_legacy_index(target, backend, model)
    index_path = semantic_index_path(target, backend, model)
    vectors_path = semantic_vectors_path(target, backend, model)
    if not index_path.is_file() or not vectors_path.is_file():
        return None, None

    try:
        index_data = json.loads(index_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None, None

    vectors = np.load(vectors_path, allow_pickle=False)
    item_count = int(index_data.get("item_count", 0))
    if vectors.ndim != 2:
        return None, None
    if vectors.shape[0] != item_count:
        return None, None
    return index_data, np.asarray(vectors, dtype=np.float32)


def _public_item(item: dict[str, Any], row: int) -> dict[str, Any]:
    return {
        "id": str(item.get("id", "")),
        "rel_path": str(item.get("rel_path", "")),
        "abs_path": str(item.get("abs_path", "")),
        "type": str(item.get("type", "")),
        "scope": str(item.get("scope", "")),
        "status": str(item.get("status", "")),
        "lang": str(item.get("lang", "")),
        "updated": str(item.get("updated", "")),
        "content_hash": str(item.get("content_hash", "")),
        "row": int(row),
    }


def write_semantic_index(
    target: str,
    backend: str,
    model: str,
    source_root: Path,
    items: list[dict[str, Any]],
    vectors: np.ndarray,
    text_template: str = "none",
) -> dict[str, Any]:
    target_dir = semantic_dir(target, backend, model)
    target_dir.mkdir(parents=True, exist_ok=True)

    dims = int(vectors.shape[1]) if vectors.ndim == 2 and vectors.shape[0] > 0 else 0
    index_payload = {
        "version": 1,
        "backend": backend,
        "model": model,
        "dims": dims,
        "corpus": target,
        "source_root": source_root.as_posix(),
        "built_at": now_iso(),
        "text_template": normalize_text_template(text_template),
        "item_count": len(items),
        "items": [_public_item(item, row) for row, item in enumerate(items)],
    }

    np.save(semantic_vectors_path(target, backend, model), vectors.astype(np.float32), allow_pickle=False)
    semantic_index_path(target, backend, model).write_text(
        json.dumps(index_payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return index_payload


def _previous_vector_map(
    previous_index: dict[str, Any] | None,
    previous_vectors: np.ndarray | None,
) -> dict[str, dict[str, Any]]:
    mapping: dict[str, dict[str, Any]] = {}
    if not previous_index or previous_vectors is None:
        return mapping

    for item in previous_index.get("items", []):
        item_id = str(item.get("id", ""))
        row = int(item.get("row", -1))
        if not item_id or row < 0 or row >= previous_vectors.shape[0]:
            continue
        mapping[item_id] = {
            "content_hash": str(item.get("content_hash", "")),
            "vector": np.asarray(previous_vectors[row], dtype=np.float32),
        }
    return mapping


def _rebuild_target_index(
    target: str,
    backend: str,
    model: str,
    source_root: Path,
    text_template: str = "none",
    device: str | None = None,
    batch_size: int | None = None,
) -> dict[str, Any]:
    template = normalize_text_template(text_template)
    items = collect_target_items(target=target, source_root=source_root)
    previous_index, previous_vectors = load_semantic_index(target, backend, model)
    # If the previous index used a different template, its vectors live in a
    # different subspace and cannot be reused even if content_hash matches.
    prev_template = normalize_text_template(
        (previous_index or {}).get("text_template", "none")
    )
    if prev_template != template:
        prev_map: dict[str, dict[str, Any]] = {}
    else:
        prev_map = _previous_vector_map(previous_index, previous_vectors)

    vectors: np.ndarray | None = None
    embed_positions: list[int] = []
    embed_batch: list[str] = []
    reused_count = 0

    for idx, item in enumerate(items):
        prev = prev_map.get(item["id"])
        if prev and prev["content_hash"] == item["content_hash"]:
            prev_vec = np.asarray(prev["vector"], dtype=np.float32)
            if vectors is None:
                vectors = np.zeros((len(items), prev_vec.shape[0]), dtype=np.float32)
            if prev_vec.shape[0] == vectors.shape[1]:
                vectors[idx] = prev_vec
                reused_count += 1
                continue

        embed_positions.append(idx)
        embed_batch.append(apply_passage_template(item["embedding_text"], template))

    if embed_batch:
        embedded = embed_texts(
            embed_batch, backend=backend, model=model, device=device, batch_size=batch_size
        )
        if embedded.ndim != 2:
            raise RuntimeError("Embedding backend returned invalid vector shape")

        if vectors is None:
            vectors = np.zeros((len(items), embedded.shape[1]), dtype=np.float32)
        elif vectors.shape[1] != embedded.shape[1]:
            # Model dimensions changed. Reinitialize and perform shape-safe reuse.
            vectors = np.zeros((len(items), embedded.shape[1]), dtype=np.float32)
            reused_count = 0
            for idx, item in enumerate(items):
                prev = prev_map.get(item["id"])
                if not prev or prev["content_hash"] != item["content_hash"]:
                    continue
                prev_vec = np.asarray(prev["vector"], dtype=np.float32)
                if prev_vec.shape[0] == embedded.shape[1]:
                    vectors[idx] = prev_vec
                    reused_count += 1

        for batch_idx, item_idx in enumerate(embed_positions):
            vectors[item_idx] = embedded[batch_idx]

    if vectors is None:
        vectors = np.zeros((len(items), 0), dtype=np.float32)

    index_payload = write_semantic_index(
        target=target,
        backend=backend,
        model=model,
        source_root=source_root,
        items=items,
        vectors=vectors,
        text_template=template,
    )

    prev_ids = {
        str(item.get("id", ""))
        for item in (previous_index or {}).get("items", [])
        if str(item.get("id", ""))
    }
    curr_ids = {item["id"] for item in items}

    return {
        "target": target,
        "backend": backend,
        "model": model,
        "dims": int(index_payload.get("dims", 0)),
        "item_count": len(items),
        "embedded_count": len(embed_positions),
        "reused_count": reused_count,
        "removed_count": len(prev_ids - curr_ids),
        "index_path": semantic_index_path(target, backend, model).as_posix(),
        "vectors_path": semantic_vectors_path(target, backend, model).as_posix(),
        "source_root": source_root.as_posix(),
        "built_at": index_payload.get("built_at", ""),
    }


def load_semantic_manifest() -> dict[str, Any]:
    manifest_path = get_config().semantic_manifest_path
    if not manifest_path.is_file():
        return {"version": 1, "updated": "", "targets": {}}
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"version": 1, "updated": "", "targets": {}}

    if not isinstance(payload, dict):
        return {"version": 1, "updated": "", "targets": {}}
    payload.setdefault("targets", {})
    return payload


def notes_newer_than_index(target: str = "ledger") -> list[str]:
    """Return note paths modified after the semantic index was last built.

    In ``semantic_hybrid`` the candidate pool is drawn from the embedding index
    first, so a note that is not embedded never enters it — lexical overlap
    cannot rescue it. The quality cliff is bimodal, not gradual: the note is
    simply unreachable until the index is rebuilt. That makes an
    import-then-query look like "the import did nothing", which is the wrong
    conclusion. Cheap enough to check on every query (one stat per note).
    """
    from ledger.config import get_config

    manifest = load_semantic_manifest()
    entry = ((manifest.get("targets") or {}).get(target) or {}).get("latest") or {}
    built_at = entry.get("built_at")
    if not built_at:
        return []
    try:
        built = dt.datetime.fromisoformat(str(built_at).replace("Z", "+00:00"))
    except ValueError:
        return []

    notes_dir = Path(get_config().ledger_notes_dir)
    if not notes_dir.is_dir():
        return []
    stale: list[str] = []
    # Only the folders the index actually embeds. Scanning every folder made
    # inbox and archive notes - which no rebuild will ever embed - trip the
    # warning permanently, so it cried wolf on every cron ingest summary.
    for note in collect_ledger_notes():
        try:
            mtime = dt.datetime.fromtimestamp(note.stat().st_mtime, tz=dt.timezone.utc)
        except OSError:
            continue
        if mtime > built:
            stale.append(str(note.relative_to(notes_dir)))
    return sorted(stale)


def write_semantic_manifest(manifest: dict[str, Any]) -> None:
    manifest_path = get_config().semantic_manifest_path
    ensure_parent(manifest_path)
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def build_indices(
    target: str,
    backend: str,
    model: str | None = None,
    source_root: Path | None = None,
    write_manifest: bool = True,
    text_template: str | None = None,
    device: str | None = None,
    batch_size: int | None = None,
) -> dict[str, Any]:
    backend = str(backend or "").strip().lower()
    if backend not in SUPPORTED_BACKENDS:
        raise ValueError(f"Unsupported embedding backend: {backend}")
    if backend == "openai":
        ensure_openai_api_key()

    target = str(target or "").strip().lower()
    if target not in SUPPORTED_TARGETS:
        raise ValueError(f"Unsupported target: {target}")

    cfg = get_config()
    resolved_model = configured_model_for_backend(backend, model)
    resolved_source_root = Path(source_root or cfg.source_notes_dir).expanduser().resolve()
    resolved_template = normalize_text_template(
        text_template if text_template is not None else getattr(cfg, "embed_text_template", "none")
    )

    targets = ["ledger", "source"] if target == "both" else [target]
    results: list[dict[str, Any]] = []

    for current_target in targets:
        current_root = corpus_root_for_target(current_target, source_root=resolved_source_root)
        result = _rebuild_target_index(
            target=current_target,
            backend=backend,
            model=resolved_model,
            source_root=current_root,
            text_template=resolved_template,
            device=device,
            batch_size=batch_size,
        )
        results.append(result)

    if write_manifest:
        manifest = load_semantic_manifest()
        manifest["version"] = 1
        manifest["updated"] = now_iso()
        targets_payload = manifest.setdefault("targets", {})

        for result in results:
            target_name = result["target"]
            targets_payload.setdefault(target_name, {})
            model_key = f"{result['backend']}__{sanitize_model_key(result['model'])}"
            targets_payload[target_name][model_key] = {
                "backend": result["backend"],
                "model": result["model"],
                "dims": result["dims"],
                "item_count": result["item_count"],
                "embedded_count": result["embedded_count"],
                "reused_count": result["reused_count"],
                "removed_count": result["removed_count"],
                "source_root": result["source_root"],
                "index_path": result["index_path"],
                "vectors_path": result["vectors_path"],
                "built_at": result["built_at"],
            }
            targets_payload[target_name]["latest"] = {
                "backend": result["backend"],
                "model": result["model"],
                "built_at": result["built_at"],
            }

        # ponytail: no timeline entry - the manifest is a derived build artifact,
        # not a knowledge event. It was 28% of timeline volume and zero signal.
        write_semantic_manifest(manifest)

    return {
        "target": target,
        "backend": backend,
        "model": resolved_model,
        "results": results,
    }


def index_status(target: str) -> dict[str, Any]:
    target = str(target or "").strip().lower()
    if target not in SUPPORTED_TARGETS:
        raise ValueError(f"Unsupported target: {target}")

    targets = ["ledger", "source"] if target == "both" else [target]
    output: dict[str, Any] = {"target": target, "targets": {}}

    for current_target in targets:
        target_root = get_config().semantic_root / current_target
        entries = []
        if target_root.is_dir():
            for model_dir in sorted(path for path in target_root.iterdir() if path.is_dir()):
                index_path = model_dir / "index.json"
                vectors_path = model_dir / "vectors.npy"
                if not index_path.is_file() or not vectors_path.is_file():
                    continue
                try:
                    index_data = json.loads(index_path.read_text(encoding="utf-8"))
                    vectors = np.load(vectors_path, allow_pickle=False)
                    dims = (
                        int(vectors.shape[1])
                        if vectors.ndim == 2 and vectors.shape[0] > 0
                        else int(index_data.get("dims", 0))
                    )
                except Exception:
                    index_data = {}
                    dims = 0

                entries.append(
                    {
                        "name": model_dir.name,
                        "backend": str(index_data.get("backend", "")),
                        "model": str(index_data.get("model", "")),
                        "item_count": int(index_data.get("item_count", 0)),
                        "dims": dims,
                        "built_at": str(index_data.get("built_at", "")),
                        "index_path": index_path.as_posix(),
                        "vectors_path": vectors_path.as_posix(),
                    }
                )

        output["targets"][current_target] = entries

    return output


def clean_indices(
    target: str,
    *,
    write_manifest: bool = True,
) -> dict[str, Any]:
    target = str(target or "").strip().lower()
    if target not in SUPPORTED_TARGETS:
        raise ValueError(f"Unsupported target: {target}")

    targets = ["ledger", "source"] if target == "both" else [target]
    removed: list[str] = []

    for current_target in targets:
        path = get_config().semantic_root / current_target
        if path.exists():
            shutil.rmtree(path)
            removed.append(path.as_posix())

    # Removing the on-disk vectors leaves the manifest pointing at directories
    # that no longer exist. Prune the cleaned targets so `embed status` and the
    # manifest stay consistent with what's actually on disk.
    manifest_pruned: list[str] = []
    if write_manifest:
        manifest = load_semantic_manifest()
        targets_payload = manifest.get("targets", {})
        for current_target in targets:
            if targets_payload.pop(current_target, None) is not None:
                manifest_pruned.append(current_target)
        if manifest_pruned:
            manifest["version"] = 1
            manifest["updated"] = now_iso()
            write_semantic_manifest(manifest)

    return {"target": target, "removed": removed, "manifest_pruned": manifest_pruned}


def _normalize_rows(vectors: np.ndarray) -> np.ndarray:
    if vectors.size == 0:
        return vectors
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return vectors / norms


def _cosine_scores(vectors: np.ndarray, query_vector: np.ndarray) -> np.ndarray:
    if vectors.size == 0:
        return np.zeros((0,), dtype=np.float32)
    q = np.asarray(query_vector, dtype=np.float32)
    if q.ndim != 1:
        q = q.reshape(-1)
    q_norm = np.linalg.norm(q)
    if q_norm == 0:
        return np.zeros((vectors.shape[0],), dtype=np.float32)
    q = q / q_norm
    matrix = _normalize_rows(np.asarray(vectors, dtype=np.float32))
    return matrix @ q


def _validate_semantic_search_inputs(
    target: str,
    backend: str,
    allow_api_on_source: bool,
) -> tuple[str, str]:
    backend = str(backend or "").strip().lower()
    target = str(target or "").strip().lower()

    if backend not in SUPPORTED_BACKENDS:
        raise ValueError(f"Unsupported embedding backend: {backend}")
    if target not in ("ledger", "source"):
        raise ValueError(f"Unsupported semantic search target: {target}")

    if target == "source" and backend == "openai" and not allow_api_on_source:
        raise RuntimeError(
            "OpenAI backend for source discovery is blocked by default. "
            "Pass --allow-api-on-source to confirm intentional externalization."
        )

    return target, backend


def semantic_score_map(
    query: str,
    target: str,
    backend: str,
    model: str | None = None,
    source_root: Path | None = None,
    allow_api_on_source: bool = False,
    include_archive: bool = False,
) -> dict[str, Any]:
    """Cosine scores for *query* against a target index.

    Superseded notes are indexed for ``--as-of`` reads only. Everyone else
    (``embed search``, which YAAMS uses for promotion dedup; the contradiction
    scan's neighbour lookup) must not see them: an updated fact would dedup
    against its own archived predecessor, and every supersession would
    resurface as a conflict. So they are dropped unless *include_archive*.
    """
    del source_root  # Reserved for future target-specific query-time checks.

    target, backend = _validate_semantic_search_inputs(target, backend, allow_api_on_source)
    if backend == "openai":
        ensure_openai_api_key()
    resolved_model = configured_model_for_backend(backend, model)

    index_data, vectors = load_semantic_index(target, backend, resolved_model)
    if index_data is None or vectors is None:
        return {
            "available": False,
            "reason": "missing_index",
            "target": target,
            "backend": backend,
            "model": resolved_model,
            "index_built_at": "",
            "results": [],
            "score_by_id": {},
            "score_by_rel_path": {},
        }

    index_template = normalize_text_template(index_data.get("text_template", "none"))
    query_vector = embed_query_text(
        query,
        backend=backend,
        model=resolved_model,
        text_template=index_template,
    )
    if query_vector.ndim != 2 or query_vector.shape[0] == 0:
        return {
            "available": False,
            "reason": "empty_query_vector",
            "target": target,
            "backend": backend,
            "model": resolved_model,
            "index_built_at": "",
            "results": [],
            "score_by_id": {},
            "score_by_rel_path": {},
        }

    scores = _cosine_scores(vectors, query_vector[0])
    items = index_data.get("items", [])

    ranked_rows = sorted(
        range(min(len(items), scores.shape[0])),
        key=lambda idx: float(scores[idx]),
        reverse=True,
    )

    results: list[dict[str, Any]] = []
    score_by_id: dict[str, float] = {}
    score_by_rel_path: dict[str, float] = {}

    for idx in ranked_rows:
        item = dict(items[idx])
        if not include_archive and str(item.get("rel_path", "")).startswith(ARCHIVE_REL_PREFIX):
            continue
        cosine = float(scores[idx])
        item["cosine_similarity"] = cosine
        results.append(item)

        item_id = str(item.get("id", ""))
        rel_path = str(item.get("rel_path", ""))
        if item_id:
            score_by_id[item_id] = cosine
        if rel_path:
            score_by_rel_path[rel_path] = cosine

    return {
        "available": True,
        "target": target,
        "backend": backend,
        "model": resolved_model,
        "index_built_at": str(index_data.get("built_at", "")),
        "index_item_count": int(index_data.get("item_count", 0)),
        "results": results,
        "score_by_id": score_by_id,
        "score_by_rel_path": score_by_rel_path,
    }


def semantic_search(
    query: str,
    target: str,
    backend: str,
    model: str | None = None,
    limit: int = 20,
    source_root: Path | None = None,
    allow_api_on_source: bool = False,
) -> dict[str, Any]:
    payload = semantic_score_map(
        query=query,
        target=target,
        backend=backend,
        model=model,
        source_root=source_root,
        allow_api_on_source=allow_api_on_source,
    )

    if not payload.get("available"):
        return payload

    top_limit = max(1, int(limit))
    payload["results"] = payload["results"][:top_limit]
    return payload
