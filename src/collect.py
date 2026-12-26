#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""采集“待核实”候选快讯。
来源：Google News RSS（中文为主 + 少量外语 + 工会站点点名）、工劳网 RSS（中文）、
Telegram 公开频道（t.me/s/）。
输出 data/candidates/latest.json；在 GitHub Actions 中运行时，再开一个 Issue 汇总候选。
"""
import hashlib, json, os, re, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "candidates" / "latest.json"
UA = {"User-Agent": "Mozilla/5.0 (compatible; fenglei-archive-collector)"}

# ---- Google News 关键词（中文为主）----
Q_ZH = ["工人 罢工", "工人 讨薪", "员工 罢工", "教师 罢工", "学生 抗议", "学生 游行",
        "抗议 示威", "游行 示威", "环卫 罢工", "外卖 骑手 抗议", "退休 抗议", "工会 罢工"]
Q_FOREIGN = [
    ("en", "en-US", "US", "US:en", "workers strike"),
    ("en", "en-US", "US", "US:en", "student protest"),
    ("es", "es-419", "US", "US:es-419", "huelga trabajadores"),
    ("pt", "pt-BR", "BR", "BR:pt-419", "greve trabalhadores"),
    ("fr", "fr", "FR", "FR:fr", "grève travailleurs"),
]
# 工会站点（用 Google News site: 定向）
Q_UNION = [
    ("en", "en-US", "US", "US:en", "site:ituc-csi.org strike"),
    ("en", "en-US", "US", "US:en", "site:industriall-union.org strike"),
    ("en", "en-US", "US", "US:en", "site:etuc.org protest"),
    ("en", "en-US", "US", "US:en", "site:aflcio.org strike"),
    ("en", "en-US", "US", "US:en", "site:uniglobalunion.org"),
    ("en", "en-US", "US", "US:en", "site:labourstart.org"),
]
# 国内外官媒（Google News site: 定向）
Q_OFFICIAL_ZH = [
    "site:xinhuanet.com 罢工", "site:news.cn 抗议", "site:people.com.cn 罢工",
    "site:cctv.com 抗议", "site:chinanews.com.cn 游行", "site:gmw.cn 抗议",
    "site:youth.cn 罢工", "site:workercn.cn 罢工", "site:chinadaily.com.cn strike",
    "site:globaltimes.cn protest", "site:english.news.cn protest", "site:cgtn.com protest",
]
Q_OFFICIAL_FOREIGN = [
    "site:reuters.com workers strike", "site:apnews.com protest", "site:bbc.com protest",
    "site:en.yna.co.kr strike", "site:tass.com strike", "site:nhk.or.jp protest",
    "site:aa.com.tr protest", "site:efe.com protest", "site:dpa.com strike",
    "site:aljazeera.com protest", "site:france24.com protest", "site:dw.com protest",
    "site:rfi.fr protest", "site:voanews.com protest",
]
# 进步/独立媒体（非官媒，Google News site: 定向）
Q_PROGRESSIVE_ZH = [
    "site:thepaper.cn 罢工", "site:thepaper.cn 抗议", "site:caixin.com 罢工",
    "site:infzm.com 罢工", "site:jiemian.com 罢工", "site:bjnews.com.cn 罢工",
    "site:lifeweek.com.cn 罢工", "site:guancha.cn 抗议", "site:cdsb.com 抗议",
    "site:ctdsb.net 罢工", "site:cqcb.com 抗议", "site:thecover.cn 抗议",
]
Q_PROGRESSIVE_FOREIGN = [
    "site:theguardian.com protest", "site:democracynow.org strike", "site:jacobin.com strike",
    "site:labornotes.org strike", "site:counterpunch.org strike", "site:thenation.com strike",
    "site:wsws.org strike", "site:workers.org protest", "site:peoplesdispatch.org protest",
    "site:globalvoices.org protest", "site:theintercept.com protest",
]

KEYWORD_RE_ZH = re.compile(r"罢工|抗议|游行|示威|集会|罢课|停课|讨薪|欠薪|请愿|维权|抵制|封路|停运")
KEYWORD_RE_EN = re.compile(r"\b(protest\w*|demonstrat\w*|walkout\w*|strik\w*|union\w*|picket\w*|boycott\w*|rally|rallies)\b", re.I)
NOISE_RE = re.compile(r"\b(airstrike|air strike|strikes? on|military|missile|drone|shelling|killed|troops|war|attack|santa|stocks?|market)\b", re.I)

# Telegram 公开频道（t.me/s/）
CHANNELS = [
    ("labourstart", "LabourStart", "en"),
    ("huelga", "Huelga", "es"),
]

def fetch(url, timeout=30):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()

def dt_of(s):
    try:
        d = parsedate_to_datetime(s)
        if d.tzinfo is None: d = d.replace(tzinfo=timezone.utc)
        return d
    except Exception:
        return None

def gnews(query, lang, hl, gl, ceid, tag=None):
    url = "https://news.google.com/rss/search?q=" + urllib.parse.quote(query) + f"&hl={hl}&gl={gl}&ceid={ceid}"
    raw = None
    for attempt in range(3):
        try:
            raw = fetch(url); break
        except Exception as e:
            if "429" in repr(e):
                print("rate limited", query, attempt); time.sleep(8); continue
            print("fetch err", query, repr(e)[:80]); break
    out = []
    if not raw: return out
    try:
        root = ET.fromstring(raw)
    except Exception:
        return out
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        src_el = item.find("source")
        source = (src_el.text or "").strip() if src_el is not None else "Google News"
        if not title or not link: continue
        if tag:
            pat = KEYWORD_RE_ZH if lang == "zh" else KEYWORD_RE_EN
            if not pat.search(title) or NOISE_RE.search(title):
                continue
        rec = {"title": re.sub(r"\s+", " ", title), "link": link, "source": source,
               "published": pub, "lang": lang, "query": query, "src": "google_news", "_dt": dt_of(pub)}
        if tag:
            rec["tag"] = tag
        out.append(rec)
    return out

def strip_tags(h):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h or "")).strip()

def laborinfocn():
    out = []
    try:
        raw = fetch("https://search.laborinfocn2.com/rss.xml", timeout=40)
        root = ET.fromstring(raw)
    except Exception as e:
        print("laborinfocn err", repr(e)[:80]); return out
    ns = "{http://www.w3.org/2005/Atom}"
    for e in root.findall(ns + "entry"):
        title = (e.findtext(ns + "title") or "").strip()
        link_el = e.find(ns + "link")
        link = link_el.get("href") if link_el is not None else ""
        upd = (e.findtext(ns + "updated") or "")[:16].replace("T", " ")
        summary = strip_tags(e.findtext(ns + "summary") or "")
        if not title or not link: continue
        out.append({"title": title, "link": link, "source": "工劳网", "published": upd,
                    "lang": "zh", "query": "工劳网 RSS", "src": "laborinfocn", "_dt": None,
                    "extra": summary[:160]})
    return out

def telegram(channel, name, lang):
    out = []
    try:
        d = fetch("https://t.me/s/" + channel, timeout=30).decode("utf-8", "ignore")
    except Exception as e:
        print("telegram err", channel, repr(e)[:80]); return out
    blocks = d.split('data-post="')[1:]
    for b in blocks:
        m = re.match(r'([^/]+)/(\d+)"', b)
        if not m: continue
        post = m.group(0)[:-1]
        txt_m = re.search(r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', b, re.S)
        if not txt_m: continue
        text = re.sub(r"\s+", " ", strip_tags(txt_m.group(1)))[:300]
        if not text: continue
        t_m = re.search(r'<time datetime="([^"]+)"', b)
        pub = (t_m.group(1)[:16].replace("T", " ") if t_m else "")
        link = "https://t.me/" + post
        out.append({"title": text, "link": link, "source": name, "published": pub,
                    "lang": lang, "query": "telegram", "src": "telegram", "_dt": None})
    return out

def main():
    cutoff = datetime.now(timezone.utc) - timedelta(days=3)
    items = {}
    def add(it):
        title = it.get("title", "").strip()
        link = it.get("link", "").strip()
        if not title or not link: return
        if it.get("_dt") and it["_dt"] < cutoff: return
        cid = hashlib.sha1((title + link).encode("utf-8")).hexdigest()[:12]
        if cid in items: return
        it = dict(it); it.pop("_dt", None)
        it["id"] = cid
        it.setdefault("status", "待核实")
        items[cid] = it

    for q in Q_ZH:
        for it in gnews(q, "zh", "zh-CN", "CN", "CN:zh-Hans"): add(it)
        time.sleep(1.2)
    for lang, hl, gl, ceid, q in Q_FOREIGN:
        for it in gnews(q, lang, hl, gl, ceid): add(it)
        time.sleep(1.2)
    for lang, hl, gl, ceid, q in Q_UNION:
        for it in gnews(q, lang, hl, gl, ceid): add(it)
        time.sleep(1.2)
    for q in Q_OFFICIAL_ZH:
        for it in gnews(q, "zh", "zh-CN", "CN", "CN:zh-Hans", tag="官媒"): add(it)
        time.sleep(1.2)
    for q in Q_OFFICIAL_FOREIGN:
        for it in gnews(q, "en", "en-US", "US", "US:en", tag="官媒"): add(it)
        time.sleep(1.2)
    for q in Q_PROGRESSIVE_ZH:
        for it in gnews(q, "zh", "zh-CN", "CN", "CN:zh-Hans", tag="进步媒体"): add(it)
        time.sleep(1.2)
    for q in Q_PROGRESSIVE_FOREIGN:
        for it in gnews(q, "en", "en-US", "US", "US:en", tag="进步媒体"): add(it)
        time.sleep(1.2)
    for it in laborinfocn(): add(it)
    for ch, name, lang in CHANNELS:
        for it in telegram(ch, name, lang): add(it)

    arr = list(items.values())
    arr.sort(key=lambda x: (0 if x.get("lang") == "zh" else 1, x.get("published", "")), reverse=False)
    # 简单排序：中文在前，组内按时间倒序
    arr.sort(key=lambda x: (0 if x.get("lang") == "zh" else 1))
    zh = sorted([x for x in arr if x.get("lang") == "zh"], key=lambda x: x.get("published", ""), reverse=True)
    fo = sorted([x for x in arr if x.get("lang") != "zh"], key=lambda x: x.get("published", ""), reverse=True)
    zh = zh[:220]
    fo = fo[:120]
    arr = zh + fo
    doc = {"fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
           "source": "Google News RSS（含官媒/进步媒体定向）· 工劳网 RSS · Telegram 公开频道",
           "note": "自动采集的候选报道，未经人工核实；可能重复、失焦或误报，仅供审核线索。",
           "count": len(arr), "zh": len([x for x in arr if x.get("lang") == "zh"]),
           "items": arr}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print("candidates:", len(arr), "zh:", doc["zh"])

    tok = os.environ.get("GITHUB_TOKEN"); repo = os.environ.get("GITHUB_REPOSITORY")
    if tok and repo and arr:
        date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        hdr = {"Authorization": "Bearer " + tok, "Accept": "application/vnd.github+json",
               "User-Agent": "dsh-go-collector", "X-GitHub-Api-Version": "2022-11-28"}
        title = f"【快讯候选】{date} · {len(arr)} 条待核实"
        try:
            r = urllib.request.urlopen(urllib.request.Request(
                f"https://api.github.com/repos/{repo}/issues?state=open&per_page=50", headers=hdr), timeout=30)
            existing = json.loads(r.read().decode())
            if any(title == (i.get("title") or "") for i in existing):
                print("issue exists"); return
        except Exception as e:
            print("issue list err", repr(e)[:80])
        lines = [f"自动采集时间：{doc['fetched_at']}（中文 {doc['zh']} 条 / 外语 {doc['count']-doc['zh']} 条）", "",
                 "审核方式：在本 Issue 评论 `确认 <id>` 或 `驳回 <id>`（一行一个，可多条）。", "",
                 "> 以下为自动采集线索，**未经核实**，可能重复/误报。", ""]
        for n, it in enumerate(arr[:60], 1):
            lines.append(f"{n}. [{it['title']}]({it['link']}) — {it['source']} · {it['published']} · `{it['lang']}` · `{it['id']}`")
        if len(arr) > 60:
            lines.append(f"\n……其余 {len(arr)-60} 条见 `data/candidates/latest.json`")
        payload = json.dumps({"title": title, "body": "\n".join(lines)}).encode()
        try:
            r = urllib.request.urlopen(urllib.request.Request(
                f"https://api.github.com/repos/{repo}/issues", data=payload, headers=hdr, method="POST"), timeout=30)
            print("issue created:", r.status)
        except Exception as e:
            print("issue create err", repr(e)[:120])

if __name__ == "__main__":
    main()
