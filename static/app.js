const state = {
  user: null,
  projects: [],
  currentProjectId: null,
  currentProject: null,
  members: [],
  tasks: [],
};

const $ = (selector) => document.querySelector(selector);

async function api(path, options = {}) {
  const response = await fetch(path, {
    credentials: "include",
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.error || "Something went wrong.");
  }
  return data;
}

function formData(form) {
  return Object.fromEntries(new FormData(form).entries());
}

function showToast(message) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.classList.remove("hidden");
  setTimeout(() => toast.classList.add("hidden"), 2600);
}

function setAuthMessage(message) {
  $("#authMessage").textContent = message || "";
}

function setAuthMode(mode) {
  const tabs = {
    login: $("#loginTab"),
    signup: $("#signupTab"),
    forgot: $("#forgotTab"),
  };
  const forms = {
    login: $("#loginForm"),
    signup: $("#signupForm"),
    forgot: $("#forgotForm"),
  };
  Object.keys(tabs).forEach((key) => {
    tabs[key].classList.toggle("active", key === mode);
    forms[key].classList.toggle("hidden", key !== mode);
  });
  setAuthMessage("");
}

function showAuth() {
  $("#authView").classList.remove("hidden");
  $("#mainView").classList.add("hidden");
}

function showMain() {
  $("#authView").classList.add("hidden");
  $("#mainView").classList.remove("hidden");
  $("#currentUser").textContent = `${state.user.name} (${state.user.email})`;
}

async function loadMe() {
  const data = await api("/api/me");
  state.user = data.user;
  if (state.user) {
    showMain();
    await loadProjects();
  } else {
    showAuth();
  }
}

async function loadProjects() {
  const data = await api("/api/projects");
  state.projects = data.projects;
  renderProjects();
  if (!state.currentProjectId && state.projects.length > 0) {
    state.currentProjectId = state.projects[0].id;
  }
  if (state.currentProjectId) {
    await loadProject(state.currentProjectId);
  }
}

function renderProjects() {
  const list = $("#projectList");
  list.innerHTML = "";
  state.projects.forEach((project) => {
    const button = document.createElement("button");
    button.className = `project-item ${project.id === state.currentProjectId ? "active" : ""}`;
    button.type = "button";
    button.innerHTML = `<strong>${escapeHtml(project.name)}</strong><span>${project.role}</span>`;
    button.addEventListener("click", async () => {
      state.currentProjectId = project.id;
      await loadProject(project.id);
      renderProjects();
    });
    list.appendChild(button);
  });
}

async function loadProject(projectId) {
  const details = await api(`/api/projects/${projectId}`);
  state.currentProject = details.project;
  state.members = details.members;
  const tasks = await api(`/api/projects/${projectId}/tasks`);
  state.tasks = tasks.tasks;
  const dashboard = await api(`/api/projects/${projectId}/dashboard`);
  $("#emptyState").classList.add("hidden");
  $("#projectDetail").classList.remove("hidden");
  renderProjectDetail(dashboard);
}

function renderProjectDetail(dashboard) {
  const project = state.currentProject;
  const isAdmin = project.role === "Admin";
  $("#projectRole").textContent = `${project.role} access`;
  $("#projectTitle").textContent = project.name;
  $("#projectDescription").textContent = project.description || "No description added.";
  $("#taskForm").classList.toggle("hidden", !isAdmin);
  $("#memberForm").classList.toggle("hidden", !isAdmin);
  $("#statTotal").textContent = dashboard.total || 0;
  $("#statTodo").textContent = dashboard.by_status["To Do"] || 0;
  $("#statProgress").textContent = dashboard.by_status["In Progress"] || 0;
  $("#statOverdue").textContent = dashboard.overdue || 0;
  renderMembers(isAdmin);
  renderAssignSelect();
  renderTasks(isAdmin);
  renderTasksPerUser(dashboard.per_user);
}

function renderAssignSelect() {
  const select = $("#assignSelect");
  select.innerHTML = `<option value="">Unassigned</option>`;
  state.members.forEach((member) => {
    const option = document.createElement("option");
    option.value = member.id;
    option.textContent = `${member.name} (${member.role})`;
    select.appendChild(option);
  });
}

function renderMembers(isAdmin) {
  const list = $("#memberList");
  list.innerHTML = "";
  state.members.forEach((member) => {
    const item = document.createElement("div");
    item.className = "member-item";
    const removeButton =
      isAdmin && member.role !== "Admin"
        ? `<button type="button" data-member-id="${member.id}">Remove</button>`
        : "";
    item.innerHTML = `
      <div>
        <strong>${escapeHtml(member.name)}</strong>
        <span>${escapeHtml(member.email)} • ${member.role}</span>
      </div>
      ${removeButton}
    `;
    list.appendChild(item);
  });
  list.querySelectorAll("button[data-member-id]").forEach((button) => {
    button.addEventListener("click", () => removeMember(button.dataset.memberId));
  });
}

function renderTasks(isAdmin) {
  const list = $("#taskList");
  list.innerHTML = "";
  if (state.tasks.length === 0) {
    list.innerHTML = `<div class="empty-state"><h3>No tasks found</h3><p>Create a task or wait for an Admin to assign one.</p></div>`;
    return;
  }
  state.tasks.forEach((task) => {
    const card = document.createElement("article");
    card.className = "task-card";
    const submissionLink = task.submission_link
      ? `<a class="submission-link" href="${escapeAttribute(task.submission_link)}" target="_blank" rel="noopener noreferrer">Open Submission</a>`
      : `<span class="task-meta">No submission link yet</span>`;
    card.innerHTML = `
      <header>
        <div>
          <strong>${escapeHtml(task.title)}</strong>
          <span class="task-meta">Assigned to: ${escapeHtml(task.assigned_name || "Unassigned")}</span>
        </div>
        <span class="badge ${task.priority.toLowerCase()}">${task.priority}</span>
      </header>
      <p>${escapeHtml(task.description || "No description.")}</p>
      <div class="badges">
        <span class="badge">${task.status}</span>
        <span class="badge">Due: ${task.due_date}</span>
      </div>
      <div class="submission-row">
        ${submissionLink}
      </div>
      <div class="task-actions">
        <select data-task-id="${task.id}">
          ${["To Do", "In Progress", "Done"].map((status) => `<option ${status === task.status ? "selected" : ""}>${status}</option>`).join("")}
        </select>
        <input data-submission-task-id="${task.id}" type="url" placeholder="Submission link" value="${escapeAttribute(task.submission_link || "")}">
        <button type="button" data-save-task="${task.id}">Update</button>
      </div>
    `;
    list.appendChild(card);
  });
  list.querySelectorAll("button[data-save-task]").forEach((button) => {
    button.addEventListener("click", () => {
      const id = button.dataset.saveTask;
      const status = list.querySelector(`select[data-task-id="${id}"]`).value;
      const submissionLink = list.querySelector(`input[data-submission-task-id="${id}"]`).value.trim();
      updateTask(id, { status, submission_link: submissionLink });
    });
  });
}

function renderTasksPerUser(items) {
  const list = $("#tasksPerUser");
  list.innerHTML = "";
  if (!items || items.length === 0) {
    list.innerHTML = `<div class="mini-item"><span>No tasks yet</span><strong>0</strong></div>`;
    return;
  }
  items.forEach((item) => {
    const div = document.createElement("div");
    div.className = "mini-item";
    div.innerHTML = `<span>${escapeHtml(item.name)}</span><strong>${item.count}</strong>`;
    list.appendChild(div);
  });
}

async function removeMember(memberId) {
  await api(`/api/projects/${state.currentProjectId}/members/${memberId}`, { method: "DELETE" });
  showToast("Member removed.");
  await loadProject(state.currentProjectId);
}

async function updateTask(taskId, payload) {
  await api(`/api/projects/${state.currentProjectId}/tasks/${taskId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
  showToast("Task updated.");
  await loadProject(state.currentProjectId);
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function escapeAttribute(value) {
  return escapeHtml(value).replaceAll("`", "&#096;");
}

$("#loginTab").addEventListener("click", () => {
  setAuthMode("login");
});

$("#signupTab").addEventListener("click", () => {
  setAuthMode("signup");
});

$("#forgotTab").addEventListener("click", () => {
  setAuthMode("forgot");
});

$("#loginForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    const data = await api("/api/login", { method: "POST", body: JSON.stringify(formData(event.target)) });
    state.user = data.user;
    event.target.reset();
    showMain();
    await loadProjects();
  } catch (error) {
    setAuthMessage(error.message);
  }
});

$("#signupForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    const payload = formData(event.target);
    const data = await api("/api/verify-otp", {
      method: "POST",
      body: JSON.stringify({ email: payload.email, otp_code: payload.otp_code }),
    });
    event.target.reset();
    setAuthMode("login");
    setAuthMessage(data.message);
  } catch (error) {
    setAuthMessage(error.message);
  }
});

$("#sendSignupOtpBtn").addEventListener("click", async () => {
  const form = $("#signupForm");
  const payload = formData(form);
  if (!payload.name || !payload.email || !payload.password) {
    setAuthMessage("Enter name, email and password first.");
    return;
  }
  try {
    const data = await api("/api/signup", { method: "POST", body: JSON.stringify(payload) });
    setAuthMessage(data.message);
  } catch (error) {
    setAuthMessage(error.message);
  }
});

$("#forgotForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    const data = await api("/api/forgot-password", { method: "POST", body: JSON.stringify(formData(event.target)) });
    event.target.reset();
    setAuthMode("login");
    setAuthMessage(data.message);
  } catch (error) {
    setAuthMessage(error.message);
  }
});

$("#sendResetOtpBtn").addEventListener("click", async () => {
  const email = $("#forgotEmail").value.trim();
  if (!email) {
    setAuthMessage("Enter registered email first.");
    return;
  }
  try {
    const data = await api("/api/send-reset-otp", { method: "POST", body: JSON.stringify({ email }) });
    setAuthMessage(data.message);
  } catch (error) {
    setAuthMessage(error.message);
  }
});

$("#logoutBtn").addEventListener("click", async () => {
  await api("/api/logout", { method: "POST", body: "{}" });
  state.user = null;
  state.projects = [];
  state.currentProjectId = null;
  showAuth();
});

$("#projectForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = await api("/api/projects", { method: "POST", body: JSON.stringify(formData(event.target)) });
  state.currentProjectId = data.project_id;
  event.target.reset();
  showToast("Project created.");
  await loadProjects();
});

$("#memberForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!state.currentProjectId) {
    showToast("Please select a project first.");
    return;
  }
  try {
    await api(`/api/projects/${state.currentProjectId}/members`, {
      method: "POST",
      body: JSON.stringify(formData(event.target)),
    });
    event.target.reset();
    showToast("Member added.");
    await loadProject(state.currentProjectId);
  } catch (error) {
    showToast(error.message);
  }
});

$("#taskForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!state.currentProjectId) {
    showToast("Please select a project first.");
    return;
  }
  const payload = formData(event.target);
  await api(`/api/projects/${state.currentProjectId}/tasks`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
  event.target.reset();
  showToast("Task created.");
  await loadProject(state.currentProjectId);
});

loadMe().catch(() => showAuth());
