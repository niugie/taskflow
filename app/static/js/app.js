const API = "/api/v1";
const TOKEN_KEY = "taskflow_token";
const USER_KEY = "taskflow_user";

let currentProject = null;
let currentTask = null;
let searchQuery = "";
let searchTimer = null;
let ws = null;

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

function setSession(token, user) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

function clearSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

function showToast(msg, isError = false) {
  const el = $("#toast");
  el.textContent = msg;
  el.classList.toggle("error", isError);
  el.classList.remove("hidden");
  setTimeout(() => el.classList.add("hidden"), 3000);
}

async function api(path, options = {}) {
  const headers = { "Content-Type": "application/json", ...options.headers };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  const res = await fetch(`${API}${path}`, { ...options, headers });
  const data = await res.json().catch(() => ({}));

  if (!res.ok) {
    const detail = data.detail;
    const msg = Array.isArray(detail)
      ? detail[0]?.msg || "请求失败"
      : detail || `请求失败 (${res.status})`;
    throw new Error(msg);
  }
  return data;
}

function showAuth() {
  disconnectWs();
  $("#auth-screen").classList.remove("hidden");
  $("#main-screen").classList.add("hidden");
}

function showMain(user) {
  $("#auth-screen").classList.add("hidden");
  $("#main-screen").classList.remove("hidden");
  $("#user-label").textContent = user.username;
}

function escapeHtml(str) {
  if (!str) return "";
  const d = document.createElement("div");
  d.textContent = str;
  return d.innerHTML;
}

function formatTime(iso) {
  const d = new Date(iso);
  return d.toLocaleString("zh-CN", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}

// WebSocket
function setWsStatus(online) {
  const el = $("#ws-status");
  el.textContent = online ? "● 实时同步" : "● 离线";
  el.classList.toggle("online", online);
  el.classList.toggle("offline", !online);
}

function disconnectWs() {
  if (ws) {
    ws.close();
    ws = null;
  }
  setWsStatus(false);
}

function connectWs(projectId) {
  disconnectWs();
  const token = getToken();
  if (!token) return;

  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  ws = new WebSocket(`${proto}//${location.host}${API}/ws/projects/${projectId}?token=${encodeURIComponent(token)}`);

  ws.onopen = () => setWsStatus(true);
  ws.onclose = () => setWsStatus(false);
  ws.onerror = () => setWsStatus(false);
  ws.onmessage = async () => {
    await refreshBoard();
  };
}

async function refreshBoard() {
  if (!currentProject) return;
  await Promise.all([loadTasks(), loadStats(), loadActivities()]);
}

async function init() {
  const token = getToken();
  if (!token) {
    showAuth();
    return;
  }
  try {
    const user = await api("/auth/me");
    setSession(token, user);
    showMain(user);
    await loadProjects();
  } catch {
    clearSession();
    showAuth();
  }
}

// Auth
$$(".auth-tabs .tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    $$(".auth-tabs .tab").forEach((t) => t.classList.remove("active"));
    tab.classList.add("active");
    const name = tab.dataset.tab;
    $("#login-form").classList.toggle("hidden", name !== "login");
    $("#register-form").classList.toggle("hidden", name !== "register");
    $("#auth-error").classList.add("hidden");
  });
});

$("#login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  $("#auth-error").classList.add("hidden");
  try {
    const tokens = await api("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email: fd.get("email"), password: fd.get("password") }),
    });
    setSession(tokens.access_token, {});
    const user = await api("/auth/me");
    setSession(tokens.access_token, user);
    showMain(user);
    await loadProjects();
    showToast(`欢迎回来，${user.username}！`);
  } catch (err) {
    $("#auth-error").textContent = err.message;
    $("#auth-error").classList.remove("hidden");
  }
});

$("#register-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  $("#auth-error").classList.add("hidden");
  try {
    await api("/auth/register", {
      method: "POST",
      body: JSON.stringify({
        username: fd.get("username"),
        email: fd.get("email"),
        password: fd.get("password"),
      }),
    });
    showToast("注册成功，请登录");
    $$(".auth-tabs .tab")[0].click();
  } catch (err) {
    $("#auth-error").textContent = err.message;
    $("#auth-error").classList.remove("hidden");
  }
});

$("#logout-btn").addEventListener("click", async () => {
  try { await api("/auth/logout", { method: "POST" }); } catch { /* ignore */ }
  clearSession();
  currentProject = null;
  showAuth();
});

// Projects
async function loadProjects() {
  const projects = await api("/projects");
  const list = $("#project-list");
  list.innerHTML = "";
  projects.forEach((p) => {
    const li = document.createElement("li");
    li.className = "project-item" + (currentProject?.id === p.id ? " active" : "");
    li.textContent = p.name;
    li.addEventListener("click", () => selectProject(p));
    list.appendChild(li);
  });
}

async function selectProject(project) {
  currentProject = project;
  searchQuery = "";
  $("#search-input").value = "";
  await loadProjects();
  $("#empty-state").classList.add("hidden");
  $("#board").classList.remove("hidden");
  $("#project-title").textContent = project.name;
  $("#project-desc").textContent = project.description || "暂无描述";
  connectWs(project.id);
  await refreshBoard();
}

async function loadStats() {
  if (!currentProject) return;
  const stats = await api(`/projects/${currentProject.id}/stats`);
  $("#stats-bar").innerHTML = `
    <div class="stat-card"><div class="label">总任务</div><div class="value accent">${stats.total_tasks}</div></div>
    <div class="stat-card"><div class="label">完成率</div><div class="value done">${Math.round(stats.completion_rate * 100)}%</div></div>
    <div class="stat-card"><div class="label">成员</div><div class="value">${stats.member_count}</div></div>
    <div class="stat-card"><div class="label">评论</div><div class="value">${stats.comment_count}</div></div>
  `;
}

async function loadActivities() {
  if (!currentProject) return;
  const activities = await api(`/projects/${currentProject.id}/activities?limit=15`);
  const list = $("#activity-list");
  list.innerHTML = "";
  if (!activities.length) {
    list.innerHTML = '<li class="activity-item" style="color:var(--text-muted)">暂无动态</li>';
    return;
  }
  activities.forEach((a) => {
    const li = document.createElement("li");
    li.className = "activity-item";
    li.innerHTML = `
      <div><span class="who">${escapeHtml(a.username)}</span> ${escapeHtml(a.detail)}</div>
      <div class="time">${formatTime(a.created_at)}</div>
    `;
    list.appendChild(li);
  });
}

async function loadTasks() {
  if (!currentProject) return;
  let path = `/projects/${currentProject.id}/tasks?page_size=100`;
  if (searchQuery) path += `&q=${encodeURIComponent(searchQuery)}`;

  const data = await api(path);
  const tasks = data.items || data;

  const cols = { todo: [], in_progress: [], done: [] };
  tasks.forEach((t) => cols[t.status]?.push(t));

  renderColumn("col-todo", cols.todo);
  renderColumn("col-progress", cols.in_progress);
  renderColumn("col-done", cols.done);

  $("#count-todo").textContent = cols.todo.length;
  $("#count-progress").textContent = cols.in_progress.length;
  $("#count-done").textContent = cols.done.length;
}

function initDropZones() {
  const mapping = [
    ["col-todo", "todo"],
    ["col-progress", "in_progress"],
    ["col-done", "done"],
  ];
  mapping.forEach(([id, status]) => {
    const container = $(`#${id}`);
    container.ondragover = (e) => {
      e.preventDefault();
      container.classList.add("drag-over");
    };
    container.ondragleave = () => container.classList.remove("drag-over");
    container.ondrop = async (e) => {
      e.preventDefault();
      container.classList.remove("drag-over");
      const taskId = e.dataTransfer.getData("taskId");
      if (taskId) await updateTaskStatus(Number(taskId), status);
    };
  });
}

function renderColumn(containerId, tasks) {
  const container = $(`#${containerId}`);
  container.innerHTML = "";

  if (!tasks.length) {
    container.innerHTML = '<p style="color:var(--text-muted);font-size:0.8rem;text-align:center;padding:20px">暂无任务</p>';
    return;
  }

  tasks.forEach((task) => {
    const card = document.createElement("div");
    card.className = "task-card";
    card.draggable = true;
    card.dataset.taskId = task.id;
    card.innerHTML = `
      <h4>${escapeHtml(task.title)}</h4>
      ${task.description ? `<p>${escapeHtml(task.description)}</p>` : ""}
      <button type="button" class="comment-btn">💬 评论</button>
      <div class="task-actions"></div>
    `;

    card.querySelector(".comment-btn").addEventListener("click", (e) => {
      e.stopPropagation();
      openTaskDrawer(task);
    });

    card.addEventListener("dragstart", (e) => {
      card.classList.add("dragging");
      e.dataTransfer.setData("taskId", task.id);
    });
    card.addEventListener("dragend", () => card.classList.remove("dragging"));

    container.appendChild(card);
  });
}

async function updateTaskStatus(taskId, status) {
  await api(`/projects/${currentProject.id}/tasks/${taskId}`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });
  await refreshBoard();
  showToast("任务状态已更新");
}

async function deleteTask(taskId) {
  if (!confirm("确定删除此任务？")) return;
  await api(`/projects/${currentProject.id}/tasks/${taskId}`, { method: "DELETE" });
  await refreshBoard();
  showToast("任务已删除");
}

// Search
$("#search-input").addEventListener("input", (e) => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(async () => {
    searchQuery = e.target.value.trim();
    await loadTasks();
  }, 300);
});

// Task drawer / comments
function openTaskDrawer(task) {
  currentTask = task;
  $("#drawer-task-title").textContent = task.title;
  $("#drawer-task-desc").textContent = task.description || "无描述";
  $("#task-drawer").classList.remove("hidden");
  loadComments(task.id);
}

function closeDrawer() {
  $("#task-drawer").classList.add("hidden");
  currentTask = null;
}

$("#drawer-close").addEventListener("click", closeDrawer);
$(".drawer-backdrop").addEventListener("click", closeDrawer);

async function loadComments(taskId) {
  const comments = await api(`/projects/${currentProject.id}/tasks/${taskId}/comments`);
  const list = $("#comment-list");
  list.innerHTML = "";
  if (!comments.length) {
    list.innerHTML = '<li style="color:var(--text-muted);font-size:0.85rem">暂无评论</li>';
    return;
  }
  comments.forEach((c) => {
    const li = document.createElement("li");
    li.className = "comment-item";
    li.innerHTML = `
      <div class="author">${escapeHtml(c.author_username)}</div>
      <div>${escapeHtml(c.content)}</div>
      <div class="time">${formatTime(c.created_at)}</div>
    `;
    list.appendChild(li);
  });
}

$("#comment-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!currentTask) return;
  const fd = new FormData(e.target);
  await api(`/projects/${currentProject.id}/tasks/${currentTask.id}/comments`, {
    method: "POST",
    body: JSON.stringify({ content: fd.get("content") }),
  });
  e.target.reset();
  await loadComments(currentTask.id);
  await loadStats();
  await loadActivities();
  showToast("评论已发送");
});

// Modal
function openModal(title, fields, onSubmit) {
  $("#modal-title").textContent = title;
  const form = $("#modal-form");
  form.innerHTML = "";
  fields.forEach((f) => {
    const label = document.createElement("label");
    label.textContent = f.label;
    let input;
    if (f.type === "textarea") {
      input = document.createElement("textarea");
    } else {
      input = document.createElement("input");
      input.type = f.type || "text";
    }
    input.name = f.name;
    if (f.placeholder) input.placeholder = f.placeholder;
    if (f.required) input.required = true;
    label.appendChild(input);
    form.appendChild(label);
  });
  $("#modal").classList.remove("hidden");
  form.onsubmit = async (ev) => {
    ev.preventDefault();
    try {
      await onSubmit(new FormData(form));
      closeModal();
    } catch (err) {
      showToast(err.message, true);
    }
  };
}

function closeModal() {
  $("#modal").classList.add("hidden");
  $("#modal-form").onsubmit = null;
}

$("#modal-cancel").addEventListener("click", closeModal);
$(".modal-backdrop").addEventListener("click", closeModal);

$("#new-project-btn").addEventListener("click", () => {
  openModal("新建项目", [
    { label: "项目名称", name: "name", placeholder: "例如：实习作品集", required: true },
    { label: "描述（可选）", name: "description", type: "textarea", placeholder: "项目简介" },
  ], async (fd) => {
    const project = await api("/projects", {
      method: "POST",
      body: JSON.stringify({ name: fd.get("name"), description: fd.get("description") || null }),
    });
    await loadProjects();
    await selectProject(project);
    showToast("项目创建成功");
  });
});

$("#new-task-btn").addEventListener("click", () => {
  if (!currentProject) return;
  openModal("新建任务", [
    { label: "任务标题", name: "title", placeholder: "例如：完善 README", required: true },
    { label: "描述（可选）", name: "description", type: "textarea", placeholder: "任务详情" },
  ], async (fd) => {
    await api(`/projects/${currentProject.id}/tasks`, {
      method: "POST",
      body: JSON.stringify({
        title: fd.get("title"),
        description: fd.get("description") || null,
        status: "todo",
      }),
    });
    await refreshBoard();
    showToast("任务创建成功");
  });
});

init();
initDropZones();
