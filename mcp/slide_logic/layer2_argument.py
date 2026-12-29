"""Layer 2: Vertical argument structure solver (1-Token Logit + Harrier Pillar + DF-QuAD + backtracking).

Heavy ML imports (torch, transformers) are performed lazily inside CausalMCQLogitScorer only.
"""

from __future__ import annotations

import contextlib
import copy
import hashlib
import re
import sys
import threading
from typing import Any

import numpy as np

from slide_logic.layer1_geometry import (
    CALIBRATION_REBUTTAL,
    SCHEMES,
    SlideLogicEngine,
    log_err,
    resolve_torch_dtype,
    sigmoid,
    softmax_1d,
)


# ===========================================================================
# Layer 2 Constants (Balanced Anchor Calibration)
# ===========================================================================
EVIDENCE_BASE_TAU: dict[str, float] = {
    "quantitative": 0.85,  # 定量データ・実績・試算
    "qualitative": 0.65,   # 定性事実・現場観測・規定状況
    "hypothesis": 0.30,    # 未検証の仮説・主観見込み
}

CLAIM_PRIOR_TAU = 0.50
GHOST_ATTACK_TAU = 0.70
GHOST_ATTACK_WEIGHT = 0.35

CALIBRATION_STANCE: list[dict[str, str]] = [
    # Support (5)
    {
        "role": "support",
        "claim": "外来受付に自動精算機を導入すべきである",
        "item": "会計窓口の待ち時間が平均35分に達し、患者からの苦情が毎月20件以上発生している",
    },
    {
        "role": "support",
        "claim": "外来受付に自動精算機を導入すべきである",
        "item": "近隣病院の導入実績では会計待ち時間が70%短縮され、受付人員2名分の工数を削減できた",
    },
    {
        "role": "support",
        "claim": "配送倉庫に自律搬送ロボットを導入すべきである",
        "item": "ピッキング作業員の1日あたり歩行距離が15kmを超えており、慢性的な人手不足と離職が続いている",
    },
    {
        "role": "support",
        "claim": "配送倉庫に自律搬送ロボットを導入すべきである",
        "item": "導入費用は1,500万円だが夜間の人件費削減により14ヶ月で投資回収できる試算である",
    },
    {
        "role": "support",
        "claim": "自動精算機の全院導入判断に向けて、まず改修費用と高齢患者の運用課題を検証する小規模な試験運用を実施すべきである",
        "item": "導入費と電子カルテ改修費の合計が8,000万円にのぼり、今年度の設備予算を大きく超過している",
    },
    # Attack (5)
    {
        "role": "attack",
        "claim": "外来受付に自動精算機を導入すべきである",
        "item": "導入費と電子カルテ改修費の合計が8,000万円にのぼり、今年度の設備予算を大きく超過している",
    },
    {
        "role": "attack",
        "claim": "外来受付に自動精算機を導入すべきである",
        "item": "高齢患者の操作トラブル対策や医療情報ガイドラインの安全確認が未完了で運用許可が下りていない",
    },
    {
        "role": "attack",
        "claim": "配送倉庫に自律搬送ロボットを導入すべきである",
        "item": "現在の倉庫は床の段差と狭い通路が多く、ロボットが安全に走行できない構造的な障害がある",
    },
    {
        "role": "attack",
        "claim": "店舗のレジをすべて完全キャッシュレスへ切り替えるべきである",
        "item": "来店客の6割が現金決済を利用しており、現金廃止により売上が大幅減少する強い懸念がある",
    },
    {
        "role": "attack",
        "claim": "全店舗にAI需要予測システムを来月から一斉導入すべきである",
        "item": "各店舗のPOSデータ形式が統一されておらず、一斉導入すると発注処理が停止する重大な障害リスクがある",
    },
    # Leap (5)
    {
        "role": "leap",
        "claim": "飲食店の客単価を上げるため、店内の照明を暖色系へ変更すべきである",
        "item": "直近半年でランチタイムの客単価が950円から820円へ低下している",
    },
    {
        "role": "leap",
        "claim": "飲食店の客単価を上げるため、店内の照明を暖色系へ変更すべきである",
        "item": "暖色系の照明はリラックス効果を高めるという一般的な心理学の報告がある",
    },
    {
        "role": "leap",
        "claim": "新卒研修の満足度を上げるため、研修室のプロジェクターを4K対応へ買い替えるべきである",
        "item": "昨年度の新卒研修アンケートで実務への役立ち度スコアが前年比15ポイント低下した",
    },
    {
        "role": "leap",
        "claim": "新卒研修の満足度を上げるため、研修室のプロジェクターを4K対応へ買い替えるべきである",
        "item": "最新の4Kプロジェクターは映像の視認性が高いと家電レビュー誌で評価されている",
    },
    {
        "role": "leap",
        "claim": "経理部の月次決算の残業時間を削減するため、執務室の観葉植物を増やすべきである",
        "item": "室内に観葉植物を配置すると従業員のストレス指標が平均12%低下するという一般調査がある",
    },
    # Noise (5)
    {
        "role": "noise",
        "claim": "外来受付に自動精算機を導入すべきである",
        "item": "年末の親睦ボーリング大会の出欠回答を金曜日までに幹事へ連絡する必要がある",
    },
    {
        "role": "noise",
        "claim": "配送倉庫に自律搬送ロボットを導入すべきである",
        "item": "来月の祝日に伴い地域の資源ごみ回収日のスケジュールが変更される",
    },
    {
        "role": "noise",
        "claim": "店舗のレジをすべて完全キャッシュレスへ切り替えるべきである",
        "item": "社内サークルのフットサル練習会の場所が今月から市民体育館に変更された",
    },
    {
        "role": "noise",
        "claim": "新卒研修の満足度を上げるため、研修室のプロジェクターを4K対応へ買い替えるべきである",
        "item": "来週の水曜日にエレベーターの法定定期点検のため午前10時から1時間停止する",
    },
    {
        "role": "noise",
        "claim": "全店舗にAI需要予測システムを来月から一斉導入すべきである",
        "item": "社用車の冬季用スタッドレスタイヤへの交換予約を来週中に総務課へ提出すること",
    },
]

RE_POC_CLAIM = re.compile(r"(?:PoC|パイロット|試験運用|試験導入|事前検証|実証実験|小規模検証|調査を実施)")
RE_GENERAL_STAT = re.compile(r"(?:一般調査|調査がある|報告がある|統計では|研究では|とされている|レビュー誌)")


# ===========================================================================
# Layer 2 LLM Logit Backends (Stdout-Safe)
# ===========================================================================
class CausalMCQLogitScorer:  # pragma: no cover
    """Layer 2: 1-Token Logit Sensor (Qwen3.5-2B / Qwen3.5-4B / Gemma 4 等), stdout-safe."""

    STANCE_SYS = (
        "あなたは論理構造の厳密な判定器です。与えられた「主張」に対して「情報」が果たす論理的役割を、"
        "まず主張が「本格導入・一斉実行」を求めているのか「事前検証・PoC・小規模試験・調査」を求めているのかを見極めた上で、"
        "次の4つから最も適切な1文字（A, B, C, D）のみで回答してください。説明は不要です。\n"
        "A: 支持（主張されているアクションを実行すべき直接的な理由・根拠。"
        "現状の深刻な課題・損失・遅延、施策の有効性や費用対効果に加え、"
        "主張が「事前検証・PoC・小規模試験」である場合にその検証を必要とする未解決のリスク・高額コスト・未承認状態の提示もAになる）\n"
        "B: 反証（主張されているアクションそのものの実行を妨げる反対理由・成立を阻む障害や懸念。"
        "※注意：主張が「まず事前検証・PoC・小規模試験を行う」ことである場合、未解決の課題や高コストの存在は検証を妨げる反証(B)ではなく、検証すべき理由(A)である）\n"
        "C: 飛躍（主張と話題・領域は関連しているが、提示された事実・一般調査と主張する具体的手段との間に直接的な因果の橋渡しが欠けており、"
        "それだけでは主張する手段が目標達成に効く根拠にならない情報）\n"
        "D: 無関係（主張のテーマとは全く関係のない別部署の連絡や雑務ノイズ）"
    )

    REBUTTAL_SYS = (
        "あなたは論理構造の厳密な判定器です。「懸念点」に対して提示された「対策・事実」が、"
        "その懸念点を直接解消または十分に軽減するなら Y、解消しない・別論点の情報であれば N の1文字のみで回答してください。"
    )

    def __init__(self, model_name: str, device: str, dtype_arg: str = "auto"):
        with contextlib.redirect_stdout(sys.stderr):
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer

            self.torch = torch
            self.model_name = model_name
            self.device = device
            self.dtype = resolve_torch_dtype(dtype_arg, device)
            self.lock = threading.Lock()
            self.stance_cache: dict[tuple[str, str], dict[str, float]] = {}
            self.rebuttal_cache: dict[tuple[str, str], dict[str, float]] = {}

            log_err(f"Loading Layer 2 LLM Logit Scorer: {model_name} on {device} (dtype={self.dtype}) ...")
            self.tokenizer = AutoTokenizer.from_pretrained(model_name, padding_side="left", trust_remote_code=True)
            if self.tokenizer.pad_token is None:
                self.tokenizer.pad_token = self.tokenizer.eos_token
            try:
                m = AutoModelForCausalLM.from_pretrained(model_name, dtype=self.dtype, trust_remote_code=True)
            except TypeError:
                m = AutoModelForCausalLM.from_pretrained(model_name, torch_dtype=self.dtype, trust_remote_code=True)
            self.model = m.to(device)
            self.model.eval()

            self.choice_ids = {ch: int(self.tokenizer.encode(ch, add_special_tokens=False)[-1]) for ch in ("A", "B", "C", "D")}
            self.yn_ids = {ch: int(self.tokenizer.encode(ch, add_special_tokens=False)[-1]) for ch in ("Y", "N")}
            log_err(f"Layer 2 Scorer ready | choice_ids={self.choice_ids} yn_ids={self.yn_ids}")

    def _format_chat(self, sys_prompt: str, user_prompt: str) -> str:
        messages = [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_prompt},
        ]
        if hasattr(self.tokenizer, "apply_chat_template"):
            try:
                text = self.tokenizer.apply_chat_template(
                    messages, tokenize=False, add_generation_prompt=True, enable_thinking=False
                )
            except TypeError:
                text = self.tokenizer.apply_chat_template(
                    messages, tokenize=False, add_generation_prompt=True
                )
                if "qwen3" in self.model_name.lower() and "<think>" not in text:
                    text = text + "<think>\n\n</think>\n\n"
            return text
        return f"{sys_prompt}\n\n{user_prompt}\n回答："

    def _forward_last_logits(self, prompts: list[str], target_ids: list[int], batch_size: int = 4) -> list[list[float]]:
        torch = self.torch
        results: list[list[float]] = []
        with contextlib.redirect_stdout(sys.stderr):
            for start in range(0, len(prompts), batch_size):
                chunk = prompts[start : start + batch_size]
                enc = self.tokenizer(
                    chunk, return_tensors="pt", padding=True, truncation=True, max_length=1024
                ).to(self.device)
                with torch.no_grad():
                    logits = self.model(**enc).logits[:, -1, :]
                    sub = logits[:, target_ids].float().cpu().numpy()
                for row in sub:
                    results.append([float(x) for x in row])
        return results

    def score_stance_batch(self, pairs: list[tuple[str, str]], batch_size: int = 4) -> list[dict[str, float]]:
        with self.lock:
            missing = [p for p in dict.fromkeys(pairs) if p not in self.stance_cache]
            if missing:
                prompts = [
                    self._format_chat(
                        self.STANCE_SYS,
                        f"主張：{claim}\n情報：{item}\n\nこの情報の役割（A/B/C/Dの1文字のみ）：",
                    )
                    for claim, item in missing
                ]
                t_ids = [self.choice_ids["A"], self.choice_ids["B"], self.choice_ids["C"], self.choice_ids["D"]]
                rows = self._forward_last_logits(prompts, t_ids, batch_size=batch_size)
                for p, r in zip(missing, rows):
                    probs = softmax_1d(r)
                    self.stance_cache[p] = {
                        "z_A": r[0], "z_B": r[1], "z_C": r[2], "z_D": r[3],
                        "p_A": probs[0], "p_B": probs[1], "p_C": probs[2], "p_D": probs[3],
                    }
            return [self.stance_cache[p] for p in pairs]

    def score_rebuttal_batch(self, pairs: list[tuple[str, str]], batch_size: int = 4) -> list[dict[str, float]]:
        with self.lock:
            missing = [p for p in dict.fromkeys(pairs) if p not in self.rebuttal_cache]
            if missing:
                prompts = [
                    self._format_chat(
                        self.REBUTTAL_SYS,
                        f"懸念点：{att}\n対策・事実：{cand}\n\n直接解消・軽減するか（Y/Nの1文字のみ）：",
                    )
                    for att, cand in missing
                ]
                t_ids = [self.yn_ids["Y"], self.yn_ids["N"]]
                rows = self._forward_last_logits(prompts, t_ids, batch_size=batch_size)
                for p, (y, n) in zip(missing, rows):
                    diff = float(y - n)
                    self.rebuttal_cache[p] = {"logit_diff": diff, "prob_yes": sigmoid(diff)}
            return [self.rebuttal_cache[p] for p in pairs]


class DemoLLMScorer:
    def __init__(self):
        self.model_name = "DEMO-MCQ4 (offline)"
        self.device = "cpu"

    def score_stance_batch(self, pairs: list[tuple[str, str]], batch_size: int = 4) -> list[dict[str, float]]:
        out = []
        for c, it in pairs:
            h = int(hashlib.sha256(f"{c}||{it}".encode("utf-8")).hexdigest()[:8], 16)
            r = np.random.default_rng(h).normal(0.0, 1.5, size=4).tolist()
            p = softmax_1d(r)
            out.append({"z_A": r[0], "z_B": r[1], "z_C": r[2], "z_D": r[3], "p_A": p[0], "p_B": p[1], "p_C": p[2], "p_D": p[3]})
        return out

    def score_rebuttal_batch(self, pairs: list[tuple[str, str]], batch_size: int = 4) -> list[dict[str, float]]:
        out = []
        for a, c in pairs:
            h = int(hashlib.sha256(f"{a}||{c}".encode("utf-8")).hexdigest()[:8], 16)
            diff = float(np.random.default_rng(h).normal(0.0, 2.0))
            out.append({"logit_diff": diff, "prob_yes": sigmoid(diff)})
        return out


# ===========================================================================
# Layer 2 DF-QuAD Engine
# ===========================================================================
def run_dfquad(
    claim_tau: float,
    nodes_tau: dict[str, float],
    sup_edges: list[tuple[str, str, float]],
    att_edges: list[tuple[str, str, float]],
    epistemic_ceiling: bool = True,
) -> dict[str, Any]:
    sigma: dict[str, float] = dict(nodes_tau)
    att_to_node: dict[str, list[tuple[str, float]]] = {}
    sup_to_node: dict[str, list[tuple[str, float]]] = {}
    for src, dst, w in att_edges:
        att_to_node.setdefault(dst, []).append((src, w))
    for src, dst, w in sup_edges:
        sup_to_node.setdefault(dst, []).append((src, w))

    for nid, tau in nodes_tau.items():
        if nid == "CLAIM":
            continue
        atts = att_to_node.get(nid, [])
        sups = sup_to_node.get(nid, [])
        if not atts and not sups:
            continue
        s_val = 1.0 - float(np.prod([1.0 - w * nodes_tau.get(u, 0.5) for u, w in sups])) if sups else 0.0
        a_val = 1.0 - float(np.prod([1.0 - w * nodes_tau.get(u, 0.5) for u, w in atts])) if atts else 0.0
        if s_val >= a_val:
            sigma[nid] = tau + (1.0 - tau) * (s_val - a_val)
        else:
            sigma[nid] = tau - tau * (a_val - s_val)

    c_sups = sup_to_node.get("CLAIM", [])
    c_atts = att_to_node.get("CLAIM", [])
    s_claim = 1.0 - float(np.prod([1.0 - w * sigma.get(u, 0.5) for u, w in c_sups])) if c_sups else 0.0
    a_claim = 1.0 - float(np.prod([1.0 - w * sigma.get(u, 0.5) for u, w in c_atts])) if c_atts else 0.0

    if s_claim >= a_claim:
        raw_sigma_c = claim_tau + (1.0 - claim_tau) * (s_claim - a_claim)
    else:
        raw_sigma_c = claim_tau - claim_tau * (a_claim - s_claim)

    real_sup_taus = [nodes_tau[u] for u, _ in c_sups if not u.startswith("GHOST_")]
    ceiling_applied = False
    ceiling_val = 1.0
    sigma_c = raw_sigma_c
    if epistemic_ceiling and c_sups and real_sup_taus and s_claim >= a_claim:
        max_tau = max(real_sup_taus)
        ceiling_val = claim_tau + (1.0 - claim_tau) * max_tau
        if raw_sigma_c > ceiling_val:
            sigma_c = ceiling_val
            ceiling_applied = True

    sigma["CLAIM"] = sigma_c
    return {
        "sigma_claim": round(sigma_c, 4),
        "raw_sigma_claim": round(raw_sigma_c, 4),
        "support_agg": round(s_claim, 4),
        "attack_agg": round(a_claim, 4),
        "ceiling_applied": ceiling_applied,
        "ceiling_val": round(ceiling_val, 4),
        "node_sigmas": {k: round(v, 4) for k, v in sigma.items()},
    }


# ===========================================================================
# Layer 2 Core Engine (Argument Solver & Counterfactual Deficiency Backtracking)
# ===========================================================================
class ArgumentSolverEngine:
    """
    2階エンジン:
      - Harrier 0.6B（Layer 1 Engine 共有）で排他 Pillar 監査
      - Qwen3.5-2B（1-Token Logit + 20例 Prior Mean-Centering）で役割・反撃を自動計測
      - --no-llm-sensor（scorer=None）時は SKILL/人間からの role_override ベースで超軽量稼働
      - DF-QuAD 伝播 + Epistemic Grounding Ceiling + Ghost Attack + 反事実感度 Δσ(C) 逆算
    """

    def __init__(
        self,
        layer1: SlideLogicEngine,
        scorer: CausalMCQLogitScorer | DemoLLMScorer | None,
    ):
        self.l1 = layer1
        self.scorer = scorer
        self.cal: dict[str, Any] = {"llm_sensor_active": scorer is not None, "reb_sim_mid": round(layer1.reb_sim_mid, 4)}
        if scorer is not None:
            self._calibrate_llm()

    def _calibrate_llm(self) -> None:
        assert self.scorer is not None
        st_pairs = [(x["claim"], x["item"]) for x in CALIBRATION_STANCE]
        st_out = self.scorer.score_stance_batch(st_pairs)
        centered_rows = []
        for r in st_out:
            vec = np.array([r["z_A"], r["z_B"], r["z_C"], r["z_D"]], dtype=np.float64)
            centered_rows.append(vec - np.mean(vec))
        prior_bias = np.mean(np.stack(centered_rows, axis=0), axis=0)

        reb_pairs = [(x["attack"], x["candidate"]) for x in CALIBRATION_REBUTTAL]
        reb_out = self.scorer.score_rebuttal_batch(reb_pairs)
        r_pos = [r["logit_diff"] for x, r in zip(CALIBRATION_REBUTTAL, reb_out) if x["is_rebuttal"]]
        r_neg = [r["logit_diff"] for x, r in zip(CALIBRATION_REBUTTAL, reb_out) if not x["is_rebuttal"]]
        reb_mid = 0.5 * (float(np.mean(r_pos)) + float(np.mean(r_neg)))
        reb_span = max(0.5 * (float(np.mean(r_pos)) - float(np.mean(r_neg))), 0.25)

        self.cal.update(
            {
                "scorer_model": self.scorer.model_name,
                "prior_bias": [round(float(x), 4) for x in prior_bias],
                "reb_mid": round(reb_mid, 3),
                "reb_span": round(reb_span, 3),
            }
        )
        log_err(
            f"Layer 2 LLM Calibrated | model={self.scorer.model_name} | prior_bias={self.cal['prior_bias']} | reb_mid={self.cal['reb_mid']}"
        )

    @staticmethod
    def _normalize_items(raw_items: list[Any]) -> list[dict[str, Any]]:
        norm: list[dict[str, Any]] = []
        for idx, raw in enumerate(raw_items):
            if isinstance(raw, str):
                txt = raw.strip()
                if not txt:
                    continue
                norm.append({"id": f"d{idx}", "text": txt, "evidence_type": "qualitative"})
            elif isinstance(raw, dict):
                txt = str(raw.get("text", "")).strip()
                if not txt:
                    continue
                ev = str(raw.get("evidence_type", "qualitative")).strip().lower()
                if ev not in EVIDENCE_BASE_TAU:
                    ev = "qualitative"
                entry: dict[str, Any] = {
                    "id": str(raw.get("id") or f"d{idx}"),
                    "text": txt,
                    "evidence_type": ev,
                }
                for opt_k in ("role_override", "rebuts_override", "pillar_override", "weight_override"):
                    if raw.get(opt_k) is not None and str(raw.get(opt_k)).strip() != "":
                        entry[opt_k] = raw[opt_k]
                norm.append(entry)
        return norm

    def solve_argument(
        self,
        claim: str,
        items: list[Any],
        scheme: str = "decision_proposal",
        glossary: dict[str, str] | None = None,
        use_glossary: bool = True,
        pass_threshold: float = 0.70,
    ) -> dict[str, Any]:
        claim_clean = claim.strip()
        scheme_key = scheme if scheme in SCHEMES else "decision_proposal"
        scheme_info = SCHEMES[scheme_key]
        gloss = glossary or {}
        norm_items = self._normalize_items(items)

        if not norm_items:
            return {
                "verdict": "FAIL",
                "claim": claim_clean,
                "scheme": scheme_key,
                "sigma_claim": CLAIM_PRIOR_TAU,
                "message": "手持ちデータ（items）が 0 件のため主張を支持できません。",
                "deficiencies": [],
                "items": [],
            }

        claim_exp, _ = self.l1.expand_with_glossary(claim_clean, gloss, use_glossary)
        exp_texts = [self.l1.expand_with_glossary(it["text"], gloss, use_glossary)[0] for it in norm_items]

        # Stage 1: Harrier Pillar Classification + LLM 4-Class Stance (if active)
        st_out = (
            self.scorer.score_stance_batch([(claim_exp, et) for et in exp_texts])
            if self.scorer is not None
            else None
        )
        bias = np.array(self.cal["prior_bias"], dtype=np.float64) if self.scorer is not None else np.zeros(4)
        idx_to_role = ["support", "attack", "leap", "noise"]

        item_records: list[dict[str, Any]] = []
        for idx, (it, et) in enumerate(zip(norm_items, exp_texts)):
            sim_c = self.l1.arg_centered_sim(et, claim_exp)
            auto_pillar, pillar_sim = self.l1.map_pillar(et, scheme_key)
            pillar = str(it.get("pillar_override") or auto_pillar)
            tau = EVIDENCE_BASE_TAU[it["evidence_type"]]

            role_override = str(it.get("role_override", "")).strip().lower() or None
            rebuts_override = str(it.get("rebuts_override", "")).strip() or None

            probs_4c = None
            score_detail = "override/no-llm"
            sensor_role = "support"
            sensor_conf = 0.78

            if st_out is not None:
                r = st_out[idx]
                z_raw = np.array([r["z_A"], r["z_B"], r["z_C"], r["z_D"]], dtype=np.float64)
                z_cent = z_raw - np.mean(z_raw)
                z_cal = z_cent - bias
                p_cal = softmax_1d(z_cal.tolist())
                pred_idx = int(np.argmax(z_cal))
                sensor_role = idx_to_role[pred_idx]
                sensor_conf = float(p_cal[pred_idx])
                probs_4c = {
                    "A_sup": round(p_cal[0], 3),
                    "B_att": round(p_cal[1], 3),
                    "C_leap": round(p_cal[2], 3),
                    "D_noise": round(p_cal[3], 3),
                }
                score_detail = f"A={p_cal[0]:.2f} B={p_cal[1]:.2f} C={p_cal[2]:.2f} D={p_cal[3]:.2f}"

            if role_override in ("support", "attack", "rebuttal", "leap", "noise"):
                role = role_override
                source = "override"
                w_ov = it.get("weight_override")
                weight = float(w_ov) if w_ov is not None else (0.0 if role in ("leap", "noise") else 0.80)
            else:
                source = "llm_sensor" if self.scorer is not None else "default_support"
                role = "attack" if sensor_role == "attack" else "pending"
                weight = round(min(0.95, max(0.35, sensor_conf)), 3) if role == "attack" else 0.0

            item_records.append(
                {
                    "id": it["id"],
                    "text": it["text"],
                    "expanded_text": et,
                    "evidence_type": it["evidence_type"],
                    "tau": tau,
                    "sim_claim": round(sim_c, 3),
                    "raw_pillar": pillar,
                    "pillar": pillar,
                    "pillar_sim": pillar_sim,
                    "sensor_role": sensor_role,
                    "sensor_conf": round(sensor_conf, 3),
                    "probs_4c": probs_4c,
                    "score_detail": score_detail,
                    "role": role,
                    "role_source": source,
                    "edge_weight": round(weight, 3),
                    "rebuts": rebuts_override if role == "rebuttal" else None,
                    "rebuttal_margin": 0.0,
                    "rebuttal_sim": 0.0,
                }
            )

        # Stage 2: Rebuttal-First Search for pending items (only when LLM sensor active and attacks exist)
        attack_indices = [i for i, r in enumerate(item_records) if r["role"] == "attack"]
        if self.scorer is not None and attack_indices:
            reb_queries: list[tuple[int, int, float]] = []
            for a_idx in attack_indices:
                for r_idx, r_rec in enumerate(item_records):
                    if r_idx == a_idx or r_rec["role"] != "pending":
                        continue
                    sim_ra = self.l1.arg_centered_sim(r_rec["expanded_text"], item_records[a_idx]["expanded_text"])
                    reb_queries.append((r_idx, a_idx, sim_ra))

            if reb_queries:
                reb_out = self.scorer.score_rebuttal_batch(
                    [(item_records[a]["expanded_text"], item_records[r]["expanded_text"]) for r, a, _ in reb_queries]
                )
                best_reb_for_r: dict[int, tuple[int, float, float, float]] = {}
                for (r_idx, a_idx, sim_ra), ro in zip(reb_queries, reb_out):
                    margin = ro["logit_diff"]
                    norm_reb = (margin - self.cal["reb_mid"]) / self.cal["reb_span"]
                    same_pillar = (
                        item_records[r_idx]["raw_pillar"] != "none"
                        and item_records[r_idx]["raw_pillar"] == item_records[a_idx]["raw_pillar"]
                    )
                    strong_llm_reb = margin >= 1.73
                    sim_ok = (
                        (sim_ra >= self.cal["reb_sim_mid"] - 0.05)
                        or (same_pillar and sim_ra >= self.cal["reb_sim_mid"] - 0.12)
                        or strong_llm_reb
                    )
                    if sim_ok and norm_reb > 0.0 and margin > -0.5:
                        prev = best_reb_for_r.get(r_idx)
                        if prev is None or norm_reb > prev[1]:
                            best_reb_for_r[r_idx] = (a_idx, norm_reb, margin, sim_ra)

                for r_idx, (a_idx, norm_reb, margin, sim_ra) in best_reb_for_r.items():
                    item_records[r_idx]["role"] = "rebuttal"
                    item_records[r_idx]["rebuts"] = item_records[a_idx]["id"]
                    item_records[r_idx]["rebuttal_margin"] = round(margin, 3)
                    item_records[r_idx]["rebuttal_sim"] = round(sim_ra, 3)
                    item_records[r_idx]["edge_weight"] = round(min(0.95, max(0.55, sigmoid(1.2 * (0.5 + norm_reb)))), 3)

        # Stage 3: Finalize Pending Items
        for rec in item_records:
            if rec["role"] != "pending":
                continue
            sr = rec["sensor_role"]
            if sr == "noise":
                rec["role"] = "noise"
                rec["pillar"] = "none"
                rec["edge_weight"] = 0.0
            elif sr == "support":
                rec["role"] = "support"
                p_sup = rec["probs_4c"]["A_sup"] if rec["probs_4c"] else 0.78
                rec["edge_weight"] = round(min(0.95, max(0.45, p_sup)), 3)
            else:
                rec["role"] = "leap"
                rec["edge_weight"] = 0.0

        # Stage 4: QBAF Construction (rebutted attacks satisfy pillars; leaps do not)
        nodes_tau: dict[str, float] = {}
        sup_edges: list[tuple[str, str, float]] = []
        att_edges: list[tuple[str, str, float]] = []

        rebutted_attack_ids: set[str] = {
            rec["rebuts"] for rec in item_records if rec["role"] == "rebuttal" and rec.get("rebuts")
        }
        covered_pillars: set[str] = set()
        for rec in item_records:
            nid = rec["id"]
            role = rec["role"]
            if role == "noise":
                continue
            nodes_tau[nid] = rec["tau"]

            if role == "support":
                sup_edges.append((nid, "CLAIM", rec["edge_weight"]))
                if rec["pillar"] != "none":
                    covered_pillars.add(rec["pillar"])
            elif role == "attack":
                att_edges.append((nid, "CLAIM", rec["edge_weight"]))
                if nid in rebutted_attack_ids and rec["pillar"] != "none":
                    covered_pillars.add(rec["pillar"])
            elif role == "rebuttal" and rec.get("rebuts"):
                att_edges.append((nid, rec["rebuts"], rec["edge_weight"]))
                if rec["pillar"] != "none":
                    covered_pillars.add(rec["pillar"])

        leap_pillars = {rec["pillar"] for rec in item_records if rec["role"] == "leap" and rec["pillar"] != "none"}
        missing_pillars: list[dict[str, Any]] = []
        for req_p in scheme_info["required_pillars"]:
            if req_p not in covered_pillars:
                ghost_id = f"GHOST_{req_p}"
                nodes_tau[ghost_id] = GHOST_ATTACK_TAU
                att_edges.append((ghost_id, "CLAIM", GHOST_ATTACK_WEIGHT))
                missing_pillars.append(
                    {
                        "pillar": req_p,
                        "label": scheme_info["pillars"][req_p]["label"],
                        "ghost_id": ghost_id,
                        "has_unbridged_leap": req_p in leap_pillars,
                    }
                )

        qbaf = run_dfquad(
            claim_tau=CLAIM_PRIOR_TAU,
            nodes_tau=nodes_tau,
            sup_edges=sup_edges,
            att_edges=att_edges,
            epistemic_ceiling=True,
        )
        base_sigma = qbaf["sigma_claim"]

        # Stage 5: Counterfactual Sensitivity Δσ(C) Backtracking
        deficiencies: list[dict[str, Any]] = []

        for rec in item_records:
            if rec["role"] != "attack":
                continue
            aid = rec["id"]
            res_sig = qbaf["node_sigmas"].get(aid, rec["tau"])
            eff_pull = res_sig * rec["edge_weight"]
            is_rebutted = aid in rebutted_attack_ids

            if not is_rebutted and eff_pull >= 0.25:
                cf_nodes = dict(nodes_tau)
                cf_nodes["CF_REBUT"] = 0.80
                cf_att = list(att_edges) + [("CF_REBUT", aid, 0.80)]
                cf_res = run_dfquad(CLAIM_PRIOR_TAU, cf_nodes, sup_edges, cf_att, epistemic_ceiling=True)
                delta = round(cf_res["sigma_claim"] - base_sigma, 4)
                deficiencies.append(
                    {
                        "type": "UNDEFEATED_ATTACK",
                        "severity": "critical" if delta >= 0.04 else "info",
                        "target": aid,
                        "delta_sigma": delta,
                        "detail": f"未処理の反証「{rec['text']}」が主張を引き下げています (残存強度 {res_sig:.2f}, w={rec['edge_weight']:.2f})。",
                        "suggested_action": "この反証を打ち消す試算・緩和策を追加するか、主張を検証・PoCレベルへトーンダウンする案を evaluate_argument_edits で比較してください。",
                    }
                )
            elif is_rebutted and eff_pull >= 0.30 and base_sigma < pass_threshold:
                cf_nodes = dict(nodes_tau)
                cf_nodes["CF_REBUT2"] = 0.85
                cf_att = list(att_edges) + [("CF_REBUT2", aid, 0.85)]
                cf_res = run_dfquad(CLAIM_PRIOR_TAU, cf_nodes, sup_edges, cf_att, epistemic_ceiling=True)
                delta = round(cf_res["sigma_claim"] - base_sigma, 4)
                deficiencies.append(
                    {
                        "type": "PARTIALLY_MITIGATED_ATTACK",
                        "severity": "info",
                        "target": aid,
                        "delta_sigma": delta,
                        "detail": f"反証「{rec['text']}」は対策済みですが残存懸念があります (残存強度 {res_sig:.2f})。",
                        "suggested_action": "より定量的な対策データで補強すると論証強度が安定します。",
                    }
                )

        for mp in missing_pillars:
            gid = mp["ghost_id"]
            cf_nodes = {k: v for k, v in nodes_tau.items() if k != gid}
            cf_nodes["CF_PILLAR"] = 0.80
            cf_att = [e for e in att_edges if e[0] != gid]
            cf_sup = list(sup_edges) + [("CF_PILLAR", "CLAIM", 0.75)]
            cf_res = run_dfquad(CLAIM_PRIOR_TAU, cf_nodes, cf_sup, cf_att, epistemic_ceiling=True)
            delta = round(cf_res["sigma_claim"] - base_sigma, 4)
            sev = "info" if mp["has_unbridged_leap"] else ("critical" if delta >= 0.04 else "info")
            deficiencies.append(
                {
                    "type": "MISSING_PILLAR",
                    "severity": sev,
                    "target": mp["pillar"],
                    "delta_sigma": delta,
                    "detail": f"必須論点「{mp['label']}」を有効に支える根拠が 0 件です (追加で Δσ={delta:+.3f})。",
                    "suggested_action": f"「{mp['label']}」に関するファクト・試算をユーザーへ確認し追加してください。",
                }
            )

        for rec in item_records:
            if rec["role"] != "leap":
                continue
            lid = rec["id"]
            lpil = rec["pillar"]
            gid = f"GHOST_{lpil}"
            cf_nodes = {k: v for k, v in nodes_tau.items() if k != gid}
            cf_nodes[lid] = rec["tau"]
            cf_att = [e for e in att_edges if e[0] != gid]
            cf_sup = list(sup_edges) + [(lid, "CLAIM", 0.75)]
            cf_res = run_dfquad(CLAIM_PRIOR_TAU, cf_nodes, cf_sup, cf_att, epistemic_ceiling=True)
            delta = round(cf_res["sigma_claim"] - base_sigma, 4)
            sev = "critical" if delta >= 0.06 else "info"
            deficiencies.append(
                {
                    "type": "MISSING_WARRANT",
                    "severity": sev,
                    "target": lid,
                    "delta_sigma": delta,
                    "detail": f"「{rec['text']}」は主張と話題は近いが直接の因果・前提(Warrant)が欠落しています (補完で Δσ={delta:+.3f})。",
                    "suggested_action": "この事実がなぜ主張する具体施策に直結するのかを示す中間根拠（Warrant）を確認してください。",
                }
            )

        sup_recs = [r for r in item_records if r["role"] == "support"]
        if sup_recs and all(r["evidence_type"] == "hypothesis" for r in sup_recs):
            cf_nodes = dict(nodes_tau)
            for r in sup_recs:
                cf_nodes[r["id"]] = EVIDENCE_BASE_TAU["quantitative"]
            cf_res = run_dfquad(CLAIM_PRIOR_TAU, cf_nodes, sup_edges, att_edges, epistemic_ceiling=True)
            delta = round(cf_res["sigma_claim"] - base_sigma, 4)
            deficiencies.append(
                {
                    "type": "WEAK_EVIDENCE",
                    "severity": "critical" if delta >= 0.04 else "info",
                    "target": ",".join(r["id"] for r in sup_recs),
                    "delta_sigma": delta,
                    "detail": f"支持根拠がすべて未検証の仮説 (τ={EVIDENCE_BASE_TAU['hypothesis']}) のみです (定量化で Δσ={delta:+.3f})。",
                    "suggested_action": "少なくとも1つ以上の定量実績・検証データへ差し替えるか、検証計画（PoC）へ主張を調整してください。",
                }
            )

        deficiencies.sort(key=lambda d: d["delta_sigma"], reverse=True)
        critical_defs = [d for d in deficiencies if d["severity"] == "critical"]
        verdict = "PASS" if (base_sigma >= pass_threshold and not critical_defs) else "FAIL"

        # Stage 6: Hybrid Audit Hints (PoC scope & general stat warrant checks)
        audit_hints: list[dict[str, Any]] = []
        if RE_POC_CLAIM.search(claim_clean):
            poc_attacks = [r for r in item_records if r["role"] == "attack" and r["role_source"] != "override"]
            for pa in poc_attacks:
                audit_hints.append(
                    {
                        "code": "AUDIT_POC_SCOPE",
                        "target": pa["id"],
                        "message": (
                            f"主張は事前検証/PoC型ですが、項目「{pa['text']}」が自動センサーで attack 判定されました。"
                            "この懸念が『PoCで検証する対象（=support）』なのか、『PoC自体を止めるブロッカー（=attack）』なのかを確認し、前者なら role_override='support' で再評価してください。"
                        ),
                    }
                )
        for rec in item_records:
            if rec["role"] == "support" and rec["role_source"] != "override" and RE_GENERAL_STAT.search(rec["text"]):
                audit_hints.append(
                    {
                        "code": "AUDIT_GENERAL_STAT_WARRANT",
                        "target": rec["id"],
                        "message": (
                            f"項目「{rec['text']}」は一般調査・統計の引用を含んでいます。"
                            "主張する具体施策と目標の因果を本当に繋いでいるか（Warrant の欠落がないか）を監査し、飛躍なら role_override='leap' で再評価してください。"
                        ),
                    }
                )
        if self.scorer is None:
            no_ov = [r["id"] for r in item_records if r["role_source"] == "default_support"]
            if no_ov:
                audit_hints.append(
                    {
                        "code": "LIGHTWEIGHT_MODE_ROLE_HINT",
                        "targets": no_ov,
                        "message": "--no-llm-sensor（軽量モード）で稼働中のため、role_override 未指定項目は既定 support 扱いです。反証・反撃・飛躍・ノイズがある場合は role_override を明示指定してください。",
                    }
                )

        # Clean internal expanded_text before returning
        clean_records = []
        for rec in item_records:
            cp = dict(rec)
            cp.pop("expanded_text", None)
            clean_records.append(cp)

        return {
            "verdict": verdict,
            "claim": claim_clean,
            "scheme": scheme_key,
            "pass_threshold": pass_threshold,
            "sigma_claim": base_sigma,
            "qbaf": qbaf,
            "models": {
                "embedder": self.l1.embedder.model_name,
                "llm_sensor": self.scorer.model_name if self.scorer is not None else "disabled (--no-llm-sensor)",
            },
            "covered_pillars": sorted(covered_pillars),
            "missing_pillars": missing_pillars,
            "deficiencies": deficiencies,
            "critical_deficiency_count": len(critical_defs),
            "audit_hints": audit_hints,
            "items": clean_records,
            "edges": {
                "support": [{"src": s, "dst": d, "w": round(w, 3)} for s, d, w in sup_edges],
                "attack": [{"src": s, "dst": d, "w": round(w, 3)} for s, d, w in att_edges],
            },
        }

    def evaluate_argument_edits(
        self,
        claim: str,
        items: list[Any],
        scenarios: list[dict[str, Any]],
        scheme: str = "decision_proposal",
        glossary: dict[str, str] | None = None,
        use_glossary: bool = True,
        pass_threshold: float = 0.70,
    ) -> dict[str, Any]:
        """
        TDD for Arguments:
        複数の修正シナリオ（データ追加 / 仮説の定量化 / 役割補正 / 主張のトーンダウン）を
        DF-QuAD 上で一括シミュレーションし、論証強度の改善幅 Δσ(C) と PASS 可否でランキングする。
        """
        baseline = self.solve_argument(
            claim=claim,
            items=items,
            scheme=scheme,
            glossary=glossary,
            use_glossary=use_glossary,
            pass_threshold=pass_threshold,
        )
        base_sigma = baseline["sigma_claim"]
        base_items = self._normalize_items(items)

        evaluated: list[dict[str, Any]] = []
        for idx, sc in enumerate(scenarios):
            name = str(sc.get("name") or f"scenario_{idx+1}")
            sc_claim = str(sc.get("claim_override") or claim)
            remove_ids = set(sc.get("remove_ids") or [])
            cur_items = [copy.deepcopy(it) for it in base_items if it["id"] not in remove_ids]

            updates = sc.get("update_items") or []
            by_id = {it["id"]: it for it in cur_items}
            for up in updates:
                uid = str(up.get("id", ""))
                if uid in by_id:
                    for k, v in up.items():
                        if k != "id" and v is not None:
                            by_id[uid][k] = v

            for add_raw in (sc.get("add_items") or []):
                if isinstance(add_raw, str):
                    cur_items.append({"id": f"new_{len(cur_items)}", "text": add_raw, "evidence_type": "qualitative"})
                elif isinstance(add_raw, dict):
                    cp = dict(add_raw)
                    cp.setdefault("id", f"new_{len(cur_items)}")
                    cp.setdefault("evidence_type", "qualitative")
                    cur_items.append(cp)

            res = self.solve_argument(
                claim=sc_claim,
                items=cur_items,
                scheme=scheme,
                glossary=glossary,
                use_glossary=use_glossary,
                pass_threshold=pass_threshold,
            )
            evaluated.append(
                {
                    "name": name,
                    "claim": sc_claim,
                    "verdict": res["verdict"],
                    "sigma_claim": res["sigma_claim"],
                    "delta_sigma": round(res["sigma_claim"] - base_sigma, 4),
                    "critical_deficiency_count": res["critical_deficiency_count"],
                    "remaining_deficiencies": [
                        f"{d['type']}({d['target']}, +{d['delta_sigma']:.2f})"
                        for d in res["deficiencies"]
                        if d["severity"] == "critical"
                    ],
                    "audit_hint_count": len(res["audit_hints"]),
                }
            )

        evaluated.sort(
            key=lambda e: (
                0 if e["verdict"] == "PASS" else 1,
                e["critical_deficiency_count"],
                -e["sigma_claim"],
            )
        )

        return {
            "baseline": {
                "claim": baseline["claim"],
                "verdict": baseline["verdict"],
                "sigma_claim": base_sigma,
                "critical_deficiency_count": baseline["critical_deficiency_count"],
                "critical_deficiencies": [
                    f"{d['type']}({d['target']}, +{d['delta_sigma']:.2f})"
                    for d in baseline["deficiencies"]
                    if d["severity"] == "critical"
                ],
            },
            "best_scenario": evaluated[0]["name"] if evaluated else None,
            "ranked_scenarios": evaluated,
        }


# ===========================================================================
# Layer 2 QBAF Argument DAG HTML Template
# ===========================================================================
ARGUMENT_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8" />
<title>Argument Structure Solver Map (Layer 2 DF-QuAD)</title>
<style>
  body { margin:0; padding:24px; background:#0d1017; color:#e7ebf5; font-family:-apple-system,BlinkMacSystemFont,"Hiragino Sans",sans-serif; }
  .wrap { max-width:1020px; margin:0 auto; }
  .card { background:#151923; border:1px solid #283044; border-radius:12px; padding:16px; margin-bottom:14px; }
  h1 { margin:0 0 6px 0; font-size:18px; }
  h2 { margin:0 0 10px 0; font-size:14px; color:#9cc4ff; }
  .sub { font-size:12px; color:#8f99b2; }
  .def { background:#1c2231; border-left:3px solid #ff9f43; padding:9px 12px; border-radius:0 8px 8px 0; margin-top:8px; font-size:12.5px; }
  .def-info { opacity:0.75; border-left-style:dashed; }
  .def-UNDEFEATED_ATTACK { border-left-color:#ff6b6b; }
  .def-MISSING_PILLAR { border-left-color:#c59bff; }
  .def-WEAK_EVIDENCE { border-left-color:#6aa6ff; }
  .ok { background:rgba(46,204,113,0.12); border-left:3px solid #2ecc71; padding:9px 12px; border-radius:0 8px 8px 0; margin-top:8px; font-size:12.5px; color:#9bf2be; }
  table { width:100%; border-collapse:collapse; font-size:12px; }
  th, td { border-bottom:1px solid #283044; padding:6px 8px; text-align:left; }
  th { color:#8f99b2; background:#1c2231; }
  svg { width:100%; height:auto; display:block; }
</style>
</head>
<body>
<div class="wrap">
  <div class="card">
    <h1 id="title"></h1>
    <div class="sub" id="meta"></div>
    <div id="defs"></div>
  </div>
  <div class="card"><h2>QBAF 論証構造 DAG</h2><div id="dag"></div></div>
  <div class="card"><h2>手持ちデータ一覧</h2><div id="tbl"></div></div>
</div>
<script>
const D = __DATA_JSON__;
function esc(s){ return String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;"); }
document.getElementById("title").textContent = `主張 C: ${D.claim} [${D.verdict} / σ=${D.sigma_claim.toFixed(3)}]`;
document.getElementById("meta").textContent = `Embed: ${D.models.embedder} | Sensor: ${D.models.llm_sensor} | Scheme: ${D.scheme} | S=${D.qbaf.support_agg.toFixed(2)} / A=${D.qbaf.attack_agg.toFixed(2)}`;
document.getElementById("defs").innerHTML = D.deficiencies.length
  ? D.deficiencies.map(d => `<div class="def def-${d.type} ${d.severity==='info'?'def-info':''}"><strong>[${d.type} / ${d.severity}] Δσ(C) = +${d.delta_sigma.toFixed(3)}</strong><div>${esc(d.detail)}</div></div>`).join("")
  : `<div class="ok">論証成立 PASS — 重大な欠損はなく、十分な強度 σ(C)=${D.sigma_claim.toFixed(3)} で支えられています。</div>`;

const W=800, H=360, cx=W/2, cy=52;
const sups = D.items.filter(i=>i.role==="support");
const atts = D.items.filter(i=>i.role==="attack");
const rebs = D.items.filter(i=>i.role==="rebuttal");
const leaps = D.items.filter(i=>i.role==="leap");
const noises = D.items.filter(i=>i.role==="noise");
const ghosts = D.missing_pillars || [];
const pos = {};
const mids = [
  ...sups.map(x=>({id:x.id, kind:"support", label:`${x.id}: ${x.text.slice(0,14)}…`, sub:`τ=${x.tau} / w=${x.edge_weight}`})),
  ...leaps.map(x=>({id:x.id, kind:"leap", label:`${x.id}: ${x.text.slice(0,14)}…`, sub:"飛躍 (Missing Warrant)"})),
  ...atts.map(x=>({id:x.id, kind:"attack", label:`${x.id}: ${x.text.slice(0,14)}…`, sub:`σ=${D.qbaf.node_sigmas[x.id]} / w=${x.edge_weight}`})),
  ...ghosts.map(g=>({id:g.ghost_id, kind:"ghost", label:`欠損: ${g.label}`, sub:"Ghost Attack (w=0.35)"})),
];
const mN = Math.max(1, mids.length);
mids.forEach((m,i)=>{ pos[m.id] = { x: 85 + ((W-170)*(i+0.5))/mN, y: 190 }; });
rebs.forEach((r,i)=>{ const tp = pos[r.rebuts] || { x: 140+i*160, y:190 }; pos[r.id] = { x: tp.x, y: 310 }; });
let svg = `<defs>
  <marker id="ag" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 1 L10 5 L0 9 z" fill="#2ecc71"/></marker>
  <marker id="ar" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 1 L10 5 L0 9 z" fill="#ff6b6b"/></marker>
  <marker id="ab" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 1 L10 5 L0 9 z" fill="#6aa6ff"/></marker>
  <marker id="ap" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 1 L10 5 L0 9 z" fill="#c59bff"/></marker>
</defs>`;
mids.forEach(m=>{
  const p = pos[m.id];
  if(m.kind==="support") svg += `<line x1="${p.x}" y1="${p.y-24}" x2="${cx}" y2="${cy+26}" stroke="#2ecc71" stroke-width="2.2" marker-end="url(#ag)"/>`;
  else if(m.kind==="attack") svg += `<line x1="${p.x}" y1="${p.y-24}" x2="${cx}" y2="${cy+26}" stroke="#ff6b6b" stroke-width="2.2" marker-end="url(#ar)"/>`;
  else if(m.kind==="ghost") svg += `<line x1="${p.x}" y1="${p.y-24}" x2="${cx}" y2="${cy+26}" stroke="#c59bff" stroke-width="2" stroke-dasharray="5 4" marker-end="url(#ap)"/>`;
  else svg += `<line x1="${p.x}" y1="${p.y-24}" x2="${cx}" y2="${cy+26}" stroke="#ff9f43" stroke-width="1.8" stroke-dasharray="3 4"/>`;
});
rebs.forEach(r=>{ const p1=pos[r.id], p2=pos[r.rebuts]; if(p1&&p2) svg += `<line x1="${p1.x}" y1="${p1.y-22}" x2="${p2.x}" y2="${p2.y+26}" stroke="#6aa6ff" stroke-width="2.2" marker-end="url(#ab)"/>`; });
const cCol = D.verdict==="PASS" ? "#2ecc71" : "#ff6b6b";
svg += `<rect x="${cx-230}" y="${cy-26}" width="460" height="52" rx="10" fill="#1d2332" stroke="${cCol}" stroke-width="2.2"/>`;
svg += `<text x="${cx}" y="${cy-4}" text-anchor="middle" fill="#fff" font-size="12" font-weight="700">${esc(D.claim.slice(0,34))}${D.claim.length>34?'…':''}</text>`;
svg += `<text x="${cx}" y="${cy+14}" text-anchor="middle" fill="${cCol}" font-size="11" font-weight="700">σ(C) = ${D.sigma_claim.toFixed(3)} [${D.verdict}]</text>`;
const stMap = {support:"#2ecc71", attack:"#ff6b6b", leap:"#ff9f43", ghost:"#c59bff"};
mids.forEach(m=>{
  const p = pos[m.id];
  svg += `<rect x="${p.x-80}" y="${p.y-24}" width="160" height="48" rx="8" fill="#161a24" stroke="${stMap[m.kind]}" stroke-width="1.6" ${m.kind==='ghost'?'stroke-dasharray="4 3"':''}/>`;
  svg += `<text x="${p.x}" y="${p.y-4}" text-anchor="middle" fill="#e7ebf5" font-size="10.5" font-weight="600">${esc(m.label)}</text>`;
  svg += `<text x="${p.x}" y="${p.y+12}" text-anchor="middle" fill="#8f9ab3" font-size="9.5">${esc(m.sub)}</text>`;
});
rebs.forEach(r=>{
  const p = pos[r.id];
  svg += `<rect x="${p.x-84}" y="${p.y-22}" width="168" height="44" rx="8" fill="#161a24" stroke="#6aa6ff" stroke-width="1.6"/>`;
  svg += `<text x="${p.x}" y="${p.y-3}" text-anchor="middle" fill="#cfe2ff" font-size="10.5" font-weight="600">反撃 ${r.id}: ${esc(r.text.slice(0,12))}…</text>`;
  svg += `<text x="${p.x}" y="${p.y+12}" text-anchor="middle" fill="#8f9ab3" font-size="9.5">→ ${r.rebuts} (w=${r.edge_weight})</text>`;
});
if(noises.length) svg += `<text x="14" y="${H-10}" fill="#8f9ab3" font-size="10.5">枝刈りノイズ (${noises.length}件): ${noises.map(n=>n.id+':'+n.text.slice(0,12)+'…').join(' / ')}</text>`;
document.getElementById("dag").innerHTML = `<svg viewBox="0 0 ${W} ${H}">${svg}</svg>`;

document.getElementById("tbl").innerHTML = `<table><thead><tr><th>ID</th><th>内容</th><th>根拠種別</th><th>役割</th><th>由来</th><th>スロット</th><th>詳細</th></tr></thead><tbody>${
  D.items.map(it=>`<tr><td><strong>${esc(it.id)}</strong></td><td>${esc(it.text)}</td><td>${it.evidence_type} (${it.tau})</td><td>${it.role}${it.rebuts?'→'+it.rebuts:''}</td><td>${it.role_source}</td><td>${it.pillar}</td><td style="font-family:monospace;font-size:11px;">${esc(it.score_detail)}</td></tr>`).join("")
}</tbody></table>`;
</script>
</body>
</html>
"""
