/* BP Network – main JS */

// ── Dark mode — apply before paint to avoid flash ─────────
(function () {
  if (localStorage.getItem("bp-theme") === "dark") {
    document.documentElement.setAttribute("data-theme", "dark");
  }
})();

function _applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  localStorage.setItem("bp-theme", theme);
  document.querySelectorAll("#themeToggle").forEach(function (btn) {
    btn.setAttribute("aria-label", theme === "dark" ? "Switch to light mode" : "Switch to dark mode");
    btn.setAttribute("title",      theme === "dark" ? "Switch to light mode" : "Switch to dark mode");
  });
}

document.addEventListener("DOMContentLoaded", function () {
  _applyTheme(localStorage.getItem("bp-theme") || "light");
  document.querySelectorAll("#themeToggle").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var current = document.documentElement.getAttribute("data-theme") || "light";
      _applyTheme(current === "dark" ? "light" : "dark");
    });
  });

  initFormGuards();
  initInlineValidation();
  initToasts();
  initBulkActions();
  initNewTicketBadge();
  initAdminAnimations();
});

// ── mobile nav toggle ──────────────────────────────────────────
const navToggle = document.getElementById("navToggle");
const navLinks  = document.getElementById("navLinks");
if (navToggle && navLinks) {
  navToggle.addEventListener("click", () => {
    const open = navLinks.classList.toggle("open");
    navToggle.setAttribute("aria-expanded", open);
  });
  document.addEventListener("click", e => {
    if (!navToggle.contains(e.target) && !navLinks.contains(e.target)) {
      navLinks.classList.remove("open");
      navToggle.setAttribute("aria-expanded", "false");
    }
  });
}

// ── admin sidebar toggle ──────────────────────────────────────
const sideToggle  = document.getElementById("sidebarToggle");
const sidebar     = document.getElementById("sidebar");
const overlay     = document.getElementById("sidebarOverlay");

function openSidebar() {
  sidebar?.classList.add("open");
  overlay?.classList.add("open");
  document.body.style.overflow = "hidden";
}
function closeSidebar() {
  sidebar?.classList.remove("open");
  overlay?.classList.remove("open");
  document.body.style.overflow = "";
}

sideToggle?.addEventListener("click", openSidebar);
overlay?.addEventListener("click",   closeSidebar);

document.addEventListener("keydown", e => {
  if (e.key === "Escape") closeSidebar();
});

// ── highlight active sidebar link ─────────────────────────────
document.querySelectorAll(".sidebar-nav a").forEach(link => {
  if (link.href === location.href ||
      (link.href !== location.origin + "/" && location.pathname.startsWith(new URL(link.href).pathname))) {
    link.classList.add("active");
  }
});

// ── repair address reveal ─────────────────────────────────────
const categorySelect = document.getElementById("categorySelect");
const addressGroup   = document.getElementById("addressGroup");
function toggleAddress() {
  if (!categorySelect || !addressGroup) return;
  addressGroup.style.display = categorySelect.value === "repair" ? "block" : "none";
}
categorySelect?.addEventListener("change", toggleAddress);
toggleAddress();

// ══════════════════════════════════════════════════════════
//  FORM GUARDS — loading state + double-submit prevention
// ══════════════════════════════════════════════════════════
function initFormGuards() {
  document.querySelectorAll("form").forEach(function (form) {
    // skip GET forms
    if ((form.method || "get").toLowerCase() === "get") return;
    form.addEventListener("submit", function () {
      if (form.dataset.submitting) return;
      form.dataset.submitting = "1";
      var btn = form.querySelector("button[type=submit], input[type=submit]");
      if (btn) {
        btn.disabled = true;
        var orig = btn.textContent || btn.value;
        if (btn.tagName === "BUTTON") {
          btn.innerHTML = '<span class="btn-spinner"></span> ' + orig;
        }
        setTimeout(function () {
          btn.disabled = false;
          if (btn.tagName === "BUTTON") btn.textContent = orig;
          delete form.dataset.submitting;
        }, 10000);
      }
    });
  });
}

// ══════════════════════════════════════════════════════════
//  INLINE VALIDATION — blur-based required field errors
// ══════════════════════════════════════════════════════════
function initInlineValidation() {
  document.querySelectorAll(".form-control[required]").forEach(function (field) {
    field.addEventListener("blur", function () {
      var existing = field.parentNode.querySelector(".field-error");
      if (!field.value.trim()) {
        field.classList.add("input-error");
        if (!existing) {
          var err = document.createElement("span");
          err.className = "field-error";
          err.textContent = "This field is required.";
          field.parentNode.appendChild(err);
        }
      } else {
        field.classList.remove("input-error");
        if (existing) existing.remove();
      }
    });
    field.addEventListener("input", function () {
      if (field.value.trim()) {
        field.classList.remove("input-error");
        var existing = field.parentNode.querySelector(".field-error");
        if (existing) existing.remove();
      }
    });
  });
}

// ══════════════════════════════════════════════════════════
//  TOAST NOTIFICATIONS
// ══════════════════════════════════════════════════════════
function showToast(msg, type) {
  type = type || "info";
  var container = document.getElementById("toast-container");
  if (!container) return;

  var toast = document.createElement("div");
  toast.className = "toast toast-" + type;

  var icon = { success: "✓", error: "✕", info: "ℹ", warning: "⚠" }[type] || "ℹ";
  toast.innerHTML =
    '<span class="toast-icon">' + icon + '</span>' +
    '<span class="toast-msg">' + escapeHtml(msg) + '</span>' +
    '<button class="toast-close" aria-label="Dismiss">&times;</button>';

  container.appendChild(toast);

  // animate in
  requestAnimationFrame(function () {
    requestAnimationFrame(function () {
      toast.classList.add("toast-visible");
    });
  });

  function dismissToast() {
    toast.classList.remove("toast-visible");
    setTimeout(function () { toast.remove(); }, 350);
  }

  toast.querySelector(".toast-close").addEventListener("click", dismissToast);
  setTimeout(dismissToast, 4000);
}

function escapeHtml(str) {
  var d = document.createElement("div");
  d.textContent = str;
  return d.innerHTML;
}

function initToasts() {
  var el = document.getElementById("flash-data");
  if (!el) return;
  try {
    var flashes = JSON.parse(el.dataset.flashes || "[]");
    flashes.forEach(function (item) {
      var cat = item[0], msg = item[1];
      var type = cat === "success" ? "success" : cat === "error" ? "error" : "info";
      showToast(msg, type);
    });
  } catch (e) { /* ignore parse errors */ }
}

// ══════════════════════════════════════════════════════════
//  NEW TICKET BADGE — poll every 30s on admin pages
// ══════════════════════════════════════════════════════════
function initNewTicketBadge() {
  var badge = document.getElementById("new-ticket-badge");
  if (!badge) return;

  function fetchCount() {
    fetch("/admin/tickets/new-count")
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (data.count > 0) {
          badge.textContent = data.count;
          badge.style.display = "inline-block";
        } else {
          badge.style.display = "none";
        }
      })
      .catch(function () {});
  }

  fetchCount();
  setInterval(fetchCount, 30000);
}

// ══════════════════════════════════════════════════════════
//  BULK TICKET ACTIONS
// ══════════════════════════════════════════════════════════
function initBulkActions() {
  var bar       = document.getElementById("bulk-bar");
  var bulkForm  = document.getElementById("bulk-form");
  var selectAll = document.getElementById("selectAll");
  var countSpan = document.getElementById("bulk-count");
  if (!bar || !bulkForm || !selectAll) return;

  function getChecked() {
    return Array.from(document.querySelectorAll(".ticket-cb:checked"));
  }

  function updateBar() {
    var checked = getChecked();
    if (checked.length > 0) {
      bar.classList.add("open");
      countSpan.textContent = checked.length + " selected";
    } else {
      bar.classList.remove("open");
    }
  }

  document.querySelectorAll(".ticket-cb").forEach(function (cb) {
    cb.addEventListener("change", updateBar);
  });

  selectAll.addEventListener("change", function () {
    document.querySelectorAll(".ticket-cb").forEach(function (cb) {
      cb.checked = selectAll.checked;
    });
    updateBar();
  });

  bulkForm.addEventListener("submit", function (e) {
    var checked = getChecked();
    if (!checked.length) { e.preventDefault(); return; }
    // Remove old hidden inputs
    bulkForm.querySelectorAll("input[name=ticket_ids]").forEach(function (i) { i.remove(); });
    checked.forEach(function (cb) {
      var inp = document.createElement("input");
      inp.type = "hidden";
      inp.name = "ticket_ids";
      inp.value = cb.value;
      bulkForm.appendChild(inp);
    });
  });
}

// ── dashboard charts (vanilla canvas) ────────────────────────
function drawBar(id, labels, values, colors) {
  const canvas = document.getElementById(id);
  if (!canvas) return;
  const ctx    = canvas.getContext("2d");
  const W = canvas.width, H = canvas.height;
  const pad = { top: 20, right: 20, bottom: 50, left: 40 };
  const max = Math.max(...values, 1);
  const bw  = (W - pad.left - pad.right) / labels.length * .6;
  const gap = (W - pad.left - pad.right) / labels.length;

  ctx.clearRect(0, 0, W, H);

  ctx.strokeStyle = "#e2e8f0";
  ctx.lineWidth   = 1;
  for (let i = 0; i <= 4; i++) {
    const y = pad.top + ((H - pad.top - pad.bottom) / 4) * i;
    ctx.beginPath(); ctx.moveTo(pad.left, y); ctx.lineTo(W - pad.right, y); ctx.stroke();
    ctx.fillStyle = "#94a3b8";
    ctx.font = "11px sans-serif";
    ctx.textAlign = "right";
    ctx.fillText(Math.round(max - (max / 4) * i), pad.left - 4, y + 4);
  }

  values.forEach((val, i) => {
    const x  = pad.left + gap * i + (gap - bw) / 2;
    const bh = ((H - pad.top - pad.bottom) * val) / max;
    const y  = H - pad.bottom - bh;

    ctx.fillStyle = colors[i % colors.length];
    ctx.beginPath();
    ctx.roundRect?.(x, y, bw, bh, [4, 4, 0, 0]) ||
      ctx.rect(x, y, bw, bh);
    ctx.fill();

    if (val > 0) {
      ctx.fillStyle = "#1a4a5c";
      ctx.font = "bold 12px sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(val, x + bw / 2, y - 5);
    }

    ctx.fillStyle = "#64748b";
    ctx.font = "11px sans-serif";
    ctx.textAlign = "center";
    const label = labels[i].length > 10 ? labels[i].slice(0, 10) + "…" : labels[i];
    ctx.fillText(label, x + bw / 2, H - pad.bottom + 16);
  });
}

function drawDonut(id, labels, values, colors) {
  const canvas = document.getElementById(id);
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const W = canvas.width, H = canvas.height;
  const cx = W / 2, cy = H / 2;
  const outerR = Math.min(W, H) / 2 - 20;
  const innerR = outerR * 0.58;
  const total  = values.reduce((a, b) => a + b, 0) || 1;
  let start    = -Math.PI / 2;

  ctx.clearRect(0, 0, W, H);

  values.forEach((val, i) => {
    const sweep = (val / total) * 2 * Math.PI;
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.arc(cx, cy, outerR, start, start + sweep);
    ctx.closePath();
    ctx.fillStyle = colors[i % colors.length];
    ctx.fill();
    start += sweep;
  });

  ctx.beginPath();
  ctx.arc(cx, cy, innerR, 0, Math.PI * 2);
  ctx.fillStyle = "#ffffff";
  ctx.fill();

  ctx.fillStyle = "#1a4a5c";
  ctx.font = "bold 22px sans-serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(total, cx, cy - 8);
  ctx.font = "11px sans-serif";
  ctx.fillStyle = "#64748b";
  ctx.fillText("total", cx, cy + 12);
}

window.BPChart = { drawBar, drawDonut };

// ── Rich text toolbar ─────────────────────────────────────
window.BPRich = {
  wrap: function (textareaId, before, after) {
    var ta    = document.getElementById(textareaId);
    if (!ta) return;
    var start = ta.selectionStart;
    var end   = ta.selectionEnd;
    var sel   = ta.value.substring(start, end);
    ta.value  = ta.value.substring(0, start) + before + sel + after + ta.value.substring(end);
    ta.focus();
    ta.setSelectionRange(start + before.length, start + before.length + sel.length);
  },
  bullet: function (textareaId) {
    var ta    = document.getElementById(textareaId);
    if (!ta) return;
    var start = ta.selectionStart;
    var lineStart = ta.value.lastIndexOf("\n", start - 1) + 1;
    ta.value = ta.value.substring(0, lineStart) + "• " + ta.value.substring(lineStart);
    ta.focus();
    ta.setSelectionRange(start + 2, start + 2);
  },
};

// ══════════════════════════════════════════════════════════
//  ADMIN ANIMATIONS INIT
// ══════════════════════════════════════════════════════════
function initAdminAnimations() {
  if (!document.querySelector('.admin-layout')) return;

  var prefersReduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // (0) Welcome banner greeting + date
  var greetingEl = document.getElementById('dashGreeting');
  var dateEl = document.getElementById('dashDate');
  if (greetingEl || dateEl) {
    var now = new Date();
    var hour = now.getHours();
    var timeLabel = hour < 12 ? 'morning' : hour < 17 ? 'afternoon' : 'evening';
    if (greetingEl) {
      var nameText = greetingEl.textContent.replace(/^Good \w+,/, 'Good ' + timeLabel + ',');
      greetingEl.textContent = nameText;
    }
    if (dateEl) {
      dateEl.textContent = now.toLocaleDateString('en-US', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' });
    }
  }

  // (i) .admin-topbar.scrolled on scroll
  var topbar = document.querySelector('.admin-topbar');
  if (topbar) {
    var adminMain = document.querySelector('.admin-main');
    var scrollTarget = adminMain || window;
    scrollTarget.addEventListener('scroll', function () {
      var scrollTop = adminMain ? adminMain.scrollTop : (window.scrollY || window.pageYOffset);
      if (scrollTop > 8) {
        topbar.classList.add('scrolled');
      } else {
        topbar.classList.remove('scrolled');
      }
    });
  }

  if (!prefersReduced) {
    // (ii) staggered .visible on .stat-card elements
    document.querySelectorAll('.stat-card').forEach(function (card, i) {
      setTimeout(function () {
        card.classList.add('visible');
      }, i * 100);
    });

    // (iii) countUp on .stat-value[data-target] elements over 600ms
    document.querySelectorAll('.stat-value[data-target]').forEach(function (el) {
      var target = parseInt(el.getAttribute('data-target'), 10);
      if (isNaN(target)) return;
      var start = 0;
      var duration = 600;
      var startTime = null;

      function step(timestamp) {
        if (!startTime) startTime = timestamp;
        var elapsed = timestamp - startTime;
        var progress = Math.min(elapsed / duration, 1);
        el.textContent = Math.round(start + (target - start) * progress);
        if (progress < 1) {
          requestAnimationFrame(step);
        }
      }
      requestAnimationFrame(step);
    });
  }

  // (iv) relative timestamps on .rel-time[data-timestamp] elements
  // Supports both ISO 8601 strings (from Jinja .isoformat()) and UNIX integer seconds
  document.querySelectorAll('.rel-time[data-timestamp]').forEach(function (el) {
    var raw = el.getAttribute('data-timestamp');
    var d = new Date(raw);
    if (isNaN(d.getTime())) {
      // fall back: try treating it as a UNIX timestamp in seconds
      var ts = parseInt(raw, 10);
      if (isNaN(ts)) return;
      d = new Date(ts * 1000);
    }
    var diff = Math.round((Date.now() - d) / 60000); // minutes
    var text;
    if (diff < 1) {
      text = 'just now';
    } else if (diff < 60) {
      text = diff + 'm ago';
    } else if (diff < 1440) {
      text = Math.round(diff / 60) + 'h ago';
    } else {
      text = Math.round(diff / 1440) + 'd ago';
    }
    el.textContent = text;
  });
}
