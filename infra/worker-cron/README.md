# 采集定时触发 Worker（Cloudflare Cron）

替代“外部定时 App 触发”：每 6 小时（UTC 01/07/13/19 → 北京时间 09/15/21/03）调用 GitHub Actions 的 `workflow_dispatch` 触发 `collect-candidates`（collect.yml）。

## 部署方式 A：Cloudflare 后台（最简单）

1. 打开 dash.cloudflare.com → 左侧 **Workers 和 Pages**（Workers & Pages）
2. **创建** → **创建 Worker** → 名字填 `protest-atlas-collect-cron` → 部署
3. 进入该 Worker → **编辑代码**，把本目录 `worker.js` 的内容整个粘贴进去 → 部署
4. 该 Worker → **设置** → **变量和机密** → 添加机密：
   - 名称：`GH_TOKEN`
   - 值：GitHub 令牌（权限：仓库 `fenglei-archive/protest-atlas` 的 **Actions: Read and write**；也可用 fine-grained PAT，只授权这个仓库）
5. 该 Worker → **设置** → **触发事件** → **Cron 触发器** → 添加：
   ```
   0 1,7,13,19 * * *
   ```
6. 验证：Cloudflare Worker 的日志里应出现 `workflow_dispatch collect.yml 204`；GitHub Actions 的 collect-candidates 里会出现由 `workflow_dispatch` 触发的运行。

## 部署方式 B：wrangler

```bash
npm install -g wrangler
wrangler login
wrangler deploy
wrangler secret put GH_TOKEN
```

`wrangler.toml` 里已写好 `[triggers] crons = ["0 1,7,13,19 * * *"]`。

## 用 API 令牌自动部署（可选）

如果要用 API 令牌让脚本直接部署，令牌需要权限：

- 账户 → **Workers 脚本**（Workers Scripts）→ **编辑**（Edit）
- 账户 → **账户设置**（Account Settings）→ **读取**（用于读取账户信息）

环境变量：`GH_OWNER`（默认 `fenglei-archive`）、`GH_REPO`（默认 `protest-atlas`）、`GH_WORKFLOW`（默认 `collect.yml`）、`GH_REF`（默认 `main`）都可在 Worker 变量里覆盖。

## 说明

- 部署并验证成功后，可以把 `collect.yml` 里的 `on.schedule` 去掉（避免和 Worker 重复触发），`collect-backup.yml` 也一并去掉 schedule 或保留作手动备份。
- 这个 Worker 只做“触发”，真正采集仍由 GitHub Actions 执行。
