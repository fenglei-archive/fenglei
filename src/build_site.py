# -*- coding: utf-8 -*-
import json, collections, html as H, base64, os, re
from pathlib import Path
BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
from data import E, THEMES, REGIONS
from enrich import ENRICH
from sources import S as SOURCES
from card_sources import EVENT_SOURCES

REGION_COLORS = {"欧洲":"var(--blue)","亚洲":"var(--orange)","美洲":"var(--red)","非洲":"var(--green)",
                 "大洋洲":"var(--purple)","中东":"var(--brown)","全球":"var(--slate)"}
ACTOR_COLORS = {"工人":"var(--slate)","公民":"var(--purple)","学生":"var(--orange)"}
SITE_URL = "https://fenglei-archive.github.io/fenglei/"
MIRROR_URL = "https://protest-atlas-2026.deed.page/"
SHARE_IMG = SITE_URL + "og.png"
FEEDBACK_EMAIL = "ok20090704@outlook.com"
from urllib.parse import quote
_CHLOG_PATH = BASE.parent / "data" / "changelog.json"
_CHLOG = {}
try:
    _CHLOG = json.loads(_CHLOG_PATH.read_text(encoding="utf-8"))
except Exception:
    _CHLOG = {}
VERSION = _CHLOG.get("version") or "v3.0"
UPDATED = _CHLOG.get("updated") or "2026-12-27"
SRC_CHECKED = UPDATED
SRC_LEGEND = "直接＝事件直接相关报道；相关＝间接/补充报道；背景＝百科或追踪数据库"
esc = H.escape
SITE_NAME = "风雷"
SITE_TAGLINE = "全球工人学生斗争纪事与革命文献库"
SITE_DESC = "风雷（全球工人学生斗争纪事与革命文献库）：跨年份记录全球工人与学生斗争、革命文化与经典文献；可按区域、年份、主题筛选，每条附来源。"
def share_meta(title, desc, url_path="", image_path="og.png"):
    img = SHARE_IMG if image_path == "og.png" else (image_path if image_path.startswith("http") else SITE_URL + image_path)
    url = SITE_URL + (url_path or "")
    t = esc(title); d = esc(desc); i = esc(img); u = esc(url)
    return f'''<meta name="description" content="{d}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{esc(SITE_NAME)}">
<meta property="og:title" content="{t}">
<meta property="og:description" content="{d}">
<meta property="og:url" content="{u}">
<meta property="og:image" content="{i}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{t}">
<meta name="twitter:description" content="{d}">
<meta name="twitter:image" content="{i}">
<meta itemprop="name" content="{t}">
<meta itemprop="description" content="{d}">
<meta itemprop="image" content="{i}">
<link rel="image_src" href="{i}">'''

# ---------- 来源匹配度 ----------
BACKGROUND_PUBS = {"ACLED", "Carnegie Endowment", "IPS"}
RELATED_PAIRS = {
    (2, 6), (17, 97), (22, 97), (24, 18), (21, 17), (53, 46), (92, 75),
    (100, 82), (110, 88), (43, 38), (72, 63), (98, 128), (101, 129),
    (103, 130), (60, 51), (75, 65),
}
def match_type(ev_idx, s_idx):
    pub = SOURCES[s_idx][2]
    if any(p in pub for p in BACKGROUND_PUBS):
        return "背景"
    if (ev_idx, s_idx) in RELATED_PAIRS:
        return "相关"
    return "直接"

# ---------- 事件数据：读取 data/*.json（按年份多文件），否则回退到 Python 数据模块 ----------
DATA_DIR = ROOT / "data"
data_files = sorted(DATA_DIR.glob("*.json")) if DATA_DIR.exists() else []
if data_files:
    events = []
    for p in data_files:
        d = json.loads(p.read_text(encoding="utf-8"))
        evs = d.get("events", []) if isinstance(d, dict) else d
        for e in evs:
            if not e.get("y"):
                e["y"] = (e.get("date") or "")[:4] or p.stem
            events.append(e)
    for i, e in enumerate(events):
        e["id"] = e.get("sid", i)
    years = sorted({e["y"] for e in events})
    year_label = "、".join(years)
    _dates = [e.get("date", "") for e in events if e.get("date")]
    if _dates:
        UPDATED = max(_dates)
    _src_urls = set()
    for e in events:
        for _s in e.get("srcs", []):
            if _s.get("url"):
                _src_urls.add(_s["url"])
    _n_sources = len(_src_urls)
else:
    events = []
    for i, e in enumerate(E):
        date, scale_text, tier = ENRICH[i]
        srcs = []
        for si in EVENT_SOURCES.get(i, []):
            r, c, pub, title, url, sd, kind = SOURCES[si]
            srcs.append({"pub": pub, "title": title, "url": url, "date": sd, "kind": kind,
                         "match": match_type(i, si)})
        events.append({"id": i, "r": e[0], "c": e[1], "t": e[2], "a": e[3], "th": e[4],
                       "d": e[5], "date": date, "st": scale_text, "tier": tier, "srcs": srcs,
                       "y": (date or "")[:4] or "2026"})
    years = sorted({e["y"] for e in events})
    year_label = "、".join(years)
    _dates = [e.get("date", "") for e in events if e.get("date")]
    if _dates:
        UPDATED = max(_dates)
    _n_sources = len(SOURCES)

# ---------- 汇总 ----------
reg_cnt = collections.Counter(e["r"] for e in events)
act_cnt = collections.Counter(e["a"] for e in events)
th_cnt = collections.Counter()
for e in events:
    for t in e["th"]:
        th_cnt[t] += 1
theme_order = sorted(th_cnt, key=lambda t: -th_cnt[t])
countries = set()
for e in events:
    if e["r"] != "全球":
        for n in e["c"].split("、"): countries.add(n)
countries.add("中国澳门")
rc = {}
for r in REGIONS:
    s = set()
    for e in events:
        if e["r"] == r:
            for n in e["c"].split("、"): s.add(n)
    rc[r] = len(s)
rc["亚洲"] += 1
total = len(events)
n_src = sum(len(e.get("srcs", [])) for e in events)
n_regions = len([r for r in REGIONS if r != "全球" and reg_cnt.get(r)])
tier_rank = {"百人级":1, "千人级":2, "万人级":3, "":0}
month_cnt = collections.Counter()
for e in events:
    d = e.get("date") or ""
    if len(d) >= 7:
        month_cnt[d[:7]] += 1
month_keys = sorted(month_cnt)
no_month = total - sum(month_cnt.values())

# ---------- 静态图表 ----------
def bar_rows(items, maxv, lab_w=86, fmt=None):
    out = []
    for lab, n, col in items:
        out.append(f'<div class="brow"><span class="lab" style="width:{lab_w}px">{esc(lab)}</span>'
                   f'<div class="track"><div class="fill" style="width:{n/maxv*100:.1f}%;background:{col}"></div></div>'
                   f'<span class="val">{fmt(n) if fmt else n}</span></div>')
    return "\n".join(out)

reg_order = sorted(REGIONS, key=lambda r: -reg_cnt[r])
region_chart = bar_rows([(r, reg_cnt[r], REGION_COLORS[r]) for r in reg_order], max(reg_cnt.values()),
                        fmt=lambda n, r=None: n)
# 区域行附国家数：重新生成
region_chart = "\n".join(
    f'<div class="brow"><span class="lab">{esc(r)}</span><div class="track">'
    f'<div class="fill" style="width:{reg_cnt[r]/max(reg_cnt.values())*100:.1f}%;background:{REGION_COLORS[r]}"></div></div>'
    f'<span class="val">{reg_cnt[r]} 条 · {rc.get(r,0)} 国</span></div>' for r in reg_order)
theme_chart = bar_rows([(t, th_cnt[t], "var(--red)" if th_cnt[t] >= 20 else "var(--slate)") for t in theme_order],
                       max(th_cnt.values()), lab_w=104)
actor_chart = bar_rows([("工人", act_cnt["工人"], ACTOR_COLORS["工人"]),
                        ("学生", act_cnt["学生"], ACTOR_COLORS["学生"]),
                        ("公民 / 混合", act_cnt["公民"], ACTOR_COLORS["公民"])],
                       max(act_cnt.values()))

# 时间线（按年份聚合，避免 2020–2026 月份标签挤在一起）
year_cnt = collections.Counter(e.get("y", "") for e in events)
ymax = max(year_cnt.values()) if year_cnt else 1
tl = []
for yk in sorted(year_cnt):
    n = year_cnt[yk]
    h = max(6, round((n / ymax) ** 0.5 * 100)) if n else 0
    tl.append(f'<button class="tlcol" data-year="{yk}" title="{yk} · {n} 条">'
              f'<span class="tlnum">{n or ""}</span>'
              f'<span class="tlbar" style="height:{h}%"></span><span class="tllab">{yk}</span></button>')
timeline_html = "".join(tl)

# ---------- 世界地图 ----------
CN2TOPO = {
    "中国":"China","中国台湾":"Taiwan","乌拉圭":"Uruguay","以色列":"Israel","伊拉克":"Iraq",
    "克罗地亚":"Croatia","利比亚":"Libya","加拿大":"Canada","南非":"South Africa","卢森堡":"Luxembourg",
    "印度":"India","印度尼西亚":"Indonesia","叙利亚":"Syria","古巴":"Cuba","哥伦比亚":"Colombia",
    "土耳其":"Turkey","埃及":"Egypt","塞内加尔":"Senegal","塞尔维亚":"Serbia","塞浦路斯":"Cyprus",
    "墨西哥":"Mexico","奥地利":"Austria","委内瑞拉":"Venezuela","孟加拉国":"Bangladesh",
    "尼日利亚":"Nigeria","巴基斯坦":"Pakistan","巴拿马":"Panama","巴西":"Brazil","希腊":"Greece",
    "德国":"Germany","意大利":"Italy","捷克":"Czechia","日本":"Japan","智利":"Chile",
    "比利时":"Belgium","法国":"France","波兰":"Poland","澳大利亚":"Australia","爱尔兰":"Ireland",
    "玻利维亚":"Bolivia","瑞士":"Switzerland","秘鲁":"Peru","突尼斯":"Tunisia","立陶宛":"Lithuania",
    "罗马尼亚":"Romania","美国":"United States of America","肯尼亚":"Kenya","英国":"United Kingdom",
    "荷兰":"Netherlands","菲律宾":"Philippines","葡萄牙":"Portugal","西班牙":"Spain",
    "阿尔巴尼亚":"Albania","阿根廷":"Argentina","韩国":"South Korea",
    "斯里兰卡":"Sri Lanka","尼泊尔":"Nepal","危地马拉":"Guatemala","多米尼加共和国":"Dominican Rep.",
    "海地":"Haiti",
}
topo2cn = {}
for cn, tn in CN2TOPO.items():
    topo2cn.setdefault(tn, cn)
# 按地图国家统计（多国合并条目在相关国家各计 1 条）
map_count = collections.Counter()
for e in events:
    if e["r"] == "全球": continue
    for n in e["c"].split("、"):
        tn = CN2TOPO.get(n)
        if tn: map_count[tn] += 1

topo = json.loads((BASE / "countries-110m.json").read_text(encoding="utf-8"))
tr = topo["transform"]; sx, sy = tr["scale"]; tx, ty = tr["translate"]
arcs = []
for arc in topo["arcs"]:
    x = y = 0; pts = []
    for dx, dy in arc:
        x += dx; y += dy
        pts.append((x * sx + tx, y * sy + ty))
    arcs.append(pts)

W, HH = 1000, 378
LAT_T, LAT_B = 80.0, -56.0
def proj(lon, lat):
    return ((lon + 180) / 360 * W, (LAT_T - lat) / (LAT_T - LAT_B) * HH)

def _ring_pts(ring_idx):
    pts = []
    for k in ring_idx:
        seg = arcs[k] if k >= 0 else list(reversed(arcs[~k]))
        if pts: seg = seg[1:]
        pts.extend(seg)
    return pts

def _unwrap(pts):
    if not pts: return pts
    out = [pts[0]]
    for lon, lat in pts[1:]:
        plon = out[-1][0]
        while lon - plon > 180: lon -= 360
        while lon - plon < -180: lon += 360
        out.append((lon, lat))
    return out

def _clip_x(poly, xmin, xmax):
    def clip(pts, keep, x0):
        out = []
        n = len(pts)
        if n == 0: return out
        for i in range(n):
            cur = pts[i]; prev = pts[i - 1]
            cin = keep(cur); pin = keep(prev)
            if cin:
                if not pin:
                    x1, y1 = prev; x2, y2 = cur
                    t = (x0 - x1) / (x2 - x1) if x2 != x1 else 0
                    out.append((x0, y1 + t * (y2 - y1)))
                out.append(cur)
            elif pin:
                x1, y1 = prev; x2, y2 = cur
                t = (x0 - x1) / (x2 - x1) if x2 != x1 else 0
                out.append((x0, y1 + t * (y2 - y1)))
        return out
    pts = clip(poly, lambda p: p[0] >= xmin, xmin)
    pts = clip(pts, lambda p: p[0] <= xmax, xmax)
    return pts

def ring_path(ring_idx):
    raw = _ring_pts(ring_idx)
    if len(raw) < 3: return ""
    pts = _unwrap(raw)
    out = []
    # 在日期变更线处切开，避免横贯地图的闭合边
    for a, b, shift in ((-180, 180, 0), (180, 540, -360), (-540, -180, 360)):
        cl = _clip_x(pts, a, b)
        if len(cl) < 3: continue
        seg = []
        for j, (lon, lat) in enumerate(cl):
            x, y = proj(lon + shift, lat)
            seg.append(("M" if j == 0 else "L") + f"{x:.1f},{y:.1f}")
        out.append("".join(seg) + "Z")
    return "".join(out)

def color_for(n):
    if n == 0: return "#E7DFCE"
    if n == 1: return "#F2CE97"
    if n == 2: return "#E9AA60"
    if n <= 4: return "var(--orange)"
    return "var(--red)"

paths = []
for g in topo["objects"]["countries"]["geometries"]:
    nm = g["properties"].get("name")
    if nm == "Antarctica": continue
    polys = [g["arcs"]] if g["type"] == "Polygon" else g["arcs"]
    d = "".join(ring_path(r) for poly in polys for r in poly)
    if not d: continue
    n = map_count.get(nm, 0)
    fill = color_for(n)
    cn = topo2cn.get(nm, "")
    extra = ""
    if n and cn:
        extra = f' data-cn="{esc(cn)}" class="mcountry"'
    title = f"{cn or nm} · {n} 条" if n else nm
    paths.append(f'<path d="{d}" style="fill:{fill};stroke:var(--paper)" stroke-width="0.6"{extra}><title>{esc(title)}</title></path>')

# 小地区/岛国圆点
dots = [("中国香港", 114.2, 22.3, 1), ("中国澳门", 113.5, 22.2, 1), ("马尔代夫", 73.5, 3.2, 1)]
for cn, lon, lat, n in dots:
    x, y = proj(lon, lat)
    paths.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.6" style="fill:var(--red);stroke:var(--paper)" stroke-width="1.2" '
                 f'class="mcountry" data-cn="{esc(cn)}"><title>{esc(cn)} · {n} 条</title></circle>')
map_svg = (f'<svg viewBox="0 0 {W} {HH}" xmlns="http://www.w3.org/2000/svg" role="img" '
           f'aria-label="{years[-1]} 年抗议行动地理分布">' + "".join(paths) + "</svg>")

cc = collections.Counter()
for e in events:
    if e["r"] == "全球": continue
    for n in e["c"].split("、"): cc[n] += 1
country_options = '<option value="">选择国家/地区…</option>' + "".join(
    f'<option value="{esc(k)}">{esc(k)}（{v}）</option>' for k, v in sorted(cc.items(), key=lambda x: (-x[1], x[0])))

# ---------- 相关事件 ----------
def related_for(i):
    e = events[i]
    cand = []
    for j, o in enumerate(events):
        if j == i: continue
        same = 1 if o["c"] == e["c"] else 0
        overlap = len(set(e["th"]) & set(o["th"]))
        same_region = 1 if o["r"] == e["r"] else 0
        if o["c"] == e["c"] or overlap >= 1:
            cand.append((same * 3 + overlap * 2 + same_region, j))
    cand.sort(key=lambda x: -x[0])
    return [j for _, j in cand[:3]]

# ---------- 卡片 ----------
def src_links(e):
    if not e["srcs"]: return ""
    out = []
    for s in e["srcs"]:
        badge = f'<span class="mb m{s["match"]}">{s["match"]}</span>' if s["match"] != "直接" else ""
        _dt = ('·' + esc(s["date"])) if s.get("date") else ""
        out.append(f'<a href="{esc(s["url"], quote=True)}" target="_blank" rel="noopener">{esc(s["pub"])}{_dt}</a>{badge}')
    _bgnote = ' <span style="color:var(--ink3);font-size:11px">（仅背景来源）</span>' if all(x.get("match") == "背景" for x in e["srcs"]) else ""
    return '<div class="srcs"><span class="srclab">来源</span>' + "".join(out) + _bgnote + "</div>"

def meta_line(e):
    parts = []
    if e["date"]:
        parts.append("日期 " + e["date"])
    if e["st"]:
        parts.append("规模 " + e["st"])
    if not parts:
        return ""
    return '<div class="meta">' + " · ".join(esc(p) for p in parts) + "</div>"

cards_html = []
_card_order = sorted(range(len(events)), key=lambda k: (events[k].get("date") or "", k), reverse=True)
for i in _card_order:
    e = events[i]
    q = (e["c"] + " " + e["t"] + " " + e["d"] + " " + " ".join(e["th"]) + " " + e["a"] + " " +
         " ".join(s["pub"] for s in e["srcs"]) + " " + (e["st"] or "") + " " + (e["date"] or "")).lower()
    tags = "".join(f'<span class="tag" data-th="{esc(t)}">{esc(t)}</span>' for t in e["th"])
    detail = ""
    if e["d"]:
        cls = "detail clamp" if len(e["d"]) > 70 else "detail"
        more = '<button class="more">展开</button>' if len(e["d"]) > 70 else ""
        detail = f'<div class="{cls}"><span class="dtext">{esc(e["d"])}</span>{more}</div>'
    rel = related_for(i)
    rel_html = ""
    if rel:
        links = "".join(f'<a href="#e{events[j]["id"]}" data-target="e{events[j]["id"]}">{esc(events[j]["t"])}</a>' for j in rel)
        rel_html = f'<div class="rel"><span class="rellab">相关事件</span>{links}</div>'
    s_subj = quote(f"2026抗议图谱纠错 · #E{i} {e['t']}")
    s_body = quote(f"条目编号：E{i}\n标题：{e['t']}\n国家/地区：{e['c']}\n\n问题或补充：\n\n来源链接：\n\n（请保留此模板）")
    fb_html = f'<div class="cfb"><a href="mailto:{FEEDBACK_EMAIL}?subject={s_subj}&body={s_body}">纠错 / 补充来源</a></div>'
    cards_html.append(
        f'<div class="card" id="e{i}" data-r="{esc(e["r"])}" data-a="{esc(e["a"])}" '
        f'data-th="{esc("|".join(e["th"]))}" data-s="{esc(e["tier"])}" '
        f'data-m="{esc(e["date"][:7] if e["date"] and len(e["date"])>=7 else "")}" '
        f'data-y="{esc(e.get("y",""))}" '
        f'data-q="{esc(q)}" data-date="{esc(e["date"] or "")}" data-rank="{tier_rank[e["tier"]]}" '
        f'style="border-left-color:{REGION_COLORS[e["r"]]}">'
        f'<div class="top"><span class="badge" style="background:{REGION_COLORS[e["r"]]}">{esc(e["r"])}</span>'
        f'<span class="actor">{esc(e["a"])}主导</span></div>'
        f'<div class="country">{esc(e["c"])}</div><h3><a href="e{e["id"]}.html">{esc(e["t"])}</a></h3>{meta_line(e)}{detail}'
        f'<div class="tags">{tags}</div>{src_links(e)}{rel_html}{fb_html}</div>')
cards_html = "\n".join(cards_html)

# ---------- 芯片 ----------
def chips(group, items, active_first=True):
    out = []
    for k, v in enumerate(items):
        cls = "chip on" if (k == 0 and active_first) else "chip"
        out.append(f'<button class="{cls}" data-group="{group}" data-v="{esc(v)}" data-i18n="{esc(v)}">{esc(v)}</button>')
    return "".join(out)

region_chips = chips("region", ["全部"] + REGIONS + ["全球"])
actor_chips = chips("actor", ["全部", "工人", "学生", "公民"])
theme_chips = chips("theme", ["全部"] + theme_order)
scale_chips = chips("scale", ["全部", "万人级", "千人级", "百人级", "未注明"])
year_chips = chips("year", ["全部"] + years)
month_opts = '<option value="">全部月份</option>' + "".join(
    f'<option value="{k}">{k}</option>' for k in month_keys)

# ---------- 分享资源 ----------
qr_b64 = base64.b64encode((BASE / "qr.png").read_bytes()).decode()

# ---------- 站点数据 ----------
site_data = {"version": VERSION, "updated": UPDATED, "url": SITE_URL, "years": years, "events": events}
data_json = json.dumps(site_data, ensure_ascii=False).replace("</", "<\\/")

# ---------- HTML ----------
EN = {
 "风雷": "Fenglei",
 "全球工人学生斗争纪事与革命文献库": "Chronicle of Global Worker-Student Struggles & Revolutionary Archives",
 "截至 2026-12-26 · 据公开报道整理 · 63 个国家/地区 + 6 组跨国联合行动": "As of 2026-12-26 · Compiled from public reporting · 63 countries/regions + 6 global actions",
 "国家 / 地区": "Countries / regions", "事件记录": "Actions", "工人主导": "Worker-led",
 "学生主导": "Student-led", "公民 / 混合": "Citizens / mixed",
 "跨越 6 个大区": "Across 6 macro-regions", "含 6 组跨国行动": "Incl. 6 global actions",
 "01 / 事件记录 · 按区域与诉求与诉求": "01 / Events by region & demand", "02 / 行动者构成": "02 / Actors",
 "03 / 主要诉求 · 提及该主题的事件记录数": "03 / Main demands (mentions)",
 "03 / 时间线 · 按年份": "03 / Timeline by year",
 "04 / 地理分布 · 按国家/地区": "04 / Geographic distribution",
 "05 / 筛选与全部事件记录": "05 / Filter & all events",
 "06 / 口径说明": "06 / Method note",
 "07 / 引用 · 修订 · 反馈": "07 / Cite · Changelog · Feedback",
 "全部": "All", "欧洲": "Europe", "亚洲": "Asia", "美洲": "Americas", "非洲": "Africa",
 "大洋洲": "Oceania", "中东": "Middle East", "全球": "Global",
 "工人": "Workers", "学生": "Students", "公民": "Citizens",
 "按区域": "By region", "主要诉求": "Main demands",
 "生活成本与燃油": "Cost of living & fuel", "教育与科研": "Education & research",
 "薪资与劳工权益": "Wages & labour rights", "反战与军费": "Anti-war & military spending",
 "住房": "Housing", "农业与贸易": "Agriculture & trade", "养老金与社保": "Pensions & social security",
 "公用事业": "Utilities", "政治与反腐": "Politics & corruption",
 "食品药品安全": "Food & drug safety", "其他": "Other",
 "万人级": "10,000+", "千人级": "1,000–9,999", "百人级": "100–999", "未注明": "Not stated",
 "搜索国家、城市、诉求关键词…": "Search country, city, demand keyword…",
 "分享 / 二维码": "Share / QR", "下载信息图": "Download infographic",
 "导出 CSV": "Export CSV", "导出 JSON": "Export JSON", "中文": "中文",
 "清除筛选": "Clear filters", "展开": "More", "收起": "Less",
 "来源": "Sources", "相关事件": "Related", "反馈 / 纠错": "Feedback",
 "默认排序": "Default order", "日期（新→旧）": "Date (newest first)",
 "规模（大→小）": "Scale (largest first)", "全部月份": "All months",
 "筛选": "Filters", "区域": "Region", "行动者": "Actor", "诉求主题": "Theme", "规模": "Scale", "月份": "Month", "排序": "Sort", "年份": "Year",
 "复制链接": "Copy link", "关闭": "Close",
 "精确选择国家/地区": "Pick a country/region",
 "选择国家/地区…": "Choose a country/region…",
 "双指缩放、拖动平移；放大后点击更准，或用上方下拉框精确筛选。": "Pinch to zoom, drag to pan; zoom in for precise taps, or use the dropdown above.",
 "放大": "Zoom in", "缩小": "Zoom out", "重置": "Reset",
 "颜色越深＝该国家/地区条目越多": "Darker = more entries",
 "小国/地区以圆点表示；多国合并条目在相关国家各计 1 条。": "Small territories are shown as dots; multi-country entries count once in each country.",
}

def i18n(s):
    return f' data-i18n="{esc(s)}"'

EVENTS_SHARE_META = share_meta(
    f"斗争纪事 · {SITE_NAME}",
    f"跨 {year_label} 年 · {total} 条事件记录 · {len(countries)} 个国家/地区，按区域/年份/主题筛选，每条附来源。",
    "events.html")

THEME_INIT = """<script>(function(){try{var t=localStorage.getItem("dsh-theme");if(t!=="dark"&&t!=="light"){t=(window.matchMedia&&window.matchMedia("(prefers-color-scheme: dark)").matches)?"dark":"light";}document.documentElement.setAttribute("data-theme",t);}catch(e){}})();</script>"""
html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
<meta http-equiv="Pragma" content="no-cache">
<meta http-equiv="Expires" content="0">
<title>风雷 · 全球工人学生斗争纪事与革命文献库</title>
{THEME_INIT}
<link rel="alternate" type="application/rss+xml" title="斗争纪事 RSS" href="{SITE_URL}feed.xml">
<link rel="preconnect" href="https://static.cloudflareinsights.com" crossorigin>
<link rel="preconnect" href="https://protest-atlas-2026.deed.page">
{EVENTS_SHARE_META}
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='7' fill='%23182428'/%3E%3Ctext x='16' y='22' font-size='16' text-anchor='middle' fill='%23F7F3EA'%3E%E5%9B%BE%3C/text%3E%3C/svg%3E">
<style>
:root{{--paper:#F7F3EA;--ink:#182428;--muted:#5E6E74;--line:#E2DACA;--card:#FFFFFF;--blue:#2F6DAE;--red:#B3425A;--ink2:#4A5A60;--ink3:#8A9499;--ink4:#96A0A4;--chip:#EDE7DA;--card2:#F3EDE0;--track:#F1ECE0;--orange:#D9822B;--green:#3F8F5B;--purple:#7B5EA7;--slate:#2E4A5A;--brown:#A07B45;--green2:#2E7D32;--on-accent:#FFFFFF;--tag-line:#EADFC8;--tag-ink:#6B5836;--mrel-bg:#F1E7D2;--mrel-ink:#7A5B22;--mbg-bg:#E5EEF5;--mbg-ink:#2F5F8E;--banner-bg:#FFF3E0;--banner-line:#E8C48A;--banner-ink:#B3261E;--banner-sub:#8A6A3A;--dot:#9DB9D8;--hover-line:#B9AE97;--chip-hover:#F0E8D8;--ink-detail:#546268;--sticky:rgba(247,243,234,.96)}}
html[data-theme="dark"]{{color-scheme:dark;--paper:#10171A;--ink:#E6EDEF;--muted:#9FB0B6;--line:#2B373D;--card:#182226;--blue:#8AB9EE;--red:#E88FA3;--ink2:#C2CFD4;--ink3:#8FA2A8;--ink4:#7D9198;--chip:#25323A;--card2:#202C32;--track:#223036;--orange:#E3A05A;--green:#62B07E;--purple:#A48BD0;--slate:#8A9BAA;--brown:#C9A477;--green2:#59B67F;--on-accent:#0E1417;--tag-line:#3A4040;--tag-ink:#D8C18E;--mrel-bg:#3A3220;--mrel-ink:#E3C285;--mbg-bg:#1F2E3B;--mbg-ink:#9DC3E8;--banner-bg:#2A2418;--banner-line:#5B4A28;--banner-ink:#F0B08A;--banner-sub:#C9A97A;--dot:#3F5D79;--hover-line:#4B5C64;--chip-hover:#243239;--ink-detail:#B9C6CB;--sticky:rgba(16,23,26,.96)}}
*{{box-sizing:border-box;-webkit-tap-highlight-color:transparent}}
html,body{{margin:0;padding:0}}
body{{background:var(--paper);color:var(--ink);font-family:"Noto Sans CJK SC","Noto Sans SC","PingFang SC","Microsoft YaHei",system-ui,sans-serif;line-height:1.55;padding-bottom:60px}}
.wrap{{max-width:1040px;margin:0 auto;padding:0 14px}}
header{{padding:24px 0 8px}}
h1{{font-size:25px;margin:0;letter-spacing:.5px}}
.sub{{color:var(--muted);font-size:12.5px;margin-top:6px}}
.toolbar{{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}}
.btn,.toolbar a,.toolbar button{{font:inherit;font-size:12.5px;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:6px 12px;color:var(--ink);cursor:pointer;text-decoration:none}}
.btn:hover{{border-color:var(--hover-line)}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(112px,1fr));gap:8px;margin:14px 0 16px}}
.kpi{{background:var(--card);border-radius:12px;padding:10px 12px}}
.kpi b{{display:block;font-size:22px;line-height:1.2}}
.kpi span{{font-size:11px;color:var(--muted)}}
.kpi small{{display:block;font-size:10px;color:var(--ink4);margin-top:2px}}
h2{{font-size:15px;margin:24px 0 10px;display:flex;align-items:center;gap:8px}}
h2::before{{content:"";width:4px;height:16px;border-radius:2px;background:var(--red)}}
.chart{{background:var(--card);border-radius:14px;padding:12px 14px}}
.chartt{{font-size:12px;color:var(--ink3);margin-bottom:6px;font-weight:600}}
.brow{{display:flex;align-items:center;gap:8px;padding:4px 0;font-size:12.5px}}
.brow .lab{{width:86px;flex:none;color:var(--ink)}}
.brow .track{{flex:1;height:14px;background:var(--track);border-radius:7px;overflow:hidden}}
.brow .fill{{height:100%;border-radius:7px}}
.brow .val{{width:66px;text-align:right;color:var(--muted);font-size:11.5px;flex:none}}
.two{{display:grid;grid-template-columns:1fr;gap:14px}}
@media(min-width:760px){{.two{{grid-template-columns:1.25fr .75fr}}}}
/* timeline */
.tlwrap{{position:relative;height:150px;display:flex;gap:6px;align-items:flex-end;padding:18px 4px 0}}
.tlcol{{flex:1;border:0;background:transparent;padding:0;cursor:pointer;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;height:100%;min-width:0}}
.tlcol .tlbar{{display:block;width:100%;max-width:36px;background:var(--orange);border-radius:5px 5px 0 0;min-height:0}}
.tlcol .tlnum{{font-size:10px;color:var(--muted);margin-bottom:2px}}
.tlcol .tllab{{font-size:10.5px;color:var(--muted);margin-top:4px}}
.tlcol.on .tlbar{{background:var(--red)}}
.tlcol.on .tllab{{color:var(--ink);font-weight:700}}
.tlnote{{font-size:11px;color:var(--ink3);margin-top:8px}}
/* map */
.mapwrap{{background:var(--card);border-radius:14px;padding:10px}}
.mapwrap svg{{width:100%;height:auto;display:block;touch-action:none;cursor:grab;user-select:none;-webkit-user-select:none}}
.mapbox{{position:relative}}
.mapctl{{position:absolute;right:8px;top:8px;display:flex;flex-direction:column;gap:6px;z-index:3}}
.mbtn{{width:34px;height:34px;border-radius:9px;border:1px solid var(--line);background:var(--card);font-size:16px;line-height:1;cursor:pointer;box-shadow:0 1px 4px rgba(0,0,0,.12)}}
.mappick{{display:flex;align-items:center;gap:8px;font-size:12px;color:var(--muted);margin-top:10px;flex-wrap:wrap}}
.mappick select{{flex:1;min-width:150px}}
.mcountry{{cursor:pointer}}
.mcountry:hover{{opacity:.75}}
.maplegend{{display:flex;flex-wrap:wrap;gap:10px;align-items:center;font-size:11px;color:var(--muted);padding:6px 4px 0}}
.lg i{{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:4px;vertical-align:-2px}}
/* filters */
.sticky{{position:sticky;top:0;z-index:20;background:var(--sticky);backdrop-filter:blur(6px);padding:8px 0 6px;border-bottom:1px solid var(--line);margin-bottom:6px}}
.search{{width:100%;padding:10px 14px;border-radius:12px;border:1px solid var(--line);background:var(--card);font-size:14px;outline:none}}
.searchrow{{display:flex;gap:8px;align-items:center}}
.searchrow .search{{flex:1;min-width:0}}
.fbody[hidden]{{display:none}}
.frow{{display:flex;align-items:flex-start;gap:8px;margin-top:6px}}
.flab{{flex:none;width:58px;font-size:11.5px;color:var(--ink3);padding-top:5px}}
.chips{{display:flex;flex-wrap:wrap;gap:5px;flex:1}}
.chip{{font-size:11.5px;padding:3px 9px;border-radius:20px;background:var(--chip);color:var(--ink2);cursor:pointer;border:none;white-space:nowrap}}
.chip.on{{background:var(--ink);color:var(--on-accent)}}
.sel{{font:inherit;font-size:12px;padding:4px 8px;border-radius:9px;border:1px solid var(--line);background:var(--card);color:var(--ink)}}
.count{{font-size:12px;color:var(--muted);margin:8px 2px}}
.grid{{display:grid;grid-template-columns:1fr;gap:10px}}
@media(min-width:760px){{.grid{{grid-template-columns:1fr 1fr}}}}
.card{{background:var(--card);border-radius:14px;padding:12px 14px;border-left:4px solid var(--muted);scroll-margin-top:150px}}
.card.hide{{display:none}}
.card.flash{{box-shadow:0 0 0 3px var(--orange)}}
.card .top{{display:flex;align-items:center;gap:8px;flex-wrap:wrap;font-size:11.5px}}
.badge{{color:var(--on-accent);padding:1px 8px;border-radius:10px;font-size:10.5px}}
.actor{{margin-left:auto;color:var(--muted);font-size:11px}}
.card h3{{font-size:14.5px;margin:6px 0 4px}}
.card h3 a{{color:inherit;text-decoration:none}}
.card h3 a:hover{{text-decoration:underline}}
.card .country{{font-size:12px;color:var(--muted);margin-bottom:2px}}
.meta{{font-size:11px;color:var(--ink3);margin:0 0 2px}}
.card .detail{{font-size:12px;color:var(--ink-detail);margin-top:4px}}
.detail.clamp .dtext{{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;overflow:hidden}}
.more{{margin-left:4px;font-size:11px;color:var(--ink3);background:none;border:0;cursor:pointer;padding:0;text-decoration:underline;text-underline-offset:2px}}
.tags{{display:flex;flex-wrap:wrap;gap:5px;margin-top:8px}}
.tag{{font-size:10.5px;padding:1px 7px;border-radius:8px;background:var(--card2);color:var(--tag-ink);border:1px solid var(--tag-line);cursor:pointer}}
.srcs{{margin-top:9px;padding-top:8px;border-top:1px dashed var(--chip);font-size:11px;line-height:1.7;color:var(--ink3);display:flex;flex-wrap:wrap;gap:4px 10px;align-items:baseline}}
.srclab,.rellab{{color:var(--ink4);flex:none;margin-right:2px}}
.srcs a{{color:var(--blue);text-decoration:none;border-bottom:1px dotted var(--dot)}}
.mb{{font-size:9px;padding:0 4px;border-radius:4px;margin-left:3px;vertical-align:1px}}
.m相关{{background:var(--mrel-bg);color:var(--mrel-ink)}}
.m背景{{background:var(--mbg-bg);color:var(--mbg-ink)}}
.rel{{margin-top:7px;font-size:11px;color:var(--ink3);display:flex;flex-wrap:wrap;gap:4px 10px;align-items:baseline}}
.rel a{{color:var(--blue);text-decoration:none;border-bottom:1px dotted var(--dot)}}
.cfb{{margin-top:6px;font-size:11px}}
.cfb a{{color:var(--ink4);text-decoration:none;border-bottom:1px dotted var(--dot)}}
.authors{{font-size:12px;color:var(--ink2);line-height:1.9}}
.authors code{{background:var(--card2);padding:2px 6px;border-radius:6px;font-size:11.5px;word-break:break-all}}
.clog{{font-size:12px;color:var(--ink2);line-height:1.9}}
.clog b{{color:var(--ink)}}
dialog#shareDlg{{border:none;border-radius:16px;padding:18px;max-width:min(92vw,320px);text-align:center;box-shadow:0 10px 40px rgba(0,0,0,.25)}}
dialog#shareDlg img{{width:200px;height:200px}}
dialog#shareDlg p{{font-size:12px;word-break:break-all;color:var(--ink2)}}
#topBtn{{position:fixed;left:14px;bottom:16px;width:42px;height:42px;border-radius:50%;border:1px solid var(--line);background:var(--card);font-size:18px;display:none;cursor:pointer;z-index:30;box-shadow:0 2px 8px rgba(0,0,0,.15)}}
#topBtn.show{{display:block}}
.enbanner{{display:none;background:var(--chip);border-radius:10px;padding:8px 12px;font-size:12px;color:var(--ink2);margin:10px 0}}
body.en .enbanner{{display:block}}
footer{{font-size:11px;color:var(--ink4);margin-top:24px;line-height:1.7}}
</style>
</head>
<body>
<div style="position:absolute;left:-9999px;top:-9999px;width:1px;height:1px;overflow:hidden;opacity:0"><img src="{SHARE_IMG}" alt="风雷" width="1200" height="630"></div>
<div class="wrap">
<header>
  <h1>风雷</h1>
  <div class="sub" style="margin-top:2px;font-size:12.5px" data-i18n="全球工人学生斗争纪事与革命文献库">全球工人学生斗争纪事与革命文献库</div>
  <div class="sub">斗争纪事 · {total} 条事件记录 · {year_label} 年 · {len(countries)} 个国家/地区 · {reg_cnt["全球"]} 组跨国联合行动 · {VERSION} · 更新 {UPDATED}</div>
  <div class="toolbar">
    <button class="btn" id="shareBtn">二维码分享本页</button>
  </div>
</header>
<div class="enbanner">Interface in English · Event texts and source titles remain in the original Chinese.</div>


<div class="kpis">
  <div class="kpi"><b id="kpiCountries">{len(countries)}</b><span{i18n("国家 / 地区")}>国家 / 地区</span><small id="kpiRegions">跨越 {n_regions} 个大区</small></div>
  <div class="kpi"><b id="kpiEvents">{total}</b><span{i18n("事件记录")}>事件记录</span><small id="kpiOps">含 {reg_cnt["全球"]} 组跨国行动</small></div>
  <div class="kpi"><b id="kpiWorker">{act_cnt["工人"]}</b><span{i18n("工人主导")}>工人主导</span><small id="kpiWorkerPct">占比 {round(act_cnt["工人"]/total*100)}%</small></div>
  <div class="kpi"><b id="kpiStudent">{act_cnt["学生"]}</b><span{i18n("学生主导")}>学生主导</span><small id="kpiStudentPct">占比 {round(act_cnt["学生"]/total*100)}%</small></div>
  <div class="kpi"><b id="kpiCitizen">{act_cnt["公民"]}</b><span{i18n("公民 / 混合")}>公民 / 混合</span><small id="kpiCitizenPct">占比 {round(act_cnt["公民"]/total*100)}%</small></div>
</div>

<h2{i18n("01 / 事件记录 · 按区域与诉求")}>01 / 事件记录 · 按区域与诉求</h2>
<div class="two">
  <div class="chart"><div class="chartt" data-i18n="按区域">按区域</div>{region_chart}</div>
  <div class="chart"><div class="chartt" data-i18n="主要诉求">主要诉求</div>{theme_chart}</div>
</div>

<h2{i18n("02 / 行动者构成")}>02 / 行动者构成</h2>
<div class="chart">{actor_chart}</div>

<h2{i18n("03 / 时间线 · 按年份")}>03 / 时间线 · 按年份</h2>
<div class="chart">
  <div class="tlwrap" id="timeline">{timeline_html}</div>
  <div class="tlnote">点击年份可筛选列表；更细的月份可在下方“月份”下拉里选择。日期取自报道，具体日期见卡片。</div>
</div>

<h2{i18n("04 / 地理分布 · 按国家/地区")}>04 / 地理分布 · 按国家/地区</h2>
<div class="mapwrap">
  <div class="mapbox">
    <div class="mapctl">
      <button type="button" class="mbtn" id="zoomIn" title="放大">＋</button>
      <button type="button" class="mbtn" id="zoomOut" title="缩小">－</button>
      <button type="button" class="mbtn" id="zoomReset" title="重置">⟲</button>
    </div>
    {map_svg}
  </div>
  <div class="maplegend"><span>颜色越深＝该国家/地区条目越多</span>
    <span class="lg"><i style="background:#F2CE97"></i>1</span>
    <span class="lg"><i style="background:#E9AA60"></i>2</span>
    <span class="lg"><i style="background:var(--orange)"></i>3–4</span>
    <span class="lg"><i style="background:var(--red)"></i>5+</span>
    <span>小国/地区以圆点表示；多国合并条目在相关国家各计 1 条。</span></div>
  <div class="mappick"><label for="countrySel" data-i18n="精确选择国家/地区">精确选择国家/地区</label>
    <select class="sel" id="countrySel">{country_options}</select></div>
  <div class="tlnote" data-i18n="双指缩放、拖动平移；放大后点击更准，或用上方下拉框精确筛选。">双指缩放、拖动平移；放大后点击更准，或用上方下拉框精确筛选。</div>
</div>

<h2{i18n("05 / 筛选与全部事件记录")}>05 / 筛选与全部事件记录</h2>
<div class="sticky" id="filterbar">
  <div class="searchrow">
    <input class="search" id="search" placeholder="搜索国家、城市、诉求关键词…" data-i18n-placeholder="搜索国家、城市、诉求关键词…">
    <button class="btn" id="filterToggle" aria-expanded="false">筛选 ▾</button>
  </div>
  <div class="fbody" id="filterBody" hidden>
  <div class="frow"><span class="flab" data-i18n="区域">{esc("区域")}</span>
    <div class="chips" data-group="region">{region_chips}</div></div>
  <div class="frow"><span class="flab" data-i18n="行动者">{esc("行动者")}</span><div class="chips" data-group="actor">{actor_chips}</div></div>
  <div class="frow"><span class="flab" data-i18n="诉求主题">{esc("诉求主题")}</span><div class="chips" data-group="theme">{theme_chips}</div></div>
  <div class="frow"><span class="flab" data-i18n="规模">{esc("规模")}</span><div class="chips" data-group="scale">{scale_chips}</div></div>
  <div class="frow"><span class="flab" data-i18n="年份">{esc("年份")}</span><div class="chips" data-group="year">{year_chips}</div></div>
  <div class="frow">
    <select class="sel" id="monthSel" style="flex:1">{month_opts}</select>
    <select class="sel" id="sortSel" style="flex:1">
      <option value="default">默认排序（新→旧）</option><option value="date">日期（新→旧）</option><option value="scale">规模（大→小）</option>
    </select>
    <button class="btn" id="clearBtn">{esc("清除筛选")}</button>
  </div>
  </div>
</div>
<div class="count" id="count">共 {total} 条</div>
<div style="font-size:11px;color:var(--ink3);margin:-4px 2px 8px">来源标记：{SRC_LEGEND} · 来源核验：{SRC_CHECKED}</div>
<div class="grid" id="grid">
{cards_html}
</div>

<h2{i18n("06 / 口径说明")}>06 / 口径说明</h2>
<div class="chart" style="font-size:12px;line-height:1.8;color:var(--ink2)">
  <b>每条报道来源已直接标在对应事件卡片底部</b>（点击发布方可打开原文）；来源分「直接」「相关」「背景」三级。收录范围以工人、学生、农民、妇女、移民等劳动群众和进步民众的斗争为主；不收录右翼、极右翼、法西斯、种族主义、排外、反平权及宗教保守等反动集会与政治动员。<br>
  中国（含台港澳）仅收录规模 100 人以上、有公开报道可查证的行动，共 20 条（大陆 10 · 台湾 9 · 香港 1）；澳门 2026 年未检索到百人以上记录（<a href="https://hojemacau.com.mo/wp-content/uploads/2026/05/HM-8-5-26.pdf" target="_blank" rel="noopener" style="color:var(--blue)">Hoje Macau 关于当年五一无示威的报道</a>）。<br>
  <b>统计口径</b>：以事件记录为单位，一条多国联合行动计 1 条（含 {reg_cnt["全球"]} 组跨国行动）；国家/地区数 {len(countries)} 个（含中国、中国澳门，澳门 0 条）。日期与规模取自所附来源；未注明者为空白。主题、行动者归类为编表判断，未作独立核验。<br>
  <span style="font-size:11px;color:var(--ink3)">来源链接体检于 2026-12-27 抽查 24 条来源：11 条本地网络直接可达，6 条被站点反爬拦截（403），7 条因网络限制超时/不可达（非必然失效）。当前来源共 {n_src} 条。</span>
</div>

<h2{i18n("07 / 引用 · 修订 · 反馈")}>07 / 引用 · 修订 · 反馈</h2>
<div class="chart">
  <div class="authors"><b>引用本文</b><br>
    <code id="citeText">《风雷——全球工人学生斗争纪事与革命文献库》，{VERSION}，数据截至 {UPDATED}，{SITE_URL}</code>
    <button class="btn" id="copyCite" style="margin-left:6px">复制</button><br>
    引用具体条目时，请同时引用卡片底部所列原始报道。
  </div>
  <div class="clog" style="margin-top:12px"><b>修订日志</b><br>
    <b>v2.3（2026-12-26）</b>：网站更名为“全球工人学生斗争纪事与革命文献库”；为后续“红色歌曲”“马列毛主义经典著作”栏目留出命名空间。<br>
    <b>v2.2（2026-12-26）</b>：站名去掉“2026”限定；副标题覆盖年份；章节编号修复为 01–07 并补图题；术语“行动条目”改为“事件记录”；主域名切到 GitHub Pages、deed.page 作镜像；新增立场声明。<br>
    <b>v2.1（2026-12-26）</b>：新增年份筛选；构建改为读取 data/*.json（支持多年份合并），时间线改为“年-月”；筛选区各项加标签（区域/行动者/主题/规模/年份）。<br>
    <b>v2.0（2026-12-26）</b>：补全日期与规模字段；新增时间线、世界地图、主题/规模/月份筛选与排序、标签点击筛选、相关事件、分享二维码、CSV/JSON 导出、界面英文；来源匹配度标注；链接体检。<br>
    <b>v1.3（2026-12-26）</b>：中国（含台港澳）只保留百人以上 20 条，总量 148；来源 138 条内嵌卡片。<br>
    <b>v1.2 / v1.1</b>：补充中国及台港澳条目与逐条来源。<br>
    <b>v1.0</b>：原始 128 条全球工人与学生行动清单。
  </div>
  <div style="margin-top:10px;font-size:12px;color:var(--ink2)"><a href="mailto:ok20090704@outlook.com?subject=%E6%8A%97%E8%AE%AE%E5%9B%BE%E8%B0%B1%E7%BA%A0%E9%94%99%E4%B8%8E%E8%A1%A5%E5%85%85&body=%E6%83%B3%E5%8F%8D%E9%A6%88%E7%9A%84%E6%9D%A1%E7%9B%AE%E7%BC%96%E5%8F%B7%EF%BC%88%E5%A6%82E128%EF%BC%89%EF%BC%9A%0A%E9%97%AE%E9%A2%98%E6%88%96%E8%A1%A5%E5%85%85%EF%BC%9A%0A%E6%9D%A5%E6%BA%90%E9%93%BE%E6%8E%A5%EF%BC%9A%0A" style="color:var(--blue)">反馈 / 纠错</a>：请在邮件中写明条目编号（如 #E128）、问题与来源链接。反馈邮箱：<b>ok20090704@outlook.com</b>（点击后邮件应用的收件人、主题与模板已预填）。</div>
</div>

<footer>风雷 FENGLEI · WORKER-STUDENT STRUGGLE CHRONICLE &amp; REVOLUTIONARY ARCHIVES · {VERSION} · 数据截至 {UPDATED} · 来源 {_n_sources} 条 · <a href="feed.xml">RSS</a> · <a href="support.html">支持本站</a> · {SITE_URL} · 镜像 {MIRROR_URL}</footer>
</div>

<dialog id="shareDlg">
  <div style="font-weight:700;margin-bottom:8px">分享这个图谱</div>
  <img src="data:image/png;base64,{qr_b64}" alt="QR code">
  <p id="shareUrl">{SITE_URL}</p>
  <button class="btn" id="copyUrl">复制链接</button>
  <button class="btn" id="closeDlg">关闭</button>
</dialog>

<button id="topBtn" title="回到顶部">↑</button>
<button id="themeBtn" title="切换深色/浅色模式" aria-label="切换深色/浅色模式">🌙</button>

<script id="site-data" type="application/json">{data_json}</script>
<script>
(function(){{
  var DATA = JSON.parse(document.getElementById('site-data').textContent);
  var cards = Array.prototype.slice.call(document.querySelectorAll('#grid .card'));
  var grid = document.getElementById('grid');
  var state = {{region:'全部', actor:'全部', theme:'全部', scale:'全部', year:'全部', month:'', q:''}};
  var sortMode = 'default';
  var countEl = document.getElementById('count');
  var searchEl = document.getElementById('search');
  var monthSel = document.getElementById('monthSel');
  var sortSel = document.getElementById('sortSel');
  var filterToggle = document.getElementById('filterToggle');
  var filterBody = document.getElementById('filterBody');
  function setFilterOpen(open){{
    if(open) filterBody.removeAttribute('hidden'); else filterBody.setAttribute('hidden', '');
    filterToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    filterToggle.textContent = open ? '收起筛选 ▴' : '筛选 ▾';
  }}
  filterToggle.addEventListener('click', function(){{ setFilterOpen(filterBody.hasAttribute('hidden')); }});

  // 通用 chip 组
  var groups = document.querySelectorAll('.chips[data-group]');
  Array.prototype.forEach.call(groups, function(g){{
    var key = g.getAttribute('data-group');
    g.addEventListener('click', function(ev){{
      var b = ev.target.closest('.chip'); if(!b) return;
      state[key] = b.getAttribute('data-v');
      Array.prototype.forEach.call(g.querySelectorAll('.chip'), function(c){{ c.classList.toggle('on', c === b); }});
      if(key === 'year'){{ syncYearChips(); }}
      apply();
    }});
  }});

  // 时间线（按年份）
  var tlcols = document.querySelectorAll('#timeline .tlcol');
  function syncYearChips(){{
    Array.prototype.forEach.call(document.querySelectorAll('.chips[data-group="year"] .chip'), function(c){{
      c.classList.toggle('on', c.getAttribute('data-v') === state.year);
    }});
    Array.prototype.forEach.call(tlcols, function(x){{ x.classList.toggle('on', x.getAttribute('data-year') === state.year); }});
  }}
  Array.prototype.forEach.call(tlcols, function(c){{
    c.addEventListener('click', function(){{
      var yv = c.getAttribute('data-year');
      state.year = (state.year === yv) ? '全部' : yv;
      syncYearChips();
      apply();
      sview(document.getElementById('filterbar'), {{behavior:'smooth'}});
    }});
  }});
  monthSel.addEventListener('change', function(){{
    state.month = monthSel.value;
    apply();
  }});
  sortSel.addEventListener('change', function(){{ sortMode = sortSel.value; apply(); }});
  searchEl.addEventListener('input', function(){{ state.q = (searchEl.value||'').trim().toLowerCase(); apply(); }});

  document.getElementById('clearBtn').addEventListener('click', function(){{
    state = {{region:'全部', actor:'全部', theme:'全部', scale:'全部', year:'全部', month:'', q:''}};
    searchEl.value=''; monthSel.value=''; sortSel.value='default'; sortMode='default';
    if(countrySel) countrySel.value='';
    Array.prototype.forEach.call(document.querySelectorAll('.chip'), function(c){{
      c.classList.toggle('on', c.getAttribute('data-v') === '全部');
    }});
    Array.prototype.forEach.call(tlcols, function(x){{ x.classList.remove('on'); }});
    setFilterOpen(false);
    apply();
  }});

  // 标签点击筛选
  grid.addEventListener('click', function(ev){{
    var tag = ev.target.closest('.tag');
    if(tag){{
      var t = tag.getAttribute('data-th');
      state.theme = t;
      var tc = document.querySelector('.chips[data-group="theme"] .chip[data-v="'+CSS.escape(t)+'"]');
      if(tc){{
        Array.prototype.forEach.call(tc.parentNode.querySelectorAll('.chip'), function(c){{ c.classList.toggle('on', c===tc); }});
      }}
      apply();
      sview(document.getElementById('filterbar'), {{behavior:'smooth'}});
      return;
    }}
    var rel = ev.target.closest('.rel a');
    if(rel){{
      ev.preventDefault();
      var target = document.getElementById(rel.getAttribute('data-target'));
      if(target){{
        sview(target, {{behavior:'smooth', block:'center'}});
        target.classList.add('flash');
        setTimeout(function(){{ target.classList.remove('flash'); }}, 1600);
        var det = target.querySelector('.detail.clamp'); if(det){{ det.classList.remove('clamp'); }}
      }}
      return;
    }}
    var more = ev.target.closest('.more');
    if(more){{
      var d = more.closest('.detail');
      d.classList.toggle('clamp');
      more.textContent = d.classList.contains('clamp') ? '展开' : '收起';
    }}
  }});

  // 地图：缩放 / 平移 / 点击筛选
  var svgEl = document.querySelector('.mapbox svg');
  if(svgEl){{
    var M0 = {{x:0, y:0, w:1000, h:378}};
    var vb = {{x:0, y:0, w:1000, h:378}};
    var ptrs = new Map();
    var dragMoved = false;
    function setVB(){{ svgEl.setAttribute('viewBox', vb.x.toFixed(2)+' '+vb.y.toFixed(2)+' '+vb.w.toFixed(2)+' '+vb.h.toFixed(2)); }}
    function clampVB(){{
      vb.w = Math.min(1000, Math.max(120, vb.w));
      vb.h = vb.w * (M0.h / M0.w);
      vb.x = Math.min(M0.w - vb.w, Math.max(0, vb.x));
      vb.y = Math.min(M0.h - vb.h, Math.max(0, vb.y));
    }}
    function zoomAt(f, cx, cy){{
      var nw = vb.w / f;
      if(nw < 120 || nw > 1000) return;
      var rx = (cx - vb.x) / vb.w, ry = (cy - vb.y) / vb.h;
      vb.w = nw; vb.h = nw * (M0.h / M0.w);
      vb.x = cx - rx * vb.w; vb.y = cy - ry * vb.h;
      clampVB(); setVB();
    }}
    function toSvg(clientX, clientY){{
      var r = svgEl.getBoundingClientRect();
      return {{ x: vb.x + (clientX - r.left) / r.width * vb.w, y: vb.y + (clientY - r.top) / r.height * vb.h }};
    }}
    svgEl.addEventListener('pointerdown', function(ev){{
      try{{ svgEl.setPointerCapture(ev.pointerId); }}catch(e){{}}
      ptrs.set(ev.pointerId, {{x:ev.clientX, y:ev.clientY}});
      dragMoved = false;
    }});
    svgEl.addEventListener('pointermove', function(ev){{
      if(!ptrs.has(ev.pointerId)) return;
      var prev = ptrs.get(ev.pointerId);
      if(ptrs.size === 1){{
        var r = svgEl.getBoundingClientRect();
        var dx = (ev.clientX - prev.x) / r.width * vb.w;
        var dy = (ev.clientY - prev.y) / r.height * vb.h;
        if(Math.abs(ev.clientX - prev.x) + Math.abs(ev.clientY - prev.y) > 3) dragMoved = true;
        if(dragMoved){{ vb.x -= dx; vb.y -= dy; clampVB(); setVB(); }}
      }} else if(ptrs.size === 2){{
        var ids = Array.from(ptrs.keys());
        var a = ptrs.get(ids[0]), b = ptrs.get(ids[1]);
        var d0 = Math.hypot(a.x - b.x, a.y - b.y);
        var d1 = Math.hypot(ev.clientX - (ev.pointerId===ids[0]?b.x:a.x), ev.clientY - (ev.pointerId===ids[0]?b.y:a.y));
        if(d0 > 10 && d1 > 10){{
          var mid = toSvg((ev.clientX + (ev.pointerId===ids[0]?b.x:a.x))/2, (ev.clientY + (ev.pointerId===ids[0]?b.y:a.y))/2);
          zoomAt(d1/d0, mid.x, mid.y);
          dragMoved = true;
        }}
      }}
      ptrs.set(ev.pointerId, {{x:ev.clientX, y:ev.clientY}});
    }});
    function endPtr(ev){{ ptrs.delete(ev.pointerId); }}
    svgEl.addEventListener('pointerup', endPtr);
    svgEl.addEventListener('pointercancel', endPtr);
    svgEl.addEventListener('wheel', function(ev){{
      ev.preventDefault();
      var p = toSvg(ev.clientX, ev.clientY);
      zoomAt(ev.deltaY < 0 ? 1.25 : 0.8, p.x, p.y);
    }}, {{passive:false}});
    svgEl.addEventListener('dblclick', function(ev){{
      var p = toSvg(ev.clientX, ev.clientY); zoomAt(1.7, p.x, p.y);
    }});
    document.getElementById('zoomIn').addEventListener('click', function(){{
      zoomAt(1.5, vb.x + vb.w/2, vb.y + vb.h/2); }});
    document.getElementById('zoomOut').addEventListener('click', function(){{
      zoomAt(0.67, vb.x + vb.w/2, vb.y + vb.h/2); }});
    document.getElementById('zoomReset').addEventListener('click', function(){{
      vb = {{x:0, y:0, w:1000, h:378}}; setVB(); }});
  }}
  // 点击国家 / 下拉精确选择
  function pickCountry(cn){{
    if(!cn) return;
    searchEl.value = cn; state.q = cn.toLowerCase(); apply();
    sview(document.getElementById('filterbar'), {{behavior:'smooth'}});
  }}
  document.querySelectorAll('.mcountry').forEach(function(el){{
    el.style.cursor='pointer';
    el.addEventListener('click', function(){{
      if(dragMoved) return;
      pickCountry(el.getAttribute('data-cn'));
    }});
  }});
  var countrySel = document.getElementById('countrySel');
  countrySel.addEventListener('change', function(){{
    if(countrySel.value){{ pickCountry(countrySel.value); }} else {{ searchEl.value = ''; state.q = ''; apply(); }}
  }});

  function sview(el, opt){{ if(el && el.scrollIntoView) el.scrollIntoView(opt); }}
  function apply(){{
    var shown = 0;
    cards.forEach(function(c){{
      var ok = (state.region==='全部' || c.getAttribute('data-r')===state.region)
        && (state.actor==='全部' || c.getAttribute('data-a')===state.actor)
        && (state.theme==='全部' || c.getAttribute('data-th').split('|').indexOf(state.theme)>=0)
        && (state.scale==='全部' || (state.scale==='未注明' ? !c.getAttribute('data-s') : c.getAttribute('data-s')===state.scale))
        && (state.year==='全部' || c.getAttribute('data-y')===state.year)
        && (!state.month || c.getAttribute('data-m')===state.month)
        && (!state.q || c.getAttribute('data-q').indexOf(state.q)>=0);
      c.classList.toggle('hide', !ok);
      if(ok) shown++;
    }});
    // 排序
    var arr = cards.slice();
    if(sortMode === 'date'){{
      arr.sort(function(a,b){{ return (b.getAttribute('data-date')||'').localeCompare(a.getAttribute('data-date')||''); }});
    }} else if(sortMode === 'scale'){{
      arr.sort(function(a,b){{ return (+b.getAttribute('data-rank')) - (+a.getAttribute('data-rank')); }});
    }} else {{
      arr.sort(function(a,b){{
        var da = a.getAttribute('data-date') || '', db = b.getAttribute('data-date') || '';
        if (da !== db) return db.localeCompare(da);
        return (+b.id.slice(1)) - (+a.id.slice(1));
      }});
    }}
    arr.forEach(function(c){{ grid.appendChild(c); }});
    countEl.textContent = '共 ' + shown + ' 条' + (state.region!=='全部'?' · 区域：'+state.region:'')
      + (state.actor!=='全部'?' · 行动者：'+state.actor:'') + (state.theme!=='全部'?' · 主题：'+state.theme:'');
  }}

  // 分享
  var dlg = document.getElementById('shareDlg');
  document.getElementById('shareBtn').addEventListener('click', function(){{ if(dlg.showModal) dlg.showModal(); }});
  document.getElementById('closeDlg').addEventListener('click', function(){{ dlg.close(); }});
  document.getElementById('copyUrl').addEventListener('click', function(){{
    var u = document.getElementById('shareUrl').textContent;
    if(navigator.clipboard) navigator.clipboard.writeText(u).then(function(){{ document.getElementById('copyUrl').textContent='已复制'; }});
  }});
  document.getElementById('copyCite').addEventListener('click', function(){{
    var t = document.getElementById('citeText').textContent;
    if(navigator.clipboard) navigator.clipboard.writeText(t).then(function(){{ document.getElementById('copyCite').textContent='已复制'; }});
  }});

  // 导出
  function download(name, text, type){{
    var blob = new Blob([text], {{type: type + ';charset=utf-8'}});
    var a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name;
    document.body.appendChild(a); a.click(); a.remove();
  }}
  document.getElementById('csvBtn')?.addEventListener('click', function(){{
    var head = ['id','region','country','title','actors','themes','detail','date','scale','sources'];
    var rows = DATA.events.map(function(e){{
      var cells = [e.id, e.r, e.c, e.t, e.a, e.th.join('/'), e.d, e.date||'', e.st||'', (e.srcs||[]).map(function(s){{return s.pub+' '+s.url;}}).join(' ; ')];
      return cells.map(function(v){{ var s = String(v==null?'':v).replace(/"/g,'""'); return '"'+s+'"'; }}).join(',');
    }});
    download('风雷-全球工人学生斗争记录.csv', '\\ufeff'+head.join(',')+'\\n'+rows.join('\\n'), 'text/csv');
  }});
  document.getElementById('jsonBtn')?.addEventListener('click', function(){{
    download('风雷-全球工人学生斗争记录.json', JSON.stringify(DATA, null, 2), 'application/json');
  }});

  // 英文界面
  var EN = {json.dumps(EN, ensure_ascii=False)};
  var enOn = false;
  var orig = new WeakMap();
  function setLang(on){{
    enOn = on;
    document.body.classList.toggle('en', on);
    document.documentElement.lang = on ? 'en' : 'zh-CN';
    document.querySelectorAll('[data-i18n]').forEach(function(el){{
      if(!orig.has(el)) orig.set(el, el.textContent);
      var k = el.getAttribute('data-i18n');
      el.textContent = on ? (EN[k] || orig.get(el)) : orig.get(el);
    }});
    document.querySelectorAll('[data-i18n-placeholder]').forEach(function(el){{
      var k = el.getAttribute('data-i18n-placeholder');
      el.placeholder = on ? (EN[k] || k) : k;
    }});
    var _enb = document.getElementById('enBtn'); if(_enb) _enb.textContent = on ? '中文' : 'EN / 中文';
  }}
  document.getElementById('enBtn')?.addEventListener('click', function(){{ setLang(!enOn); }});

  // 回到顶部
  var topBtn = document.getElementById('topBtn');
  window.addEventListener('scroll', function(){{ topBtn.classList.toggle('show', window.scrollY > 600); }});
  topBtn.addEventListener('click', function(){{ window.scrollTo({{top:0, behavior:'smooth'}}); }});

  apply();

  // 事件数据实时刷新：stats.json 一更新，KPI 立即跟随（绕过页面/浏览器缓存）
  try {{
    if (window.fetch) {{
      fetch('data/stats.json?t=' + Date.now(), {{cache: 'no-store'}})
        .then(function(r){{ return r.ok ? r.json() : null; }})
        .then(function(s){{
          if (!s || !s.total) return;
          function st(id, v){{ var el = document.getElementById(id); if (el) el.textContent = v; }}
          st('kpiCountries', s.countries); st('kpiEvents', s.total);
          st('kpiRegions', '跨越 ' + s.region_count + ' 个大区');
          st('kpiOps', '含 ' + s.operations + ' 组跨国行动');
          st('kpiWorker', s.worker); st('kpiStudent', s.student); st('kpiCitizen', s.citizen);
          st('kpiWorkerPct', '占比 ' + Math.round(s.worker / s.total * 100) + '%');
          st('kpiStudentPct', '占比 ' + Math.round(s.student / s.total * 100) + '%');
          st('kpiCitizenPct', '占比 ' + Math.round(s.citizen / s.total * 100) + '%');
        }}).catch(function(){{}});
    }}
  }} catch (e) {{}}
}})();
</script>
</body>
</html>
"""

# ================= 多页面站点：公共头图 + 导航 + 其余页面 =================
FOLD_CSS = """
.foldbar{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:8px 0}
.foldbar input{flex:1;min-width:120px;padding:8px 12px;border:1px solid var(--line);border-radius:10px;font-size:13px;background:var(--card);outline:none}
.foldbar .btn{padding:8px 10px;border:1px solid var(--line);border-radius:10px;background:var(--card);font-size:12px;color:var(--ink2);cursor:pointer}
.foldcount{font-size:11px;color:var(--ink3)}
details.fold-section{background:var(--card);border:1px solid var(--line);border-radius:12px;margin:8px 0;padding:0 12px}
details.fold-section>summary{cursor:pointer;list-style:none;font-size:15px;font-weight:700;padding:10px 0}
details.fold-section>summary::-webkit-details-marker{display:none}
details.fold-section>summary::before{content:"▸ ";color:var(--red)}
details.fold-section[open]>summary::before{content:"▾ "}
"""
SUBMITBAR = ('<details class="submitbar"><summary>投稿 / 联系 · 点击查看联系方式</summary>'
  '<div class="submitpanel"><span><b>微信号：</b>Lcy-maoism</span><span><b>QQ号：</b>3992385450</span><span><b>备注来意</b></span>'
  '<a class="submitmail" href="mailto:ok20090704@outlook.com?subject=%E6%8A%95%E7%A8%BF">发邮件</a></div>'
  '</details>')

FOLD_TOOLBAR = '<div class="foldbar" id="foldbar">\n  <input id="pageSearch" type="search" placeholder="本页检索关键词…">\n  <button class="btn" id="unfoldAll" type="button">展开全部</button>\n  <button class="btn" id="foldAll" type="button">折叠全部</button>\n  <span id="foldCount" class="foldcount"></span>\n</div>'
FOLD_JS = "<script>\n(function(){\n  function init(){\n    var root = document.querySelector('.wrap') || document.body;\n    var hs = Array.prototype.slice.call(root.querySelectorAll('h2')).filter(function(h){\n      return !h.closest('header,nav,footer,details.fold-section');\n    });\n    if(!hs.length) return;\n    var sections = [];\n    hs.forEach(function(h){\n      var d = document.createElement('details');\n      d.className = 'fold-section';\n      var sm = document.createElement('summary');\n      sm.innerHTML = h.innerHTML;\n      var k = h.getAttribute('data-i18n'); if(k) sm.setAttribute('data-i18n', k);\n      d.appendChild(sm);\n      h.parentNode.insertBefore(d, h);\n      h.parentNode.removeChild(h);\n      var n = d.nextSibling, keep = false;\n      while(n && !(n.nodeType===1 && (n.tagName==='H2' || n.tagName==='FOOTER'))){\n        if(n.nodeType===1 && (n.id==='grid' || n.id==='filterbar' || (n.querySelector && n.querySelector('#grid')))) keep = true;\n        var nx = n.nextSibling; d.appendChild(n); n = nx;\n      }\n      if(sections.length === 0) keep = true;\n      d.open = keep;\n      d.dataset.defaultOpen = keep ? '1' : '0';\n      sections.push(d);\n    });\n    var bar = document.getElementById('foldbar');\n    if(!bar) return;\n    var inp = document.getElementById('pageSearch');\n    var cnt = document.getElementById('foldCount');\n    function apply(){\n      var q = ((inp && inp.value) || '').trim().toLowerCase();\n      var shown = 0;\n      sections.forEach(function(d){\n        if(!q){ d.style.display=''; d.open = d.dataset.defaultOpen==='1'; shown++; return; }\n        var hit = d.textContent.toLowerCase().indexOf(q) >= 0;\n        d.style.display = hit ? '' : 'none';\n        if(hit){ d.open = true; shown++; }\n      });\n      if(cnt) cnt.textContent = q ? ('匹配 ' + shown + ' 个栏目') : '';\n    }\n    var b1 = document.getElementById('unfoldAll'), b2 = document.getElementById('foldAll');\n    if(b1) b1.onclick = function(){ sections.forEach(function(d){ d.style.display=''; d.open = true; }); };\n    if(b2) b2.onclick = function(){ sections.forEach(function(d){ d.style.display=''; d.open = false; }); };\n    if(inp) inp.addEventListener('input', apply);\n  }\n  if(document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();\n})();\n</script>"
THEME_JS = """<script>(function(){var b=document.getElementById('themeBtn');if(!b)return;function upd(){var d=document.documentElement.getAttribute('data-theme')==='dark';b.textContent=d?'☀️':'🌙';b.title=d?'切换到浅色模式':'切换到深色模式';b.setAttribute('aria-label',b.title);}b.addEventListener('click',function(){var cur=document.documentElement.getAttribute('data-theme')==='dark'?'light':'dark';document.documentElement.setAttribute('data-theme',cur);try{localStorage.setItem('dsh-theme',cur);}catch(e){}upd();});upd();})();</script>"""
FOLD_JS += THEME_JS

EXTRA_CSS = """
.banner{text-align:center;margin:0 0 8px}
.banner img{height:76px;max-width:100%;width:auto}
.wordmark{text-align:center;margin:2px 0 8px}
.wordmark img{height:56px;width:auto;max-width:56%}
.mainnav{display:flex;flex-wrap:wrap;justify-content:center;gap:6px;margin:8px 0 6px;border-bottom:1px solid var(--line);padding:2px 0 10px}
.mainnav a{flex:0 0 auto;white-space:nowrap;font-size:13.5px;color:var(--muted);text-decoration:none;padding:7px 13px;border-radius:999px;line-height:1.2;border:1px solid transparent}
.mainnav a.on{background:var(--ink);color:var(--on-accent);font-weight:700}
.mainnav a:hover{background:var(--chip-hover)}
@media (max-width:640px){
  .mainnav{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;padding:2px 0 10px}
  .mainnav a{text-align:center;padding:8px 2px;font-size:13px;border:1px solid var(--line);background:var(--card)}
  .mainnav a.on{border-color:var(--ink)}
}
.entry-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.entry{display:block;background:var(--card);border-radius:14px;padding:10px 11px;text-decoration:none;color:inherit;border-left:4px solid var(--red)}
.entry b{font-size:14px;color:var(--ink)}
.entry span{display:block;font-size:11px;line-height:1.5;color:var(--muted);margin-top:3px}
.plainlist{font-size:13px;line-height:1.9;color:var(--ink2);padding-left:18px}
.plainlist a{color:var(--blue)}
.culture-list{display:flex;flex-direction:column;gap:8px;max-width:680px;margin:10px auto 0}
.culture-row{display:block;background:var(--card);border:1px solid var(--line);border-left:4px solid var(--red);border-radius:12px;padding:10px 14px;text-decoration:none;color:inherit}
.culture-row:hover{background:var(--chip-hover)}
.culture-row b{font-size:15px;color:var(--ink);font-weight:700}
.culture-row .meta{display:block;font-size:11.5px;color:var(--ink3);margin-top:3px;line-height:1.5}
.submitbar{margin:0 0 8px;border:1px solid var(--line);border-radius:10px;background:var(--card);font-size:12.5px}
.submitbar>summary{cursor:pointer;list-style:none;padding:6px 12px;color:var(--ink2);display:flex;align-items:center;gap:6px}
.submitbar>summary::-webkit-details-marker{display:none}
.submitbar>summary::before{content:"▸";color:var(--red);font-size:11px}
.submitbar[open]>summary::before{content:"▾"}
.submitpanel{padding:2px 12px 9px;font-size:12.5px;line-height:1.9;color:var(--ink2);display:flex;flex-wrap:wrap;gap:4px 18px}
.submitpanel b{color:var(--ink)}
.submitpanel a.submitmail{display:inline-block;padding:1px 12px;border-radius:999px;background:var(--red);color:var(--on-accent);text-decoration:none;font-size:12px}
"""
EXTRA_CSS += FOLD_CSS
THEME_CSS = """
#themeBtn{position:fixed;right:14px;bottom:16px;width:42px;height:42px;border-radius:50%;border:1px solid var(--line);background:var(--card);color:var(--ink);font-size:18px;line-height:1;cursor:pointer;z-index:31;box-shadow:0 2px 8px rgba(0,0,0,.18);display:flex;align-items:center;justify-content:center;padding:0}
html[data-theme="dark"] .banner img,html[data-theme="dark"] .wordmark img{filter:invert(1) brightness(1.08)}
dialog#shareDlg{background:var(--card);color:var(--ink)}
input::placeholder{color:var(--ink3)}
.search,.sel,.foldbar input{color:var(--ink)}
"""
EXTRA_CSS += THEME_CSS
PERF_CSS = """
.song-item{content-visibility:auto;contain-intrinsic-size:auto 220px}
"""
EXTRA_CSS += PERF_CSS

html = html.replace("</style>", EXTRA_CSS + "\n</style>", 1)

CF_ANALYTICS = """<!-- Cloudflare Web Analytics --><script type='module' src='https://static.cloudflareinsights.com/beacon.min.js' data-cf-beacon='{"token": "839d71d8de384ff4ab3e6ca043bc029c"}'></script><!-- End Cloudflare Web Analytics -->"""
NAVMENU = [("index.html","首页"),("events.html","斗争纪事"),("flash.html","快讯"),("commentary.html","时事评论"),("parties.html","国际共运"),("songs.html","革命文化"),("library.html","经典文献"),("about.html","关于")]
def nav_html(active):
    _out = []
    for u, t in NAVMENU:
        _cls = "on" if u == active else ""
        _cur = ' aria-current="page"' if u == active else ""
        _out.append(f'<a href="{u}?v={VERSION}" class="{_cls}"{_cur}>{t}</a>')
    return '<nav class="mainnav" aria-label="主导航">' + "".join(_out) + '</nav>'

def _asset_v(p):
    try:
        import hashlib
        return hashlib.md5((ROOT / p).read_bytes()).hexdigest()[:8]
    except Exception:
        return VERSION
BANNER = f'<div class="banner"><img src="assets/mentors.png?v={_asset_v("assets/mentors.png")}" alt="马克思 恩格斯 列宁 斯大林 毛泽东" decoding="async" fetchpriority="high"></div><div class="wordmark"><img src="assets/fenglei-mao.png?v=2" alt="风雷（毛体）" decoding="async"></div>'
html = html.replace("<header>", "<header>\n  " + BANNER, 1)
html = html.replace("</header>", "</header>\n" + nav_html("events.html") + SUBMITBAR + FOLD_TOOLBAR, 1)
html = html.replace("</body>", FOLD_JS + "\n" + CF_ANALYTICS + "\n</body>", 1)

_name = "风雷"
_css = re.search(r"<style>(.*?)</style>", html, re.S).group(1)

def _page(title, active, body, desc=None, path=None, image="og.png", sub=None, toolbar=True):
    share = share_meta(title, desc or SITE_DESC, path if path is not None else (active or ""), image)
    _sub = sub or f"记录 {year_label} 年全球工人、学生与民众的斗争 · {total} 条事件 · {len(countries)} 个国家/地区 · {VERSION}"
    _foldbar = FOLD_TOOLBAR if toolbar else ""
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
<meta http-equiv="Pragma" content="no-cache">
<meta http-equiv="Expires" content="0">
<title>{title}</title>
{THEME_INIT}
<link rel="alternate" type="application/rss+xml" title="斗争纪事 RSS" href="{SITE_URL}feed.xml">
<link rel="preconnect" href="https://static.cloudflareinsights.com" crossorigin>
<link rel="preconnect" href="https://protest-atlas-2026.deed.page">
{share}
<style>{_css}</style>
</head>
<body>
<div style="position:absolute;left:-9999px;top:-9999px;width:1px;height:1px;overflow:hidden;opacity:0"><img src="{SHARE_IMG}" alt="风雷" width="1200" height="630"></div>
<div class="wrap">
<header>
  {BANNER}
  <h1>{_name}</h1>
  <div class="sub" style="margin-top:2px;font-size:12.5px">{SITE_TAGLINE}</div>
  <div class="sub">{_sub}</div>
</header>
{nav_html(active)}
{SUBMITBAR}
{_foldbar}
{body}
<footer>风雷 FENGLEI · WORKER-STUDENT STRUGGLE CHRONICLE &amp; REVOLUTIONARY ARCHIVES · {VERSION} · 数据截至 {UPDATED} · <a href="feed.xml">RSS</a> · <a href="support.html">支持本站</a> · {SITE_URL}</footer>
</div>
<button id="topBtn" title="回到顶部">↑</button>
<button id="themeBtn" title="切换深色/浅色模式" aria-label="切换深色/浅色模式">🌙</button>
<script>(function(){{var b=document.getElementById('topBtn');window.addEventListener('scroll',function(){{b.classList.toggle('show',window.scrollY>600);}});b.addEventListener('click',function(){{window.scrollTo({{top:0,behavior:'smooth'}});}});}})();</script>
{FOLD_JS}
{CF_ANALYTICS}
</body>
</html>"""

_latest = sorted([e for e in events if e.get("date")], key=lambda e: e["date"], reverse=True)[:6]
_latest_html = "".join(
    f'<li><a href="events.html#e{e["id"]}">{esc(e["t"])}</a> <span style="color:var(--ink3)">· {esc(e["date"] or "")} · {esc(e["c"])}</span></li>'
    for e in _latest)

def _data_count(path, key):
    try:
        _d = json.loads((ROOT / "data" / path).read_text(encoding="utf-8"))
        return len(_d.get(key, []))
    except Exception:
        return 0
_n_songs = _data_count("songs.json", "songs")
_n_poems = _data_count("poems.json", "poems")
_n_books = _data_count("library.json", "books")
_n_pdfs = _data_count("pdfs.json", "pdfs")
_n_pnews = _data_count("parties.json", "news")
_n_parties = _data_count("parties.json", "parties")
_release_banner = ('<div style="margin:8px 0 12px;padding:12px 10px;text-align:center;border-radius:12px;'
                   'background:var(--banner-bg);border:1px solid var(--banner-line);color:var(--banner-ink);font-weight:800;font-size:15px;line-height:1.6">'
                   '🎉 庆祝 v5.0 正式发行 · 风雷（全球工人学生斗争纪事与革命文献库）🎉<br>'
                   f'<span style="font-size:12px;font-weight:500;color:var(--banner-sub)">{total} 条事件 · {_n_songs} 首歌曲 · {_n_books} 部文献 · {_n_pdfs} 份 PDF · 7 个语种《国际歌》</span>'
                   '</div>')

_cuba_banner = ('<div class="chart" style="margin:12px 0 0;border:1px solid var(--red);background:var(--banner-bg);text-align:center">'
  '<div style="font-size:17px;font-weight:800;color:var(--banner-ink)">祝各位同志2027新年快乐</div>'
  '<div style="font-size:12px;color:var(--banner-sub);margin:4px 0 8px">二〇二七年新年献词 · 林长宜</div>'
  '<a href="commentary-2027-newyear.html" style="display:inline-block;background:var(--red);color:var(--on-accent);padding:6px 18px;border-radius:999px;font-size:12.5px;font-weight:700;text-decoration:none">阅读新年献词 →</a>'
  '</div>\n')

_cuba_body = '''<p><a href="commentary.html">← 返回时事评论</a></p>
<h2>要古巴，不要美国！——声援古巴人民，谴责美帝国主义对古巴的军事打击</h2>
<div class="chart" style="font-size:13.5px;line-height:2">
<p>2026年12月28日凌晨两点，美军F-35战机对古巴发动所谓“精确打击”，轰炸了哈瓦那港的军事设施、海军造船厂和四座仓库。居民被连续爆炸声惊醒，没有警报响起。特朗普在海湖庄园下令，随后宣称“完全成功”，还说他已“子弹上膛”。这是对一个主权国家的武装侵略。美方把它叫作“有限打击”，还说“没有进一步计划”；可对睡在港口边的人来说，那几秒钟就是全部。</p>
<p>这不是第一次。从1959年革命胜利起，从猪湾登陆到长达六十多年的经济封锁，从关塔那摩湾的永久基地到今天凌晨的炸弹，美国对古巴的敌意从未停止。他们不让古巴买药、买粮、买电；现在，连他们口中那批“威胁”也要炸掉。所谓“解放古巴”，不过是把别人的国土当后院，把古巴人民当成可以随意处置的财产。</p>
<p>古巴的道路只能由古巴人民自己选择。六十多年来，古巴在封锁中守住了免费医疗与教育，向世界派出了无数医疗队。这是“文明”两个字最有力的回答。</p>
<p>我们要求：<br>一、立即停止对古巴的军事打击与一切战争威胁；<br>二、解除对古巴六十多年的经济、金融封锁和贸易禁运；<br>三、撤出关塔那摩美军基地，归还古巴领土；<br>四、追究下令和参与此次侵略者的责任。</p>
<p>声援古巴不是怜悯，而是每一个反对帝国主义的人应尽的责任。要古巴，不要美国！古巴必胜！</p>
<p style="font-size:12px;color:var(--ink3);text-align:right">（作者：林长宜）<br>2026年12月28日</p>
</div>'''

_commentary_body = ('<p style="font-size:12.5px;color:var(--muted)">对当前国际局势的声明与评论。</p>'
  '<div class="entry-grid">'
  '<a class="entry" href="commentary-2027-newyear.html"><b>二〇二七年新年献词</b>'
  '<span>2026-12-31 · 作者：林长宜</span></a>'
  '<a class="entry" href="solidarity-cuba.html"><b>要古巴，不要美国！——声援古巴人民，谴责美帝国主义对古巴的军事打击</b>'
  '<span>2026-12-28 · 作者：林长宜</span></a>'
  '</div>')

_index_body = f'''{_cuba_banner}
<h2>栏目导航</h2>
<p style="font-size:12.5px;color:var(--muted);margin:-4px 2px 8px">六个板块，点击卡片进入。</p>
<div class="entry-grid">
  <a class="entry" href="events.html"><b>斗争纪事</b><span>{total} 条事件记录，按地区、年份、主题筛选</span></a>
  <a class="entry" href="flash.html"><b>快讯 · 待核实</b><span>自动采集的候选报道，每 6 小时更新</span></a>
  <a class="entry" href="commentary.html"><b>时事评论</b><span>对当前国际局势的声明与评论 · 如声援古巴</span></a>
  <a class="entry" href="parties.html"><b>国际共运</b><span>国外共产党与工人党动态 · {_n_pnews} 条 · {_n_parties} 个政党</span></a>
  <a class="entry" href="songs.html"><b>革命文化</b><span>革命歌曲 {_n_songs} 首 · 革命诗歌 {_n_poems} 首 · 更多板块筹备中</span></a>
  <a class="entry" href="library.html"><b>经典文献</b><span>{_n_books} 部全文 · {_n_pdfs} 份 PDF</span></a>
  <a class="entry" href="about.html"><b>关于本站</b><span>立场 · 口径 · 引用 · 修订日志 · 反馈</span></a>
</div>
<div class="chart" style="margin:12px 0 0;border:1px solid var(--banner-line);background:var(--banner-bg);text-align:center">
  <div style="font-size:14px;font-weight:800;color:var(--banner-ink)">喜欢风雷？支持本站</div>
  <div style="font-size:12px;color:var(--banner-sub);margin:4px 0 8px">本站免费开放、非商业运营；如觉得有用，欢迎自愿打赏支持。</div>
  <a href="support.html" style="display:inline-block;background:var(--red);color:var(--on-accent);padding:6px 18px;border-radius:999px;font-size:12.5px;font-weight:700;text-decoration:none">支持本站 →</a>
</div>
<div class="chart" style="margin:14px 0 0;font-size:12.5px;line-height:1.8">
  <b>立场声明</b><br>
  本网站以马克思列宁主义为立场，用阶级分析的视角记录全球工人、学生与民众的斗争，关注雇佣劳动与资本的对立、教育与社会权利、反战与民族解放。事实条目只写可核验的公开报道并逐条附来源；立场性判断与评论另设栏目，不与事实混写。收录范围以工人、学生、农民、妇女、移民等劳动群众和进步民众的斗争为主；不收录右翼、极右翼、法西斯、种族主义、排外、反平权及宗教保守等反动集会与政治动员。
</div>
<h2>最新记录</h2>
<div class="chart"><ol class="plainlist">{_latest_html}</ol></div>
'''

_songs = []
_songs_doc = {}
_songs_path = ROOT / "data" / "songs.json"
if _songs_path.exists():
    try:
        _songs_doc = json.loads(_songs_path.read_text(encoding="utf-8"))
        _songs = _songs_doc.get("songs", [])
    except Exception:
        _songs = []

def _song_block(_s):
    _ly = esc(_s.get("lyrics", "")).replace("\n", "<br>")
    _srcs = "".join(
        f'<a href="{esc(x.get("url",""), quote=True)}" target="_blank" rel="noopener" style="color:var(--blue)">{esc(x.get("pub",""))}</a> '
        for x in _s.get("sources", []))
    _audio = (f'<audio controls preload="none" src="{esc(_s.get("audio",""), quote=True)}?v={VERSION}" style="width:100%;margin:6px 0"></audio>'
              if _s.get("audio") else "")
    _video = (f'<div style="font-size:12px"><a href="{esc(_s.get("video",""), quote=True)}" target="_blank" rel="noopener" style="color:var(--blue)">观看/收听链接</a></div>'
              if _s.get("video") else "")
    _ex = "（节选）" if _s.get("excerpt") else ""
    _singer = f' · 演唱/演奏：{esc(_s.get("singer",""))}' if _s.get("singer") else ""
    _lang = f' · {esc(_s.get("lang",""))}' if _s.get("lang") else ""
    return (f'<h3 style="font-size:17px;margin:16px 0 4px">{esc(_s.get("title",""))}</h3>'
            f'<div class="chart" style="font-size:13px;line-height:1.9;color:var(--ink2)">'
            f'<div style="font-size:11.5px;color:var(--ink3)">{esc(_s.get("country",""))}{_lang} · {esc(_s.get("year",""))} · '
            f'词：{esc(_s.get("lyricist",""))} · 曲：{esc(_s.get("composer",""))}{_singer}</div>{_audio}{_video}'
            f'<div style="font-size:12px;color:var(--ink3);margin-top:6px">歌词{_ex}</div>'
            f'<div style="font-size:13px;line-height:1.9">{_ly}</div>'
            f'<p style="font-size:12px;margin-top:8px"><b>背景：</b>{esc(_s.get("background",""))}</p>'
            f'<div style="font-size:11px;color:var(--ink3)">来源：{_srcs}</div></div>')

_cn_songs = [x for x in _songs if x.get("country") == "中国"]
_int_songs = [x for x in _songs if x.get("country") != "中国"]

def _slang(x):
    return x.get("lang") or ("汉语" if x.get("country") == "中国" else "")

def _song_item(x):
    _g = "中国" if x.get("country") == "中国" else "国际"
    _meta = " · ".join([p for p in [x.get("country", ""), x.get("year", ""), x.get("singer", "")] if p])
    _srch = " ".join([x.get("title", ""), x.get("country", ""), x.get("lang", "") or "", x.get("lyrics", ""), x.get("background", ""), x.get("singer", "")]).lower()
    return (f'<a class="song-item culture-row" href="song-{esc(x.get("id", ""))}.html" data-group="{esc(_g)}" data-country="{esc(x.get("country", ""))}" data-lang="{esc(_slang(x))}" data-search="{esc(_srch, quote=True)}">'
            f'<b>{esc(x.get("title", ""))}</b>'
            f'<span class="meta">{esc(_meta)}</span></a>')

_songs_langs = sorted({_slang(x) for x in _songs if _slang(x)})
_song_lang_opts = "".join(f'<option value="{esc(l)}">{esc(l)}</option>' for l in _songs_langs)

_songs_js = """<script>
(function(){
  function init(){
    var q = document.getElementById('songSearch');
    var items = Array.prototype.slice.call(document.querySelectorAll('.song-item'));
    if(!q || !items.length) return;
    var sel = document.getElementById('songLang');
    var cnt = document.getElementById('songCount');
    var chips = Array.prototype.slice.call(document.querySelectorAll('.song-chips .chip'));
    var curG = '全部';
    function apply(){
      var s = (q.value || '').trim().toLowerCase();
      var lang = sel ? sel.value : '全部';
      var n = 0, nc = 0, ni = 0;
      items.forEach(function(it){
        var g = it.getAttribute('data-group');
        var ok = (curG === '全部' || g === curG)
              && (lang === '全部' || (it.getAttribute('data-lang') || '') === lang)
              && (!s || ((it.getAttribute('data-search') || '') + ' ' + it.textContent).toLowerCase().indexOf(s) >= 0);
        it.style.display = ok ? '' : 'none';
        if(ok){ n++; if(g === '中国') nc++; else ni++; }
        var d = it.querySelector('details.fold-section');
        if(d){
          if(s || curG !== '全部' || lang !== '全部'){ if(ok) d.open = true; }
          else { d.open = d.dataset.defaultOpen === '1'; }
        }
      });
      var g1 = document.getElementById('grp-cn'), g2 = document.getElementById('grp-intl');
      if(g1) g1.style.display = nc ? '' : 'none';
      if(g2) g2.style.display = ni ? '' : 'none';
      var c1 = document.getElementById('cnt-cn'), c2 = document.getElementById('cnt-intl');
      if(c1) c1.textContent = nc + ' 首';
      if(c2) c2.textContent = ni + ' 首';
      if(cnt) cnt.textContent = '显示 ' + n + ' / ' + items.length + ' 首';
    }
    chips.forEach(function(c){
      c.addEventListener('click', function(){
        chips.forEach(function(x){ x.classList.remove('on'); });
        c.classList.add('on');
        curG = c.getAttribute('data-v');
        apply();
      });
    });
    q.addEventListener('input', apply);
    if(sel) sel.addEventListener('change', apply);
    var clr = document.getElementById('songClear');
    if(clr) clr.addEventListener('click', function(){
      q.value = ''; if(sel) sel.value = '全部'; curG = '全部';
      chips.forEach(function(x){ x.classList.toggle('on', x.getAttribute('data-v') === '全部'); });
      apply();
    });
    apply();
  }
  if(document.readyState === 'loading'){ window.addEventListener('load', init); } else { setTimeout(init, 0); }
})();
</script>"""

_poems = []
_poems_path = ROOT / "data" / "poems.json"
if _poems_path.exists():
    try:
        _poems = json.loads(_poems_path.read_text(encoding="utf-8")).get("poems", [])
    except Exception:
        _poems = []

def _poem_block(p):
    _txt = esc(p.get("text", "")).replace("\n", "<br>")
    return (f'<h3 style="font-size:17px;margin:16px 0 4px">{esc(p.get("title", ""))}</h3>'
            f'<div class="chart" style="font-size:13px;line-height:1.9;color:var(--ink2)">'
            f'<div style="font-size:11.5px;color:var(--ink3)">{esc(p.get("author", ""))}{(" · " + esc(p.get("year", ""))) if p.get("year") else ""}</div>'
            f'<div style="margin:8px 0;font-family:Georgia,\'Noto Serif SC\',serif;line-height:2.1">{_txt}</div>'
            f'<p style="font-size:12px;margin-top:6px"><b>背景：</b>{esc(p.get("background", ""))}</p></div>')

def _poem_row(p):
    _m = " · ".join([x for x in [p.get("author", ""), p.get("year", "")] if x])
    return (f'<a class="culture-row" href="poem-{esc(p.get("id", ""))}.html"><b>{esc(p.get("title", ""))}</b>'
            f'<span class="meta">{esc(_m)}</span></a>')

_poems_body = ('<p><a href="songs.html">← 返回革命文化</a></p>'
               '<div class="chart" style="font-size:13px;line-height:1.9;color:var(--ink2)">'
               f'<p><b>革命诗歌</b>：当前收录 {len(_poems)} 首，点击条目查看全文。</p>'
               '</div>'
               '<div class="culture-list">' + "".join(_poem_row(p) for p in _poems) + '</div>')

_culture_hub_body = f'''<div class="chart" style="font-size:13px;line-height:1.9;color:var(--ink2)">
<p>革命文化栏目收录革命文艺作品。点击下方板块进入子页面。</p>
</div>
<div class="entry-grid" style="margin-top:10px">
  <a class="entry" href="culture-songs.html"><b>革命歌曲</b><span>中国与国际革命歌曲 {len(_songs)} 首 · 可检索、可在线收听</span></a>
  <a class="entry" href="poems.html"><b>革命诗歌</b><span>{len(_poems)} 首 · 就义诗、囚歌、一句话等</span></a>
  <div class="entry" style="opacity:.6"><b>革命戏剧</b><span>筹备中</span></div>
  <div class="entry" style="opacity:.6"><b>革命小说</b><span>筹备中</span></div>
  <div class="entry" style="opacity:.6"><b>版画</b><span>筹备中</span></div>
  <div class="entry" style="opacity:.6"><b>电影</b><span>筹备中</span></div>
  <div class="entry" style="opacity:.6"><b>口号</b><span>筹备中</span></div>
</div>
'''

_songs_body = (
    '<p><a href="songs.html">← 返回革命文化</a></p>'
    '<div class="chart" style="font-size:13px;line-height:1.9;color:var(--ink2)">'
    + f'<p><b>革命歌曲</b>：目前收录各国工人运动与革命歌曲，共 <b>{len(_songs)}</b> 首 —— 中国歌曲 <b>{len(_cn_songs)}</b> 首、国际歌曲 <b>{len(_int_songs)}</b> 首。</p>'
    + '<p style="font-size:12px;color:var(--ink3)">歌词版本可能因流传而有差异；欢迎纠错补充：<a href="mailto:ok20090704@outlook.com" style="color:var(--blue)">ok20090704@outlook.com</a></p>'
    + '</div>'
    + '<div class="chart" style="font-size:13px;line-height:1.9;color:var(--ink2);margin-top:8px">'
    + '<div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">'
    + '<input id="songSearch" type="search" placeholder="搜索歌名、歌词、演唱者、背景、国家…" style="flex:1;min-width:170px;padding:8px 12px;border:1px solid var(--line);border-radius:10px;background:var(--card);color:var(--ink);font-size:13px">'
    + '<button class="btn" id="songClear" type="button">清除</button>'
    + '</div>'
    + '<div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-top:6px">'
    + '<span class="flab">范围</span>'
    + '<span class="song-chips chips"><button class="chip on" data-v="全部" type="button">全部</button><button class="chip" data-v="中国" type="button">中国</button><button class="chip" data-v="国际" type="button">国际</button></span>'
    + '<span class="flab">语种</span><select id="songLang" class="sel"><option value="全部">全部语种</option>' + _song_lang_opts + '</select>'
    + '<span id="songCount" style="font-size:11.5px;color:var(--ink3)"></span>'
    + '</div></div>'
    + '<div class="song-group" id="grp-cn"><h3 style="font-size:16px;margin:22px 0 8px">中国歌曲 · <span id="cnt-cn" style="font-size:12px;font-weight:400;color:var(--ink3)">' + str(len(_cn_songs)) + ' 首</span></h3>'
    + "".join(_song_item(x) for x in _cn_songs) + '</div>'
    + '<div class="song-group" id="grp-intl"><h3 style="font-size:16px;margin:22px 0 8px">国际歌曲 · <span id="cnt-intl" style="font-size:12px;font-weight:400;color:var(--ink3)">' + str(len(_int_songs)) + ' 首</span></h3>'
    + "".join(_song_item(x) for x in _int_songs) + '</div>'
    + _songs_js
)

_library_books = []
_library_doc = {}
_library_path = ROOT / "data" / "library.json"
if _library_path.exists():
    try:
        _library_doc = json.loads(_library_path.read_text(encoding="utf-8"))
        _library_books = _library_doc.get("books", [])
    except Exception:
        _library_books = []
_lib_rows = "".join(
    f'<div style="break-inside:avoid;margin:3px 0"><a href="{esc(b.get("file",""), quote=True)}" style="color:var(--blue);text-decoration:none">{esc(b.get("title",""))}</a> '
    f'<span style="color:var(--ink3);font-size:11px"> {esc(b.get("author",""))}{(" · " + esc(b.get("year",""))) if b.get("year") else ""}</span></div>'
    for b in _library_books)
_library_pdfs = []
_pdfs_path = ROOT / "data" / "pdfs.json"
if _pdfs_path.exists():
    try:
        _library_pdfs = json.loads(_pdfs_path.read_text(encoding="utf-8")).get("pdfs", [])
    except Exception:
        _library_pdfs = []
_pdf_rows = "".join(
    f'<div style="break-inside:avoid;margin:3px 0"><a href="pdf.html?file={esc(p.get("file",""), quote=True)}" style="color:var(--blue);text-decoration:none">{esc(p.get("title",""))}</a> '
    f'<span style="color:var(--ink3);font-size:11px"> {esc(p.get("author",""))}</span></div>'
    for p in _library_pdfs)
_library_body = f'''<h2>经典文献</h2>
<div class="chart" style="font-size:13px;line-height:1.9;color:var(--ink2)">
<p>收录马克思列宁主义、毛泽东思想经典著作，共 <b>{len(_library_books)}</b> 部全文、<b>{len(_library_pdfs)}</b> 份 PDF 原文；点标题可在站内阅读。</p>
<p style="font-size:12px;color:var(--ink3)">PDF 用站内阅读器打开；HTML 为整理文本。</p>
</div>
<h2>PDF 原文</h2>
<div class="chart" style="font-size:13px;line-height:1.8;column-width:320px;column-gap:20px">{_pdf_rows or "<p style='color:var(--ink3)'>PDF 整理中。</p>"}</div>
<h2>HTML 全文</h2>
<div class="chart" style="font-size:13px;line-height:1.8;column-width:320px;column-gap:20px">{_lib_rows or "<p style='color:var(--ink3)'>书目正在整理中。</p>"}</div>'''

_parties_doc = {}
_pp = ROOT / "data" / "parties.json"
if _pp.exists():
    try:
        _parties_doc = json.loads(_pp.read_text(encoding="utf-8"))
    except Exception:
        _parties_doc = {}
_pnews = sorted(_parties_doc.get("news", []), key=lambda x: x.get("date", ""), reverse=True)
_pplist = _parties_doc.get("parties", [])
_pnews_html = ""
for n in _pnews:
    _pnews_html += (f'<div class="chart" style="font-size:13px;line-height:1.8;color:var(--ink2);margin-bottom:6px">'
        f'<div style="font-size:11.5px;color:var(--ink3)">{esc(n.get("date",""))} · {esc(n.get("party",""))} · {esc(n.get("country",""))}</div>'
        f'<a href="{esc(n.get("url",""), quote=True)}" target="_blank" rel="noopener" style="color:var(--blue);font-weight:700;text-decoration:none">{esc(n.get("title",""))}</a>'
        f'<div style="margin-top:3px">{esc(n.get("summary",""))}</div>'
        f'<div style="font-size:11px;color:var(--ink3)">来源：{esc(n.get("source",""))}</div></div>')
_pp_html = ""
for _p in _pplist:
    _site = _p.get("site", "")
    _link = f' <a href="{esc(_site, quote=True)}" target="_blank" rel="noopener" style="color:var(--blue);font-size:11px">官网</a>' if _site else ""
    _pp_html += (f'<div style="break-inside:avoid;margin:3px 0"><b style="font-size:13px">{esc(_p.get("name",""))}</b> '
                 f'<span style="color:var(--ink3);font-size:11px">{esc(_p.get("abbr",""))} · {esc(_p.get("country",""))}</span>{_link}</div>')
_pc_items = []
_pc_path = ROOT / "data" / "parties_candidates.json"
if _pc_path.exists():
    try:
        _pc_items = sorted(json.loads(_pc_path.read_text(encoding="utf-8")).get("items", []),
                           key=lambda x: x.get("published", ""), reverse=True)[:40]
    except Exception:
        _pc_items = []
_pc_status = {}
_pcs_path = ROOT / "data" / "parties_status.json"
if _pcs_path.exists():
    try:
        _pc_status = json.loads(_pcs_path.read_text(encoding="utf-8"))
    except Exception:
        _pc_status = {}
def _pst_x(cid):
    _v = _pc_status.get(cid, "待核实")
    return _v.get("status", "待核实") if isinstance(_v, dict) else _v
_pc_n = sum(1 for _c in _pc_items if _pst_x(_c.get("id", "")) != "已驳回")
_pc_html = ""
for _c in _pc_items:
    _st = _pst_x(_c.get("id", ""))
    if _st == "已驳回":
        continue
    _col = "var(--green2)" if _st == "已确认" else "var(--red)"
    _pc_html += (f'<div style="margin:4px 0;font-size:12px;line-height:1.6"><span style="color:{_col};font-size:11px">[{esc(_st)}]</span> '
                 f'<a href="{esc(_c.get("link",""), quote=True)}" target="_blank" rel="noopener" style="color:var(--blue);text-decoration:none">{esc(_c.get("title",""))}</a> '
                 f'<span style="color:var(--ink3)">— {esc(_c.get("source",""))} · {esc(_c.get("published",""))}</span></div>')
_parties_overview_body = f'''<div class="chart" style="font-size:13px;line-height:1.9;color:var(--ink2)">
<p>{esc(_parties_doc.get("intro",""))}</p>
<p style="font-size:12px;color:var(--ink3)">内容来自各党官网与公开报道，持续更新。本栏目分为三个子栏目：</p>
</div>
<div class="entry-grid" style="margin-top:10px">
  <a class="entry" href="parties-news.html"><b>最新动态</b><span>{len(_pnews)} 条已整理动态</span></a>
  <a class="entry" href="parties-candidates.html"><b>待核实动态（自动采集）</b><span>{_pc_n} 条候选，待核实</span></a>
  <a class="entry" href="parties-list.html"><b>各国共产党与工人党（部分）</b><span>{len(_pplist)} 个政党名录</span></a>
</div>'''

_parties_news_body = f'''<p><a href="parties.html">← 返回国际共运</a></p>
<h2>最新动态</h2>
{_pnews_html or "<div class='chart'>暂无内容。</div>"}'''

_parties_cand_body = f'''<p><a href="parties.html">← 返回国际共运</a></p>
<h2>待核实动态（自动采集）</h2>
<div class="chart" style="font-size:12px;line-height:1.7;color:var(--ink2)">{_pc_html or "<p style='color:var(--ink3)'>暂无候选，等待采集。</p>"}</div>'''

_parties_list_body = f'''<p><a href="parties.html">← 返回国际共运</a></p>
<h2>各国共产党与工人党（部分）</h2>
<div class="chart" style="font-size:13px;line-height:1.8;column-width:320px;column-gap:20px">{_pp_html or "<p style='color:var(--ink3)'>整理中。</p>"}</div>'''


def _support_qr(fn, label):
    p = ROOT / "assets" / fn
    if p.exists():
        import hashlib
        hv = hashlib.md5(p.read_bytes()).hexdigest()[:8]
        return ('<div class="chart" style="text-align:center;margin:6px 0">'
                f'<div style="font-weight:700;font-size:14px;margin-bottom:6px">{esc(label)}</div>'
                f'<img src="assets/{fn}?v={hv}" loading="lazy" alt="{esc(label)} 打赏二维码" style="width:200px;max-width:70%;border-radius:10px;background:#fff;padding:6px">'
                f'<div style="font-size:11px;color:var(--ink3);margin-top:6px">自愿打赏 · 非付费内容</div></div>')
    return ('<div class="chart" style="text-align:center;font-size:12px;color:var(--ink3);margin:6px 0">'
            f'<b>{esc(label)}</b> 二维码待添加</div>')

_support_body = f'''<div class="chart" style="font-size:13px;line-height:1.9;color:var(--ink2)">
<p><b>支持风雷</b></p>
<p>风雷是一个个人维护、非商业性的资料整理站点，所有内容免费开放浏览。如果你觉得它对你有帮助，可以自愿打赏，支持网站运营（服务器、采集与维护等成本）。</p>
<p style="font-size:12px;color:var(--ink3)">打赏是完全自愿的捐赠，不是购买商品或付费内容，不附带任何回报、权限或版权授权。站内整理/转载的文献、歌曲、图片等版权归原作者或权利人所有，打赏不构成对这些内容的购买或授权。</p>
</div>
<div class="entry-grid" style="margin-top:8px">
{_support_qr("support-wechat.png", "微信支付")}
{_support_qr("support-alipay.png", "支付宝")}
</div>
<p style="font-size:12px;color:var(--ink3);margin-top:8px">如认为本站内容侵犯了你的权利，请通过 <a href="mailto:ok20090704@outlook.com" style="color:var(--blue)">ok20090704@outlook.com</a> 联系，我们会尽快处理（删除或更正）。</p>'''

_chlog_html = "".join(
    f'<b>{esc(x.get("v",""))}</b>{("（" + esc(x.get("d","")) + "）") if x.get("d") else ""}：{esc(x.get("t",""))}<br>\n'
    for x in _CHLOG.get("entries", []))
_about_body = f'''<h2>立场声明</h2>
<div class="chart" style="font-size:13px;line-height:1.9;color:var(--ink2)">
本站名为<b>风雷</b>，全称《风雷——全球工人学生斗争纪事与革命文献库》。<br>
本网站以马克思列宁主义为立场，用阶级分析的视角记录全球工人、学生与民众的斗争，关注雇佣劳动与资本的对立、教育与社会权利、反战与民族解放。事实条目只写可核验的公开报道并逐条附来源；立场性判断与评论另设栏目，不与事实混写。收录范围以工人、学生、农民、妇女、移民等劳动群众和进步民众的斗争为主；不收录右翼、极右翼、法西斯、种族主义、排外、反平权及宗教保守等反动集会与政治动员。
</div>
<h2>口径说明</h2>
<div class="chart" style="font-size:12.5px;line-height:1.9;color:var(--ink2)">
数据范围：{years[0]}–{years[-1]} 年，共 {total} 条事件记录（数据存于 data/{years[0]}.json 至 data/{years[-1]}.json）。以事件记录为单位，一条多国联合行动计 1 条（含 {reg_cnt["全球"]} 组跨国行动）；国家/地区数 {len(countries)} 个（含中国、中国台湾、中国香港、中国澳门，澳门 0 条）。<br>
日期与规模取自所附来源，未注明者为空白；主题、行动者归类为编表判断，未作独立核验。中国（含台港澳）仅收录规模 100 人以上、有公开报道可查证的行动。<br>
来源分「直接 / 相关 / 背景」三级，逐条附在事件卡片底部。收录标准：以工人、学生、农民、妇女、移民等劳动群众和进步民众的斗争（罢工、罢课、抗议、集会等）为主；不收录右翼、极右翼、法西斯、种族主义、排外、反平权及宗教保守等反动集会与政治动员（必要时仅作背景说明）。2020–2025 历史条目已补充部分直接/相关报道链接；目前仅 1 条（新西兰毛利权利抗议）仍只有背景来源。
</div>
<h2>快讯与审核</h2>
<div class="chart" style="font-size:12.5px;line-height:1.9;color:var(--ink2)">
「快讯」页展示自动采集的候选报道，来源包括 Google News RSS（中文关键词为主，并对新华社、人民网、央视网等官媒与澎湃、财新等进步媒体做站点定向）、工劳网 RSS、Telegram 公开频道（LabourStart、Huelga）以及各国工会站点检索。<br>
候选每 6 小时自动采集，未经核实，可能重复、失焦或误报；审核由编者负责，确认的会整理进「斗争纪事」事件库，并标为「已确认」；明显无关或重复的标「已驳回」。国际共运的候选动态也纳入同一审核流程。
</div>
<h2>国际共运</h2>
<div class="chart" style="font-size:12.5px;line-height:1.9;color:var(--ink2)">
「国际共运」栏目展示国外共产党和工人党的最新动态，目前收录 {len(_pnews)} 条经核实的动态和 {len(_pplist)} 个政党名录（附官网链接）；候选动态由自动采集进入「待核实动态」，经审核后写入正式列表。
</div>
<h2>经典文献与 PDF</h2>
<div class="chart" style="font-size:12.5px;line-height:1.9;color:var(--ink2)">
「经典文献」栏目收录 {len(_library_books)} 部著作全文（HTML）与 {len(_library_pdfs)} 份 PDF 原文，并提供站内 PDF 阅读器（连续滚动、滑动翻页、缩放、下载）。
</div>
<h2>引用</h2>
<div class="chart" style="font-size:12.5px;line-height:1.9;color:var(--ink2)">
<code>《{_name}》，{VERSION}，数据截至 {UPDATED}，{SITE_URL}</code><br>
引用具体条目时，请同时引用事件卡片底部所列原始报道。
</div>
<h2>修订日志</h2>
<div class="chart" style="font-size:12.5px;line-height:1.9;color:var(--ink2)">
{_chlog_html}
</div>
<h2>反馈</h2>
<div class="chart" style="font-size:12.5px;line-height:1.9;color:var(--ink2)">
反馈邮箱：<b>ok20090704@outlook.com</b>；请在邮件中写明条目编号（如 E128）、问题与来源链接。
</div>
<h2>支持本站</h2>
<div class="chart" style="font-size:12.5px;line-height:1.9;color:var(--ink2)">
本站免费开放、非商业运营。如愿意可<a href="support.html">自愿打赏支持网站运营 →</a>
</div>
<div class="tlnote">页首五人画像：OwcaGierka，CC0，Wikimedia Commons。毛体“风雷”使用草檀斋毛泽东字体渲染。</div>
'''

(ROOT / "data").mkdir(exist_ok=True)
(ROOT / "events.html").write_text(html, encoding="utf-8")
(ROOT / "index.html").write_text(_page(_name + " · 首页", "index.html", _index_body, sub=f"记录 {year_label} 年全球工人、学生与民众的斗争 · {total} 条事件 · {len(countries)} 个国家/地区 · {VERSION}"), encoding="utf-8")
(ROOT / "songs.html").write_text(_page("革命文化 · " + _name, "songs.html", _culture_hub_body, sub=f"革命歌曲 {len(_songs)} 首 · 革命诗歌 {len(_poems)} 首 · 更多板块筹备中", toolbar=False), encoding="utf-8")
(ROOT / "culture-songs.html").write_text(_page("革命歌曲 · 革命文化 · " + _name, "songs.html", _songs_body, sub=f"中国与国际革命歌曲 · {len(_songs)} 首", toolbar=False), encoding="utf-8")
(ROOT / "poems.html").write_text(_page("革命诗歌 · 革命文化 · " + _name, "songs.html", _poems_body, sub=f"革命文化 · 革命诗歌 · {len(_poems)} 首", toolbar=False), encoding="utf-8")
for _i, _x in enumerate(_songs):
    _pn = ""
    if _i > 0:
        _pn += f'<a href="song-{_songs[_i-1]["id"]}.html">← 上一首：{esc(_songs[_i-1]["title"])}</a>'
    if _i + 1 < len(_songs):
        _pn += (' · ' if _pn else '') + f'<a href="song-{_songs[_i+1]["id"]}.html">下一首：{esc(_songs[_i+1]["title"])} →</a>'
    _sdetail = ('<p><a href="culture-songs.html">← 返回革命歌曲</a></p>' + _song_block(_x)
                + (f'<p style="font-size:12.5px;margin-top:14px">{_pn}</p>' if _pn else ''))
    _st = _x.get("title", "")
    (ROOT / f'song-{_x["id"]}.html').write_text(_page(_st + " · 革命歌曲 · " + _name, "songs.html", _sdetail, sub=_x.get("country", ""), toolbar=False), encoding="utf-8")
for _i, _p in enumerate(_poems):
    _pn = ""
    if _i > 0:
        _pn += f'<a href="poem-{_poems[_i-1]["id"]}.html">← 上一首：{esc(_poems[_i-1]["title"])}</a>'
    if _i + 1 < len(_poems):
        _pn += (' · ' if _pn else '') + f'<a href="poem-{_poems[_i+1]["id"]}.html">下一首：{esc(_poems[_i+1]["title"])} →</a>'
    _pdetail = ('<p><a href="poems.html">← 返回革命诗歌</a></p>' + _poem_block(_p)
                + (f'<p style="font-size:12.5px;margin-top:14px">{_pn}</p>' if _pn else ''))
    _pt = _p.get("title", "")
    (ROOT / f'poem-{_p["id"]}.html').write_text(_page(_pt + " · 革命诗歌 · " + _name, "songs.html", _pdetail, sub=(_p.get("author", "") + " · " + _p.get("year", "")).strip(" ·"), toolbar=False), encoding="utf-8")

(ROOT / "commentary.html").write_text(_page("时事评论 · " + _name, "commentary.html", _commentary_body, sub="时事评论与声明", toolbar=False), encoding="utf-8")
_ny_path = ROOT / "data" / "commentary-2027-newyear.html"
if _ny_path.exists():
    _ny_html = '<p><a href="commentary.html">← 返回时事评论</a></p>' + _ny_path.read_text(encoding="utf-8")
    (ROOT / "commentary-2027-newyear.html").write_text(_page("二〇二七年新年献词 · 时事评论 · " + _name, "commentary.html", _ny_html, sub="时事评论 · 林长宜 · 2026-12-31"), encoding="utf-8")
(ROOT / "solidarity-cuba.html").write_text(_page("要古巴，不要美国！——声援古巴人民，谴责美帝国主义对古巴的军事打击", "commentary.html", _cuba_body, sub="时事评论 · 林长宜 · 2026-12-28"), encoding="utf-8")
(ROOT / "library.html").write_text(_page("经典文献 · " + _name, "library.html", _library_body, sub=f"{len(_library_books)} 部著作全文 · {len(_library_pdfs)} 份 PDF 原文 · 站内阅读"), encoding="utf-8")
(ROOT / "about.html").write_text(_page("关于 · " + _name, "about.html", _about_body, sub="关于本站 · 立场 · 口径 · 修订日志"), encoding="utf-8")
(ROOT / "support.html").write_text(_page("支持本站 · " + _name, "", _support_body, sub="自愿打赏 · 非商业性支持网站运营", toolbar=False), encoding="utf-8")
(ROOT / "parties.html").write_text(_page("国际共运 · " + _name, "parties.html", _parties_overview_body, sub=f"国外共产党与工人党动态 · {len(_pnews)} 条动态 · {len(_pplist)} 个政党名录", toolbar=False), encoding="utf-8")
(ROOT / "parties-news.html").write_text(_page("最新动态 · 国际共运 · " + _name, "parties.html", _parties_news_body, sub=f"国际共运 · 最新动态 · {len(_pnews)} 条"), encoding="utf-8")
_snc_path = ROOT / "data" / "solidnet-cuba.html"
if _snc_path.exists():
    _snc_html = '<p><a href="parties-news.html">← 返回最新动态</a></p>' + _snc_path.read_text(encoding="utf-8")
    (ROOT / "parties-solidnet-cuba.html").write_text(_page("共产党和工人党联合声明：不许干涉古巴！人民必胜！ · 国际共运 · " + _name, "parties.html", _snc_html, sub="国际共运 · SolidNet 联合声明 · 2026-12-21"), encoding="utf-8")
(ROOT / "parties-candidates.html").write_text(_page("待核实动态 · 国际共运 · " + _name, "parties.html", _parties_cand_body, sub=f"国际共运 · 待核实动态（自动采集） · {_pc_n} 条"), encoding="utf-8")
(ROOT / "parties-list.html").write_text(_page("各国共产党与工人党 · 国际共运 · " + _name, "parties.html", _parties_list_body, sub=f"国际共运 · 各国共产党与工人党（部分） · {len(_pplist)} 个"), encoding="utf-8")

# ================= 事件详情页 =================
def _detail_page(e):
    srcs = "".join(
        f'<li><a href="{esc(x.get("url",""), quote=True)}" target="_blank" rel="noopener">{esc(x.get("pub",""))}：{esc(x.get("title",""))}</a> '
        f'<span style="color:var(--ink3)">· {esc(x.get("date",""))} · {esc(x.get("kind",""))}'
        f'{" · " + esc(x.get("match","")) if x.get("match") else ""}</span></li>'
        for x in e.get("srcs", []))
    media = e.get("media") or []
    media_html = ""
    if media:
        figs = []
        for m in media:
            u = m.get("url", "") if isinstance(m, dict) else str(m)
            cap = m.get("caption", "") if isinstance(m, dict) else ""
            credit = m.get("credit", "") if isinstance(m, dict) else ""
            figs.append(f'<figure style="margin:12px 0"><img src="{esc(u, quote=True)}" alt="{esc(cap)}" loading="lazy" '
                        f'style="max-width:100%;border-radius:10px"><figcaption style="font-size:11px;color:var(--ink3);margin-top:4px">'
                        f'{esc(cap)}{" · " + esc(credit) if credit else ""}</figcaption></figure>')
        media_html = '<h2>图片</h2><div class="chart">' + "".join(figs) + "</div>"
    rel = related_for(e["id"])
    rel_html = "".join(f'<li><a href="e{events[j]["id"]}.html">{esc(events[j]["t"])}</a> <span style="color:var(--ink3)">· {esc(events[j]["c"])}</span></li>' for j in rel)
    tags = " ".join(f'<span class="tag">{esc(t)}</span>' for t in e.get("th", []))
    meta = []
    if e.get("date"): meta.append("日期：" + e["date"])
    if e.get("st"): meta.append("规模：" + e["st"])
    meta.append("行动者：" + e.get("a", "") + "主导")
    return f'''<div class="chart" style="font-size:13px;line-height:1.9;color:var(--ink2)">
<p><a href="events.html#e{ e["id"] }">← 返回斗争纪事</a></p>
<h2 style="margin:4px 0 6px">{esc(e["t"])}</h2>
<p style="color:var(--ink)">{esc(e["c"])} · {esc(e["r"])} · {" · ".join(esc(x) for x in meta)}</p>
<p>{esc(e["d"])}</p>
<div class="tags">{tags}</div>
</div>
{media_html}
<h2>来源</h2>
<div class="chart"><ul style="font-size:12px;line-height:1.9;color:var(--ink2)">{srcs or "<li>暂无来源</li>"}</ul>{('<p style="font-size:12px;color:var(--ink3);margin-top:6px">本条目前仅有背景来源（百科/追踪数据库），尚未补充直接报道。</p>' if (e.get("srcs") and all(x.get("match") == "背景" for x in e["srcs"])) else "")}<p style="font-size:11.5px;color:var(--ink3);margin-top:4px">来源标记：{SRC_LEGEND} · 来源核验：{SRC_CHECKED}</p></div>
<h2>相关事件</h2>
<div class="chart"><ul class="plainlist">{rel_html or "<li>暂无</li>"}</ul></div>'''

for _e in events:
    (ROOT / f"e{_e['id']}.html").write_text(
        _page(f'{_e["t"]} · {_name}', "events.html", _detail_page(_e),
              desc=(_e.get("d") or SITE_DESC), path=f"e{_e['id']}.html",
              sub=f'{_e.get("date") or ""} · {_e.get("c","")} · 事件详情'), encoding="utf-8")

# 快讯（待核实候选 + 审核状态）
_cand_path = ROOT / "data" / "candidates" / "latest.json"
_status_path = ROOT / "data" / "candidates" / "status.json"
_cand = {"items": [], "count": 0, "fetched_at": "", "source": ""}
if _cand_path.exists():
    try:
        _cand = json.loads(_cand_path.read_text(encoding="utf-8"))
    except Exception:
        pass
_status = {}
if _status_path.exists():
    try:
        _status = json.loads(_status_path.read_text(encoding="utf-8"))
    except Exception:
        pass
def _cst(it):
    return (_status.get(it.get("id", ""), {}) or {}).get("status") or it.get("status") or "待核实"
def _cli(it):
    st = _cst(it)
    col = "var(--green2)" if st == "已确认" else ("var(--ink3)" if st == "已驳回" else "var(--red)")
    return (f'<li><span style="color:{col};font-size:11px">[{esc(st)}]</span> '
            f'<a href="{esc(it.get("link",""), quote=True)}" target="_blank" rel="noopener">{esc(it.get("title",""))}</a> '
            f'<span style="color:var(--ink3)">— {esc(it.get("source",""))}{(" · " + it.get("tag")) if it.get("tag") else ""} · {esc(it.get("published",""))} · <code>{esc(it.get("id",""))}</code></span></li>')
_zh_items = [it for it in _cand.get("items", []) if it.get("lang") == "zh" and _cst(it) != "已驳回"]
_fo_items = [it for it in _cand.get("items", []) if it.get("lang") != "zh" and _cst(it) != "已驳回"]
_zh_items.sort(key=lambda x: x.get("published", ""), reverse=True)
_fo_items.sort(key=lambda x: x.get("published", ""), reverse=True)
_zh_rows = "".join(_cli(it) for it in _zh_items[:150])
_fo_rows = "".join(_cli(it) for it in _fo_items[:120])
_conf_items = [v for v in _status.values() if (v or {}).get("status") == "已确认"]
_conf_rows = "".join(
    f'<li><a href="{esc(v.get("link",""), quote=True)}" target="_blank" rel="noopener">{esc(v.get("title",""))}</a> '
    f'<span style="color:var(--ink3)">— {esc(v.get("source",""))}</span></li>' for v in _conf_items[:60])
_flash_body = f'''<h2>快讯 · 待核实</h2>
<div class="chart" style="font-size:12.5px;line-height:1.9;color:var(--ink2)">
<p><b>自动采集的候选报道，由编者审核后整理</b>：可能重复、失焦或误报。中文候选优先展示，外语候选折叠在下方（未翻译）。</p>
<p>采集时间：{esc(_cand.get("fetched_at",""))} · 来源：{esc(_cand.get("source",""))} · 共 {_cand.get("count",0)} 条（中文 {len(_zh_items)} / 外语 {len(_fo_items)}）</p>

</div>
<h2>中文候选</h2>
<div class="chart">{("<ol class='plainlist'>" + _zh_rows + "</ol>") if _zh_rows else "<p style='font-size:12.5px;color:var(--ink3)'>暂无中文候选。</p>"}</div>
<details class="chart" style="margin-top:10px"><summary style="cursor:pointer;font-size:12.5px;color:var(--muted)">外语候选（{len(_fo_items)} 条，未翻译，点击展开）</summary>
{(("<ol class='plainlist'>" + _fo_rows + "</ol>") if _fo_rows else "<p style='font-size:12.5px;color:var(--ink3)'>暂无。</p>")}
</details>
<h2>已确认（待整理进事件库）</h2>
<div class="chart">{("<ol class='plainlist'>" + _conf_rows + "</ol>") if _conf_rows else "<p style='font-size:12.5px;color:var(--ink3)'>暂无已确认条目。</p>"}</div>'''
(ROOT / "flash.html").write_text(_page("快讯 · " + _name, "flash.html", _flash_body, sub="自动采集的候选快讯 · 中文优先 · 经编者审核后整理"), encoding="utf-8")

if len(data_files) == 1 and data_files[0].name == "2026.json":
    data_files[0].write_text(json.dumps(site_data, ensure_ascii=False, indent=1), encoding="utf-8")
_stats = {"total": total, "countries": len(countries), "worker": act_cnt["工人"],
          "student": act_cnt["学生"], "citizen": act_cnt["公民"],
          "region_count": n_regions, "operations": reg_cnt.get("全球", 0), "updated": UPDATED}
(ROOT / "data" / "stats.json").write_text(json.dumps(_stats, ensure_ascii=False, indent=1), encoding="utf-8")

# ---------- sitemap / robots / RSS / 404 ----------
import xml.sax.saxutils as _sx
import datetime as _dt, email.utils as _eu, re as _re

def _x(t):
    return _sx.escape(str(t), {'"': '&quot;'})

def _rfc(d):
    try:
        dt = _dt.datetime.strptime(d, "%Y-%m-%d")
        return _eu.format_datetime(dt.replace(tzinfo=_dt.timezone.utc))
    except Exception:
        return ""

_sm = [SITE_URL + p for p in ["index.html", "events.html", "flash.html", "parties.html", "parties-news.html", "parties-candidates.html", "parties-list.html", "parties-solidnet-cuba.html", "songs.html", "culture-songs.html", "poems.html", "library.html", "about.html", "support.html", "solidarity-cuba.html", "commentary.html", "commentary-2027-newyear.html", "pdf.html"]]
_sm += [SITE_URL + f"e{e['id']}.html" for e in events]
_sm += [SITE_URL + f"song-{x['id']}.html" for x in _songs]
_sm += [SITE_URL + f"poem-{p['id']}.html" for p in _poems]
for _b in _library_books:
    _f = _b.get("file", "")
    if _f.endswith(".html"):
        _sm.append(SITE_URL + _f)
_seen = set(); _sm2 = []
for _u in _sm:
    if _u not in _seen:
        _seen.add(_u); _sm2.append(_u)
_xu = "\n".join('  <url><loc>' + _x(u) + '</loc><lastmod>' + UPDATED + '</lastmod></url>' for u in _sm2)
(ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + _xu + '\n</urlset>\n', encoding="utf-8")
(ROOT / "robots.txt").write_text("User-agent: *\nAllow: /\nSitemap: " + SITE_URL + "sitemap.xml\n", encoding="utf-8")

_rss = []
for _e in sorted([x for x in events if x.get("date")], key=lambda x: x["date"], reverse=True)[:60]:
    _link = SITE_URL + f"e{_e['id']}.html"
    _desc = (str(_e.get("c", "")) + " · " + str(_e.get("date", "")) + "。" + str(_e.get("d", "")))
    _rss.append("    <item>\n      <title>" + _x(_e["t"]) + "</title>\n      <link>" + _x(_link) + "</link>\n      <guid isPermaLink=\"true\">" + _x(_link) + "</guid>\n      <pubDate>" + _rfc(_e.get("date", "")) + "</pubDate>\n      <description>" + _x(_desc) + "</description>\n    </item>")
_rfeed = ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0">\n  <channel>\n    <title>' + _x(SITE_NAME) + '</title>\n    <link>' + _x(SITE_URL) + '</link>\n    <description>' + _x(SITE_DESC) + '</description>\n    <language>zh-CN</language>\n    <lastBuildDate>' + _rfc(UPDATED) + '</lastBuildDate>\n' + "\n".join(_rss) + '\n  </channel>\n</rss>\n')
(ROOT / "feed.xml").write_text(_rfeed, encoding="utf-8")

_b404 = '<div class="chart" style="font-size:13px;line-height:1.9;color:var(--ink2)"><h2>404 · 页面不存在</h2><p>你要找的页面不存在，可能已移动或删除。</p><p><a href="index.html">返回首页</a> · <a href="events.html">斗争纪事</a> · <a href="songs.html">红色歌曲</a> · <a href="library.html">经典文献</a></p></div>'
_h404 = _page("404 · " + _name, "", _b404, sub="页面不存在")
def _abs(m):
    val = m.group(2)
    if val.startswith(("#", "http", "mailto:", "data:", "//")):
        return m.group(0)
    return m.group(1) + '="' + SITE_URL + val + '"'
_h404 = _re.sub(r'(href|src)="([^"]*)"', _abs, _h404)
(ROOT / "404.html").write_text(_h404, encoding="utf-8")

print("site written", len(html), "events", len(events), "pages: index/events/songs/library/about")
