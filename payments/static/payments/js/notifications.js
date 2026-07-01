/**
 * notifications.js
 * Polls the server for unread admin notifications every 5 seconds.
 * Shows a toast pop-up and updates the notification bell badge.
 */

(function () {
  'use strict';

  // Only run for staff users (the bell element is only rendered for staff)
  const bell = document.getElementById('notification-bell');
  if (!bell) return;

  const badge = document.getElementById('notification-badge');
  const dropdownList = document.getElementById('notification-list');
  const toastContainer = document.getElementById('toast-container');
  const markAllBtn = document.getElementById('mark-all-read-btn');

  let lastKnownIds = new Set();
  let isFirstLoad = true;

  // ─── Fetch notifications from API ───────────────────────────────────────────
  function fetchNotifications() {
    fetch('/api/notifications/', {
      headers: { 'X-Requested-With': 'XMLHttpRequest' },
      credentials: 'same-origin',
    })
      .then((res) => res.json())
      .then((data) => {
        updateBadge(data.unread_count);
        renderDropdown(data.notifications);

        if (!isFirstLoad) {
          // Find truly new notifications (not seen before)
          data.notifications.forEach((n) => {
            if (!lastKnownIds.has(n.id)) {
              showToast(n);
            }
          });
        }

        // Update the known IDs set
        lastKnownIds = new Set(data.notifications.map((n) => n.id));
        isFirstLoad = false;
      })
      .catch((err) => console.warn('Notification fetch failed:', err));
  }

  // ─── Update Bell Badge ───────────────────────────────────────────────────────
  function updateBadge(count) {
    if (!badge) return;
    if (count > 0) {
      badge.textContent = count > 99 ? '99+' : count;
      badge.style.display = 'flex';
    } else {
      badge.style.display = 'none';
    }
  }

  // ─── Render Dropdown List ────────────────────────────────────────────────────
  function renderDropdown(notifications) {
    if (!dropdownList) return;
    dropdownList.innerHTML = '';

    if (notifications.length === 0) {
      dropdownList.innerHTML = `
        <li class="notif-empty">
          <i class="bi bi-check2-all me-2"></i>All caught up!
        </li>`;
      if (markAllBtn) markAllBtn.style.display = 'none';
      return;
    }

    if (markAllBtn) markAllBtn.style.display = 'block';

    notifications.forEach((n) => {
      const item = document.createElement('li');
      item.className = 'notif-item';
      item.dataset.id = n.id;
      item.innerHTML = `
        <div class="notif-icon"><i class="bi bi-check-circle-fill"></i></div>
        <div class="notif-body">
          <div class="notif-title">${escapeHtml(n.title)}</div>
          <div class="notif-msg">${escapeHtml(n.message)}</div>
          <div class="notif-time"><i class="bi bi-clock me-1"></i>${n.created_at}</div>
        </div>`;
      item.addEventListener('click', () => markRead(n.id, item));
      dropdownList.appendChild(item);
    });
  }

  // ─── Mark single notification as read ────────────────────────────────────────
  function markRead(id, element) {
    fetch(`/api/notifications/read/${id}/`, {
      method: 'POST',
      headers: {
        'X-CSRFToken': getCookie('csrftoken'),
        'X-Requested-With': 'XMLHttpRequest',
      },
      credentials: 'same-origin',
    })
      .then((res) => res.json())
      .then(() => {
        if (element) element.remove();
        lastKnownIds.delete(id);
        fetchNotifications();
      });
  }

  // ─── Mark all as read ────────────────────────────────────────────────────────
  if (markAllBtn) {
    markAllBtn.addEventListener('click', (e) => {
      e.preventDefault();
      fetch('/api/notifications/read-all/', {
        method: 'POST',
        headers: {
          'X-CSRFToken': getCookie('csrftoken'),
          'X-Requested-With': 'XMLHttpRequest',
        },
        credentials: 'same-origin',
      })
        .then((res) => res.json())
        .then(() => {
          lastKnownIds.clear();
          fetchNotifications();
        });
    });
  }

  // ─── Show Toast Pop-up ───────────────────────────────────────────────────────
  function showToast(notification) {
    if (!toastContainer) return;

    const toastId = `toast-${notification.id}`;
    const toastEl = document.createElement('div');
    toastEl.className = 'notif-toast';
    toastEl.id = toastId;
    toastEl.setAttribute('role', 'alert');
    toastEl.innerHTML = `
      <div class="notif-toast-header">
        <span class="notif-toast-icon"><i class="bi bi-bell-fill"></i></span>
        <strong>${escapeHtml(notification.title)}</strong>
        <button class="notif-toast-close" onclick="this.closest('.notif-toast').remove()">
          <i class="bi bi-x-lg"></i>
        </button>
      </div>
      <div class="notif-toast-body">${escapeHtml(notification.message)}</div>
      <div class="notif-toast-time"><i class="bi bi-clock me-1"></i>${notification.created_at}</div>`;

    toastContainer.appendChild(toastEl);

    // Animate in
    requestAnimationFrame(() => {
      requestAnimationFrame(() => toastEl.classList.add('show'));
    });

    // Auto-dismiss after 7 seconds
    setTimeout(() => {
      toastEl.classList.remove('show');
      setTimeout(() => toastEl.remove(), 400);
    }, 7000);
  }

  // ─── Helpers ─────────────────────────────────────────────────────────────────
  function getCookie(name) {
    const value = `; ${document.cookie}`;
    const parts = value.split(`; ${name}=`);
    if (parts.length === 2) return parts.pop().split(';').shift();
    return '';
  }

  function escapeHtml(str) {
    const div = document.createElement('div');
    div.appendChild(document.createTextNode(str));
    return div.innerHTML;
  }

  // ─── Start polling ────────────────────────────────────────────────────────────
  fetchNotifications();
  setInterval(fetchNotifications, 5000);
})();
