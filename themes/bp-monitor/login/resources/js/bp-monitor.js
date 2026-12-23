// "Forgot password?" should open with the email already typed on the login form.
// Keycloak can't know what was typed (nothing has been submitted), so hand it over in this tab's sessionStorage:
// the login page saves it when the link is used; the reset page fills the field and removes it straight away.
// It is never sent anywhere and never outlives the tab.
function bpMonitorLoginPage() {
  // A way back to the landing page, under the card on every sign-in page.
  var box = document.querySelector('.pf-v5-c-login__container');
  if (box) {
    var home = document.createElement('a');
    home.className = 'carle7-home';
    home.href = 'https://carle7.com/';
    home.textContent = '\u2190 Back to carle7.com';
    box.appendChild(home);
  }

  var KEY = 'bpmonitor.resetEmail';
  var login = document.getElementById('kc-form-login');
  if (login) {
    var email = login.querySelector('#username');
    var link = document.querySelector('a[href*="reset-credentials"]');
    if (email && link) {
      link.addEventListener('click', function () {
        var value = email.value.trim();
        if (value) { sessionStorage.setItem(KEY, value); } else { sessionStorage.removeItem(KEY); }
      });
    }
  }
  var reset = document.getElementById('kc-reset-password-form');
  if (reset) {
    var field = reset.querySelector('#username');
    var saved = sessionStorage.getItem(KEY);
    sessionStorage.removeItem(KEY);
    if (field && saved && !field.value) { field.value = saved; }
  }
  // The account email on "Choose a password" is a normal-looking username field (so password managers pick it up) that
  // cannot be edited: block typing, pasting, cutting and dropping. The server ignores what is posted for it anyway.
  var locked = document.querySelector('input[data-locked]');
  if (locked) {
    ['beforeinput', 'drop'].forEach(function (type) {
      locked.addEventListener(type, function (e) { e.preventDefault(); });
    });
    locked.addEventListener('keydown', function (e) { if (e.key === 'Backspace' || e.key === 'Delete') { e.preventDefault(); } });
  }
}
// This file is loaded in the page head, before the form exists, so wait for the page.
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', bpMonitorLoginPage);
} else {
  bpMonitorLoginPage();
}
