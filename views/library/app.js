const bridge = window.AstrBotPluginView;
const $ = (id) => document.getElementById(id);
let page = 1;
let maxPage = 1;
let keyword = "";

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
  $("heading").textContent = t("views.library.title", "知识库管理");
  $("subtitle").textContent = t("views.library.subtitle", "搜索、新增、编辑与启停冷知识");
  $("refresh").textContent = t("views.library.refresh", "刷新");
  $("search-title").textContent = t("views.library.search", "搜索");
  $("add-title").textContent = t("views.library.add", "新增冷知识");
  $("add-btn").textContent = t("views.library.add_btn", "添加");
}

function sourceHtml(value) {
  const text = esc(value);
  const matched = String(value ?? "").match(/(https?:\/\/\S+)/);
  return matched
    ? `<a href="${esc(matched[1])}" target="_blank" rel="noopener">${text}</a>`
    : text;
}

function render(data) {
  maxPage = data.max_page || 1;
  page = data.page || 1;
  $("count").textContent = `${data.total} 条`;
  $("page-info").textContent = `${page} / ${maxPage}`;
  $("prev").disabled = page <= 1;
  $("next").disabled = page >= maxPage;
  $("rows").innerHTML = data.items
    .map((item) => {
      const enabled = item.enabled !== false;
      return `<tr>
        <td>#${String(item.id).padStart(3, "0")}</td>
        <td class="content">${esc(item.content)}</td>
        <td class="source">${sourceHtml(item.source)}</td>
        <td>${item.push_count}</td>
        <td><span class="tag ${enabled ? "" : "off"}">${enabled ? "启用" : "停用"}</span></td>
        <td><div class="actions">
          <button class="btn small" data-act="edit" data-id="${item.id}">编辑</button>
          <button class="btn small" data-act="toggle" data-id="${item.id}" data-enabled="${enabled}">${enabled ? "停用" : "启用"}</button>
          <button class="btn small danger" data-act="delete" data-id="${item.id}">删除</button>
        </div></td>
      </tr>`;
    })
    .join("") || `<tr><td colspan="6">没有匹配的记录</td></tr>`;
}

async function load() {
  banner("");
  try {
    render(await bridge.apiGet("items", { page, page_size: 10, q: keyword }));
  } catch (error) {
    banner(error.message || String(error));
  }
}

async function add() {
  const content = $("new-content").value.trim();
  const source = $("new-source").value.trim();
  if (content.length < 5) {
    banner("正文至少需要 5 个字符");
    return;
  }
  try {
    await bridge.apiPost("items/add", { content, source });
    $("new-content").value = "";
    $("new-source").value = "";
    page = 1;
    await load();
  } catch (error) {
    banner(error.message || String(error));
  }
}

async function update(id, payload) {
  try {
    await bridge.apiPost("items/update", { id, ...payload });
    await load();
  } catch (error) {
    banner(error.message || String(error));
  }
}

$("rows").addEventListener("click", async (event) => {
  const button = event.target.closest("button[data-act]");
  if (!button) return;
  const id = Number(button.dataset.id);
  const action = button.dataset.act;
  if (action === "toggle") {
    await update(id, { enabled: button.dataset.enabled !== "true" });
  } else if (action === "delete") {
    if (!window.confirm(`确认删除 #${id}？`)) return;
    try {
      await bridge.apiPost("items/delete", { id });
      await load();
    } catch (error) {
      banner(error.message || String(error));
    }
  } else if (action === "edit") {
    const row = button.closest("tr");
    $("edit-id").value = String(id);
    $("edit-content").value = row.children[1].textContent;
    $("edit-source").value = row.children[2].textContent;
    $("editor").returnValue = "";
    $("editor").showModal();
  }
});

$("editor").addEventListener("close", async () => {
  if ($("editor").returnValue !== "save") return;
  const id = Number($("edit-id").value);
  await update(id, {
    content: $("edit-content").value.trim(),
    source: $("edit-source").value.trim(),
  });
});

if (!bridge) {
  document.body.textContent = "当前 AstrBot 版本不支持插件视图 bridge。";
} else {
  await bridge.ready();
  renderLabels();
  bridge.onContext(renderLabels);
  $("refresh").addEventListener("click", load);
  $("search-btn").addEventListener("click", () => { keyword = $("keyword").value.trim(); page = 1; load(); });
  $("clear-btn").addEventListener("click", () => { keyword = ""; $("keyword").value = ""; page = 1; load(); });
  $("keyword").addEventListener("keydown", (event) => { if (event.key === "Enter") $("search-btn").click(); });
  $("add-btn").addEventListener("click", add);
  $("prev").addEventListener("click", () => { if (page > 1) { page -= 1; load(); } });
  $("next").addEventListener("click", () => { if (page < maxPage) { page += 1; load(); } });
  await load();
}
