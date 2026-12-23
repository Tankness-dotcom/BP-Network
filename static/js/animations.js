/* ═══════════════════════════════════════════════════════════
   BP Network — premium motion layer (public pages only)
   Loaded from templates/base.html after main.js/chatbot.js.
   All effects respect prefers-reduced-motion.
   ═══════════════════════════════════════════════════════════ */
(function () {
  'use strict';

  var reduced = window.matchMedia
    && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ── 1. Page enter fade ─────────────────────────────────── */
  function pageEnter() {
    if (reduced) return;
    document.body.classList.add('page-enter');
    requestAnimationFrame(function () {
      requestAnimationFrame(function () {
        document.body.classList.remove('page-enter');
      });
    });
  }

  /* ── 2. Scroll reveal + stagger indices ─────────────────── */
  function revealInit() {
    var items = document.querySelectorAll('.reveal, .reveal-left, .reveal-right, .reveal-scale');

    var staggers = document.querySelectorAll('.stagger');
    Array.prototype.forEach.call(staggers, function (container) {
      Array.prototype.forEach.call(container.children, function (child, idx) {
        child.style.setProperty('--i', String(idx));
      });
    });

    if (reduced || !('IntersectionObserver' in window)) {
      Array.prototype.forEach.call(items, function (el) { el.classList.add('visible'); });
      return;
    }

    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add('visible');
          io.unobserve(entry.target);
        }
      });
    }, { threshold: 0.15 });

    Array.prototype.forEach.call(items, function (el) { io.observe(el); });
  }

  /* ── 3. Stat counters ───────────────────────────────────── */
  function countUp(el, target) {
    var dur = 1500;
    var t0 = null;
    function easeOutCubic(t) { return 1 - Math.pow(1 - t, 3); }
    function frame(ts) {
      if (t0 === null) t0 = ts;
      var p = Math.min((ts - t0) / dur, 1);
      el.textContent = String(Math.round(easeOutCubic(p) * target));
      if (p < 1) requestAnimationFrame(frame);
      else el.textContent = String(target);
    }
    requestAnimationFrame(frame);
  }

  function statsInit() {
    var banner = document.querySelector('.stats-banner');
    if (!banner) return;
    var nums = banner.querySelectorAll('.stat-num[data-count]');
    if (reduced || !('IntersectionObserver' in window)) {
      Array.prototype.forEach.call(nums, function (n) {
        n.textContent = String(Number(n.getAttribute('data-count')));
      });
      return;
    }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        Array.prototype.forEach.call(nums, function (n) {
          countUp(n, Number(n.getAttribute('data-count')));
        });
        io.unobserve(entry.target);
      });
    }, { threshold: 0.4 });
    io.observe(banner);
  }

  /* ── 4. Glass navbar on scroll ──────────────────────────── */
  function navbarInit() {
    var navbar = document.querySelector('.navbar');
    if (!navbar) return;
    function onScroll() {
      navbar.classList.toggle('scrolled', window.scrollY > 60);
    }
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
  }

  /* ── 5. Mobile drawer ───────────────────────────────────── */
  function drawerInit() {
    var drawer = document.getElementById('navDrawer');
    var overlay = document.getElementById('drawerOverlay');
    var closeBtn = document.getElementById('drawerClose');
    var toggle = document.getElementById('navToggle');
    if (!drawer || !overlay || !toggle) return;

    function open() {
      drawer.classList.add('open');
      overlay.classList.add('open');
      overlay.removeAttribute('hidden');
      drawer.setAttribute('aria-hidden', 'false');
      document.body.style.overflow = 'hidden';
      toggle.setAttribute('aria-expanded', 'true');
    }
    function close() {
      drawer.classList.remove('open');
      overlay.classList.remove('open');
      overlay.setAttribute('hidden', '');
      drawer.setAttribute('aria-hidden', 'true');
      document.body.style.overflow = '';
      toggle.setAttribute('aria-expanded', 'false');
    }

    toggle.addEventListener('click', open);
    if (closeBtn) closeBtn.addEventListener('click', close);
    overlay.addEventListener('click', close);
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && drawer.classList.contains('open')) close();
    });
    Array.prototype.forEach.call(drawer.querySelectorAll('a'), function (a) {
      a.addEventListener('click', close);
    });
  }

  /* ── 6. Page exit fade ──────────────────────────────────── */
  function pageExitInit() {
    if (reduced) return;
    document.addEventListener('click', function (e) {
      if (e.defaultPrevented) return;
      if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
      var a = e.target && e.target.closest ? e.target.closest('a[href]') : null;
      if (!a) return;
      if (a.target === '_blank' || a.hasAttribute('download')) return;
      var href = a.getAttribute('href') || '';
      if (href.charAt(0) === '#' || href.indexOf('mailto:') === 0 || href.indexOf('tel:') === 0) return;
      var url;
      try { url = new URL(a.href, window.location.href); } catch (err) { return; }
      if (url.origin !== window.location.origin) return;
      if (a.closest('#bp-chat-widget') || a.closest('form') || a.closest('button')) return;
      e.preventDefault();
      document.body.classList.add('page-exit');
      setTimeout(function () { window.location.href = a.href; }, 250);
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    pageEnter();
    revealInit();
    statsInit();
    navbarInit();
    drawerInit();
    pageExitInit();
  });
})();
