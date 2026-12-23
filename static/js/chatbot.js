/**
 * BP Chatbot Widget
 * =================
 * Self-contained floating chat widget.
 * Communicates with /chat/* JSON endpoints.
 */

(function () {
  "use strict";

  // ── constants ──────────────────────────────────────────────────────────
  const API_MSG      = "/chat/message";
  const API_HIST     = "/chat/history";
  const TYPING_MS    = 850;   // simulated typing delay
  const STORAGE_KEY  = "bp_chat_open";

  // ── state ──────────────────────────────────────────────────────────────
  let isOpen    = false;
  let isBusy    = false;
  let welcomed  = false;

  // ── build DOM ──────────────────────────────────────────────────────────
  const widget = document.createElement("div");
  widget.id    = "bp-chat-widget";
  widget.setAttribute("role", "region");
  widget.setAttribute("aria-label", "BP Chat Assistant");
  widget.innerHTML = `
    <!-- launcher bubble -->
    <button id="bp-chat-launcher" aria-label="Open BP chat assistant" aria-expanded="false">
      <span class="bp-chat-icon-open"  aria-hidden="true">💬</span>
      <span class="bp-chat-icon-close" aria-hidden="true">✕</span>
      <span class="bp-chat-unread" id="bpUnread" hidden>1</span>
    </button>

    <!-- chat window -->
    <div id="bp-chat-window" aria-live="polite" aria-hidden="true">
      <!-- header -->
      <div class="bp-chat-header">
        <div class="bp-chat-header-info">
          <div class="bp-chat-avatar" aria-hidden="true">
            <img src="/static/img/logo.jpg" alt="BP" width="34" height="34">
          </div>
          <div>
            <div class="bp-chat-name">BP Assistant</div>
            <div class="bp-chat-status">
              <span class="bp-chat-dot" aria-hidden="true"></span> Online
            </div>
          </div>
        </div>
        <button class="bp-chat-close-btn" id="bpCloseBtn" aria-label="Close chat">✕</button>
      </div>

      <!-- messages -->
      <div class="bp-chat-messages" id="bpMessages" role="log" aria-label="Chat messages"></div>

      <!-- quick replies -->
      <div class="bp-chat-qr" id="bpQR" aria-label="Quick reply suggestions"></div>

      <!-- input area -->
      <div class="bp-chat-footer">
        <input type="text" id="bpInput" class="bp-chat-input"
               placeholder="Type a message…" autocomplete="off"
               aria-label="Message input" maxlength="400">
        <button id="bpSend" class="bp-chat-send" aria-label="Send message">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
            <path d="M2 21l21-9L2 3v7l15 2-15 2z"/>
          </svg>
        </button>
      </div>
    </div>
  `;
  document.body.appendChild(widget);

  // ── element refs ───────────────────────────────────────────────────────
  const launcher  = document.getElementById("bp-chat-launcher");
  const chatWin   = document.getElementById("bp-chat-window");
  const messages  = document.getElementById("bpMessages");
  const qrBar     = document.getElementById("bpQR");
  const input     = document.getElementById("bpInput");
  const sendBtn   = document.getElementById("bpSend");
  const closeBtn  = document.getElementById("bpCloseBtn");
  const unread    = document.getElementById("bpUnread");

  // ── open / close ───────────────────────────────────────────────────────
  function openChat() {
    isOpen = true;
    chatWin.classList.add("open");
    chatWin.setAttribute("aria-hidden", "false");
    launcher.setAttribute("aria-expanded", "true");
    launcher.classList.add("open");
    unread.hidden = true;
    sessionStorage.setItem(STORAGE_KEY, "1");
    input.focus();
    scrollBottom();

    if (!welcomed) {
      welcomed = true;
      // load history first; if empty, trigger greeting
      fetch(API_HIST)
        .then(r => r.json())
        .then(data => {
          if (data.messages && data.messages.length > 0) {
            data.messages.forEach(renderMessage);
            scrollBottom();
          } else {
            sendToBot("hi");
          }
        })
        .catch(() => sendToBot("hi"));
    }
  }

  function closeChat() {
    isOpen = false;
    chatWin.classList.remove("open");
    chatWin.setAttribute("aria-hidden", "true");
    launcher.setAttribute("aria-expanded", "false");
    launcher.classList.remove("open");
    sessionStorage.removeItem(STORAGE_KEY);
  }

  launcher.addEventListener("click", () => isOpen ? closeChat() : openChat());
  closeBtn.addEventListener("click", closeChat);

  // reopen if was open before navigation
  if (sessionStorage.getItem(STORAGE_KEY)) openChat();

  // ── render helpers ─────────────────────────────────────────────────────
  function renderMessage(msg) {
    const isBot  = msg.sender === "bot";
    const bubble = document.createElement("div");
    bubble.className = `bp-msg ${isBot ? "bp-msg-bot" : "bp-msg-user"}`;

    if (isBot) {
      bubble.innerHTML = `
        <div class="bp-msg-avatar" aria-hidden="true">
          <img src="/static/img/logo.jpg" alt="BP" width="28" height="28">
        </div>
        <div class="bp-msg-content">
          <div class="bp-msg-bubble">${formatText(msg.body)}</div>
          <div class="bp-msg-time">${msg.created_at || ""}</div>
        </div>`;
    } else {
      bubble.innerHTML = `
        <div class="bp-msg-content">
          <div class="bp-msg-bubble">${escHtml(msg.body)}</div>
          <div class="bp-msg-time">${msg.created_at || ""}</div>
        </div>`;
    }

    messages.appendChild(bubble);
    scrollBottom();
  }

  function showTyping() {
    const el = document.createElement("div");
    el.id        = "bpTyping";
    el.className = "bp-msg bp-msg-bot";
    el.setAttribute("aria-label", "BP is typing");
    el.innerHTML = `
      <div class="bp-msg-avatar" aria-hidden="true">
        <img src="/static/img/logo.jpg" alt="BP" width="28" height="28">
      </div>
      <div class="bp-msg-content">
        <div class="bp-typing-dots">
          <span></span><span></span><span></span>
        </div>
      </div>`;
    messages.appendChild(el);
    scrollBottom();
  }

  function hideTyping() {
    document.getElementById("bpTyping")?.remove();
  }

  function renderQuickReplies(qrs) {
    qrBar.innerHTML = "";
    qrs.forEach(qr => {
      const btn = document.createElement("button");
      btn.className   = "bp-qr-btn";
      btn.textContent = qr.label;
      btn.addEventListener("click", () => {
        clearQuickReplies();
        sendToBot(qr.payload);
      });
      qrBar.appendChild(btn);
    });
  }

  function clearQuickReplies() {
    qrBar.innerHTML = "";
  }

  // ── send flow ──────────────────────────────────────────────────────────
  function sendToBot(text) {
    if (isBusy || !text.trim()) return;
    isBusy = true;
    clearQuickReplies();

    // show user bubble only for real user messages (not internal payloads)
    const isInternal = ["open_support", "open_track", "menu"].includes(text.toLowerCase());
    if (!isInternal) {
      renderMessage({ sender: "user", body: text, created_at: now() });
    }

    input.value = "";
    sendBtn.disabled = true;
    showTyping();

    fetch(API_MSG, {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify({ message: text }),
    })
      .then(r => r.json())
      .then(data => {
        setTimeout(() => {
          hideTyping();
          if (data.reply) {
            renderMessage({ sender: "bot", body: data.reply.text, created_at: now() });
            if (data.reply.quick_replies?.length) {
              renderQuickReplies(data.reply.quick_replies);
            }
            handleAction(data.reply.action);
          }
          isBusy = false;
          sendBtn.disabled = false;
          input.focus();
        }, TYPING_MS);
      })
      .catch(() => {
        hideTyping();
        renderMessage({
          sender: "bot",
          body: "⚠️ Sorry, I'm having trouble right now. Please try again in a moment.",
          created_at: now(),
        });
        isBusy = false;
        sendBtn.disabled = false;
      });
  }

  function handleAction(action) {
    if (!action) return;
    if (action === "open_support") {
      setTimeout(() => {
        const link = document.createElement("div");
        link.className = "bp-action-link";
        link.innerHTML = `<a href="/support" target="_blank" class="bp-action-btn">📬 Open Support Page →</a>`;
        messages.appendChild(link);
        scrollBottom();
      }, 400);
    } else if (action === "open_track") {
      setTimeout(() => {
        const link = document.createElement("div");
        link.className = "bp-action-link";
        link.innerHTML = `<a href="/track" target="_blank" class="bp-action-btn">🔍 Track My Request →</a>`;
        messages.appendChild(link);
        scrollBottom();
      }, 400);
    } else if (action === "open_plans") {
      setTimeout(() => {
        const link = document.createElement("div");
        link.className = "bp-action-link";
        link.innerHTML = `<a href="/plans" target="_blank" class="bp-action-btn">📶 View All Plans →</a>`;
        messages.appendChild(link);
        scrollBottom();
      }, 400);
    } else if (action === "inline_form") {
      setTimeout(() => showInlineForm(), 400);
    }
  }

  function showInlineForm() {
    const wrap = document.createElement("div");
    wrap.className = "bp-action-link";
    wrap.innerHTML = `
      <div class="bp-inline-form" style="background:var(--bp-surface,#fff);border:1px solid #e2e8f0;border-radius:.75rem;padding:1rem;margin:.5rem 0;width:100%;">
        <strong style="font-size:.9rem;display:block;margin-bottom:.6rem;">📬 Submit a Support Request</strong>
        <input class="bp-if-name"    type="text"  placeholder="Your name *"    style="display:block;width:100%;padding:.4rem .6rem;margin-bottom:.4rem;border:1px solid #cbd5e1;border-radius:.5rem;font-size:.85rem;">
        <input class="bp-if-email"   type="email" placeholder="Email address *" style="display:block;width:100%;padding:.4rem .6rem;margin-bottom:.4rem;border:1px solid #cbd5e1;border-radius:.5rem;font-size:.85rem;">
        <input class="bp-if-phone"   type="tel"   placeholder="Phone number *"  style="display:block;width:100%;padding:.4rem .6rem;margin-bottom:.4rem;border:1px solid #cbd5e1;border-radius:.5rem;font-size:.85rem;">
        <input class="bp-if-subject" type="text"  placeholder="Subject *"        style="display:block;width:100%;padding:.4rem .6rem;margin-bottom:.4rem;border:1px solid #cbd5e1;border-radius:.5rem;font-size:.85rem;">
        <textarea class="bp-if-msg"  placeholder="Describe your request…" rows="3" style="display:block;width:100%;padding:.4rem .6rem;margin-bottom:.6rem;border:1px solid #cbd5e1;border-radius:.5rem;font-size:.85rem;resize:vertical;"></textarea>
        <button class="bp-if-submit" style="background:#1a4a5c;color:#fff;border:none;padding:.45rem 1.1rem;border-radius:2rem;font-size:.88rem;cursor:pointer;font-weight:600;">Send Request</button>
        <span class="bp-if-err" style="display:none;color:#dc2626;font-size:.8rem;margin-left:.5rem;"></span>
      </div>`;
    messages.appendChild(wrap);
    scrollBottom();

    wrap.querySelector(".bp-if-submit").addEventListener("click", () => {
      const name    = wrap.querySelector(".bp-if-name").value.trim();
      const email   = wrap.querySelector(".bp-if-email").value.trim();
      const phone   = wrap.querySelector(".bp-if-phone").value.trim();
      const subject = wrap.querySelector(".bp-if-subject").value.trim();
      const msg     = wrap.querySelector(".bp-if-msg").value.trim();
      const errEl   = wrap.querySelector(".bp-if-err");
      if (!name || !email || !phone || !subject || !msg) {
        errEl.textContent = "Please fill in all fields.";
        errEl.style.display = "inline";
        return;
      }
      errEl.style.display = "none";
      fetch("/chat/submit-ticket", {
        method:  "POST",
        headers: { "Content-Type": "application/json" },
        body:    JSON.stringify({ name, email, phone, subject, message: msg, category: "inquiry" }),
      })
        .then(r => r.json())
        .then(data => {
          wrap.remove();
          if (data.ok) {
            renderMessage({
              sender: "bot",
              body: `✅ Request submitted! Your reference number is **${data.ref}**. Use it on the Track Request page to follow up.`,
              created_at: now(),
            });
          } else {
            renderMessage({
              sender: "bot",
              body: "⚠️ Could not submit your request. Please try again or visit the Support page.",
              created_at: now(),
            });
          }
        })
        .catch(() => {
          errEl.textContent = "Network error. Please try again.";
          errEl.style.display = "inline";
        });
    });
  }

  // ── input events ───────────────────────────────────────────────────────
  sendBtn.addEventListener("click", () => sendToBot(input.value));
  input.addEventListener("keydown", e => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendToBot(input.value);
    }
  });

  // ── utilities ──────────────────────────────────────────────────────────
  function scrollBottom() {
    requestAnimationFrame(() => {
      messages.scrollTop = messages.scrollHeight;
    });
  }

  function now() {
    return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }

  function escHtml(str) {
    return str
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function formatText(str) {
    // escape first, then apply simple markdown-like formatting
    let s = escHtml(str);
    // **bold**
    s = s.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
    // `code`
    s = s.replace(/`([^`]+)`/g, "<code>$1</code>");
    // newlines
    s = s.replace(/\n/g, "<br>");
    // bullet points that start with •
    s = s.replace(/(^|<br>)(•[^\n<]*)/g, "$1<span class='bp-bullet'>$2</span>");
    // numbered list items
    s = s.replace(/(^|<br>)(\d+\.[^\n<]*)/g, "$1<span class='bp-bullet'>$2</span>");
    return s;
  }

})();
