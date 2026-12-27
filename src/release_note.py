#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""更新版本号与修订日志：python3 src/release_note.py v3.1 2026-12-28 "本次更新说明" """
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
P = ROOT / "data" / "changelog.json"

def main():
    if len(sys.argv) < 4:
        print('用法: python3 src/release_note.py vX.Y YYYY-MM-DD "更新说明"'); return 1
    ver, date, text = sys.argv[1], sys.argv[2], sys.argv[3]
    doc = json.loads(P.read_text(encoding="utf-8"))
    doc["version"] = ver
    doc["updated"] = date
    doc["entries"] = [{"v": ver, "d": date, "t": text}] + [e for e in doc.get("entries", []) if e.get("v") != ver]
    P.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print("changelog updated:", ver, date)
    return 0

if __name__ == "__main__":
    sys.exit(main())
