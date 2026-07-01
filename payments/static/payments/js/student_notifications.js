/**
 * student_notifications.js
 * Manages the student-facing notification bell and toast pop-ups.
 *
 * - Polls /api/student/notifications/ every 30 seconds
 * - Renders a dropdown list of unread notifications
 * - Shows a toast pop-up for any brand-new notification (first poll)
 * - Marks notifications as read individually or all at once
 */

(function () {
  'use strict';

  // ── Configuration ──────────────────────────────────────────────────────────
  const API_URL        = '/api/student/notifications/';
  const MARK_READ_URL  = '/api/student/notifications/read/';
  const MARK_ALL_URL   = '/api/student/notifications/read-all/';
  const POLL_INTERVAL  = 30_000; // 30 s

  // ── DOM refs ───────────────────────────────────────────────────────────────
  const bell       = document.getElementById('student-notification-bell');
  const badge      = document.getElementById('student-notification-badge');
  const dropdown   = document.getElementById('student-notif-dropdown');
  const list       = document.getElementById('student-notification-list');
  const markAllBtn = document.getElementById('student-mark-all-read-btn');
  const container  = document.getElementById('toast-container');

  if (!bell) return; // Not a student page — exit early

  // ── State ──────────────────────────────────────────────────────────────────
  let seenIds = new Set();      // IDs already seen (to avoid repeat toasts)
  let isFirstPoll = true;

  // ── CSRF helper ────────────────────────────────────────────────────────────
  function getCsrf() {
    const cookie = document.cookie
      .split(';')
      .find(c => c.trim().startsWith('csrftoken='));
    return cookie ? cookie.split('=')[1] : '';
  }

  // ── Fetch & render ─────────────────────────────────────────────────────────
  function fetchNotifications() {
    fetch(API_URL, { credentials: 'same-origin' })
      .then(r => r.json())
      .then(data => {
        renderBadge(data.unread_count);
        renderList(data.notifications);

        // Show toasts only for truly new items (not already seen)
        if (!isFirstPoll) {
          data.notifications.forEach(n => {
            if (!seenIds.has(n.id)) {
              showToast(n);
            }
          });
        }

        // Seed seenIds on first load so we don't toast stale items
        data.notifications.forEach(n => seenIds.add(n.id));
        isFirstPoll = false;
      })
      .catch(() => {}); // Silently ignore network errors
  }

  // ── Badge ──────────────────────────────────────────────────────────────────
  function renderBadge(count) {
    if (count > 0) {
      badge.textContent = count > 99 ? '99+' : count;
      badge.style.display = 'flex';
      // Animate bell icon
      bell.classList.add('bell-ring');
      setTimeout(() => bell.classList.remove('bell-ring'), 700);
    } else {
      badge.style.display = 'none';
    }
  }

  // ── Dropdown list ──────────────────────────────────────────────────────────
  function renderList(notifications) {
    if (!notifications.length) {
      list.innerHTML = '<li class="notif-empty"><i class="bi bi-check2-all me-2"></i>All caught up!</li>';
      if (markAllBtn) markAllBtn.style.display = 'none';
      return;
    }

    if (markAllBtn) markAllBtn.style.display = 'inline';

    list.innerHTML = notifications.map(n => `
      <li class="notif-item" data-id="${n.id}" data-payment="${n.payment_id || ''}">
        <div class="student-notif-icon">
          <i class="bi bi-check-circle-fill"></i>
        </div>
        <div class="notif-body">
          <div class="notif-title">${escHtml(n.title)}</div>
          <div class="notif-msg">${escHtml(n.message)}</div>
          <div class="notif-time"><i class="bi bi-clock me-1"></i>${escHtml(n.created_at)}</div>
        </div>
      </li>
    `).join('');

    // Click handler: mark read, then navigate to payment history
    list.querySelectorAll('.notif-item').forEach(item => {
      item.addEventListener('click', function () {
        const id = this.dataset.id;
        markRead(id, () => {
          seenIds.add(Number(id));
          fetchNotifications();
        });
        dropdown.classList.remove('open');
        window.location.href = '/history/';
      });
    });
  }

  // ── Mark as read ───────────────────────────────────────────────────────────
  function markRead(id, cb) {
    fetch(`${MARK_READ_URL}${id}/`, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'X-CSRFToken': getCsrf() },
    })
      .then(r => r.json())
      .then(() => cb && cb())
      .catch(() => {});
  }

  function markAllRead() {
    fetch(MARK_ALL_URL, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'X-CSRFToken': getCsrf() },
    })
      .then(() => {
        seenIds = new Set();
        fetchNotifications();
      })
      .catch(() => {});
  }

  // ── Toast ──────────────────────────────────────────────────────────────────
  function showToast(n) {
    if (!container) return;

    const toast = document.createElement('div');
    toast.className = 'notif-toast student-toast';
    toast.innerHTML = `
      <div class="notif-toast-header">
        <div class="notif-toast-icon">
          <i class="bi bi-bell-fill"></i>
        </div>
        <strong>${escHtml(n.title)}</strong>
        <button class="notif-toast-close" aria-label="Close">&times;</button>
      </div>
      <div class="notif-toast-body">${escHtml(n.message)}</div>
      <div class="notif-toast-time"><i class="bi bi-clock me-1"></i>${escHtml(n.created_at)}</div>
    `;

    container.appendChild(toast);

    // Trigger entrance animation
    requestAnimationFrame(() => {
      requestAnimationFrame(() => toast.classList.add('show'));
    });

    // Close button
    toast.querySelector('.notif-toast-close').addEventListener('click', () => dismissToast(toast));

    // Auto-dismiss after 7 s
    setTimeout(() => dismissToast(toast), 7000);
  }

  function dismissToast(toast) {
    toast.classList.remove('show');
    toast.addEventListener('transitionend', () => toast.remove(), { once: true });
  }

  // ── Bell toggle ────────────────────────────────────────────────────────────
  bell.addEventListener('click', function (e) {
    e.stopPropagation();
    dropdown.classList.toggle('open');
    if (dropdown.classList.contains('open')) fetchNotifications();
  });

  document.addEventListener('click', function (e) {
    if (dropdown && !dropdown.contains(e.target) && e.target !== bell) {
      dropdown.classList.remove('open');
    }
  });

  if (markAllBtn) {
    markAllBtn.addEventListener('click', function (e) {
      e.preventDefault();
      markAllRead();
    });
  }

  // ── Utility ────────────────────────────────────────────────────────────────
  function escHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
  }

  // ── Init ───────────────────────────────────────────────────────────────────
  fetchNotifications();
  setInterval(fetchNotifications, POLL_INTERVAL);
})();
