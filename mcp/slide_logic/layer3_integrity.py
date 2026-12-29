"""Layer 3: Pre-release deck integrity & reference closure gate.

Pure deterministic Python stdlib only — zero ML imports and zero numpy dependency
(0-second startup).

Enforces 6 exact static release-gate rules:
  1. `INT_DUPLICATE_SLIDE_ID`: blank, `None`, or duplicate `slide_id`.
  2. `INT_UNRESOLVED_PLACEHOLDER`: linguistically anchored unresolved markers
     (`[TBD: ...]`, standalone `TBD`/`FIXME`/`XXX`/`TODO`, `未定`, `要確認`, `仮値`,
     `20XX年`/`XX万円`/`XX%`, `??%`/`???`, `Lorem ipsum`) across all text fields.
  3. `INT_BROKEN_REFERENCE`: blank, `None`, self, or missing-target `references[]`.
  4. `INT_ORPHAN_APPENDIX`: any `role == "appendix"` slide unreachable via BFS from
     `role == "main"` slides.
  5. `INT_MISSING_DATA_PROVENANCE`: missing `Chart` unit/source (strict non-empty,
     non-placeholder check), optional `Matrix` source (`require_matrix_source=True`),
     or missing/placeholder `AssetSlot` reference across the full recursive AST.
  6. `INT_UNDEFINED_GLOSSARY_TERM`: explicit `terms_used[]` entries absent from the
     normalized glossary (`list[str]`, `list[dict]`, or `dict[str, Any]` with aliases).
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import deque
from pathlib import Path
from typing import Any, Iterator

# Linguistically anchored placeholder patterns (avoid triggering on ordinary prose)
PLACEHOLDER_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "bracket_marker",
        re.compile(
            r"[\[\［【]\s*(?:TBD|TODO|FIXME|XXX|要確認|未定|仮値)(?:\s*[:：][^\]］】]*)?[\]］】]",
            re.IGNORECASE,
        ),
    ),
    (
        "standalone_en_marker",
        re.compile(r"(?<![A-Za-z0-9_])(?:TBD|FIXME|XXX)(?![A-Za-z0-9_])"),
    ),
    (
        "standalone_todo",
        re.compile(
            r"(?<![A-Za-z0-9_])TODO(?![A-Za-z0-9_]|(?:リスト|管理|アプリ|機能|一覧|項目|ツール|ボード))"
        ),
    ),
    (
        "ja_mitei",
        re.compile(r"未定(?![義着乗])"),
    ),
    (
        "ja_youkakunin",
        re.compile(r"(?<![重概必所主簡大])要確認"),
    ),
    (
        "ja_karichi",
        re.compile(r"仮値"),
    ),
    (
        "dummy_xx_number",
        re.compile(
            r"(?<![A-Za-z])(?:20)?XX\s*(?:%|％|円|万円|億円|兆円|ドル|pt|件|名|社|年|ヶ月|か月|時間)"
        ),
    ),
    (
        "dummy_question_marks",
        re.compile(r"(?:\?\?+\s*(?:%|％|円|万円|億円|件|名|社)|\?\?\?+)"),
    ),
    (
        "lorem_ipsum",
        re.compile(r"\blorem\s+ipsum\b", re.IGNORECASE),
    ),
)

_PURE_PLACEHOLDER_SOURCE_RE = re.compile(
    r"^\s*(?:[\[\［【]\s*(?:TBD|TODO|FIXME|XXX|要確認|未定|仮値)[^\]］】]*[\]］】]|TBD|TODO|FIXME|XXX|要確認|未定|仮値|\?+)\s*$",
    re.IGNORECASE,
)

_SKIP_TEXT_KEYS: frozenset[str] = frozenset({
    "slide_id",
    "role",
    "type",
    "asset_ref",
    "status",
    "references",
    "terms_used",
})


def _match_placeholder(text: str) -> tuple[str, str] | None:
    for pname, pat in PLACEHOLDER_PATTERNS:
        m = pat.search(text)
        if m:
            return pname, m.group(0)
    return None


def _is_meaningful_source(val: Any) -> bool:
    if not isinstance(val, str):
        return False
    s = val.strip()
    if not s:
        return False
    if _PURE_PLACEHOLDER_SOURCE_RE.match(s):
        return False
    return True


def _slide_has_valid_source(sl: dict[str, Any]) -> bool:
    if _is_meaningful_source(sl.get("footnote")):
        return True
    srcs = sl.get("sources")
    if isinstance(srcs, list):
        return any(_is_meaningful_source(s) for s in srcs)
    if isinstance(srcs, str):
        return _is_meaningful_source(srcs)
    return False


def _walk_all_dicts(node: Any) -> Iterator[dict[str, Any]]:
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from _walk_all_dicts(v)
    elif isinstance(node, list):
        for item in node:
            yield from _walk_all_dicts(item)


def _iter_texts(obj: Any) -> Iterator[str]:
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if k in _SKIP_TEXT_KEYS:
                continue
            yield from _iter_texts(v)
    elif isinstance(obj, list):
        for item in obj:
            yield from _iter_texts(item)


def _norm_term(s: Any) -> str:
    nfkc = unicodedata.normalize("NFKC", str(s))
    collapsed = re.sub(r"\s+", " ", nfkc.replace("\u3000", " ").strip())
    cjk_tight = re.sub(
        r"(?<=[\u3040-\u30FF\u4E00-\u9FFF])\s+(?=[\u3040-\u30FF\u4E00-\u9FFF])",
        "",
        collapsed,
    )
    return cjk_tight.casefold()


def _normalize_glossary(glossary: list[Any] | dict[str, Any] | None) -> set[str]:
    out: set[str] = set()
    if glossary is None:
        return out
    if isinstance(glossary, list):
        for item in glossary:
            if isinstance(item, str) and item.strip():
                out.add(_norm_term(item))
            elif isinstance(item, dict):
                t = item.get("term") or item.get("name")
                if t:
                    out.add(_norm_term(t))
                for al in item.get("aliases") or []:
                    if al:
                        out.add(_norm_term(al))
    elif isinstance(glossary, dict):
        if "terms" in glossary and isinstance(glossary["terms"], (list, dict)):
            out.update(_normalize_glossary(glossary["terms"]))
        for k, v in glossary.items():
            if k == "terms" and isinstance(v, (list, dict)):
                continue
            if k and str(k).strip():
                out.add(_norm_term(k))
            if isinstance(v, dict):
                for al in v.get("aliases") or []:
                    if al:
                        out.add(_norm_term(al))
    return out


def _load_glossary_file(glossary_path: str) -> dict[str, Any] | list[Any] | None:
    p = Path(glossary_path).expanduser()
    if not p.exists():
        return None
    raw = json.loads(p.read_text(encoding="utf-8"))
    if isinstance(raw, (dict, list)):
        return raw
    return None


def audit_deck_integrity(
    slides: list[dict[str, Any]],
    glossary: list[Any] | dict[str, Any] | None = None,
    glossary_path: str | None = None,
    require_chart_unit: bool = True,
    require_chart_source: bool = True,
    require_matrix_source: bool = False,
) -> dict[str, Any]:
    """Run exact pre-release static integrity checks across a slide deck."""
    norm_glossary = _normalize_glossary(glossary)
    if glossary_path:
        loaded = _load_glossary_file(glossary_path)
        norm_glossary.update(_normalize_glossary(loaded))

    violations: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    all_ids: list[str] = []
    id_to_role: dict[str, str] = {}
    adj: dict[str, list[str]] = {}

    # Pass 1: ID uniqueness & blank/None check
    for idx, sl in enumerate(slides):
        raw_id = sl.get("slide_id")
        sid = str(raw_id).strip() if raw_id is not None else ""
        if not sid:
            violations.append({
                "code": "INT_DUPLICATE_SLIDE_ID",
                "slide_index": idx,
                "detail": "blank_or_none_slide_id",
            })
            continue
        if sid in seen_ids:
            violations.append({
                "code": "INT_DUPLICATE_SLIDE_ID",
                "slide_id": sid,
                "detail": "duplicate_slide_id",
            })
        else:
            seen_ids.add(sid)
            all_ids.append(sid)
            id_to_role[sid] = str(sl.get("role", "main")).strip().lower()
            adj[sid] = []

    # Pass 2: Placeholders, references, provenance, glossary
    for idx, sl in enumerate(slides):
        raw_id = sl.get("slide_id")
        sid = str(raw_id).strip() if raw_id is not None and str(raw_id).strip() else f"<idx:{idx}>"

        for text in _iter_texts(sl):
            hit = _match_placeholder(text)
            if hit:
                violations.append({
                    "code": "INT_UNRESOLVED_PLACEHOLDER",
                    "slide_id": sid,
                    "pattern": hit[0],
                    "match": hit[1],
                })
                break

        for ref in sl.get("references") or []:
            r = str(ref).strip() if ref is not None else ""
            if not r:
                violations.append({
                    "code": "INT_BROKEN_REFERENCE",
                    "slide_id": sid,
                    "target": str(ref),
                    "detail": "blank_reference",
                })
            elif r == sid:
                violations.append({
                    "code": "INT_BROKEN_REFERENCE",
                    "slide_id": sid,
                    "target": r,
                    "detail": "self_reference",
                })
            elif r not in seen_ids:
                violations.append({
                    "code": "INT_BROKEN_REFERENCE",
                    "slide_id": sid,
                    "target": r,
                    "detail": "missing_target",
                })
            elif sid in adj:
                adj[sid].append(r)

        slide_has_source = _slide_has_valid_source(sl)
        for nd in _walk_all_dicts(sl.get("body")):
            nt = nd.get("type")
            if nt == "Chart":
                has_unit = bool(str(nd.get("unit") or nd.get("y_unit") or "").strip())
                has_source = _is_meaningful_source(nd.get("source")) or slide_has_source
                if require_chart_unit and not has_unit:
                    violations.append({
                        "code": "INT_MISSING_DATA_PROVENANCE",
                        "slide_id": sid,
                        "node": "Chart",
                        "detail": "missing_unit",
                    })
                if require_chart_source and not has_source:
                    violations.append({
                        "code": "INT_MISSING_DATA_PROVENANCE",
                        "slide_id": sid,
                        "node": "Chart",
                        "detail": "missing_source",
                    })
            elif nt == "Matrix" and require_matrix_source:
                has_source = _is_meaningful_source(nd.get("source")) or slide_has_source
                if not has_source:
                    violations.append({
                        "code": "INT_MISSING_DATA_PROVENANCE",
                        "slide_id": sid,
                        "node": "Matrix",
                        "detail": "missing_source",
                    })
            elif nt == "AssetSlot":
                aref = str(nd.get("asset_ref") or "").strip()
                status = str(nd.get("status") or "").strip().lower()
                if (
                    not aref
                    or status == "missing"
                    or bool(re.search(r"(?:TBD|TODO|FIXME|PLACEHOLDER)", aref, re.IGNORECASE))
                ):
                    violations.append({
                        "code": "INT_MISSING_DATA_PROVENANCE",
                        "slide_id": sid,
                        "node": "AssetSlot",
                        "detail": "missing_or_placeholder_asset",
                    })

        for term in sl.get("terms_used") or []:
            if _norm_term(term) not in norm_glossary:
                violations.append({
                    "code": "INT_UNDEFINED_GLOSSARY_TERM",
                    "slide_id": sid,
                    "term": term,
                })

    # Pass 3: Cycle-safe BFS reachability from role=="main"
    main_roots = [sid for sid in all_ids if id_to_role.get(sid) == "main"]
    visited: set[str] = set(main_roots)
    q: deque[str] = deque(main_roots)
    while q:
        cur = q.popleft()
        for nxt in adj.get(cur, ()):
            if nxt not in visited:
                visited.add(nxt)
                q.append(nxt)

    orphan_appendix_ids: list[str] = []
    appendix_count = 0
    for sid in all_ids:
        if id_to_role.get(sid) == "appendix":
            appendix_count += 1
            if sid not in visited:
                orphan_appendix_ids.append(sid)
                violations.append({
                    "code": "INT_ORPHAN_APPENDIX",
                    "slide_id": sid,
                })

    issue_codes = sorted({v["code"] for v in violations})
    return {
        "verdict": "PASS" if not violations else "FAIL",
        "issue_codes": issue_codes,
        "violations": violations,
        "summary": {
            "total_slides": len(slides),
            "main_count": len(main_roots),
            "appendix_count": appendix_count,
            "reachable_count": len(visited),
            "orphan_appendix_ids": orphan_appendix_ids,
            "blocker_count": len(violations),
        },
    }
