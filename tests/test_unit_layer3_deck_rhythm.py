"""Unit tests for Layer 3 deck-wide visual rhythm linter (`lint_deck_visual_rhythm`)."""

from __future__ import annotations

import copy

from slide_logic.layer3_deck_rhythm import (
    count_slide_emphasis,
    lint_deck_visual_rhythm,
    max_consecutive_run,
    normalized_shannon_entropy,
    topology_signature,
)
from slide_logic.layer3_priors import suggest_slide_topology


def _make_slide(sid: str, title: str, logic: str, role: str, body: dict, overlays: list | None = None) -> dict:
    return {
        "id": sid,
        "title": title,
        "lead_message": "要点と根拠を高密度に整理する。",
        "intent": {"primary_logic": logic, "page_role": role},
        "body": body,
        "overlays": overlays or [],
    }


def _parallel_cards(sid: str, emphasis: str = "none") -> dict:
    children = []
    for i in range(1, 4):
        children.append({
            "id": f"{sid}_c{i}",
            "type": "Card",
            "title": f"施策{i}",
            "emphasis": emphasis,
            "sections": [
                {"heading": "課題", "detail": "手作業による遅延が発生している。", "emphasis": emphasis},
                {"heading": "打ち手", "detail": "自動連携と標準手順を導入する。", "emphasis": emphasis},
            ],
            "footer_bar": {"label": "効果", "text": "工数を削減する。", "emphasis": emphasis},
        })
    return {"id": f"{sid}_sp", "type": "Split", "direction": "horizontal", "ratios": [0.33, 0.34, 0.33], "connector": "none", "children": children}


def test_empty_deck_fails_gracefully():
    res = lint_deck_visual_rhythm([])
    assert res["verdict"] == "FAIL"
    assert "error" in res


def test_helpers_signatures_runs_entropy_and_emphasis():
    assert topology_signature(None) == "Empty"
    assert topology_signature({"type": "Sequence", "variant": "chevron"}) == "Sequence(chevron)"
    assert topology_signature({"type": "Hierarchy", "variant": "pyramid"}) == "Hierarchy(pyramid)"
    assert topology_signature({"type": "Matrix", "variant": "eval_mark"}) == "Matrix(eval_mark)"
    assert topology_signature({"type": "Chart", "variant": "bar"}) == "Chart(bar)"
    assert topology_signature({"type": "TimelineGrid"}) == "TimelineGrid"
    assert max_consecutive_run([]) == (0, "", 0, 0)
    assert max_consecutive_run(["A", "B", "B", "B", "C"]) == (3, "B", 1, 3)
    assert normalized_shannon_entropy([]) == 0.0
    assert normalized_shannon_entropy(["A", "A", "A"]) == 0.0
    assert abs(normalized_shannon_entropy(["A", "B", "C", "D"]) - 1.0) < 1e-9
    assert count_slide_emphasis(None) == (0, 0, 1)


def test_clean_diverse_deck_passes():
    t_mat = suggest_slide_topology("response", page_role="detail")["candidates"][0]
    t_tl = suggest_slide_topology("schedule", page_role="roadmap")["candidates"][0]
    t_ch = suggest_slide_topology("quantitative_share", page_role="analysis")["candidates"][0]
    t_seq = suggest_slide_topology("sequence", page_role="process")["candidates"][0]
    slides = [
        _make_slide("s1", "比較対応マトリクス", "response", "detail", copy.deepcopy(t_mat["ast_skeleton"])),
        _make_slide("s2", "四半期推移と示唆", "quantitative_share", "analysis", copy.deepcopy(t_ch["ast_skeleton"])),
        _make_slide("s3", "実行ステップ整理", "sequence", "process", copy.deepcopy(t_seq["ast_skeleton"])),
        _make_slide("s4", "実行ロードマップ", "schedule", "roadmap", copy.deepcopy(t_tl["ast_skeleton"])),
    ]
    res = lint_deck_visual_rhythm(slides)
    assert res["verdict"] == "PASS", res["issues"]
    assert res["issues"] == []
    assert res["metrics"]["max_run_length"] == 1
    assert res["monotony_breaker"]["needed"] is False


def test_monotony_detected_and_breaker_repairs_to_pass():
    slides = [
        _make_slide("s1", "領域1の整理", "enumeration", "detail", _parallel_cards("s1")),
        _make_slide("s2", "領域2の整理", "enumeration", "detail", _parallel_cards("s2")),
        _make_slide("s3", "領域3の整理", "enumeration", "detail", _parallel_cards("s3")),
        _make_slide("s4", "領域4の整理", "enumeration", "detail", _parallel_cards("s4")),
    ]
    res = lint_deck_visual_rhythm(slides, suggest_repairs=True)
    assert res["verdict"] == "WARN"
    assert any(i["code"] == "L3_DECK_TOPOLOGY_MONOTONY" for i in res["issues"])
    br = res["monotony_breaker"]
    assert br["needed"] is True and br["repaired"] is True
    assert br["new_max_run"] <= 2
    assert br["verdict"] in ("PASS", "WARN")
    assert "ast_skeleton" in br

    # suggest_repairs=False skips breaker search
    no_rep = lint_deck_visual_rhythm(slides, suggest_repairs=False)
    assert any(i["code"] == "L3_DECK_TOPOLOGY_MONOTONY" for i in no_rep["issues"])
    assert no_rep["monotony_breaker"]["needed"] is False

    # Custom threshold overrides default cleanly
    relaxed = lint_deck_visual_rhythm(slides, monotony_run_threshold=5, max_accent_ratio=1.0)
    assert relaxed["verdict"] == "PASS"
    assert relaxed["thresholds"]["monotony_run"] == 5
    assert relaxed["thresholds"]["emphasis_overuse_ratio"] == 1.0


def test_emphasis_overuse_and_risk_streak_detected():
    t_tl = suggest_slide_topology("schedule", page_role="roadmap")["candidates"][0]
    t_ch = suggest_slide_topology("quantitative_share", page_role="analysis")["candidates"][0]
    slides = [
        _make_slide("s1", "リスク1", "enumeration", "detail", _parallel_cards("s1", emphasis="risk")),
        _make_slide("s2", "リスク2", "schedule", "roadmap", copy.deepcopy(t_tl["ast_skeleton"])),
        _make_slide("s3", "リスク3", "quantitative_share", "analysis", copy.deepcopy(t_ch["ast_skeleton"])),
    ]
    # Mark all 3 slides risk-dominant
    slides[1]["body"]["emphasis"] = "risk"
    slides[2]["body"]["emphasis"] = "risk"
    res = lint_deck_visual_rhythm(slides)
    assert res["verdict"] == "WARN"
    assert any(i["code"] == "L3_DECK_EMPHASIS_OVERUSE" for i in res["issues"])
    assert res["metrics"]["risk_streak"] >= 3


def test_rhythm_boundaries_single_slide_tiebreak_and_hierarchy_emphasis():
    from slide_logic.layer3_deck_rhythm import count_slide_emphasis, max_consecutive_run

    # Single slide & empty deck
    assert max_consecutive_run([]) == (0, "", 0, 0)
    assert max_consecutive_run(["Cards"]) == (1, "Cards", 0, 0)
    # Tie-break keeps earliest run (start_idx=0, end_idx=1)
    assert max_consecutive_run(["A", "A", "B", "B"]) == (2, "A", 0, 1)

    single = lint_deck_visual_rhythm([_make_slide("only", "単枚", "enumeration", "detail", _parallel_cards("only"))])
    assert single["verdict"] == "PASS"
    assert single["monotony_breaker"]["needed"] is False
    assert single["monotony_breaker"]["repaired"] is True

    # Hierarchy emphasis counting
    h_body = {
        "type": "Hierarchy",
        "levels": [
            {"label": "戦略", "emphasis": "risk"},
            {"label": "戦術", "emphasis": "none"},
        ],
    }
    acc, risk, tot = count_slide_emphasis(h_body)
    assert acc == 1 and risk == 1 and tot >= 2

    # Empty body returns non-zero safe denominator
    acc0, risk0, tot0 = count_slide_emphasis(None)
    assert acc0 == 0 and risk0 == 0 and tot0 >= 1
