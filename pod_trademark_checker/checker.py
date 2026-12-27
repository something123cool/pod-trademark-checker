#!/usr/bin/env python3
"""免费商标复查小工具（原型，本地运行，零依赖）。

输入设计文案/关键词（如 T 恤标语），当场给出：风险等级 + 命中商标 + 类别 + 建议。

数据源（均为公开、免注册、免 key）：
  1. USPTO 商标搜索站 tmsearch.uspto.gov 的公开后端（其网页端所用的
     Elasticsearch 风格 JSON 接口）。注意：USPTO 没有官方公开的「按名称搜索」
     API——TSDR / Open Data Portal 都需要注册账号 + API key；tmsearch 后端
     未公开文档化，可能随时变更或被 WAF 拦截，失败时自动降级为仅本地词库。
  2. 本地知名品牌词库 brands.json（人工整理，覆盖 POD 高频踩雷品牌/形象/标语）。

本工具只做初步筛查（knockout search），不能替代律师意见，也不保证不侵权。
"""
import argparse
import difflib
import html
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request

def _resource_dir():
    # PyInstaller onefile: bundled data lands in sys._MEIPASS (see release workflow --add-data)
    base = getattr(sys, "_MEIPASS", None)
    if base and os.path.exists(os.path.join(base, "brands.json")):
        return base
    return os.path.dirname(os.path.abspath(__file__))


HERE = _resource_dir()
TMSEARCH_URL = "https://tmsearch.uspto.gov/prod-stage-v1-0-0/tmsearch"
import tempfile
CACHE_FILE = os.path.join(tempfile.gettempdir(), "pod-trademark-checker-cache.json")
CACHE_TTL = 7 * 24 * 3600  # 查询缓存 7 天，减少对公开接口的请求

# POD 常见商品 -> 尼斯类别（默认按服装 25 类评估，另把近邻类视为相关）
PRODUCT_CLASSES = {
    "tshirt": [25], "hoodie": [25], "hat": [25], "服装": [25], "T恤": [25],
    "mug": [21], "杯子": [21], "马克杯": [21],
    "sticker": [16], "贴纸": [16], "poster": [16], "海报": [16],
    "tote": [18], "帆布包": [18], "phone case": [9], "手机壳": [9],
}
# 与目标类常被审查员/平台一并考虑的近邻类（简化版，非官方 coordinated class 全表）
NEIGHBOR_CLASSES = {25: {18, 24, 35}, 21: {16, 25, 35}, 16: {18, 21, 25, 35},
                    18: {16, 25, 35}, 9: {16, 25, 35}}

STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with",
    "my", "your", "you", "me", "i", "is", "are", "be", "it", "this", "that",
    "love", "life", "day", "best", "ever", "funny", "cute", "vintage",
    "retro", "mom", "dad", "girl", "boy", "man", "woman", "world", "happy",
    "good", "great", "little", "big", "new", "one", "all", "just", "do",
    "like", "get", "got", "make", "made", "keep", "stay", "way", "time",
}

# 通用/描述性词：即使有人单独注册，出现在标语句子中通常不构成高风险，
# 只作提示、不直接判高（整句与已注册标语完全相同则另论）。
COMMON_WORDS = STOPWORDS | {
    "then", "first", "coffee", "princess", "birthday", "queen", "king",
    "mama", "papa", "grandma", "grandpa", "teacher", "nurse", "dog", "cat",
    "beach", "summer", "winter", "christmas", "halloween", "funny", "crazy",
    "blessed", "grateful", "strong", "beautiful", "wild", "free", "sweet",
    "little", "sister", "brother", "family", "home", "heart", "soul",
    "less", "more", "plant", "plants", "garden", "vibes", "mode", "club",
    "team", "crew", "life", "love", "happy", "smile", "dream", "dreams",
}


def normalize(s):
    """小写、去重音、去标点，压缩空白。"""
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.lower().replace("'", "")
    s = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def compact(s):
    return normalize(s).replace(" ", "")


def load_brands():
    with open(os.path.join(HERE, "brands.json"), encoding="utf-8") as f:
        return json.load(f)["brands"]


def lexicon_hits(text, brands):
    """本地词库匹配：整词/短语包含、去空格包含、近似拼写。"""
    norm = " " + normalize(text) + " "
    comp = compact(text)
    tokens = [t for t in normalize(text).split() if len(t) >= 3]
    hits = []
    for b in brands:
        mark_norm = normalize(b["mark"])
        kind = None
        if f" {mark_norm} " in norm:
            kind = "exact"
        elif len(compact(b["mark"])) >= 4 and compact(b["mark"]) in comp:
            kind = "contained"  # 如 nikefan / justdoit 连写
        else:
            for t in tokens:
                if len(t) >= 4 and difflib.SequenceMatcher(
                        None, t, compact(b["mark"])).ratio() >= 0.86:
                    kind = "similar"  # 如 nikee / disny 一类擦边拼写
                    break
        if kind:
            hits.append({**b, "match": kind, "source": "built-in list"})
    return hits


# ---------- USPTO tmsearch（公开后端，免 key，非官方文档化接口） ----------

def _cache():
    try:
        with open(CACHE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def tmsearch(term, size=15):
    """按词查 USPTO 联邦商标（仅 live）。返回 (records, error)。"""
    cache = _cache()
    key = term.lower()
    if key in cache and time.time() - cache[key]["ts"] < CACHE_TTL:
        return cache[key]["records"], None
    body = {
        "query": {"bool": {
            "must": [{"match": {"wordmark": term}}],
            "filter": [{"term": {"alive": True}}],
        }},
        "from": 0, "size": size, "track_total_hits": True,
    }
    req = urllib.request.Request(
        TMSEARCH_URL, data=json.dumps(body).encode(), method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Origin": "https://tmsearch.uspto.gov",
            "Referer": "https://tmsearch.uspto.gov/",
            # 该后端为网页端服务，陌生 UA 易被 WAF 拖慢，故用浏览器式 UA；
            # 本地低频使用 + 7 天缓存，避免给公开接口造成负担。
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
        })
    data, last_err = None, None
    for _ in range(2):  # 超时重试一次
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                data = json.loads(r.read().decode())
            break
        except Exception as e:  # 网络/WAF/接口变更都降级，不让工具崩
            last_err = e
    if data is None:
        return None, f"{type(last_err).__name__}: {last_err}"
    records = []
    for hit in data.get("hits", {}).get("hits", []):
        src = hit.get("source") or {}
        classes = []
        for c in src.get("internationalClass") or []:
            m = re.search(r"(\d+)", str(c))
            if m:
                classes.append(int(m.group(1)))
        owner = src.get("ownerName") or []
        records.append({
            "mark": src.get("wordmark") or "",
            "owner": (owner[0] if owner else "").split(" (")[0],
            "classes": sorted(set(classes)),
            "serial": src.get("id") or hit.get("id") or "",
            "registration": src.get("registrationId") or "",
            "status": src.get("statusDescription") or "",
            "goods": (src.get("goodsAndServices") or [""])[0][:120],
            "source": "USPTO tmsearch",
        })
    cache[key] = {"ts": time.time(), "records": records}
    try:
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False)
    except Exception:
        pass
    return records, None


def query_terms(text, lex_hits):
    """挑要送去 USPTO 查的词：词库命中的品牌词优先，其次较长的非通用词，上限 4 个。"""
    terms = []
    phrase = normalize(text)
    if 2 <= len(phrase.split()) <= 5:
        terms.append(phrase)  # 整句查一次，抓已注册的整句标语
    for h in lex_hits:
        t = normalize(h["mark"])
        if t and t not in terms:
            terms.append(t)
    words = [w for w in normalize(text).split()
             if len(w) >= 3 and w not in STOPWORDS]
    for w in sorted(set(words), key=len, reverse=True):
        if w not in terms:
            terms.append(w)
    return terms[:4]


def score_uspto(records, terms, target_classes):
    """把 USPTO 记录按与输入词的接近程度 + 类别相关性分级。"""
    neighbors = set()
    for c in target_classes:
        neighbors |= NEIGHBOR_CLASSES.get(c, set())
    scored = []
    for r in records:
        mark_n = normalize(r["mark"])
        if not mark_n:
            continue
        best, best_term = None, None
        for t in terms:
            if mark_n == t:
                best, best_term = "exact", t
                break
            if " " in t:
                continue  # 整句只认精确命中，不做包含/近似
            if t in mark_n.split() or (len(t) >= 4 and t in compact(r["mark"])):
                if best is None:
                    best, best_term = "contained", t
            elif difflib.SequenceMatcher(None, t, compact(r["mark"])).ratio() >= 0.86:
                if best is None:
                    best, best_term = "similar", t
        if not best:
            continue
        cls = set(r["classes"])
        if cls & set(target_classes):
            relevance = "same-class"
        elif cls & neighbors:
            relevance = "neighbor-class"
        else:
            relevance = "other-class"
        scored.append({**r, "match": best, "matched_term": best_term,
                       "relevance": relevance})
    rank = {"exact": 0, "contained": 1, "similar": 2}
    rel = {"same-class": 0, "neighbor-class": 1, "other-class": 2}
    scored.sort(key=lambda x: (x["matched_term"] in COMMON_WORDS,
                               rel[x["relevance"]], rank[x["match"]]))
    return scored


LEVELS = ["No obvious hit", "Low", "Medium", "High"]


def assess(text, target_classes, online=True):
    brands = load_brands()
    lex = lexicon_hits(text, brands)
    terms = query_terms(text, lex)
    uspto, errors = [], []
    if online:
        seen = set()
        for t in terms:
            records, err = tmsearch(t)
            if err:
                errors.append(f"lookup for {t!r} failed ({err})")
                continue
            for r in records:
                if r["serial"] not in seen:
                    seen.add(r["serial"])
                    uspto.append(r)
        uspto = score_uspto(uspto, terms, target_classes)

    level = 0
    reasons = []
    for h in lex:
        if h.get("common_word") and h["match"] != "contained":
            level = max(level, 2)
            reasons.append(f"Common-word brand hit: {h['mark']} ({h['owner']}). "
                           "High risk if your design context points at that brand; plain literal use needs human judgment.")
        elif h["match"] == "similar":
            level = max(level, 2)
            reasons.append(f"Spelling is very close to well-known brand {h['mark']} ({h['owner']}). "
                           "Look-alike spelling usually does not avoid confusion risk.")
        else:
            level = 3
            reasons.append(f"Well-known brand hit: {h['mark']} ({h['owner']}). "
                           "Famous marks are protected across classes; POD platforms usually take the listing down.")
    seen_reason, extra = set(), 0
    for r in uspto:
        common = r["matched_term"] in COMMON_WORDS
        if r["match"] == "exact" and r["relevance"] == "same-class" and not common:
            level, msg = 3, (f"USPTO has a live mark with the same name in your product class: "
                             f"{r['mark']} ({r['owner']}, classes {r['classes']})")
        elif r["match"] == "exact" and r["relevance"] == "same-class" and common:
            level = max(level, 1)
            msg = (f"Common word {r['mark']} is registered on its own in your class ({r['owner']}). "
                   "Using it inside a slogan is usually lower risk, but do not make it the main visual or brand name.")
        elif (r["match"] in ("exact", "contained", "similar")
              and r["relevance"] != "other-class" and not common):
            level = max(level, 2)
            msg = (f"USPTO live mark {r['mark']} ({r['owner']}, classes {r['classes']}) "
                   f"overlaps your word {r['matched_term']!r} in a related class")
        elif r["match"] == "exact" and not common:
            level = max(level, 1)
            msg = (f"USPTO has a live mark {r['mark']} in other classes ({r['owner']}, "
                   f"classes {r['classes']}); cross-class use still needs care")
        else:
            continue
        key = (normalize(r["mark"]), r["relevance"])
        if key in seen_reason or len([x for x in reasons if x.startswith("USPTO")]) >= 4:
            extra += 1
            continue
        seen_reason.add(key)
        reasons.append(msg)
    if extra:
        reasons.append(f"Plus {extra} more related live USPTO records (see hits below)")
    if not reasons:
        reasons.append("No obvious conflict found in the built-in list or USPTO federal records "
                       "for the queried terms. That does not guarantee it is safe to sell (see limits).")

    advice = {
        3: "Do not list it. Remove/replace the flagged words and imagery, then re-check; use only with a license.",
        2: "Caution: reword to avoid the flagged terms, or manually verify the hit mark's goods and your context. "
           "For high-volume or long-term designs, ask a trademark attorney.",
        1: "Lower risk, not zero: keep this check on record and watch for platform complaints. "
           "If the word is the core selling point, do a deeper manual search.",
        0: "No obvious hit this time; you can move to the next step. Still re-check the full slogan manually at "
           "tmsearch.uspto.gov before listing, and avoid celebrity / movie / lyrics content this tool does not cover.",
    }[level]

    return {
        "input": text,
        "target_classes": target_classes,
        "risk_level": LEVELS[level],
        "reasons": reasons,
        "advice": advice,
        "lexicon_hits": lex,
        "uspto_hits": uspto[:10],
        "queried_terms": terms if online else [],
        "online_errors": errors,
        "disclaimer": "Preliminary screening only. Not legal advice; no guarantee of non-infringement.",
    }


def render_text(r):
    lines = [f"Phrase: {r['input']}",
             f"Nice classes assessed: {r['target_classes']}",
             f"Risk level: {r['risk_level']}", "", "Why:"]
    lines += [f"  - {x}" for x in r["reasons"]]
    if r["lexicon_hits"]:
        lines += ["", "Built-in brand list hits:"]
        for h in r["lexicon_hits"]:
            lines.append(f"  - {h['mark']}｜{h['owner']} | classes {h['classes']} | "
                         f"{h['category']} | match {h['match']}")
    if r["uspto_hits"]:
        lines += ["", f"USPTO live mark hits (queried: {', '.join(r['queried_terms'])}; "
                      f"showing first {len(r['uspto_hits'])}):"]
        for h in r["uspto_hits"]:
            reg = f"Reg. {h['registration']}" if h["registration"] else "pending/unregistered"
            lines.append(f"  - {h['mark']}｜{h['owner']} | classes {h['classes']} | "
                         f"Serial {h['serial']} | {reg} | match {h['match']}/{h['relevance']}")
            if h["goods"]:
                lines.append(f"      Goods: {h['goods']}")
    if r["online_errors"]:
        lines += ["", "Online lookup problems (fell back to built-in list only; results incomplete):"]
        lines += [f"  - {e}" for e in r["online_errors"]]
    lines += ["", f"Advice: {r['advice']}", f"Note: {r['disclaimer']}"]
    return "\n".join(lines)


# ---------- Local web UI (optional, stdlib http.server) ----------

_PRODUCTS = [
    ("tshirt", "T-shirt / apparel (class 25)"),
    ("mug", "Mug (class 21)"),
    ("sticker", "Sticker / poster (class 16)"),
    ("tote", "Tote bag (class 18)"),
    ("phone case", "Phone case (class 9)"),
]

_EXAMPLES = [
    "Just Do It Like Nike",
    "Disney Princess Birthday Girl",
    "Coffee And Plants Make Me Happy",
]

_CSS = """
:root{--ink:#0f172a;--muted:#64748b;--line:#e2e8f0;--brand:#4f46e5;--brand-d:#4338ca;
--bg:#f8fafc;--card:#fff;--red:#dc2626;--red-bg:#fef2f2;--amber:#b45309;--amber-bg:#fffbeb;
--green:#15803d;--green-bg:#f0fdf4;--blue-bg:#eef2ff}
*{box-sizing:border-box}body{margin:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,
"Helvetica Neue",Arial,sans-serif;color:var(--ink);background:var(--bg);line-height:1.55}
a{color:var(--brand);text-decoration:none}a:hover{text-decoration:underline}
header{position:sticky;top:0;background:rgba(255,255,255,.92);backdrop-filter:blur(8px);
border-bottom:1px solid var(--line);z-index:10}
.nav{max-width:1020px;margin:0 auto;padding:14px 20px;display:flex;align-items:center;gap:12px}
.logo{width:34px;height:34px;border-radius:9px;background:linear-gradient(135deg,#6366f1,#4338ca);
display:flex;align-items:center;justify-content:center;color:#fff;flex:none}
.brand{font-weight:700;font-size:17px;letter-spacing:-.01em;white-space:nowrap}
.brand small{display:block;font-weight:500;font-size:12px;color:var(--muted)}
.nav nav{margin-left:auto;display:flex;gap:22px;font-size:14px;font-weight:500}
.nav nav a{color:#334155;white-space:nowrap}
main{max-width:1020px;margin:0 auto;padding:0 20px 64px}
.hero{text-align:center;padding:56px 0 34px}
.pill{display:inline-block;background:var(--blue-bg);color:var(--brand-d);font-size:13px;
font-weight:600;padding:5px 14px;border-radius:999px;margin-bottom:18px}
h1{font-size:44px;line-height:1.12;letter-spacing:-.025em;margin:0 0 16px}
h1 .accent{color:var(--brand)}
.hero p{font-size:18px;color:var(--muted);max-width:640px;margin:0 auto 20px}
.trust{display:flex;gap:10px;justify-content:center;flex-wrap:wrap;font-size:13.5px;color:#475569}
.trust span{background:#fff;border:1px solid var(--line);border-radius:999px;padding:5px 13px}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;
box-shadow:0 10px 30px rgba(15,23,42,.06);padding:28px}
.card h2{margin:0 0 4px;font-size:20px;letter-spacing:-.01em}
.card .sub{color:var(--muted);font-size:14.5px;margin:0 0 20px}
form.check{display:flex;gap:10px;flex-wrap:wrap;align-items:flex-end}
.field{flex:1 1 340px}label{display:block;font-size:13px;font-weight:600;color:#334155;margin-bottom:6px}
input[type=text],select{width:100%;height:48px;padding:0 15px;line-height:48px;font-size:16px;border:1.5px solid #cbd5e1;
border-radius:10px;background:#fff;color:var(--ink);outline:none}
input[type=text]:focus,select:focus{border-color:var(--brand);box-shadow:0 0 0 3px rgba(79,70,229,.15)}
.sel{flex:0 1 230px}
button.go{background:var(--brand);color:#fff;border:0;border-radius:10px;height:48px;
padding:0 34px;line-height:48px;font-size:16px;font-weight:600;cursor:pointer}
button.go:hover{background:var(--brand-d)}
.examples{margin-top:16px;font-size:13.5px;color:var(--muted);display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.chip{border:1px solid var(--line);background:#f8fafc;border-radius:999px;padding:5px 13px;
font-size:13.5px;color:#334155}
.chip:hover{border-color:var(--brand);color:var(--brand-d);text-decoration:none}
.result{margin-top:26px}
.result-head{display:flex;align-items:center;gap:14px;flex-wrap:wrap;margin-bottom:6px}
.badge{font-size:14px;font-weight:700;padding:6px 16px;border-radius:999px;letter-spacing:.01em}
.badge.high{background:var(--red-bg);color:var(--red);border:1px solid #fecaca}
.badge.medium{background:var(--amber-bg);color:var(--amber);border:1px solid #fde68a}
.badge.low{background:#fefce8;color:#a16207;border:1px solid #fde68a}
.badge.none{background:var(--green-bg);color:var(--green);border:1px solid #bbf7d0}
.phrase{font-size:21px;font-weight:650;letter-spacing:-.01em}
.phrase mark{background:#fee2e2;color:#991b1b;border-radius:4px;padding:0 3px}
.meta{color:var(--muted);font-size:13.5px;margin-bottom:18px}
h3.sec{font-size:15px;margin:24px 0 10px;letter-spacing:-.005em}
ul.why{margin:0;padding-left:20px}ul.why li{margin:6px 0}
.advice{border-radius:12px;padding:16px 18px;margin-top:20px;font-size:15.5px}
.advice.high{background:var(--red-bg);border:1px solid #fecaca}
.advice.medium,.advice.low{background:var(--amber-bg);border:1px solid #fde68a}
.advice.none{background:var(--green-bg);border:1px solid #bbf7d0}
.advice b{display:block;margin-bottom:2px}
.hits{display:flex;flex-wrap:wrap;gap:12px}.hit{flex:1 1 280px}
.hit{border:1px solid var(--line);border-radius:12px;padding:14px 16px;background:#fcfcfd}
.hit .mark{font-weight:700;font-size:16px}
.hit .owner{color:#475569;font-size:14px}
.tags{margin-top:9px;display:flex;gap:6px;flex-wrap:wrap}
.tag{font-size:12px;font-weight:600;background:#f1f5f9;color:#475569;border-radius:6px;padding:2px 8px}
.tag.hot{background:#fee2e2;color:#991b1b}
.hit .goods{color:var(--muted);font-size:13px;margin-top:8px}
.warn{background:var(--amber-bg);border:1px solid #fde68a;border-radius:12px;padding:13px 16px;
margin-top:18px;font-size:14px;color:#92400e}
.steps{display:flex;flex-wrap:wrap;gap:16px;margin-top:44px}.step{flex:1 1 240px}
.step{background:#fff;border:1px solid var(--line);border-radius:16px;padding:22px}
.step .n{width:30px;height:30px;border-radius:50%;background:var(--blue-bg);color:var(--brand-d);
font-weight:700;display:flex;align-items:center;justify-content:center;margin-bottom:12px}
.step h3{margin:0 0 6px;font-size:16px}.step p{margin:0;color:var(--muted);font-size:14.5px}
.limits{margin-top:20px;background:#fff;border:1px solid var(--line);border-radius:16px;padding:24px 28px}
.limits h3{margin:0 0 8px;font-size:16px}.limits p{color:var(--muted);font-size:14.5px;margin:0}
footer{border-top:1px solid var(--line);padding:26px 20px 40px;text-align:center;
color:var(--muted);font-size:13.5px}
@media(max-width:640px){h1{font-size:32px}.hero{padding:38px 0 26px}.card{padding:20px}
button.go{width:100%}.nav nav{display:none}}
"""

_LOGO_SVG = ('<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
             'stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">'
             '<path d="M12 3l7 3v5c0 4.6-3 8.4-7 10-4-1.6-7-5.4-7-10V6z"/>'
             '<path d="M9 12l2 2 4-4.5"/></svg>')

_LEVEL_CLASS = {"High": "high", "Medium": "medium", "Low": "low", "No obvious hit": "none"}


def _highlight(phrase, marks):
    """Escape the phrase, then wrap matched brand names in <mark>."""
    out = html.escape(phrase)
    for m in sorted({x for x in marks if x}, key=len, reverse=True):
        pat = re.compile(r"(?i)(?<![\w])(" + re.escape(html.escape(m)) + r")(?![\w])")
        out = pat.sub(r"<mark>\1</mark>", out)
    return out


def _result_html(r):
    cls = _LEVEL_CLASS.get(r["risk_level"], "none")
    marks = [h["mark"] for h in r["lexicon_hits"]]
    parts = ['<section class="card result" id="result">',
             '<div class="result-head">',
             f'<span class="badge {cls}">Risk level: {html.escape(r["risk_level"])}</span>',
             f'<span class="phrase">&ldquo;{_highlight(r["input"], marks)}&rdquo;</span></div>',
             f'<div class="meta">Assessed for Nice class(es) '
             f'{", ".join(str(c) for c in r["target_classes"])}'
             + (f' &middot; USPTO queried: {html.escape(", ".join(r["queried_terms"]))}'
                if r["queried_terms"] else "") + "</div>",
             '<h3 class="sec">Why</h3><ul class="why">']
    parts += [f"<li>{html.escape(x)}</li>" for x in r["reasons"]]
    parts.append("</ul>")
    parts.append(f'<div class="advice {cls}"><b>What to do next</b>'
                 f'{html.escape(r["advice"])}</div>')
    if r["lexicon_hits"]:
        parts.append('<h3 class="sec">Well-known brand hits (built-in list)</h3><div class="hits">')
        for h in r["lexicon_hits"]:
            parts.append(
                f'<div class="hit"><div class="mark">{html.escape(h["mark"])}</div>'
                f'<div class="owner">{html.escape(h["owner"])}</div><div class="tags">'
                f'<span class="tag hot">{html.escape(h["match"])} match</span>'
                f'<span class="tag">{html.escape(str(h["category"]))}</span>'
                f'<span class="tag">classes {html.escape(str(h["classes"]))}</span>'
                "</div></div>")
        parts.append("</div>")
    if r["uspto_hits"]:
        parts.append('<h3 class="sec">Live USPTO trademark records</h3><div class="hits">')
        for h in r["uspto_hits"]:
            reg = f'Reg. {h["registration"]}' if h["registration"] else "pending / unregistered"
            goods = (f'<div class="goods">{html.escape(h["goods"])}</div>'
                     if h["goods"] else "")
            parts.append(
                f'<div class="hit"><div class="mark">{html.escape(h["mark"])}</div>'
                f'<div class="owner">{html.escape(h["owner"])}</div><div class="tags">'
                f'<span class="tag hot">{html.escape(h["match"])} / {html.escape(h["relevance"])}</span>'
                f'<span class="tag">classes {html.escape(str(h["classes"]))}</span>'
                f'<span class="tag">Serial {html.escape(str(h["serial"]))}</span>'
                f'<span class="tag">{html.escape(reg)}</span></div>{goods}</div>')
        parts.append("</div>")
    if r["online_errors"]:
        parts.append('<div class="warn"><b>Online lookup incomplete.</b> '
                     "USPTO could not be reached for some terms, so this result only "
                     "reflects the built-in brand list. Try again in a few minutes.</div>")
    parts.append("</section>")
    return "".join(parts)


def render_page(q="", product="tshirt", result=None, error=""):
    """Full HTML page. result is an assess() dict or None."""
    options = "".join(
        f'<option value="{html.escape(v)}"{" selected" if v == product else ""}>'
        f"{html.escape(label)}</option>" for v, label in _PRODUCTS)
    from urllib.parse import quote_plus
    chips = "".join(
        f'<a class="chip" href="?q={quote_plus(e)}&amp;product=tshirt">{html.escape(e)}</a>'
        for e in _EXAMPLES)
    body_result = ""
    if error:
        body_result = f'<div class="warn" style="margin-top:26px">{html.escape(error)}</div>'
    elif result is not None:
        body_result = _result_html(result)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>POD Trademark Checker — check your slogan before Etsy does</title>
<meta name="description" content="Free pre-listing trademark screening for print-on-demand sellers: risk level, matching live US trademarks, and what to do next.">
<style>{_CSS}</style></head><body>
<header><div class="nav">
<div class="logo">{_LOGO_SVG}</div>
<div class="brand">POD Trademark Checker<small>Free pre-listing screening</small></div>
<nav><a href="#checker">Checker</a><a href="#how">How it works</a><a href="#limits">Limits</a>
<a href="https://github.com/something123cool/pod-trademark-checker">GitHub</a></nav>
</div></header>
<main>
<section class="hero">
<span class="pill">For Etsy &middot; Printify &middot; Amazon Merch sellers</span>
<h1>Check your slogan<br>before <span class="accent">Etsy</span> does.</h1>
<p>Type the phrase on your design, title or tags. Get a risk level, the matching
live US trademarks, and plain-language advice — before a takedown or a closed shop.</p>
<div class="trust"><span>Live USPTO records</span><span>Built-in famous-brand list</span>
<span>No sign-up</span><span>Open source</span></div>
</section>
<section class="card" id="checker">
<h2>Trademark check</h2>
<p class="sub">Works best on the exact words buyers will see: design text, listing title and tags.</p>
<form class="check" method="get">
<div class="field"><label for="q">Design phrase / title / keywords</label>
<input type="text" id="q" name="q" value="{html.escape(q)}" maxlength="200"
placeholder="e.g. Just Do It Like Nike" autofocus></div>
<div class="sel"><label for="product">Product</label>
<select id="product" name="product">{options}</select></div>
<button class="go" type="submit">Check</button>
</form>
<div class="examples">Try an example: {chips}</div>
</section>
{body_result}
<section class="steps" id="how">
<div class="step"><div class="n">1</div><h3>Enter your phrase</h3>
<p>The exact slogan, title or tag keywords you plan to sell, plus the product type
so the right trademark class is assessed.</p></div>
<div class="step"><div class="n">2</div><h3>We screen it two ways</h3>
<p>Against a built-in list of famous brands POD sellers most often trip over, and
against live US federal trademark records at the USPTO.</p></div>
<div class="step"><div class="n">3</div><h3>Get a clear verdict</h3>
<p>A risk level, the exact marks that matched and who owns them, and what to do
next — reword, verify manually, or do not list.</p></div>
</section>
<section class="limits" id="limits">
<h3>Honest limits</h3>
<p>This is preliminary knockout screening, not legal advice, and it cannot guarantee
you will not infringe. It covers text marks in US federal records only — images and
logos, common-law (unregistered) marks, celebrity / movie / lyrics rights, and other
countries are not covered. For a design you plan to sell at volume, confirm manually at
<a href="https://tmsearch.uspto.gov/">tmsearch.uspto.gov</a> or ask a trademark attorney.
Data: USPTO tmsearch public backend + built-in well-known-brand list.</p>
</section>
</main>
<footer>POD Trademark Checker &middot; open source (MIT) &middot;
<a href="https://github.com/something123cool/pod-trademark-checker">github.com/something123cool/pod-trademark-checker</a>
<br>Preliminary screening only — not legal advice.</footer>
</body></html>"""


# Backwards-compatible bare template name (older deployment wrappers imported PAGE).
PAGE = render_page()


def serve(port):
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from urllib.parse import urlparse, parse_qs

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            qs = parse_qs(urlparse(self.path).query)
            q = (qs.get("q") or [""])[0][:200]
            product = (qs.get("product") or ["tshirt"])[0]
            result, error = None, ""
            if q:
                try:
                    result = assess(q, PRODUCT_CLASSES.get(product, [25]))
                except Exception as e:
                    error = f"Check failed: {e}"
            body = render_page(q, product, result, error).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    print(f"Open http://127.0.0.1:{port} in your browser (Ctrl+C to stop)")
    HTTPServer(("127.0.0.1", port), H).serve_forever()


def main(argv=None):
    p = argparse.ArgumentParser(description="免费商标复查（本地原型）")
    p.add_argument("text", nargs="*", help="设计文案/关键词")
    p.add_argument("--product", default="tshirt",
                   help="商品类型：tshirt/mug/sticker/tote/'phone case'（默认 tshirt=25类）")
    p.add_argument("--class", dest="classes", default=None,
                   help="直接指定尼斯类别，逗号分隔，如 25,35（覆盖 --product）")
    p.add_argument("--offline", action="store_true", help="只查本地词库，不联网")
    p.add_argument("--json", action="store_true", help="输出 JSON")
    p.add_argument("--serve", type=int, default=0, metavar="PORT",
                   help="启动本地网页，如 --serve 8765")
    args = p.parse_args(argv)
    if args.serve:
        serve(args.serve)
        return 0
    text = " ".join(args.text).strip()
    if not text:
        import threading, webbrowser
        threading.Timer(1.0, lambda: webbrowser.open("http://127.0.0.1:8765")).start()
        serve(8765)
        return 0
    if args.classes:
        target = [int(c) for c in args.classes.split(",") if c.strip().isdigit()]
    else:
        target = PRODUCT_CLASSES.get(args.product, [25])
    r = assess(text, target, online=not args.offline)
    print(json.dumps(r, ensure_ascii=False, indent=2) if args.json else render_text(r))
    return 0


if __name__ == "__main__":
    sys.exit(main())
