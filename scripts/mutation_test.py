"""Pure-stdlib shadow AST mutation tester for all 16 `mcp/slide_logic/` modules.

Never mutates repository files in-place. Each worker maintains its own copied `mcp/`
shadow directory, runs pytest with `SLIDE_STACK_MCP_DIR=<shadow>` and `PYTHONPATH=<shadow>`,
and restores the mutated file after every mutant.

Includes a startup canary check verifying that a forced mutant actually causes pytest to fail
(so stale imports or wrong paths can never produce fake 100% mutation scores).

Usage:
  uv run --python 3.11 --with pytest --with numpy --with 'mcp>=1.2.0,<2' \
    python scripts/mutation_test.py --max-per-module 25 --workers 4 --min-score 50.0
"""

from __future__ import annotations

import argparse
import ast
import concurrent.futures
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
MCP_SRC_DIR = REPO_ROOT / "mcp"

MODULE_TEST_MAP: dict[str, list[str]] = {
    "layer1_numbers.py": ["tests/test_unit_layer1_numbers.py"],
    "layer1_geometry.py": ["tests/test_unit_layer1.py", "tests/test_unit_layer1_global.py"],
    "layer2_argument.py": ["tests/test_unit_layer2.py", "tests/test_layer1_layer2.py"],
    "layer2_deck_argument.py": ["tests/test_unit_layer2_deck_argument.py"],
    "layer2_fix_search.py": ["tests/test_unit_layer2_fix_search.py"],
    "layer3_schema.py": ["tests/test_unit_layer3.py", "tests/test_layer3_solver.py"],
    "layer3_linter.py": ["tests/test_unit_layer3.py", "tests/test_layer3_solver.py"],
    "layer3_priors.py": ["tests/test_unit_layer3.py", "tests/test_layer3_solver.py"],
    "layer3_deck_rhythm.py": ["tests/test_unit_layer3_deck_rhythm.py"],
    "layer3_deck_budget.py": ["tests/test_unit_layer3_deck_budget.py"],
    "layer3_accessibility.py": ["tests/test_unit_layer3_accessibility.py"],
    "layer3_integrity.py": ["tests/test_unit_layer3_integrity.py"],
    "layer3_mermaid.py": ["tests/test_unit_logic_mermaid.py"],
    "layer3_story.py": ["tests/test_unit_layer3_story.py"],
    "layer3_verbalization.py": ["tests/test_unit_layer3_verbalization.py"],
    "layer3_solver.py": ["tests/test_unit_layer3.py", "tests/test_layer3_solver.py"],
}

REL_SWAP = {
    ast.Lt: (ast.LtE, "<", "<="),
    ast.LtE: (ast.Lt, "<=", "<"),
    ast.Gt: (ast.GtE, ">", ">="),
    ast.GtE: (ast.Gt, ">=", ">"),
    ast.Eq: (ast.NotEq, "==", "!="),
    ast.NotEq: (ast.Eq, "!=", "=="),
    ast.In: (ast.NotIn, "in", "not in"),
    ast.NotIn: (ast.In, "not in", "in"),
}

ARITH_SWAP = {
    ast.Add: (ast.Sub, "+", "-"),
    ast.Sub: (ast.Add, "-", "+"),
    ast.Mult: (ast.Div, "*", "/"),
    ast.FloorDiv: (ast.Mult, "//", "*"),
    ast.Mod: (ast.FloorDiv, "%", "//"),
}


@dataclass(frozen=True)
class Mutant:
    mutant_id: str
    module: str
    lineno: int
    kind: str
    desc: str
    # Index path in AST traversal of collected mutable nodes
    site_index: int
    line_preview: str


def _docstring_nodes(tree: ast.AST) -> set[int]:
    docs: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if node.body and isinstance(node.body[0], ast.Expr):
                val = node.body[0].value
                if isinstance(val, ast.Constant) and isinstance(val.value, str):
                    docs.add(id(val))
    return docs


def _skip_lines(source: str, tree: ast.AST) -> set[int]:
    lines = source.splitlines()
    skip: set[int] = set()
    for i, line in enumerate(lines, start=1):
        if "pragma: no cover" in line:
            skip.add(i)
    # Skip `if __name__ == "__main__":` blocks and entire `# pragma: no cover` classes/functions
    for node in ast.walk(tree):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            ln = getattr(node, "lineno", 0)
            if 1 <= ln <= len(lines) and "pragma: no cover" in lines[ln - 1]:
                end = getattr(node, "end_lineno", ln) or ln
                for k in range(ln, end + 1):
                    skip.add(k)
        elif isinstance(node, ast.If):
            test = node.test
            if (
                isinstance(test, ast.Compare)
                and isinstance(test.left, ast.Name)
                and test.left.id == "__name__"
            ):
                start = getattr(node, "lineno", 0)
                end = getattr(node, "end_lineno", start) or start
                for ln in range(start, end + 1):
                    skip.add(ln)
    return skip


def _collect_mutants_dfs(module_name: str, source: str, max_mutants: int) -> list[Mutant]:
    """Collect mutants using exact DFS order matching `_apply_mutant_dfs`."""
    tree = ast.parse(source)
    src_lines = source.splitlines()
    doc_ids = _docstring_nodes(tree)
    skip_lns = _skip_lines(source, tree)
    excluded_ids: set[int] = set(doc_ids)

    def _mark_subtree(n: ast.AST | None) -> None:
        if n is None:
            return
        for sub in ast.walk(n):
            excluded_ids.add(id(sub))

    for node in ast.walk(tree):
        if isinstance(node, ast.AnnAssign):
            _mark_subtree(node.annotation)
        elif isinstance(node, ast.arg):
            _mark_subtree(node.annotation)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            _mark_subtree(node.returns)
        elif isinstance(node, ast.Dict):
            for k in node.keys:
                _mark_subtree(k)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            _mark_subtree(node)
        elif isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant):
            excluded_ids.add(id(node.slice))
        # Skip string concatenation `a + b` when obviously string literal
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            if (isinstance(node.left, ast.Constant) and isinstance(node.left.value, str)) or (
                isinstance(node.right, ast.Constant) and isinstance(node.right.value, str)
            ):
                excluded_ids.add(id(node))
        # Skip f-string formatted expressions for numeric/string noise only where harmless? Keep them minimal: skip JoinedStr format_spec
        elif isinstance(node, ast.FormattedValue):
            _mark_subtree(node.format_spec)

    sites: list[Mutant] = []
    idx = 0

    def _record(node: ast.AST, kind: str, desc: str) -> None:
        nonlocal idx
        cur = idx
        idx += 1
        ln = int(getattr(node, "lineno", 0))
        if ln in skip_lns or id(node) in excluded_ids:
            return
        preview = src_lines[ln - 1].strip() if 1 <= ln <= len(src_lines) else ""
        # Skip pure log/debug print lines (they don't alter algorithmic behavior)
        if preview.startswith(("log_err(", "print(")):
            return
        # Skip `round(x, 0)` / `round(x, 1)` style noise? No, rounding precision matters; keep!
        sites.append(
            Mutant(
                mutant_id=f"{module_name}:{ln}:{kind}:{cur}",
                module=module_name,
                lineno=ln,
                kind=kind,
                desc=desc,
                site_index=cur,
                line_preview=preview[:110],
            )
        )

    class _Collector(ast.NodeVisitor):
        def visit_Compare(self, node: ast.Compare) -> None:
            if len(node.ops) == 1 and type(node.ops[0]) in REL_SWAP:
                _, sf, st = REL_SWAP[type(node.ops[0])]
                _record(node, "REL", f"{sf} -> {st}")
            self.generic_visit(node)

        def visit_BinOp(self, node: ast.BinOp) -> None:
            if type(node.op) in ARITH_SWAP:
                _, sf, st = ARITH_SWAP[type(node.op)]
                _record(node, "ARITH", f"{sf} -> {st}")
            self.generic_visit(node)

        def visit_BoolOp(self, node: ast.BoolOp) -> None:
            if isinstance(node.op, ast.And):
                _record(node, "BOOL", "and -> or")
            elif isinstance(node.op, ast.Or):
                _record(node, "BOOL", "or -> and")
            self.generic_visit(node)

        def visit_UnaryOp(self, node: ast.UnaryOp) -> None:
            if isinstance(node.op, ast.Not):
                _record(node, "NOT", "not x -> x")
            self.generic_visit(node)

        def visit_Constant(self, node: ast.Constant) -> None:
            if isinstance(node.value, bool):
                _record(node, "CONST_BOOL", f"{node.value} -> {not node.value}")
            elif isinstance(node.value, int) and not isinstance(node.value, bool) and node.value in (0, 1):
                _record(node, "CONST_NUM", f"{node.value} -> {1 - node.value}")
            elif isinstance(node.value, float) and node.value in (0.0, 1.0):
                _record(node, "CONST_NUM", f"{node.value} -> {1.0 - node.value}")

    _Collector().visit(tree)

    if max_mutants <= 0 or len(sites) <= max_mutants:
        return sites

    step = len(sites) / float(max_mutants)
    chosen: list[Mutant] = []
    seen_pos: set[int] = set()
    for i in range(max_mutants):
        pos = min(len(sites) - 1, int(i * step))
        while pos in seen_pos and pos + 1 < len(sites):
            pos += 1
        seen_pos.add(pos)
        chosen.append(sites[pos])
    return chosen


def _apply_mutant_dfs(source: str, target: Mutant) -> str:
    tree = ast.parse(source)
    idx = 0
    replaced = False

    class _Mutator(ast.NodeTransformer):
        def _hit(self) -> bool:
            nonlocal idx, replaced
            cur = idx
            idx += 1
            if cur == target.site_index:
                replaced = True
                return True
            return False

        def visit_Compare(self, node: ast.Compare) -> ast.AST:
            if len(node.ops) == 1 and type(node.ops[0]) in REL_SWAP:
                if self._hit():
                    new_cls, _, _ = REL_SWAP[type(node.ops[0])]
                    node.ops = [new_cls()]
                    return node
            return self.generic_visit(node)

        def visit_BinOp(self, node: ast.BinOp) -> ast.AST:
            if type(node.op) in ARITH_SWAP:
                if self._hit():
                    new_cls, _, _ = ARITH_SWAP[type(node.op)]
                    node.op = new_cls()
                    return node
            return self.generic_visit(node)

        def visit_BoolOp(self, node: ast.BoolOp) -> ast.AST:
            if isinstance(node.op, (ast.And, ast.Or)):
                if self._hit():
                    node.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
                    return node
            return self.generic_visit(node)

        def visit_UnaryOp(self, node: ast.UnaryOp) -> ast.AST:
            if isinstance(node.op, ast.Not):
                if self._hit():
                    return node.operand
            return self.generic_visit(node)

        def visit_Constant(self, node: ast.Constant) -> ast.AST:
            if isinstance(node.value, bool):
                if self._hit():
                    return ast.copy_location(ast.Constant(value=not node.value), node)
            elif isinstance(node.value, int) and not isinstance(node.value, bool) and node.value in (0, 1):
                if self._hit():
                    return ast.copy_location(ast.Constant(value=1 - node.value), node)
            elif isinstance(node.value, float) and node.value in (0.0, 1.0):
                if self._hit():
                    return ast.copy_location(ast.Constant(value=1.0 - node.value), node)
            return node

    mutated_tree = _Mutator().visit(tree)
    ast.fix_missing_locations(mutated_tree)
    if not replaced:
        raise RuntimeError(f"Failed to locate mutant site {target.mutant_id}")
    return ast.unparse(mutated_tree)


def _run_pytest_in_shadow(shadow_mcp: Path, test_files: list[str], timeout_s: float) -> str:
    env = os.environ.copy()
    env["SLIDE_STACK_MCP_DIR"] = str(shadow_mcp)
    env["PYTHONPATH"] = str(shadow_mcp)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    cmd = [
        sys.executable,
        "-m",
        "pytest",
        "-q",
        "-x",
        "--no-header",
        "--tb=no",
        "-p",
        "no:cacheprovider",
        *test_files,
    ]
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(REPO_ROOT),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=timeout_s,
            check=False,
        )
        return "KILLED" if proc.returncode != 0 else "SURVIVED"
    except subprocess.TimeoutExpired:
        return "TIMEOUT"


def _verify_canary(shadow_mcp: Path) -> None:
    """Confirm that mutating a real file in the shadow dir breaks pytest."""
    target = shadow_mcp / "slide_logic" / "layer1_numbers.py"
    orig = target.read_text(encoding="utf-8")
    try:
        # First confirm clean baseline passes
        base = _run_pytest_in_shadow(shadow_mcp, ["tests/test_unit_layer1_numbers.py"], timeout_s=20.0)
        if base != "SURVIVED":
            raise RuntimeError(f"Canary baseline test FAILED unexpectedly (status={base})")
        # Inject hard failure at top of module
        target.write_text("raise RuntimeError('MUTATION_CANARY')\n" + orig, encoding="utf-8")
        mut = _run_pytest_in_shadow(shadow_mcp, ["tests/test_unit_layer1_numbers.py"], timeout_s=20.0)
        if mut != "KILLED":
            raise RuntimeError("Canary mutant SURVIVED — shadow MCP directory is NOT being imported!")
    finally:
        target.write_text(orig, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Shadow AST mutation tester for slide-stack")
    parser.add_argument("--modules", type=str, default="all", help="Comma-separated module names or 'all'")
    parser.add_argument("--max-per-module", type=int, default=25, help="Stratified cap per module (0 = exhaustive)")
    parser.add_argument("--workers", type=int, default=min(6, os.cpu_count() or 2))
    parser.add_argument("--timeout", type=float, default=15.0)
    parser.add_argument("--min-score", type=float, default=0.0, help="Exit 1 if overall score < threshold (%)")
    parser.add_argument("--min-core-score", type=float, default=0.0, help="Exit 1 if CORE_MATH (7 mods) score < threshold (%)")
    parser.add_argument("--show-survivors", type=int, default=5, help="Max survivors printed per module")
    parser.add_argument("--json-out", type=str, default="", help="Optional JSON report path")
    args = parser.parse_args()

    t0 = time.perf_counter()
    if args.modules.strip().lower() == "all":
        modules = list(MODULE_TEST_MAP.keys())
    else:
        modules = [m.strip() for m in args.modules.split(",") if m.strip()]
        for m in modules:
            if m not in MODULE_TEST_MAP:
                raise SystemExit(f"Unknown module '{m}'. Choices: {sorted(MODULE_TEST_MAP)}")

    # Prepare one shadow MCP directory per worker thread
    tmp_root = Path(tempfile.mkdtemp(prefix="slide_stack_mut_"))
    try:
        worker_dirs: list[Path] = []
        for w in range(max(1, args.workers)):
            wd = tmp_root / f"w{w}" / "mcp"
            shutil.copytree(MCP_SRC_DIR, wd, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            worker_dirs.append(wd)

        # Verify canary on worker 0 before spending time mutating
        _verify_canary(worker_dirs[0])
        print("[CANARY OK] Shadow MCP import isolation verified.")

        # Collect mutants per module
        orig_sources: dict[str, str] = {}
        all_mutants: list[Mutant] = []
        total_available_by_mod: dict[str, int] = {}
        for mod in modules:
            src_path = MCP_SRC_DIR / "slide_logic" / mod
            src = src_path.read_text(encoding="utf-8")
            orig_sources[mod] = src
            full_cnt = len(_collect_mutants_dfs(mod, src, 0))
            selected = _collect_mutants_dfs(mod, src, args.max_per_module)
            total_available_by_mod[mod] = full_cnt
            all_mutants.extend(selected)

        print(f"Running {len(all_mutants)} mutants across {len(modules)} modules with {args.workers} workers...")

        free_workers: list[Path] = list(worker_dirs)
        lock = threading.Lock()
        cv = threading.Condition(lock)

        def _exec_mutant(m: Mutant) -> dict[str, Any]:
            with cv:
                while not free_workers:
                    cv.wait()
                wd = free_workers.pop()
            target_file = wd / "slide_logic" / m.module
            orig = orig_sources[m.module]
            try:
                mut_src = _apply_mutant_dfs(orig, m)
                target_file.write_text(mut_src, encoding="utf-8")
                status = _run_pytest_in_shadow(wd, MODULE_TEST_MAP[m.module], args.timeout)
            finally:
                target_file.write_text(orig, encoding="utf-8")
                with cv:
                    free_workers.append(wd)
                    cv.notify()
            return {
                "mutant_id": m.mutant_id,
                "module": m.module,
                "lineno": m.lineno,
                "kind": m.kind,
                "desc": m.desc,
                "line_preview": m.line_preview,
                "status": status,
            }

        results: list[dict[str, Any]] = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            futs = [pool.submit(_exec_mutant, m) for m in all_mutants]
            for fut in concurrent.futures.as_completed(futs):
                results.append(fut.result())

        # Aggregate per module
        per_mod: dict[str, dict[str, Any]] = {}
        tot_killed = 0
        tot_timeout = 0
        tot_survived = 0
        print("\n=== Mutation Testing Summary ===")
        print(f"{'Module':28s} {'Tested':>6s} {'Avail':>6s} {'Kill':>5s} {'TO':>4s} {'Surv':>5s} {'Score':>7s}")
        print("-" * 68)
        for mod in modules:
            m_res = [r for r in results if r["module"] == mod]
            killed = sum(1 for r in m_res if r["status"] == "KILLED")
            timeout = sum(1 for r in m_res if r["status"] == "TIMEOUT")
            survived = sum(1 for r in m_res if r["status"] == "SURVIVED")
            tested = len(m_res)
            score = ((killed + timeout) / tested * 100.0) if tested else 100.0
            tot_killed += killed
            tot_timeout += timeout
            tot_survived += survived
            survivors = sorted(
                [r for r in m_res if r["status"] == "SURVIVED"],
                key=lambda r: (r["lineno"], r["mutant_id"]),
            )
            per_mod[mod] = {
                "tested": tested,
                "available": total_available_by_mod[mod],
                "killed": killed,
                "timeout": timeout,
                "survived": survived,
                "score_pct": round(score, 2),
                "survivors": survivors,
            }
            print(
                f"{mod:28s} {tested:6d} {total_available_by_mod[mod]:6d} "
                f"{killed:5d} {timeout:4d} {survived:5d} {score:6.1f}%"
            )

        tot_tested = tot_killed + tot_timeout + tot_survived
        overall_score = ((tot_killed + tot_timeout) / tot_tested * 100.0) if tot_tested else 100.0
        core_mods = [
            "layer1_numbers.py",
            "layer2_deck_argument.py",
            "layer2_fix_search.py",
            "layer3_deck_budget.py",
            "layer3_deck_rhythm.py",
            "layer3_accessibility.py",
            "layer3_integrity.py",
            "layer3_mermaid.py",
            "layer3_story.py",
            "layer3_verbalization.py",
            "layer3_schema.py",
            "layer3_linter.py",
        ]
        c_res = [r for r in results if r["module"] in core_mods]
        c_kill = sum(1 for r in c_res if r["status"] in ("KILLED", "TIMEOUT"))
        core_score = (c_kill / len(c_res) * 100.0) if c_res else 100.0
        elapsed = time.perf_counter() - t0
        print("-" * 68)
        if c_res:
            c_avail = sum(total_available_by_mod[m] for m in core_mods if m in total_available_by_mod)
            print(
                f"{f'CORE_MATH ({len(core_mods)} mods)':28s} {len(c_res):6d} {c_avail:6d} "
                f"{c_kill:5d} {0:4d} {len(c_res)-c_kill:5d} {core_score:6.1f}%"
            )
        print(
            f"{'OVERALL':28s} {tot_tested:6d} {sum(total_available_by_mod.values()):6d} "
            f"{tot_killed:5d} {tot_timeout:4d} {tot_survived:5d} {overall_score:6.1f}%  ({elapsed:.1f}s)"
        )

        if args.show_survivors > 0:
            for mod in modules:
                survs = per_mod[mod]["survivors"]
                if survs:
                    print(f"\n[Survivors: {mod} ({len(survs)} total, showing up to {args.show_survivors})]")
                    for s in survs[: args.show_survivors]:
                        print(f"  L{s['lineno']:4d} [{s['kind']:10s}] {s['desc']:16s} | {s['line_preview']}")

        if args.json_out:
            out_p = Path(args.json_out)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(
                json.dumps(
                    {
                        "overall_score_pct": round(overall_score, 2),
                        "core_math_score_pct": round(core_score, 2),
                        "tested": tot_tested,
                        "killed": tot_killed,
                        "timeout": tot_timeout,
                        "survived": tot_survived,
                        "elapsed_sec": round(elapsed, 2),
                        "modules": per_mod,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
            print(f"\nJSON report saved: {out_p}")

        if overall_score < args.min_score:
            print(
                f"\nFAIL: overall mutation score {overall_score:.1f}% < threshold {args.min_score:.1f}%",
                file=sys.stderr,
            )
            raise SystemExit(1)
        if core_score < args.min_core_score:
            print(
                f"\nFAIL: CORE_MATH mutation score {core_score:.1f}% < threshold {args.min_core_score:.1f}%",
                file=sys.stderr,
            )
            raise SystemExit(1)
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    main()
