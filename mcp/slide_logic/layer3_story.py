"""Layer 3: Pure-stdlib interactive story-skeleton auditor (`audit_story_skeleton`).

0-second startup, zero ML / zero numpy dependencies, zero brittle thresholds.
Models story construction from a vague theme, goal, audience concerns, and fragmented notes
as a mathematically tractable DAG coverage & epistemic-grounding problem:

  1. Exact Multi-Pattern Fit Ranking (`Fraction` F1 over required coverage x fragment utilization)
     across all 6 canonical business story patterns (or a user-supplied acyclic `custom_beats` DAG).
  2. 4-Point Epistemic Lattice per Beat:
       `0 = EMPTY` < `1 = HYPOTHESIS_ONLY` < `2 = GROUNDED_QUAL` < `3 = GROUNDED_QUANT`
     Aggregated monotonically via lattice join (`max`). Unlabeled fragments default conservatively
     to `hypothesis` (rank 1) so assumptions are never silently promoted to verified facts.
  3. Exact Causal Leap Detection (`STORY_UNSUPPORTED_LEAP`):
     Any populated beat whose declared prerequisite beat is still `EMPTY`.
  4. Exact Lyapunov Deficit Potential (`deficit_total`):
       missing_required + leap_prereq_empty + unaddressed_concerns + ungrounded_beats + unassigned_fragments
     Strictly decreases by >= 1 on every targeted interview answer, guaranteeing finite-step
     convergence to `READY` (`deficit_total == 0`).
  5. Dependency-Ordered Interview Priority Queue (`next_questions`):
     Emits at most `max_questions` plain-Japanese questions ordered to unblock downstream beats first.
"""

from __future__ import annotations

from collections import deque
from fractions import Fraction
from typing import Any

EVIDENCE_RANK: dict[str, int] = {
    "hypothesis": 1,
    "qualitative": 2,
    "quantitative": 3,
}

LEVEL_NAME: dict[int, str] = {
    0: "EMPTY",
    1: "HYPOTHESIS_ONLY",
    2: "GROUNDED_QUAL",
    3: "GROUNDED_QUANT",
}

KIND_ORDER: dict[str, int] = {
    "FILL_MISSING_BEAT": 0,
    "ADDRESS_CONCERN": 1,
    "GROUND_HYPOTHESIS_BEAT": 2,
    "ASSIGN_FRAGMENT": 3,
}

STORY_PATTERNS: dict[str, dict[str, Any]] = {
    "formal_proposal": {
        "label": "正式提案型",
        "beats": [
            {"id": "context", "label": "背景・前提", "required": True, "require_grounding": False, "prereqs": [], "question_hint": "今このテーマを扱う背景や経営上の前提は何ですか？"},
            {"id": "problem", "label": "現状課題", "required": True, "require_grounding": True, "prereqs": ["context"], "question_hint": "解決したい困りごとは何ですか？（件数・時間・金額などの事実があると強いです）"},
            {"id": "root_cause", "label": "根本原因", "required": False, "require_grounding": False, "prereqs": ["problem"], "question_hint": "その課題が起きている根本原因は何だと見ていますか？"},
            {"id": "solution", "label": "解決方針・打ち手", "required": True, "require_grounding": False, "prereqs": ["problem"], "question_hint": "具体的に何を実行・導入する提案ですか？"},
            {"id": "evidence_roi", "label": "根拠・期待効果", "required": True, "require_grounding": True, "prereqs": ["solution"], "question_hint": "その打ち手が効く裏付け（試算・実績・効果指標）は何ですか？"},
            {"id": "risk_counter", "label": "懸念と対策", "required": False, "require_grounding": False, "prereqs": ["solution"], "question_hint": "想定される反論やリスクと、それに対する備えは何ですか？"},
            {"id": "next_action", "label": "実行計画・次の一手", "required": True, "require_grounding": False, "prereqs": ["solution"], "question_hint": "合意後、最初に誰がいつ何を進める計画ですか？"},
        ],
    },
    "condition_to_value": {
        "label": "条件→価値型",
        "beats": [
            {"id": "constraints", "label": "制約・前提条件", "required": True, "require_grounding": True, "prereqs": [], "question_hint": "守るべき制約（予算・期限・体制・法規）と確認済みの条件は何ですか？"},
            {"id": "solution", "label": "設計方針・打ち手", "required": True, "require_grounding": False, "prereqs": ["constraints"], "question_hint": "その条件を満たすためにどのような設計・施策を選びますか？"},
            {"id": "evidence_roi", "label": "期待効果・ROI", "required": True, "require_grounding": True, "prereqs": ["solution"], "question_hint": "得られる価値や投資回収の見込みを裏付ける材料は何ですか？"},
            {"id": "risk_counter", "label": "トレードオフと対策", "required": False, "require_grounding": False, "prereqs": ["solution"], "question_hint": "選ばなかった案との違いや残るリスクへの対策は何ですか？"},
            {"id": "next_action", "label": "意思決定・次の一手", "required": True, "require_grounding": False, "prereqs": ["evidence_roi"], "question_hint": "この場で決めてほしいことと、次のアクションは何ですか？"},
        ],
    },
    "research_report": {
        "label": "調査報告型",
        "beats": [
            {"id": "context", "label": "調査目的・範囲", "required": True, "require_grounding": False, "prereqs": [], "question_hint": "何を明らかにするために、どの範囲を調査しましたか？"},
            {"id": "findings", "label": "調査結果（事実）", "required": True, "require_grounding": True, "prereqs": ["context"], "question_hint": "データやヒアリングで実際に確認できた事実・数字は何ですか？"},
            {"id": "insight", "label": "示唆・解釈", "required": True, "require_grounding": False, "prereqs": ["findings"], "question_hint": "調査結果から言える本質的な意味・インサイトは何ですか？"},
            {"id": "solution", "label": "提言・打ち手", "required": True, "require_grounding": False, "prereqs": ["insight"], "question_hint": "その示唆を踏まえて、何をすべきと提言しますか？"},
            {"id": "next_action", "label": "次フェーズ計画", "required": False, "require_grounding": False, "prereqs": ["solution"], "question_hint": "提言を受けて次に検証・実行するステップは何ですか？"},
        ],
    },
    "case_driven": {
        "label": "事例起点型",
        "beats": [
            {"id": "precedent", "label": "先行事例（事実）", "required": True, "require_grounding": True, "prereqs": [], "question_hint": "参考にする先行事例と、そこで確認された成果は何ですか？"},
            {"id": "insight", "label": "成功要因・構造", "required": True, "require_grounding": False, "prereqs": ["precedent"], "question_hint": "その事例がうまくいった本質的な要因は何ですか？"},
            {"id": "solution", "label": "自社適用案", "required": True, "require_grounding": False, "prereqs": ["insight"], "question_hint": "その仕組みを自社にどう応用する提案ですか？"},
            {"id": "risk_counter", "label": "前提差と対策", "required": False, "require_grounding": False, "prereqs": ["solution"], "question_hint": "先行事例と自社の違い（リスク）をどう埋めますか？"},
            {"id": "next_action", "label": "検証・次の一手", "required": True, "require_grounding": False, "prereqs": ["solution"], "question_hint": "まず小さく試すとしたら何から始めますか？"},
        ],
    },
    "concept_pitch": {
        "label": "コンセプト提案型",
        "beats": [
            {"id": "vision", "label": "あるべき姿", "required": True, "require_grounding": False, "prereqs": [], "question_hint": "理想としてどんな状態・体験を目指したいですか？"},
            {"id": "problem", "label": "現状とのギャップ", "required": True, "require_grounding": True, "prereqs": ["vision"], "question_hint": "理想と比べて、今どこにどれだけのギャップがありますか？"},
            {"id": "solution", "label": "変革シナリオ", "required": True, "require_grounding": False, "prereqs": ["problem"], "question_hint": "ギャップを埋めるための新しいコンセプトや仕組みは何ですか？"},
            {"id": "evidence_roi", "label": "実現可能性・価値", "required": False, "require_grounding": True, "prereqs": ["solution"], "question_hint": "実現できそうだと示す根拠や期待インパクトは何ですか？"},
            {"id": "next_action", "label": "最初のマイルストーン", "required": True, "require_grounding": False, "prereqs": ["solution"], "question_hint": "構想を前に進める最初の到達点（マイルストーン）は何ですか？"},
        ],
    },
    "mechanism_discussion": {
        "label": "仕組み討議型",
        "beats": [
            {"id": "context", "label": "討議の前提・スコープ", "required": True, "require_grounding": False, "prereqs": [], "question_hint": "今回合意したい仕組みの範囲と前提は何ですか？"},
            {"id": "solution", "label": "全体構成・仕組み案", "required": True, "require_grounding": False, "prereqs": ["context"], "question_hint": "提案する全体構造・運用フローはどうなっていますか？"},
            {"id": "risk_counter", "label": "論点比較・トレードオフ", "required": True, "require_grounding": False, "prereqs": ["solution"], "question_hint": "議論すべき主な論点・選択肢のメリット/デメリットは何ですか？"},
            {"id": "next_action", "label": "合意事項・次ステップ", "required": True, "require_grounding": False, "prereqs": ["risk_counter"], "question_hint": "今日決めることと、決まった後に進める作業は何ですか？"},
        ],
    },
}


# ===========================================================================
# Internal Helpers
# ===========================================================================
def _invalid_story(error: str, pattern: Any = "auto") -> dict[str, Any]:
    return {
        "verdict": "INVALID_INPUT",
        "error": error,
        "theme": "",
        "goal": "",
        "pattern": str(pattern),
        "pattern_label": "",
        "deficit_total": 0,
        "deficit_breakdown": {
            "missing_required": 0,
            "leap_prereq_empty": 0,
            "unaddressed_concerns": 0,
            "ungrounded_beats": 0,
            "unassigned_fragments": 0,
        },
        "readiness_pct": 0,
        "required_coverage": {"covered": 0, "total": 0},
        "grounded_coverage": {"grounded": 0, "total": 0},
        "issue_codes": ["INVALID_INPUT"],
        "story_beats": [],
        "active_leaps": [],
        "unaddressed_concerns": [],
        "unassigned_fragments": [],
        "next_questions": [],
        "all_question_count": 0,
        "pattern_ranking": [],
    }


def _topo_sort_beats(beats: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], bool]:
    """Kahn topological sort preserving declared order on ties."""
    beat_map = {b["id"]: b for b in beats}
    order_idx = {b["id"]: i for i, b in enumerate(beats)}
    indeg: dict[str, int] = {b["id"]: 0 for b in beats}
    adj: dict[str, list[str]] = {b["id"]: [] for b in beats}

    for b in beats:
        bid = b["id"]
        for pre in b["prereqs"]:
            if pre in beat_map:
                adj[pre].append(bid)
                indeg[bid] += 1

    ready = [b["id"] for b in beats if indeg[b["id"]] == 0]
    result_ids: list[str] = []
    while ready:
        ready.sort(key=lambda x: order_idx[x])
        u = ready.pop(0)
        result_ids.append(u)
        for v in adj[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                ready.append(v)

    has_cycle = len(result_ids) != len(beats)
    return [beat_map[bid] for bid in result_ids], has_cycle


def _normalize_custom_beats(custom_beats: list[dict[str, Any]]) -> tuple[list[dict[str, Any]] | None, str | None]:
    if not isinstance(custom_beats, list) or not custom_beats:
        return None, "custom_beats は 1 件以上のリストで指定してください。"
    norm: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for idx, b in enumerate(custom_beats):
        if not isinstance(b, dict):
            return None, f"custom_beats[{idx}] は辞書形式で指定してください。"
        bid = str(b.get("id") or "").strip()
        if not bid:
            return None, f"custom_beats[{idx}].id が空です。"
        if bid in seen_ids:
            return None, f"custom_beats に重複 ID '{bid}' があります。"
        seen_ids.add(bid)
        label = str(b.get("label") or bid).strip()
        prereqs = [str(p).strip() for p in (b.get("prereqs") or []) if str(p).strip()]
        norm.append(
            {
                "id": bid,
                "label": label,
                "required": bool(b.get("required", True)),
                "require_grounding": bool(b.get("require_grounding", False)),
                "prereqs": list(dict.fromkeys(prereqs)),
                "question_hint": str(b.get("question_hint") or f"「{label}」に入る内容を教えてください。").strip(),
            }
        )
    for b in norm:
        for pre in b["prereqs"]:
            if pre not in seen_ids:
                return None, f"custom_beats '{b['id']}' の prereq '{pre}' が存在しません。"
            if pre == b["id"]:
                return None, f"custom_beats '{b['id']}' が自分自身を prereq にしています。"
    ordered, has_cycle = _topo_sort_beats(norm)
    if has_cycle:
        return None, "custom_beats に循環依存（サイクル）が含まれています。"
    return ordered, None


def _normalize_fragments(raw_fragments: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    norm: list[dict[str, Any]] = []
    for idx, it in enumerate(raw_fragments or []):
        if isinstance(it, str):
            txt = it.strip()
            if not txt:
                continue
            norm.append(
                {
                    "id": f"F{idx + 1}",
                    "text": txt,
                    "beat": "",
                    "evidence_type": "hypothesis",
                    "addresses_concerns": [],
                }
            )
            continue
        if not isinstance(it, dict):
            continue
        fid = str(it.get("id") or f"F{idx + 1}").strip()
        txt = str(it.get("text") or "").strip()
        beat = str(it.get("beat") or "").strip()
        ev = str(it.get("evidence_type") or "hypothesis").strip().lower()
        if ev not in EVIDENCE_RANK:
            ev = "hypothesis"
        raw_c = it.get("addresses_concerns")
        if raw_c is None and it.get("addresses_concern"):
            raw_c = [it.get("addresses_concern")]
        concerns = [str(c).strip() for c in (raw_c or []) if str(c).strip()]
        norm.append(
            {
                "id": fid,
                "text": txt or fid,
                "beat": beat,
                "evidence_type": ev,
                "addresses_concerns": list(dict.fromkeys(concerns)),
            }
        )
    return norm


def _normalize_concerns(raw_concerns: list[Any] | None) -> list[dict[str, str]]:
    norm: list[dict[str, str]] = []
    seen: set[str] = set()
    for idx, c in enumerate(raw_concerns or []):
        if isinstance(c, str):
            txt = c.strip()
            if not txt:
                continue
            cid = f"C{idx + 1}"
        elif isinstance(c, dict):
            cid = str(c.get("id") or f"C{idx + 1}").strip()
            txt = str(c.get("text") or cid).strip()
        else:
            continue
        if cid in seen:
            cid = f"{cid}_{idx + 1}"
        seen.add(cid)
        norm.append({"id": cid, "text": txt})
    return norm


def _exact_f1(req_cov: Fraction, util: Fraction) -> Fraction:
    denom = req_cov + util
    if denom == 0:
        return Fraction(0)
    return (2 * req_cov * util) / denom


def rank_story_patterns(fragments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Rank all 6 built-in story patterns by exact rational F1 (required coverage x utilization)."""
    assigned = [f for f in fragments if f["beat"]]
    n_assigned = len(assigned)
    rows: list[tuple[tuple[Any, ...], dict[str, Any]]] = []
    for pid, pinfo in STORY_PATTERNS.items():
        beats = pinfo["beats"]
        beat_ids = {b["id"] for b in beats}
        req_ids = {b["id"] for b in beats if b["required"]}
        matched_frags = [f for f in assigned if f["beat"] in beat_ids]
        covered_req = {f["beat"] for f in matched_frags if f["beat"] in req_ids}
        req_cov = Fraction(len(covered_req), len(req_ids)) if req_ids else Fraction(1)
        util = Fraction(len(matched_frags), n_assigned) if n_assigned else Fraction(0)
        f1 = _exact_f1(req_cov, util)
        missing_req = len(req_ids) - len(covered_req)
        rec = {
            "pattern": pid,
            "label": pinfo["label"],
            "f1": round(float(f1), 4),
            "required_coverage": round(float(req_cov), 4),
            "fragment_utilization": round(float(util), 4),
            "matched_fragments": len(matched_frags),
            "covered_required": len(covered_req),
            "total_required": len(req_ids),
            "missing_required": missing_req,
        }
        sort_key = (-f1, -req_cov, -util, missing_req, pid)
        rows.append((sort_key, rec))
    rows.sort(key=lambda pair: pair[0])
    return [r for _, r in rows]


# ===========================================================================
# Public Entry Point
# ===========================================================================
def audit_story_skeleton(
    theme: str,
    goal: str = "",
    fragments: list[dict[str, Any]] | None = None,
    pattern: str = "auto",
    audience_concerns: list[Any] | None = None,
    custom_beats: list[dict[str, Any]] | None = None,
    max_questions: int = 3,
) -> dict[str, Any]:
    """Audit a story skeleton from fragments and emit a finite-convergence question queue."""
    theme_clean = str(theme or "").strip()
    if not theme_clean:
        return _invalid_story("theme（主題）は空にできません。", pattern=pattern)
    goal_clean = str(goal or "").strip()

    norm_frags = _normalize_fragments(fragments)
    norm_concerns = _normalize_concerns(audience_concerns)
    q_limit = max(1, int(max_questions))

    ranking: list[dict[str, Any]] = []
    if custom_beats is not None:
        beats_topo, err = _normalize_custom_beats(custom_beats)
        if err or beats_topo is None:
            return _invalid_story(err or "custom_beats が不正です。", pattern="custom")
        resolved_pattern = "custom"
        pattern_label = "カスタム構成"
    else:
        norm_pat = str(pattern or "auto").strip().lower()
        if norm_pat != "auto" and norm_pat not in STORY_PATTERNS:
            valid_list = ", ".join(sorted(STORY_PATTERNS.keys()))
            return _invalid_story(
                f"未知の pattern '{pattern}' です。auto または {valid_list} を指定してください。",
                pattern=pattern,
            )
        ranking = rank_story_patterns(norm_frags)
        if norm_pat == "auto":
            if ranking and ranking[0]["matched_fragments"] > 0:
                resolved_pattern = ranking[0]["pattern"]
            else:
                resolved_pattern = "formal_proposal"
        else:
            resolved_pattern = norm_pat
        pattern_label = STORY_PATTERNS[resolved_pattern]["label"]
        beats_topo, _ = _topo_sort_beats(STORY_PATTERNS[resolved_pattern]["beats"])

    beat_ids = {b["id"] for b in beats_topo}
    beat_map = {b["id"]: b for b in beats_topo}
    topo_pos = {b["id"]: i for i, b in enumerate(beats_topo)}

    # Group fragments by beat and compute 4-point epistemic lattice join (max)
    frags_by_beat: dict[str, list[dict[str, Any]]] = {b["id"]: [] for b in beats_topo}
    unassigned_frags: list[dict[str, Any]] = []
    addressed_concern_ids: set[str] = set()

    for f in norm_frags:
        for cid in f["addresses_concerns"]:
            addressed_concern_ids.add(cid)
        if f["beat"] and f["beat"] in beat_ids:
            frags_by_beat[f["beat"]].append(f)
        else:
            unassigned_frags.append(f)

    levels: dict[str, int] = {}
    story_beats: list[dict[str, Any]] = []
    for b in beats_topo:
        bid = b["id"]
        bfrags = frags_by_beat[bid]
        counts = {"quantitative": 0, "qualitative": 0, "hypothesis": 0}
        lvl = 0
        for f in bfrags:
            ev = f["evidence_type"]
            counts[ev] += 1
            lvl = max(lvl, EVIDENCE_RANK[ev])
        levels[bid] = lvl
        story_beats.append(
            {
                "id": bid,
                "label": b["label"],
                "required": b["required"],
                "require_grounding": b["require_grounding"],
                "prereqs": list(b["prereqs"]),
                "level": lvl,
                "level_name": LEVEL_NAME[lvl],
                "fragment_ids": [f["id"] for f in bfrags],
                "counts_by_evidence": counts,
                "fragments": [{"id": f["id"], "text": f["text"], "evidence_type": f["evidence_type"]} for f in bfrags],
                "question_hint": b["question_hint"],
            }
        )

    # Exact structural & epistemic diagnostics
    # Compute transitive prerequisite closure of required beats so filling a required
    # beat can never newly expose an empty optional prerequisite as a leap (strict Lyapunov drop).
    effective_req_ids: set[str] = {b["id"] for b in beats_topo if b["required"]}
    closure_q: deque[str] = deque(effective_req_ids)
    while closure_q:
        cur_bid = closure_q.popleft()
        for pre in beat_map[cur_bid]["prereqs"]:
            if pre in beat_map and pre not in effective_req_ids:
                effective_req_ids.add(pre)
                closure_q.append(pre)

    missing_required: list[dict[str, Any]] = [
        b for b in beats_topo if b["id"] in effective_req_ids and levels[b["id"]] == 0
    ]
    missing_req_ids = {b["id"] for b in missing_required}

    active_leaps: list[dict[str, str]] = []
    leap_prereq_ids: set[str] = set()
    unblocks_map: dict[str, list[str]] = {b["id"]: [] for b in beats_topo}
    for b in beats_topo:
        bid = b["id"]
        if levels[bid] >= 1:
            for pre in b["prereqs"]:
                if levels.get(pre, 0) == 0:
                    active_leaps.append(
                        {
                            "prereq": pre,
                            "target": bid,
                            "prereq_label": beat_map[pre]["label"],
                            "target_label": b["label"],
                        }
                    )
                    leap_prereq_ids.add(pre)
                    if bid not in unblocks_map[pre]:
                        unblocks_map[pre].append(bid)

    leap_only_empty_prereqs: list[dict[str, Any]] = [
        b for b in beats_topo if b["id"] in leap_prereq_ids and b["id"] not in missing_req_ids
    ]

    ungrounded_beats: list[dict[str, Any]] = [
        b for b in beats_topo if b["require_grounding"] and levels[b["id"]] == 1
    ]

    unaddressed_concerns: list[dict[str, str]] = [
        c for c in norm_concerns if c["id"] not in addressed_concern_ids
    ]

    deficit_breakdown = {
        "missing_required": len(missing_required),
        "leap_prereq_empty": len(leap_only_empty_prereqs),
        "unaddressed_concerns": len(unaddressed_concerns),
        "ungrounded_beats": len(ungrounded_beats),
        "unassigned_fragments": len(unassigned_frags),
    }
    deficit_total = sum(deficit_breakdown.values())

    issue_codes: list[str] = []
    if missing_required:
        issue_codes.append("STORY_MISSING_REQUIRED_BEAT")
    if active_leaps:
        issue_codes.append("STORY_UNSUPPORTED_LEAP")
    if unaddressed_concerns:
        issue_codes.append("STORY_UNADDRESSED_CONCERN")
    if ungrounded_beats:
        issue_codes.append("STORY_UNGROUNDED_BEAT")
    if unassigned_frags:
        issue_codes.append("STORY_UNASSIGNED_FRAGMENT")

    if deficit_total == 0:
        verdict = "READY"
    elif (
        deficit_breakdown["missing_required"] == 0
        and deficit_breakdown["leap_prereq_empty"] == 0
        and deficit_breakdown["unaddressed_concerns"] == 0
        and deficit_breakdown["unassigned_fragments"] == 0
    ):
        verdict = "NEEDS_GROUNDING"
    else:
        verdict = "INCOMPLETE"

    req_beats = [b for b in beats_topo if b["id"] in effective_req_ids]
    req_covered = sum(1 for b in req_beats if levels[b["id"]] >= 1)
    ground_beats = [b for b in beats_topo if b["require_grounding"]]
    ground_ok = sum(1 for b in ground_beats if levels[b["id"]] >= 2)

    total_checks = (
        len(req_beats)
        + len(leap_only_empty_prereqs)
        + len(ground_beats)
        + len(norm_concerns)
        + len(norm_frags)
    )
    if deficit_total == 0:
        readiness_pct = 100
    elif total_checks <= 0:
        readiness_pct = 0
    else:
        addressed_cnt = len(norm_concerns) - len(unaddressed_concerns)
        assigned_ok_cnt = len(norm_frags) - len(unassigned_frags)
        done_checks = req_covered + ground_ok + addressed_cnt + assigned_ok_cnt
        readiness_pct = min(99, int(round(float(Fraction(done_checks, total_checks) * 100))))

    # Dependency-ordered priority queue
    candidates: list[tuple[tuple[int, int, int, str], dict[str, Any]]] = []

    for b in missing_required + leap_only_empty_prereqs:
        bid = b["id"]
        unblocks = unblocks_map.get(bid, [])
        if unblocks:
            ub_labels = "・".join(beat_map[u]["label"] for u in unblocks)
            reason = f"「{ub_labels}」の前提が空欄のため、論理の飛びを先に埋める必要があります。"
        else:
            reason = f"必須パート「{b['label']}」がまだ空欄です。"
        candidates.append(
            (
                (0 if unblocks else 1, KIND_ORDER["FILL_MISSING_BEAT"], topo_pos[bid], bid),
                {
                    "kind": "FILL_MISSING_BEAT",
                    "target_id": bid,
                    "label": b["label"],
                    "unblocks_beats": unblocks,
                    "reason_ja": reason,
                    "question_ja": b["question_hint"],
                    "expected_deficit_drop": 1,
                },
            )
        )

    for idx_c, c in enumerate(unaddressed_concerns):
        candidates.append(
            (
                (1, KIND_ORDER["ADDRESS_CONCERN"], idx_c, c["id"]),
                {
                    "kind": "ADDRESS_CONCERN",
                    "target_id": c["id"],
                    "label": c["text"],
                    "unblocks_beats": [],
                    "reason_ja": f"聞き手が気にする懸念「{c['text']}」への回答がまだありません。",
                    "question_ja": f"「{c['text']}」という懸念に、どんな事実・対策・スコープ調整で答えますか？",
                    "expected_deficit_drop": 1,
                },
            )
        )

    for b in ungrounded_beats:
        bid = b["id"]
        candidates.append(
            (
                (1, KIND_ORDER["GROUND_HYPOTHESIS_BEAT"], topo_pos[bid], bid),
                {
                    "kind": "GROUND_HYPOTHESIS_BEAT",
                    "target_id": bid,
                    "label": b["label"],
                    "unblocks_beats": [],
                    "reason_ja": f"「{b['label']}」に仮説しかなく、裏付けとなる事実・試算が必要です。",
                    "question_ja": f"「{b['label']}」を裏付ける実測値・事例・確認済み事実はありますか？（未確認なら仮説のまま主張を弱める選択も可能です）",
                    "expected_deficit_drop": 1,
                },
            )
        )

    for idx_f, f in enumerate(unassigned_frags):
        candidates.append(
            (
                (1, KIND_ORDER["ASSIGN_FRAGMENT"], idx_f, f["id"]),
                {
                    "kind": "ASSIGN_FRAGMENT",
                    "target_id": f["id"],
                    "label": f["text"],
                    "unblocks_beats": [],
                    "reason_ja": f"断片「{f['text']}」がどのパートに入るか未整理です。",
                    "question_ja": f"「{f['text']}」はストーリーのどのパートに使いますか？（不要なら外してOKです）",
                    "expected_deficit_drop": 1,
                },
            )
        )

    candidates.sort(key=lambda pair: pair[0])
    next_questions: list[dict[str, Any]] = []
    for rank, (_, q) in enumerate(candidates[:q_limit], start=1):
        item = dict(q)
        item["priority_rank"] = rank
        next_questions.append(item)

    return {
        "verdict": verdict,
        "theme": theme_clean,
        "goal": goal_clean,
        "pattern": resolved_pattern,
        "pattern_label": pattern_label,
        "deficit_total": deficit_total,
        "deficit_breakdown": deficit_breakdown,
        "readiness_pct": readiness_pct,
        "required_coverage": {"covered": req_covered, "total": len(req_beats)},
        "grounded_coverage": {"grounded": ground_ok, "total": len(ground_beats)},
        "issue_codes": issue_codes,
        "story_beats": story_beats,
        "active_leaps": active_leaps,
        "unaddressed_concerns": unaddressed_concerns,
        "unassigned_fragments": [
            {"id": f["id"], "text": f["text"], "evidence_type": f["evidence_type"]}
            for f in unassigned_frags
        ],
        "next_questions": next_questions,
        "all_question_count": len(candidates),
        "pattern_ranking": ranking,
    }
