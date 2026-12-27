#!/usr/bin/env python3
"""检查 data/20*.json 事件来源链接可达性，结果写入 data/linkcheck.json（每月由 GitHub Actions 运行）。"""
import json, glob, concurrent.futures, datetime, urllib.request, urllib.error
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent

def collect():
    urls = []
    for f in sorted(glob.glob(str(ROOT / "data" / "20*.json"))):
        for e in json.load(open(f, encoding="utf-8")).get("events", []):
            for s in e.get("srcs", []):
                u = s.get("url", "")
                if u.startswith("http") and u not in urls:
                    urls.append(u)
    return urls

def check(u):
    UA = "Mozilla/5.0 (compatible; protest-atlas-linkcheck/1.0)"
    for method in ("HEAD", "GET"):
        try:
            req = urllib.request.Request(u, headers={"User-Agent": UA}, method=method)
            r = urllib.request.urlopen(req, timeout=12)
            return u, r.status
        except urllib.error.HTTPError as e:
            if method == "HEAD" and e.code in (403, 405, 501):
                continue
            return u, e.code
        except Exception:
            if method == "HEAD":
                continue
            return u, "err"
    return u, "err"

def main():
    urls = collect()
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        res = list(ex.map(check, urls))
    ok = sum(1 for _, st in res if isinstance(st, int) and st < 400)
    failed = [{"url": u, "status": st} for u, st in res if not (isinstance(st, int) and st < 400)]
    out = {"checked_at": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
           "total": len(urls), "ok": ok, "failed": len(failed), "failures": failed[:300]}
    (ROOT / "data" / "linkcheck.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("linkcheck", "total", len(urls), "ok", ok, "failed", len(failed))

if __name__ == "__main__":
    main()
