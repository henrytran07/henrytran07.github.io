(() => {
  const panel = document.getElementById("chat-panel");
  const launcher = document.querySelector("[data-chat-open]");
  if (!panel || !launcher) return;

  const apiBaseMeta = document.querySelector('meta[name="api-base"]');
  const API_BASE = (apiBaseMeta && apiBaseMeta.content.trim())
    || (location.hostname.endsWith("github.io") ? "https://henrytran07-github-io.vercel.app" : "");
  const STORAGE_KEY = "loc-ai-conversation";
  const MAX_CHARS = 600;
  const HISTORY_TURNS = 8;
  const TIMEOUT_MS = 30000;
  const LEAVE_DELAY_MS = 450;
  const EMAIL = "henrytran07@ucla.edu";
  const ACTION_KINDS = new Map([
    ["navigate", ["page"]],
    ["scroll", ["section"]],
    ["open_project", ["project"]],
    ["open_publication", ["publication"]],
  ]);
  const STATUSES = ["leaving", "done", "failed", "invalid"];
  const KIND_HINTS = {
    page: "Page", section: "Section", project: "Case study", publication: "Research page",
    file: "PDF", external: "Opens in a new tab",
  };

  const log = panel.querySelector("[data-chat-log]");
  const empty = panel.querySelector("[data-chat-empty]");
  const form = panel.querySelector("[data-chat-form]");
  const input = panel.querySelector("[data-chat-input]");
  const sendButton = panel.querySelector("[data-chat-send]");
  const clearButton = panel.querySelector("[data-chat-clear]");
  const closeButton = panel.querySelector("[data-chat-close]");
  const counter = panel.querySelector("[data-chat-count]");
  const followups = panel.querySelector("[data-chat-followups]");
  const compact = window.matchMedia("(max-width: 30rem)");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  const routes = new Map();
  try {
    const listed = JSON.parse(document.getElementById("site-routes").textContent);
    listed.forEach((item) => {
      if (item && typeof item.id === "string" && typeof item.href === "string") routes.set(item.id, item);
    });
  } catch (error) {}

  const state = { messages: [], suggestions: [], reopen: false };
  let pending = false;

  const isText = (value, limit) => typeof value === "string" && value.length > 0 && value.length <= limit;

  function cleanMessage(item) {
    if (!item || !isText(item.content, 4000) || (item.role !== "user" && item.role !== "assistant")) return null;
    const message = { role: item.role, content: item.content };
    if (item.role === "assistant") {
      if (item.action && isText(item.action.type, 40) && isText(item.action.target, 80)) {
        message.action = { type: item.action.type, target: item.action.target };
        message.status = STATUSES.includes(item.status) ? item.status : "done";
      }
      if (Array.isArray(item.cards)) {
        message.cards = item.cards.filter((id) => isText(id, 80) && routes.has(id)).slice(0, 3);
      }
    }
    return message;
  }

  function load() {
    try {
      const saved = JSON.parse(sessionStorage.getItem(STORAGE_KEY) || "null");
      const list = Array.isArray(saved) ? saved : (saved && Array.isArray(saved.messages) ? saved.messages : []);
      state.messages = list.map(cleanMessage).filter(Boolean).slice(-60);
      if (saved && !Array.isArray(saved)) {
        state.suggestions = Array.isArray(saved.suggestions)
          ? saved.suggestions.filter((text) => isText(text, 80)).slice(0, 3) : [];
        state.reopen = saved.reopen === true;
      }
    } catch (error) {}
  }

  function save() {
    try {
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch (error) {}
  }

  const normalizePath = (path) => path.replace(/index\.html$/, "").replace(/\/+$/, "") || "/";
  const onPage = (destination) => normalizePath(location.pathname) === normalizePath(destination.path);

  function resolveAction(action) {
    if (!action || typeof action !== "object" || Array.isArray(action)) return null;
    const kinds = typeof action.type === "string" ? ACTION_KINDS.get(action.type) : null;
    const destination = typeof action.target === "string" ? routes.get(action.target) : null;
    if (!kinds || !destination || !kinds.includes(destination.kind)) return null;
    if (destination.external || typeof destination.path !== "string") return null;
    if (!destination.path.startsWith("/") || destination.path.startsWith("//")) return null;
    return destination;
  }

  function showOnPage(destination) {
    const target = destination.section ? document.getElementById(destination.section) : document.body;
    if (!target) return false;
    const behavior = reducedMotion.matches ? "auto" : "smooth";
    if (destination.section) {
      target.scrollIntoView({ behavior, block: "start" });
      history.replaceState(null, "", `#${destination.section}`);
    } else {
      window.scrollTo({ top: 0, behavior });
      history.replaceState(null, "", location.pathname);
    }
    return true;
  }

  function leaveFor(destination) {
    state.reopen = !compact.matches;
    save();
    window.setTimeout(() => window.location.assign(destination.href), LEAVE_DELAY_MS);
  }

  function perform(message) {
    const destination = resolveAction(message.action);
    if (!destination) {
      message.status = "invalid";
    } else if (onPage(destination)) {
      message.status = showOnPage(destination) ? "done" : "failed";
      if (message.status === "done" && compact.matches) window.setTimeout(close, 600);
    } else {
      message.status = "leaving";
      leaveFor(destination);
    }
    save();
    render();
  }

  function settleArrival() {
    state.messages.forEach((message) => {
      if (message.status !== "leaving") return;
      const destination = resolveAction(message.action);
      message.status = destination && onPage(destination) ? "done" : "failed";
    });
  }

  const escapeHTML = (value) => String(value).replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[char]);

  function inline(text) {
    const codes = [];
    let html = escapeHTML(text).replace(/`([^`\n]+)`/g, (match, code) => {
      codes.push(`<code>${code}</code>`);
      return `\u0000${codes.length - 1}\u0000`;
    });
    html = html.replace(/\[([^\]\n]+)\]\(((?:https?:\/\/|mailto:)[^\s)]+)\)/g,
      (match, label, url) => `<a href="${url}" rel="noopener noreferrer" target="_blank">${label}</a>`);
    html = html.replace(/(^|[\s(])((?:https?:\/\/)[^\s<)]+[^\s<).,;:!?])/g,
      (match, lead, url) => `${lead}<a href="${url}" rel="noopener noreferrer" target="_blank">${url}</a>`);
    html = html.replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>");
    html = html.replace(/(^|[^*\w])\*([^*\n]+)\*(?!\w)/g, "$1<em>$2</em>");
    return html.replace(/\u0000(\d+)\u0000/g, (match, index) => codes[Number(index)]);
  }

  function renderMarkdown(source) {
    const lines = String(source).replace(/\r\n?/g, "\n").split("\n");
    const out = [];
    let paragraph = [];
    let list = null;

    const flushParagraph = () => {
      if (paragraph.length) out.push(`<p>${paragraph.map(inline).join("<br>")}</p>`);
      paragraph = [];
    };
    const flushList = () => {
      if (list) out.push(`<${list.tag}>${list.items.map((item) => `<li>${inline(item)}</li>`).join("")}</${list.tag}>`);
      list = null;
    };

    for (let index = 0; index < lines.length; index += 1) {
      const line = lines[index];
      if (/^\s*```/.test(line)) {
        flushParagraph();
        flushList();
        const code = [];
        index += 1;
        while (index < lines.length && !/^\s*```/.test(lines[index])) {
          code.push(lines[index]);
          index += 1;
        }
        out.push(`<pre tabindex="0"><code>${escapeHTML(code.join("\n"))}</code></pre>`);
        continue;
      }
      const bullet = line.match(/^\s*[-*•]\s+(.*)$/);
      const numbered = line.match(/^\s*\d+[.)]\s+(.*)$/);
      if (bullet || numbered) {
        flushParagraph();
        const tag = bullet ? "ul" : "ol";
        if (list && list.tag !== tag) flushList();
        if (!list) list = { tag, items: [] };
        list.items.push((bullet || numbered)[1]);
        continue;
      }
      if (!line.trim()) {
        flushParagraph();
        flushList();
        continue;
      }
      flushList();
      const heading = line.match(/^\s*#{1,6}\s+(.*)$/);
      if (heading) {
        flushParagraph();
        out.push(`<p><strong>${inline(heading[1])}</strong></p>`);
        continue;
      }
      paragraph.push(line);
    }
    flushParagraph();
    flushList();
    return out.join("");
  }

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function statusLine(message) {
    const destination = resolveAction(message.action);
    const label = destination ? destination.label : "";
    const text = {
      leaving: `Opening ${label}\u2026`,
      done: destination && destination.section ? `Showing ${label}` : `Opened ${label}`,
      failed: "That page couldn't be opened. Use the menu at the top instead.",
      invalid: "That destination isn't part of this site, so nothing was opened.",
    }[message.status];
    const line = element("p", `message__status message__status--${message.status}`);
    line.append(element("span", "message__status-mark"), element("span", "", text));
    return line;
  }

  function followLink(destination, event) {
    if (destination.external || destination.kind === "file") return;
    if (onPage(destination)) {
      event.preventDefault();
      if (showOnPage(destination) && compact.matches) close();
      return;
    }
    state.reopen = !compact.matches;
    save();
  }

  function card(id) {
    const destination = routes.get(id);
    if (!destination) return null;
    const link = element("a", "chat-card");
    link.href = destination.href;
    if (destination.external || destination.kind === "file") {
      link.target = "_blank";
      link.rel = "noopener noreferrer";
    }
    link.append(
      element("span", "chat-card__label", destination.label),
      element("span", "chat-card__hint", KIND_HINTS[destination.kind] || ""),
    );
    if (destination.description) link.append(element("span", "chat-card__text", destination.description));
    link.addEventListener("click", (event) => followLink(destination, event));
    return link;
  }

  function scrollToEnd() {
    log.scrollTop = log.scrollHeight;
  }

  function renderFollowups() {
    followups.replaceChildren();
    const last = state.messages[state.messages.length - 1];
    const show = !pending && last && last.role === "assistant" && state.suggestions.length > 0;
    followups.hidden = !show;
    if (!show) return;
    state.suggestions.forEach((text) => {
      const button = element("button", "", text);
      button.type = "button";
      button.addEventListener("click", () => send(text));
      followups.append(button);
    });
  }

  function render() {
    log.querySelectorAll(".message, .chat-cards").forEach((node) => node.remove());
    empty.hidden = state.messages.length > 0;
    clearButton.disabled = state.messages.length === 0 || pending;
    state.messages.forEach((message) => {
      const bubble = element("div", `message message--${message.role === "user" ? "user" : "bot"}`);
      if (message.role === "user") bubble.textContent = message.content;
      else bubble.innerHTML = renderMarkdown(message.content);
      if (message.action) bubble.append(statusLine(message));
      log.append(bubble);
      const cards = (message.cards || []).map(card).filter(Boolean);
      if (cards.length) {
        const group = element("div", "chat-cards");
        group.append(...cards);
        log.append(group);
      }
    });
    renderFollowups();
    scrollToEnd();
  }

  function showTyping() {
    const bubble = element("div", "message message--bot");
    bubble.dataset.typing = "";
    bubble.innerHTML = '<span class="visually-hidden">loc ai is working</span><span class="typing" aria-hidden="true"><i></i><i></i><i></i></span>';
    log.append(bubble);
    scrollToEnd();
    return bubble;
  }

  function showError(text, retry) {
    const bubble = element("div", "message message--error");
    bubble.setAttribute("role", "alert");
    bubble.append(element("p", "", text));
    if (retry) {
      const button = element("button", "", "Try again");
      button.type = "button";
      button.addEventListener("click", () => {
        bubble.remove();
        request();
      });
      bubble.append(button);
    }
    log.append(bubble);
    scrollToEnd();
  }

  function setPending(value) {
    pending = value;
    input.readOnly = value;
    syncInput();
    clearButton.disabled = state.messages.length === 0 || value;
    renderFollowups();
  }

  function syncInput() {
    const length = input.value.trim().length;
    sendButton.disabled = pending || length === 0 || input.value.length > MAX_CHARS;
    const remaining = MAX_CHARS - input.value.length;
    counter.hidden = remaining > 100;
    counter.textContent = `${remaining} left`;
    counter.classList.toggle("is-over", remaining <= 0);
    input.style.height = "auto";
    input.style.height = `${Math.min(input.scrollHeight, 120)}px`;
  }

  function accept(data) {
    const text = data && (isText(data.message, 4000) ? data.message : (isText(data.reply, 4000) ? data.reply : ""));
    if (!text || !text.trim()) return null;
    const message = { role: "assistant", content: text.trim() };
    if (data.action !== undefined && data.action !== null) {
      const valid = resolveAction(data.action);
      message.action = valid
        ? { type: data.action.type, target: data.action.target }
        : { type: "navigate", target: "" };
      message.status = valid ? "leaving" : "invalid";
    }
    if (Array.isArray(data.cards)) {
      message.cards = data.cards.filter((id) => isText(id, 80) && routes.has(id)).slice(0, 3);
    }
    state.suggestions = Array.isArray(data.suggestions)
      ? data.suggestions.filter((item) => isText(item, 80)).slice(0, 3) : [];
    return message;
  }

  async function request() {
    const last = state.messages[state.messages.length - 1];
    if (!last || last.role !== "user" || pending) return;
    log.querySelectorAll(".message--error").forEach((node) => node.remove());
    setPending(true);
    const typing = showTyping();
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), TIMEOUT_MS);
    let reply = null;

    try {
      const response = await fetch(`${API_BASE}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: last.content,
          history: state.messages.slice(0, -1).slice(-HISTORY_TURNS)
            .map((message) => ({ role: message.role, content: message.content.slice(0, 2000) })),
          page: document.body.dataset.page || null,
        }),
        signal: controller.signal,
      });
      typing.remove();
      if (response.status === 429) {
        const wait = Number(response.headers.get("Retry-After"));
        const when = wait > 90 ? `in about ${Math.ceil(wait / 60)} minutes` : wait > 0 ? `in ${wait} seconds` : "in a minute";
        showError(`loc ai has had a lot of messages. Send yours again ${when}.`, true);
        return;
      }
      if (!response.ok) {
        showError(`loc ai couldn't answer that just now. Try again, or email Henry at ${EMAIL}.`, true);
        return;
      }
      reply = accept(await response.json());
      if (!reply) {
        showError("loc ai sent back an empty answer. Try asking again.", true);
        return;
      }
      state.messages.push(reply);
      save();
    } catch (error) {
      typing.remove();
      const timedOut = error && error.name === "AbortError";
      showError(timedOut
        ? "loc ai took too long to answer. Try again."
        : `loc ai is offline right now. Email Henry at ${EMAIL}.`, true);
    } finally {
      window.clearTimeout(timer);
      setPending(false);
      if (reply) {
        render();
        if (reply.action && reply.status === "leaving") perform(reply);
      }
      if (!panel.hidden) input.focus({ preventScroll: true });
    }
  }

  function send(text) {
    const message = text.trim();
    if (!message || pending || message.length > MAX_CHARS) return;
    state.messages.push({ role: "user", content: message });
    state.suggestions = [];
    save();
    input.value = "";
    render();
    request();
  }

  function open() {
    panel.hidden = false;
    launcher.setAttribute("aria-expanded", "true");
    render();
    syncInput();
    input.focus({ preventScroll: true });
  }

  function close() {
    if (panel.hidden) return;
    panel.hidden = true;
    launcher.setAttribute("aria-expanded", "false");
    launcher.focus({ preventScroll: true });
  }

  launcher.addEventListener("click", open);
  closeButton.addEventListener("click", close);
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || panel.hidden) return;
    const focused = document.activeElement;
    if (focused === document.body || panel.contains(focused)) {
      event.stopPropagation();
      close();
    }
  }, true);

  clearButton.addEventListener("click", () => {
    state.messages = [];
    state.suggestions = [];
    state.reopen = false;
    save();
    render();
    input.focus();
  });

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    send(input.value);
  });

  input.addEventListener("input", syncInput);
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      send(input.value);
    }
  });

  panel.querySelectorAll("[data-chat-suggestion]").forEach((button) => {
    button.addEventListener("click", () => send(button.textContent));
  });

  panel.querySelectorAll("[data-chat-route]").forEach((link) => {
    link.addEventListener("click", (event) => {
      const destination = routes.get(link.dataset.chatRoute);
      if (destination) followLink(destination, event);
    });
  });

  load();
  settleArrival();
  if (state.reopen) {
    state.reopen = false;
    save();
    open();
    window.addEventListener("load", () => window.setTimeout(() => {
      if (!panel.hidden) input.focus({ preventScroll: true });
    }, 60));
  } else {
    save();
  }

  window.locAi = { renderMarkdown, resolveAction };
})();
