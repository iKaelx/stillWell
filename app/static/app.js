const state = {
  view: "overview",
  dashboard: null,
  selectedDate: new Date().toISOString().slice(0, 10),
  memoryQuery: "",
  memoryType: "all",
  planGoal: "",
  planLevel: "all",
  planPage: 1,
};

const page = document.querySelector("#page-content");
const toast = document.querySelector("#toast");
const sidebar = document.querySelector("#sidebar");
const menuToggle = document.querySelector("#menu-toggle");
const themeToggle = document.querySelector("#theme-toggle");
const names = {
  overview: "Overview",
  today: "My day",
  goals: "Goals",
  planning: "Plan",
  memories: "Memories",
  assistant: "Assistant",
  analytics: "Insights",
};

const esc = (value = "") => String(value).replace(/[&<>"']/g, (char) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
}[char]));
const dateLabel = (value) => value
  ? new Date(`${value}T12:00:00`).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" })
  : "—";
const todayISO = () => new Date().toISOString().slice(0, 10);
const empty = (icon, title, description, button = "") => `
  <div class="empty-state"><div class="empty-icon">${icon}</div><h3>${title}</h3>
  <p>${description}</p>${button}</div>`;
const button = (label, action, style = "secondary", attrs = "") =>
  `<button class="btn btn-${style}" data-action="${action}" ${attrs}>${label}</button>`;

async function api(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: { "Content-Type": "application/json", ...options.headers },
  });
  const result = await response.json();
  if (!response.ok) {
    const detail = Array.isArray(result.detail)
      ? result.detail.map((item) => item.msg).join(", ")
      : result.detail || "Something went wrong.";
    throw new Error(detail);
  }
  return result;
}

let toastTimer;
function notify(message, error = false) {
  toast.textContent = message;
  toast.classList.toggle("error", error);
  toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("show"), 3200);
}

function applyTheme(theme) {
  const selectedTheme = theme === "dark" ? "dark" : "light";
  document.documentElement.dataset.theme = selectedTheme;
  const nextTheme = selectedTheme === "dark" ? "light" : "dark";
  const label = `Switch to ${nextTheme} mode`;
  themeToggle.setAttribute("aria-label", label);
  themeToggle.setAttribute("aria-pressed", String(selectedTheme === "dark"));
  themeToggle.setAttribute("title", label);
  document.querySelector("#theme-icon").textContent = selectedTheme === "dark" ? "☀" : "☾";
  document.querySelector('meta[name="theme-color"]').content =
    selectedTheme === "dark" ? "#17151f" : "#f5f3f9";
  localStorage.setItem("stillwell-theme", selectedTheme);
}

const savedTheme = localStorage.getItem("stillwell-theme");
applyTheme(
  savedTheme || (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"),
);

function closeNavigation() {
  sidebar.classList.remove("open");
  menuToggle.setAttribute("aria-expanded", "false");
  menuToggle.setAttribute("aria-label", "Open navigation");
}

function setView(view) {
  state.view = view;
  document.querySelectorAll(".nav-item").forEach((item) => {
    item.classList.toggle("active", item.dataset.view === view);
  });
  document.querySelector("#page-name").textContent = names[view];
  closeNavigation();
  window.scrollTo({ top: 0, behavior: "smooth" });
  renderView();
}

async function renderView() {
  page.innerHTML = '<div class="loading"><span></span>Loading your space…</div>';
  try {
    if (state.view === "overview") return await renderOverview();
    if (state.view === "today") return await renderToday();
    if (state.view === "goals") return await renderGoals();
    if (state.view === "planning") return await renderPlanning();
    if (state.view === "memories") return await renderMemories();
    if (state.view === "assistant") return await renderAssistant();
    if (state.view === "analytics") return await renderAnalytics();
  } catch (error) {
    page.innerHTML = empty("!", "Couldn't load this view", esc(error.message), button("Try again", "refresh", "primary"));
  }
}

function heading(kicker, title, description, action = "") {
  return `<div class="page-heading"><div><div class="eyebrow">${kicker}</div><h1>${title}</h1><p>${description}</p></div>${action}</div>`;
}

function statsCards(stats) {
  const items = [
    ["Active goals", stats.active_goals, `${stats.goal_count} total goals`, "◎"],
    ["Tasks completed", stats.completed_tasks, `${stats.task_count} across your plans`, "✓"],
    ["Today's focus", stats.due_today, "Tasks on your schedule", "◷"],
    ["Memories saved", stats.memory_count, "Ideas worth keeping", "▤"],
  ];
  return `<div class="stats-grid">${items.map(([label, value, note, icon]) => `
    <article class="stat-card"><div class="stat-top">${label}<span class="stat-icon">${icon}</span></div>
    <div class="stat-value">${value}</div><div class="stat-note">${note}</div></article>`).join("")}</div>`;
}

function taskRow(task, compact = false) {
  const done = task.status === "completed";
  return `<div class="task-row"><span class="task-check ${done ? "done" : ""}">${done ? "✓" : ""}</span>
    <div class="task-main"><div class="task-title">${esc(task.title)}</div>
    <div class="task-sub">${esc(task.level)} · ${task.estimated_hours || 0}h ${compact ? "" : `· ${task.completion_percentage || 0}% complete`}</div></div>
    <span class="priority ${esc(task.priority)}">${esc(task.priority)}</span></div>`;
}

function goalProgress(goal, tasks) {
  const selected = tasks.filter((task) => task.goal_id === goal.id);
  if (!selected.length) return 0;
  return Math.round(selected.reduce((sum, task) => sum + Number(task.completion_percentage || 0), 0) / selected.length);
}

async function renderOverview() {
  const data = await api("/api/dashboard");
  state.dashboard = data;
  const allTasks = await api("/api/tasks");
  const stats = statsCards(data.stats);
  const tasks = data.today_tasks.length
    ? data.today_tasks.map((task) => taskRow(task)).join("")
    : empty("◷", "A little breathing room", "Nothing scheduled today. Use the space to reset or plan what's next.", button("Open my day", "goto-today", "secondary"));
  const goals = data.goals.filter((goal) => goal.status === "active").slice(0, 4);
  const goalCards = goals.length
    ? goals.map((goal) => `<div class="goal-summary"><div class="goal-summary-top"><span class="goal-summary-title">${esc(goal.title)}</span><small>${goalProgress(goal, allTasks)}%</small></div>
      <div class="progress-track"><span style="width:${goalProgress(goal, allTasks)}%"></span></div></div>`).join("")
    : empty("◎", "Start with one goal", "Give your energy a direction. You can shape the details as you go.", button("Create a goal", "goto-goals", "primary"));
  const todayHeading = new Date().toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric" }).toUpperCase();
  page.innerHTML = `${heading(todayHeading, "Make room for what matters.", "A quieter way to see your progress, plan the next step, and keep moving.", button("+ New goal", "goto-goals", "primary"))}
    ${stats}<div class="dashboard-grid"><section class="panel"><div class="panel-heading"><div><h2>Today's focus</h2><p>Small steps add up. Start where you are.</p></div><button class="text-link" data-action="goto-today">View my day →</button></div>
    <div class="task-list">${tasks}</div></section><section class="panel"><div class="panel-heading"><div><h2>Goals in motion</h2><p>Progress is a practice, not a finish line.</p></div><button class="text-link" data-action="goto-goals">All goals →</button></div>${goalCards}</section></div>`;
}

async function renderToday() {
  const tasks = await api(`/api/tasks?date=${encodeURIComponent(state.selectedDate)}`);
  const rows = tasks.length ? tasks.map((task) => `
    <form class="form-card task-editor" data-task="${esc(task.id)}" style="margin-bottom:12px">
      <div class="panel-heading"><div><h2>${esc(task.title)}</h2><p>${esc(task.description || "A step toward your goal")} · ${esc(task.priority)} priority</p></div><span class="badge ${esc(task.status)}">${esc(task.status.replace("_", " "))}</span></div>
      <div class="form-grid">
        <div class="field"><label>Status</label><select class="select" name="status">${["pending","in_progress","completed","missed","cancelled"].map((status) => `<option value="${status}" ${status === task.status ? "selected" : ""}>${status.replace("_", " ")}</option>`).join("")}</select></div>
        <div class="field"><label>Completion · <span data-completion-label>${task.completion_percentage || 0}</span>%</label><input class="input" type="range" min="0" max="100" step="5" name="completion_percentage" value="${task.completion_percentage || 0}" data-completion></div>
        <div class="field"><label>Time spent (hours)</label><input class="input" type="number" min="0" step=".25" name="actual_hours" value="${task.actual_hours || 0}"></div>
        <div class="field"><label>How difficult? (1–5)</label><input class="input" type="number" min="1" max="5" name="difficulty" value="3"></div>
        <div class="field"><label>Energy (1–5)</label><input class="input" type="number" min="1" max="5" name="energy_level" value="3"></div>
        <div class="field"><label>Motivation (1–5)</label><input class="input" type="number" min="1" max="5" name="motivation" value="3"></div>
        <div class="field field-full"><label>Notes</label><textarea class="textarea" name="notes" placeholder="Anything you want to remember…">${esc(task.notes || "")}</textarea></div>
        <div class="field field-full"><label>Challenges</label><input class="input" name="problems" placeholder="Separate challenges with commas"></div>
      </div><div class="form-actions"><button class="btn btn-primary" type="submit">Save progress</button></div></form>`).join("")
    : empty("◷", "No tasks for this day", "Enjoy the open space, or pick another date to see what's on your plan.");
  page.innerHTML = `${heading("A DAY AT A TIME", "Your day, your pace.", "Check in with your plan and keep a small record of how it went.", `<input class="input" style="width:auto" type="date" name="selected_date" value="${esc(state.selectedDate)}">`)}<div class="section-heading"><div><h2>${dateLabel(state.selectedDate)}</h2><p>${tasks.length} ${tasks.length === 1 ? "task" : "tasks"} on your schedule</p></div></div>${rows}`;
}

function goalCard(goal, progress) {
  return `<article class="goal-card"><div class="goal-card-top"><h3>${esc(goal.title)}</h3><span class="badge ${esc(goal.status)}">${esc(goal.status)}</span></div>
    <p>${esc(goal.description || "A meaningful outcome, one step at a time.")}</p><div class="progress-track"><span style="width:${progress}%"></span></div>
    <div class="goal-dates"><span>${progress}% complete</span><span>Due ${dateLabel(goal.deadline)}</span></div>
    <details><summary class="text-link">Edit goal</summary><form class="goal-edit" data-goal="${esc(goal.id)}" style="margin-top:13px"><div class="form-grid">
      <div class="field field-full"><label>Title</label><input class="input" name="title" value="${esc(goal.title)}" required></div>
      <div class="field field-full"><label>Description</label><textarea class="textarea" name="description">${esc(goal.description || "")}</textarea></div>
      <div class="field"><label>Starts</label><input class="input" type="date" name="start_date" value="${esc(goal.start_date)}"></div>
      <div class="field"><label>Deadline</label><input class="input" type="date" name="deadline" value="${esc(goal.deadline)}"></div>
      <div class="field field-full"><label>Status</label><select class="select" name="status">${["active","completed","paused","cancelled"].map((status) => `<option value="${status}" ${status === goal.status ? "selected" : ""}>${status}</option>`).join("")}</select></div>
    </div><div class="form-actions"><button class="btn btn-danger btn-small" type="button" data-action="delete-goal" data-id="${esc(goal.id)}">Delete</button><button class="btn btn-primary btn-small" type="submit">Save changes</button></div></form></details></article>`;
}

async function renderGoals() {
  const [goals, tasks] = await Promise.all([api("/api/goals"), api("/api/tasks")]);
  const cards = goals.length ? goals.map((goal) => goalCard(goal, goalProgress(goal, tasks))).join("") : empty("◎", "Nothing on the horizon yet", "Create a goal that feels meaningful to you. You can change course whenever you need.", "");
  page.innerHTML = `${heading("INTENTIONS & OUTCOMES", "Goals that feel like yours.", "Choose a direction, then make it practical with milestones and steady progress.", button("+ Add a goal", "toggle-goal-form", "primary"))}
    <form class="form-card" id="goal-create" hidden><div class="panel-heading"><div><h2>A new intention</h2><p>Start simple. You can refine this anytime.</p></div></div><div class="form-grid">
    <div class="field field-full"><label>Goal title</label><input class="input" name="title" required placeholder="What would you love to make happen?"></div>
    <div class="field field-full"><label>Description</label><textarea class="textarea" name="description" placeholder="Why does this matter to you?"></textarea></div>
    <div class="field"><label>Start date</label><input class="input" type="date" name="start_date" value="${todayISO()}" required></div>
    <div class="field"><label>Deadline</label><input class="input" type="date" name="deadline" value="${new Date(new Date().setFullYear(new Date().getFullYear()+1)).toISOString().slice(0,10)}" required></div>
    </div><div class="form-actions"><button class="btn btn-secondary" type="button" data-action="toggle-goal-form">Cancel</button><button class="btn btn-primary" type="submit">Create goal</button></div></form>
    <div class="section-heading"><div><h2>Your goals</h2><p>${goals.length} ${goals.length === 1 ? "goal" : "goals"} altogether</p></div></div><div class="card-grid">${cards}</div>`;
}

async function renderPlanning() {
  const goals = await api("/api/goals");
  const selected = state.planGoal || goals[0]?.id || "";
  state.planGoal = selected;
  const taskPage = selected
    ? await api(`/api/tasks?goal_id=${encodeURIComponent(selected)}&level=${encodeURIComponent(state.planLevel)}&paginated=true&page=${state.planPage}`)
    : { tasks: [], total: 0, page: 1, page_count: 1 };
  const tasks = taskPage.tasks;
  const taskRows = tasks.length ? tasks.map((task) => `<div class="task-plan-row"><div><strong>${esc(task.title)}</strong><small>${esc(task.description || "No details added")}</small></div><span>${esc(task.level)}</span><span>${dateLabel(task.due_date)}</span><span class="badge ${esc(task.status)}">${esc(task.status.replace("_"," "))}</span></div>`).join("") : "";
  page.innerHTML = `${heading("YOUR ROADMAP", "A plan, made personal.", "Turn a big intention into a gentle, workable path. Your plan stays flexible as you grow.", "")}
    <section class="plan-banner"><div><h2>Build your year, one step at a time</h2><p>Let your assistant create a thoughtful yearly roadmap with monthly, weekly, and daily steps.</p></div>${button("Create a yearly plan", "toggle-plan-form", "primary")}</section>
    <form class="form-card" id="plan-create" hidden style="margin-top:14px"><div class="form-grid">
      <div class="field field-full"><label>What would you like to achieve?</label><input class="input" name="title" required placeholder="A goal worth working toward"></div>
      <div class="field field-full"><label>A little more context</label><textarea class="textarea" name="description" placeholder="Your motivation, constraints, or starting point"></textarea></div>
      <div class="field"><label>Planning year</label><input class="input" type="number" name="year" min="2020" max="2100" value="${Math.min(new Date().getFullYear()+1,2100)}" required></div>
      <div class="field"><label>Deadline</label><input class="input" type="date" name="deadline" value="${Math.min(new Date().getFullYear()+1,2100)}-12-31" required></div>
      <div class="field-full"><span class="field-hint">${window.location.hostname === "localhost" ? "AI planning needs GROQ_API_KEY in your .env file." : "Plan generation may take a few minutes."}</span></div>
      </div><div class="form-actions"><button class="btn btn-secondary" type="button" data-action="toggle-plan-form">Cancel</button><button class="btn btn-primary" type="submit">Generate roadmap</button></div></form>
    <div class="section-heading"><div><h2>Explore your plan</h2><p>Move between goals and zoom in on a timeframe.</p></div></div>
    ${goals.length ? `<section class="panel"><div class="filter-row" style="margin-bottom:12px"><select class="select" style="max-width:260px" name="plan_goal">${goals.map((goal) => `<option value="${esc(goal.id)}" ${goal.id === selected ? "selected" : ""}>${esc(goal.title)}</option>`).join("")}</select><select class="select" style="max-width:150px" name="plan_level">${["all","yearly","monthly","weekly","daily"].map((level) => `<option value="${level}" ${level === state.planLevel ? "selected" : ""}>${level === "all" ? "All levels" : level}</option>`).join("")}</select></div>
    ${tasks.length ? taskRows : empty("▦", "No steps in this view", "Try another level, or generate a yearly roadmap to get started.")}
    ${taskPage.total > taskPage.page_size ? `<div class="form-actions"><span class="field-hint">Page ${taskPage.page} of ${taskPage.page_count} · ${taskPage.total} tasks</span><button class="btn btn-secondary btn-small" data-action="plan-page" data-direction="-1" ${taskPage.page <= 1 ? "disabled" : ""}>Previous</button><button class="btn btn-secondary btn-small" data-action="plan-page" data-direction="1" ${taskPage.page >= taskPage.page_count ? "disabled" : ""}>Next</button></div>` : ""}</section>` : empty("▦", "Your roadmap starts with a goal", "Create your first goal, then add a plan to turn it into practical steps.", button("Create a goal", "goto-goals", "primary"))}`;
}

async function renderMemories() {
  const params = new URLSearchParams({ q: state.memoryQuery, type: state.memoryType });
  const memories = await api(`/api/memories?${params}`);
  const cards = memories.length ? memories.map((memory) => `<article class="memory-card"><div><p>${esc(memory.content)}</p><div class="memory-meta"><span class="badge">${esc(memory.memory_type)}</span><span>${esc(memory.source || "unknown source")}</span><span>${dateLabel(memory.created_at?.slice(0,10))}</span><span class="importance"><span style="width:${Math.round(memory.importance*100)}%"></span></span></div></div><button class="btn btn-quiet btn-small" data-action="delete-memory" data-id="${esc(memory.id)}" aria-label="Delete memory">Delete</button></article>`).join("") : empty("▤", "A place for things worth keeping", "Save a preference, a lesson, or a pattern you'd like your assistant to remember.", "");
  page.innerHTML = `${heading("NOTES TO SELF", "Remember what matters.", "Collect the lessons, preferences, and little patterns that make your assistant more you.", "")}
    <div class="dashboard-grid" style="grid-template-columns:minmax(0,.85fr) minmax(0,1.4fr);align-items:start"><form class="form-card" id="memory-create"><div class="panel-heading"><div><h2>Save a memory</h2><p>Keep a useful thought close at hand.</p></div></div>
    <div class="field"><label>What would you like to remember?</label><textarea class="textarea" name="content" required placeholder="I focus best on creative work in the mornings…"></textarea></div>
    <div class="form-grid" style="margin-top:12px"><div class="field"><label>Type</label><select class="select" name="memory_type">${["fact","preference","experience","problem","solution","achievement","pattern"].map((type) => `<option value="${type}">${type}</option>`).join("")}</select></div>
    <div class="field"><label>Importance</label><input class="input" type="range" name="importance" min="0" max="1" step=".05" value=".5"></div><div class="field field-full"><label>Source</label><input class="input" name="source" value="manual"></div></div>
    <div class="form-actions"><button class="btn btn-primary" type="submit">Save memory</button></div></form>
    <section class="panel"><div class="panel-heading"><div><h2>Your collection</h2><p>${memories.length} saved ${memories.length === 1 ? "memory" : "memories"}</p></div></div>
    <div class="memory-filters"><input class="input" name="memory_search" placeholder="Search memories…" value="${esc(state.memoryQuery)}"><select class="select" name="memory_type_filter"><option value="all">All types</option>${["fact","preference","experience","problem","solution","achievement","pattern"].map((type) => `<option value="${type}" ${type === state.memoryType ? "selected" : ""}>${type}</option>`).join("")}</select></div>
    <div style="margin-top:12px">${cards}</div></section></div>`;
}

function messageHtml(item) {
  return `<div class="message ${item.role === "user" ? "user" : ""}">${esc(item.message)}</div>`;
}

async function renderAssistant() {
  const messages = await api("/api/chat");
  const messagesHtml = messages.map(messageHtml).join("");
  page.innerHTML = `${heading("A THOUGHTFUL COMPANION", "Think it through together.", "Talk through a decision, untangle a blocker, or find a practical next step.", "")}
    <section class="panel chat-panel"><div class="chat-head"><div class="assistant-profile"><span class="assistant-icon">✳</span><span><strong>Your planning companion</strong><small>Here to help you find your next step</small></span></div>${messages.length ? button("Clear chat", "clear-chat", "secondary", 'aria-label="Clear conversation"') : ""}</div>
    <div class="chat-messages" id="chat-messages">${messagesHtml || `<div class="chat-empty"><span class="assistant-icon">✳</span><h3>A good place to begin</h3><p>Share what's on your mind. You can bring a goal, a question, or a half-formed thought.</p></div>`}</div>
    <form class="chat-compose" id="chat-send"><textarea class="textarea" name="message" rows="1" placeholder="What's on your mind?" required></textarea><button class="btn btn-primary" type="submit">Send ↑</button></form></section>`;
  const list = document.querySelector("#chat-messages");
  list.scrollTop = list.scrollHeight;
}

function chart(values, label, formatter = (value) => value) {
  const max = Math.max(...values.map((item) => Number(item.value) || 0), 1);
  if (!values.length) return empty("↗", "A little data goes a long way", "Log some progress in My day to see your patterns take shape.");
  return `<div class="chart">${values.map((item) => `<div class="chart-bar-wrap"><div class="chart-bar" title="${formatter(item.value)}" style="height:${Math.max(3,Number(item.value)/max*100)}%"></div><span class="chart-label">${esc(item.label)}</span></div>`).join("")}</div>`;
}

async function renderAnalytics() {
  const data = await api("/api/analytics");
  const stats = [
    ["Progress logs", data.stats.logs, "Check-ins recorded"],
    ["Average completion", `${data.stats.avg_completion}%`, "Across your check-ins"],
    ["Time invested", `${data.stats.hours_logged}h`, "Hours logged"],
    ["Average motivation", `${data.stats.avg_motivation}/5`, "Your reported motivation"],
  ];
  const rows = data.executions.slice(0, 12).map((item) => `<div class="log-row"><strong>${dateLabel(item.date)}</strong><span>${item.completion}% complete</span><span>${item.actual_hours}h</span><span>Energy ${item.energy}/5</span></div>`).join("");
  const completion = [...data.executions].reverse().slice(-14).map((item) => ({ label: item.date.slice(5), value: item.completion }));
  const mood = [...data.executions].reverse().slice(-14).map((item) => ({ label: item.date.slice(5), value: item.motivation }));
  const maxStatus = Math.max(...Object.values(data.task_status), 1);
  page.innerHTML = `${heading("GENTLE REFLECTION", "Notice your progress.", "Your check-ins can show what gives you energy and where a little more room might help.", "")}
    <div class="stats-grid">${stats.map(([label,value,note]) => `<article class="stat-card"><div class="stat-top">${label}</div><div class="stat-value">${value}</div><div class="stat-note">${note}</div></article>`).join("")}</div>
    <div class="analytics-grid"><section class="panel"><div class="panel-heading"><div><h2>Completion over time</h2><p>A view of your recent daily progress</p></div></div>${chart(completion,"completion")}</section>
    <section class="panel"><div class="panel-heading"><div><h2>Motivation over time</h2><p>How your energy has been showing up</p></div></div>${chart(mood,"motivation",(value)=>`${value}/5`)}</section>
    <section class="panel"><div class="panel-heading"><div><h2>Task status</h2><p>Where things stand across your plans</p></div></div><div class="status-bars">${Object.entries(data.task_status).map(([status,count])=>`<div class="status-line"><span>${status.replace("_"," ")}</span><div class="progress-track"><span style="width:${count/maxStatus*100}%"></span></div><strong>${count}</strong></div>`).join("")}</div></section>
    <section class="panel"><div class="panel-heading"><div><h2>Recent check-ins</h2><p>A snapshot of the work you've been doing</p></div></div>${rows || empty("↗","Your story is just beginning","Log progress in My day to unlock your insights.")}</section></div>`;
}

async function refreshAfter(message) {
  notify(message);
  await renderView();
}

document.addEventListener("click", async (event) => {
  const nav = event.target.closest("[data-view]");
  if (nav) {
    event.preventDefault();
    setView(nav.dataset.view);
    return;
  }
  const control = event.target.closest("[data-action]");
  if (!control) return;
  const { action, id } = control.dataset;
  try {
    if (action === "refresh") return renderView();
    if (action === "goto-today") return setView("today");
    if (action === "goto-goals") return setView("goals");
    if (action === "plan-page") {
      state.planPage += Number(control.dataset.direction);
      return renderView();
    }
    if (action === "toggle-goal-form" || action === "toggle-plan-form") {
      const form = document.querySelector(action === "toggle-goal-form" ? "#goal-create" : "#plan-create");
      form.hidden = !form.hidden;
      form.scrollIntoView({ behavior: "smooth", block: "nearest" });
      return;
    }
    if (action === "delete-goal" && window.confirm("Delete this goal and its tasks?")) {
      await api(`/api/goals/${encodeURIComponent(id)}`, { method: "DELETE" });
      return refreshAfter("Goal and its tasks deleted.");
    }
    if (action === "delete-memory" && window.confirm("Delete this memory?")) {
      await api(`/api/memories/${encodeURIComponent(id)}`, { method: "DELETE" });
      return refreshAfter("Memory deleted.");
    }
    if (action === "clear-chat" && window.confirm("Clear the conversation history?")) {
      await api("/api/chat", { method: "DELETE" });
      return refreshAfter("Conversation cleared.");
    }
  } catch (error) {
    notify(error.message, true);
  }
});

document.addEventListener("input", (event) => {
  if (event.target.matches("[data-completion]")) {
    event.target.closest(".task-editor").querySelector("[data-completion-label]").textContent = event.target.value;
  }
});

document.addEventListener("change", (event) => {
  if (event.target.name === "selected_date") {
    state.selectedDate = event.target.value;
    renderView();
  } else if (event.target.name === "plan_goal") {
    state.planGoal = event.target.value;
    state.planPage = 1;
    renderView();
  } else if (event.target.name === "plan_level") {
    state.planLevel = event.target.value;
    state.planPage = 1;
    renderView();
  } else if (event.target.name === "memory_type_filter") {
    state.memoryType = event.target.value;
    renderView();
  } else if (event.target.name === "year") {
    const year = Math.max(2020, Math.min(2100, Number(event.target.value) || new Date().getFullYear()));
    document.querySelector('#plan-create [name="deadline"]').value = `${year}-12-31`;
  }
});

document.addEventListener("input", (event) => {
  if (event.target.name === "memory_search") {
    state.memoryQuery = event.target.value;
    clearTimeout(window.memorySearchTimer);
    window.memorySearchTimer = setTimeout(renderView, 250);
  }
});

document.addEventListener("submit", async (event) => {
  const form = event.target;
  event.preventDefault();
  const values = Object.fromEntries(new FormData(form));
  const submit = form.querySelector('[type="submit"]');
  if (submit) submit.disabled = true;
  try {
    if (form.id === "goal-create") {
      await api("/api/goals", { method: "POST", body: JSON.stringify({ ...values, status: "active" }) });
      return refreshAfter("Your goal has been created.");
    }
    if (form.matches(".goal-edit")) {
      await api(`/api/goals/${encodeURIComponent(form.dataset.goal)}`, { method: "PUT", body: JSON.stringify(values) });
      return refreshAfter("Goal updated.");
    }
    if (form.matches(".task-editor")) {
      await api(`/api/tasks/${encodeURIComponent(form.dataset.task)}/execution`, {
        method: "POST",
        body: JSON.stringify({
          ...values,
          completion_percentage: Number(values.completion_percentage),
          actual_hours: Number(values.actual_hours),
          difficulty: Number(values.difficulty),
          energy_level: Number(values.energy_level),
          motivation: Number(values.motivation),
          problems: values.problems.split(",").map((item) => item.trim()).filter(Boolean),
          date: state.selectedDate,
        }),
      });
      return refreshAfter("Progress saved. Nice work showing up.");
    }
    if (form.id === "memory-create") {
      await api("/api/memories", { method: "POST", body: JSON.stringify({ ...values, importance: Number(values.importance) }) });
      return refreshAfter("Memory saved for another day.");
    }
    if (form.id === "plan-create") {
      const result = await api("/api/plans/year", {
        method: "POST",
        body: JSON.stringify({ ...values, year: Number(values.year) }),
      });
      notify("Your yearly roadmap is ready.");
      state.planGoal = result.goal_id;
      state.view = "planning";
      document.querySelector("#page-name").textContent = names.planning;
      return renderView();
    }
    if (form.id === "chat-send") {
      const field = form.querySelector('[name="message"]');
      const prompt = field.value.trim();
      if (!prompt) return;
      const messages = document.querySelector("#chat-messages");
      messages.querySelector(".chat-empty")?.remove();
      messages.insertAdjacentHTML("beforeend", messageHtml({ role: "user", message: prompt }));
      messages.insertAdjacentHTML("beforeend", '<div class="message" data-pending>Thinking it through…</div>');
      messages.scrollTop = messages.scrollHeight;
      field.value = "";
      try {
        await api("/api/chat", { method: "POST", body: JSON.stringify({ message: prompt }) });
      } catch (error) {
        messages.querySelector("[data-pending]")?.remove();
        messages.insertAdjacentHTML("beforeend", messageHtml({ role: "assistant", message: error.message }));
        notify(error.message, true);
      }
      return renderView();
    }
  } catch (error) {
    notify(error.message, true);
    if (submit) submit.disabled = false;
  }
});

themeToggle.addEventListener("click", () => {
  applyTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
});
menuToggle.addEventListener("click", () => {
  const isOpen = sidebar.classList.toggle("open");
  menuToggle.setAttribute("aria-expanded", String(isOpen));
  menuToggle.setAttribute("aria-label", isOpen ? "Close navigation" : "Open navigation");
});
document.querySelector("#nav-backdrop").addEventListener("click", closeNavigation);
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") closeNavigation();
});
document.querySelector("#today-label").textContent = new Date().toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" });
renderView();
