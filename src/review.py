#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""审核候选：解析 Issue 评论中的 `确认 <id>` / `驳回 <id>`（可多行、逗号分隔），写入 data/candidates/status.json。
在 GitHub Actions 的 issue_comment 事件中运行；只允许仓库所有者操作。
"""
import json, os, re, sys, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LATEST = ROOT / "data" / "candidates" / "latest.json"
STATUS = ROOT / "data" / "candidates" / "status.json"

def load(p, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default

def main():
    ev_path = os.environ.get("GITHUB_EVENT_PATH")
    if not ev_path or not os.path.exists(ev_path):
        print("no event"); return
    ev = json.loads(Path(ev_path).read_text(encoding="utf-8"))
    comment = ((ev.get("comment") or {}).get("body") or "")
    user = ((ev.get("comment") or {}).get("user") or {}).get("login") or ""
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    owner = repo.split("/")[0]
    if not comment or (owner and user != owner):
        print("skip (not owner or empty)", user); return

    latest = load(LATEST, {"items": []})
    byid = {it.get("id"): it for it in latest.get("items", [])}
    status = load(STATUS, {})
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    n_ok = n_rej = 0
    for line in comment.splitlines():
        m = re.match(r"\s*(确认|通过|confirm)\s*[:：]?\s*(.+)$", line, re.I)
        st = "已确认"
        if not m:
            m = re.match(r"\s*(驳回|拒绝|reject)\s*[:：]?\s*(.+)$", line, re.I)
            st = "已驳回"
            if not m: continue
        ids = re.findall(r"[0-9a-f]{12}", m.group(2).lower())
        for cid in ids:
            it = byid.get(cid) or {}
            status[cid] = {"status": st, "at": now, "by": user,
                           "title": it.get("title", ""), "link": it.get("link", ""),
                           "source": it.get("source", ""), "published": it.get("published", ""),
                           "lang": it.get("lang", "")}
            if st == "已确认": n_ok += 1
            else: n_rej += 1
    if n_ok or n_rej:
        STATUS.parent.mkdir(parents=True, exist_ok=True)
        STATUS.write_text(json.dumps(status, ensure_ascii=False, indent=1), encoding="utf-8")
        print("confirmed", n_ok, "rejected", n_rej)
    else:
        print("no commands found")

if __name__ == "__main__":
    main()
