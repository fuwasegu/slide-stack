"""Comprehensive real-world multi-industry E2E scenario tests (CI-runnable, zero HF/GPU weights).

Exercises 12 executive deck scenarios across Clean Hard-Negative, Multi-Defect Broken,
Multi-Turn Interactive Story Building, and Closed-Loop Auto-Repair flows combining
Layers 1, 2, and 3 deterministically:
  1. Executive CapEx Approval (units + laundering + undefeated attack + minimal fix + budget)
  2. SaaS Pricing & GTM Strategy (MECE + deck flow + matrix axes + knapsack DP + rhythm break)
  3. Legacy DX Migration & Risk Governance (negative-path attack slide + paradox + emphasis overuse)
  4. PoC Scope Calibration (UNFIXABLE full-rollout -> PoC calibration PASS + 2-fix synergy)
  5. Quarterly Business Review (breakdown/chart/formula errors + layout repair + zero-table PPTX)
  6. Incident Postmortem & Prevention (refuted upstream zombie chain + glossary + AU lint)
  7. M&A / Partnership DD (5-slide DAG + mandatory DAG closure + orphan detection)
  8. Product Roadmap Cut (12->7 slides / 480s exact DP + Largest-Remainder + rhythm + PPTX)
  9. Interactive SaaS Story-to-Deck Approval (3-turn story convergence -> deck DAG/fix/numbers/a11y + Mermaid)
 10. Research & Case Patterns to Budget Flow Mermaid (auto-ranking -> orphan appendix fix + flow Mermaid)
 11. Custom Postmortem Diamond DAG & Hierarchy Mermaid (optional prereq closure -> outline + hierarchy Mermaid)
 12. Concept Pitch & Mechanism to Argument Mermaid (optional grounding semantics -> L2 repair + argument Mermaid)
 13. Consulting Verbalization Review Loop (label heading + vague fluff + custom slots + title-body grounding -> PASS)
"""

from __future__ import annotations

import slide_logic_mcp as srv
from slide_logic.layer1_numbers import audit_deck_numbers
from slide_logic.layer2_deck_argument import solve_deck_argument
from slide_logic.layer2_fix_search import find_minimal_argument_fix
from slide_logic.layer3_accessibility import audit_deck_accessibility
from slide_logic.layer3_deck_budget import allocate_deck_budget
from slide_logic.layer3_deck_rhythm import lint_deck_visual_rhythm
from slide_logic.layer3_integrity import audit_deck_integrity
from slide_logic.layer3_mermaid import export_logic_mermaid
from slide_logic.layer3_priors import suggest_slide_topology
from slide_logic.layer3_schema import CANVAS_H, CANVAS_W
from slide_logic.layer3_solver import evaluate_layout_edits, lint_and_solve_slide
from slide_logic.layer3_story import audit_story_skeleton
from slide_logic.layer3_verbalization import lint_verbalization
from test_unit_logic_mermaid import _assert_no_internal_jargon, assert_valid_mermaid_flowchart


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


def test_scenario_9_interactive_saas_story_to_deck_approval():
    """3-turn story convergence -> deck DAG/minimal fix -> numbers/integrity/a11y + Mermaid."""
    theme = "社内ナレッジ検索AIの導入"
    goal = "来期予算1,500万円の承認を得る"
    concerns = [{"id": "C_SEC", "text": "機密情報の漏洩リスク"}]

    # Turn 0: solution-first leap + hypothesis + floating memo
    t0_frags = [
        {"id": "F1", "text": "社内Wikiに検索AIを導入したい", "beat": "solution", "evidence_type": "qualitative"},
        {"id": "F2", "text": "問い合わせ工数が半減しそう", "beat": "evidence_roi", "evidence_type": "hypothesis"},
        {"id": "F3", "text": "情シスの一次対応が逼迫しているらしい", "beat": "", "evidence_type": "hypothesis"},
    ]
    s0 = audit_story_skeleton(theme, goal, t0_frags, pattern="formal_proposal", audience_concerns=concerns)
    assert s0["verdict"] == "INCOMPLETE" and "STORY_UNSUPPORTED_LEAP" in s0["issue_codes"]
    assert s0["next_questions"][0]["target_id"] == "problem"
    m0 = export_logic_mermaid(s0, mode="auto")
    assert m0["mode"] == "story" and '-.->|"抜かし⚠"|' in m0["mermaid"]
    assert_valid_mermaid_flowchart(m0["mermaid"])
    _assert_no_internal_jargon(m0["tldr"])

    # Turn 1: fill problem (quant), context (qual), next_action (qual) -> leap cleared
    t1_frags = t0_frags + [
        {"id": "F4", "text": "重複質問が月420件・月180時間消費", "beat": "problem", "evidence_type": "quantitative"},
        {"id": "F5", "text": "社内規程・仕様書が前年比3倍に増加", "beat": "context", "evidence_type": "qualitative"},
        {"id": "F6", "text": "4月に開発部50名で1ヶ月PoCを実施", "beat": "next_action", "evidence_type": "qualitative"},
    ]
    s1 = audit_story_skeleton(theme, goal, t1_frags, pattern="formal_proposal", audience_concerns=concerns)
    assert s1["deficit_total"] < s0["deficit_total"]
    assert "STORY_UNSUPPORTED_LEAP" not in s1["issue_codes"]
    m1 = export_logic_mermaid(s1, mode="story")
    assert_valid_mermaid_flowchart(m1["mermaid"])

    # Turn 2: address concern, ground ROI, assign floating memo -> READY
    t2_frags = [dict(f) for f in t1_frags]
    t2_frags[2]["beat"] = "root_cause"
    t2_frags += [
        {"id": "F7", "text": "権限継承と監査ログで漏洩防止", "beat": "risk_counter", "evidence_type": "qualitative", "addresses_concerns": ["C_SEC"]},
        {"id": "F8", "text": "類似導入で年換算2,100万円相当の工数削減試算", "beat": "evidence_roi", "evidence_type": "quantitative"},
    ]
    s2 = audit_story_skeleton(theme, goal, t2_frags, pattern="formal_proposal", audience_concerns=concerns)
    assert s2["verdict"] == "READY" and s2["deficit_total"] == 0 and s2["readiness_pct"] == 100
    m2 = export_logic_mermaid(s2, mode="auto")
    assert "骨組み完成" in m2["tldr"]["status_label"]
    assert_valid_mermaid_flowchart(m2["mermaid"])
    _assert_no_internal_jargon(m2["tldr"])

    # Downstream deck DAG + minimal fix + deck Mermaid
    deck_slides = [
        _sl("S1", "重複質問が月180時間発生", [_it("e1", "support", "hypothesis", 0.9)]),
        _sl("S2", "社内検索AIを導入すべき", [_it("a1", "attack", "qualitative", 0.45)]),
    ]
    deck_edges = [{"src": "S1", "dst": "S2", "kind": "support", "weight": 0.9}]
    deck_res = solve_deck_argument(deck_slides, deck_edges, "S2")
    assert deck_res["verdict"] == "FAIL"
    fix_res = find_minimal_argument_fix(deck_slides, deck_edges, "S2")
    assert fix_res["status"] == "OPTIMAL"
    mm_deck = export_logic_mermaid({"slides": deck_slides, "edges": deck_edges, "deck_result": deck_res, "fix_result": fix_res}, mode="auto")
    assert mm_deck["mode"] == "deck" and "[最短修正]" in mm_deck["mermaid"]
    assert_valid_mermaid_flowchart(mm_deck["mermaid"])
    _assert_no_internal_jargon(mm_deck["tldr"])

    # Numbers + Integrity + Accessibility gates
    num_res = audit_deck_numbers(
        metric_ledger=[
            {"slide": "S1", "entity": "検索AI", "metric": "投資額", "period": "来期", "value": 1500, "unit": "万円"},
            {"slide": "S2", "entity": "検索AI", "metric": "投資額", "period": "来期", "value": 0.15, "unit": "億円"},
        ]
    )
    assert num_res["verdict"] == "PASS"
    int_res = audit_deck_integrity(
        slides=[
            {"slide_id": "M1", "role": "main", "title": "結論", "references": ["A1"], "body": {"type": "Chart", "unit": "万円", "source": "情シス集計"}},
            {"slide_id": "A1", "role": "appendix", "title": "詳細内訳", "references": [], "body": {"type": "Card", "text": "部署別件数"}},
        ]
    )
    assert int_res["verdict"] == "PASS"
    assert audit_deck_accessibility()["verdict"] == "PASS"


def test_scenario_10_research_and_case_patterns_to_budget_flow_mermaid():
    """Auto-ranked research_report & case_driven -> budget DP + orphan appendix fix + flow Mermaid."""
    rs = audit_story_skeleton(
        "離職原因調査報告",
        "改善優先順位の合意",
        fragments=[
            {"id": "r1", "text": "全社員アンケート範囲", "beat": "context", "evidence_type": "qualitative"},
            {"id": "r2", "text": "回答320件で評価不満が42%", "beat": "findings", "evidence_type": "quantitative"},
            {"id": "r3", "text": "フィードバック頻度が鍵", "beat": "insight", "evidence_type": "qualitative"},
            {"id": "r4", "text": "月次1on1制度を導入", "beat": "solution", "evidence_type": "qualitative"},
        ],
        pattern="auto",
    )
    assert rs["pattern"] == "research_report" and rs["verdict"] == "READY"
    assert_valid_mermaid_flowchart(export_logic_mermaid(rs, mode="auto")["mermaid"])

    cs = audit_story_skeleton(
        "店舗DX事例横展開",
        "2店舗パイロット承認",
        fragments=[
            {"id": "c1", "text": "A支店で売上15%増", "beat": "precedent", "evidence_type": "quantitative"},
            {"id": "c2", "text": "在庫可視化が欠品削減の要因", "beat": "insight", "evidence_type": "qualitative"},
            {"id": "c3", "text": "B/C支店へ段階適用", "beat": "solution", "evidence_type": "qualitative"},
            {"id": "c4", "text": "Q2から2ヶ月検証", "beat": "next_action", "evidence_type": "qualitative"},
        ],
        pattern="auto",
    )
    assert cs["pattern"] == "case_driven" and cs["verdict"] == "READY"
    assert_valid_mermaid_flowchart(export_logic_mermaid(cs, mode="auto")["mermaid"])

    bud = allocate_deck_budget(
        slides=[
            {"id": "M1", "title": "調査目的", "est_sec": 60, "value": 80, "mandatory": True},
            {"id": "M2", "title": "調査結果", "est_sec": 90, "value": 95, "mandatory": True},
            {"id": "M3", "title": "提言", "est_sec": 90, "value": 90, "mandatory": True},
            {"id": "A1", "title": "自由記述一覧", "est_sec": 60, "value": 20},
        ],
        time_budget_sec=240,
        max_slides=3,
    )
    assert bud["status"] == "OPTIMAL" and bud["appendix_ids"] == ["A1"]

    # Broken: orphan appendix A1 flagged in flow Mermaid
    int_bad = audit_deck_integrity(
        slides=[
            {"slide_id": "M1", "role": "main", "title": "調査目的", "references": []},
            {"slide_id": "M2", "role": "main", "title": "調査結果", "references": []},
            {"slide_id": "M3", "role": "main", "title": "提言", "references": []},
            {"slide_id": "A1", "role": "appendix", "title": "自由記述一覧", "references": []},
        ]
    )
    assert int_bad["verdict"] == "FAIL"
    mm_bad = export_logic_mermaid({"budget_result": bud, "integrity_result": int_bad}, mode="flow")
    assert "[迷子Appendix] A1:" in mm_bad["mermaid"]
    assert_valid_mermaid_flowchart(mm_bad["mermaid"])

    # Fixed: M2 references A1 -> orphan cleared
    int_ok = audit_deck_integrity(
        slides=[
            {"slide_id": "M1", "role": "main", "title": "調査目的", "references": []},
            {"slide_id": "M2", "role": "main", "title": "調査結果", "references": ["A1"]},
            {"slide_id": "M3", "role": "main", "title": "提言", "references": []},
            {"slide_id": "A1", "role": "appendix", "title": "自由記述一覧", "references": []},
        ]
    )
    assert int_ok["verdict"] == "PASS"
    mm_ok = export_logic_mermaid(
        {
            "slides": [{"id": "M2", "references": ["A1"]}],
            "budget_result": bud,
            "integrity_result": int_ok,
        },
        mode="flow",
    )
    assert "[迷子Appendix]" not in mm_ok["mermaid"]
    assert '-.->|"参照"|' in mm_ok["mermaid"]
    assert_valid_mermaid_flowchart(mm_ok["mermaid"])


def test_scenario_11_custom_postmortem_diamond_dag_and_hierarchy_mermaid():
    """Custom diamond postmortem DAG (with optional prereq closure) -> L1 lint_outline + hierarchy Mermaid."""
    postmortem_beats = [
        {"id": "inc", "label": "発生事象", "required": True, "require_grounding": True, "prereqs": []},
        {"id": "tech", "label": "技術原因", "required": True, "prereqs": ["inc"]},
        {"id": "ops", "label": "運用原因", "required": False, "prereqs": ["inc"]},
        {"id": "fix", "label": "恒久対策", "required": True, "prereqs": ["tech", "ops"]},
        {"id": "verify", "label": "再発防止検証", "required": True, "require_grounding": True, "prereqs": ["fix"]},
    ]
    # Because `fix` (required) depends on `ops` (optional), `ops` is promoted into transitive required closure
    r0 = audit_story_skeleton(
        "決済障害の再発防止報告",
        "恒久対策の合意",
        custom_beats=postmortem_beats,
        fragments=[{"id": "f_fix", "text": "フェイルオーバー自動化", "beat": "fix", "evidence_type": "qualitative"}],
    )
    assert r0["verdict"] == "INCOMPLETE" and "STORY_UNSUPPORTED_LEAP" in r0["issue_codes"]
    # Both `tech` and `ops` (promoted via transitive closure!) directly unblock `fix`
    assert [q["target_id"] for q in r0["next_questions"][:3]] == ["tech", "ops", "inc"]
    mm0 = export_logic_mermaid(r0, mode="auto")
    assert_valid_mermaid_flowchart(mm0["mermaid"])

    # Fill all nodes strictly decreasing deficit -> READY
    cur_frags = [{"id": "f_fix", "text": "フェイルオーバー自動化", "beat": "fix", "evidence_type": "qualitative"}]
    cur = r0
    for step in range(r0["deficit_total"]):
        q = cur["next_questions"][0]
        cur_frags.append({"id": f"p_{step}", "text": f"{q['label']}確認済み", "beat": q["target_id"], "evidence_type": "quantitative"})
        nxt = audit_story_skeleton("決済障害の再発防止報告", "恒久対策の合意", custom_beats=postmortem_beats, fragments=cur_frags)
        assert nxt["deficit_total"] < cur["deficit_total"]
        cur = nxt
    assert cur["verdict"] == "READY"
    assert_valid_mermaid_flowchart(export_logic_mermaid(cur, mode="auto")["mermaid"])

    # Hand off to Layer 1 lint_outline (offline DemoEmbedder) -> hierarchy Mermaid
    holder = srv.DualLazyEngineHolder("demo", "demo", demo=True)
    l1 = holder.get_layer1()
    md = "# 障害再発防止\n- 技術対策\n  - 自動フェイルオーバー\n  - 監視閾値見直し\n- 運用対策\n  - 変更レビュー必須化\n  - 障害訓練の定例化\n"
    lo = l1.lint_outline(md, glossary={})
    mm_h = export_logic_mermaid(lo, mode="auto")
    assert mm_h["mode"] == "hierarchy" and mm_h["direction"] == "TD"
    assert_valid_mermaid_flowchart(mm_h["mermaid"])
    _assert_no_internal_jargon(mm_h["tldr"])


def test_scenario_12_concept_pitch_and_mechanism_to_argument_mermaid():
    """concept_pitch optional-grounding semantics + mechanism_discussion -> L2 repair + argument Mermaid."""
    # Optional `evidence_roi` left EMPTY stays READY
    cp_ready = audit_story_skeleton(
        "次世代サポート構想",
        "構想フェーズ着手承認",
        pattern="concept_pitch",
        fragments=[
            {"id": "v", "text": "待ち時間ゼロ体験", "beat": "vision", "evidence_type": "qualitative"},
            {"id": "p", "text": "平均応答42分", "beat": "problem", "evidence_type": "quantitative"},
            {"id": "s", "text": "AI一次対応の刷新", "beat": "solution", "evidence_type": "qualitative"},
            {"id": "n", "text": "来月ワークショップ開催", "beat": "next_action", "evidence_type": "qualitative"},
        ],
    )
    assert cp_ready["verdict"] == "READY"

    # Once `evidence_roi` is populated with ONLY a hypothesis, it honestly flags NEEDS_GROUNDING
    cp_hyp = audit_story_skeleton(
        "次世代サポート構想",
        "構想フェーズ着手承認",
        pattern="concept_pitch",
        fragments=[
            {"id": "v", "text": "待ち時間ゼロ体験", "beat": "vision", "evidence_type": "qualitative"},
            {"id": "p", "text": "平均応答42分", "beat": "problem", "evidence_type": "quantitative"},
            {"id": "s", "text": "AI一次対応の刷新", "beat": "solution", "evidence_type": "qualitative"},
            {"id": "e", "text": "満足度が上がりそう", "beat": "evidence_roi", "evidence_type": "hypothesis"},
            {"id": "n", "text": "来月ワークショップ開催", "beat": "next_action", "evidence_type": "qualitative"},
        ],
    )
    assert cp_hyp["verdict"] == "NEEDS_GROUNDING"
    assert cp_hyp["next_questions"][0]["target_id"] == "evidence_roi"

    # mechanism_discussion READY check
    md_res = audit_story_skeleton(
        "API基盤構成討議",
        "認証方式の合意",
        pattern="mechanism_discussion",
        fragments=[
            {"id": "m1", "text": "対象API 12本", "beat": "context", "evidence_type": "qualitative"},
            {"id": "m2", "text": "OIDC+mTLS案", "beat": "solution", "evidence_type": "qualitative"},
            {"id": "m3", "text": "運用負荷とのトレードオフ", "beat": "risk_counter", "evidence_type": "qualitative"},
            {"id": "m4", "text": "本日方式決定", "beat": "next_action", "evidence_type": "qualitative"},
        ],
    )
    assert md_res["verdict"] == "READY"
    assert_valid_mermaid_flowchart(export_logic_mermaid(md_res, mode="auto")["mermaid"])

    # Layer 2 FAIL -> evaluate_argument_edits PASS -> argument Mermaid transitions claimFail -> claimPass
    holder = srv.DualLazyEngineHolder("demo", "demo", demo=True, no_llm_sensor=True)
    l2 = holder.get_layer2()
    base_items = [
        {"id": "d0", "text": "平均応答42分で解約率悪化", "evidence_type": "quantitative", "role_override": "support", "pillar_override": "problem_urgency"},
        {"id": "d1", "text": "一次解決率20%改善見込み", "evidence_type": "quantitative", "role_override": "support", "pillar_override": "solution_efficacy"},
        {"id": "d2", "text": "初期投資2,500万円で予算超過", "evidence_type": "quantitative", "role_override": "attack", "pillar_override": "feasibility_cost"},
    ]
    fail_res = l2.solve_argument("次世代サポートを来月全社導入すべき", base_items)
    assert fail_res["verdict"] == "FAIL"
    mm_fail = export_logic_mermaid(fail_res, mode="argument")
    assert "claimFail" in mm_fail["mermaid"]
    assert_valid_mermaid_flowchart(mm_fail["mermaid"])
    _assert_no_internal_jargon(mm_fail["tldr"])

    pass_res = l2.solve_argument(
        "まず検証PoCを実施すべき",
        [
            {"id": "d0", "text": "平均応答42分で解約率悪化", "evidence_type": "quantitative", "role_override": "support", "pillar_override": "problem_urgency"},
            {"id": "d1", "text": "一次解決率20%改善見込み", "evidence_type": "quantitative", "role_override": "support", "pillar_override": "solution_efficacy"},
            {"id": "d2", "text": "PoC費用300万円で予算枠内", "evidence_type": "quantitative", "role_override": "support", "pillar_override": "feasibility_cost"},
        ],
    )
    assert pass_res["verdict"] == "PASS"
    mm_pass = export_logic_mermaid(pass_res, mode="argument")
    assert "claimPass" in mm_pass["mermaid"]
    assert_valid_mermaid_flowchart(mm_pass["mermaid"])
    _assert_no_internal_jargon(mm_pass["tldr"])


def test_scenario_13_consulting_verbalization_review_loop():
    """Fluffy draft (label heading + vague words + custom slots) -> sharpen -> PASS + grounding check."""
    # Round 1: senior consultant flags topic-only title, vague modifier, non-committal verb, missing custom slot
    r1 = lint_verbalization(
        title="2026年度 導入計画",
        items=[
            "業務プロセスを大幅に効率化する",
            "セキュリティ体制について引き続き検討を進める",
        ],
        required_slots={"approval_gate": "稟議承認ルート", "rollback": "切り戻し基準"},
        filled_slots=["approval_gate"],
    )
    assert r1["verdict"] == "WARN"
    assert set(r1["issue_codes"]) == {
        "VERB_TOPIC_ONLY_HEADING",
        "VERB_UNANCHORED_MODIFIER",
        "VERB_NON_COMMITTAL_ACTION",
        "VERB_MISSING_SLOT",
    }
    assert r1["verbalization_score_pct"] < 100

    # Round 2: user sharpens every line with assertions, numeric/deadline anchors, and fills custom slot
    r2 = lint_verbalization(
        title="2026年度は段階的CRM移行で年3,000万円の失注を削減する",
        items=[
            "問い合わせ対応工数を月180時間→90時間（50%削減）に効率化する",
            "2026年5月末までに法務・情シスの承認を得てセキュリティ方式を決定する",
        ],
        required_slots={"approval_gate": "稟議承認ルート", "rollback": "切り戻し基準"},
        filled_slots=["approval_gate", "rollback"],
    )
    assert r2["verdict"] == "PASS"
    assert r2["warning_count"] == 0
    assert r2["verbalization_score_pct"] == 100

    # Layer 1 orthogonal subspace grounding check (DemoEmbedder, zero L2 load)
    holder = srv.DualLazyEngineHolder("demo", "demo", demo=True)
    l1 = holder.get_layer1()
    tb = l1.audit_title_body_grounding(
        "2026年度は段階的CRM移行で年3,000万円の失注を削減する",
        [
            "問い合わせ対応工数を月180時間→90時間（50%削減）に効率化する",
            "2026年5月末までに法務・情シスの承認を得てセキュリティ方式を決定する",
        ],
    )
    assert 0.0 <= tb["subspace_resid"] <= 1.0
    assert tb["pythagoras_err"] < 1e-9
    assert holder._l2 is None
