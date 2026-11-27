const bridge = window.AstrBotPluginView;
const $ = (id) => document.getElementById(id);

function t(key, fallback) {
  return typeof bridge?.t === "function" ? bridge.t(key, fallback) : fallback;
}

function banner(message) {
  const node = $("banner");
  node.hidden = !message;
  if (message) node.textContent = message;
}

function renderLabels() {
  $("heading").textContent = t("views.settings.title", "插件设置");
  $("subtitle").textContent = t("views.settings.subtitle", "管理员、推送时间与消息样式");
  $("save").textContent = t("views.settings.save", "保存设置");
}

function apply(data) {
  $("admin-ids").value = (data.admin_ids || []).join("\n");
  $("push-enabled").checked = !!data.push_enabled;
  $("push-time").value = data.push_time || "08:00";
  $("push-timezone").value = data.push_timezone || "Asia/Shanghai";
  $("avoid-repeat").checked = data.avoid_repeat !== false;
  $("reply-style").value = data.reply_style || "classic";
}

async function load() {
  banner("");
  $("ok").hidden = true;
  try {
    apply(await bridge.apiGet("settings"));
  } catch (error) {
    banner(error.message || String(error));
  }
}

async function save() {
  banner("");
  $("ok").hidden = true;
  const admins = $("admin-ids").value
    .replace(/，/g, ",")
    .split(/[\n,]/)
    .map((item) => item.trim())
    .filter(Boolean);
  const payload = {
    admin_ids: admins,
    push_enabled: $("push-enabled").checked,
    push_time: $("push-time").value || "08:00",
    push_timezone: $("push-timezone").value,
    avoid_repeat: $("avoid-repeat").checked,
    reply_style: $("reply-style").value,
  };
  try {
    await bridge.apiPost("settings/save", payload);
    $("ok").hidden = false;
  } catch (error) {
    banner(error.message || String(error));
  }
}

async function refreshPreview() {
  try {
    const result = await bridge.apiGet("preview", { style: $("reply-style").value });
    $("preview").textContent = result.text || "";
  } catch (error) {
    banner(error.message || String(error));
  }
}

$("reply-style").addEventListener("change", refreshPreview);

if (!bridge) {
  document.body.textContent = "当前 AstrBot 版本不支持插件视图 bridge。";
} else {
  await bridge.ready();
  renderLabels();
  bridge.onContext(renderLabels);
  $("save").addEventListener("click", save);
  await load();
  await refreshPreview();
}
