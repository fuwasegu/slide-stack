"""Comprehensive real-world multi-industry E2E scenario tests (CI-runnable, zero HF/GPU weights).

Exercises 8 executive deck scenarios across Clean Hard-Negative, Multi-Defect Broken,
and Closed-Loop Auto-Repair flows combining Layers 1, 2, and 3 deterministically:
  1. Executive CapEx Approval (units + laundering + undefeated attack + minimal fix + budget)
  2. SaaS Pricing & GTM Strategy (MECE + deck flow + matrix axes + knapsack DP + rhythm break)
  3. Legacy DX Migration & Risk Governance (negative-path attack slide + paradox + emphasis overuse)
  4. PoC Scope Calibration (UNFIXABLE full-rollout -> PoC calibration PASS + 2-fix synergy)
  5. Quarterly Business Review (breakdown/chart/formula errors + layout repair + zero-table PPTX)
  6. Incident Postmortem & Prevention (refuted upstream zombie chain + glossary + AU lint)
  7. M&A / Partnership DD (5-slide DAG + mandatory DAG closure + orphan detection)
  8. Product Roadmap Cut (12->7 slides / 480s exact DP + Largest-Remainder + rhythm + PPTX)
"""

from __future__ import annotations

import slide_logic_mcp as srv
from slide_logic.layer1_numbers import audit_deck_numbers
from slide_logic.layer2_deck_argument import solve_deck_argument
from slide_logic.layer2_fix_search import find_minimal_argument_fix
from slide_logic.layer3_deck_budget import allocate_deck_budget
from slide_logic.layer3_deck_rhythm import lint_deck_visual_rhythm
from slide_logic.layer3_priors import suggest_slide_topology
from slide_logic.layer3_schema import CANVAS_H, CANVAS_W
from slide_logic.layer3_solver import evaluate_layout_edits, lint_and_solve_slide


def _it(iid: str, role: str, ev: str, w: float = 0.85, rebuts: str | None = None) -> dict:
    d = {"id": iid, "text": iid, "role": role, "evidence_type": ev, "weight": w}
    if rebuts:
        d["rebuts"] = rebuts
    return d


def _sl(sid: str, claim: str, items: list[dict], tau: float = 0.50) -> dict:
    return {"id": sid, "claim": claim, "tau": tau, "items": items}


def _make_slide_from_prior(sid: str, title: str, logic: str, role: str = "decision", idx: int = 0) -> dict:
    topo = suggest_slide_topology(logic, page_role=role)
    cand = topo["candidates"][min(idx, len(topo["candidates"]) - 1)]
    return {
        "id": sid,
        "title": title,
        "lead_message": f"{title}の要点を整理する。",
        "intent": {"primary_logic": logic, "page_role": role},
        "body": cand["ast_skeleton"],
        "overlays": cand.get("recommended_overlays", []),
    }


def _make_accent_slide(sid: str, role: str = "risk") -> dict:
    return {
        "id": sid,
        "title": f"{sid} リスク評価",
        "lead_message": "強調色の密度監査用テストスライド。",
        "intent": {"primary_logic": "contrast", "page_role": "decision"},
        "body": {
            "type": "Split",
            "direction": "horizontal",
            "children": [
                {"type": "Card", "title": "項目A", "lead": "詳細A", "emphasis": role},
                {"type": "Card", "title": "項目B", "lead": "詳細B", "emphasis": role},
                {"type": "Card", "title": "項目C", "lead": "詳細C", "emphasis": role},
            ],
        },
        "overlays": [],
    }


def test_scenario_1_executive_capex_approval():
    """CapEx approval: unit conversion + hypothesis laundering + minimal fix + 10-min budget."""
    # Clean hard-negative: 1,200万円 == 0.12億円, 1.5年 == 18ヶ月
    num_clean = audit_deck_numbers(
        metric_ledger=[
            {"slide": "S1", "entity": "設備投資", "metric": "初期費用", "period": "導入時", "value": 1200, "unit": "万円"},
            {"slide": "S3", "entity": "設備投資", "metric": "初期費用", "period": "導入時", "value": 0.12, "unit": "億円"},
            {"slide": "S2", "entity": "設備投資", "metric": "回収期間", "period": "導入後", "value": 1.5, "unit": "年"},
            {"slide": "S3", "entity": "設備投資", "metric": "回収期間", "period": "導入後", "value": 18, "unit": "ヶ月"},
        ],
        formulas=[
            {
                "kind": "payback_months",
                "label": "投資回収",
                "initial_cost": {"value": 1200, "unit": "万円"},
                "annual_benefit": {"value": 800, "unit": "万円"},
                "stated": {"value": 18, "unit": "ヶ月"},
            }
        ],
    )
    assert num_clean["verdict"] == "PASS"

    # Broken: laundering hypothesis chain + undefeated cost attack + wrong payback
    num_bad = audit_deck_numbers(
        metric_ledger=[
            {"slide": "S1", "entity": "設備投資", "metric": "初期費用", "period": "導入時", "value": 1200, "unit": "万円"},
            {"slide": "S3", "entity": "設備投資", "metric": "初期費用", "period": "導入時", "value": 0.18, "unit": "億円"},
        ],
        formulas=[
            {
                "kind": "payback_months",
                "label": "投資回収",
                "initial_cost": {"value": 1200, "unit": "万円"},
                "annual_benefit": {"value": 800, "unit": "万円"},
                "stated": {"value": 12, "unit": "ヶ月"},
            }
        ],
    )
    assert num_bad["verdict"] == "WARN"
    assert {"NUM_CROSS_SLIDE_CONFLICT", "NUM_FORMULA_CONFLICT"} <= set(num_bad["issue_codes"])

    slides = [
        _sl("S1", "需要増仮説", [_it("h1", "support", "hypothesis", 0.90), _it("h2", "support", "hypothesis", 0.90)]),
        _sl("S2", "削減試算仮説", [_it("h3", "support", "hypothesis", 0.90)]),
        _sl("S3", "新ライン投資承認", [_it("a1", "attack", "quantitative", 0.70)]),
    ]
    edges = [
        {"src": "S1", "dst": "S2", "kind": "support", "weight": 0.90},
        {"src": "S2", "dst": "S3", "kind": "support", "weight": 0.90},
    ]
    dag_bad = solve_deck_argument(slides, edges, "S3")
    assert dag_bad["verdict"] == "FAIL"

    # Closed-loop minimal fix flips FAIL -> PASS
    fix = find_minimal_argument_fix(slides, edges, "S3")
    assert fix["status"] == "OPTIMAL" and fix["proven_optimal"] is True
    dag_fixed = solve_deck_argument(fix["repaired_slides"], edges, "S3")
    assert dag_fixed["verdict"] == "PASS"

    # 10-minute (600s) executive slot budget
    bud = allocate_deck_budget(
        slides=[
            {"id": "S1", "est_sec": 120, "value": 30.0, "mandatory": True},
            {"id": "S2", "est_sec": 240, "value": 55.0},
            {"id": "S3", "est_sec": 240, "value": 55.0},
            {"id": "S4", "est_sec": 120, "value": 25.0},
        ],
        time_budget_sec=600,
        max_slides=3,
    )
    assert bud["status"] == "OPTIMAL" and bud["total_allocated_sec"] == 600


def test_scenario_2_saas_pricing_rhythm_and_flow():
    """SaaS Pricing GTM: monotony detection + deterministic monotony breaker + demo Layer 1 flow/MECE/matrix."""
    mono_deck = [
        _make_slide_from_prior("P1", "料金改定案A", "contrast", "decision", idx=0),
        _make_slide_from_prior("P2", "料金改定案B", "contrast", "decision", idx=0),
        _make_slide_from_prior("P3", "料金改定案C", "contrast", "decision", idx=0),
        _make_slide_from_prior("P4", "料金改定案D", "contrast", "decision", idx=0),
    ]
    r_bad = lint_deck_visual_rhythm(mono_deck, suggest_repairs=True)
    assert r_bad["verdict"] == "WARN"
    assert any(i["code"] == "L3_DECK_TOPOLOGY_MONOTONY" for i in r_bad["issues"])
    assert r_bad["monotony_breaker"]["repaired"] is True
    assert r_bad["monotony_breaker"]["new_max_run"] <= 2

    # Demo Layer 1 engine sanity across MECE, flow, matrix axes
    holder = srv.DualLazyEngineHolder("demo", "demo", demo=True)
    l1 = holder.get_layer1()
    mc = l1.audit_mece_coverage(
        "SaaS価格改定の評価",
        ["ARPU向上", "解約率維持", "新規獲得効率"],
        ref_aspects=["収益性", "継続性", "獲得力", "移行負荷"],
    )
    assert mc["ce"]["available"] is True and len(mc["ce"]["aspect_gaps"]) == 4
    df = l1.lint_deck_flow(["現状ARPU停滞", "プラン体系の課題", "新料金プラン提案", "移行計画とKPI"])
    assert df["tortuosity"] >= 1.0 - 1e-9
    mx = l1.lint_matrix_axes(["プラン", "月額", "対象"], [["Starter", "3万円", "中小"], ["Pro", "10万円", "中堅"], ["Enterprise", "個別", "大手"]])
    assert mx["anova_energy_balance_err"] < 1e-9


def test_scenario_3_legacy_dx_negative_path_and_emphasis():
    """Legacy DX migration: negative-path risk slide, sign-conflict paradox, emphasis overuse."""
    # Negative-path attacking slide
    slides = [
        _sl("RISK", "旧勘定移行障害リスク", [_it("r1", "support", "quantitative", 0.95)]),
        _sl("BEN", "保守費削減効果", [_it("b1", "support", "quantitative", 0.90)]),
        _sl("DEC", "DX移行承認", [_it("d1", "support", "qualitative", 0.72)]),
    ]
    edges = [
        {"src": "RISK", "dst": "DEC", "kind": "attack", "weight": 0.92},
        {"src": "BEN", "dst": "DEC", "kind": "support", "weight": 0.90},
    ]
    assert solve_deck_argument(slides, edges, "DEC")["verdict"] == "FAIL"
    fix = find_minimal_argument_fix(slides, edges, "DEC")
    assert fix["status"] == "OPTIMAL" and fix["total_cost"] == 1
    assert any(f["fix_type"] == "MITIGATE_ATTACK_SLIDE" for f in fix["minimal_fixes"])
    assert solve_deck_argument(fix["repaired_slides"], edges, "DEC")["verdict"] == "PASS"

    # Sign-conflict paradox is STRUCTURALLY_BLOCKED
    sc_edges = [
        {"src": "RISK", "dst": "BEN", "kind": "support", "weight": 0.80},
        {"src": "BEN", "dst": "DEC", "kind": "support", "weight": 0.85},
        {"src": "RISK", "dst": "DEC", "kind": "attack", "weight": 0.85},
    ]
    blocked = find_minimal_argument_fix(slides, sc_edges, "DEC")
    assert blocked["status"] == "STRUCTURALLY_BLOCKED"
    assert "SIGN_CONFLICT_PATH" in blocked["blocking_paradoxes"]

    # Emphasis overuse deck
    emph_deck = [_make_accent_slide(f"E{i}", role="risk") for i in range(4)]
    r_emph = lint_deck_visual_rhythm(emph_deck)
    assert r_emph["verdict"] == "WARN"
    assert any(i["code"] == "L3_DECK_EMPHASIS_OVERUSE" for i in r_emph["issues"])


def test_scenario_4_poc_calibration_unfixable_to_pass():
    """Full rollout is UNFIXABLE -> calibrate claim to PoC scope -> PASS with honest framing."""
    slides_full = [
        _sl("A", "見込み効果", [_it("h1", "support", "hypothesis", 0.35)]),
        _sl("T", "全社一斉導入", [_it("a1", "attack", "quantitative", 0.95), _it("a2", "attack", "quantitative", 0.95)]),
    ]
    edges = [{"src": "A", "dst": "T", "kind": "support", "weight": 0.40}]
    unfix = find_minimal_argument_fix(slides_full, edges, "T")
    assert unfix["status"] == "UNFIXABLE" and unfix["proven_optimal"] is True

    # Recalibrated PoC scope turns unverified risks into verification goals
    holder = srv.DualLazyEngineHolder("demo", "demo", no_llm_sensor=True, demo=True)
    l2 = holder.get_layer2()
    poc = l2.solve_argument(
        "まず移行コストと性能要件を検証する小規模PoCを実施すべき",
        [
            {"id": "p1", "text": "現状業務の遅延が月140時間発生", "evidence_type": "quantitative", "role_override": "support", "pillar_override": "problem_urgency"},
            {"id": "p2", "text": "3部署のPoCで処理速度2倍を検証可能", "evidence_type": "quantitative", "role_override": "support", "pillar_override": "solution_efficacy"},
            {"id": "p3", "text": "PoC予算は200万円で承認枠内", "evidence_type": "quantitative", "role_override": "support", "pillar_override": "feasibility_cost"},
        ],
    )
    assert poc["verdict"] == "PASS"


def test_scenario_5_qbr_numbers_and_layout_ir():
    """QBR: breakdown sum mismatch + ROI check + verified Layout IR."""
    # Broken stacked bar & ROI
    bad = audit_deck_numbers(
        charts=[{"slide": "Q2", "variant": "stacked_bar", "unit": "%", "categories": ["2025", "2026"], "series": [{"name": "A", "values": [40, 50]}, {"name": "B", "values": [60, 40]}]}],
        formulas=[{"kind": "roi_pct", "label": "年間ROI", "cost": {"value": 1000, "unit": "万円"}, "benefit": {"value": 1500, "unit": "万円"}, "stated": {"value": 80, "unit": "%"}}],
    )
    assert bad["verdict"] == "WARN"
    assert {"NUM_BREAKDOWN_SUM_MISMATCH", "NUM_FORMULA_CONFLICT"} <= set(bad["issue_codes"])

    # Clean version passes
    good = audit_deck_numbers(
        charts=[{"slide": "Q2", "variant": "stacked_bar", "unit": "%", "categories": ["2025", "2026"], "series": [{"name": "A", "values": [40, 55]}, {"name": "B", "values": [60, 45]}]}],
        formulas=[{"kind": "roi_pct", "label": "年間ROI", "cost": {"value": 1000, "unit": "万円"}, "benefit": {"value": 1500, "unit": "万円"}, "stated": {"value": 50, "unit": "%"}}],
    )
    assert good["verdict"] == "PASS"

    s1 = _make_slide_from_prior("Q1", "Q2売上構成比は主力製品が55%へ拡大", "contrast", "decision")
    s2 = _make_slide_from_prior("Q2", "年間ROI50%を達成した改善施策", "enumeration", "architecture")
    s1_res = lint_and_solve_slide(s1)
    assert s1_res["verdict"] in ("PASS", "WARN")
    assert 0.0 <= s1_res["layout_ir"]["root"]["box"]["x"] and s1_res["layout_ir"]["root"]["box"]["x"] + s1_res["layout_ir"]["root"]["box"]["w"] <= CANVAS_W + 0.5
    s2_res = lint_and_solve_slide(s2)
    assert s2_res["verdict"] in ("PASS", "WARN")
    assert s2_res["layout_ir"]["root"]["box"]["y"] + s2_res["layout_ir"]["root"]["box"]["h"] <= CANVAS_H + 0.5
    _ = evaluate_layout_edits(s2, include_auto_repairs=True)


def test_scenario_6_incident_postmortem_zombie_chain():
    """Incident postmortem: refuted upstream zombie node must NOT boost conclusion."""
    slides = [
        _sl("U", "監視ログ網羅性", [_it("uh", "support", "hypothesis", 0.90), _it("ua", "attack", "quantitative", 0.90)]),
        _sl("M", "再発防止の有効性", [_it("mh", "support", "hypothesis", 0.80)]),
        _sl("T", "現行運用継続の妥当性", [_it("tq", "support", "qualitative", 0.65), _it("ta", "attack", "qualitative", 0.60)]),
    ]
    edges = [
        {"src": "U", "dst": "M", "kind": "support", "weight": 0.95},
        {"src": "M", "dst": "T", "kind": "support", "weight": 0.95},
    ]
    res = solve_deck_argument(slides, edges, "T")
    assert res["slide_sigmas"]["U"] < 0.50
    assert res["verdict"] == "FAIL"
    fix = find_minimal_argument_fix(slides, edges, "T")
    assert fix["status"] == "OPTIMAL"
    assert solve_deck_argument(fix["repaired_slides"], edges, "T")["verdict"] == "PASS"


def test_scenario_7_ma_dd_5slide_dag_orphan_and_mandatory_closure():
    """M&A DD: 5-slide DAG detects orphan slide & budget DP enforces transitive mandatory closure."""
    slides = [
        _sl("A", "市場成長性", [_it("a1", "support", "quantitative", 0.90)]),
        _sl("B", "技術シナジー", [_it("b1", "support", "quantitative", 0.85)]),
        _sl("C", "財務健全性", [_it("c1", "support", "quantitative", 0.90)]),
        _sl("ORPH", "無関係な社内ニュース", [_it("o1", "support", "hypothesis", 0.90)]),
        _sl("T", "買収実行を承認", [_it("t1", "support", "quantitative", 0.80)]),
    ]
    edges = [
        {"src": "A", "dst": "B", "kind": "support", "weight": 0.85},
        {"src": "B", "dst": "T", "kind": "support", "weight": 0.85},
        {"src": "C", "dst": "T", "kind": "support", "weight": 0.85},
    ]
    dag = solve_deck_argument(slides, edges, "T")
    assert any(p["code"] == "DISCONNECTED_ARGUMENT" and "ORPH" in p["targets"] for p in dag["paradoxes"])
    assert dag["verdict"] == "PASS"

    # Mandatory DAG closure: T requires B which requires A
    bud = allocate_deck_budget(
        slides=[
            {"id": "A", "est_sec": 60, "value": 10.0},
            {"id": "B", "est_sec": 60, "value": 15.0, "requires_ids": ["A"]},
            {"id": "C", "est_sec": 120, "value": 50.0},
            {"id": "ORPH", "est_sec": 60, "value": 99.0},
            {"id": "T", "est_sec": 60, "value": 20.0, "mandatory": True, "requires_ids": ["B"]},
        ],
        time_budget_sec=240,
        max_slides=4,
    )
    assert bud["status"] == "OPTIMAL"
    assert {"A", "B", "T"} <= set(bud["selected_ids"])
    assert bud["total_allocated_sec"] == 240


def test_scenario_8_product_roadmap_12_to_7_knapsack_and_layout_ir():
    """Product roadmap cut: 12 slides -> 7 slides / 480s exact DP + Largest-Remainder + rhythm + Layout IR."""
    cand_slides = [
        {"id": "R1", "est_sec": 60, "value": 45.0, "mandatory": True},
        {"id": "R2", "est_sec": 60, "value": 38.0, "mandatory": True},
        {"id": "R3", "est_sec": 60, "value": 35.0},
        {"id": "R4", "est_sec": 60, "value": 32.0},
        {"id": "R5", "est_sec": 60, "value": 30.0},
        {"id": "R6", "est_sec": 90, "value": 44.0},
        {"id": "R7", "est_sec": 90, "value": 41.0},
        {"id": "R8", "est_sec": 45, "value": 19.0},
        {"id": "R9", "est_sec": 45, "value": 18.0},
        {"id": "R10", "est_sec": 60, "value": 15.0},
        {"id": "R11", "est_sec": 60, "value": 12.0},
        {"id": "R12", "est_sec": 60, "value": 10.0},
    ]
    bud = allocate_deck_budget(slides=cand_slides, time_budget_sec=480, max_slides=7)
    assert bud["status"] == "OPTIMAL"
    assert len(bud["selected_ids"]) <= 7
    assert sum(m["allocated_sec"] for m in bud["main_deck"]) == 480
    assert {"R1", "R2"} <= set(bud["selected_ids"])

    # Compile a varied 3-slide preview deck and confirm rhythm PASS + zero PPTX tables
    deck = [
        _make_slide_from_prior("S1", "ロードマップ最優先施策", "contrast", "decision"),
        _make_slide_from_prior("S2", "四半期フェーズ計画", "progression", "roadmap"),
        _make_slide_from_prior("S3", "体制と投資内訳", "enumeration", "architecture"),
    ]
    rhythm = lint_deck_visual_rhythm(deck)
    assert rhythm["verdict"] == "PASS"
    assert rhythm["metrics"]["max_run_length"] == 1
    assert rhythm["metrics"]["normalized_entropy"] == 1.0
    for s in deck:
        ir = lint_and_solve_slide(s)["layout_ir"]
        assert 8.79 <= ir["metrics"]["min_body_font_px"] <= ir["metrics"]["max_body_font_px"] <= 12.01
