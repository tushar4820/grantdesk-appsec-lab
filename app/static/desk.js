"use strict";

const byId = id => document.getElementById(id);
const tabs = document.querySelectorAll("[data-filter]");
const dialog = byId("composer");
const dateFormat = new Intl.DateTimeFormat("en-GB", {
  day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit"
});

let directory;
let viewer;
let requests = [];
let filter = "all";
let selected;
let busy = false;

function notify(message, error = false) {
  const banner = byId("notice");
  banner.textContent = message;
  banner.hidden = !message;
  banner.classList.toggle("error", error);
  if (error) banner.scrollIntoView({ block: "nearest" });
}

function showLogin() {
  dialog.close();
  requests = [];
  viewer = null;
  selected = null;
  byId("list").replaceChildren();
  byId("timeline").replaceChildren();
  byId("reason").textContent = "";
  byId("author").textContent = "";
  byId("resource").textContent = "";
  byId("desk").hidden = byId("account").hidden = true;
  byId("login").hidden = false;
  byId("password").value = "";
  byId("create").reset();
  byId("outcome").reset();
}

async function api(path, data) {
  const headers = { "X-Grantdesk": "web" };
  const options = { headers };
  if (data) {
    options.method = "POST";
    options.body = JSON.stringify(data);
    headers["Content-Type"] = "application/json";
    if (viewer) headers["X-Viewer"] = viewer;
  }
  const response = await fetch("/api/" + path, options);
  if (response.status === 401 && path !== "login") {
    const expired = Boolean(viewer);
    showLogin();
    if (expired) throw new Error("Your session ended. Please sign in again.");
    return null;
  }
  if (!response.ok) {
    const problem = await response.json().catch(() => ({}));
    throw new Error(problem.detail || "Could not save changes. Refresh and try again.");
  }
  return response.json();
}

async function perform(task) {
  if (busy) return;
  busy = true;
  notify("");
  byId("formError").hidden = true;
  document.querySelectorAll("button").forEach(button => button.disabled = true);
  try {
    await task();
  } catch (error) {
    if (dialog.open) {
      byId("formError").textContent = error.message;
      byId("formError").hidden = false;
    } else {
      notify(error.message, true);
    }
  } finally {
    busy = false;
    document.querySelectorAll("button").forEach(button => button.disabled = false);
  }
}

function statusLabel(node, status) {
  node.className = "state " + status;
  node.textContent = status[0].toUpperCase() + status.slice(1);
}

function activity(description, timestamp, note) {
  const event = document.createElement("li");
  const date = document.createElement("time");
  date.dateTime = new Date(timestamp * 1000).toISOString();
  date.textContent = dateFormat.format(timestamp * 1000);
  event.append(description, date);
  if (note) {
    const paragraph = document.createElement("p");
    paragraph.textContent = note;
    event.append(paragraph);
  }
  byId("timeline").append(event);
}

function showRequest(item) {
  selected = item.id;
  byId("detail").hidden = false;
  byId("number").textContent = "REQUEST #" + selected;
  byId("resource").textContent = directory.resources[item.resource];
  byId("author").textContent = "Requested by " + item.requester;
  byId("reason").textContent = item.reason;
  statusLabel(byId("status"), item.status);
  byId("timeline").replaceChildren();
  activity("Submitted by " + item.requester, item.created);
  if (item.recorded) {
    activity(byId("status").textContent + " by " + item.decided_by, item.recorded, item.note);
  }
  byId("outcome").reset();
  byId("outcome").hidden = !item.can_review && !item.can_cancel;
  byId("noteLabel").textContent = item.can_review ? "Review note" : "Cancellation reason";
  byId("note").placeholder = item.can_review
    ? "Explain your decision (5–240 characters)" : "Why cancel? (5–240 characters)";
  for (const button of byId("outcome").querySelectorAll("button")) {
    button.hidden = button.value === "cancelled" ? !item.can_cancel : !item.can_review;
  }
  byId("own").hidden = !item.can_cancel || directory.people[viewer].role !== "Reviewer";
  for (const entry of byId("list").children) {
    entry.setAttribute("aria-current", String(Number(entry.dataset.id) === selected));
  }
}

function renderList() {
  const visible = requests.filter(item => {
    if (filter === "mine") return item.owner === viewer;
    if (filter === "pending") return item.status === "pending";
    if (filter === "closed") return item.status !== "pending";
    return true;
  });
  tabs.forEach(tab => tab.setAttribute("aria-pressed", String(tab.dataset.filter === filter)));
  byId("count").textContent = requests.filter(item => item.status === "pending").length;
  byId("list").replaceChildren();
  byId("empty").hidden = visible.length > 0;
  byId("detail").hidden = visible.length === 0;
  for (const item of visible) {
    const entry = byId("rowTemplate").content.firstElementChild.cloneNode(true);
    entry.dataset.id = item.id;
    entry.querySelector("strong").textContent = directory.resources[item.resource];
    entry.querySelector(".by").textContent = item.requester;
    entry.querySelector(".ref").textContent = "#" + item.id;
    statusLabel(entry.querySelector(".state"), item.status);
    entry.onclick = () => {
      notify("");
      showRequest(item);
      if (matchMedia("(max-width: 750px)").matches) byId("detail").scrollIntoView();
    };
    byId("list").append(entry);
  }
  if (visible.length) showRequest(visible.find(item => item.id === selected) || visible[0]);
}

async function refresh() {
  const inbox = await api("requests");
  if (!inbox) return;
  if (inbox.username !== viewer) {
    selected = null;
    filter = "all";
  }
  viewer = inbox.username;
  requests = inbox.items;
  const person = directory.people[viewer];
  byId("who").textContent = person.name + " · " + person.role;
  byId("mine").hidden = person.role !== "Reviewer";
  byId("login").hidden = true;
  byId("desk").hidden = byId("account").hidden = false;
  renderList();
}

byId("login").onsubmit = event => {
  event.preventDefault();
  perform(async () => {
    const data = Object.fromEntries(new FormData(byId("login")));
    await api("login", data);
    byId("password").value = "";
    await refresh();
  });
};
byId("logout").onclick = () => perform(async () => {
  await api("logout", {});
  showLogin();
});
byId("refresh").onclick = () => perform(refresh);

tabs.forEach(tab => tab.onclick = () => {
  filter = tab.dataset.filter;
  notify("");
  renderList();
});
byId("new").onclick = () => {
  byId("formError").hidden = true;
  byId("create").reset();
  const choices = byId("choice");
  for (const option of choices.options) {
    const open = requests.find(item => item.owner === viewer && item.resource === option.value
      && (item.status === "pending" || item.status === "approved"));
    option.disabled = Boolean(open);
    option.textContent = directory.resources[option.value] + (open ? " (" + open.status + ")" : "");
  }
  const first = Array.from(choices.options).find(option => !option.disabled);
  if (!first) {
    notify("All resources already have a pending request or approval for your account.");
    return;
  }
  choices.value = first.value;
  dialog.showModal();
};
byId("dismiss").onclick = () => dialog.close();
byId("create").onsubmit = event => {
  event.preventDefault();
  perform(async () => {
    const result = await api("requests", Object.fromEntries(new FormData(byId("create"))));
    if (!result) return;
    dialog.close();
    filter = "all";
    selected = result.id;
    await refresh();
    notify("Request #" + result.id + " submitted for review.");
  });
};
byId("outcome").onsubmit = event => {
  event.preventDefault();
  const status = event.submitter.value;
  perform(async () => {
    const result = await api("requests/" + selected + "/outcome", {
      status, note: byId("note").value
    });
    if (!result) return;
    filter = "all";
    await refresh();
    notify("Request #" + result.id + " " + result.status + ".");
  });
};

perform(async () => {
  directory = await api("directory");
  for (const [username, person] of Object.entries(directory.people)) {
    const label = document.createElement("label");
    const radio = document.createElement("input");
    radio.type = "radio";
    radio.name = "username";
    radio.value = username;
    radio.checked = username === "asha";
    const role = document.createElement("small");
    role.textContent = person.role;
    label.append(radio, person.name, role);
    byId("people").append(label);
  }
  for (const [key, label] of Object.entries(directory.resources)) {
    byId("choice").add(new Option(label, key));
  }
  await refresh();
});
