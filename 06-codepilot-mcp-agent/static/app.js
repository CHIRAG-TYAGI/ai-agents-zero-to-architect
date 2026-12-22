(() => {
  const $ = (selector, root = document) => root.querySelector(selector);
  const state = {
    history: [],
    busy: false,
    runId: null,
    outputCount: 0,
    activeTurnCard: null,
    artifactCounter: 0,
    drawerRawText: "",
    drawerFilename: "artifact.txt",
  };
  const LANG_EXT = {
    python: "py", py: "py", sql: "sql", javascript: "js", js: "js",
    typescript: "ts", ts: "ts", html: "html", css: "css", json: "json",
    bash: "sh", sh: "sh", powershell: "ps1", ps1: "ps1", yaml: "yml", yml: "yml",
    markdown: "md", md: "md",
  };

  const themeSelect = $("#themeSelect");
  const savedTheme = localStorage.getItem("mini-coder-theme") || "linear-dark";
  document.documentElement.dataset.theme = savedTheme;
  themeSelect.value = savedTheme;
  themeSelect.addEventListener("change", () => {
    document.documentElement.dataset.theme = themeSelect.value;
    localStorage.setItem("mini-coder-theme", themeSelect.value);
  });

  function toast(message, error = false) {
    const item = document.createElement("div");
    item.className = `toast${error ? " error" : ""}`;
    item.textContent = message;
    $("#toastRegion").append(item);
    setTimeout(() => item.remove(), 4200);
  }

  async function jsonRequest(url, options = {}) {
    const response = await fetch(url, {
      ...options,
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || `HTTP ${response.status}`);
    return data;
  }

  function triggerDownload(filename, text) {
    const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.append(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }

  function openArtifactDrawer(title, kicker, content, filename) {
    state.drawerRawText = content;
    state.drawerFilename = filename;
    $("#drawerKicker").textContent = kicker;
    $("#drawerTitle").textContent = title;
    $("#drawerFilesList").hidden = true;
    $("#fileContent").hidden = false;
    $("#copyArtifact").hidden = false;
    $("#downloadArtifact").hidden = false;
    $("#fileContent code").textContent = content;
    $("#fileDrawer").hidden = false;
  }

  function appendInlineSegments(parent, text) {
    const regex = /(`[^`\n]+`|\*\*[^*\n]+\*\*)/g;
    let lastIndex = 0;
    for (const match of text.matchAll(regex)) {
      if (match.index > lastIndex) {
        parent.append(document.createTextNode(text.slice(lastIndex, match.index)));
      }
      const token = match[0];
      if (token.startsWith("`")) {
        const code = document.createElement("code");
        code.className = "inline-code";
        code.textContent = token.slice(1, -1);
        parent.append(code);
      } else {
        const strong = document.createElement("strong");
        strong.textContent = token.slice(2, -2);
        parent.append(strong);
      }
      lastIndex = match.index + token.length;
    }
    if (lastIndex < text.length) {
      parent.append(document.createTextNode(text.slice(lastIndex)));
    }
  }

  function renderTextChunk(container, text) {
    const lines = text.split(/\r?\n/);
    let listEl = null;
    for (const line of lines) {
      const trimmed = line.trim();
      const bullet = line.match(/^\s*[-*•]\s+(.*)$/);
      const numbered = line.match(/^\s*\d+\.\s+(.*)$/);
      const heading = line.match(/^#{1,4}\s+(.*)$/);
      if (bullet || numbered) {
        if (!listEl || listEl.tagName !== (numbered ? "OL" : "UL")) {
          listEl = document.createElement(numbered ? "ol" : "ul");
          container.append(listEl);
        }
        const li = document.createElement("li");
        appendInlineSegments(li, (bullet || numbered)[1]);
        listEl.append(li);
        continue;
      }
      listEl = null;
      if (heading) {
        const h = document.createElement("h4");
        appendInlineSegments(h, heading[1]);
        container.append(h);
      } else if (trimmed) {
        const p = document.createElement("p");
        appendInlineSegments(p, line);
        container.append(p);
      }
    }
  }

  function buildArtifactBlock(lang, code) {
    state.artifactCounter += 1;
    const cleanLang = (lang || "text").toLowerCase();
    const ext = LANG_EXT[cleanLang] || "txt";
    const filename = `artifact-${state.artifactCounter}.${ext}`;
    const lineCount = code.split(/\r?\n/).length;

    const wrap = document.createElement("div");
    wrap.className = "artifact-block";

    const head = document.createElement("div");
    head.className = "artifact-head";
    const langTag = document.createElement("span");
    langTag.className = "artifact-lang";
    langTag.textContent = cleanLang;
    const meta = document.createElement("span");
    meta.className = "artifact-meta";
    meta.textContent = `${filename} · ${lineCount} line${lineCount === 1 ? "" : "s"}`;

    const btns = document.createElement("div");
    btns.className = "artifact-btns";

    const copyBtn = document.createElement("button");
    copyBtn.type = "button";
    copyBtn.className = "button button-quiet";
    copyBtn.textContent = "Copy";
    copyBtn.addEventListener("click", async () => {
      await navigator.clipboard.writeText(code).catch(() => {});
      copyBtn.textContent = "Copied";
      setTimeout(() => { copyBtn.textContent = "Copy"; }, 1400);
    });

    const openBtn = document.createElement("button");
    openBtn.type = "button";
    openBtn.className = "button button-quiet";
    openBtn.textContent = "Artifact";
    openBtn.addEventListener("click", () => {
      openArtifactDrawer(filename, `ARTIFACT · ${cleanLang.toUpperCase()}`, code, filename);
    });

    const dlBtn = document.createElement("button");
    dlBtn.type = "button";
    dlBtn.className = "button button-quiet";
    dlBtn.textContent = "Download";
    dlBtn.addEventListener("click", () => triggerDownload(filename, code));

    btns.append(copyBtn, openBtn, dlBtn);
    head.append(langTag, meta, btns);

    const pre = document.createElement("pre");
    pre.className = "artifact-code";
    const codeEl = document.createElement("code");
    codeEl.textContent = code;
    pre.append(codeEl);

    wrap.append(head, pre);
    return wrap;
  }

  function renderRichMarkdown(raw) {
    const root = document.createElement("div");
    root.className = "md-body";
    const fenceRegex = /```([\w-]*)\r?\n([\s\S]*?)```/g;
    let lastIndex = 0;
    for (const match of raw.matchAll(fenceRegex)) {
      if (match.index > lastIndex) {
        renderTextChunk(root, raw.slice(lastIndex, match.index));
      }
      root.append(buildArtifactBlock(match[1], match[2].replace(/\r?\n$/, "")));
      lastIndex = match.index + match[0].length;
    }
    if (lastIndex < raw.length) {
      renderTextChunk(root, raw.slice(lastIndex));
    }
    return root;
  }

  function addCard(type, title, body, className = "") {
    const card = document.createElement("article");
    card.className = `task-card ${className}`.trim();
    const head = document.createElement("div");
    head.className = "task-card-header";
    head.textContent = title;
    card.append(head);
    if (body !== undefined && body !== null && body !== "") {
      const content = document.createElement("div");
      content.className = "task-card-body";
      if (typeof body === "string") content.textContent = body;
      else content.append(body);
      card.append(content);
    }
    $("#taskStream").append(card);
    card.scrollIntoView({ block: "nearest", behavior: "smooth" });
    return card;
  }

  function setTurnStatus(text) {
    if (!state.activeTurnCard) return;
    const body = state.activeTurnCard.querySelector(".task-card-body");
    if (body) body.textContent = text;
  }

  function logOutput(tool, output) {
    const area = $("#consoleOutput");
    if (state.outputCount === 0) area.replaceChildren();
    const entry = document.createElement("div");
    entry.className = "console-entry";
    const title = document.createElement("strong");
    title.textContent = tool;
    const pre = document.createElement("pre");
    pre.textContent = output || "(no output)";
    entry.append(title, pre);
    area.append(entry);
    state.outputCount += 1;
    $("#consoleCount").textContent = String(state.outputCount);
  }

  async function refreshHealth() {
    try {
      const data = await jsonRequest("/api/health");
      $("#workspacePath").textContent = data.workspace_root;
      $("#workspacePath").title = data.workspace_root;
      $("#modelName").textContent = data.model;
      const status = data.llm_status;
      $("#statusLabel").textContent = status === "connected" ? "LLM connected" : status.replaceAll("_", " ");
      $("#statusDot").className = `status-dot ${status === "connected" ? "connected" : ["unreachable", "invalid_url", "auth_required", "unavailable"].includes(status) ? "bad" : ""}`;
    } catch (_error) {
      $("#statusLabel").textContent = "Backend unavailable";
      $("#statusDot").className = "status-dot bad";
    }
  }

  async function openFilesDrawer() {
    const list = $("#drawerFilesList");
    list.replaceChildren();
    $("#drawerKicker").textContent = "WORKSPACE";
    $("#drawerTitle").textContent = "Project files";
    list.hidden = false;
    $("#fileContent").hidden = true;
    $("#copyArtifact").hidden = true;
    $("#downloadArtifact").hidden = true;
    $("#fileDrawer").hidden = false;
    try {
      const data = await jsonRequest("/api/files");
      if (data.error) { list.textContent = data.error; return; }
      if (!data.files.length) { list.innerHTML = '<div class="muted small">No files in workspace.</div>'; return; }
      for (const path of data.files) {
        const isDir = path.endsWith("/");
        const row = document.createElement("button");
        row.type = "button";
        row.className = `file-row${isDir ? " directory" : ""}`;
        row.style.paddingLeft = `${8 + Math.min(path.split("/").length - 1, 6) * 12}px`;
        const icon = document.createElement("span");
        icon.className = "file-icon";
        icon.textContent = isDir ? "▸" : "◇";
        const label = document.createElement("span");
        label.textContent = path.split("/").filter(Boolean).at(-1) || path;
        row.title = path;
        row.append(icon, label);
        if (isDir) { row.disabled = true; } else { row.addEventListener("click", () => openFile(path)); }
        list.append(row);
      }
    } catch (error) {
      list.textContent = error.message;
    }
  }

  async function openFile(path) {
    try {
      const data = await jsonRequest(`/api/file?path=${encodeURIComponent(path)}&start_line=1&end_line=300`);
      const name = data.path.split("/").at(-1) || "file.txt";
      openArtifactDrawer(data.path, "CODE VIEWER", data.content, name);
    } catch (error) {
      toast(error.message, true);
    }
  }

  $("#openFiles").addEventListener("click", openFilesDrawer);
  $("#changeWorkspace").addEventListener("click", async () => {
    const current = $("#workspacePath").textContent;
    const path = window.prompt("Enter an existing workspace folder path:", current);
    if (!path) return;
    try {
      await jsonRequest("/api/workspace", { method: "POST", body: JSON.stringify({ path }) });
      await refreshHealth();
      toast("Workspace changed.");
    } catch (error) {
      toast(error.message, true);
    }
  });
  $("#copyArtifact").addEventListener("click", async () => {
    if (!state.drawerRawText) return;
    await navigator.clipboard.writeText(state.drawerRawText).catch(() => {});
    toast("Copied to clipboard.");
  });
  $("#downloadArtifact").addEventListener("click", () => {
    if (!state.drawerRawText) return;
    triggerDownload(state.drawerFilename, state.drawerRawText);
  });
  $("#exportChat").addEventListener("click", () => {
    if (!state.history.length) {
      toast("No completed messages to export yet.", true);
      return;
    }
    const md = state.history
      .map((m) => `## ${m.role === "user" ? "User" : "CodePilot MCP"}\n\n${m.content}`)
      .join("\n\n---\n\n");
    triggerDownload("codepilot-chat-export.md", md);
  });
  $("#closeDrawer").addEventListener("click", () => { $("#fileDrawer").hidden = true; });
  $("#fileDrawer").addEventListener("click", event => { if (event.target === $("#fileDrawer")) $("#fileDrawer").hidden = true; });
  document.addEventListener("keydown", event => { if (event.key === "Escape") $("#fileDrawer").hidden = true; });

  function diffMarkup(text) {
    const pre = document.createElement("pre");
    for (const line of text.split("\n")) {
      const span = document.createElement("span");
      span.className = "diff-line";
      if (line.startsWith("+")) span.classList.add("diff-add");
      else if (line.startsWith("-")) span.classList.add("diff-del");
      else if (line.startsWith("@@") || line.startsWith("---") || line.startsWith("+++")) span.classList.add("diff-meta");
      span.textContent = line;
      pre.append(span);
    }
    return pre;
  }

  async function resolveApproval(runId, approvalId, approved, card, badge) {
    for (const button of card.querySelectorAll("button")) button.disabled = true;
    try {
      await jsonRequest("/api/approve", {
        method: "POST",
        body: JSON.stringify({ run_id: runId, approval_id: approvalId, approved }),
      });
      badge.textContent = approved ? "Approved" : "Rejected";
      badge.style.color = approved ? "var(--green)" : "var(--red)";
    } catch (error) {
      badge.textContent = "Approval expired";
      toast(error.message, true);
    }
  }

  function approvalCard(data) {
    const card = document.createElement("article");
    card.className = "approval-card";
    const header = document.createElement("div");
    header.className = "approval-head";
    const name = document.createElement("strong");
    name.textContent = `Approval required · ${data.tool}`;
    const badge = document.createElement("span");
    badge.className = "approval-badge";
    badge.textContent = "Waiting";
    header.append(name, badge);
    const detail = document.createElement("pre");
    detail.className = "approval-detail";
    detail.append(data.detail_type === "diff" ? diffMarkup(data.detail || "(empty diff)") : document.createTextNode(data.detail || "(empty)"));
    const actions = document.createElement("div");
    actions.className = "approval-actions";
    const reject = document.createElement("button");
    reject.type = "button";
    reject.className = "button button-reject";
    reject.textContent = "Reject";
    const approve = document.createElement("button");
    approve.type = "button";
    approve.className = "button button-approve";
    approve.textContent = "Approve";
    reject.addEventListener("click", () => resolveApproval(data.run_id, data.approval_id, false, card, badge));
    approve.addEventListener("click", () => resolveApproval(data.run_id, data.approval_id, true, card, badge));
    actions.append(reject, approve);
    card.append(header, detail, actions);
    $("#taskStream").append(card);
    card.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }

  function handleEvent(name, data, assistantParts) {
    if (name === "turn_start") {
      state.activeTurnCard = addCard("turn", `Turn ${data.turn} / ${data.max_turns}`, "Model is working…", "tool-card");
    } else if (name === "reasoning") {
      const details = document.createElement("details");
      details.className = "reasoning-card";
      const summary = document.createElement("summary");
      summary.textContent = `Reasoning · turn ${data.turn} (collapsed)`;
      const body = document.createElement("div");
      body.className = "task-card-body";
      body.textContent = data.content;
      details.append(summary, body);
      $("#taskStream").append(details);
    } else if (name === "tool_call") {
      setTurnStatus(`Calling tool: ${data.tool}`);
      const card = document.createElement("article");
      card.className = "task-card tool-card";
      const header = document.createElement("div");
      header.className = "task-card-header";
      header.textContent = `Tool call · ${data.tool}`;
      const pre = document.createElement("pre");
      pre.className = "task-card-body";
      pre.textContent = JSON.stringify(data.arguments, null, 2);
      card.append(header, pre);
      $("#taskStream").append(card);
      card.scrollIntoView({ block: "nearest", behavior: "smooth" });
    } else if (name === "tool_result") {
      const body = document.createElement("pre");
      body.textContent = data.output || "(no output)";
      addCard("result", `Tool result · ${data.tool}`, body, data.is_error ? "answer-error" : "");
      logOutput(data.tool, data.output || "(no output)");
    } else if (name === "approval_required") {
      setTurnStatus(`Waiting for approval (${data.tool})…`);
      approvalCard(data);
    } else if (name === "approval_resolved") {
      logOutput("Approval", data.approved ? "User approved the action." : "User declined the action.");
    } else if (name === "usage") {
      const card = document.createElement("article");
      card.className = "task-card";
      const header = document.createElement("div");
      header.className = "task-card-header";
      header.textContent = `Turn ${data.turn} usage`;
      const badge = document.createElement("span");
      badge.className = "usage-badge";
      badge.textContent = `${data.latency_ms ?? "?"} ms · in ${data.prompt_tokens ?? "?"} · out ${data.completion_tokens ?? "?"}`;
      header.append(badge);
      card.append(header);
      $("#taskStream").append(card);
    } else if (name === "answer") {
      setTurnStatus("Completed");
      const content = data.content || "";
      assistantParts.push(content);
      addCard("answer", "CodePilot MCP", renderRichMarkdown(content), "answer");
    } else if (name === "error") {
      setTurnStatus("Stopped with error");
      addCard("error", "Agent error", data.message || "Unknown error", "answer-error");
      logOutput("Error", data.message || "Unknown error");
    }
  }

  async function consumeSSE(response, assistantParts) {
    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      throw new Error(data.detail || `HTTP ${response.status}`);
    }
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { value, done } = await reader.read();
      buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
      let boundary;
      while ((boundary = buffer.search(/\r?\n\r?\n/)) >= 0) {
        const block = buffer.slice(0, boundary);
        const sep = buffer.slice(boundary).match(/^\r?\n\r?\n/)[0];
        buffer = buffer.slice(boundary + sep.length);
        let name = "message";
        const dataLines = [];
        for (const line of block.split(/\r?\n/)) {
          if (line.startsWith("event:")) name = line.slice(6).trim();
          else if (line.startsWith("data:")) dataLines.push(line.slice(5).trimStart());
        }
        if (dataLines.length) {
          try {
            const data = JSON.parse(dataLines.join("\n"));
            state.runId = data.run_id || state.runId;
            handleEvent(name, data, assistantParts);
          } catch { /* Ignore malformed UI events; server reports errors separately. */ }
        }
      }
      if (done) break;
    }
  }

  async function runTask(prompt) {
    if (state.busy) return;
    state.busy = true;
    $("#sendTask").disabled = true;
    $("#taskInput").disabled = true;
    $("#emptyState")?.remove();
    addCard("user", "You", prompt, "user");
    const priorHistory = state.history.slice();
    const assistantParts = [];
    try {
      const response = await fetch("/api/chat/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json", "Accept": "text/event-stream" },
        body: JSON.stringify({ prompt, history: priorHistory }),
      });
      await consumeSSE(response, assistantParts);
      if (assistantParts.length) {
        state.history.push({ role: "user", content: prompt });
        state.history.push({ role: "assistant", content: assistantParts.join("\n") });
      }
    } catch (error) {
      setTurnStatus("Connection error");
      addCard("error", "Connection error", error.message, "answer-error");
      logOutput("Connection", error.message);
    } finally {
      state.busy = false;
      state.runId = null;
      state.activeTurnCard = null;
      $("#sendTask").disabled = false;
      $("#taskInput").disabled = false;
      $("#taskInput").focus();
      refreshHealth();
    }
  }

  $("#taskForm").addEventListener("submit", event => {
    event.preventDefault();
    const text = $("#taskInput").value.trim();
    if (!text) return;
    $("#taskInput").value = "";
    runTask(text);
  });
  $("#taskInput").addEventListener("keydown", event => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      $("#taskForm").requestSubmit();
    }
  });
  document.querySelectorAll(".chip").forEach(chip => chip.addEventListener("click", () => {
    $("#taskInput").value = chip.dataset.prompt || "";
    $("#taskInput").focus();
  }));
  $("#newTask").addEventListener("click", () => {
    if (state.busy) {
      toast("Wait for the running task to finish before starting a new one.", true);
      return;
    }
    state.history = [];
    state.outputCount = 0;
    state.artifactCounter = 0;
    $("#consoleCount").textContent = "0";
    $("#consoleOutput").innerHTML = '<div class="muted small">Tool and verification output appears here.</div>';
    $("#taskStream").replaceChildren();
    $("#taskStream").innerHTML = '<div id="emptyState" class="empty-state"><div class="empty-orbit">✳</div><strong>Your agent workspace is ready</strong><span>Start with a task above or write your own below.</span></div>';
    $("#taskInput").value = "";
  });

  refreshHealth();
  setInterval(refreshHealth, 15000);
})();
