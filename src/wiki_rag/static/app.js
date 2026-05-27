const form = document.getElementById("form");
const qEl = document.getElementById("q");
const btn = document.getElementById("ask");
const answerEl = document.getElementById("answer");
const sourcesEl = document.getElementById("sources");
const sourcesList = document.getElementById("sources-list");
const historyEl = document.getElementById("history");
const newChatBtn = document.getElementById("new-chat");

let activeChatId = null;

// Enter sends, Shift+Enter inserts a newline.
qEl.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    form.requestSubmit();
  }
});

function renderMarkdown(text) {
  // marked converts markdown to HTML; DOMPurify strips anything dangerous
  // before it touches innerHTML (script tags, onclick, javascript: URLs, etc).
  return DOMPurify.sanitize(marked.parse(text));
}

function truncate(s, n) {
  return s.length > n ? s.slice(0, n).trimEnd() + "..." : s;
}

function renderSources(sources) {
  sourcesList.replaceChildren();
  if (!sources || sources.length === 0) {
    sourcesEl.classList.add("hidden");
    return;
  }
  for (const s of sources) {
    const li = document.createElement("li");
    li.textContent = s;
    sourcesList.appendChild(li);
  }
  sourcesEl.classList.remove("hidden");
}

function setActive(id) {
  activeChatId = id;
  document.querySelectorAll(".history-item").forEach((el) => {
    el.classList.toggle("active", Number(el.dataset.id) === id);
  });
}

async function loadHistory() {
  const res = await fetch("/history");
  const items = await res.json();
  historyEl.replaceChildren();

  if (items.length === 0) {
    const empty = document.createElement("div");
    empty.className = "history-empty";
    empty.textContent = "No conversations yet.";
    historyEl.appendChild(empty);
    return;
  }

  for (const item of items) {
    const row = document.createElement("div");
    row.className = "history-item";
    row.dataset.id = item.id;
    if (item.id === activeChatId) row.classList.add("active");

    const label = document.createElement("span");
    label.className = "label";
    label.textContent = truncate(item.question, 60);
    label.title = item.question;

    const del = document.createElement("button");
    del.className = "delete";
    del.type = "button";
    del.textContent = "×"; // multiplication sign
    del.title = "Delete";
    del.addEventListener("click", async (e) => {
      e.stopPropagation();
      await fetch(`/history/${item.id}`, { method: "DELETE" });
      if (item.id === activeChatId) startNewChat();
      loadHistory();
    });

    row.appendChild(label);
    row.appendChild(del);
    row.addEventListener("click", () => showChat(item.id));

    historyEl.appendChild(row);
  }
}

async function showChat(id) {
  const res = await fetch(`/history/${id}`);
  if (!res.ok) return;
  const chat = await res.json();
  qEl.value = chat.question;
  answerEl.classList.remove("hidden", "error");
  answerEl.innerHTML = renderMarkdown(chat.answer);
  renderSources(chat.sources);
  setActive(id);
}

function startNewChat() {
  qEl.value = "";
  answerEl.classList.add("hidden");
  answerEl.replaceChildren();
  sourcesEl.classList.add("hidden");
  sourcesList.replaceChildren();
  setActive(null);
  qEl.focus();
}

newChatBtn.addEventListener("click", startNewChat);

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const question = qEl.value.trim();
  if (!question) return;

  btn.disabled = true;
  btn.textContent = "Thinking...";
  answerEl.classList.remove("hidden", "error");
  answerEl.classList.add("thinking");
  answerEl.textContent = "Thinking...";
  sourcesEl.classList.add("hidden");
  sourcesList.replaceChildren();

  try {
    const res = await fetch("/query", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ question }),
    });
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}: ${await res.text()}`);
    }
    const data = await res.json();
    answerEl.classList.remove("thinking");
    answerEl.innerHTML = renderMarkdown(data.answer);
    renderSources(data.sources);
    activeChatId = data.id;
    await loadHistory();
  } catch (err) {
    answerEl.classList.remove("thinking");
    answerEl.classList.add("error");
    answerEl.textContent = `Error: ${err.message}`;
  } finally {
    btn.disabled = false;
    btn.textContent = "Ask";
  }
});

loadHistory();
