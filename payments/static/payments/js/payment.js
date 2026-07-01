/* ============================================
   Payment Gateway Test — Payment Platform JavaScript
   ============================================ */

document.addEventListener('DOMContentLoaded', function () {

  // ---- Staggered fade-in animations ----
  const animatedElements = document.querySelectorAll('[data-animate]');
  animatedElements.forEach(function (el, index) {
    const delay = index * 100; // 100ms stagger
    setTimeout(function () {
      el.classList.add('animate-in');
    }, delay);
  });

  // ---- Auto-dismiss Django messages after 5 seconds ----
  const alerts = document.querySelectorAll('.alert-auto-dismiss');
  alerts.forEach(function (alert) {
    setTimeout(function () {
      alert.style.transition = 'opacity 0.5s ease, transform 0.5s ease';
      alert.style.opacity = '0';
      alert.style.transform = 'translateY(-10px)';
      setTimeout(function () {
        alert.remove();
      }, 500);
    }, 5000);
  });

});

/**
 * Confirm payment before form submission.
 * @returns {boolean} Whether the user confirmed.
 */
function confirmPayment() {
  const checkbox = document.getElementById('confirmCheckbox');
  if (checkbox && !checkbox.checked) {
    alert('Please confirm that you want to proceed with this payment.');
    return false;
  }
  return confirm(
    'You are about to be redirected to the payment gateway. Do you want to continue?'
  );
}

/**
 * Print the current page (used for receipt printing).
 */
function printReceipt() {
  window.print();
}
