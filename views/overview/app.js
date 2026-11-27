const bridge = window.AstrBotPluginView;
const $ = (id) => document.getElementById(id);
let latest = null;

function t(key, fallback) {
  return typeof bridge?.t === "function" ? bridge.t(key, fallback) : fallback;
}

function banner(message) {
  const node = $("banner");
  if (!message) {
    node.hidden = true;
    return;
  }
  node.textContent = message;
  node.hidden = false;
}

function renderLabels() {
  $("heading").textContent = t("views.overview.title", "数据概览");
  $("subtitle").textContent = t("views.overview.subtitle", "Galgame 冷知识插件运行状态");
  $("refresh").textContent = t("views.overview.refresh", "刷新");
}

function renderStats(data) {
  latest = data;
  $("version").textContent = data.version || "v2.1.0";
  const cards = [
    [t("views.overview.total", "知识总数"), data.total],
    [t("views.overview.enabled", "已启用"), data.enabled],
    [t("views.overview.pushes", "累计抽出"), data.total_pushes],
    [t("views.overview.targets", "推送目标"), data.targets],
  ];
  $("stats").innerHTML = cards
    .map(([label, value]) => `<div class="stat"><div class="label">${label}</div><div class="value">${value}</div></div>`)
    .join("");

  const schedule = [
    [t("views.overview.schedule", "推送计划"), data.push_enabled ? t("views.overview.on", "已启用") : t("views.overview.off", "未启用")],
    [t("views.overview.time", "推送时间"), `${data.push_time || "08:00"} (${data.timezone || "Asia/Shanghai"})`],
    [t("views.overview.last", "上次推送"), data.last_push_date || "-"],
    [t("views.overview.apis", "Web 接口"), String(data.web_apis ?? 0)],
  ];
  $("schedule").innerHTML = schedule
    .map(([k, v]) => `<span class="k">${k}</span><span>${v}</span>`)
    .join("");

  const recent = data.recent || [];
  $("recent").innerHTML = recent.length
    ? recent
        .map((item) => `<div class="row"><span class="main">${t("views.overview.item", "编号")} #${String(item.id).padStart(3, "0")}</span><span class="meta">${item.date || ""}</span></div>`)
        .join("")
    : `<div class="empty">${t("views.overview.no_recent", "暂无推送记录")}</div>`;

  const top = data.top || [];
  $("top").innerHTML = top.length
    ? top
        .map((item) => `<div class="row"><span class="main">#${String(item.id).padStart(3, "0")}</span><span class="meta">${item.push_count} ${t("views.overview.times", "次")}</span></div>`)
        .join("")
    : `<div class="empty">${t("views.overview.no_data", "暂无数据")}</div>`;
}

async function load() {
  banner("");
  try {
    renderStats(await bridge.apiGet("stats"));
  } catch (error) {
    banner(error.message || String(error));
  }
}

async function preview() {
  try {
    const page = latest?.total ? Math.floor(Math.random() * latest.total) + 1 : 1;
    const result = await bridge.apiGet("preview", { page });
    $("preview").textContent = result.text || "";
  } catch (error) {
    banner(error.message || String(error));
  }
}

if (!bridge) {
  document.body.textContent = "当前 AstrBot 版本不支持插件视图 bridge。";
} else {
  await bridge.ready();
  renderLabels();
  bridge.onContext(renderLabels);
  $("refresh").addEventListener("click", load);
  $("preview-btn").addEventListener("click", preview);
  await load();
}
