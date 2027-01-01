"""Layer 1: Horizontal geometric linter (1 AU axis, Glossary OFF x ON, 2-axis unknown term scanner).

Also provides shared math/logging helpers and independent Harrier Pillar audit for Layer 2.
Heavy ML imports (torch, transformers, sentence_transformers) are performed lazily inside methods only.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import math
import re
import sys
import threading
from pathlib import Path
from typing import Any

import numpy as np


# ===========================================================================
# Layer 1 Constants
# ===========================================================================
DOMAIN_ANCHORS: list[tuple[str, str]] = [
    ("財務・会計", "売上・利益・コスト・資金繰り・財務諸表・予算管理"),
    ("IT・開発", "ソフトウェア開発・システム設計・API・データベース・クラウド基盤"),
    ("人事・採用", "人材採用・人員配置・組織づくり・評価制度・社員研修"),
    ("物流・倉庫", "トラック配送・倉庫ピッキング・在庫管理・輸配送ネットワーク"),
    ("法務・統制", "法令遵守・契約審査・コンプライアンス・内部統制・監査"),
    ("製造・品質", "工場の生産ライン・設備保全・品質検査・歩留まり改善"),
    ("営業・マーケ", "新規顧客獲得・広告集客・Webマーケティング・顧客単価向上"),
    ("セキュリティ", "情報セキュリティ・不正アクセス防止・認証認可・脆弱性対策"),
    ("医療・病院", "外来診療・病院オペレーション・院内感染対策・医療機器管理"),
    ("教育・学習", "カリキュラム設計・講義・教材開発・学習環境・指導力向上"),
    ("不動産・施設", "物件管理・建物修繕・空室対策・賃貸契約・入居者対応"),
    ("環境・脱炭素", "CO2排出削減・再生可能エネルギー・省エネ・廃棄物リサイクル"),
    ("飲食・店舗", "飲食店運営・食材仕入れ・メニュー開発・客席回転率・接客"),
    ("研究開発", "基礎研究・実験検証・新技術開発・特許出願・知的財産"),
    ("行政・防災", "自治体窓口・住民サービス・地域防災・避難所運営・公共交通"),
    ("農業・生産", "農作物栽培・ハウス環境制御・収穫作業・農産物の販路開拓"),
]

PROBE_FRAMES: list[str] = [
    "「{w}」とはどのような概念や仕組みか。",
    "現場における「{w}」の主な課題とボトルネック。",
    "「{w}」を導入・改善することで得られる効果。",
    "「{w}」を実務で進めるための具体的な手順。",
]

ABSTRACTION_ANCHORS: list[tuple[str, str]] = [
    ("組織文化の醸成", "月次朝礼の司会を輪番制にする"),
    ("サプライチェーンの最適化", "倉庫Aの棚番号シールを張り替える"),
    ("ブランド価値の向上", "名刺のロゴ余白を2ミリ広げる"),
    ("ガバナンス体制の確立", "決裁申請書の押印欄を3つから2つに減らす"),
    ("事業ポートフォリオの再編", "旧製品カタログのPDFリンクを削除する"),
    ("研究開発力の強化", "実験ノートの記入フォーマットを統一する"),
    ("環境負荷の低減", "会議室の照明スイッチに節電シールを貼る"),
    ("品質保証体制の高度化", "出荷前チェックリストの誤字を修正する"),
    ("グローバル展開の加速", "海外向け請求書の宛名欄を英語表記にする"),
    ("パートナー連携の強化", "代理店向け定例会のZoom招待リンクを送る"),
    ("データ活用基盤の整備", "CSVファイルの文字コードをUTF-8に変換する"),
    ("内部統制の強化", "入館証の返却ボックスを受付横に設置する"),
    ("顧客体験の革新", "問い合わせフォームの送信完了文言を書き換える"),
    ("生産性の抜本的向上", "会議予約のデフォルト時間を30分に設定する"),
    ("財務健全性の確保", "交通費精算の領収書糊付けルールを変更する"),
    ("技術負債の解消", "非推奨APIの警告ログ出力を1箇所書き換える"),
]

CALIBRATION_TERMS: list[str] = [
    "人手不足", "売上拡大", "業務プロセス", "顧客満足度",
    "在庫管理", "セキュリティ対策", "研修コスト", "請求書の電子化",
    "ゼロトラスト", "CTAボタン", "求貨求車", "与信稟議",
    "BPR", "RACIチャート", "PoC", "MTTR短縮",
    "パイプライン", "エッジ", "移行", "ガバナンス", "オンボーディング", "スキーマ",
    "ZQR処理", "K3トリガー", "ミラベル同期", "フラックス査定",
    "オルト規定", "カガリ基盤", "ネブカド案件", "VXN連携",
]

STOP_WORDS: set[str] = {
    "こと", "もの", "ため", "これ", "それ", "あれ", "ここ", "そこ", "すべて", "その他",
    "推進", "対応", "強化", "改善", "向上", "削減", "見直し", "整備", "策定", "導入",
    "構築", "実施", "運用", "管理", "確立", "徹底", "検討", "変更", "自動化", "効率化",
    "最適化", "迅速化", "電子化", "標準化", "可視化", "拡充", "低減", "拡大", "増加",
    "減少", "解消", "防止", "対策", "施策", "取り組み", "計画", "体制", "項目", "内容",
    "課題", "問題", "目的", "方針", "全体", "現場", "社内", "全社", "業務", "作業",
    "部分", "一部", "具体", "個別", "段階", "必要", "対象", "活用", "連携", "支援",
    "修正", "安定化", "刷新", "基盤", "処理", "通知", "プロジェクト", "フォーマット",
    "作成", "洗い出し", "講座",
}

# Generic disjoint topic clusters used purely for 2-point affine distance calibration.
CAL_TOPIC_CLUSTERS: list[tuple[str, list[str]]] = [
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


# Shared Layer 2 Pillar Anchor definitions (used by SlideLogicEngine for independent Harrier audit)
SCHEMES: dict[str, dict[str, Any]] = {
    "decision_proposal": {
        "label": "意思決定・導入提案型",
        "required_pillars": ["problem_urgency", "solution_efficacy", "feasibility_cost"],
        "pillars": {
            "problem_urgency": {
                "label": "現状課題・緊急性",
                "anchor": (
                    "現行業務で発生している深刻な困りごととボトルネック。"
                    "手作業や多大な人手負担、工期遅延、待ち時間、入力ミスや不良品クレーム、引き継ぎ漏れによる失注、"
                    "解約率悪化、窓口逼迫、業務属人化、未開拓の潜在需要など解決すべき現状の課題"
                ),
            },
            "solution_efficacy": {
                "label": "施策の有効性・効果",
                "anchor": (
                    "提案する新システムや施策の直接的な有効性と成果。"
                    "先行導入事例や試験導入で実証された処理スピード改善、高い検知率・精度、受注率や注文数の向上、"
                    "自動化・省力化による業務パフォーマンス改善のアウトカム"
                ),
            },
            "feasibility_cost": {
                "label": "コスト・実現性・ROI",
                "anchor": (
                    "導入にかかる投資金額・予算・費用対効果と実現性。"
                    "初期費用、年間利用料、外注費や人件費との収支試算、投資回収期間と初年度黒字化、"
                    "予算超過、補助金・分割・サブスクリプション契約、実装期間や納品スケジュール"
                ),
            },
            "risk_mitigation": {
                "label": "リスク・統制・対策",
                "anchor": (
                    "導入に伴う法的・運用上の制約リスクと統制・緩和策。"
                    "情報セキュリティ審査、個人情報保護・法務承認、飛行許可などの許認可手続き、"
                    "天候遅延、既存システム連携改修の移行負荷、段階移行や安全運用ルール"
                ),
            },
        },
    },
    "none": {
        "label": "汎用（必須スロット制約なし）",
        "required_pillars": [],
        "pillars": {},
    },
}

ARG_BG_ANCHORS: list[str] = [
    "財務・会計・売上・利益・予算管理",
    "ソフトウェア開発・システム設計・クラウド基盤",
    "人材採用・組織づくり・評価制度・社員研修",
    "工場の生産ライン・品質検査・設備保全",
    "営業・マーケティング・顧客獲得・解約率改善",
    "情報セキュリティ・認証認可・内部統制・法務審査",
    "社内福利厚生・社員食堂・親睦会・健康診断",
    "物流・倉庫オペレーション・配送網・在庫管理",
]

CALIBRATION_REBUTTAL: list[dict[str, Any]] = [
    {
        "is_rebuttal": True,
        "attack": "導入費と電子カルテ改修費の合計が8,000万円にのぼり、今年度の設備予算を大きく超過している",
        "candidate": "リース契約と国の医療DX補助金を活用することで初年度支出を1,800万円に抑え、予算内に収められる",
    },
    {
        "is_rebuttal": True,
        "attack": "高齢患者の操作トラブル対策や医療情報ガイドラインの安全確認が未完了で運用許可が下りていない",
        "candidate": "案内スタッフの常駐配置とガイドライン準拠の監査チェックが完了し、今月中に運用許可が下りる予定である",
    },
    {
        "is_rebuttal": True,
        "attack": "現在の倉庫は床の段差と狭い通路が多く、ロボットが安全に走行できない構造的な障害がある",
        "candidate": "スロープ敷設と棚レイアウトの小規模変更を1週間で実施すれば、ロボットの安全走行ルートを確保できる",
    },
    {
        "is_rebuttal": True,
        "attack": "来店客の6割が現金決済を利用しており、現金廃止により売上が大幅減少する強い懸念がある",
        "candidate": "全レジ廃止ではなく現金専用レジを1台残すハイブリッド運用にすれば、現金客の離脱リスクは回避できる",
    },
    {
        "is_rebuttal": False,
        "attack": "導入費と電子カルテ改修費の合計が8,000万円にのぼり、今年度の設備予算を大きく超過している",
        "candidate": "会計窓口の待ち時間が平均35分に達し、患者からの苦情が毎月20件以上発生している",
    },
    {
        "is_rebuttal": False,
        "attack": "高齢患者の操作トラブル対策や医療情報ガイドラインの安全確認が未完了で運用許可が下りていない",
        "candidate": "近隣病院の導入実績では会計待ち時間が70%短縮され、受付人員2名分の工数を削減できた",
    },
    {
        "is_rebuttal": False,
        "attack": "現在の倉庫は床の段差と狭い通路が多く、ロボットが安全に走行できない構造的な障害がある",
        "candidate": "導入費用は1,500万円だが夜間の人件費削減により14ヶ月で投資回収できる試算である",
    },
    {
        "is_rebuttal": False,
        "attack": "来店客の6割が現金決済を利用しており、現金廃止により売上が大幅減少する強い懸念がある",
        "candidate": "キャッシュレス決済比率を高めることでレジ締め作業の時間が毎日40分短縮できる",
    },
]


# ===========================================================================
# Math, Logging & Device Helpers
# ===========================================================================
def log_err(msg: str) -> None:
    print(f"[slide-logic-mcp] {msg}", file=sys.stderr, flush=True)


def l2_normalize(vec: np.ndarray) -> np.ndarray:
    norm = float(np.linalg.norm(vec))
    return vec / norm if norm > 1e-12 else vec


def cos_sim(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.dot(l2_normalize(a), l2_normalize(b)))


def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, x))))


def softmax_1d(vals: list[float]) -> list[float]:
    arr = np.asarray(vals, dtype=np.float64)
    ex = np.exp(arr - np.max(arr))
    return (ex / np.sum(ex)).tolist()


def resolve_device(device: str | None) -> str:  # pragma: no cover
    if device:
        return device
    import torch

    if torch.backends.mps.is_available():
        return "mps"
    if torch.cuda.is_available():
        return "cuda"
    return "cpu"


def resolve_torch_dtype(dtype_arg: str, device: str):  # pragma: no cover
    import torch

    if dtype_arg == "fp32":
        return torch.float32
    if dtype_arg == "bf16":
        return torch.bfloat16
    if dtype_arg == "fp16":
        return torch.float16
    if device in ("cuda", "mps"):
        return torch.bfloat16
    try:
        t = torch.ones((2, 2), dtype=torch.bfloat16)
        _ = t @ t
        return torch.bfloat16
    except Exception:
        return torch.float32


# ===========================================================================
# Layer 1 Helpers (Term Extraction, Outline Parser, Clustering)
# ===========================================================================
RE_QUOTED = re.compile(r"[「『\"]([^「『」』\"]{2,16})[」』\"]")
RE_ALNUM_MIX = re.compile(r"[A-Za-z][A-Za-z0-9_-]{1,12}(?:[ァ-ヶー]{2,10}|[一-龥]{1,6})?")
RE_KATA_COMPOUND = re.compile(r"[ァ-ヶー]{2,14}(?:[一-龥]{1,4})?")
RE_KANJI_CHUNK = re.compile(r"[一-龥]{2,8}")
RE_SPLIT_PARTICLES = re.compile(
    r"(?:の|を|に|へ|で|が|と|は|や|から|まで|による|における|に向けた|として|ための|および|・|、|。|/|\s)+"
)


def extract_candidate_terms(texts: list[str]) -> list[str]:
    candidates: list[str] = []
    seen: set[str] = set()

    def add(term: str) -> None:
        t = term.strip(" 　・、。()（）[]「」『』:：*#-_")
        if len(t) < 2 or len(t) > 16:
            return
        if t in STOP_WORDS or t in seen or t.isdigit():
            return
        seen.add(t)
        candidates.append(t)

    for txt in texts:
        for m in RE_QUOTED.findall(txt):
            add(m)
        for m in RE_ALNUM_MIX.findall(txt):
            add(m)
        for m in RE_KATA_COMPOUND.findall(txt):
            add(m)
            kata_only = re.match(r"^[ァ-ヶー]{2,14}", m)
            if kata_only and kata_only.group(0) != m:
                add(kata_only.group(0))
        for chunk in RE_SPLIT_PARTICLES.split(txt):
            chunk = chunk.strip()
            if not chunk:
                continue
            for m in RE_KANJI_CHUNK.findall(chunk):
                add(m)
                for suf in (
                    "体制", "整備", "強化", "改善", "向上", "削減",
                    "策定", "導入", "対応", "見直し", "処理", "連携",
                ):
                    if len(m) >= len(suf) + 2 and m.endswith(suf):
                        add(m[: -len(suf)])

    return candidates[:40]


def clean_md_label(text: str) -> str:
    s = text.strip()
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"__(.+?)__", r"\1", s)
    s = re.sub(r"`(.+?)`", r"\1", s)
    s = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", s)
    return s.strip()


def parse_markdown_outline(md_text: str) -> list[dict[str, Any]]:
    root: dict[str, Any] = {"text": "ROOT", "level": -100, "children": [], "path": []}
    stack: list[dict[str, Any]] = [root]
    last_heading_level = 0

    for raw_line in md_text.splitlines():
        if not raw_line.strip():
            continue
        m_head = re.match(r"^(#{1,6})\s+(.+)$", raw_line.strip())
        if m_head:
            h_lvl = len(m_head.group(1))
            label = clean_md_label(m_head.group(2))
            if not label:
                continue
            level = h_lvl * 10
            last_heading_level = level
            while len(stack) > 1 and stack[-1]["level"] >= level:
                stack.pop()
            node = {
                "text": label,
                "level": level,
                "children": [],
                "path": stack[-1]["path"] + ([stack[-1]["text"]] if stack[-1]["text"] != "ROOT" else []),
            }
            stack[-1]["children"].append(node)
            stack.append(node)
            continue

        m_bul = re.match(r"^(\s*)(?:[-*+]|\d+\.)\s+(.+)$", raw_line)
        if m_bul:
            indent_str = m_bul.group(1).replace("\t", "  ")
            indent = len(indent_str)
            label = clean_md_label(m_bul.group(2))
            if not label:
                continue
            level = last_heading_level + 100 + indent
            while len(stack) > 1 and stack[-1]["level"] >= level:
                stack.pop()
            node = {
                "text": label,
                "level": level,
                "children": [],
                "path": stack[-1]["path"] + ([stack[-1]["text"]] if stack[-1]["text"] != "ROOT" else []),
            }
            stack[-1]["children"].append(node)
            stack.append(node)

    groups: list[dict[str, Any]] = []

    def walk(node: dict[str, Any], depth: int) -> None:
        if node["text"] != "ROOT" and len(node["children"]) >= 2:
            groups.append(
                {
                    "parent": node["text"],
                    "path": " > ".join(node["path"] + [node["text"]]),
                    "depth": depth,
                    "items": [ch["text"] for ch in node["children"]],
                }
            )
        for ch in node["children"]:
            walk(ch, depth + 1)

    walk(root, 0)
    return groups


def agglomerative_clusters(sim_mat: list[list[float]], target_k: int) -> list[list[int]]:
    n = len(sim_mat)
    k = max(1, min(target_k, n))
    clusters = [[i] for i in range(n)]
    while len(clusters) > k:
        best_pair = (0, 1)
        best_sim = -1e9
        for a in range(len(clusters)):
            for b in range(a + 1, len(clusters)):
                avg_s = float(np.mean([sim_mat[i][j] for i in clusters[a] for j in clusters[b]]))
                if avg_s > best_sim:
                    best_sim = avg_s
                    best_pair = (a, b)
        a, b = best_pair
        clusters[a] = clusters[a] + clusters[b]
        clusters.pop(b)
    return clusters


def silhouette_from_sim(sim_mat: list[list[float]], clusters: list[list[int]]) -> float:
    n = len(sim_mat)
    if len(clusters) <= 1 or len(clusters) >= n:
        return -1.0
    dist = 1.0 - np.array(sim_mat, dtype=np.float64)
    sils: list[float] = []
    for ci, cl in enumerate(clusters):
        for i in cl:
            if len(cl) == 1:
                sils.append(0.0)
                continue
            a = float(np.mean([dist[i, j] for j in cl if j != i]))
            b = min(
                float(np.mean([dist[i, j] for j in other]))
                for cj, other in enumerate(clusters)
                if cj != ci
            )
            sils.append((b - a) / max(a, b, 1e-6))
    return float(np.mean(sils))


def build_clustering_proposals(
    items: list[str],
    sim_on: list[list[float]],
    depth_off: list[float],
) -> dict[str, Any]:
    n = len(items)
    if n < 4:
        return {"available": False, "recommended_k": 1, "options": {}}

    k_candidates = [2] if n == 4 else ([2, 3] if n <= 6 else [2, 3, 4])
    options: dict[str, Any] = {}
    best_k = 2
    best_sil = -1e9
    min_overall_depth = min(depth_off)

    for k in k_candidates:
        raw_clusters = agglomerative_clusters(sim_on, k)
        sil = silhouette_from_sim(sim_on, raw_clusters)
        if sil > best_sil:
            best_sil = sil
            best_k = k

        groups = []
        for cl in raw_clusters:
            ordered = sorted(cl, key=lambda idx: depth_off[idx])
            head_idx = ordered[0]
            children_idxs = ordered[1:]
            coh = (
                float(
                    np.mean(
                        [sim_on[cl[a]][cl[b]] for a in range(len(cl)) for b in range(a + 1, len(cl))]
                    )
                )
                if len(cl) >= 2
                else 1.0
            )
            needs_new_umbrella = len(cl) >= 2 and (depth_off[head_idx] - min_overall_depth) >= 0.18
            groups.append(
                {
                    "head_index": head_idx,
                    "head_text": items[head_idx],
                    "head_depth_au": round(depth_off[head_idx], 3),
                    "needs_new_umbrella_heading": needs_new_umbrella,
                    "member_indices": ordered,
                    "children": [
                        {
                            "index": ci,
                            "text": items[ci],
                            "depth_au": round(depth_off[ci], 3),
                            "gap_from_head_au": round(depth_off[ci] - depth_off[head_idx], 3),
                        }
                        for ci in children_idxs
                    ],
                    "cohesion": round(coh, 3),
                    "depth_span_au": round(depth_off[ordered[-1]] - depth_off[ordered[0]], 3),
                }
            )
        groups.sort(key=lambda g: g["head_depth_au"])
        options[str(k)] = {"k": k, "silhouette": round(sil, 3), "groups": groups}

    return {"available": True, "recommended_k": best_k, "options": options}


def build_depth_layers(items: list[str], depth_off: list[float]) -> list[dict[str, Any]]:
    n = len(items)
    if n < 3:
        return []
    min_d, max_d = min(depth_off), max(depth_off)
    span = max_d - min_d
    if span < 0.25:
        return []
    t1 = min_d + span / 3.0
    t2 = min_d + (2.0 * span) / 3.0
    buckets = [
        {"key": "abstract", "label": "上位レイヤー（柱・方針）", "items": []},
        {"key": "middle", "label": "中間レイヤー（領域・仕組み）", "items": []},
        {"key": "concrete", "label": "下位レイヤー（個別作業・タスク）", "items": []},
    ]
    for idx in sorted(range(n), key=lambda i: depth_off[i]):
        d = depth_off[idx]
        entry = {"index": idx, "text": items[idx], "depth_au": round(d, 3)}
        if d <= t1:
            buckets[0]["items"].append(entry)
        elif d <= t2:
            buckets[1]["items"].append(entry)
        else:
            buckets[2]["items"].append(entry)
    return [b for b in buckets if b["items"]]


# ===========================================================================
# Glossary Helpers
# ===========================================================================
def load_glossary(glossary_path: str | None, inline_glossary: dict[str, str] | None) -> dict[str, str]:
    merged: dict[str, str] = {}
    if glossary_path:
        p = Path(glossary_path).expanduser()
        if p.exists():
            raw = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                if "global" in raw and isinstance(raw["global"], dict):
                    merged.update({str(k): str(v) for k, v in raw["global"].items()})
                else:
                    merged.update({str(k): str(v) for k, v in raw.items() if isinstance(v, str)})
    if inline_glossary:
        merged.update({str(k): str(v) for k, v in inline_glossary.items()})
    return merged


def save_glossary_entries(glossary_path: str, entries: dict[str, str]) -> dict[str, Any]:
    p = Path(glossary_path).expanduser()
    p.parent.mkdir(parents=True, exist_ok=True)
    current = load_glossary(str(p), None)
    current.update({str(k).strip(): str(v).strip() for k, v in entries.items() if str(k).strip() and str(v).strip()})
    p.write_text(json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "glossary_path": str(p.resolve()),
        "total_terms": len(current),
        "updated_terms": list(entries.keys()),
        "glossary": current,
    }


# ===========================================================================
# Embedding Backends (Stdout-Safe for MCP stdio)
# ===========================================================================
class UniversalEmbedder:  # pragma: no cover
    def __init__(self, model_name: str, device: str):
        with contextlib.redirect_stdout(sys.stderr):
            from transformers import AutoTokenizer

            self.model_name = model_name
            self.device = device
            self.cache: dict[str, np.ndarray] = {}
            self.lock = threading.Lock()
            self.backend = "sentence-transformers"

            log_err(f"Loading Embedder: {model_name} on {device} ...")
            self.tokenizer = AutoTokenizer.from_pretrained(model_name, trust_remote_code=True)

            try:
                from sentence_transformers import SentenceTransformer

                self.st_model = SentenceTransformer(model_name, device=device, trust_remote_code=True)
                self.hf_model = None
            except Exception as st_err:
                log_err(f"SentenceTransformer fallback ({st_err}) -> AutoModel ...")
                import torch
                from transformers import AutoModel

                self.backend = "transformers-automodel"
                self.st_model = None
                self.torch = torch
                self.hf_model = AutoModel.from_pretrained(model_name, trust_remote_code=True).to(device)
                self.hf_model.eval()
                low = model_name.lower()
                self.use_last_token = any(k in low for k in ("harrier", "qwen", "llama", "mistral"))

            log_err(f"Embedder ready via {self.backend}.")

    def token_count(self, text: str) -> int:
        with self.lock:
            return len(self.tokenizer.encode(text, add_special_tokens=False))

    def encode_many(self, texts: list[str], batch_size: int = 32) -> list[np.ndarray]:
        with self.lock:
            missing = [t for t in dict.fromkeys(texts) if t not in self.cache]
            if missing:
                with contextlib.redirect_stdout(sys.stderr):
                    if self.st_model is not None:
                        vecs = self.st_model.encode(
                            missing,
                            batch_size=batch_size,
                            normalize_embeddings=True,
                            show_progress_bar=False,
                            convert_to_numpy=True,
                        )
                        for t, v in zip(missing, vecs):
                            self.cache[t] = l2_normalize(np.asarray(v, dtype=np.float32))
                    else:
                        torch = self.torch
                        for start in range(0, len(missing), batch_size):
                            chunk = missing[start : start + batch_size]
                            enc = self.tokenizer(
                                chunk, return_tensors="pt", padding=True, truncation=True, max_length=512
                            ).to(self.device)
                            with torch.no_grad():
                                out = self.hf_model(**enc)
                                hidden = out.last_hidden_state
                                mask = enc["attention_mask"]
                                if self.use_last_token:
                                    seq_lens = mask.sum(dim=1) - 1
                                    pooled = hidden[torch.arange(hidden.size(0), device=self.device), seq_lens]
                                else:
                                    m = mask.unsqueeze(-1).float()
                                    pooled = (hidden * m).sum(dim=1) / m.sum(dim=1).clamp(min=1e-9)
                            arr = pooled.detach().cpu().float().numpy()
                            for t, v in zip(chunk, arr):
                                self.cache[t] = l2_normalize(v)
            return [self.cache[t] for t in texts]


class DemoEmbedder:
    def __init__(self, dim: int = 64):
        self.model_name = "DEMO-EMBEDDER (offline)"
        self.device = "cpu"
        self.backend = "demo"
        self.dim = dim
        self.cache: dict[str, np.ndarray] = {}
        self.lock = threading.Lock()
        rng = np.random.default_rng(77)
        self._demo_axis = l2_normalize(rng.normal(size=dim).astype(np.float32))

    def token_count(self, text: str) -> int:
        return max(1, int(len(text) * (0.95 if any(c.isascii() and c.isalpha() for c in text) else 0.55)))

    def encode_many(self, texts: list[str], batch_size: int = 32) -> list[np.ndarray]:
        with self.lock:
            for t in texts:
                if t not in self.cache:
                    h = int(hashlib.sha256(t.encode("utf-8")).hexdigest()[:8], 16)
                    rng = np.random.default_rng(h)
                    v = rng.normal(size=self.dim).astype(np.float32)
                    v = v + 0.08 * min(len(t), 30) * self._demo_axis
                    self.cache[t] = l2_normalize(v)
            return [self.cache[t] for t in texts]


# ===========================================================================
# Layer 1 Core Engine (Horizontal Geometric Linter)
# ===========================================================================
class SlideLogicEngine:
    def __init__(self, embedder: UniversalEmbedder | DemoEmbedder):
        self.embedder = embedder

        # Layer 1 Abstraction Axis (1 AU)
        abs_vecs = embedder.encode_many([a for a, _ in ABSTRACTION_ANCHORS])
        con_vecs = embedder.encode_many([c for _, c in ABSTRACTION_ANCHORS])
        self.global_mean = np.stack(abs_vecs + con_vecs, axis=0).mean(axis=0)
        diffs = np.stack([c - a for a, c in zip(abs_vecs, con_vecs)], axis=0)
        self.axis = l2_normalize(diffs.mean(axis=0))
        gaps = [float(np.dot(c - a, self.axis)) for a, c in zip(abs_vecs, con_vecs)]
        self.anchor_unit = max(float(np.mean(gaps)), 1e-4)

        correct = 0
        for i in range(len(ABSTRACTION_ANCHORS)):
            mask = [k for k in range(len(ABSTRACTION_ANCHORS)) if k != i]
            loo = l2_normalize(diffs[mask].mean(axis=0))
            if float(np.dot(con_vecs[i] - abs_vecs[i], loo)) > 0:
                correct += 1
        self.anchor_loo_acc = round(correct / len(ABSTRACTION_ANCHORS), 3)

        # Layer 1 Domain Anchors (Unknown/Ambiguous Term Scanner)
        self.anchor_labels = [lbl for lbl, _ in DOMAIN_ANCHORS]
        d_vecs = embedder.encode_many([desc for _, desc in DOMAIN_ANCHORS])
        self.domain_mean = np.stack(d_vecs, axis=0).mean(axis=0)
        self.domain_centered = [l2_normalize(v - self.domain_mean) for v in d_vecs]

        ref_metrics = [self._raw_term_metrics(t) for t in CALIBRATION_TERMS]
        self.cal_stats: dict[str, tuple[float, float]] = {}
        for k in ("flatness", "rigidity", "instability", "fertility"):
            vals = [m[k] for m in ref_metrics]
            self.cal_stats[k] = (float(np.mean(vals)), float(np.std(vals)) or 1.0)

        # Layer 2 Pillar Anchors (orthogonal contrast-sharpened prototypes)
        bg_vecs = embedder.encode_many(ARG_BG_ANCHORS)
        self.arg_bg_mean = np.stack(bg_vecs, axis=0).mean(axis=0)
        self.pillar_vecs: dict[str, dict[str, np.ndarray]] = {}
        for skey, sinfo in SCHEMES.items():
            p_map: dict[str, np.ndarray] = {}
            if sinfo["pillars"]:
                p_raw = embedder.encode_many([p["anchor"] for p in sinfo["pillars"].values()])
                p_bg_centered = [l2_normalize(v - self.arg_bg_mean) for v in p_raw]
                p_centroid = np.stack(p_bg_centered, axis=0).mean(axis=0)
                for (pkey, _), v in zip(sinfo["pillars"].items(), p_bg_centered):
                    p_map[pkey] = l2_normalize(v - 0.5 * p_centroid)
            self.pillar_vecs[skey] = p_map

        # Precompute rebuttal similarity reference for Layer 2
        reb_texts = list(dict.fromkeys([x["attack"] for x in CALIBRATION_REBUTTAL] + [x["candidate"] for x in CALIBRATION_REBUTTAL]))
        embedder.encode_many(reb_texts)
        reb_pos_sims = [self.arg_centered_sim(x["candidate"], x["attack"]) for x in CALIBRATION_REBUTTAL if x["is_rebuttal"]]
        reb_neg_sims = [self.arg_centered_sim(x["candidate"], x["attack"]) for x in CALIBRATION_REBUTTAL if not x["is_rebuttal"]]
        self.reb_sim_mid = 0.5 * (float(np.mean(reb_pos_sims)) + float(np.mean(reb_neg_sims)))

        log_err(
            f"Layer 1+Pillar Calibrated | model={embedder.model_name} | 1 AU={self.anchor_unit:.4f} (LOO={self.anchor_loo_acc*100:.1f}%)"
        )

    def arg_centered_sim(self, t1: str, t2: str) -> float:
        v1, v2 = self.embedder.encode_many([t1, t2])
        return cos_sim(l2_normalize(v1 - self.arg_bg_mean), l2_normalize(v2 - self.arg_bg_mean))

    def map_pillar(self, text: str, scheme_key: str) -> tuple[str, float]:
        p_map = self.pillar_vecs.get(scheme_key, {})
        if not p_map:
            return "none", 0.0
        v = self.embedder.encode_many([text])[0]
        vc = l2_normalize(v - self.arg_bg_mean)
        best_p, best_s = "none", -1.0
        for pk, pv in p_map.items():
            s = cos_sim(vc, pv)
            if s > best_s:
                best_s = s
                best_p = pk
        return (best_p if best_s >= 0.05 else "none"), round(best_s, 3)

    def _raw_term_metrics(self, term: str) -> dict[str, Any]:
        framed = [f.format(w=term) for f in PROBE_FRAMES]
        vecs = self.embedder.encode_many([term] + framed)
        v_raw, v_frames = vecs[0], vecs[1:]
        tok_n = self.embedder.token_count(term)
        fertility = tok_n / max(1, len(term))
        pair_sims = [
            cos_sim(v_frames[i], v_frames[j])
            for i in range(len(v_frames))
            for j in range(i + 1, len(v_frames))
        ]
        rigidity = float(np.mean(pair_sims))
        instability = 1.0 - rigidity

        v_c = l2_normalize(v_raw - self.domain_mean)
        a_sims = [cos_sim(v_c, ac) for ac in self.domain_centered]
        best_idx = int(np.argmax(a_sims))
        peak_contrast = float(a_sims[best_idx] - np.median(a_sims))
        flatness = -peak_contrast

        return {
            "term": term,
            "fertility": round(fertility, 4),
            "rigidity": round(rigidity, 4),
            "instability": round(instability, 4),
            "flatness": round(flatness, 4),
            "nearest_anchor": self.anchor_labels[best_idx],
            "nearest_sim": round(float(a_sims[best_idx]), 3),
        }

    def scan_terms(
        self,
        texts: list[str],
        glossary: dict[str, str],
        ignored_terms: list[str] | None = None,
    ) -> dict[str, Any]:
        ignored = set(ignored_terms or [])
        candidates = extract_candidate_terms(texts)
        batch_texts: list[str] = []
        for t in candidates:
            batch_texts.append(t)
            batch_texts.extend(f.format(w=t) for f in PROBE_FRAMES)
        if batch_texts:
            self.embedder.encode_many(batch_texts)

        rows = []
        for t in candidates:
            m = self._raw_term_metrics(t)
            zf = (m["flatness"] - self.cal_stats["flatness"][0]) / self.cal_stats["flatness"][1]
            zr = (m["rigidity"] - self.cal_stats["rigidity"][0]) / self.cal_stats["rigidity"][1]
            zi = (m["instability"] - self.cal_stats["instability"][0]) / self.cal_stats["instability"][1]
            zt = (m["fertility"] - self.cal_stats["fertility"][0]) / self.cal_stats["fertility"][1]

            unknown_2d = 0.5 * zf + 0.5 * zr
            unknown_3d = (zf + zr + 0.5 * zt) / 2.5
            ambiguity_2d = 0.5 * zf + 0.5 * zi

            if unknown_2d >= 0.45 and zr >= 0.15:
                card_type = "ask_unknown"
            elif ambiguity_2d >= 0.45 and zi >= 0.15:
                card_type = "ask_ambiguous"
            elif zf >= 0.75:
                card_type = "ask_unknown"
            else:
                card_type = "ok_known"

            is_defined = any(
                bool(v.strip()) and (t == k or (len(t) >= 2 and t in k))
                for k, v in glossary.items()
            )
            rows.append(
                {
                    "term": t,
                    "card_type": card_type,
                    "unknown_score_2d": round(unknown_2d, 3),
                    "unknown_score_3d": round(unknown_3d, 3),
                    "ambiguity_score_2d": round(ambiguity_2d, 3),
                    "z_flatness": round(zf, 3),
                    "z_rigidity": round(zr, 3),
                    "nearest_anchor": m["nearest_anchor"],
                    "is_defined": is_defined,
                    "is_ignored": t in ignored,
                }
            )

        rows.sort(key=lambda r: max(r["unknown_score_2d"], r["ambiguity_score_2d"]), reverse=True)
        unknown_cards = [
            {
                "term": r["term"],
                "unknown_score_2d": r["unknown_score_2d"],
                "question": f"「{r['term']}」はこのプロジェクトでどういう意味・役割ですか？（1行で）",
            }
            for r in rows
            if r["card_type"] == "ask_unknown" and not r["is_defined"] and not r["is_ignored"]
        ]
        ambiguous_cards = [
            {
                "term": r["term"],
                "ambiguity_score_2d": r["ambiguity_score_2d"],
                "question": f"「{r['term']}」は文脈によって意味が揺れやすい語です。この資料ではどの意味・範囲を指しますか？",
            }
            for r in rows
            if r["card_type"] == "ask_ambiguous" and not r["is_defined"] and not r["is_ignored"]
        ]

        return {
            "model": self.embedder.model_name,
            "total_scanned": len(rows),
            "needs_human_clarification": bool(unknown_cards or ambiguous_cards),
            "unknown_cards": unknown_cards,
            "ambiguous_cards": ambiguous_cards,
            "already_defined_terms": [r["term"] for r in rows if r["is_defined"]],
        }

    def expand_with_glossary(
        self, text: str, glossary: dict[str, str], use_glossary: bool
    ) -> tuple[str, list[str]]:
        if not use_glossary or not glossary:
            return text, []
        if text in glossary and glossary[text].strip():
            return f"{text}（{glossary[text].strip()}）", [text]
        matched: list[tuple[str, str]] = []
        for k in sorted(glossary.keys(), key=len, reverse=True):
            v = glossary[k].strip()
            if k and v and k in text:
                matched.append((k, v))
                if len(matched) >= 3:
                    break
        if matched:
            notes = " / ".join(f"{k}: {v}" for k, v in matched)
            return f"{text}（{notes}）", [k for k, _ in matched]
        return text, []

    def lint_slide(
        self,
        parent: str,
        items: list[str],
        glossary: dict[str, str],
        use_glossary: bool = True,
        thresholds: dict[str, float] | None = None,
    ) -> dict[str, Any]:
        th = {
            "depth_dev_au": 0.35,
            "spread_au": 0.45,
            "sim_abs": 0.55,
            "sim_margin": 0.14,
            "rel_sim_min": 0.30,
            "rel_z_th": 1.50,
            "contain_diff_au": 0.22,
        }
        if thresholds:
            for k in th:
                if k in thresholds:
                    th[k] = float(thresholds[k])

        clean_items = [x.strip() for x in items if x.strip()]
        parent_clean = parent.strip() or "親テーマ未設定"
        n = len(clean_items)
        if n == 0:
            return {"status": "EMPTY", "parent": parent_clean, "items": [], "warnings": []}

        off_vecs = self.embedder.encode_many([parent_clean] + clean_items)
        p_off, it_off = off_vecs[0], off_vecs[1:]
        p_au = float(np.dot(p_off, self.axis)) / self.anchor_unit
        depth_off = [(float(np.dot(v, self.axis)) / self.anchor_unit) - p_au for v in it_off]
        med_off = float(np.median(depth_off))
        spread_off = float(max(depth_off) - min(depth_off)) if depth_off else 0.0

        parent_exp, _ = self.expand_with_glossary(parent_clean, glossary, use_glossary)
        items_exp: list[str] = []
        matched_keys: list[list[str]] = []
        for x in clean_items:
            ex, mk = self.expand_with_glossary(x, glossary, use_glossary)
            items_exp.append(ex)
            matched_keys.append(mk)

        on_vecs = self.embedder.encode_many([parent_exp] + items_exp)
        p_on, it_on = on_vecs[0], on_vecs[1:]
        p_on_c = l2_normalize(p_on - self.global_mean)
        v_on_c = [l2_normalize(v - self.global_mean) for v in it_on]
        sim_on = [[round(cos_sim(v_on_c[i], v_on_c[j]), 3) for j in range(n)] for i in range(n)]

        orth = [l2_normalize(v - float(np.dot(v, p_on_c)) * p_on_c) for v in v_on_c]
        U = np.stack(orth, axis=0)
        U_c = U - U.mean(axis=0, keepdims=True)
        if n == 1:
            angles = [0.0]
        elif n == 2:
            angles = [0.0, math.pi]
        else:
            u_svd, s_svd, _ = np.linalg.svd(U_c, full_matrices=False)
            coords_2d = u_svd[:, :2] * s_svd[:2]
            if coords_2d.shape[1] < 2:
                coords_2d = np.hstack([coords_2d, np.zeros((n, 2 - coords_2d.shape[1]))])
            angles = [float(math.atan2(y, x)) for x, y in coords_2d]

        nodes = []
        depth_outliers = []
        for i in range(n):
            dev = depth_off[i] - med_off
            st = "ok"
            if dev >= th["depth_dev_au"]:
                st = "too_concrete"
            elif dev <= -th["depth_dev_au"]:
                st = "too_abstract"
            if st != "ok":
                depth_outliers.append({"index": i, "text": clean_items[i], "dev_au": round(dev, 3), "direction": st})
            r = float(min(0.90, max(0.18, 0.52 + (dev / 0.55) * 0.34)))
            nodes.append(
                {
                    "index": i,
                    "text": clean_items[i],
                    "depth_off_au": round(depth_off[i], 3),
                    "dev_med_au": round(dev, 3),
                    "status": st,
                    "matched_glossary": matched_keys[i],
                    "x": round(r * math.cos(angles[i]), 4),
                    "y": round(r * math.sin(angles[i]), 4),
                }
            )

        min_idx = int(np.argmin(depth_off))
        max_idx = int(np.argmax(depth_off))
        is_wide_spread = (n >= 3) and (spread_off >= th["spread_au"])

        all_off_diag = [sim_on[i][j] for i in range(n) for j in range(i + 1, n)]
        sim_mean = float(np.mean(all_off_diag)) if all_off_diag else 0.0
        sim_std = float(np.std(all_off_diag)) if all_off_diag else 0.0

        pair_candidates = []
        for i in range(n):
            for j in range(i + 1, n):
                s_ij = sim_on[i][j]
                others = [sim_on[a][b] for a in range(n) for b in range(a + 1, n) if (a, b) != (i, j)]
                other_mean = float(np.mean(others)) if others else 0.0
                margin = s_ij - other_mean
                z_sim = (s_ij - sim_mean) / sim_std if sim_std > 1e-6 else 0.0

                margin_ok = (len(others) == 0) or (margin >= th["sim_margin"])
                abs_hit = (s_ij >= th["sim_abs"]) and margin_ok
                rel_hit = (
                    (n >= 4)
                    and (s_ij >= th["rel_sim_min"])
                    and (z_sim >= th["rel_z_th"])
                    and (margin >= th["sim_margin"])
                )
                if abs_hit or rel_hit:
                    d_diff = depth_off[i] - depth_off[j]
                    child, par = (i, j) if d_diff >= 0 else (j, i)
                    kind = "directed_containment" if abs(d_diff) >= th["contain_diff_au"] else "ambiguous_overlap"
                    pair_candidates.append(
                        {
                            "child_index": child,
                            "child_text": clean_items[child],
                            "parent_index": par,
                            "parent_text": clean_items[par],
                            "kind": kind,
                            "sim_on": round(s_ij, 3),
                            "margin_on": round(margin, 3),
                            "z_sim": round(z_sim, 2),
                            "depth_diff_au": round(abs(d_diff), 3),
                            "trigger": "absolute" if abs_hit else "relative",
                        }
                    )
        pair_candidates.sort(key=lambda e: e["sim_on"] + e["margin_on"], reverse=True)

        warnings: list[dict[str, Any]] = []
        for p in pair_candidates:
            if p["kind"] == "directed_containment":
                warnings.append(
                    {
                        "code": "CONTAINMENT_CONFLICT",
                        "severity": "error",
                        "message": f"「{p['child_text']}」は「{p['parent_text']}」の下位項目・内訳の可能性があります (simON={p['sim_on']:.2f}, 抽象度差={p['depth_diff_au']:.2f} AU)",
                        "suggested_action": f"「{p['child_text']}」を「{p['parent_text']}」の子階層へ下げるか、別軸へ書き換えてください。",
                        "pair": [p["child_index"], p["parent_index"]],
                    }
                )
            else:
                warnings.append(
                    {
                        "code": "OVERLAP_CONFIRMATION",
                        "severity": "question",
                        "message": f"「{p['child_text']}」と「{p['parent_text']}」が意味的に突出して近いです (simON={p['sim_on']:.2f}, z={p['z_sim']:+.2f}, margin=+{p['margin_on']:.2f})",
                        "suggested_action": "人間に「並列の別論点として残すか、同じグループへまとめるか」を確認してください。",
                        "pair": [p["child_index"], p["parent_index"]],
                    }
                )

        if depth_outliers:
            for o in depth_outliers:
                if o["direction"] == "too_concrete":
                    warnings.append(
                        {
                            "code": "DEPTH_TOO_CONCRETE",
                            "severity": "error",
                            "target_index": o["index"],
                            "message": f"「{o['text']}」が兄弟中央値より {o['dev_au']:+.2f} AU 具体側へ突出しています。",
                            "suggested_action": f"「{o['text']}」を抽象化したリライト案を3つ作り、evaluate_rewrites で中央値 ({med_off:+.2f} AU) 付近に揃う案を選んでください。",
                        }
                    )
                else:
                    warnings.append(
                        {
                            "code": "DEPTH_TOO_ABSTRACT",
                            "severity": "error",
                            "target_index": o["index"],
                            "message": f"「{o['text']}」が兄弟中央値より {o['dev_au']:+.2f} AU 抽象側へ寄っています。",
                            "suggested_action": f"「{o['text']}」を具体化・分解するか、別スライド（上位の柱）へ逃がす・親を1段具体化する案を併記してください。",
                        }
                    )
        elif is_wide_spread:
            warnings.append(
                {
                    "code": "GRANULARITY_WIDE_SPREAD",
                    "severity": "warning",
                    "message": f"全体幅が {spread_off:.2f} AU あり、上位の柱「{clean_items[min_idx]}」({depth_off[min_idx]:+.2f} AU) と個別タスク「{clean_items[max_idx]}」({depth_off[max_idx]:+.2f} AU) が横並びになっています。",
                    "suggested_action": "clustering 提案を参照して 2〜3 グループへ2階層化してください。needs_new_umbrella_heading=true のグループには新しい上位見出しを命名してください。",
                }
            )

        has_error = any(w["severity"] == "error" for w in warnings)
        has_warn = bool(warnings)
        status = "FAIL" if has_error else ("WARN" if has_warn else "PASS")

        return {
            "status": status,
            "model": self.embedder.model_name,
            "parent": parent_clean,
            "item_count": n,
            "depth_median_au": round(med_off, 3),
            "spread_off_au": round(spread_off, 3),
            "sim_stats": {"mean": round(sim_mean, 3), "std": round(sim_std, 3)},
            "warnings": warnings,
            "nodes": nodes,
            "layers": build_depth_layers(clean_items, depth_off),
            "clustering": build_clustering_proposals(clean_items, sim_on, depth_off),
            "pair_candidates": pair_candidates,
            "sim_on": sim_on,
            "thresholds": th,
        }

    def lint_outline(
        self,
        markdown_outline: str,
        glossary: dict[str, str],
        use_glossary: bool = True,
        thresholds: dict[str, float] | None = None,
    ) -> dict[str, Any]:
        groups = parse_markdown_outline(markdown_outline)
        if not groups:
            return {
                "status": "EMPTY",
                "total_nodes": 0,
                "message": "Markdown から子要素を2つ以上もつ階層ノードが見つかりませんでした。",
                "results": [],
            }

        results = []
        pass_cnt = warn_cnt = fail_cnt = 0
        for g in groups:
            res = self.lint_slide(
                parent=g["parent"],
                items=g["items"],
                glossary=glossary,
                use_glossary=use_glossary,
                thresholds=thresholds,
            )
            if res["status"] == "PASS":
                pass_cnt += 1
            elif res["status"] == "WARN":
                warn_cnt += 1
            else:
                fail_cnt += 1

            results.append(
                {
                    "path": g["path"],
                    "depth": g["depth"],
                    "parent": g["parent"],
                    "items": g["items"],
                    "status": res["status"],
                    "spread_off_au": res["spread_off_au"],
                    "warnings": res["warnings"],
                    "nodes_summary": [
                        {
                            "text": nd["text"],
                            "depth_off_au": nd["depth_off_au"],
                            "dev_med_au": nd["dev_med_au"],
                            "status": nd["status"],
                        }
                        for nd in res["nodes"]
                    ],
                    "recommended_groups": (
                        res["clustering"]["options"][str(res["clustering"]["recommended_k"])]["groups"]
                        if res["clustering"]["available"]
                        else []
                    ),
                }
            )

        overall = "FAIL" if fail_cnt > 0 else ("WARN" if warn_cnt > 0 else "PASS")
        return {
            "overall_status": overall,
            "model": self.embedder.model_name,
            "summary": {
                "total_parent_nodes": len(groups),
                "pass": pass_cnt,
                "warn": warn_cnt,
                "fail": fail_cnt,
            },
            "results": results,
        }

    def evaluate_rewrites(
        self,
        parent: str,
        items: list[str],
        target_index: int,
        candidates: list[str],
        glossary: dict[str, str],
        use_glossary: bool = True,
    ) -> dict[str, Any]:
        if target_index < 0 or target_index >= len(items):
            raise ValueError(f"target_index {target_index} is out of range for {len(items)} items.")

        baseline = self.lint_slide(parent, items, glossary, use_glossary=use_glossary)
        base_node = baseline["nodes"][target_index]

        evaluated = []
        for cand in candidates:
            cand_clean = cand.strip()
            if not cand_clean:
                continue
            new_items = list(items)
            new_items[target_index] = cand_clean
            res = self.lint_slide(parent, new_items, glossary, use_glossary=use_glossary)
            nd = res["nodes"][target_index]
            err_cnt = sum(1 for w in res["warnings"] if w["severity"] == "error")
            warn_cnt = len(res["warnings"])

            evaluated.append(
                {
                    "candidate": cand_clean,
                    "status": res["status"],
                    "spread_off_au": res["spread_off_au"],
                    "spread_delta_au": round(res["spread_off_au"] - baseline["spread_off_au"], 3),
                    "target_depth_au": nd["depth_off_au"],
                    "target_dev_med_au": nd["dev_med_au"],
                    "error_count": err_cnt,
                    "warning_count": warn_cnt,
                    "warnings": [w["message"] for w in res["warnings"]],
                }
            )

        evaluated.sort(
            key=lambda e: (
                e["error_count"],
                e["warning_count"],
                e["spread_off_au"],
                abs(e["target_dev_med_au"]),
            )
        )

        return {
            "parent": parent,
            "original_item": items[target_index],
            "baseline": {
                "status": baseline["status"],
                "spread_off_au": baseline["spread_off_au"],
                "target_depth_au": base_node["depth_off_au"],
                "target_dev_med_au": base_node["dev_med_au"],
            },
            "best_candidate": evaluated[0]["candidate"] if evaluated else None,
            "ranked_candidates": evaluated,
        }

    # -----------------------------------------------------------------------
    # Layer 1 v2 Global & Structural Math Tools (Scale-Free, Deterministic)
    # -----------------------------------------------------------------------
    @staticmethod
    def _severity_tier(val: float, warn_th: float, review_th: float, higher_is_bad: bool = True) -> str:
        if higher_is_bad:
            return "WARN" if val >= warn_th else ("REVIEW" if val >= review_th else "OK")
        return "WARN" if val <= warn_th else ("REVIEW" if val <= review_th else "OK")

    @staticmethod
    def _mean_center_norm(mat: np.ndarray) -> np.ndarray:
        centered = mat - np.mean(mat, axis=0, keepdims=True)
        norms = np.linalg.norm(centered, axis=1, keepdims=True)
        norms = np.where(norms > 1e-12, norms, 1.0)
        return centered / norms

    def _encode_matrix(self, texts: list[str], glossary: dict[str, str] | None, use_glossary: bool) -> np.ndarray:
        enc_texts = [
            self._expand_with_glossary(t, glossary) if (use_glossary and glossary) else t
            for t in texts
        ]
        vecs = np.stack(self.embedder.encode_many(enc_texts), axis=0).astype(np.float64)
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        norms = np.where(norms > 1e-12, norms, 1.0)
        return vecs / norms

    def rank_information_contribution(
        self,
        items: list[str],
        parent: str | None = None,
        glossary: dict[str, str] | None = None,
        use_glossary: bool = True,
    ) -> dict[str, Any]:
        """Rank bullets by leave-one-out Facility Location contribution ratio (ΔF_i / median)."""
        clean_items = [str(x).strip() for x in items if str(x).strip()]
        n = len(clean_items)
        if n < 2:
            return {
                "model": self.embedder.model_name,
                "parent": parent,
                "status": "OK",
                "item_count": n,
                "ranking_low_to_high": [
                    {
                        "index": i,
                        "text": clean_items[i],
                        "delta_f": 1.0,
                        "rel_contrib": 1.0,
                        "nearest_index": None,
                        "nearest_sim": 0.0,
                        "level": "OK",
                    }
                    for i in range(n)
                ],
                "duplicate_pairs": [],
                "summary": "2項目未満のため情報寄与度の比較は不要です。",
            }

        vecs = self._encode_matrix(clean_items, glossary, use_glossary)
        sim = vecs @ vecs.T
        sim_pos = np.maximum(0.0, sim)
        np.fill_diagonal(sim_pos, -1.0)
        nearest_idx = np.argmax(sim_pos, axis=1)
        nearest_sim = np.max(sim_pos, axis=1)
        delta_f = 1.0 - np.maximum(0.0, nearest_sim)
        med_df = max(float(np.median(delta_f)), 1e-6)
        rel_contrib = delta_f / med_df

        ranking = []
        for i in np.argsort(rel_contrib, kind="mergesort").tolist():
            lvl = self._severity_tier(float(rel_contrib[i]), warn_th=0.78, review_th=0.88, higher_is_bad=False)
            ranking.append(
                {
                    "index": int(i),
                    "text": clean_items[i],
                    "delta_f": round(float(delta_f[i]), 4),
                    "rel_contrib": round(float(rel_contrib[i]), 3),
                    "nearest_index": int(nearest_idx[i]),
                    "nearest_sim": round(float(max(0.0, nearest_sim[i])), 3),
                    "level": lvl,
                }
            )

        # Pair symmetric duplicate/near-duplicate items so the human chooses which copy to keep
        seen_pairs: set[tuple[int, int]] = set()
        duplicate_pairs = []
        for row in ranking:
            if row["level"] in ("WARN", "REVIEW") and row["nearest_index"] is not None:
                a, b = sorted((row["index"], row["nearest_index"]))
                if (a, b) in seen_pairs:
                    continue
                seen_pairs.add((a, b))
                duplicate_pairs.append(
                    {
                        "pair": [a, b],
                        "texts": [clean_items[a], clean_items[b]],
                        "sim": round(float(max(0.0, sim[a, b])), 3),
                        "min_rel_contrib": round(float(min(rel_contrib[a], rel_contrib[b])), 3),
                        "level": row["level"],
                    }
                )

        if any(r["level"] == "WARN" for r in ranking):
            status = "WARN"
            summary = f"冗長候補ペアを {sum(1 for p in duplicate_pairs if p['level'] == 'WARN')} 組検出しました。ペアのうち一方を残し、統合・削除を検討してください。"
        elif any(r["level"] == "REVIEW" for r in ranking):
            status = "REVIEW"
            summary = f"軽微な重複候補ペアを {len(duplicate_pairs)} 組検出しました。内容の独立性を確認してください。"
        else:
            status = "OK"
            summary = "全項目が相対的に独立しており、削除候補の偏りは見られません。"

        return {
            "model": self.embedder.model_name,
            "parent": parent,
            "status": status,
            "item_count": n,
            "median_delta_f": round(med_df, 4),
            "thresholds": {"warn_rel_contrib": 0.78, "review_rel_contrib": 0.88},
            "ranking_low_to_high": ranking,
            "duplicate_pairs": duplicate_pairs,
            "summary": summary,
        }

    @staticmethod
    def _max_severity(*levels: str) -> str:
        order = {"OK": 0, "INFO": 0, "REVIEW": 1, "WARN": 2}
        best = "OK"
        for lv in levels:
            if order.get(lv, 0) > order.get(best, 0):
                best = lv
        return best

    def _get_or_build_2pt_cal(self) -> tuple[float, float, bool]:
        """Compute and cache 2-point affine distance calibration `(cal_same, cal_cross, is_calibrated)`."""
        cached = getattr(self, "_topic_2pt_cal", None)
        if cached is not None:
            return cached
        sents: list[str] = []
        cids: list[int] = []
        for cid, (_, group) in enumerate(CAL_TOPIC_CLUSTERS):
            for s in group:
                sents.append(s)
                cids.append(cid)
        vecs = np.asarray(self.embedder.encode_many(sents), dtype=np.float64)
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
        cal_same = float(np.median(same_d))
        cal_cross = float(np.median(cross_d))
        is_cal = (cal_cross - cal_same) > 0.01
        res = (cal_same, cal_cross, is_cal)
        setattr(self, "_topic_2pt_cal", res)
        return res

    def audit_mece_coverage(
        self,
        parent: str,
        items: list[str],
        ref_aspects: list[str] | None = None,
        glossary: dict[str, str] | None = None,
        use_glossary: bool = True,
        collapse_warn_2pt: float = -1.10,
        collapse_review_2pt: float = -0.90,
    ) -> dict[str, Any]:
        """Audit MECE independence (centered Gram effective rank + 2-point affine collapse check) and coverage gaps."""
        clean_items = [str(x).strip() for x in items if str(x).strip()]
        k = len(clean_items)
        if k < 2:
            return {
                "model": self.embedder.model_name,
                "parent": parent,
                "status": "OK",
                "item_count": k,
                "me": {
                    "effective_rank": float(k),
                    "effective_rank_ratio": 1.0,
                    "calibrated_2pt": False,
                    "mean_dist_2pt": None,
                    "collapse_level": "OK",
                    "total_collapse_detected": False,
                    "level": "OK",
                },
                "ce": {"available": False, "level": "INFO", "aspect_gaps": []},
                "summary": "2項目未満のため MECE 監査をスキップしました。",
            }

        vecs = self._encode_matrix(clean_items, glossary, use_glossary)
        item_dists = np.maximum(0.0, 1.0 - vecs @ vecs.T)
        tri = item_dists[np.triu_indices(k, k=1)]
        # Un-renormalized centered covariance Gram matrix (detects partial duplicate collapse)
        vc = vecs - np.mean(vecs, axis=0, keepdims=True)
        evals = np.maximum(np.linalg.eigvalsh(vc @ vc.T), 0.0)
        total_var = float(np.sum(evals))
        if total_var > 1e-12:
            probs = evals / total_var
            probs = probs[probs > 1e-12]
            eff_rank = math.exp(-float(np.sum(probs * np.log(probs))))
            eff_ratio = eff_rank / max(k - 1, 1)
        else:
            eff_rank = 0.0
            eff_ratio = 0.0
        r_eff_level = self._severity_tier(eff_ratio, warn_th=0.960, review_th=0.970, higher_is_bad=False)

        # 2-point affine total-collapse check (catches uniform paraphrase collapse [A, A', A''])
        cal_same, cal_cross, is_cal = self._get_or_build_2pt_cal()
        if is_cal and len(tri) > 0:
            mean_pair_dist = float(np.mean(tri))
            mean_dist_2pt: float | None = (mean_pair_dist - cal_same) / max(cal_cross - cal_same, 1e-6)
            collapse_level = self._severity_tier(
                mean_dist_2pt,
                warn_th=float(collapse_warn_2pt),
                review_th=float(collapse_review_2pt),
                higher_is_bad=False,
            )
        else:
            mean_dist_2pt = None
            collapse_level = "OK"
        me_level = self._max_severity(r_eff_level, collapse_level)

        clean_refs = [str(r).strip() for r in (ref_aspects or []) if str(r).strip()]
        if clean_refs:
            ref_vecs = self._encode_matrix(clean_refs, glossary, use_glossary)
            med_item_d = max(float(np.median(tri)), 1e-6)
            min_d = np.min(np.maximum(0.0, 1.0 - ref_vecs @ vecs.T), axis=1)
            cov_mean_ratio = float(np.mean(min_d)) / med_item_d
            ce_level = self._severity_tier(cov_mean_ratio, warn_th=1.05, review_th=0.95, higher_is_bad=True)
            aspect_gaps = [
                {
                    "aspect": clean_refs[j],
                    "min_dist": round(float(min_d[j]), 4),
                    "dist_ratio": round(float(min_d[j] / med_item_d), 3),
                    "level": self._severity_tier(float(min_d[j] / med_item_d), warn_th=1.20, review_th=1.00, higher_is_bad=True),
                }
                for j in np.argsort(-min_d, kind="mergesort").tolist()
            ]
            ce_info: dict[str, Any] = {
                "available": True,
                "cov_mean_ratio": round(cov_mean_ratio, 3),
                "median_item_dist": round(med_item_d, 4),
                "level": ce_level,
                "aspect_gaps": aspect_gaps,
            }
        else:
            p_vec = self._encode_matrix([parent], glossary, use_glossary)[0]
            centroid = np.mean(vecs, axis=0)
            cn = float(np.linalg.norm(centroid))
            centroid = centroid / cn if cn > 1e-12 else centroid
            ce_info = {
                "available": False,
                "parent_centroid_dist": round(max(0.0, float(1.0 - np.dot(centroid, p_vec))), 4),
                "level": "INFO",
                "aspect_gaps": [],
                "note": "ref_aspects を渡すと無次元被覆ギャップ比（CE）と欠落観点ランキングを算出します。",
            }

        levels = [me_level] + ([ce_info["level"]] if ce_info["available"] else [])
        status = "WARN" if "WARN" in levels else ("REVIEW" if "REVIEW" in levels else "OK")
        parts = [f"ME(独立性)={me_level} (r_eff比={eff_ratio:.3f})"]
        if collapse_level != "OK" and mean_dist_2pt is not None:
            parts.append(f"全面重複検知={collapse_level} (mean_dist_2pt={mean_dist_2pt:.3f})")
        if ce_info["available"]:
            top_gap = ce_info["aspect_gaps"][0]["aspect"]
            parts.append(f"CE(網羅性)={ce_info['level']} (被覆比={ce_info['cov_mean_ratio']:.3f}, 最遠観点=『{top_gap}』)")
        return {
            "model": self.embedder.model_name,
            "parent": parent,
            "status": status,
            "item_count": k,
            "thresholds": {
                "me_warn_erank_ratio": 0.960,
                "me_review_erank_ratio": 0.970,
                "me_collapse_warn_2pt": float(collapse_warn_2pt),
                "me_collapse_review_2pt": float(collapse_review_2pt),
                "ce_warn_cov_ratio": 1.05,
                "ce_review_cov_ratio": 0.95,
            },
            "me": {
                "effective_rank": round(eff_rank, 3),
                "max_centered_rank": max(k - 1, 1),
                "effective_rank_ratio": round(eff_ratio, 3),
                "calibrated_2pt": is_cal,
                "mean_dist_2pt": round(mean_dist_2pt, 4) if mean_dist_2pt is not None else None,
                "collapse_level": collapse_level,
                "total_collapse_detected": collapse_level == "WARN",
                "level": me_level,
            },
            "ce": ce_info,
            "summary": " / ".join(parts),
        }

    def lint_deck_flow(
        self,
        slides: list[str],
        glossary: dict[str, str] | None = None,
        use_glossary: bool = True,
        step_jump_warn_2pt: float = 1.60,
        step_jump_review_2pt: float = 1.40,
        allow_bookend_echo: bool = True,
    ) -> dict[str, Any]:
        """Audit deck-level trajectory: jumps, local detours, cross-slide redundancy, and backtracks."""
        clean_slides = [str(s).strip() for s in slides if str(s).strip()]
        t_len = len(clean_slides)
        if t_len < 3:
            return {
                "model": self.embedder.model_name,
                "status": "OK",
                "slide_count": t_len,
                "tortuosity": 1.0,
                "jumps": [],
                "local_detours": [],
                "redundancies": [],
                "backtracks": [],
                "summary": "3枚未満のため Deck 軌跡監査をスキップしました。",
            }

        vecs = self._encode_matrix(clean_slides, glossary, use_glossary)
        dist_raw = np.maximum(0.0, 1.0 - vecs @ vecs.T)
        vc_norm = self._mean_center_norm(vecs)
        sim_cent = vc_norm @ vc_norm.T

        # Tortuosity (triangle inequality guarantees >= 1.0 when endpoints differ)
        path_len = float(np.sum(np.linalg.norm(vecs[1:] - vecs[:-1], axis=1)))
        disp = float(np.linalg.norm(vecs[-1] - vecs[0]))
        tortuosity = path_len / max(disp, 1e-9)

        # Jump ratio relative to Q25 step distance + 2-point affine step distance (cross-model calibrated)
        cal_same, cal_cross, is_cal = self._get_or_build_2pt_cal()
        step_dists = np.array([dist_raw[i, i + 1] for i in range(t_len - 1)], dtype=np.float64)
        q25_step = max(float(np.percentile(step_dists, 25)), 1e-6)
        jump_ratios = step_dists / q25_step
        jumps = []
        for i in range(t_len - 1):
            sd = float(step_dists[i])
            jr = float(jump_ratios[i])
            q25_lvl = self._severity_tier(jr, warn_th=1.55, review_th=1.38, higher_is_bad=True)
            if is_cal:
                s2pt: float | None = (sd - cal_same) / max(cal_cross - cal_same, 1e-6)
                s2pt_lvl = self._severity_tier(
                    s2pt, warn_th=float(step_jump_warn_2pt), review_th=float(step_jump_review_2pt), higher_is_bad=True
                )
            else:
                s2pt = None
                s2pt_lvl = "OK"
            jumps.append(
                {
                    "from_index": i,
                    "to_index": i + 1,
                    "jump_ratio_q25": round(jr, 3),
                    "step_dist": round(sd, 4),
                    "step_dist_2pt": round(s2pt, 4) if s2pt is not None else None,
                    "level": self._max_severity(q25_lvl, s2pt_lvl),
                    "texts": [clean_slides[i], clean_slides[i + 1]],
                }
            )
        jumps.sort(key=lambda x: (-(2 if x["level"] == "WARN" else (1 if x["level"] == "REVIEW" else 0)), -x["jump_ratio_q25"], -(x["step_dist_2pt"] or 0.0)))

        # Local geometric detour ratio (pinpoints an off-topic inserted slide)
        local_detours = []
        for i in range(1, t_len - 1):
            shortcut = max(float(dist_raw[i - 1, i + 1]), 1e-6)
            detour = float((dist_raw[i - 1, i] + dist_raw[i, i + 1]) / (2.0 * shortcut))
            local_detours.append(
                {
                    "slide_index": i,
                    "detour_ratio": round(detour, 3),
                    "level": self._severity_tier(detour, warn_th=1.50, review_th=1.35, higher_is_bad=True),
                    "text": clean_slides[i],
                }
            )
        local_detours.sort(key=lambda x: -x["detour_ratio"])

        # Tier 1: Cross-slide redundancy (non-adjacent pairs, centered cosine)
        redundancies = []
        for i in range(t_len):
            for j in range(i + 2, t_len):
                sc = float(sim_cent[i, j])
                lvl = self._severity_tier(sc, warn_th=0.24, review_th=0.18, higher_is_bad=True)
                if lvl != "OK":
                    redundancies.append(
                        {
                            "pair": [i, j],
                            "sim_cent": round(sc, 3),
                            "level": lvl,
                            "texts": [clean_slides[i], clean_slides[j]],
                        }
                    )
        redundancies.sort(key=lambda x: -x["sim_cent"])
        warn_red_targets = {r["pair"][1] for r in redundancies if r["level"] == "WARN"}

        # Tier 2: Story backtrack (mutually exclusive with Tier 1 WARN target slides; optional bookend echo exemption)
        backtracks = []
        for i in range(2, t_len):
            if i in warn_red_targets:
                continue
            best_s = int(np.argmax(sim_cent[i, : i - 1]))
            exc = float(sim_cent[i, best_s] - sim_cent[i, i - 1])
            is_bookend = bool(allow_bookend_echo and i == t_len - 1 and best_s == 0)
            lvl = "OK" if is_bookend else self._severity_tier(exc, warn_th=0.40, review_th=0.30, higher_is_bad=True)
            backtracks.append(
                {
                    "slide_index": i,
                    "returns_to_index": best_s,
                    "return_excess_cent": round(exc, 3),
                    "bookend_echo": is_bookend,
                    "level": lvl,
                    "text": clean_slides[i],
                    "target_text": clean_slides[best_s],
                }
            )
        backtracks.sort(key=lambda x: -x["return_excess_cent"])

        all_levels = (
            [j["level"] for j in jumps]
            + [d["level"] for d in local_detours]
            + [r["level"] for r in redundancies]
            + [b["level"] for b in backtracks]
        )
        status = "WARN" if "WARN" in all_levels else ("REVIEW" if "REVIEW" in all_levels else "OK")
        flagged_summary = []
        if any(j["level"] != "OK" for j in jumps):
            flagged_summary.append(f"飛躍候補={jumps[0]['from_index']}->{jumps[0]['to_index']} ({jumps[0]['level']})")
        if any(d["level"] != "OK" for d in local_detours):
            flagged_summary.append(f"逸脱頁候補=s{local_detours[0]['slide_index']} ({local_detours[0]['level']})")
        if redundancies:
            flagged_summary.append(f"頁横断重複={len(redundancies)}組")
        if any(b["level"] != "OK" for b in backtracks):
            flagged_summary.append(f"逆戻り候補=s{backtracks[0]['slide_index']}->s{backtracks[0]['returns_to_index']} ({backtracks[0]['level']})")

        return {
            "model": self.embedder.model_name,
            "status": status,
            "slide_count": t_len,
            "tortuosity": round(tortuosity, 3),
            "thresholds": {
                "jump_warn_q25": 1.55,
                "jump_review_q25": 1.38,
                "step_jump_warn_2pt": float(step_jump_warn_2pt),
                "step_jump_review_2pt": float(step_jump_review_2pt),
                "allow_bookend_echo": bool(allow_bookend_echo),
                "calibrated_2pt": is_cal,
                "detour_warn": 1.50,
                "detour_review": 1.35,
                "redundancy_warn_sim_cent": 0.24,
                "redundancy_review_sim_cent": 0.18,
                "backtrack_warn_excess": 0.40,
                "backtrack_review_excess": 0.30,
            },
            "jumps": jumps[:3],
            "local_detours": local_detours[:3],
            "redundancies": redundancies[:5],
            "backtracks": backtracks[:3],
            "summary": " / ".join(flagged_summary) if flagged_summary else "Deck 全体の流れは滑らかです。",
        }

    def lint_matrix_axes(
        self,
        headers: list[str],
        rows: list[list[str]],
        glossary: dict[str, str] | None = None,
        use_glossary: bool = True,
    ) -> dict[str, Any]:
        """Audit comparison table axes (duplicates), cells (deduped Two-Way ANOVA energy ratio), and 1 AU granularity."""
        c_cnt = len(headers)
        r_cnt = len(rows)
        if c_cnt < 2 or r_cnt < 2:
            raise ValueError("lint_matrix_axes requires at least 2 headers and 2 rows.")
        for idx, row in enumerate(rows):
            if len(row) != c_cnt:
                raise ValueError(f"Row {idx} has {len(row)} cells, expected {c_cnt} to match headers.")

        flat_cells = [str(cell).strip() for row in rows for cell in row]
        cv = self._encode_matrix(flat_cells, glossary, use_glossary).reshape(r_cnt, c_cnt, -1)

        # 1. Duplicate column axes (column-mean cosine distance compression ratio)
        col_means = np.mean(cv, axis=0)
        cm_norms = np.linalg.norm(col_means, axis=1, keepdims=True)
        cm_norms = np.where(cm_norms > 1e-12, cm_norms, 1.0)
        col_means = col_means / cm_norms
        col_dists = np.maximum(0.0, 1.0 - col_means @ col_means.T)
        raw_pairs = [(a, b, float(col_dists[a, b])) for a in range(c_cnt) for b in range(a + 1, c_cnt)]
        med_cd = max(float(np.median([x[2] for x in raw_pairs])), 1e-6)
        duplicate_columns = sorted(
            [
                {
                    "col_indices": [a, b],
                    "headers": [headers[a], headers[b]],
                    "dist_comp_ratio": round(d / med_cd, 3),
                    "level": self._severity_tier(d / med_cd, warn_th=0.55, review_th=0.72, higher_is_bad=False),
                }
                for a, b, d in raw_pairs
            ],
            key=lambda x: x["dist_comp_ratio"],
        )

        # 2. Deduped Two-Way ANOVA residual energy ratio (prevents duplicate cols distorting residuals)
        drop_cols: set[int] = set()
        for pair in duplicate_columns:
            if pair["level"] == "WARN" and (c_cnt - len(drop_cols)) > 2:
                drop_cols.add(pair["col_indices"][1])
        keep_cols = [c for c in range(c_cnt) if c not in drop_cols]
        cv_an = cv[:, keep_cols, :]
        mu = np.mean(cv_an, axis=(0, 1), keepdims=True)
        alpha = np.mean(cv_an, axis=1, keepdims=True) - mu
        beta = np.mean(cv_an, axis=0, keepdims=True) - mu
        eps = cv_an - mu - alpha - beta
        e2 = np.sum(eps ** 2, axis=2)
        sst = float(np.sum((cv_an - mu) ** 2))
        ss_row = float(len(keep_cols) * np.sum(alpha ** 2))
        ss_col = float(r_cnt * np.sum(beta ** 2))
        ss_res = float(np.sum(e2))
        balance_err = abs(sst - (ss_row + ss_col + ss_res))
        mean_e2 = max(float(np.mean(e2)), 1e-12)
        energy_ratio = e2 / mean_e2

        mismatched_cells = []
        for r in range(r_cnt):
            for c_pos, orig_c in enumerate(keep_cols):
                val = float(energy_ratio[r, c_pos])
                mismatched_cells.append(
                    {
                        "row_index": r,
                        "col_index": orig_c,
                        "col_header": headers[orig_c],
                        "text": rows[r][orig_c],
                        "anova_energy_ratio": round(val, 3),
                        "level": self._severity_tier(val, warn_th=2.00, review_th=1.65, higher_is_bad=True),
                    }
                )
        mismatched_cells.sort(key=lambda x: -x["anova_energy_ratio"])

        # 3. Within-column 1 AU granularity spread
        raw_cell_vecs = np.stack(self.embedder.encode_many(flat_cells), axis=0).astype(np.float64).reshape(r_cnt, c_cnt, -1)
        au_vals = (raw_cell_vecs @ self.axis) / self.anchor_unit
        column_granularity = []
        for c in range(c_cnt):
            spread = float(np.max(au_vals[:, c]) - np.min(au_vals[:, c]))
            column_granularity.append(
                {
                    "col_index": c,
                    "header": headers[c],
                    "au_spread": round(spread, 3),
                    "min_au": round(float(np.min(au_vals[:, c])), 3),
                    "max_au": round(float(np.max(au_vals[:, c])), 3),
                    "level": self._severity_tier(spread, warn_th=0.65, review_th=0.45, higher_is_bad=True),
                }
            )
        column_granularity.sort(key=lambda x: -x["au_spread"])

        all_levels = (
            [p["level"] for p in duplicate_columns]
            + [m["level"] for m in mismatched_cells]
            + [g["level"] for g in column_granularity]
        )
        status = "WARN" if "WARN" in all_levels else ("REVIEW" if "REVIEW" in all_levels else "OK")
        notes = []
        if any(p["level"] != "OK" for p in duplicate_columns):
            notes.append(f"重複列候補={duplicate_columns[0]['headers']} ({duplicate_columns[0]['level']})")
        if any(m["level"] != "OK" for m in mismatched_cells):
            notes.append(f"ズレセル候補=({mismatched_cells[0]['row_index']},{mismatched_cells[0]['col_index']}) {mismatched_cells[0]['level']}")
        if any(g["level"] != "OK" for g in column_granularity):
            notes.append(f"粒度ブレ列=『{column_granularity[0]['header']}』 ({column_granularity[0]['au_spread']:.2f} AU)")

        return {
            "model": self.embedder.model_name,
            "status": status,
            "shape": [r_cnt, c_cnt],
            "anova_deduped_columns": [headers[c] for c in sorted(drop_cols)],
            "anova_energy_balance_err": float(f"{balance_err:.2e}"),
            "thresholds": {
                "dup_warn_comp_ratio": 0.55,
                "dup_review_comp_ratio": 0.72,
                "cell_warn_energy_ratio": 2.00,
                "cell_review_energy_ratio": 1.65,
                "gran_warn_au": 0.65,
                "gran_review_au": 0.45,
            },
            "duplicate_columns": duplicate_columns[:3],
            "mismatched_cells": mismatched_cells[:3],
            "column_granularity": column_granularity,
            "summary": " / ".join(notes) if notes else "列軸の独立性・セル整合性・列内粒度は良好です。",
        }

    def audit_title_body_grounding(
        self,
        title: str,
        body_items: list[str],
        glossary: dict[str, str] | None = None,
        use_glossary: bool = True,
        review_resid: float = 0.80,
        warn_resid: float = 0.92,
    ) -> dict[str, Any]:
        """Measure title-to-body subspace orthogonal residual (cross-model stable, ∈ [0, 1])."""
        title_clean = str(title or "").strip()
        clean_items = [str(x).strip() for x in (body_items or []) if str(x).strip()]
        if not title_clean or not clean_items:
            return {
                "status": "EMPTY",
                "model": self.embedder.model_name,
                "title": title_clean,
                "body_count": len(clean_items),
                "subspace_resid": None,
                "proj_norm": None,
                "pythagoras_err": None,
                "au_gap_au": None,
                "thresholds": {"review_resid": float(review_resid), "warn_resid": float(warn_resid)},
                "bullet_coverages": [],
                "note_ja": "タイトルとボディ項目（1件以上）の両方を指定してください。",
            }

        # Mean-centered vectors (Glossary ON for semantic coverage)
        vecs_on = self._encode_matrix([title_clean] + clean_items, glossary, use_glossary)
        centered = vecs_on - self.global_mean.astype(np.float64)
        c_norms = np.linalg.norm(centered, axis=1, keepdims=True)
        centered = centered / np.where(c_norms > 1e-12, c_norms, 1.0)
        v_t = centered[0]
        B = centered[1:]

        # Rank-safe orthonormal basis of body span via SVD (prevents duplicate-bullet QR noise)
        _, s_vals, vt_mat = np.linalg.svd(B, full_matrices=False)
        keep = s_vals > 1e-9
        if np.any(keep):
            Q = vt_mat[keep].T  # (d, r) with orthonormal columns
            proj = Q @ (Q.T @ v_t)
        else:
            proj = np.zeros_like(v_t)
        resid_vec = v_t - proj
        proj_norm = float(np.linalg.norm(proj))
        raw_resid = float(np.linalg.norm(resid_vec))
        subspace_resid = float(min(1.0, max(0.0, raw_resid)))
        pythagoras_err = float(abs((proj_norm * proj_norm + raw_resid * raw_resid) - 1.0))

        # Glossary OFF abstraction gap (median(body AU) - title AU; high positive -> label-like title)
        off_vecs = self.embedder.encode_many([title_clean] + clean_items)
        t_au = float(np.dot(off_vecs[0], self.axis)) / self.anchor_unit
        b_aus = [float(np.dot(v, self.axis)) / self.anchor_unit for v in off_vecs[1:]]
        au_gap = float(np.median(b_aus)) - t_au

        bullet_coverages = [
            {
                "index": i,
                "text": clean_items[i],
                "sim_centered": round(float(np.dot(v_t, B[i])), 4),
            }
            for i in range(len(clean_items))
        ]
        bullet_coverages.sort(key=lambda x: x["sim_centered"])

        rev_th = float(review_resid)
        wrn_th = float(warn_resid)
        if subspace_resid >= wrn_th:
            status = "WARN"
            note_ja = (
                f"タイトルがボディの内容から大きく離れています（未説明成分 {subspace_resid:.2f} >= {wrn_th:.2f}）。"
                "ラベル止め・言い過ぎ・別話題の混入がないか確認してください。"
            )
        elif subspace_resid >= rev_th:
            status = "REVIEW"
            note_ja = (
                f"タイトルとボディの間に行間があります（未説明成分 {subspace_resid:.2f} >= {rev_th:.2f}）。"
                "ボディから飛躍していないか、論理チェック（solve_argument）と併用して確認するのがおすすめです。"
            )
        else:
            status = "OK"
            note_ja = (
                f"タイトルとボディの噛み合わせは良好です（未説明成分 {subspace_resid:.2f}）。"
                "微妙な因果の飛躍は 2 階 solve_argument で補完確認してください。"
            )

        return {
            "status": status,
            "model": self.embedder.model_name,
            "title": title_clean,
            "body_count": len(clean_items),
            "subspace_resid": round(subspace_resid, 4),
            "proj_norm": round(proj_norm, 4),
            "pythagoras_err": float(f"{pythagoras_err:.2e}"),
            "au_gap_au": round(au_gap, 3),
            "thresholds": {"review_resid": rev_th, "warn_resid": wrn_th},
            "bullet_coverages": bullet_coverages,
            "note_ja": note_ja,
        }


# ===========================================================================
# Layer 1 Visual Map HTML Template
# ===========================================================================
MAP_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8" />
<title>Slide Logic Linter Map (Layer 1)</title>
<style>
  body { margin:0; padding:24px; background:#0d1017; color:#e7ebf5; font-family:-apple-system,BlinkMacSystemFont,"Hiragino Sans",sans-serif; }
  .wrap { max-width:980px; margin:0 auto; }
  .card { background:#151923; border:1px solid #283044; border-radius:12px; padding:16px; margin-bottom:14px; }
  h1 { margin:0 0 6px 0; font-size:18px; }
  .sub { font-size:12px; color:#8f99b2; }
  .warn { background:rgba(255,159,67,0.12); border-left:3px solid #ff9f43; padding:8px 12px; border-radius:0 8px 8px 0; margin-top:8px; font-size:12.5px; }
  .ok { background:rgba(46,204,113,0.12); border-left:3px solid #2ecc71; padding:8px 12px; border-radius:0 8px 8px 0; margin-top:8px; font-size:12.5px; color:#9bf2be; }
  svg { width:100%; height:auto; display:block; }
</style>
</head>
<body>
<div class="wrap">
  <div class="card">
    <h1 id="title"></h1>
    <div class="sub" id="meta"></div>
    <div id="warns"></div>
  </div>
  <div class="card"><div id="map"></div></div>
</div>
<script>
const D = __DATA_JSON__;
const COLORS = ["#6aa6ff","#55efc4","#ffd166","#d2b4ff","#ff8e8e","#74b9ff","#a29bfe","#fdcb6e"];
document.getElementById("title").textContent = `親テーマ: ${D.parent} [${D.status}]`;
document.getElementById("meta").textContent = `Model: ${D.model} | OFF幅: ${D.spread_off_au.toFixed(2)} AU | 中央値: ${D.depth_median_au.toFixed(2)} AU`;
document.getElementById("warns").innerHTML = D.warnings.length
  ? D.warnings.map(w => `<div class="warn"><strong>[${w.code}]</strong> ${w.message}</div>`).join("")
  : `<div class="ok">Logic Linter PASS — 階層の段差・包含の混在ともに許容範囲内です。</div>`;
function resolveY(arr, gap, minY, maxY) {
  if (arr.length <= 1) return;
  arr.sort((a,b) => a.ly - b.ly);
  for (let p=0; p<6; p++) {
    for (let i=1; i<arr.length; i++) {
      const ov = (arr[i-1].ly + gap) - arr[i].ly;
      if (ov > 0) { arr[i-1].ly -= ov*0.45; arr[i].ly += ov*0.55; }
    }
    arr.forEach(o => { o.ly = Math.max(minY, Math.min(maxY, o.ly)); });
    for (let i=arr.length-2; i>=0; i--) {
      if (arr[i+1].ly - arr[i].ly < gap) arr[i].ly = Math.max(minY, arr[i+1].ly - gap);
    }
  }
}
const W=660, H=430, cx=W/2, cy=H/2, R=138, medR=0.52*R;
const bandHalf = (D.thresholds.depth_dev_au / 0.55) * 0.34 * R;
let svg = `<defs><marker id="ar" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 1 L10 5 L0 9 z" fill="#ff6b6b"/></marker></defs>`;
[0.25,0.5,0.75,1.0].forEach(f => { svg += `<circle cx="${cx}" cy="${cy}" r="${(R*f).toFixed(1)}" fill="none" stroke="#252c3d"/>`; });
svg += `<circle cx="${cx}" cy="${cy}" r="${medR.toFixed(1)}" fill="none" stroke="#2ecc71" stroke-opacity="0.12" stroke-width="${(bandHalf*2).toFixed(1)}"/>`;
svg += `<circle cx="${cx}" cy="${cy}" r="${medR.toFixed(1)}" fill="none" stroke="#2ecc71" stroke-opacity="0.5" stroke-dasharray="4 4"/>`;
(D.pair_candidates || []).forEach(e => {
  const a = D.nodes[e.child_index], b = D.nodes[e.parent_index];
  const x1=cx+a.x*R, y1=cy+a.y*R, x2=cx+b.x*R, y2=cy+b.y*R;
  const dx=x2-x1, dy=y2-y1, len=Math.hypot(dx,dy)||1, ux=dx/len, uy=dy/len;
  if (e.kind === "directed_containment")
    svg += `<line x1="${(x1+ux*12).toFixed(1)}" y1="${(y1+uy*12).toFixed(1)}" x2="${(x2-ux*14).toFixed(1)}" y2="${(y2-uy*14).toFixed(1)}" stroke="#ff6b6b" stroke-width="2.5" marker-end="url(#ar)"/>`;
  else
    svg += `<line x1="${(x1+ux*12).toFixed(1)}" y1="${(y1+uy*12).toFixed(1)}" x2="${(x2-ux*12).toFixed(1)}" y2="${(y2-uy*12).toFixed(1)}" stroke="#c59bff" stroke-width="2.5" stroke-dasharray="6 4"/>`;
});
const objs = D.nodes.map((n,i) => {
  const x=cx+n.x*R, y=cy+n.y*R, isRight = n.x >= 0;
  return { n, i, x, y, lx: isRight ? Math.max(x+14, cx+125) : Math.min(x-14, cx-125), ly: y, isRight };
});
resolveY(objs.filter(o=>o.isRight), 34, 28, H-24);
resolveY(objs.filter(o=>!o.isRight), 34, 28, H-24);
objs.forEach(o => {
  const col = o.n.status !== "ok" ? "#ff9f43" : COLORS[o.i % COLORS.length];
  svg += `<line x1="${cx}" y1="${cy}" x2="${o.x.toFixed(1)}" y2="${o.y.toFixed(1)}" stroke="${col}" stroke-opacity="0.32" stroke-width="1.4"/>`;
  svg += `<line x1="${o.x.toFixed(1)}" y1="${o.y.toFixed(1)}" x2="${(o.lx+(o.isRight?-4:4)).toFixed(1)}" y2="${o.ly.toFixed(1)}" stroke="${col}" stroke-opacity="0.45" stroke-dasharray="2 2"/>`;
  svg += `<circle cx="${o.x.toFixed(1)}" cy="${o.y.toFixed(1)}" r="7" fill="${col}" stroke="#0d1017" stroke-width="2"/>`;
  svg += `<text x="${o.lx.toFixed(1)}" y="${(o.ly-2).toFixed(1)}" text-anchor="${o.isRight?'start':'end'}" fill="#e7ebf5" font-size="11.5" font-weight="600">${o.i+1}. ${o.n.text}</text>`;
  svg += `<text x="${o.lx.toFixed(1)}" y="${(o.ly+11).toFixed(1)}" text-anchor="${o.isRight?'start':'end'}" fill="#8f99b2" font-size="9.5">${o.n.depth_off_au>=0?'+':''}${o.n.depth_off_au.toFixed(2)} AU (Δ${o.n.dev_med_au>=0?'+':''}${o.n.dev_med_au.toFixed(2)})</text>`;
});
svg += `<circle cx="${cx}" cy="${cy}" r="10" fill="#fff" stroke="#6aa6ff" stroke-width="2.5"/>`;
svg += `<text x="${cx}" y="${cy+24}" text-anchor="middle" fill="#fff" font-size="11.5" font-weight="700">親: ${D.parent}</text>`;
document.getElementById("map").innerHTML = `<svg viewBox="0 0 ${W} ${H}">${svg}</svg>`;
</script>
</body>
</html>
"""
