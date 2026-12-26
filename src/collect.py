#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""采集“待核实”候选快讯：Google News RSS（多语言关键词）。
输出 data/candidates/latest.json；若在 GitHub Actions 中运行，再开一个 Issue 汇总候选供人工审核。
"""
import hashlib, json, os, re, sys, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "candidates" / "latest.json"
UA = {"User-Agent": "Mozilla/5.0 (compatible; fenglei-archive-collector)"}

# (lang_tag, hl, gl, ceid, query)
QUERIES = [
    ("zh", "zh-CN", "CN", "CN:zh-Hans", "工人 罢工"),
    ("zh", "zh-CN", "CN", "CN:zh-Hans", "工人 讨薪"),
    ("zh", "zh-CN", "CN", "CN:zh-Hans", "学生 抗议"),
    ("zh", "zh-CN", "CN", "CN:zh-Hans", "游行 示威"),
    ("en", "en-US", "US", "US:en", "workers strike"),
    ("en", "en-US", "US", "US:en", "student protest"),
    ("en", "en-US", "US", "US:en", "general strike"),
    ("en", "en-US", "US", "US:en", "strike wages"),
    ("es", "es-419", "US", "US:es-419", "huelga trabajadores"),
    ("es", "es-419", "US", "US:es-419", "protesta estudiantes"),
    ("pt", "pt-BR", "BR", "BR:pt-419", "greve trabalhadores"),
    ("fr", "fr", "FR", "FR:fr", "grève travailleurs"),
]

def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()

def parse_items(xml_bytes, lang, query):
    out = []
    try:
        root = ET.fromstring(xml_bytes)
    except Exception:
        return out
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        src_el = item.find("source")
        source = (src_el.text or "").strip() if src_el is not None else "Google News"
        if not title or not link:
            continue
        dt = None
        if pub:
            try:
                dt = parsedate_to_datetime(pub)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
            except Exception:
                dt = None
        out.append({
            "title": re.sub(r"\s+", " ", title),
            "link": link,
            "source": source,
            "published": dt.strftime("%Y-%m-%d %H:%M") if dt else "",
            "_dt": dt,
            "query": query,
            "lang": lang,
        })
    return out

def main():
    cutoff = datetime.now(timezone.utc) - timedelta(days=3)
    items = {}
    for lang, hl, gl, ceid, q in QUERIES:
        url = ("https://news.google.com/rss/search?q=" + urllib.parse.quote(q)
               + f"&hl={hl}&gl={gl}&ceid={ceid}")
        raw = None
        for attempt in range(3):
            try:
                raw = fetch(url); break
            except Exception as e:
                if "429" in repr(e):
                    print("rate limited", q, "retry", attempt); time.sleep(8); continue
                print("fetch err", q, repr(e)[:80]); break
        if not raw:
            continue
        for it in parse_items(raw, lang, q):
            if it["_dt"] and it["_dt"] < cutoff:
                continue
            cid = hashlib.sha1((it["title"] + it["link"]).encode("utf-8")).hexdigest()[:12]
            if cid in items:
                continue
            it.pop("_dt", None)
            it["id"] = cid
            it["status"] = "待核实"
            items[cid] = it
        time.sleep(1.5)
    arr = sorted(items.values(), key=lambda x: x.get("published", ""), reverse=True)[:120]
    doc = {
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "source": "Google News RSS（多语言关键词自动采集）",
        "note": "自动采集的候选报道，未经人工核实；可能重复、失焦或误报，仅供审核线索。",
        "count": len(arr),
        "items": arr,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print("candidates:", len(arr))

    tok = os.environ.get("GITHUB_TOKEN")
    repo = os.environ.get("GITHUB_REPOSITORY")
    if tok and repo and arr:
        date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        api = f"https://api.github.com/repos/{repo}/issues"
        hdr = {"Authorization": "Bearer " + tok, "Accept": "application/vnd.github+json",
               "User-Agent": "dsh-go-collector", "X-GitHub-Api-Version": "2022-11-28"}
        try:
            r = urllib.request.urlopen(urllib.request.Request(
                f"https://api.github.com/repos/{repo}/issues?state=open&per_page=50", headers=hdr), timeout=30)
            existing = json.loads(r.read().decode())
            title = f"【快讯候选】{date} · {len(arr)} 条待核实"
            if any(title == (i.get("title") or "") for i in existing):
                print("issue already exists"); return
        except Exception as e:
            print("issue list err", repr(e)[:80])
        lines = [f"自动采集时间：{doc['fetched_at']}", "",
                 "> 以下为自动采集线索，**未经核实**，可能有重复/误报。确认后请把事件写入 `data/2026.json`（或对应年份），来源放入 `srcs`。", ""]
        for n, it in enumerate(arr[:40], 1):
            lines.append(f"{n}. [{it['title']}]({it['link']}) — {it['source']} · {it['published']} · `{it['lang']}` · `{it['id']}`")
        if len(arr) > 40:
            lines.append(f"\n……其余 {len(arr)-40} 条见 `data/candidates/latest.json`")
        body = "\n".join(lines)
        payload = json.dumps({"title": title, "body": body}).encode()
        try:
            r = urllib.request.urlopen(urllib.request.Request(api, data=payload, headers=hdr, method="POST"), timeout=30)
            print("issue created:", r.status)
        except Exception as e:
            print("issue create err", repr(e)[:120])

if __name__ == "__main__":
    main()
