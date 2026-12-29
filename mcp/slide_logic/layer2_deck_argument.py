"""Layer 2: Multi-slide QBAF DAG argument solver (`solve_deck_argument`).

Pure deterministic core (zero ML imports at module import time; numpy only):
  - Kahn topological sort + cycle detection (`CIRCULAR_ARGUMENT`)
  - Reverse-reachability orphan detection (`DISCONNECTED_ARGUMENT`)
  - Signed-path parity conflict detection (`SIGN_CONFLICT_PATH`)
  - Centered Bipolar Claim Transmission: Delta(u) = 2 * sigma(u) - 1 in [-1, 1]
    * Empty slide (sigma = 0.50) contributes 0 (no fake conviction boost)
    * Refuted support premise (Delta < 0) undermines dependent claims (no zombie boost)
    * Refuted attack premise (Delta <= 0) vanishes to 0 (no fake support fabrication)
  - Transitive Leaf-Ground Epistemic Ceiling (`EPISTEMIC_LAUNDERING` prevention):
    arbitrary-depth hypothesis-only DAGs remain capped <= 0.65 < 0.70
  - Global counterfactual bottleneck ranking (re-propagates whole DAG)
  - Optional 2-point affine-calibrated cross-slide edge relevance audit
    (runs only when `check_edge_semantics=True` and a Layer 1 engine is provided)
"""

from __future__ import annotations

import copy
from collections import deque
from typing import Any

import numpy as np

from slide_logic.layer2_argument import EVIDENCE_BASE_TAU

PASS_THRESHOLD = 0.70
EDGE_REVIEW_THRESHOLD = 1.00
EDGE_WARN_THRESHOLD = 1.384

# Generic disjoint topic clusters used purely for 2-point affine distance calibration.
CAL_EDGE_CLUSTERS: list[tuple[str, list[str]]] = [
    ("ソフトウェア品質", [
        "回帰テストの自動化率を高めてリリース前の不具合流出を抑える",
        "単体テストカバレッジとCI実行時間を毎週トラッキングし品質を安定させる",
    ]),
    ("購買交渉", [
        "主要部材の複数社相見積もりを徹底し仕入れ単価の交渉余地を確保する",
        "年間ボリュームコミット契約を結ぶことでサプライヤーから割引条件を引き出す",
    ]),
    ("広報PR", [
        "新製品発表に合わせてメディア向けプレスリリースと記者説明会を準備する",
        "業界紙の取材露出とSNSでの記事シェア数を月次で集計して認知度を測る",
    ]),
    ("財務資金繰り", [
        "売掛金回収サイトの見直しにより月末時点の運転資金バッファを厚くする",
        "四半期ごとのキャッシュフロー予測を更新し銀行融資枠の必要額を把握する",
    ]),
    ("店舗接客", [
        "レジ待ち時間帯の応援シフトを組んで来店客の会計ストレスを軽減する",
        "商品案内スクリプトのロールプレイ研修を実施し接客満足度を高める",
    ]),
    ("法務契約", [
        "標準NDAと業務委託契約書のひな形を改定し法務レビュー日数を短縮する",
        "損害賠償上限条項のチェックリストを営業担当者へ展開し契約リスクを防ぐ",
    ]),
    ("研究開発", [
        "試作品の耐久性評価試験を加速し次期モデルの設計変更を早期に判断する",
        "実験データの記録形式を統一して特許出願に必要な技術証拠を蓄積する",
    ]),
    ("人材育成", [
        "新卒社員向けに3か月間のメンター制度を導入し早期離職を防止する",
        "管理職向けの1on1面談ワークショップを開催してフィードバック力を底上げする",
    ]),
]


def _noisy_or(values: list[float]) -> float:
    if not values:
        return 0.0
    prod = 1.0
    for x in values:
        prod *= 1.0 - max(0.0, min(1.0, float(x)))
    return 1.0 - prod


def _dfquad_raw(tau: float, s: float, a: float) -> float:
    if s >= a:
        return tau + (1.0 - tau) * (s - a)
    return tau - tau * (a - s)


def _topo_sort(slide_ids: list[str], edges: list[dict[str, Any]]) -> tuple[list[str], bool]:
    indeg: dict[str, int] = {sid: 0 for sid in slide_ids}
    adj: dict[str, list[str]] = {sid: [] for sid in slide_ids}
    for e in edges:
        src = str(e.get("src", ""))
        dst = str(e.get("dst", ""))
        if src in adj and dst in indeg:
            adj[src].append(dst)
            indeg[dst] += 1
    q = deque([sid for sid in slide_ids if indeg[sid] == 0])
    order: list[str] = []
    while q:
        u = q.popleft()
        order.append(u)
        for v in adj[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)
    return order, len(order) != len(slide_ids)


def _resolve_local_items(
    slide: dict[str, Any],
) -> tuple[list[float], list[float], list[float], dict[str, float]]:
    items = slide.get("items") or []
    rebs_by_target: dict[str, list[float]] = {}
    item_taus: dict[str, float] = {}
    for idx, it in enumerate(items):
        iid = str(it.get("id") or f"{slide['id']}_i{idx}")
        ev = str(it.get("evidence_type", "qualitative")).strip().lower()
        tau = float(EVIDENCE_BASE_TAU.get(ev, EVIDENCE_BASE_TAU["qualitative"]))
        item_taus[iid] = tau
        role = str(it.get("role", "support")).strip().lower()
        rebuts = str(it.get("rebuts") or "").strip()
        if role == "rebuttal" and rebuts:
            w = float(it.get("weight", 0.80))
            rebs_by_target.setdefault(rebuts, []).append(w * tau)

    sup_c: list[float] = []
    att_c: list[float] = []
    sup_grounds: list[float] = []
    item_sigmas: dict[str, float] = {}

    for idx, it in enumerate(items):
        iid = str(it.get("id") or f"{slide['id']}_i{idx}")
        role = str(it.get("role", "support")).strip().lower()
        tau = item_taus[iid]
        w = max(0.0, min(1.0, float(it.get("weight", 0.80))))
        if role == "rebuttal":
            item_sigmas[iid] = tau
        elif role == "support":
            item_sigmas[iid] = tau
            sup_c.append(w * tau)
            sup_grounds.append(tau)
        elif role == "attack":
            reb_agg = _noisy_or(rebs_by_target.get(iid, []))
            sig_a = _dfquad_raw(tau, 0.0, reb_agg)
            item_sigmas[iid] = sig_a
            att_c.append(w * sig_a)
        else:
            item_sigmas[iid] = 0.0
    return sup_c, att_c, sup_grounds, item_sigmas


def run_deck_dfquad(
    slides: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    target_slide_id: str,
    pass_threshold: float = PASS_THRESHOLD,
) -> dict[str, Any]:
    """Evaluate a multi-slide QBAF DAG using Centered Bipolar Transmission + Transitive Leaf-Ground Ceiling."""
    slide_ids = [str(s["id"]) for s in slides]
    slides_by_id = {str(s["id"]): s for s in slides}

    order, has_cycle = _topo_sort(slide_ids, edges)
    if has_cycle:
        cycle_nodes = sorted(set(slide_ids) - set(order))
        return {
            "has_cycle": True,
            "cycle_nodes": cycle_nodes,
            "verdict": "FAIL",
            "sigma_target": 0.0,
            "raw_sigma_target": 0.0,
            "target_ground": 0.0,
            "laundering_detected": False,
            "topological_order": [],
            "slide_sigmas": {},
            "slide_raw_sigmas": {},
            "slide_grounds": {},
            "slide_item_sigmas": {},
        }

    in_edges: dict[str, list[dict[str, Any]]] = {sid: [] for sid in slide_ids}
    for e in edges:
        src = str(e.get("src", ""))
        dst = str(e.get("dst", ""))
        if dst in in_edges and src in slides_by_id:
            in_edges[dst].append(e)

    slide_sigmas: dict[str, float] = {}
    slide_raw_sigmas: dict[str, float] = {}
    slide_grounds: dict[str, float] = {}
    slide_item_sigmas: dict[str, dict[str, float]] = {}

    for sid in order:
        slide = slides_by_id[sid]
        tau_v = max(0.0, min(1.0, float(slide.get("tau", 0.50))))
        sup_c, att_c, sup_grounds, item_sigmas = _resolve_local_items(slide)
        slide_item_sigmas[sid] = item_sigmas

        for e in in_edges[sid]:
            src = str(e["src"])
            w = max(0.0, min(1.0, float(e.get("weight", 0.80))))
            kind = str(e.get("kind", "support")).strip().lower()
            src_sig = slide_sigmas[src]
            delta = 2.0 * src_sig - 1.0
            if kind == "support":
                if delta >= 0.0:
                    sup_c.append(w * delta)
                    sup_grounds.append(slide_grounds[src])
                else:
                    att_c.append(w * (-delta))
            else:
                if delta > 0.0:
                    att_c.append(w * delta)

        s_val = _noisy_or(sup_c)
        a_val = _noisy_or(att_c)
        raw_sig = _dfquad_raw(tau_v, s_val, a_val)

        if sup_grounds and s_val >= a_val:
            e_sup = max(sup_grounds)
            cap = tau_v + (1.0 - tau_v) * e_sup
            sig = min(raw_sig, cap)
        else:
            sig = raw_sig

        if sup_grounds:
            ground_v = min(sig, max(sup_grounds))
        else:
            ground_v = min(sig, tau_v)

        slide_raw_sigmas[sid] = raw_sig
        slide_sigmas[sid] = sig
        slide_grounds[sid] = ground_v

    sigma_t = slide_sigmas[target_slide_id]
    raw_t = slide_raw_sigmas[target_slide_id]
    ground_t = slide_grounds[target_slide_id]
    laundering = raw_t >= pass_threshold and sigma_t < pass_threshold
    verdict = "PASS" if sigma_t >= pass_threshold else "FAIL"
    return {
        "has_cycle": False,
        "cycle_nodes": [],
        "verdict": verdict,
        "sigma_target": round(sigma_t, 4),
        "raw_sigma_target": round(raw_t, 4),
        "target_ground": round(ground_t, 4),
        "laundering_detected": laundering,
        "topological_order": order,
        "slide_sigmas": {k: round(v, 4) for k, v in slide_sigmas.items()},
        "slide_raw_sigmas": {k: round(v, 4) for k, v in slide_raw_sigmas.items()},
        "slide_grounds": {k: round(v, 4) for k, v in slide_grounds.items()},
        "slide_item_sigmas": {
            sid: {iid: round(val, 4) for iid, val in m.items()}
            for sid, m in slide_item_sigmas.items()
        },
    }


def detect_structural_paradoxes(
    slides: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    target_slide_id: str,
    dfquad_res: dict[str, Any],
) -> list[dict[str, Any]]:
    slide_ids = [str(s["id"]) for s in slides]
    paradoxes: list[dict[str, Any]] = []

    if dfquad_res.get("has_cycle"):
        c_nodes = dfquad_res.get("cycle_nodes", [])
        paradoxes.append(
            {
                "code": "CIRCULAR_ARGUMENT",
                "severity": "critical",
                "targets": c_nodes,
                "detail": f"スライド間に循環参照が検出されました: {', '.join(c_nodes)}。",
            }
        )

    # Reverse-reachability orphan detection
    rev_adj: dict[str, list[str]] = {sid: [] for sid in slide_ids}
    for e in edges:
        src = str(e.get("src", ""))
        dst = str(e.get("dst", ""))
        if src in rev_adj and dst in rev_adj:
            rev_adj[dst].append(src)
    reachable = {target_slide_id}
    q = deque([target_slide_id])
    while q:
        cur = q.popleft()
        for prev in rev_adj.get(cur, []):
            if prev not in reachable:
                reachable.add(prev)
                q.append(prev)
    orphans = sorted(set(slide_ids) - reachable)
    if orphans:
        paradoxes.append(
            {
                "code": "DISCONNECTED_ARGUMENT",
                "severity": "warning",
                "targets": orphans,
                "detail": f"最終結論スライド '{target_slide_id}' に到達しない孤立スライドがあります: {', '.join(orphans)}。",
            }
        )

    if not dfquad_res.get("has_cycle"):
        # Signed-path parity conflict
        adj: dict[str, list[tuple[str, int]]] = {sid: [] for sid in slide_ids}
        for e in edges:
            src = str(e.get("src", ""))
            dst = str(e.get("dst", ""))
            if src in adj and dst in adj:
                sign = 1 if str(e.get("kind", "support")).strip().lower() == "support" else -1
                adj[src].append((dst, sign))
        signs_to_target: dict[str, set[int]] = {sid: set() for sid in slide_ids}
        signs_to_target[target_slide_id] = {1}
        for u in reversed(dfquad_res.get("topological_order", [])):
            for v, edge_sign in adj[u]:
                for sv in signs_to_target[v]:
                    signs_to_target[u].add(edge_sign * sv)
        conflicts = sorted(sid for sid, sg in signs_to_target.items() if sid != target_slide_id and len(sg) >= 2)
        if conflicts:
            paradoxes.append(
                {
                    "code": "SIGN_CONFLICT_PATH",
                    "severity": "critical",
                    "targets": conflicts,
                    "detail": f"同一スライドが正負両方の経路で最終結論に影響しています: {', '.join(conflicts)}。",
                }
            )

        if dfquad_res.get("laundering_detected"):
            paradoxes.append(
                {
                    "code": "EPISTEMIC_LAUNDERING",
                    "severity": "critical",
                    "targets": [target_slide_id],
                    "detail": (
                        f"生スコア σ_raw={dfquad_res['raw_sigma_target']:.3f} は閾値以上ですが、"
                        f"葉根拠上限 (E={dfquad_res['target_ground']:.2f}) により "
                        f"σ={dfquad_res['sigma_target']:.3f} へ制限されました（多段仮説ロンダリング防止）。"
                    ),
                }
            )

    return paradoxes


def rank_deck_bottlenecks(
    slides: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    target_slide_id: str,
    base_res: dict[str, Any],
    pass_threshold: float = PASS_THRESHOLD,
) -> dict[str, Any]:
    if base_res.get("has_cycle"):
        return {"top_bottleneck_slide": None, "ranked": []}

    candidates: list[dict[str, Any]] = []
    for s_idx, slide in enumerate(slides):
        sid = str(slide["id"])
        items = slide.get("items") or []
        rebutted = {
            str(it.get("rebuts"))
            for it in items
            if str(it.get("role", "")).strip().lower() == "rebuttal" and it.get("rebuts")
        }

        for idx, it in enumerate(items):
            iid = str(it.get("id") or f"{sid}_i{idx}")
            role = str(it.get("role", "support")).strip().lower()
            if role == "attack" and iid not in rebutted:
                cf_slides = copy.deepcopy(slides)
                cf_slides[s_idx].setdefault("items", []).append(
                    {
                        "id": f"CF_REB_{iid}",
                        "text": "counterfactual rebuttal",
                        "evidence_type": "quantitative",
                        "role": "rebuttal",
                        "weight": 0.80,
                        "rebuts": iid,
                    }
                )
                cf_res = run_deck_dfquad(cf_slides, edges, target_slide_id, pass_threshold=pass_threshold)
                local_d = round(cf_res["slide_sigmas"][sid] - base_res["slide_sigmas"][sid], 4)
                global_d = round(cf_res["sigma_target"] - base_res["sigma_target"], 4)
                candidates.append(
                    {
                        "slide_id": sid,
                        "type": "UNDEFEATED_ATTACK",
                        "target": iid,
                        "local_delta_sigma": local_d,
                        "global_delta_sigma": global_d,
                        "suggested_action": f"スライド '{sid}' の反証 '{iid}' に対する緩和策・定量試算を追加してください。",
                    }
                )

        sups = [it for it in items if str(it.get("role", "support")).strip().lower() == "support"]
        if sups and all(str(it.get("evidence_type", "qualitative")).strip().lower() == "hypothesis" for it in sups):
            cf_slides = copy.deepcopy(slides)
            for c_it in cf_slides[s_idx].get("items") or []:
                if str(c_it.get("role", "support")).strip().lower() == "support":
                    c_it["evidence_type"] = "quantitative"
            cf_res = run_deck_dfquad(cf_slides, edges, target_slide_id, pass_threshold=pass_threshold)
            local_d = round(cf_res["slide_sigmas"][sid] - base_res["slide_sigmas"][sid], 4)
            global_d = round(cf_res["sigma_target"] - base_res["sigma_target"], 4)
            target_ids = ",".join(str(it.get("id") or f"{sid}_h{i}") for i, it in enumerate(sups))
            candidates.append(
                {
                    "slide_id": sid,
                    "type": "WEAK_EVIDENCE",
                    "target": target_ids,
                    "local_delta_sigma": local_d,
                    "global_delta_sigma": global_d,
                    "suggested_action": f"スライド '{sid}' の仮説根拠を定量実績・検証データへ差し替えてください。",
                }
            )

    candidates.sort(key=lambda c: (-c["global_delta_sigma"], c["slide_id"], c["target"]))
    return {
        "top_bottleneck_slide": candidates[0]["slide_id"] if candidates else None,
        "ranked": candidates,
    }


def _get_or_build_edge_cal(layer1_engine: Any) -> tuple[float, float]:
    cached = getattr(layer1_engine, "_deck_edge_cal", None)
    if cached is not None:
        return cached
    sents: list[str] = []
    cids: list[int] = []
    for cid, (_, group) in enumerate(CAL_EDGE_CLUSTERS):
        for s in group:
            sents.append(s)
            cids.append(cid)
    vecs = np.asarray(layer1_engine.embedder.encode_many(sents), dtype=np.float64)
    norms = np.linalg.norm(vecs, axis=1, keepdims=True)
    vecs = vecs / np.where(norms > 1e-12, norms, 1.0)
    same_d: list[float] = []
    cross_d: list[float] = []
    for i in range(len(sents)):
        for j in range(i + 1, len(sents)):
            dij = max(0.0, float(1.0 - np.dot(vecs[i], vecs[j])))
            if cids[i] == cids[j]:
                same_d.append(dij)
            else:
                cross_d.append(dij)
    cal = (float(np.median(same_d)), float(np.median(cross_d)))
    setattr(layer1_engine, "_deck_edge_cal", cal)
    return cal


def audit_deck_edges_semantic(
    slides: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    layer1_engine: Any,
) -> dict[str, Any]:
    """Optional 2-point affine-calibrated edge relevance check (cross-model invariant)."""
    if not edges:
        return {"enabled": True, "edge_audits": [], "flagged_edges": []}

    cal_same, cal_cross = _get_or_build_edge_cal(layer1_engine)
    denom = max(cal_cross - cal_same, 1e-6)
    claim_map = {str(s["id"]): str(s.get("claim", "")).strip() for s in slides}

    valid_pairs: list[tuple[str, str, str, str]] = []
    for e in edges:
        src = str(e.get("src", ""))
        dst = str(e.get("dst", ""))
        c_src = claim_map.get(src, "")
        c_dst = claim_map.get(dst, "")
        if c_src and c_dst:
            valid_pairs.append((src, dst, c_src, c_dst))

    if not valid_pairs:
        return {"enabled": True, "edge_audits": [], "flagged_edges": []}

    uniq_texts = list(dict.fromkeys([p[2] for p in valid_pairs] + [p[3] for p in valid_pairs]))
    raw_vecs = np.asarray(layer1_engine.embedder.encode_many(uniq_texts), dtype=np.float64)
    norms = np.linalg.norm(raw_vecs, axis=1, keepdims=True)
    raw_vecs = raw_vecs / np.where(norms > 1e-12, norms, 1.0)
    vec_map = {t: raw_vecs[i] for i, t in enumerate(uniq_texts)}

    audits: list[dict[str, Any]] = []
    flagged: list[dict[str, Any]] = []
    for src, dst, c_src, c_dst in valid_pairs:
        dist = max(0.0, float(1.0 - np.dot(vec_map[c_src], vec_map[c_dst])))
        score = (dist - cal_same) / denom
        if score >= EDGE_WARN_THRESHOLD:
            severity = "WARN"
        elif score >= EDGE_REVIEW_THRESHOLD:
            severity = "REVIEW"
        else:
            severity = "OK"
        rec = {
            "edge": f"{src}->{dst}",
            "src": src,
            "dst": dst,
            "edge_dist_2pt": round(score, 4),
            "severity": severity,
        }
        audits.append(rec)
        if severity != "OK":
            flagged.append(rec)

    return {
        "enabled": True,
        "calibration": {"cal_same_d": round(cal_same, 4), "cal_cross_d": round(cal_cross, 4)},
        "thresholds": {"review": EDGE_REVIEW_THRESHOLD, "warn": EDGE_WARN_THRESHOLD},
        "edge_audits": audits,
        "flagged_edges": flagged,
    }


def solve_deck_argument(
    slides: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    target_slide_id: str,
    pass_threshold: float = PASS_THRESHOLD,
    check_edge_semantics: bool = False,
    layer1_engine: Any = None,
) -> dict[str, Any]:
    """Solve a multi-slide QBAF argument DAG with global counterfactual bottleneck backtracking."""
    if not slides:
        return {
            "verdict": "FAIL",
            "error": "slides が空です。少なくとも 1 枚以上のスライドを指定してください。",
            "target_slide_id": target_slide_id,
            "sigma_target": 0.0,
            "paradoxes": [],
            "bottlenecks": {"top_bottleneck_slide": None, "ranked": []},
        }

    slide_ids = {str(s["id"]) for s in slides}
    target_id = str(target_slide_id)
    if target_id not in slide_ids:
        return {
            "verdict": "FAIL",
            "error": f"target_slide_id '{target_id}' が slides に存在しません。",
            "target_slide_id": target_id,
            "sigma_target": 0.0,
            "paradoxes": [],
            "bottlenecks": {"top_bottleneck_slide": None, "ranked": []},
        }

    dfquad = run_deck_dfquad(slides, edges, target_id, pass_threshold=pass_threshold)
    paradoxes = detect_structural_paradoxes(slides, edges, target_id, dfquad)
    bottlenecks = rank_deck_bottlenecks(slides, edges, target_id, dfquad, pass_threshold=pass_threshold)

    has_critical_paradox = any(p["severity"] == "critical" for p in paradoxes)
    verdict = (
        "PASS"
        if (not dfquad["has_cycle"] and not has_critical_paradox and dfquad["sigma_target"] >= pass_threshold)
        else "FAIL"
    )

    result: dict[str, Any] = {
        "verdict": verdict,
        "target_slide_id": target_id,
        "pass_threshold": pass_threshold,
        "sigma_target": dfquad["sigma_target"],
        "raw_sigma_target": dfquad["raw_sigma_target"],
        "target_ground": dfquad["target_ground"],
        "laundering_detected": dfquad["laundering_detected"],
        "topological_order": dfquad["topological_order"],
        "slide_sigmas": dfquad["slide_sigmas"],
        "slide_raw_sigmas": dfquad["slide_raw_sigmas"],
        "slide_grounds": dfquad["slide_grounds"],
        "paradoxes": paradoxes,
        "bottlenecks": bottlenecks,
        "propagation_mode": "bipolar_transitive",
    }
    if check_edge_semantics and layer1_engine is not None:
        result["edge_semantics"] = audit_deck_edges_semantic(slides, edges, layer1_engine)
    else:
        result["edge_semantics"] = {"enabled": False, "edge_audits": [], "flagged_edges": []}
    return result
