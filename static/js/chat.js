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
  const EMAIL = "henrytran07@ucla.edu";

  const log = panel.querySelector("[data-chat-log]");
  const empty = panel.querySelector("[data-chat-empty]");
  const form = panel.querySelector("[data-chat-form]");
  const input = panel.querySelector("[data-chat-input]");
  const sendButton = panel.querySelector("[data-chat-send]");
  const clearButton = panel.querySelector("[data-chat-clear]");
  const closeButton = panel.querySelector("[data-chat-close]");
  const counter = panel.querySelector("[data-chat-count]");

  let messages = [];
  let pending = false;

  try {
    const saved = JSON.parse(sessionStorage.getItem(STORAGE_KEY) || "[]");
    if (Array.isArray(saved)) {
      messages = saved.filter((item) => item && typeof item.content === "string"
        && (item.role === "user" || item.role === "assistant"));
    }
  } catch (error) {}

  function save() {
    try {
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(messages));
    } catch (error) {}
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

  function bubble(kind) {
    const element = document.createElement("div");
    element.className = `message message--${kind}`;
    return element;
  }

  function scrollToEnd() {
    log.scrollTop = log.scrollHeight;
  }

  function render() {
    log.querySelectorAll(".message").forEach((element) => element.remove());
    empty.hidden = messages.length > 0;
    clearButton.disabled = messages.length === 0 || pending;
    messages.forEach((message) => {
      const element = bubble(message.role === "user" ? "user" : "bot");
      if (message.role === "user") element.textContent = message.content;
      else element.innerHTML = renderMarkdown(message.content);
      log.append(element);
    });
    scrollToEnd();
  }

  function showTyping() {
    const element = bubble("bot");
    element.dataset.typing = "";
    element.innerHTML = '<span class="visually-hidden">loc ai is thinking</span><span class="typing" aria-hidden="true"><i></i><i></i><i></i></span>';
    log.append(element);
    scrollToEnd();
    return element;
  }

  function showError(text, retry) {
    const element = bubble("error");
    element.setAttribute("role", "alert");
    const paragraph = document.createElement("p");
    paragraph.textContent = text;
    element.append(paragraph);
    if (retry) {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = "Try again";
      button.addEventListener("click", () => {
        element.remove();
        request();
      });
      element.append(button);
    }
    log.append(element);
    scrollToEnd();
  }

  function setPending(value) {
    pending = value;
    input.readOnly = value;
    syncInput();
    clearButton.disabled = messages.length === 0 || value;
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

  async function request() {
    const last = messages[messages.length - 1];
    if (!last || last.role !== "user" || pending) return;
    log.querySelectorAll(".message--error").forEach((element) => element.remove());
    setPending(true);
    const typing = showTyping();
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), TIMEOUT_MS);

    try {
      const response = await fetch(`${API_BASE}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: last.content,
          history: messages.slice(0, -1).slice(-HISTORY_TURNS)
            .map((message) => ({ role: message.role, content: message.content.slice(0, 2000) })),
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
      const data = await response.json();
      if (!data || typeof data.reply !== "string" || !data.reply.trim()) {
        showError("loc ai sent back an empty answer. Try asking again.", true);
        return;
      }
      messages.push({ role: "assistant", content: data.reply });
      save();
      render();
    } catch (error) {
      typing.remove();
      const timedOut = error && error.name === "AbortError";
      showError(timedOut
        ? "loc ai took too long to answer. Try again."
        : `loc ai is offline right now. Email Henry at ${EMAIL}.`, true);
    } finally {
      window.clearTimeout(timer);
      setPending(false);
      if (!panel.hidden) input.focus();
    }
  }

  function send(text) {
    const message = text.trim();
    if (!message || pending || message.length > MAX_CHARS) return;
    messages.push({ role: "user", content: message });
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
    input.focus();
  }

  function close() {
    panel.hidden = true;
    launcher.setAttribute("aria-expanded", "false");
    launcher.focus();
  }

  launcher.addEventListener("click", open);
  closeButton.addEventListener("click", close);
  panel.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      event.stopPropagation();
      close();
    }
  });

  clearButton.addEventListener("click", () => {
    messages = [];
    save();
    log.querySelectorAll(".message").forEach((element) => element.remove());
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

  window.locAi = { renderMarkdown };
})();
