// protest-atlas 采集定时触发 Worker
// 每 6 小时调用 GitHub Actions workflow_dispatch 触发 collect-candidates
const DEFAULTS = { owner: "fenglei-archive", repo: "protest-atlas", workflow: "collect.yml", ref: "main" };

async function dispatch(env) {
  const owner = env.GH_OWNER || DEFAULTS.owner;
  const repo = env.GH_REPO || DEFAULTS.repo;
  const workflow = env.GH_WORKFLOW || DEFAULTS.workflow;
  const ref = env.GH_REF || DEFAULTS.ref;
  const url = "https://api.github.com/repos/" + owner + "/" + repo + "/actions/workflows/" + encodeURIComponent(workflow) + "/dispatches";
  const res = await fetch(url, {
    method: "POST",
    headers: {
      "Authorization": "Bearer " + env.GH_TOKEN,
      "Accept": "application/vnd.github+json",
      "User-Agent": "protest-atlas-cron",
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ ref: ref }),
  });
  const text = await res.text();
  console.log("workflow_dispatch", workflow, res.status, text.slice(0, 200));
  return res.status;
}

export default {
  async scheduled(controller, env, ctx) {
    await dispatch(env);
  },
  async fetch(request, env) {
    return new Response("protest-atlas collect cron worker OK; runs on schedule\n", {
      status: 200,
      headers: { "content-type": "text/plain; charset=utf-8" },
    });
  },
};
