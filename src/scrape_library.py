#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""抓取 marxism.forum 的经典文库书目及正文，保存到 books/bN.html，并写 data/library.json。"""
import re, json, html, time, urllib.request, urllib.parse
from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parent.parent
BOOKS = ROOT / "books"; BOOKS.mkdir(exist_ok=True)
BASE = "https://marxism.forum/"
UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 10) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"}

def fetch(url, timeout=50):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read().decode("utf-8", "ignore")

def trim_article(doc):
    """取 <article class="article-body"> ... </article> 内容。"""
    m = re.search(r'<article[^>]*class="[^"]*article-body[^"]*"[^>]*>', doc)
    if not m:
        return None
    start = m.end()
    end = doc.lower().find("</article>", start)
    if end < 0:
        return None
    return doc[start:end]

def absolutize(fragment, base):
    """把相对 src/href 换为绝对地址。"""
    def rep(m):
        attr, val = m.group(1), m.group(2)
        if not val or val.startswith(("http:", "https:", "data:", "mailto:", "#", "//")):
            return m.group(0)
        return f'{attr}="{urllib.parse.urljoin(base, val)}"'
    return re.sub(r'\b(src|href)="([^"]+)"', rep, fragment)

def clean(fragment, base):
    fragment = re.sub(r'<script[\s\S]*?</script>', '', fragment, flags=re.I)
    fragment = re.sub(r'<style[\s\S]*?</style>', '', fragment, flags=re.I)
    fragment = absolutize(fragment, base)
    return fragment

PAGE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>__TITLE__ · 经典文献</title>
<style>
:root{--ink:#182428;--muted:#5E6E74;--line:#E7DDC9;--accent:#B3261E}
*{box-sizing:border-box}
body{margin:0;background:#FBF8F0;color:var(--ink);font-family:"Songti SC","Noto Serif SC","SimSun",serif;font-size:17px;line-height:1.95}
.bar{background:#fff;border-bottom:1px solid var(--line);padding:10px 14px;position:sticky;top:0;z-index:5;font-size:13px;font-family:system-ui,sans-serif}
.bar a{color:var(--accent);text-decoration:none;font-weight:700}
.bar span{color:var(--muted);margin-left:8px}
main{max-width:760px;margin:0 auto;padding:18px 16px 60px}
h1.book{font-size:24px;line-height:1.4;margin:8px 0 2px}
.meta{font-size:12.5px;color:var(--muted);font-family:system-ui,sans-serif;margin-bottom:14px}
.meta a{color:#2F6DAE}
.article-body h1,.article-body h2,.article-body h3{line-height:1.5}
.article-body h2{font-size:19px;margin:28px 0 10px;border-left:3px solid var(--accent);padding-left:8px}
.article-body h3{font-size:18px}
.article-body p{margin:0 0 14px;text-indent:2em}
.article-body img{max-width:100%;height:auto}
.article-body table{max-width:100%;border-collapse:collapse;font-size:14px}
.article-body td,.article-body th{border:1px solid var(--line);padding:4px 6px}
.article-body .article-edition-note,.article-body .article-source-note{font-size:12.5px;color:var(--muted);background:#F6F0E3;padding:8px 10px;border-radius:6px;margin:14px 0}
.foot{font-size:12px;color:var(--muted);margin-top:30px;border-top:1px solid var(--line);padding-top:10px;font-family:system-ui,sans-serif}
@media (max-width:480px){body{font-size:16px}main{padding:12px 12px 50px}}
</style>
</head>
<body>
<div class="bar"><a href="../library.html">← 经典文献</a><span>__TITLE__</span></div>
<main>
<h1 class="book">__TITLE__</h1>
<div class="meta">作者：__AUTHOR__ · 来源：<a href="__URL__" target="_blank" rel="noopener">马列毛主义研习社</a>（原页面）· 本站转载供阅读</div>
__BODY__
<div class="foot">文本来自 <a href="__URL__" target="_blank" rel="noopener">马列毛主义研习社</a>，仅作资料整理；如原文有更新以原站为准。</div>
</main>
</body>
</html>"""

def main():
    # 1) 图书卡片
    classics = fetch(BASE + "classics.html")
    cards = re.findall(r'<div class="book-card" data-mentor="([^"]*)">(.*?)</div>\s*</div>', classics, re.S)
    seen = set(); items = []
    for mentor, body in cards:
        tm = re.search(r'class="book-title">(.*?)<', body)
        am = re.search(r'class="book-author">(.*?)<', body)
        hm = re.search(r'href="([^"]+)"', body)
        if not (tm and hm): continue
        title = html.unescape(re.sub(r'<[^>]+>', '', tm.group(1))).strip()
        author = html.unescape(re.sub(r'<[^>]+>', '', am.group(1))).strip() if am else mentor
        href = html.unescape(hm.group(1)).strip()
        if href in seen: continue
        seen.add(href)
        items.append({"title": title, "author": author, "href": href, "mentor": mentor})
    print("cards:", len(items))

    # 2) 逐本抓取（并发 4）
    def grab(i_item):
        i, it = i_item
        url = urllib.parse.urljoin(BASE, urllib.parse.quote(it["href"]))
        fn = f"b{i}.html"
        if (BOOKS / fn).exists():
            out = (BOOKS / fn).read_text(encoding="utf-8")
            return {"id": f"b{i}", "title": it["title"], "author": it["author"], "group": it["mentor"],
                    "year": "", "url": url, "file": "books/" + fn, "size": len(out)}
        try:
            doc = fetch(url, timeout=25)
        except Exception as e:
            print("fetch err", it["title"], repr(e)[:60]); return None
        body = trim_article(doc)
        if not body:
            print("no article body", it["title"]); return None
        sub = re.search(r'class="article-subtitle">(.*?)<', doc)
        year = html.unescape(re.sub(r'<[^>]+>', '', sub.group(1))).strip() if sub else ""
        out = PAGE.replace("__TITLE__", html.escape(it["title"])) \
                  .replace("__AUTHOR__", html.escape(it["author"])) \
                  .replace("__URL__", html.escape(url, quote=True)) \
                  .replace("__BODY__", clean(body, url))
        (BOOKS / fn).write_text(out, encoding="utf-8")
        return {"id": f"b{i}", "title": it["title"], "author": it["author"], "group": it["mentor"],
                "year": year, "url": url, "file": "books/" + fn, "size": len(out)}

    books = []
    with ThreadPoolExecutor(max_workers=3) as ex:
        for res in ex.map(grab, list(enumerate(items, 1))):
            if res: books.append(res)
    doc = {"source": "https://marxism.forum/classics.html", "source_name": "马列毛主义研习社",
           "scraped_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
           "count": len(books), "books": books}
    (ROOT / "data" / "library.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print("saved", len(books), "books; total bytes", sum(b["size"] for b in books))

if __name__ == "__main__":
    main()
