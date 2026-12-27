#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""采集“国际共运”候选动态：Google News RSS（政党关键词）。
输出 data/parties_candidates.json，供审核后写入 data/parties.json 的 news。
"""
import hashlib, json, re, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "parties_candidates.json"
UA = {"User-Agent": "Mozilla/5.0 (compatible; fenglei-archive-collector)"}

Q_ZH = ["共产党和工人党国际会议", "国际共产主义运动", "希腊共产党", "日本共产党",
        "印度共产党 马克思主义", "美国共产党", "葡萄牙共产党", "法国共产党",
        "西班牙共产党", "德国共产党", "南非共产党", "巴西共产党",
        "俄罗斯联邦共产党", "古巴共产党", "越南共产党", "尼泊尔共产党",
        "奥地利共产党", "塞浦路斯劳动人民进步党", "土耳其共产党"]
Q_EN = ["Communist and Workers' Parties", "International Meeting of Communist and Workers Parties",
        "Communist Party of Greece", "Japanese Communist Party", "Communist Party of India Marxist",
        "Communist Party USA", "Portuguese Communist Party", "French Communist Party",
        "Communist Party of Spain", "Communist Party of Germany", "South African Communist Party",
        "Communist Party of Chile"]
KEY_RE = re.compile(r"共产党|工人党|劳动人民进步党|左翼党|劳动党|Communist|Workers'? Party|KKE|JCP|CPI\(M\)|CPUSA|KPRF|IMCWP|AKEL|PCE|PCP|Die Linke|KPÖ", re.I)
NOISE_RE = re.compile(r"\b(airstrike|air strike|strikes? on|military|missile|drone|shelling|killed|troops|war|attack)\b", re.I)

def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read()

def gnews(query, lang, hl, gl, ceid):
    url = "https://news.google.com/rss/search?q=" + urllib.parse.quote(query) + f"&hl={hl}&gl={gl}&ceid={ceid}"
    raw = None
    for attempt in range(3):
        try:
            raw = fetch(url); break
        except Exception as e:
            if "429" in repr(e):
                time.sleep(8); continue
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
        if not KEY_RE.search(title) or NOISE_RE.search(title): continue
        try:
            d = parsedate_to_datetime(pub)
            if d.tzinfo is None: d = d.replace(tzinfo=timezone.utc)
        except Exception:
            d = None
        out.append({"title": re.sub(r"\s+", " ", title), "link": link, "source": source,
                    "published": pub, "lang": lang, "query": query, "_dt": d})
    return out

def main():
    cutoff = datetime.now(timezone.utc) - timedelta(days=7)
    items = {}
    def add(it):
        d = it.pop("_dt", None)
        if d and d < cutoff: return
        cid = hashlib.sha1((it["title"] + it["link"]).encode("utf-8")).hexdigest()[:12]
        if cid in items: return
        it["id"] = cid; it["status"] = "待核实"
        items[cid] = it
    for q in Q_ZH:
        for it in gnews(q, "zh", "zh-CN", "CN", "CN:zh-Hans"): add(it)
        time.sleep(1.2)
    for q in Q_EN:
        for it in gnews(q, "en", "en-US", "US", "US:en"): add(it)
        time.sleep(1.2)
    arr = sorted(items.values(), key=lambda x: (0 if x.get("lang") == "zh" else 1, x.get("published", "")), reverse=False)
    # 中文优先、分别按时间倒序
    zh = sorted([x for x in arr if x.get("lang") == "zh"], key=lambda x: x.get("published", ""), reverse=True)
    en = sorted([x for x in arr if x.get("lang") != "zh"], key=lambda x: x.get("published", ""), reverse=True)
    arr = (zh + en)[:120]
    doc = {"fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
           "source": "Google News RSS（共产党/工人党关键词）",
           "note": "自动采集的候选动态，未经核实；由编者审核后写入 data/parties.json 的 news。",
           "count": len(arr), "zh": len([x for x in arr if x.get("lang") == "zh"]), "items": arr}
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print("party candidates:", len(arr), "zh:", doc["zh"])

if __name__ == "__main__":
    main()
