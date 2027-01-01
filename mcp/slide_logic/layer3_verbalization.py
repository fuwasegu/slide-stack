"""Layer 3: Pure-stdlib verbalization density linter (`lint_verbalization`).

0-second startup, zero ML / zero numpy dependencies, zero forced hardcoded roles.
Flags the deterministic core of consulting "言語化が足りない" feedback:

  1. `VERB_TOPIC_ONLY_HEADING`    : Topic-only noun label headings lacking a "So What?" assertion
                                    (exempting structural divider roles: cover/divider/agenda/appendix_cover;
                                    calendar/ordinal prefixes like "2026年度 " or "第2四半期 " do not fake quantification).
  2. `VERB_UNANCHORED_MODIFIER`   : Vague degree/change words (`大幅に`, `柔軟な`, `迅速化`, `改善`, `強化`, etc.)
                                    ONLY when lacking numeric, comparative, or concrete deliverable/deadline anchors.
  3. `VERB_NON_COMMITTAL_ACTION`  : Non-committal verbs (`検討する`, `精査する`, `対応する`, `推進する`, `など`, etc.)
                                    ONLY when lacking BOTH a concrete deadline AND a decision/deliverable anchor.
  4. `VERB_MISSING_SLOT` / `VERB_MISSING_SLOT_HINT` (Caller-Driven, ZERO Forced Roles):
                                    Skipped completely in universal mode (`required_slots=None, role_preset=None`).
                                    When caller passes `required_slots` (any custom business slots), exact
                                    set-difference against `filled_slots` produces `VERB_MISSING_SLOT` warnings.
                                    Opt-in convenience `role_preset` (`roadmap`/`decision`/`problem`/`proposal`/`risk`)
                                    emits text-heuristic `info` hints only when `filled_slots` is omitted.
"""

from __future__ import annotations

import re
from fractions import Fraction
from typing import Any

EXEMPT_HEADING_ROLES: frozenset[str] = frozenset({"cover", "divider", "agenda", "appendix_cover"})

# --- Track A1: Topic-Only Heading Patterns ---
_RE_HEADING_LEAD = re.compile(r"^[#■●・\d.\s]+")
_RE_CALENDAR_PREFIX = re.compile(r"^(?:20\d{2}年(?:度|Q[1-4]|\d{1,2}月)?|第[1-4]四半期|[A-Z]*Q[1-4])\s*")
_RE_QUANT_PROP = re.compile(
    r"(?:\d+(?:[.,]\d+)?\s*(?:%|％|円|万円|億円|千円|件|人|名|社|校|店舗|台|本|回|時間|分|秒|日|週間?|ヶ月|か月|カ月|倍|pt|ポイント|bp|個|項目|ステップ)|(?<!第)\d+(?:年|年間)\s*(?:で|に|間|以内|連続)|[半倍]減|倍増)"
)
_RE_TOPIC_ONLY_SUFFIX = re.compile(
    r"(?:について|に関して|のまとめ|の整理|の比較|の検討|の現状|の課題|の背景|の目的|の概要|の一覧|の推移|の分析|の調査|の結果|の方針|の計画|の体制|のスケジュール|の見積|のリスク|の提案|の対策|の要因|の原因|のロードマップ|のアーキテクチャ|のフロー|の仕組み|の定義|の確認|の共有|に向けた.{0,12}(?:方針|計画|スケジュール|ロードマップ|概要|まとめ|整理|取り組み概要|取り組み|方向性|進め方)|状況|概要|一覧|比較|分析|調査|まとめ|整理|推移|背景|目的|課題|方針|計画|体制|見積|見積もり|実績|日程|案|例|結果|要因|原因|構造|構成|全体像|ロードマップ|スケジュール|アジェンダ|目次|補足|参考|詳細|内訳|ポイント|論点|観点|要件|条件|制約|前提|特徴|メリット|デメリット|比較表|相関図|構成図|全体図|設計図|手順|ステップ|プロセス|動向|予算|計画案|戦略|展望|目標|戦略案|方向性|進め方|対応フロー|取り組み概要|KPI|ROI|SLA|Roadmap|Overview|Summary|Agenda|Architecture|Comparison|Risks?)$",
    re.IGNORECASE,
)
_RE_TOPIC_ASSERT_EXEMPT = re.compile(r"(?:は|が|を|：|:|→|vs\.?)")
_RE_DATED_ACTION_HEADING = re.compile(
    r"(?:20\d{2}年(?:度)?|\d{1,2}月|Q[1-4]|第[1-4]四半期|来期|今期|来月|今週).{0,10}(?:ローンチ|リリース|稼働|展開|開始|導入|移行|廃止|完了|切替|公開)"
)
_RE_CLAUSE = re.compile(r"(?:は|が|を|に(?:より|よって|向け|対し)|から.{1,20}(?:へ|に)|ため|ので|：|:|→|vs\.?)")
_RE_PREDICATE = re.compile(
    r"(?:優位|最適|妥当|必須|有効|深刻|重大|急増|急減|悪化|低下|上昇|増加|減少|拡大|縮小|解消|解決|開始|着手|実施|導入|移行|廃止|統一|統合|自動化|圧縮|削減|向上|改善|決定|承認|合意|完了|未了|発生|判明|見込み|推奨|必要|不要|可能|不可能|半減|倍増|不足|超過|遅れ|停滞|集中|分断|重複|欠落|優れる|劣る|鍵|柱|要|ゼロ化|達成|確立|抑制|維持|懸念|リスク高|高まる|上回る|下回る|突破|実現|限定|先送り|見送り|廃止する|開始する|する|した|なる|なった|ある|ない|いる|べき|すべき|できる|できない|である|確認済み)"
)
_RE_SENTENCE_END = re.compile(r"(?:。|！|？|べき|すべき|できる|できない|である|だった|する|した|なる|なった|ある|ない|いる|たい|ほしい|だ)$")
_RE_COMPACT_ASSERT = re.compile(
    r"(?:は|が).{1,30}(?:\d+点|\d+つ|\d+件|優位|最適|必須|必要|不要|可能|不可能|推奨|見送り|完了|未了)$"
)

# --- Track A2: Anchor-Aware Modifier & Action Patterns ---
_RE_VAGUE_MOD = re.compile(
    r"(?:大幅に|大幅な|適切に|適切な|柔軟に|柔軟な|効果的に|効果的な|効率的に|効率的な|迅速に|迅速な|迅速化|円滑に|円滑な|積極的に|積極的な|抜本的に|抜本的な|十分に|十分な|しっかりと|なるべく|適宜|随時|総合的に|総合的な|高度に|高度な|活性化|シームレスに|シームレスな|スムーズに|スムーズな|スピード感を持って|順次|いろいろと?)"
)
_RE_CHANGE_WORD = re.compile(
    r"(?:効率化|改善|向上|削減|強化|最適化|推進|高度化|安定化|標準化|加速|拡充|軽減|抑制|短縮|拡大|整備|刷新|見直し|シナジー(?:を創出)?|付加価値(?:を高め)?|生産性(?:を高め)?)"
)
_RE_NON_COMMIT = re.compile(
    r"(?:(?:検討|精査|協議|議論|対応|調整|確認|推進|見直し)(?:する|を進める|を進めて(?:いく|いきます|おります)?|を行う|を行って(?:いく|いきます)?|していく(?:予定)?|していきます|していきたい|していく|していきたい|予定|したい)|図る|目指す|努める|など|等[をがはにで。]|ブラッシュアップ|アップデートする)"
)
_RE_CALENDAR_DATE_STRIP = re.compile(r"(?:19|20)\d{2}年(?:度)?(?:\d{1,2}月(?:\d{1,2}日)?)?")
_RE_QUANT_ANCHOR = re.compile(
    r"(?:\d+(?:[.,]\d+)?\s*(?:%|％|円|万円|億円|千円|件|人|名|社|校|店舗|台|本|回|時間|分|秒|日|週間?|ヶ月|か月|カ月|倍|pt|ポイント|bp|個|項目|ステップ)|(?<!\d)\d{1,2}年間?|半減|倍増|ゼロ化|1本化|一本化)"
)
_RE_COMP_ANCHOR = re.compile(
    r"(?:前年比|前月比|前期比|現行比|現状比|導入前比|従来比|他社比|業界平均|比較|から.{1,15}(?:へ|に)|→|より(?:高い|低い|速い|多い|少ない)|以上|以下|未満|超過)"
)
_RE_DEADLINE_ANCHOR = re.compile(
    r"(?:\d{4}年|\d{1,2}月|\d{1,2}日|Q[1-4]|第[1-4]四半期|来月|今週|来週|今期|来期|上期|下期|月末|期末|年度内|\d+週間?以内|\d+ヶ月以内|\d+営業日以内|本日|次回)"
)
_RE_DECISION_ANCHOR = re.compile(
    r"(?:決定|承認|合意|提出|リリース|開始|完了|確定|作成|公開|導入|移行|廃止|発注|契約|選定|報告|実装|稼働|締結|展開)"
)
_RE_DELIVERABLE_STATE = re.compile(
    r"(?:(?:実装|構築|導入|移行|廃止|確定|完了|公開|作成|提出|承認|締結|切替|統一|統合)(?:し|して|させ|を完了|する|済み))"
)
_RE_CONCRETE_TARGET_SPEC = re.compile(
    r"(?:OIDC|mTLS|SSO|RBAC|CI|CD|MFA|TLS|API|SaaS|CRM|BI|FAQ|SLA|PoC|監査ログ|権限継承|運用ルール|手順書|報告書|承認フロー|見積書|自動フェイルオーバー)"
)

# --- Strictly Opt-In Convenience Presets (NEVER applied unless caller passes `role_preset`) ---
OPTIONAL_ROLE_PRESETS: dict[str, dict[str, Any]] = {
    "roadmap": {
        "label": "スケジュール・実行計画",
        "slots": [
            ("owner", "担当・実行主体", re.compile(r"(?:担当|オーナー|責任者|課|部|チーム|PM|PL|情シス|法務|営業|開発|CS|SRE)")),
            ("deadline", "期限・時期", _RE_DEADLINE_ANCHOR),
            ("deliverable", "完了条件・成果物", re.compile(r"(?:完了|開始|リリース|提出|決定|作成|公開|構築|移行|PoC|承認|検証|テスト|稼働)")),
        ],
    },
    "decision": {
        "label": "意思決定・比較選定",
        "slots": [
            ("criteria", "判断基準・評価軸", re.compile(r"(?:基準|軸|観点|条件|コスト|費用|リスク|ROI|効果|期間|品質|TCO|保守性)")),
            ("options", "比較選択肢", re.compile(r"(?:[A-Z]案|第?\d案|比較|選択|現状維持|見送り|両案|3案|2案|複数案|PoC案|(?<![提立ご案答考発起])案(?![内件]))")),
            ("recommendation", "推奨結論", re.compile(r"(?:推奨|結論|採用|決定|べき|すべき|最適|優位|推す)")),
        ],
    },
    "problem": {
        "label": "現状課題",
        "slots": [
            ("scale", "規模感（数値）", _RE_QUANT_ANCHOR),
            ("impact", "悪影響・リスク", re.compile(r"(?:失注|遅延|悪化|増加|超過|負荷|消費|離脱|低下|損失|リスク|障害|影響|圧迫|滞留|欠品)")),
            ("cause", "発生原因", re.compile(r"(?:原因|要因|ため|により|分断|手作業|不足|未整備|競合|属人化|ばらつき|老朽化)")),
        ],
    },
    "proposal": {
        "label": "解決策・提案",
        "slots": [
            ("target_scope", "対象範囲", re.compile(r"(?:対象|部門|課|全社|店舗|拠点|システム|API|顧客|層|ユーザー|倉庫|プラン)")),
            ("mechanism", "具体手段・仕組み", re.compile(r"(?:導入|移行|自動化|統合|統一|廃止|再設計|実装|標準化|仕組み|活用|切替)")),
            ("effect", "期待効果", re.compile(r"(?:削減|向上|改善|短縮|圧縮|増加|解消|防止|ゼロ化|効果|ROI|回収|\d+%|\d+万円|\d+時間)")),
        ],
    },
    "risk": {
        "label": "リスク・対策",
        "slots": [
            ("risk_event", "想定リスク事象", re.compile(r"(?:リスク|懸念|漏洩|停止|遅延|超過|失敗|障害|反発|離脱|違反|脆弱性|不足)")),
            ("mitigation", "緩和・回避策", re.compile(r"(?:対策|回避|緩和|軽減|防止|抑止|備え|対応|監査|権限|バックアップ|段階|PoC|冗長|テスト)")),
            ("owner_or_trigger", "担当または発動条件", re.compile(r"(?:担当|オーナー|情シス|法務|SRE|CS|PM|時|場合|閾値|超えた|未満|検知|アラート|Q[1-4]|\d+月|\d+分)")),
        ],
    },
}


# ===========================================================================
# Reusable Deterministic Checks
# ===========================================================================
def is_topic_only_heading(text: str, role: str = "content") -> bool:
    """Return True if `text` is a topic-only noun label rather than a proposition/assertion."""
    if str(role or "content").strip().lower() in EXEMPT_HEADING_ROLES:
        return False
    s = _RE_HEADING_LEAD.sub("", str(text or "").strip()).strip()
    if not s:
        return True
    if _RE_DATED_ACTION_HEADING.search(s):
        return False
    s_stripped = _RE_CALENDAR_PREFIX.sub("", s).strip()
    if not s_stripped:
        return True
    if _RE_TOPIC_ONLY_SUFFIX.search(s_stripped) and not _RE_TOPIC_ASSERT_EXEMPT.search(s_stripped):
        return True
    if _RE_QUANT_PROP.search(s_stripped) and (
        _RE_CLAUSE.search(s_stripped)
        or _RE_PREDICATE.search(s_stripped)
        or re.search(r"(?:点|つ|件|円|%|％|万|億|倍|pt)", s_stripped)
    ):
        return False
    if _RE_SENTENCE_END.search(s_stripped):
        return False
    if _RE_CLAUSE.search(s_stripped) and _RE_PREDICATE.search(s_stripped):
        return False
    if _RE_COMPACT_ASSERT.search(s_stripped):
        return False
    if not _RE_CLAUSE.search(s_stripped) and not _RE_PREDICATE.search(s_stripped):
        return True
    if len(s_stripped) <= 18 and not re.search(r"(?:は|が|を)", s_stripped) and not _RE_QUANT_PROP.search(s_stripped):
        return True
    return False


def inspect_sentence_verbalization(
    text: str,
    location: str = "item",
    check_modifiers: bool = True,
    check_actions: bool = True,
) -> list[dict[str, Any]]:
    """Return anchor-aware verbalization issues for a single sentence/bullet."""
    s = str(text or "").strip()
    if not s:
        return []

    s_no_cal = _RE_CALENDAR_DATE_STRIP.sub("", s)
    has_quant = bool(_RE_QUANT_ANCHOR.search(s_no_cal))
    has_comp = bool(_RE_COMP_ANCHOR.search(s))
    has_deadline = bool(_RE_DEADLINE_ANCHOR.search(s))
    has_decision = bool(_RE_DECISION_ANCHOR.search(s))
    has_state_deliverable = bool(_RE_DELIVERABLE_STATE.search(s)) and (
        has_deadline or bool(_RE_CONCRETE_TARGET_SPEC.search(s))
    )

    found: list[dict[str, Any]] = []
    if check_modifiers:
        mod_hits = list(dict.fromkeys(_RE_VAGUE_MOD.findall(s) + _RE_CHANGE_WORD.findall(s)))
        if mod_hits and not (has_quant or has_comp or has_state_deliverable):
            found.append(
                {
                    "code": "VERB_UNANCHORED_MODIFIER",
                    "severity": "warning",
                    "location": location,
                    "text": s,
                    "matched_terms": mod_hits,
                    "missing_anchors": ["数値・単位", "比較基準（現行比/前年比等）", "具体成果物＋期限/手段"],
                    "fix_hint": f"「{'・'.join(mod_hits[:3])}」に、基準値と目標値（例：180時間→90時間）または具体成果物・期限を添えて言い切ってください。",
                }
            )

    if check_actions:
        act_hits = list(dict.fromkeys(_RE_NON_COMMIT.findall(s)))
        if act_hits and not (has_deadline and has_decision):
            missing_act: list[str] = []
            if not has_deadline:
                missing_act.append("期限・時期")
            if not has_decision:
                missing_act.append("完了定義・決めること（決定/承認/提出等）")
            found.append(
                {
                    "code": "VERB_NON_COMMITTAL_ACTION",
                    "severity": "warning",
                    "location": location,
                    "text": s,
                    "matched_terms": act_hits,
                    "missing_anchors": missing_act,
                    "fix_hint": f"「{'・'.join(act_hits[:3])}」で終わっています。{'と'.join(missing_act)}を明記してください。",
                }
            )
    return found


def _normalize_required_slots(
    required_slots: list[str] | dict[str, str] | None,
    preset_key: str | None,
) -> tuple[list[tuple[str, str, re.Pattern[str] | None]], str]:
    preset_pats: dict[str, tuple[str, re.Pattern[str]]] = {}
    if preset_key is not None:
        for sid, slbl, spat in OPTIONAL_ROLE_PRESETS[preset_key]["slots"]:
            preset_pats[sid] = (slbl, spat)

    if required_slots is None:
        if preset_key is None:
            return [], "universal"
        return [(sid, slbl, spat) for sid, slbl, spat in OPTIONAL_ROLE_PRESETS[preset_key]["slots"]], f"preset:{preset_key}"

    out: list[tuple[str, str, re.Pattern[str] | None]] = []
    seen: set[str] = set()
    if isinstance(required_slots, dict):
        pairs = [(str(k).strip(), str(v).strip()) for k, v in required_slots.items()]
    else:
        pairs = [(str(x).strip(), str(x).strip()) for x in required_slots]
    for sid, slbl in pairs:
        if not sid or sid in seen:
            continue
        seen.add(sid)
        if sid in preset_pats:
            default_lbl, pat = preset_pats[sid]
            out.append((sid, slbl if slbl != sid else default_lbl, pat))
        else:
            out.append((sid, slbl or sid, None))
    mode = f"custom+{preset_key}" if preset_key else "custom"
    return out, mode


def _normalize_filled_slots(filled_slots: list[str] | dict[str, bool]) -> set[str]:
    if isinstance(filled_slots, dict):
        return {str(k).strip() for k, v in filled_slots.items() if bool(v) and str(k).strip()}
    return {str(x).strip() for x in filled_slots if str(x).strip()}


# ===========================================================================
# Public Entry Point
# ===========================================================================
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
    """Lint verbalization specificity without forcing hardcoded slide-role templates."""
    preset_key: str | None = None
    if role_preset is not None and str(role_preset).strip():
        preset_key = str(role_preset).strip().lower()
        if preset_key not in OPTIONAL_ROLE_PRESETS:
            valid = ", ".join(sorted(OPTIONAL_ROLE_PRESETS.keys()))
            return {
                "verdict": "INVALID_INPUT",
                "error": f"未知の role_preset '{role_preset}' です。省略（汎用モード）または {valid} を指定してください。",
                "verbalization_score_pct": 0,
                "warning_count": 0,
                "hint_count": 0,
                "issue_codes": ["INVALID_INPUT"],
                "issues": [],
                "checked_counts": {"heading": 0, "sentences": 0, "slots": 0},
                "slot_audit": {"enabled": False, "mode": "invalid", "missing_slots": [], "hint_slots": []},
                "summary_ja": "入力エラー：role_preset を確認してください。",
            }

    title_clean = str(title or "").strip()
    lead_clean = str(lead or "").strip()
    clean_items = [str(x).strip() for x in (items or []) if str(x).strip()]
    req_specs, slot_mode = _normalize_required_slots(required_slots, preset_key)

    if not title_clean and not lead_clean and not clean_items and not req_specs:
        return {
            "verdict": "EMPTY",
            "verbalization_score_pct": 100,
            "warning_count": 0,
            "hint_count": 0,
            "issue_codes": [],
            "issues": [],
            "checked_counts": {"heading": 0, "sentences": 0, "slots": 0},
            "slot_audit": {"enabled": False, "mode": "universal", "missing_slots": [], "hint_slots": []},
            "summary_ja": "検査対象のテキストがありません。",
        }

    issues: list[dict[str, Any]] = []
    heading_checked = 0
    sentences_checked = 0

    # 1. Heading proposition check (universal)
    if check_heading and title_clean and str(slide_role or "content").strip().lower() not in EXEMPT_HEADING_ROLES:
        heading_checked = 1
        if is_topic_only_heading(title_clean, role=slide_role):
            issues.append(
                {
                    "code": "VERB_TOPIC_ONLY_HEADING",
                    "severity": "warning",
                    "location": "title",
                    "text": title_clean,
                    "matched_terms": [title_clean],
                    "missing_anchors": ["結論・変化・推奨のいずれかの言い切り（So What?）"],
                    "fix_hint": "見出しがトピック名だけで止まっています。「何がどう問題で、どうすべきか」を 1 文で言い切ってください。",
                }
            )

    # 2. Anchor-aware modifier & non-committal action checks (universal)
    if title_clean:
        sentences_checked += 1
        issues.extend(inspect_sentence_verbalization(title_clean, "title", check_modifiers, check_actions))
    if lead_clean:
        sentences_checked += 1
        issues.extend(inspect_sentence_verbalization(lead_clean, "lead", check_modifiers, check_actions))
    for idx, it in enumerate(clean_items):
        sentences_checked += 1
        issues.extend(inspect_sentence_verbalization(it, f"item[{idx}]", check_modifiers, check_actions))

    # 3. Caller-driven slot coverage (completely skipped unless caller asks for it!)
    missing_slots: list[dict[str, str]] = []
    hint_slots: list[dict[str, str]] = []
    explicit_slot_units = 0
    if req_specs:
        full_text = "\n".join(x for x in (title_clean, lead_clean, *clean_items) if x)
        if filled_slots is not None:
            filled_set = _normalize_filled_slots(filled_slots)
            explicit_slot_units = len(req_specs)
            for sid, slbl, _ in req_specs:
                if sid not in filled_set:
                    missing_slots.append({"id": sid, "label": slbl})
                    issues.append(
                        {
                            "code": "VERB_MISSING_SLOT",
                            "severity": "warning",
                            "location": f"slot:{sid}",
                            "text": slbl,
                            "matched_terms": [sid],
                            "missing_anchors": [slbl],
                            "fix_hint": f"必須要素「{slbl}」が未記入です。本文に具体的に書き足してください。",
                        }
                    )
        else:
            for sid, slbl, spat in req_specs:
                if spat is not None and spat.search(full_text):
                    continue
                reason = (
                    f"要素「{slbl}」が見当たりません（テキスト補助確認・否定文の場合は問題ないことがあります）。"
                    if spat is not None
                    else f"独自必須要素「{slbl}」が明示的に書かれているか確認してください。"
                )
                hint_slots.append({"id": sid, "label": slbl})
                issues.append(
                    {
                        "code": "VERB_MISSING_SLOT_HINT",
                        "severity": "info",
                        "location": f"slot:{sid}",
                        "text": slbl,
                        "matched_terms": [sid],
                        "missing_anchors": [slbl],
                        "fix_hint": reason,
                    }
                )

    warning_count = sum(1 for x in issues if x["severity"] == "warning")
    hint_count = sum(1 for x in issues if x["severity"] == "info")
    total_units = heading_checked + sentences_checked + explicit_slot_units
    if warning_count == 0:
        score_pct = 100
        verdict = "PASS"
    else:
        done_units = max(0, total_units - warning_count)
        score_pct = min(99, max(0, int(round(float(Fraction(done_units, max(1, total_units)) * 100)))))
        verdict = "WARN"

    issue_codes = sorted({x["code"] for x in issues})
    if verdict == "PASS" and hint_count == 0:
        summary_ja = "言語化の具体性は十分です（ラベル止め・曖昧語・逃げ表現なし）。"
    elif verdict == "PASS":
        summary_ja = f"重大な言語化不足はありません（確認ヒント {hint_count} 件）。"
    else:
        summary_ja = f"言語化の補強ポイントが {warning_count} 件見つかりました（具体性スコア {score_pct}/100）。"

    return {
        "verdict": verdict,
        "verbalization_score_pct": score_pct,
        "warning_count": warning_count,
        "hint_count": hint_count,
        "issue_codes": issue_codes,
        "issues": issues,
        "checked_counts": {
            "heading": heading_checked,
            "sentences": sentences_checked,
            "slots": len(req_specs),
        },
        "slot_audit": {
            "enabled": bool(req_specs),
            "mode": slot_mode,
            "missing_slots": missing_slots,
            "hint_slots": hint_slots,
        },
        "summary_ja": summary_ja,
    }
