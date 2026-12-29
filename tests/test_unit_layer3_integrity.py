"""Unit & adversarial tests for `slide_logic.layer3_integrity` (Track H)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from slide_logic.layer3_integrity import audit_deck_integrity


def _chart(unit: str = "億円", source: str = "社内DB (2026)") -> dict:
    return {"type": "Chart", "title": "推移", "unit": unit, "source": source, "series": [{"name": "A", "values": [1, 2]}]}


def _card(text: str = "正常") -> dict:
    return {"type": "Card", "title": "要約", "text": text}


def test_zero_ml_and_zero_numpy_imports() -> None:
    repo = Path(__file__).resolve().parent.parent
    code = (
        f"import sys; sys.path.insert(0, {str(repo / 'mcp')!r}); "
        "import slide_logic.layer3_integrity as m; "
        "assert not any(k in sys.modules for k in ('torch', 'transformers', 'numpy')); "
        "assert m.audit_deck_integrity([])['verdict'] == 'PASS'"
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr


def test_empty_deck_and_clean_hard_negatives() -> None:
    empty = audit_deck_integrity([])
    assert empty["verdict"] == "PASS"
    assert empty["summary"]["total_slides"] == 0

    hard_negatives = [
        "未定義エラーをすべて解消した",
        "スキーマ未定義フィールドの検出ロジック",
        "新制度の未定着部門に対して伴走支援を実施",
        "ラグランジュ未定乗数法による制約付き最適化",
        "重要確認事項を役員会議のアジェンダに追加",
        "概要確認ミーティングを来週月曜に開催",
        "必要確認項目をチェックリストに整備済み",
        "所要確認時間は平均15分へ短縮された",
        "主要確認ポイントを3点に整理して提示",
        "簡要確認フローで現場負荷を最小化",
        "大要確認の後に詳細設計フェーズへ移行",
        "TODOリスト管理機能を備えた社内ポータル",
        "TODOアプリ開発のROI試算結果",
        "TODO管理ツールを全事業部へ展開",
        "TODO機能の利用率は導入3ヶ月で78%",
        "TODO一覧画面のUI改善を実施",
        "TODO項目をスプリント計画へ自動連携",
        "TODOボードで進捗をリアルタイム可視化",
        "what to do を手順書として標準化した",
        "XXXLサイズのユニフォーム在庫を適正化",
        "XXLおよびXXXLの欠品率を2%以下へ改善",
        "第XXV回技術カンファレンスにて発表済み",
        "午前9:00 a.m.から午後5:00 p.m.まで稼働",
        "S1グレードの耐震性能を満たす新データセンター",
        "評価値と実績値の乖離を月次でモニタリング",
        "仮説検証サイクルを2週間から3日へ短縮",
        "STBD側のセンサー冗長化を完了",
        "ATODOという製品コード名を正式採用",
        "なぜ??という顧客の疑問に先回りして回答",
        "ToDoリストの作成自動化で月40時間を創出",
    ]
    slides = [
        {
            "slide_id": f"M{i}",
            "role": "main",
            "title": txt,
            "lead": txt,
            "notes": txt,
            "body": _card(txt),
        }
        for i, txt in enumerate(hard_negatives)
    ]
    res = audit_deck_integrity(slides)
    assert res["verdict"] == "PASS", res["violations"]


def test_positive_placeholders_detected() -> None:
    positives = [
        "日程はTBDです",
        "[TBD]",
        "[TBD: 見積確定後に記入]",
        "【TBD】",
        "［TBD：法務確認待ち］",
        "[TODO: グラフ差替]",
        "[FIXME: 数値更新]",
        "[XXX]",
        "【要確認】",
        "［未定：理事会承認前］",
        "TODO: グラフ差替",
        "FIXME 部門別数値を確定",
        "XXX 仮置き",
        "20XX年計画として提示",
        "予算XX万円を確保",
        "XX%改善の見込み",
        "??%の削減効果",
        "詳細未定???",
        "開始時期は未定。",
        "法務要確認",
        "仮値で試算済み",
        "Lorem ipsum dolor sit amet",
    ]
    for idx, txt in enumerate(positives):
        res = audit_deck_integrity([{"slide_id": f"P{idx}", "role": "main", "title": txt, "body": _card()}])
        assert res["verdict"] == "FAIL", f"Missed placeholder: {txt}"
        assert "INT_UNRESOLVED_PLACEHOLDER" in res["issue_codes"], txt


def test_duplicate_and_blank_ids() -> None:
    res = audit_deck_integrity([
        {"slide_id": "M1", "role": "main", "title": "a", "body": _card()},
        {"slide_id": "M1", "role": "appendix", "title": "b", "body": _card()},
        {"slide_id": "  ", "role": "main", "title": "c", "body": _card()},
        {"slide_id": None, "role": "main", "title": "d", "body": _card()},
    ])
    assert res["verdict"] == "FAIL"
    assert "INT_DUPLICATE_SLIDE_ID" in res["issue_codes"]
    assert len([v for v in res["violations"] if v["code"] == "INT_DUPLICATE_SLIDE_ID"]) == 3


def test_references_cycles_and_orphan_appendix() -> None:
    # Valid main <-> appendix cycle + diamond + 10-hop chain
    clean = [
        {"slide_id": "M1", "role": "main", "title": "主", "references": ["A1", "A2"], "body": _card()},
        {"slide_id": "A1", "role": "appendix", "title": "付1", "references": ["M1", "A3"], "body": _card()},
        {"slide_id": "A2", "role": "appendix", "title": "付2", "references": ["A3"], "body": _card()},
        {"slide_id": "A3", "role": "appendix", "title": "合流", "references": [], "body": _card()},
    ]
    res_ok = audit_deck_integrity(clean)
    assert res_ok["verdict"] == "PASS"
    assert res_ok["summary"]["reachable_count"] == 4
    assert res_ok["summary"]["orphan_appendix_ids"] == []

    # Broken/self/blank/None references + disconnected appendix cycle
    bad = [
        {"slide_id": "M1", "role": "main", "title": "主", "references": ["M1", "GHOST", "  ", None], "body": _card()},
        {"slide_id": "A1", "role": "appendix", "title": "孤立1", "references": ["A2"], "body": _card()},
        {"slide_id": "A2", "role": "appendix", "title": "孤立2", "references": ["A1"], "body": _card()},
    ]
    res_bad = audit_deck_integrity(bad)
    assert res_bad["verdict"] == "FAIL"
    assert "INT_BROKEN_REFERENCE" in res_bad["issue_codes"]
    assert res_bad["summary"]["orphan_appendix_ids"] == ["A1", "A2"]
    assert len([v for v in res_bad["violations"] if v["code"] == "INT_BROKEN_REFERENCE"]) == 4

    # Zero-main deck leaves appendices orphaned
    no_main = audit_deck_integrity([
        {"slide_id": "A1", "role": "appendix", "title": "付1", "body": _card()},
    ])
    assert "INT_ORPHAN_APPENDIX" in no_main["issue_codes"]
    assert no_main["summary"]["main_count"] == 0


def test_provenance_edge_cases_and_nested_ast() -> None:
    # Empty list / whitespace / placeholder-only sources must fail
    for bad_slide in (
        {"slide_id": "S1", "role": "main", "sources": [""], "body": {"type": "Chart", "unit": "億円"}},
        {"slide_id": "S1", "role": "main", "sources": ["  "], "body": {"type": "Chart", "unit": "%"}},
        {"slide_id": "S1", "role": "main", "footnote": "  ", "body": {"type": "Chart", "unit": "件"}},
        {"slide_id": "S1", "role": "main", "body": {"type": "Chart", "unit": "億円", "source": "[TBD]"}},
        {"slide_id": "S1", "role": "main", "body": {"type": "Split", "children": [{"type": "Split", "children": [{"type": "Chart", "source": "DB"}]}]}},
        {"slide_id": "S1", "role": "main", "body": {"type": "AssetSlot", "asset_ref": "", "status": "missing"}},
        {"slide_id": "S1", "role": "main", "body": {"type": "AssetSlot", "asset_ref": "placeholder.png", "status": "ready"}},
    ):
        res = audit_deck_integrity([bad_slide])
        assert res["verdict"] == "FAIL", bad_slide
        assert "INT_MISSING_DATA_PROVENANCE" in res["issue_codes"], bad_slide

    # Slide-level string source / footnote inherits cleanly; matrix source check is opt-in
    ok_inherit = audit_deck_integrity([
        {"slide_id": "S1", "role": "main", "footnote": "公式統計2026", "body": {"type": "Chart", "y_unit": "%"}},
        {"slide_id": "S2", "role": "main", "sources": "IR資料", "body": {"type": "Chart", "unit": "億円"}},
        {"slide_id": "S3", "role": "main", "body": {"type": "Matrix", "rows": [[{"text": "ok"}]]}},
    ])
    assert ok_inherit["verdict"] == "PASS"

    mat_req = audit_deck_integrity(
        [{"slide_id": "S3", "role": "main", "body": {"type": "Matrix", "rows": [[{"text": "ok"}]]}}],
        require_matrix_source=True,
    )
    assert "INT_MISSING_DATA_PROVENANCE" in mat_req["issue_codes"]

    # Disabling chart checks relaxes cleanly
    relaxed = audit_deck_integrity(
        [{"slide_id": "S1", "role": "main", "body": {"type": "Chart"}}],
        require_chart_unit=False,
        require_chart_source=False,
    )
    assert relaxed["verdict"] == "PASS"


def test_glossary_formats_and_glossary_path(tmp_path: Path) -> None:
    slides = [{
        "slide_id": "G1",
        "role": "main",
        "title": "用語テスト",
        "terms_used": ["arr", "Annual\u3000Recurring  Revenue", "NRR", "Net Retention Rate", "倉庫\u3000管理システム"],
        "body": _card(),
    }]
    res_dict = audit_deck_integrity(
        slides,
        glossary={
            "terms": [{"term": "ARR", "aliases": ["Annual Recurring Revenue"]}],
            "NRR": {"aliases": ["Net Retention Rate"]},
            "WMS": {"aliases": ["倉庫管理システム"]},
        },
    )
    assert res_dict["verdict"] == "PASS"

    # glossary_path loading
    gpath = tmp_path / "glossary.json"
    gpath.write_text(json.dumps({"ARR": {"aliases": ["Annual Recurring Revenue"]}}), encoding="utf-8")
    res_gp = audit_deck_integrity(
        [{"slide_id": "G1", "role": "main", "terms_used": ["ARR", "UNKNOWN"], "body": _card()}],
        glossary_path=str(gpath),
    )
    assert res_gp["verdict"] == "FAIL"
    assert res_gp["issue_codes"] == ["INT_UNDEFINED_GLOSSARY_TERM"]

    # Missing glossary_path is handled gracefully
    res_missing = audit_deck_integrity(
        [{"slide_id": "G1", "role": "main", "terms_used": ["UNKNOWN"], "body": _card()}],
        glossary_path=str(tmp_path / "does_not_exist.json"),
    )
    assert res_missing["issue_codes"] == ["INT_UNDEFINED_GLOSSARY_TERM"]


def test_scale_200_slides() -> None:
    slides = [
        {"slide_id": f"M{i}", "role": "main", "title": f"Slide {i}", "references": ["A0"] if i == 149 else [], "terms_used": ["ARR"], "body": _chart("億円", f"DB {i}")}
        for i in range(150)
    ] + [
        {"slide_id": f"A{j}", "role": "appendix", "title": f"App {j}", "references": [f"A{j+1}"] if j < 49 else [], "body": _card()}
        for j in range(50)
    ]
    res = audit_deck_integrity(slides, glossary=["ARR"])
    assert res["verdict"] == "PASS"
    assert res["summary"]["reachable_count"] == 200
    assert res["summary"]["appendix_count"] == 50
