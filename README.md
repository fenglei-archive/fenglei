# 全球工人学生斗争纪事与革命文献库

静态网站：https://fenglei-archive.github.io/protest-atlas/  
镜像：https://protest-atlas-2026.deed.page/

## 结构

```
index.html                首页（栏目入口 + 最新记录）
events.html               斗争纪事（筛选、地图、时间线、事件卡片）
songs.html                红色歌曲（筹备中）
library.html              经典文献（筹备中）
about.html                立场声明 / 口径 / 引用 / 修订
assets/                   页首画像等静态资源
og.png / atlas.png        社交预览图与信息图
data/2026.json            结构化数据（148 条事件）
src/build_site.py         构建脚本：读 data/2026.json → 生成 index.html
src/data.py enrich.py     数据模块（旧版数据源，构建时若 data/2026.json 不存在则回退使用）
src/countries-110m.json   世界地图基础数据
src/qr.png                分享二维码
.github/workflows/build.yml   自动构建工作流
```

## 自动构建

- 修改 `data/2026.json`（或 `src/` 下文件）并提交到 `main` 分支
- GitHub Actions 会自动运行 `python src/build_site.py`
- 生成新的 `index.html` 并自动提交回仓库，GitHub Pages 随即重新发布
- 也可以在 Actions 页面手动点 **rebuild-site → Run workflow**

本地构建：

```bash
python3 src/build_site.py
```

## 数据说明

- 事件依据公开报道整理，未作独立核验；主题与行动者归类为编表判断
- 每条事件附来源链接与「直接 / 相关 / 背景」匹配度
- 反馈邮箱：ok20090704@outlook.com

## 许可

- 页面/代码：MIT
- 数据：CC BY-SA 4.0
- 被引用报道的版权归原发布者
