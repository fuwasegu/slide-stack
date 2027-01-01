# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "mcp>=1.2.0,<2",
#   "torch>=2.4.0",
#   "transformers>=4.51.0",
#   "sentence-transformers>=4.1.0",
#   "numpy>=1.26.0",
#   "sentencepiece>=0.2.0",
#   "protobuf>=4.25.0",
# ]
# ///
"""
Slide Logic Solver MCP Server for slide-stack (v0.11.0: 3-Layer Architecture — All 28 Tools)

1階（横の幾何学 Linter・大域構造監査・厳密数値整合性監査・タイトル↔ボディ接地監査）・2階（縦の DF-QuAD 論証ソルバー・多段 DAG ソルバー・最小修正集合ソルバー）・
3階（再帰的 Blueprint AST / Layout IR ソルバー・Deck 視覚リズム監査・最適配分 DP・A11y/整合ゲート・Mermaid 論理図解・対話ストーリー骨格監査・言語化密度 Linter）を 1 本の決定論的 MCP サーバー（stdio）として統合提供する。
スライド描画（PowerPoint / Google Slides / HTML 等）はホストエージェント側へ委譲し、本サーバーは検証済み AST と確定座標 Layout IR の提供に専念する。

3層独立 Lazy Load（厳守）:
  - 3階ツール（18–22）、2階 `solve_deck_argument`（既定）・`find_minimal_argument_fix`、1階 `audit_deck_numbers`:
    純粋決定論的アルゴリズムのみ。Harrier も Qwen も一切ロードせず 0 秒起動。
  - 1階ツール（1–11） : 初回呼出時のみ Harrier 0.6B をロード。
  - 2階ツール（13–15）: 初回呼出時のみ Qwen3.5-2B をロード（--no-llm-sensor 時はロードしない）。

提供する MCP ツール（全 14 種）:
  [Layer 1: 横の整合性・概念座標系]
    1. scan_unknown_terms       : 2軸スキャナーで未知語（硬直）と多義語（可変）を自動抽出
    2. get_glossary             : プロジェクト用語集 (glossary.json) を読み込み
    3. update_glossary          : ヒアリングした1行定義を glossary.json へ追記・保存
    4. lint_slide               : 単一スライド（親＋兄弟）の段差・包含・重複・グルーピング案を診断
    5. lint_outline             : Markdown アウトライン（複数階層ツリー）の全親ノードを一括診断
    6. evaluate_rewrites        : リライト候補・新見出し候補を幾何空間で実測採点
    7. export_visual_map        : 1階ポアンカレ風ハイブリッドマップを HTML 書き出し

  [Layer 2: 縦の論証構造ソルバー ＆ 欠損逆算]
    8. solve_argument           : 主張 C × データ D から QBAF (DF-QuAD) を解き σ(C)・欠損 Δσ(C) を返却
    9. evaluate_argument_edits  : 複数修正シナリオを DF-QuAD 上で一括シミュレーション・ランキング
   10. export_argument_map      : 2階 QBAF 論証構造 DAG と欠損逆算リストを自己完結型 HTML 書き出し

  [Layer 3: 再帰的 Compositional Slide Compiler（純粋決定論的・0秒起動）]
   11. suggest_slide_topology   : 事前定義レイアウト Prior × 1階 AU 階層 × 2階 DF-QuAD から最適トポロジー候補を推薦
   12. lint_slide_layout        : 17規則 Linter + 2-Pass 高密度空間ソルバー（Layout IR & 占有率計測）
   13. evaluate_layout_edits    : 4種自動修復＋カスタム案を比較・ランキング

オフライン自己テスト:
  uv run mcp/slide_logic_mcp.py --self-test --demo
  uv run mcp/slide_logic_mcp.py --self-test --demo --no-llm-sensor
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
from pathlib import Path
from typing import Any

# Expose mcp/ directory on sys.path WITHOUT creating mcp/__init__.py (which would shadow PyPI `mcp`).
_MCP_DIR = str(Path(__file__).resolve().parent)
if _MCP_DIR not in sys.path:
    sys.path.insert(0, _MCP_DIR)

from slide_logic.layer1_geometry import (  # noqa: E402
    MAP_HTML_TEMPLATE,
    DemoEmbedder,
    SlideLogicEngine,
    UniversalEmbedder,
    load_glossary,
    log_err,
    resolve_device,
    save_glossary_entries,
)
from slide_logic.layer1_numbers import (  # noqa: E402
    audit_deck_numbers as _l1_audit_deck_numbers,
)
from slide_logic.layer2_argument import (  # noqa: E402
    ARGUMENT_HTML_TEMPLATE,
    ArgumentSolverEngine,
    CausalMCQLogitScorer,
    DemoLLMScorer,
)
from slide_logic.layer2_deck_argument import (  # noqa: E402
    solve_deck_argument as _l2_solve_deck_argument,
)
from slide_logic.layer2_fix_search import (  # noqa: E402
    find_minimal_argument_fix as _l2_find_minimal_argument_fix,
)
from slide_logic.layer3_accessibility import (  # noqa: E402
    audit_deck_accessibility as _l3_audit_deck_accessibility,
)
from slide_logic.layer3_deck_budget import (  # noqa: E402
    allocate_deck_budget as _l3_allocate_deck_budget,
)
from slide_logic.layer3_deck_rhythm import (  # noqa: E402
    lint_deck_visual_rhythm as _l3_lint_deck_visual_rhythm,
)
from slide_logic.layer3_integrity import (  # noqa: E402
    audit_deck_integrity as _l3_audit_deck_integrity,
)
from slide_logic.layer3_mermaid import (  # noqa: E402
    export_logic_mermaid as _l3_export_logic_mermaid,
)
from slide_logic.layer3_story import (  # noqa: E402
    audit_story_skeleton as _l3_audit_story_skeleton,
)
from slide_logic.layer3_verbalization import (  # noqa: E402
    lint_verbalization as _l3_lint_verbalization,
)
from slide_logic.layer3_priors import suggest_slide_topology as _l3_suggest_topology  # noqa: E402
from slide_logic.layer3_solver import (  # noqa: E402
    evaluate_layout_edits as _l3_evaluate_layout_edits,
    lint_and_solve_slide as _l3_lint_and_solve_slide,
)


# ===========================================================================
# 3-Layer Independent Lazy Engine Holder
# ===========================================================================
class DualLazyEngineHolder:
    """
    3層独立遅延ロード管理:
      - Layer 3 ツールは本 holder に一切触れず 0 秒起動（_l1, _l2 は None のまま）
      - get_layer1(): Embedder (Harrier 0.6B) のみを初回ロード
      - get_layer2(): Layer 1 を共有した上で、--no-llm-sensor でなければ Qwen3.5-2B を初回ロード
    """

    def __init__(
        self,
        embed_model: str,
        llm_model: str,
        no_llm_sensor: bool = False,
        device: str | None = None,
        dtype: str = "auto",
        demo: bool = False,
    ):
        self.embed_model = embed_model
        self.llm_model = llm_model
        self.no_llm_sensor = no_llm_sensor
        self.device = device
        self.dtype = dtype
        self.demo = demo
        self._l1: SlideLogicEngine | None = None
        self._l2: ArgumentSolverEngine | None = None
        self._lock = threading.Lock()

    def get_layer1(self) -> SlideLogicEngine:
        if self._l1 is None:
            with self._lock:
                if self._l1 is None:
                    if self.demo:
                        emb: UniversalEmbedder | DemoEmbedder = DemoEmbedder()
                    else:
                        dev = resolve_device(self.device)
                        emb = UniversalEmbedder(self.embed_model, device=dev)
                    self._l1 = SlideLogicEngine(emb)
        return self._l1

    def get_layer2(self) -> ArgumentSolverEngine:
        if self._l2 is None:
            l1 = self.get_layer1()
            with self._lock:
                if self._l2 is None:
                    if self.no_llm_sensor:
                        scorer: CausalMCQLogitScorer | DemoLLMScorer | None = None
                    elif self.demo:
                        scorer = DemoLLMScorer()
                    else:
                        dev = resolve_device(self.device)
                        scorer = CausalMCQLogitScorer(self.llm_model, device=dev, dtype_arg=self.dtype)
                    self._l2 = ArgumentSolverEngine(l1, scorer)
        return self._l2


# ===========================================================================
# MCP Server Wiring (FastMCP — All 14 Tools)
# ===========================================================================
def build_mcp_server(holder: DualLazyEngineHolder):
    try:
        from mcp.server.fastmcp import FastMCP
    except ModuleNotFoundError:
        from mcp.server.mcpserver import MCPServer as FastMCP

    mcp = FastMCP(
        name="slide-stack",
        instructions=(
            "Deterministic 3-layer logic linter, argument solver, and compositional slide compiler. "
            "Layer 1 checks horizontal granularity (AU), containment, overlap, and unknown terms. "
            "Layer 2 evaluates whether a claim C is supported by data D using QBAF (DF-QuAD), "
            "independent Harrier pillar auditing, and counterfactual deficiency backtracking (Δσ(C)). "
            "Layer 3 is pure deterministic (zero ML model load): recommends empirical topologies, "
            "runs the 17-rule semantic-visual & density linter (incl. L3_SPARSE_UNDERFILL), "
            "simulates 4 auto-repairs, and compiles unified SVG/HTML/editable PPTX (zero add_table()). "
            "Never fabricate a passing slide from insufficient evidence."
        ),
    )

    # --- Layer 1 Tools (1-7, 15-18) ---
    @mcp.tool()
    def scan_unknown_terms(
        texts: list[str],
        glossary_path: str | None = None,
        glossary: dict[str, str] | None = None,
        ignored_terms: list[str] | None = None,
    ) -> dict[str, Any]:
        """[Layer 1] テキスト群から未知語（硬直）と文脈多義語（可変）を2軸スキャナーで自動抽出します。"""
        eng = holder.get_layer1()
        g = load_glossary(glossary_path, glossary)
        return eng.scan_terms(texts=texts, glossary=g, ignored_terms=ignored_terms)

    @mcp.tool()
    def get_glossary(glossary_path: str) -> dict[str, Any]:
        """[Layer 1] 指定パスのプロジェクト用語集 JSON を読み込みます。"""
        g = load_glossary(glossary_path, None)
        return {"glossary_path": str(Path(glossary_path).expanduser().resolve()), "total_terms": len(g), "glossary": g}

    @mcp.tool()
    def update_glossary(glossary_path: str, entries: dict[str, str]) -> dict[str, Any]:
        """[Layer 1] ヒアリングした1行定義をプロジェクト用語集 JSON に追記・保存します。"""
        return save_glossary_entries(glossary_path, entries)

    @mcp.tool()
    def lint_slide(
        parent: str,
        items: list[str],
        glossary_path: str | None = None,
        glossary: dict[str, str] | None = None,
        use_glossary: bool = True,
        thresholds: dict[str, float] | None = None,
    ) -> dict[str, Any]:
        """[Layer 1] 単一スライド（親＋並列項目）の抽象度段差・包含・重複・グルーピング案を診断します。"""
        eng = holder.get_layer1()
        g = load_glossary(glossary_path, glossary)
        res = eng.lint_slide(parent=parent, items=items, glossary=g, use_glossary=use_glossary, thresholds=thresholds)
        res.pop("sim_on", None)
        for nd in res.get("nodes", []):
            nd.pop("x", None)
            nd.pop("y", None)
        return res

    @mcp.tool()
    def lint_outline(
        markdown_outline: str,
        glossary_path: str | None = None,
        glossary: dict[str, str] | None = None,
        use_glossary: bool = True,
        thresholds: dict[str, float] | None = None,
    ) -> dict[str, Any]:
        """[Layer 1] Markdown 多階層構成の全親ノードを一括診断します。"""
        eng = holder.get_layer1()
        g = load_glossary(glossary_path, glossary)
        return eng.lint_outline(markdown_outline=markdown_outline, glossary=g, use_glossary=use_glossary, thresholds=thresholds)

    @mcp.tool()
    def evaluate_rewrites(
        parent: str,
        items: list[str],
        target_index: int,
        candidates: list[str],
        glossary_path: str | None = None,
        glossary: dict[str, str] | None = None,
        use_glossary: bool = True,
    ) -> dict[str, Any]:
        """[Layer 1] リライト候補・新見出し候補を幾何空間で実測・採点しランキングします。"""
        eng = holder.get_layer1()
        g = load_glossary(glossary_path, glossary)
        return eng.evaluate_rewrites(
            parent=parent, items=items, target_index=target_index, candidates=candidates, glossary=g, use_glossary=use_glossary
        )

    @mcp.tool()
    def export_visual_map(
        parent: str,
        items: list[str],
        output_path: str,
        glossary_path: str | None = None,
        glossary: dict[str, str] | None = None,
        use_glossary: bool = True,
    ) -> dict[str, Any]:
        """[Layer 1] 単一スライドのポアンカレ風ハイブリッドマップを自己完結型 HTML へ書き出します。"""
        eng = holder.get_layer1()
        g = load_glossary(glossary_path, glossary)
        res = eng.lint_slide(parent=parent, items=items, glossary=g, use_glossary=use_glossary)
        out_p = Path(output_path).expanduser()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(MAP_HTML_TEMPLATE.replace("__DATA_JSON__", json.dumps(res, ensure_ascii=False)), encoding="utf-8")
        return {
            "output_path": str(out_p.resolve()),
            "status": res["status"],
            "spread_off_au": res["spread_off_au"],
            "warning_count": len(res["warnings"]),
        }

    @mcp.tool()
    def rank_information_contribution(
        items: list[str],
        parent: str | None = None,
        glossary_path: str | None = None,
        glossary: dict[str, str] | None = None,
        use_glossary: bool = True,
    ) -> dict[str, Any]:
        """[Layer 1] Facility Location LOO 相対寄与比で、削っても情報が落ちにくい冗長項目をランキングします。"""
        eng = holder.get_layer1()
        g = load_glossary(glossary_path, glossary)
        return eng.rank_information_contribution(items=items, parent=parent, glossary=g, use_glossary=use_glossary)

    @mcp.tool()
    def audit_mece_coverage(
        parent: str,
        items: list[str],
        ref_aspects: list[str] | None = None,
        glossary_path: str | None = None,
        glossary: dict[str, str] | None = None,
        use_glossary: bool = True,
        collapse_warn_2pt: float = -1.10,
        collapse_review_2pt: float = -0.90,
    ) -> dict[str, Any]:
        """[Layer 1] 中心化 Gram 行列の有効ランク比＋2点アフィン全面重複検知（ME 独立性）と参照観点の無次元被覆ギャップ比（CE 網羅性）を監査します。"""
        eng = holder.get_layer1()
        g = load_glossary(glossary_path, glossary)
        return eng.audit_mece_coverage(
            parent=parent,
            items=items,
            ref_aspects=ref_aspects,
            glossary=g,
            use_glossary=use_glossary,
            collapse_warn_2pt=collapse_warn_2pt,
            collapse_review_2pt=collapse_review_2pt,
        )

    @mcp.tool()
    def lint_deck_flow(
        slides: list[str],
        glossary_path: str | None = None,
        glossary: dict[str, str] | None = None,
        use_glossary: bool = True,
        step_jump_warn_2pt: float = 1.60,
        step_jump_review_2pt: float = 1.40,
        allow_bookend_echo: bool = True,
    ) -> dict[str, Any]:
        """[Layer 1] Deck 全体の主張軌跡から飛躍（Q25比＋2点アフィン距離）・局所逸脱・頁横断重複・逆戻り（2層排他・首尾呼応免除可）と蛇行度を診断します。"""
        eng = holder.get_layer1()
        g = load_glossary(glossary_path, glossary)
        return eng.lint_deck_flow(
            slides=slides,
            glossary=g,
            use_glossary=use_glossary,
            step_jump_warn_2pt=step_jump_warn_2pt,
            step_jump_review_2pt=step_jump_review_2pt,
            allow_bookend_echo=allow_bookend_echo,
        )

    @mcp.tool()
    def lint_matrix_axes(
        headers: list[str],
        rows: list[list[str]],
        glossary_path: str | None = None,
        glossary: dict[str, str] | None = None,
        use_glossary: bool = True,
    ) -> dict[str, Any]:
        """[Layer 1] 比較表の重複列軸・重複列除去後 Two-Way ANOVA ズレセル・列内 1 AU 粒度ブレを診断します。"""
        eng = holder.get_layer1()
        g = load_glossary(glossary_path, glossary)
        return eng.lint_matrix_axes(headers=headers, rows=rows, glossary=g, use_glossary=use_glossary)

    @mcp.tool()
    def audit_deck_numbers(
        metric_ledger: list[dict[str, Any]] | None = None,
        charts: list[dict[str, Any]] | None = None,
        matrices: list[dict[str, Any]] | None = None,
        breakdowns: list[dict[str, Any]] | None = None,
        formulas: list[dict[str, Any]] | None = None,
        conflict_rel_tol: float = 0.015,
        sum_rel_tol: float = 0.01,
        sum_abs_tol: float = 1.0,
        formula_rel_tol: float = 0.02,
        formula_abs_tol: float = 0.55,
    ) -> dict[str, Any]:
        """[Layer 1 / 0秒起動] 厳密有理数（Fraction）と次元単位変換で、頁間数値矛盾・単位次元混在・構成比/合計行不一致・ビジネス数式（回収期間/増減率/ROI）の算術矛盾を監査します。全許容誤差は 0.0 指定で厳密一致検査できます。"""
        return _l1_audit_deck_numbers(
            metric_ledger=metric_ledger,
            charts=charts,
            matrices=matrices,
            breakdowns=breakdowns,
            formulas=formulas,
            conflict_rel_tol=conflict_rel_tol,
            sum_rel_tol=sum_rel_tol,
            sum_abs_tol=sum_abs_tol,
            formula_rel_tol=formula_rel_tol,
            formula_abs_tol=formula_abs_tol,
        )

    # --- Layer 2 Tools (8-10) ---
    @mcp.tool()
    def solve_argument(
        claim: str,
        items: list[dict[str, Any] | str],
        scheme: str = "decision_proposal",
        glossary_path: str | None = None,
        glossary: dict[str, str] | None = None,
        use_glossary: bool = True,
        pass_threshold: float = 0.70,
    ) -> dict[str, Any]:
        """
        [Layer 2] 主張 C と手持ちデータ群 D から QBAF (DF-QuAD) を解き、論証強度 σ(C)・最適 DAG・
        反事実感度 Δσ(C) 降順の欠損リスト・ハイブリッド監査ヒント（audit_hints）を返します。
        """
        eng2 = holder.get_layer2()
        g = load_glossary(glossary_path, glossary)
        return eng2.solve_argument(
            claim=claim,
            items=items,
            scheme=scheme,
            glossary=g,
            use_glossary=use_glossary,
            pass_threshold=pass_threshold,
        )

    @mcp.tool()
    def evaluate_argument_edits(
        claim: str,
        items: list[dict[str, Any] | str],
        scenarios: list[dict[str, Any]],
        scheme: str = "decision_proposal",
        glossary_path: str | None = None,
        glossary: dict[str, str] | None = None,
        use_glossary: bool = True,
        pass_threshold: float = 0.70,
    ) -> dict[str, Any]:
        """[Layer 2] 複数の修正シナリオを DF-QuAD 上で一括シミュレーションし、PASS 可否と σ(C) 改善幅でランキングします。"""
        eng2 = holder.get_layer2()
        g = load_glossary(glossary_path, glossary)
        return eng2.evaluate_argument_edits(
            claim=claim,
            items=items,
            scenarios=scenarios,
            scheme=scheme,
            glossary=g,
            use_glossary=use_glossary,
            pass_threshold=pass_threshold,
        )

    @mcp.tool()
    def export_argument_map(
        claim: str,
        items: list[dict[str, Any] | str],
        output_path: str,
        scheme: str = "decision_proposal",
        glossary_path: str | None = None,
        glossary: dict[str, str] | None = None,
        use_glossary: bool = True,
        pass_threshold: float = 0.70,
    ) -> dict[str, Any]:
        """[Layer 2] 論証構造 DAG と欠損逆算リストを自己完結型 HTML へ書き出します。"""
        eng2 = holder.get_layer2()
        g = load_glossary(glossary_path, glossary)
        res = eng2.solve_argument(
            claim=claim,
            items=items,
            scheme=scheme,
            glossary=g,
            use_glossary=use_glossary,
            pass_threshold=pass_threshold,
        )
        out_p = Path(output_path).expanduser()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(
            ARGUMENT_HTML_TEMPLATE.replace("__DATA_JSON__", json.dumps(res, ensure_ascii=False)),
            encoding="utf-8",
        )
        return {
            "output_path": str(out_p.resolve()),
            "verdict": res["verdict"],
            "sigma_claim": res["sigma_claim"],
            "critical_deficiency_count": res["critical_deficiency_count"],
        }

    @mcp.tool()
    def solve_deck_argument(
        slides: list[dict[str, Any]],
        edges: list[dict[str, Any]],
        target_slide_id: str,
        pass_threshold: float = 0.70,
        check_edge_semantics: bool = False,
    ) -> dict[str, Any]:
        """[Layer 2 / 既定0秒起動] 複数スライドの論証連鎖を QBAF DAG（中心化双極伝播 Δ=2σ-1＋葉根拠推移上限）として解き、構造パラドックス（循環・孤立・極性矛盾・仮説ロンダリング）と大域ボトルネック順位を返します。check_edge_semantics=True 時のみ Layer 1 埋め込みで誤配線を監査します。"""
        l1_eng = holder.get_layer1() if check_edge_semantics else None
        return _l2_solve_deck_argument(
            slides=slides,
            edges=edges,
            target_slide_id=target_slide_id,
            pass_threshold=pass_threshold,
            check_edge_semantics=check_edge_semantics,
            layer1_engine=l1_eng,
        )

    @mcp.tool()
    def find_minimal_argument_fix(
        slides: list[dict[str, Any]],
        edges: list[dict[str, Any]],
        target_slide_id: str,
        pass_threshold: float = 0.70,
        fix_costs: dict[str, int] | None = None,
        cost_overrides: dict[str, int] | None = None,
        max_cost: int | None = None,
        max_fixes: int | None = None,
        rebuttal_weight: float = 0.80,
        support_weight: float = 0.80,
        allow_qualitative_upgrade: bool = True,
        allow_empty_slide_grounding: bool = True,
        max_alternatives: int = 3,
        max_search_nodes: int = 50_000,
    ) -> dict[str, Any]:
        """[Layer 2 / 0秒起動] 複数スライド QBAF DAG を FAIL → PASS へ反転させる最小コスト／最小手数の修正集合を厳密 Branch-and-Bound で算出します。構造矛盾は STRUCTURALLY_BLOCKED、到達不能は UNFIXABLE を厳密に返します。"""
        return _l2_find_minimal_argument_fix(
            slides=slides,
            edges=edges,
            target_slide_id=target_slide_id,
            pass_threshold=pass_threshold,
            fix_costs=fix_costs,
            cost_overrides=cost_overrides,
            max_cost=max_cost,
            max_fixes=max_fixes,
            rebuttal_weight=rebuttal_weight,
            support_weight=support_weight,
            allow_qualitative_upgrade=allow_qualitative_upgrade,
            allow_empty_slide_grounding=allow_empty_slide_grounding,
            max_alternatives=max_alternatives,
            max_search_nodes=max_search_nodes,
        )

    # --- Layer 3 Tools (15-20: Pure Deterministic, Zero ML Model Load) ---
    @mcp.tool()
    def suggest_slide_topology(
        primary_logic: str,
        secondary_logic: str | None = None,
        page_role: str | None = None,
        l2_result: dict[str, Any] | None = None,
        l1_result: dict[str, Any] | None = None,
        top_k: int = 3,
    ) -> dict[str, Any]:
        """[Layer 3 / 0秒起動] 事前定義レイアウト Prior × 1階 AU 階層 × 2階 DF-QuAD 結果から最適なスライドトポロジー候補を推薦します。未解消欠損は捏造せず [TBD: ...] プレースホルダーを挿入します。"""
        return _l3_suggest_topology(
            primary_logic=primary_logic,
            secondary_logic=secondary_logic,
            page_role=page_role,
            l2_result=l2_result,
            l1_result=l1_result,
            top_k=top_k,
        )

    @mcp.tool()
    def lint_slide_layout(
        slide_ast: dict[str, Any],
        theme: dict[str, str] | None = None,
        theme_path: str | None = None,
    ) -> dict[str, Any]:
        """[Layer 3 / 0秒起動] Compositional Slide AST に対し全17規則 Linter（L3_SPARSE_UNDERFILL 含む）と高密度 2-Pass 空間ソルバーを実行し、verdict・issues・metrics・layout_ir を返します。"""
        return _l3_lint_and_solve_slide(slide_ast=slide_ast, theme=theme, theme_path=theme_path)

    @mcp.tool()
    def evaluate_layout_edits(
        slide_ast: dict[str, Any],
        scenarios: list[dict[str, Any]] | None = None,
        include_auto_repairs: bool = True,
        theme: dict[str, str] | None = None,
        theme_path: str | None = None,
    ) -> dict[str, Any]:
        """[Layer 3 / 0秒起動] 4種自動修復（rebalance_ratios / cross_slide_zoom_extract / cross_slide_focus_step / cross_slide_carry_over）とカスタム案を一括評価・ランキングします。"""
        return _l3_evaluate_layout_edits(
            slide_ast=slide_ast,
            scenarios=scenarios,
            include_auto_repairs=include_auto_repairs,
            theme=theme,
            theme_path=theme_path,
        )

    @mcp.tool()
    def lint_deck_visual_rhythm(
        slides_ast: list[dict[str, Any]],
        theme: dict[str, str] | None = None,
        theme_path: str | None = None,
        suggest_repairs: bool = True,
        monotony_run_threshold: int = 3,
        max_accent_ratio: float = 0.52,
        risk_streak_threshold: int = 3,
        slide_risk_ratio_threshold: float = 0.35,
    ) -> dict[str, Any]:
        """[Layer 3 / 0秒起動] デッキ全体の骨格単調さ（同一シグネチャ連続）と意味強調色の過剰使用（accent_ratio / risk 連続）を監査し、単調打破の代替トポロジーを提案します。全閾値は引数で上書きできます。"""
        return _l3_lint_deck_visual_rhythm(
            slides_ast=slides_ast,
            theme=theme,
            theme_path=theme_path,
            suggest_repairs=suggest_repairs,
            monotony_run_threshold=monotony_run_threshold,
            max_accent_ratio=max_accent_ratio,
            risk_streak_threshold=risk_streak_threshold,
            slide_risk_ratio_threshold=slide_risk_ratio_threshold,
        )

    @mcp.tool()
    def allocate_deck_budget(
        slides: list[dict[str, Any]],
        time_budget_sec: int,
        max_slides: int | None = None,
    ) -> dict[str, Any]:
        """[Layer 3 / 0秒起動] 発表時間予算・枚数上限・必須 DAG 閉包制約の下で、厳密 2 次元 0-1 ナップサック DP により本編採用スライドと Appendix 退避スライドを決定し、最大剰余法で整数秒の発話時間を総和保存配分します。"""
        return _l3_allocate_deck_budget(
            slides=slides,
            time_budget_sec=time_budget_sec,
            max_slides=max_slides,
        )

    @mcp.tool()
    def audit_deck_accessibility(
        theme: dict[str, Any] | None = None,
        theme_path: str | None = None,
        extra_pairs: list[dict[str, Any]] | None = None,
        aa_normal_ratio: float = 4.5,
        aa_large_ratio: float = 3.0,
        cvd_method: str = "vienot_lms_lab",
        cvd_min_delta_e: float = 10.0,
        merge_default_theme: bool = True,
    ) -> dict[str, Any]:
        """[Layer 3 / 0秒起動] テーマ配色・明示ペアに対し W3C WCAG 2.1 相対輝度・コントラスト比（既定 AA 4.5:1 / 大文字・UI 3.0:1）および P/D/T 型色覚多様性（Viénot / Machado）を監査し、色相保存の二分探索による最小補正色を返します。"""
        return _l3_audit_deck_accessibility(
            theme=theme,
            theme_path=theme_path,
            extra_pairs=extra_pairs,
            aa_normal_ratio=aa_normal_ratio,
            aa_large_ratio=aa_large_ratio,
            cvd_method=cvd_method,
            cvd_min_delta_e=cvd_min_delta_e,
            merge_default_theme=merge_default_theme,
        )

    @mcp.tool()
    def audit_deck_integrity(
        slides: list[dict[str, Any]],
        glossary: list[Any] | dict[str, Any] | None = None,
        glossary_path: str | None = None,
        require_chart_unit: bool = True,
        require_chart_source: bool = True,
        require_matrix_source: bool = False,
    ) -> dict[str, Any]:
        """[Layer 3 / 0秒起動] 出荷前リリースゲートとして、ID重複/空白・未解決プレースホルダ・参照切れ/自己参照・孤立Appendix（循環対応BFS）・Chart/Matrix/AssetSlot の単位/出典欠落・glossary 未登録語を決定論的に一括監査します。"""
        return _l3_audit_deck_integrity(
            slides=slides,
            glossary=glossary,
            glossary_path=glossary_path,
            require_chart_unit=require_chart_unit,
            require_chart_source=require_chart_source,
            require_matrix_source=require_matrix_source,
        )

    @mcp.tool()
    def export_logic_mermaid(
        data: dict[str, Any],
        mode: str = "auto",
        direction: str | None = None,
        max_label_len: int = 44,
        include_styles: bool = True,
    ) -> dict[str, Any]:
        """[Layer 3 / 0秒起動] メモ・構成・各層の検証結果を、構文安全化された Mermaid 図（flowchart TD/LR）と専門用語なしの「つまり何？」要約（tldr）へ決定論的に変換します。mode は auto / argument / deck / hierarchy / flow / story。"""
        return _l3_export_logic_mermaid(
            data=data,
            mode=mode,
            direction=direction,
            max_label_len=max_label_len,
            include_styles=include_styles,
        )

    @mcp.tool()
    def audit_title_body_grounding(
        title: str,
        body_items: list[str],
        glossary_path: str | None = None,
        glossary: dict[str, str] | None = None,
        use_glossary: bool = True,
        review_resid: float = 0.80,
        warn_resid: float = 0.92,
    ) -> dict[str, Any]:
        """[Layer 1] タイトルとボディ項目群の噛み合わせを、クロスモデル安定な部分空間直交残差 subspace_resid ∈ [0, 1]（および抽象度差 au_gap）で診断し、OK / REVIEW / WARN ヒントを返します。全閾値は引数で上書き可能です。"""
        eng = holder.get_layer1()
        g = load_glossary(glossary_path, glossary)
        return eng.audit_title_body_grounding(
            title=title,
            body_items=body_items,
            glossary=g,
            use_glossary=use_glossary,
            review_resid=review_resid,
            warn_resid=warn_resid,
        )

    @mcp.tool()
    def audit_story_skeleton(
        theme: str,
        goal: str = "",
        fragments: list[dict[str, Any]] | None = None,
        pattern: str = "auto",
        audience_concerns: list[Any] | None = None,
        custom_beats: list[dict[str, Any]] | None = None,
        max_questions: int = 3,
    ) -> dict[str, Any]:
        """[Layer 3 / 0秒起動] 主題・ゴール・断片情報・聞き手の懸念から、ストーリー型の適合度 F1 ランキング・4段階認識論ラティス（空/仮説/定性/定量）・論理の飛び・有限回収束する質問優先キューを決定論的に算出します。"""
        return _l3_audit_story_skeleton(
            theme=theme,
            goal=goal,
            fragments=fragments,
            pattern=pattern,
            audience_concerns=audience_concerns,
            custom_beats=custom_beats,
            max_questions=max_questions,
        )

    @mcp.tool()
    def lint_verbalization(
        title: str = "",
        lead: str = "",
        items: list[str] | None = None,
        slide_role: str = "content",
        required_slots: list[str] | dict[str, str] | None = None,
        filled_slots: list[str] | dict[str, bool] | None = None,
        role_preset: str | None = None,
        check_heading: bool = True,
        check_modifiers: bool = True,
        check_actions: bool = True,
    ) -> dict[str, Any]:
        """[Layer 3 / 0秒起動] ラベル止め見出し（So What欠如）・アンカー不在の曖昧語/逃げ動詞を汎用検知します。必須スロット検査は決め打ちせず、required_slots/filled_slots 指定時（または明示的 role_preset 指定時）のみ実行します。"""
        return _l3_lint_verbalization(
            title=title,
            lead=lead,
            items=items,
            slide_role=slide_role,
            required_slots=required_slots,
            filled_slots=filled_slots,
            role_preset=role_preset,
            check_heading=check_heading,
            check_modifiers=check_modifiers,
            check_actions=check_actions,
        )

    return mcp


# ===========================================================================
# Self-Test Runner (Verifies 3-Layer Lazy Load + ALL 14 MCP Tools)
# ===========================================================================
def run_self_test(holder: DualLazyEngineHolder) -> None:
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        # --- Layer 3 FIRST: verify zero ML model load ---
        assert holder._l1 is None and holder._l2 is None
        topo = _l3_suggest_topology("contrast", page_role="decision")
        assert topo["candidates"]
        l3_slide = {
            "id": "st_l3",
            "title": "推奨案は投資対効果とリスク統制の両面で優位である",
            "lead_message": "評価軸ごとの比較と推奨根拠をタイル型マトリクスと高密度カードで整理する。",
            "intent": {"primary_logic": "contrast", "page_role": "decision"},
            "body": topo["candidates"][0]["ast_skeleton"],
            "overlays": topo["candidates"][0].get("recommended_overlays", []),
        }
        l3_res = _l3_lint_and_solve_slide(l3_slide)
        assert l3_res["verdict"] in ("PASS", "WARN"), f"Unexpected L3 fail: {l3_res['issues']}"
        assert "layout_ir" in l3_res and "root" in l3_res["layout_ir"]
        _l3_evaluate_layout_edits(l3_slide, include_auto_repairs=True)

        # Deck visual rhythm (zero ML load)
        rhythm_mono = _l3_lint_deck_visual_rhythm([l3_slide, l3_slide, l3_slide], suggest_repairs=True)
        assert any(i["code"] == "L3_DECK_TOPOLOGY_MONOTONY" for i in rhythm_mono["issues"])
        assert rhythm_mono["monotony_breaker"]["repaired"] is True
        assert rhythm_mono["monotony_breaker"]["new_max_run"] <= 2

        # Exact rational deck numeric audit (zero ML load)
        num_ok = _l1_audit_deck_numbers(
            metric_ledger=[
                {"slide": "S1", "entity": "案件", "metric": "費用", "period": "導入時", "value": 1200, "unit": "万円"},
                {"slide": "S2", "entity": "案件", "metric": "費用", "period": "導入時", "value": 0.12, "unit": "億円"},
            ]
        )
        assert num_ok["verdict"] == "PASS"
        num_bad = _l1_audit_deck_numbers(
            formulas=[
                {"kind": "payback_months", "label": "回収", "initial_cost": {"value": 1200, "unit": "万円"}, "annual_benefit": {"value": 2400, "unit": "万円"}, "stated": {"value": 18, "unit": "ヶ月"}}
            ]
        )
        assert num_bad["verdict"] == "WARN" and "NUM_FORMULA_CONFLICT" in num_bad["issue_codes"]

        # Exact 2D 0-1 knapsack budget allocator (zero ML load)
        bud = _l3_allocate_deck_budget(
            slides=[
                {"id": "S1", "title": "結論", "est_sec": 20, "value": 40.0, "mandatory": True},
                {"id": "S2", "title": "豆知識", "est_sec": 20, "value": 30.0},
                {"id": "S3", "title": "試算A", "est_sec": 50, "value": 56.0},
                {"id": "S4", "title": "試算B", "est_sec": 50, "value": 56.0},
                {"id": "S5", "title": "補足", "est_sec": 30, "value": 24.0},
            ],
            time_budget_sec=120,
            max_slides=5,
        )
        assert bud["status"] == "OPTIMAL" and bud["selected_ids"] == ["S1", "S3", "S4"]
        assert bud["total_allocated_sec"] == 120
        bud_inf = _l3_allocate_deck_budget(
            slides=[{"id": "S1", "est_sec": 80, "value": 10.0, "mandatory": True}],
            time_budget_sec=30,
        )
        assert bud_inf["status"] == "INFEASIBLE"

        # WCAG 2.1 accessibility & CVD audit (zero ML load)
        a11y_ok = _l3_audit_deck_accessibility()
        assert a11y_ok["verdict"] == "PASS"
        a11y_bad = _l3_audit_deck_accessibility(theme={"muted": "#9CA3AF", "risk": "#B91C1C", "recommendation": "#4D7C0F"})
        assert a11y_bad["verdict"] == "FAIL"
        assert "A11Y_TEXT_CONTRAST_FAIL" in a11y_bad["issue_codes"]
        assert "A11Y_CVD_CONFLICT" in a11y_bad["issue_codes"]

        # Pre-release deck integrity & reference closure gate (zero ML load)
        int_ok = _l3_audit_deck_integrity(
            slides=[
                {"slide_id": "M1", "role": "main", "title": "未定義エラー解消", "references": ["A1"], "terms_used": ["ARR"], "body": {"type": "Chart", "unit": "億円", "source": "社内DB"}},
                {"slide_id": "A1", "role": "appendix", "title": "詳細", "references": [], "body": {"type": "Card", "text": "TODOリスト管理機能"}},
            ],
            glossary=["ARR"],
        )
        assert int_ok["verdict"] == "PASS"
        int_bad = _l3_audit_deck_integrity(
            slides=[
                {"slide_id": "M1", "role": "main", "title": "案", "lead": "[TBD: 確認]", "references": ["NOPE"], "body": {"type": "Chart"}},
                {"slide_id": "A1", "role": "appendix", "title": "孤立", "body": {"type": "Card", "text": "ok"}},
            ],
        )
        assert int_bad["verdict"] == "FAIL" and {"INT_UNRESOLVED_PLACEHOLDER", "INT_BROKEN_REFERENCE", "INT_ORPHAN_APPENDIX", "INT_MISSING_DATA_PROVENANCE"}.issubset(set(int_bad["issue_codes"]))

        # Pure-stdlib Mermaid logic diagram & TL;DR exporter (zero ML load)
        mm_arg = _l3_export_logic_mermaid(
            data={"claim": "CRMを導入すべき", "verdict": "FAIL", "sigma_claim": 0.58, "items": [{"id": "d1", "text": "失注年3,000万円", "evidence_type": "quantitative", "role": "support"}, {"id": "d2", "text": "予算超過リスク", "evidence_type": "qualitative", "role": "attack"}]},
            mode="auto",
        )
        assert mm_arg["verdict"] == "OK" and mm_arg["mode"] == "argument" and mm_arg["mermaid"].startswith("flowchart ") and mm_arg["tldr"]["headline"]
        mm_deck = _l3_export_logic_mermaid(
            data={"slides": [{"id": "S1", "claim": "前提"}, {"id": "S2", "claim": "結論"}], "edges": [{"src": "S1", "dst": "S2", "kind": "support"}], "target_slide_id": "S2", "verdict": "FAIL", "sigma_target": 0.62},
            mode="deck",
        )
        assert mm_deck["verdict"] == "OK" and mm_deck["mode"] == "deck" and mm_deck["mermaid"].startswith("flowchart ")
        mm_hier = _l3_export_logic_mermaid(data={"parent": "売上拡大", "items": ["新規獲得", "単価向上"]}, mode="auto")
        assert mm_hier["verdict"] == "OK" and mm_hier["mode"] == "hierarchy" and mm_hier["mermaid"].startswith("flowchart ")
        mm_flow = _l3_export_logic_mermaid(data={"slides": [{"id": "M1", "title": "背景", "role": "main", "references": []}, {"id": "A1", "title": "補足", "role": "appendix"}]}, mode="flow")
        assert mm_flow["verdict"] == "OK" and mm_flow["mode"] == "flow" and mm_flow["mermaid"].startswith("flowchart ")

        # Pure-stdlib interactive story-skeleton auditor + Mermaid story view (zero ML load)
        st_res = _l3_audit_story_skeleton(
            theme="社内検索AI導入",
            goal="来期予算承認",
            fragments=[{"id": "F1", "text": "AI検索を入れたい", "beat": "solution", "evidence_type": "hypothesis"}],
            audience_concerns=["情報漏洩"],
        )
        assert st_res["verdict"] == "INCOMPLETE" and "STORY_UNSUPPORTED_LEAP" in st_res["issue_codes"]
        mm_story = _l3_export_logic_mermaid(data=st_res, mode="auto")
        assert mm_story["verdict"] == "OK" and mm_story["mode"] == "story" and mm_story["mermaid"].startswith("flowchart ")

        # Pure-stdlib verbalization density linter (zero ML load, zero forced roles)
        vb_bad = _l3_lint_verbalization(
            title="現状の課題",
            items=["業務を大幅に効率化する", "今後検討を進める"],
            required_slots={"owner": "担当"},
            filled_slots=[],
        )
        assert vb_bad["verdict"] == "WARN" and {"VERB_TOPIC_ONLY_HEADING", "VERB_UNANCHORED_MODIFIER", "VERB_NON_COMMITTAL_ACTION", "VERB_MISSING_SLOT"}.issubset(set(vb_bad["issue_codes"]))
        vb_ok = _l3_lint_verbalization(
            title="B案が費用・リスク両面で優位",
            items=["工数を月180時間→90時間へ50%削減する", "5月末までに移行方式を決定する"],
        )
        assert vb_ok["verdict"] == "PASS" and vb_ok["verbalization_score_pct"] == 100

        # Pure-deterministic Deck Argument DAG (zero ML load)
        launder_res = _l2_solve_deck_argument(
            slides=[
                {"id": "S1", "claim": "仮説1", "items": [
                    {"id": "h1", "evidence_type": "hypothesis", "role": "support", "weight": 0.9},
                    {"id": "h2", "evidence_type": "hypothesis", "role": "support", "weight": 0.9},
                ]},
                {"id": "S2", "claim": "仮説2", "items": [
                    {"id": "h3", "evidence_type": "hypothesis", "role": "support", "weight": 0.9},
                    {"id": "h4", "evidence_type": "hypothesis", "role": "support", "weight": 0.9},
                ]},
                {"id": "S3", "claim": "中間結論", "items": []},
                {"id": "S4", "claim": "最終結論", "items": []},
            ],
            edges=[
                {"src": "S1", "dst": "S3", "kind": "support", "weight": 0.9},
                {"src": "S2", "dst": "S3", "kind": "support", "weight": 0.9},
                {"src": "S3", "dst": "S4", "kind": "support", "weight": 0.9},
                {"src": "S1", "dst": "S4", "kind": "support", "weight": 0.85},
            ],
            target_slide_id="S4",
            check_edge_semantics=False,
        )
        assert launder_res["verdict"] == "FAIL" and launder_res["sigma_target"] <= 0.6501
        assert launder_res["laundering_detected"] is True

        # Exact minimal argument fix search (zero ML load)
        fix_opt = _l2_find_minimal_argument_fix(
            slides=[
                {"id": "A", "claim": "試算", "items": [{"id": "ah", "evidence_type": "hypothesis", "role": "support", "weight": 0.90}]},
                {"id": "T", "claim": "導入", "items": [{"id": "th", "evidence_type": "hypothesis", "role": "support", "weight": 0.72}, {"id": "ta", "evidence_type": "qualitative", "role": "attack", "weight": 0.45}]},
            ],
            edges=[{"src": "A", "dst": "T", "kind": "support", "weight": 0.92}],
            target_slide_id="T",
        )
        assert fix_opt["status"] == "OPTIMAL" and fix_opt["total_cost"] == 1
        assert _l2_solve_deck_argument(fix_opt["repaired_slides"], [{"src": "A", "dst": "T", "kind": "support", "weight": 0.92}], "T")["verdict"] == "PASS"
        fix_cyc = _l2_find_minimal_argument_fix(
            slides=[{"id": "A", "claim": "a", "items": []}, {"id": "B", "claim": "b", "items": []}],
            edges=[{"src": "A", "dst": "B", "kind": "support", "weight": 0.8}, {"src": "B", "dst": "A", "kind": "support", "weight": 0.8}],
            target_slide_id="B",
        )
        assert fix_cyc["status"] == "STRUCTURALLY_BLOCKED"
        assert holder._l1 is None and holder._l2 is None, "Layer 3 and pure Deck DAG must NEVER load Layer 1 or Layer 2!"

        # --- Layer 1 (Tools 1-7): must load _l1 only, NOT _l2 ---
        l1 = holder.get_layer1()
        assert holder._l1 is not None and holder._l2 is None

        gpath = str(Path(td) / "glossary.json")
        saved = save_glossary_entries(
            gpath,
            {
                "内製化支援": "開発体制がない組織に自社サービスの開発力を醸成する支援",
                "アセット": "AgentSkills や Linter などの開発支援ハーネス",
            },
        )
        assert saved["total_terms"] == 2
        sc = l1.scan_terms(["VXN連携の安定化", "ガバナンス整備"], glossary=load_glossary(gpath, None))
        assert sc["total_scanned"] >= 2

        items4 = ["採用強化", "AI駆動開発アセット開発", "AI駆動要件定義アセット開発", "Gitハンズオン"]
        ls = l1.lint_slide("内製化支援", items4, glossary=load_glossary(gpath, None))
        assert ls["item_count"] == 4

        md = "# 内製化支援\n- 採用強化\n  - 要件定義\n  - 面接設計\n- 開発基盤整備\n  - アセット開発\n  - Gitハンズオン\n"
        lo = l1.lint_outline(md, glossary=load_glossary(gpath, None))
        assert lo["summary"]["total_parent_nodes"] == 3

        rw = l1.evaluate_rewrites(
            parent="売上拡大",
            items=["新規獲得", "単価向上", "ボタン色変更"],
            target_index=2,
            candidates=["継続率向上", "解約率低減", "配色テスト"],
            glossary={},
        )
        assert rw["best_candidate"] is not None

        l1_html = Path(td) / "l1_map.html"
        l1_html.write_text(MAP_HTML_TEMPLATE.replace("__DATA_JSON__", json.dumps(ls, ensure_ascii=False)), encoding="utf-8")
        assert l1_html.stat().st_size > 2000

        ric = l1.rank_information_contribution(["顧客管理を一元化する", "売上予測精度を高める", "導入費用を圧縮する"], parent="CRM導入効果")
        assert len(ric["ranking_low_to_high"]) == 3
        mc = l1.audit_mece_coverage("CRM導入評価", ["入力負荷低減", "予測精度向上", "費用対効果"], ref_aspects=["操作性", "予測", "コスト", "セキュリティ"])
        assert mc["ce"]["available"] is True and len(mc["ce"]["aspect_gaps"]) == 4
        df = l1.lint_deck_flow(["現状課題が深刻", "原因は分断", "CRM導入で解決", "段階展開と効果検証"])
        assert df["tortuosity"] >= 1.0 - 1e-6
        mx = l1.lint_matrix_axes(["案", "効果", "費用"], [["A案", "改善", "100万"], ["B案", "向上", "200万"], ["C案", "短縮", "300万"]])
        assert mx["anova_energy_balance_err"] < 1e-9
        tb = l1.audit_title_body_grounding("CRM導入効果", ["入力工数を削減", "予測精度を向上", "費用を圧縮"])
        assert tb["pythagoras_err"] < 1e-9 and 0.0 <= tb["subspace_resid"] <= 1.0
        deck_sem = _l2_solve_deck_argument(
            slides=[
                {"id": "S1", "claim": "現状課題が深刻である", "items": [{"id": "e1", "evidence_type": "quantitative", "role": "support", "weight": 0.9}]},
                {"id": "S2", "claim": "新システム導入で解決する", "items": []},
            ],
            edges=[{"src": "S1", "dst": "S2", "kind": "support", "weight": 0.9}],
            target_slide_id="S2",
            check_edge_semantics=True,
            layer1_engine=l1,
        )
        assert deck_sem["edge_semantics"]["enabled"] is True
        assert holder._l2 is None, "Layer 1 must NOT load Layer 2!"

        # --- Layer 2 (Tools 8-10 + DF-QuAD Math Invariants) ---
        l2 = holder.get_layer2()
        if holder.no_llm_sensor:
            assert l2.scorer is None
        base_items = [
            {"id": "d0", "text": "失注が年3,000万円発生", "evidence_type": "quantitative", "role_override": "support", "pillar_override": "problem_urgency"},
            {"id": "d1", "text": "受注率12%向上が見込める", "evidence_type": "quantitative", "role_override": "support", "pillar_override": "solution_efficacy"},
            {"id": "d2", "text": "初期費用4,500万円で今期予算超過", "evidence_type": "quantitative", "role_override": "attack", "pillar_override": "feasibility_cost"},
            {"id": "d3", "text": "セキュリティ審査が未完了で承認未了", "evidence_type": "qualitative", "role_override": "attack", "pillar_override": "risk_mitigation"},
        ]
        s_raw = l2.solve_argument("B社CRMを来月全社一斉導入すべき", base_items)
        assert s_raw["verdict"] == "FAIL"
        assert any(d["type"] == "UNDEFEATED_ATTACK" and d["severity"] == "critical" for d in s_raw["deficiencies"])

        ed = l2.evaluate_argument_edits(
            claim="B社CRMを来月全社一斉導入すべき",
            items=base_items,
            scenarios=[
                {
                    "name": "案A: 補助金圧縮＋承認完了対策を追加",
                    "add_items": [
                        {"id": "d4", "text": "補助金で予算枠内1,200万円へ圧縮", "evidence_type": "quantitative", "role_override": "rebuttal", "rebuts_override": "d2", "pillar_override": "feasibility_cost"},
                        {"id": "d5", "text": "今週中にセキュリティ正式承認見込み", "evidence_type": "qualitative", "role_override": "rebuttal", "rebuts_override": "d3", "pillar_override": "risk_mitigation"},
                    ],
                },
                {
                    "name": "案B: 検証PoCへ主張をトーンダウン",
                    "claim_override": "まず移行コストとセキュリティ要件を検証する小規模PoCを実施すべき",
                    "update_items": [
                        {"id": "d2", "role_override": "support"},
                        {"id": "d3", "role_override": "support"},
                    ],
                },
            ],
        )
        assert ed["best_scenario"] is not None
        for sc_res in ed["ranked_scenarios"]:
            assert sc_res["verdict"] == "PASS", f"Expected PASS for scenario {sc_res}"
            assert sc_res["sigma_claim"] > s_raw["sigma_claim"] + 0.15

        leap_items = [
            {"id": "d0", "text": "解約率が8%から15%へ悪化", "evidence_type": "quantitative", "role_override": "support", "pillar_override": "problem_urgency"},
            {"id": "d1", "text": "ボタン配色統一でクリック率15%向上という一般調査がある", "evidence_type": "quantitative", "role_override": "leap", "pillar_override": "solution_efficacy"},
            {"id": "d2", "text": "配色変更は150万円で実装可能", "evidence_type": "quantitative", "role_override": "support", "pillar_override": "feasibility_cost"},
        ]
        s_leap = l2.solve_argument("解約率改善のためチャットボットの配色を刷新すべき", leap_items)
        assert s_leap["verdict"] == "FAIL"
        assert any(d["type"] == "MISSING_WARRANT" and d["severity"] == "critical" for d in s_leap["deficiencies"])

        poc_audit = l2.solve_argument(
            "まず小規模PoCを実施すべき",
            [{"id": "d0", "text": "クリック率向上という一般調査がある", "evidence_type": "quantitative"}],
        )
        assert "audit_hints" in poc_audit

        l2_html = Path(td) / "l2_arg_map.html"
        l2_html.write_text(ARGUMENT_HTML_TEMPLATE.replace("__DATA_JSON__", json.dumps(s_raw, ensure_ascii=False)), encoding="utf-8")
        assert l2_html.stat().st_size > 2000

    print("[SELF-TEST PASS] All 28 MCP tools (Layer 1: 13 + Layer 2: 5 + Layer 3: 10) + 3-layer lazy load verified!")


def main() -> None:  # pragma: no cover
    parser = argparse.ArgumentParser(description="Slide Logic Solver MCP Server v0.11.0 (3-Layer, 28 tools, stdio)")
    parser.add_argument(
        "--embed-model",
        type=str,
        default=os.environ.get("SLIDE_LOGIC_EMBED_MODEL", "microsoft/harrier-oss-v1-0.6b"),
        help="Layer 1 & Pillar Embedding model (default: microsoft/harrier-oss-v1-0.6b)",
    )
    parser.add_argument(
        "--llm-model",
        type=str,
        default=os.environ.get("SLIDE_LOGIC_LLM_MODEL", "Qwen/Qwen3.5-2B"),
        help="Layer 2 1-Token Logit LLM model (default: Qwen/Qwen3.5-2B)",
    )
    parser.add_argument(
        "--no-llm-sensor",
        action="store_true",
        help="Lightweight mode: disable Layer 2 LLM sensor and rely on Harrier Pillar Audit + DF-QuAD + role_override",
    )
    parser.add_argument("--device", type=str, default=None, help="mps / cuda / cpu")
    parser.add_argument("--dtype", type=str, choices=["auto", "bf16", "fp16", "fp32"], default="auto")
    parser.add_argument("--preload", action="store_true", help="Preload Layer 1 embedder at startup")
    parser.add_argument("--demo", action="store_true", help="Offline demo/test backends")
    parser.add_argument("--self-test", action="store_true", help="Run self-test for all 14 tools and exit")
    args = parser.parse_args()

    holder = DualLazyEngineHolder(
        embed_model=args.embed_model,
        llm_model=args.llm_model,
        no_llm_sensor=args.no_llm_sensor,
        device=args.device,
        dtype=args.dtype,
        demo=args.demo,
    )
    if args.self_test:
        run_self_test(holder)
        return
    if args.preload:
        holder.get_layer1()

    mcp = build_mcp_server(holder)
    mode_desc = "lightweight (--no-llm-sensor)" if args.no_llm_sensor else f"full (llm={args.llm_model})"
    log_err(f"Starting slide-stack MCP v0.11.0 over stdio | embed={args.embed_model} | layer2={mode_desc}")
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
