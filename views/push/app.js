const bridge = window.AstrBotPluginView;
const $ = (id) => document.getElementById(id);
let targets = [];

function t(key, fallback) {
  return typeof bridge?.t === "function" ? bridge.t(key, fallback) : fallback;
}

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[c]);
}

function banner(message) {
  const node = $("banner");
  node.hidden = !message;
  if (message) node.textContent = message;
}

function renderLabels() {
  $("heading").textContent = t("views.push.title", "推送目标");
  $("subtitle").textContent = t("views.push.subtitle", "管理每日 08:00 冷知识推送的会话");
  $("refresh").textContent = t("views.push.refresh", "刷新");
  $("add-title").textContent = t("views.push.add", "添加会话");
  $("add-btn").textContent = t("views.push.add_btn", "添加");
  $("list-title").textContent = t("views.push.list", "已配置目标");
  $("test-first").textContent = t("views.push.test", "测试发送");
}

function render() {
  $("targets").innerHTML = targets.length
    ? targets
        .map((item, index) => `<div class="target">
          <div class="info">
            <span class="platform">${esc(item.platform)}</span>
            <div class="umo">${esc(item.umo)}</div>
          </div>
          <div class="actions">
            <button class="btn small" data-act="test" data-index="${index}">发送测试</button>
            <button class="btn small danger" data-act="remove" data-index="${index}">移除</button>
          </div>
        </div>`)
        .join("")
    : `<div class="empty">${t("views.push.empty", "尚无推送目标")}</div>`;
}

async function load() {
  banner("");
  try {
    const data = await bridge.apiGet("targets");
    targets = data.targets || [];
    render();
  } catch (error) {
    banner(error.message || String(error));
  }
}

async function add() {
  const umo = $("new-target").value.trim();
  if (!umo) {
    banner("请输入会话标识");
    return;
  }
  try {
    await bridge.apiPost("targets/add", { umo });
    $("new-target").value = "";
    await load();
  } catch (error) {
    banner(error.message || String(error));
  }
}

async function sendTest(umo) {
  try {
    await bridge.apiPost("targets/test", { umo });
    banner("");
  } catch (error) {
    banner(error.message || String(error));
  }
}

$("targets").addEventListener("click", async (event) => {
  const button = event.target.closest("button[data-act]");
  if (!button) return;
  const item = targets[Number(button.dataset.index)];
  if (!item) return;
  if (button.dataset.act === "test") {
    await sendTest(item.umo);
  } else if (button.dataset.act === "remove") {
    if (!window.confirm("确认移除该推送目标？")) return;
    try {
      await bridge.apiPost("targets/remove", { umo: item.umo });
      await load();
    } catch (error) {
      banner(error.message || String(error));
    }
  }
});

$("test-first").addEventListener("click", () => {
  if (!targets.length) {
    banner("请先添加推送目标");
    return;
  }
  sendTest(targets[0].umo);
});

if (!bridge) {
  document.body.textContent = "当前 AstrBot 版本不支持插件视图 bridge。";
} else {
  await bridge.ready();
  renderLabels();
  bridge.onContext(renderLabels);
  $("refresh").addEventListener("click", load);
  $("add-btn").addEventListener("click", add);
  $("new-target").addEventListener("keydown", (event) => { if (event.key === "Enter") add(); });
  await load();
}
