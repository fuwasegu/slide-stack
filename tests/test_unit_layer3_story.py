"""Exhaustive unit, lattice-monotonicity, convergence, and Mermaid tests for `layer3_story.py`."""

from __future__ import annotations

import ast
import random
from pathlib import Path

from slide_logic.layer3_mermaid import detect_mermaid_mode, export_logic_mermaid
from slide_logic.layer3_story import STORY_PATTERNS, audit_story_skeleton, rank_story_patterns
from test_unit_logic_mermaid import _assert_no_internal_jargon, assert_valid_mermaid_flowchart

REPO_ROOT = Path(__file__).resolve().parent.parent
STORY_SRC = REPO_ROOT / "mcp" / "slide_logic" / "layer3_story.py"


def test_zero_ml_and_numpy_imports() -> None:
    tree = ast.parse(STORY_SRC.read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert imported.isdisjoint({"numpy", "torch", "transformers", "sentence_transformers", "pptx", "PIL"})


def test_invalid_inputs_and_custom_cycle_rejection() -> None:
    assert audit_story_skeleton("")["verdict"] == "INVALID_INPUT"
    assert audit_story_skeleton("テーマ", pattern="unknown_pat")["verdict"] == "INVALID_INPUT"
    assert audit_story_skeleton("テーマ", custom_beats=[])["verdict"] == "INVALID_INPUT"
    assert audit_story_skeleton("テーマ", custom_beats=["bad"])["verdict"] == "INVALID_INPUT"  # type: ignore[list-item]
    assert audit_story_skeleton("テーマ", custom_beats=[{"id": "", "label": "x"}])["verdict"] == "INVALID_INPUT"
    assert audit_story_skeleton(
        "テーマ",
        custom_beats=[{"id": "a", "label": "A"}, {"id": "a", "label": "A2"}],
    )["verdict"] == "INVALID_INPUT"
    assert audit_story_skeleton(
        "テーマ",
        custom_beats=[{"id": "a", "label": "A", "prereqs": ["missing"]}],
    )["verdict"] == "INVALID_INPUT"
    assert audit_story_skeleton(
        "テーマ",
        custom_beats=[{"id": "a", "label": "A", "prereqs": ["a"]}],
    )["verdict"] == "INVALID_INPUT"
    # 2-node cycle rejected
    assert audit_story_skeleton(
        "テーマ",
        custom_beats=[
            {"id": "a", "label": "A", "prereqs": ["b"]},
            {"id": "b", "label": "B", "prereqs": ["a"]},
        ],
    )["verdict"] == "INVALID_INPUT"


def test_all_six_builtin_patterns_and_auto_ranking() -> None:
    distinctive = {
        "research_report": [
            {"id": "f1", "text": "範囲", "beat": "context", "evidence_type": "qualitative"},
            {"id": "f2", "text": "結果", "beat": "findings", "evidence_type": "quantitative"},
            {"id": "f3", "text": "示唆", "beat": "insight", "evidence_type": "qualitative"},
        ],
        "case_driven": [
            {"id": "f1", "text": "先行事例", "beat": "precedent", "evidence_type": "quantitative"},
            {"id": "f2", "text": "成功要因", "beat": "insight", "evidence_type": "qualitative"},
        ],
        "condition_to_value": [
            {"id": "f1", "text": "予算制約", "beat": "constraints", "evidence_type": "quantitative"},
            {"id": "f2", "text": "設計方針", "beat": "solution", "evidence_type": "qualitative"},
        ],
        "concept_pitch": [
            {"id": "f1", "text": "理想", "beat": "vision", "evidence_type": "qualitative"},
            {"id": "f2", "text": "ギャップ", "beat": "problem", "evidence_type": "quantitative"},
        ],
        "mechanism_discussion": [
            {"id": "f1", "text": "範囲", "beat": "context", "evidence_type": "qualitative"},
            {"id": "f2", "text": "構成案", "beat": "solution", "evidence_type": "qualitative"},
            {"id": "f3", "text": "トレードオフ", "beat": "risk_counter", "evidence_type": "qualitative"},
            {"id": "f4", "text": "合意", "beat": "next_action", "evidence_type": "qualitative"},
        ],
    }
    assert len(STORY_PATTERNS) == 6
    for expected_pat, frags in distinctive.items():
        res = audit_story_skeleton(theme="テスト主題", fragments=frags, pattern="auto")
        assert res["pattern"] == expected_pat, f"Expected {expected_pat}, got {res['pattern']}"
        assert len(res["pattern_ranking"]) == 6
        assert 0.0 <= res["pattern_ranking"][0]["f1"] <= 1.0

    # Empty fragments default cleanly to formal_proposal
    empty_res = audit_story_skeleton(theme="空の企画", fragments=[], pattern="auto")
    assert empty_res["pattern"] == "formal_proposal"
    assert empty_res["verdict"] == "INCOMPLETE"
    assert empty_res["readiness_pct"] == 0


def test_epistemic_lattice_defaults_and_monotonicity() -> None:
    # Unlabeled fragment defaults conservatively to hypothesis (rank 1)
    r0 = audit_story_skeleton(
        theme="導入",
        pattern="mechanism_discussion",
        fragments=[
            {"id": "f1", "text": "前提", "beat": "context"},
            {"id": "f2", "text": "構成", "beat": "solution", "evidence_type": "bogus"},
        ],
    )
    b_map = {b["id"]: b for b in r0["story_beats"]}
    assert b_map["context"]["level"] == 1
    assert b_map["solution"]["level"] == 1
    assert b_map["solution"]["level_name"] == "HYPOTHESIS_ONLY"

    # Randomized monotonicity: adding fragments to an existing beat never decreases its level
    rng = random.Random(42)
    ev_choices = ["hypothesis", "qualitative", "quantitative"]
    beats = ["context", "problem", "solution", "evidence_roi", "next_action"]
    cur_frags: list[dict] = []
    prev_levels: dict[str, int] = {}
    for step in range(25):
        cur_frags.append(
            {
                "id": f"R{step}",
                "text": f"断片{step}",
                "beat": rng.choice(beats),
                "evidence_type": rng.choice(ev_choices),
            }
        )
        out = audit_story_skeleton("単調性テスト", fragments=cur_frags, pattern="formal_proposal")
        cur_levels = {b["id"]: b["level"] for b in out["story_beats"]}
        for bid, old_lvl in prev_levels.items():
            assert cur_levels[bid] >= old_lvl
        prev_levels = cur_levels


def test_leaps_concerns_grounding_unassigned_and_priority_order() -> None:
    res = audit_story_skeleton(
        theme="社内AI検索導入",
        goal="来期予算承認",
        pattern="formal_proposal",
        fragments=[
            {"id": "F1", "text": "AI検索を入れたい", "beat": "solution", "evidence_type": "qualitative"},
            {"id": "F2", "text": "工数が減る見込み", "beat": "evidence_roi", "evidence_type": "hypothesis"},
            {"id": "F3", "text": "他社記事のメモ", "beat": "", "evidence_type": "hypothesis"},
            "文字列だけの未分類メモ",
        ],
        audience_concerns=["機密情報の漏洩リスク", {"id": "C_COST", "text": "保守費の増加"}, ""],
        max_questions=10,
    )
    assert res["verdict"] == "INCOMPLETE"
    assert set(res["issue_codes"]) == {
        "STORY_MISSING_REQUIRED_BEAT",
        "STORY_UNSUPPORTED_LEAP",
        "STORY_UNADDRESSED_CONCERN",
        "STORY_UNGROUNDED_BEAT",
        "STORY_UNASSIGNED_FRAGMENT",
    }
    # Deficit = missing_req(3: context, problem, next_action) + leap_only(0) + concerns(2) + ungrounded(1: evidence_roi) + unassigned(2) = 8
    assert res["deficit_breakdown"] == {
        "missing_required": 3,
        "leap_prereq_empty": 0,
        "unaddressed_concerns": 2,
        "ungrounded_beats": 1,
        "unassigned_fragments": 2,
    }
    assert res["deficit_total"] == 8
    # Active-leap blocker `problem` MUST come FIRST ahead of `context`!
    qs = res["next_questions"]
    assert qs[0]["kind"] == "FILL_MISSING_BEAT" and qs[0]["target_id"] == "problem"
    assert qs[0]["unblocks_beats"] == ["solution"]
    assert [q["priority_rank"] for q in qs] == list(range(1, len(qs) + 1))
    # Kind order after unblocking beat: FILL_MISSING_BEAT < ADDRESS_CONCERN < GROUND_HYPOTHESIS_BEAT < ASSIGN_FRAGMENT
    rest_kinds = [q["kind"] for q in qs[1:]]
    kind_idx = {
        "FILL_MISSING_BEAT": 0,
        "ADDRESS_CONCERN": 1,
        "GROUND_HYPOTHESIS_BEAT": 2,
        "ASSIGN_FRAGMENT": 3,
    }
    assert [kind_idx[k] for k in rest_kinds] == sorted(kind_idx[k] for k in rest_kinds)


def test_optional_leap_prereq_and_needs_grounding_verdict() -> None:
    # Optional beat `opt` is a prereq of populated optional `end` -> leap_prereq_empty == 1
    res_opt = audit_story_skeleton(
        theme="カスタム検証",
        custom_beats=[
            {"id": "opt", "label": "任意前提", "required": False, "prereqs": []},
            {"id": "end", "label": "任意結論", "required": False, "prereqs": ["opt"]},
        ],
        fragments=[{"id": "F1", "text": "結論", "beat": "end", "evidence_type": "quantitative"}],
    )
    assert res_opt["deficit_breakdown"]["leap_prereq_empty"] == 1
    assert res_opt["verdict"] == "INCOMPLETE"
    assert res_opt["next_questions"][0]["target_id"] == "opt"

    # Optional beat `opt` is a prereq of required `end` -> promoted into transitive required closure
    res_req = audit_story_skeleton(
        theme="カスタム検証",
        custom_beats=[
            {"id": "opt", "label": "任意前提", "required": False, "prereqs": []},
            {"id": "end", "label": "必須結論", "required": True, "prereqs": ["opt"]},
        ],
        fragments=[{"id": "F1", "text": "結論", "beat": "end", "evidence_type": "quantitative"}],
    )
    assert res_req["deficit_breakdown"]["missing_required"] == 1
    assert res_req["deficit_breakdown"]["leap_prereq_empty"] == 0
    assert res_req["verdict"] == "INCOMPLETE"
    assert res_req["next_questions"][0]["target_id"] == "opt"

    # All required beats filled + concerns addressed, only grounding missing -> NEEDS_GROUNDING
    res_g = audit_story_skeleton(
        theme="裏付け待ち",
        pattern="formal_proposal",
        fragments=[
            {"id": "f1", "text": "背景", "beat": "context", "evidence_type": "qualitative"},
            {"id": "f2", "text": "課題ありそう", "beat": "problem", "evidence_type": "hypothesis"},
            {"id": "f3", "text": "導入案", "beat": "solution", "evidence_type": "qualitative"},
            {"id": "f4", "text": "効果20%見込み", "beat": "evidence_roi", "evidence_type": "hypothesis"},
            {"id": "f5", "text": "来月PoC", "beat": "next_action", "evidence_type": "qualitative"},
        ],
        audience_concerns=[{"id": "c1", "text": "費用"}],
    )
    # Add concern answer
    res_g2 = audit_story_skeleton(
        theme="裏付け待ち",
        pattern="formal_proposal",
        fragments=[
            {"id": "f1", "text": "背景", "beat": "context", "evidence_type": "qualitative"},
            {"id": "f2", "text": "課題ありそう", "beat": "problem", "evidence_type": "hypothesis"},
            {"id": "f3", "text": "導入案", "beat": "solution", "evidence_type": "qualitative"},
            {"id": "f4", "text": "効果20%見込み", "beat": "evidence_roi", "evidence_type": "hypothesis"},
            {"id": "f5", "text": "来月PoC", "beat": "next_action", "evidence_type": "qualitative", "addresses_concern": "c1"},
        ],
        audience_concerns=[{"id": "c1", "text": "費用"}],
    )
    assert res_g["verdict"] == "INCOMPLETE"
    assert res_g2["verdict"] == "NEEDS_GROUNDING"
    assert res_g2["deficit_total"] == 2
    assert res_g2["grounded_coverage"] == {"grounded": 0, "total": 2}


def test_finite_step_interactive_convergence_and_mermaid_story_view() -> None:
    frags: list[dict] = [
        {"id": "F0", "text": "AI導入で効率化", "beat": "solution", "evidence_type": "hypothesis"},
        {"id": "F_FREE", "text": "部門間の共有不足メモ", "beat": "", "evidence_type": "qualitative"},
    ]
    concerns = ["機密漏洩リスク"]

    prev_deficit: int | None = None
    max_turns = 12
    final_res = None
    for turn in range(max_turns):
        res = audit_story_skeleton(
            theme="社内検索AI導入",
            goal="予算1,500万円承認",
            fragments=frags,
            pattern="formal_proposal",
            audience_concerns=concerns,
            max_questions=3,
        )
        # Validate Mermaid rendering at every single dialogue step!
        assert detect_mermaid_mode(res) == "story"
        mm = export_logic_mermaid(res, mode="auto")
        assert mm["verdict"] == "OK" and mm["mode"] == "story"
        assert_valid_mermaid_flowchart(mm["mermaid"])
        _assert_no_internal_jargon(mm["tldr"])

        if prev_deficit is not None:
            assert res["deficit_total"] < prev_deficit, f"Turn {turn}: deficit did not strictly decrease"
        prev_deficit = res["deficit_total"]

        if res["verdict"] == "READY":
            final_res = res
            break

        # Answer strictly top priority question
        q = res["next_questions"][0]
        if q["kind"] == "FILL_MISSING_BEAT":
            frags.append({"id": f"A{turn}", "text": f"{q['label']}の実測事実", "beat": q["target_id"], "evidence_type": "quantitative"})
        elif q["kind"] == "ADDRESS_CONCERN":
            frags.append({"id": f"A{turn}", "text": "権限制御と監査ログで対応", "beat": "risk_counter", "evidence_type": "qualitative", "addresses_concerns": [q["target_id"]]})
        elif q["kind"] == "GROUND_HYPOTHESIS_BEAT":
            frags.append({"id": f"A{turn}", "text": "パイロット実測データ", "beat": q["target_id"], "evidence_type": "quantitative"})
        elif q["kind"] == "ASSIGN_FRAGMENT":
            for f in frags:
                if f["id"] == q["target_id"]:
                    f["beat"] = "root_cause"
                    break

    assert final_res is not None
    assert final_res["verdict"] == "READY"
    assert final_res["deficit_total"] == 0
    assert final_res["readiness_pct"] == 100
    mm_ready = export_logic_mermaid(final_res, mode="story")
    assert "骨組み完成" in mm_ready["tldr"]["status_label"]
    assert_valid_mermaid_flowchart(mm_ready["mermaid"])


def test_story_mermaid_sequential_fallback_and_duplicate_claim_prefix_fix() -> None:
    # Sequential fallback when no prereqs exist
    mm_seq = export_logic_mermaid(
        {
            "theme": "テスト",
            "pattern_label": "シンプル",
            "verdict": "INCOMPLETE",
            "deficit_total": 1,
            "readiness_pct": 50,
            "story_beats": [
                {"id": "b1", "label": "導入", "required": True, "level": 2, "prereqs": [], "fragment_ids": ["f1"]},
                {"id": "b2", "label": "結論", "required": True, "level": 0, "prereqs": [], "fragment_ids": []},
            ],
            "unaddressed_concerns": [{"id": "c1", "text": "予算"}],
            "unassigned_fragments": [{"id": "u1", "text": "メモ"}],
            "next_questions": [{"question_ja": "結論は？"}],
        },
        mode="story",
    )
    assert_valid_mermaid_flowchart(mm_seq["mermaid"])
    assert '-.->|"要回答"|' in mm_seq["mermaid"]
    assert "未分類の断片 (1件)" in mm_seq["mermaid"]
    assert "次に聞くべきこと：結論は？" in " ".join(mm_seq["tldr"]["bullet_points"])

    # No duplicate "結論: 結論:" prefix in argument view
    mm_arg = export_logic_mermaid({"claim": "結論: PoCから始める", "items": []}, mode="argument")
    assert "結論: 結論:" not in mm_arg["mermaid"]
    assert_valid_mermaid_flowchart(mm_arg["mermaid"])


def test_large_n_readiness_cap_and_transitive_prereq_closure() -> None:
    # Regression: 250+ checks with deficit=1 MUST NOT round readiness_pct up to 100
    big_frags = [
        {"id": f"BF{i}", "text": f"定量データ{i}", "beat": "context", "evidence_type": "quantitative"}
        for i in range(250)
    ] + [
        {"id": "P", "text": "課題", "beat": "problem", "evidence_type": "quantitative"},
        {"id": "S", "text": "案", "beat": "solution", "evidence_type": "qualitative"},
        {"id": "E", "text": "効果", "beat": "evidence_roi", "evidence_type": "quantitative"},
    ]
    big_res = audit_story_skeleton("大規模 rounding 境界", fragments=big_frags, pattern="formal_proposal")
    assert big_res["deficit_total"] == 1
    assert big_res["verdict"] == "INCOMPLETE"
    assert big_res["readiness_pct"] == 99

    # Regression: optional prereq of a required beat enters transitive required closure
    # so filling the downstream beat cannot spawn a brand-new leap deficit!
    cl_beats = [
        {"id": "opt_pre", "label": "上流の任意前提", "required": False, "prereqs": []},
        {"id": "req_end", "label": "下流の必須結論", "required": True, "prereqs": ["opt_pre"]},
    ]
    r0 = audit_story_skeleton("閉包テスト", custom_beats=cl_beats, fragments=[])
    assert r0["deficit_breakdown"]["missing_required"] == 2
    assert r0["next_questions"][0]["target_id"] == "opt_pre"
    r1 = audit_story_skeleton(
        "閉包テスト",
        custom_beats=cl_beats,
        fragments=[{"id": "f1", "text": "前提", "beat": "opt_pre", "evidence_type": "qualitative"}],
    )
    assert r1["deficit_total"] == 1
    assert r1["deficit_total"] < r0["deficit_total"]


def test_seeded_property_fuzz_and_adversarial_reserved_ids() -> None:
    rng = random.Random(12345)
    for trial in range(100):
        use_custom = rng.random() < 0.4
        if use_custom:
            n = rng.randint(2, 8)
            cbeats = [
                {
                    "id": f"B{i}",
                    "label": f"B{i}",
                    "required": rng.random() < 0.6 or i == n - 1,
                    "require_grounding": rng.random() < 0.4,
                    "prereqs": [f"B{j}" for j in range(i) if rng.random() < 0.3],
                }
                for i in range(n)
            ]
            b_pool = [b["id"] for b in cbeats]
            pat = "auto"
        else:
            cbeats = None
            pat = rng.choice(["auto", *STORY_PATTERNS.keys()])
            b_pool = [b["id"] for b in STORY_PATTERNS[rng.choice(list(STORY_PATTERNS.keys()))]["beats"]]
        cons = [{"id": f"C{k}", "text": f"懸念{k}"} for k in range(rng.randint(0, 4))]
        frags = [
            {
                "id": f"F{k}",
                "text": f"断片{k}",
                "beat": rng.choice(b_pool) if rng.random() < 0.75 else "",
                "evidence_type": rng.choice(["hypothesis", "qualitative", "quantitative"]),
                "addresses_concerns": [c["id"] for c in cons if rng.random() < 0.25],
            }
            for k in range(rng.randint(0, 12))
        ]
        max_q = rng.choice([0, 1, 2, 3, 5])
        r1 = audit_story_skeleton(f"Fuzz {trial}", fragments=frags, pattern=pat, audience_concerns=cons, custom_beats=cbeats, max_questions=max_q)
        assert (r1["verdict"] == "READY") == (r1["deficit_total"] == 0)
        assert (r1["readiness_pct"] == 100) == (r1["deficit_total"] == 0)
        assert r1["all_question_count"] == r1["deficit_total"]
        assert len(r1["next_questions"]) == min(max(1, max_q), r1["deficit_total"])

        # Permutation invariance
        shuf = list(frags)
        rng.shuffle(shuf)
        r2 = audit_story_skeleton(f"Fuzz {trial}", fragments=shuf, pattern=pat, audience_concerns=cons, custom_beats=cbeats, max_questions=max_q)
        assert (r1["verdict"], r1["pattern"], r1["deficit_total"], r1["readiness_pct"]) == (
            r2["verdict"],
            r2["pattern"],
            r2["deficit_total"],
            r2["readiness_pct"],
        )
        assert_valid_mermaid_flowchart(export_logic_mermaid(r1, mode="auto")["mermaid"])

    # Reserved Mermaid IDs + XSS payloads in custom_beats
    adv = audit_story_skeleton(
        theme='攻撃"テスト"\n<script>alert(1)</script>',
        custom_beats=[
            {"id": "end", "label": "<b>背景</b>", "required": True, "prereqs": []},
            {"id": "subgraph", "label": "課題; #x | y \\ z", "required": True, "require_grounding": True, "prereqs": ["end"]},
            {"id": "class", "label": "打ち手 `t`", "required": True, "prereqs": ["subgraph"]},
        ],
        fragments=[{"id": "end", "text": '断片 "a"\r\n<b>b</b>', "beat": "class", "evidence_type": "hypothesis"}],
        audience_concerns=[{"id": "click", "text": '漏洩 "r" <svg>'}],
    )
    mm_adv = export_logic_mermaid(adv, mode="auto")
    assert_valid_mermaid_flowchart(mm_adv["mermaid"])
    _assert_no_internal_jargon(mm_adv["tldr"])

    # Garbage non-dict items + duplicate prereqs + duplicate concern IDs + 3-node cycle
    assert audit_story_skeleton(
        "cycle3",
        custom_beats=[
            {"id": "a", "prereqs": ["b"]},
            {"id": "b", "prereqs": ["c"]},
            {"id": "c", "prereqs": ["a"]},
        ],
    )["verdict"] == "INVALID_INPUT"
    dup_res = audit_story_skeleton(
        "dup",
        custom_beats=[{"id": "a", "label": "A", "prereqs": []}, {"id": "b", "label": "B", "prereqs": ["a", "a"]}],
        fragments=[None, 42, {"id": "f1", "text": "x", "beat": "b"}],  # type: ignore[list-item]
        audience_concerns=[None, "", {"id": "c1", "text": "1"}, {"id": "c1", "text": "2"}],  # type: ignore[list-item]
        max_questions=-3,
    )
    assert len(dup_res["next_questions"]) == 1
    assert_valid_mermaid_flowchart(export_logic_mermaid(dup_res, mode="auto")["mermaid"])


def test_builtin_story_patterns_schema_contract() -> None:
    expected = {
        "formal_proposal": [
            ("context", True, False, []),
            ("problem", True, True, ["context"]),
            ("root_cause", False, False, ["problem"]),
            ("solution", True, False, ["problem"]),
            ("evidence_roi", True, True, ["solution"]),
            ("risk_counter", False, False, ["solution"]),
            ("next_action", True, False, ["solution"]),
        ],
        "condition_to_value": [
            ("constraints", True, True, []),
            ("solution", True, False, ["constraints"]),
            ("evidence_roi", True, True, ["solution"]),
            ("risk_counter", False, False, ["solution"]),
            ("next_action", True, False, ["evidence_roi"]),
        ],
        "research_report": [
            ("context", True, False, []),
            ("findings", True, True, ["context"]),
            ("insight", True, False, ["findings"]),
            ("solution", True, False, ["insight"]),
            ("next_action", False, False, ["solution"]),
        ],
        "case_driven": [
            ("precedent", True, True, []),
            ("insight", True, False, ["precedent"]),
            ("solution", True, False, ["insight"]),
            ("risk_counter", False, False, ["solution"]),
            ("next_action", True, False, ["solution"]),
        ],
        "concept_pitch": [
            ("vision", True, False, []),
            ("problem", True, True, ["vision"]),
            ("solution", True, False, ["problem"]),
            ("evidence_roi", False, True, ["solution"]),
            ("next_action", True, False, ["solution"]),
        ],
        "mechanism_discussion": [
            ("context", True, False, []),
            ("solution", True, False, ["context"]),
            ("risk_counter", True, False, ["solution"]),
            ("next_action", True, False, ["risk_counter"]),
        ],
    }
    assert set(STORY_PATTERNS.keys()) == set(expected.keys())
    for pat, exp_beats in expected.items():
        actual = [
            (b["id"], b["required"], b["require_grounding"], b["prereqs"])
            for b in STORY_PATTERNS[pat]["beats"]
        ]
        assert actual == exp_beats, f"Schema mismatch in {pat}: {actual}"

