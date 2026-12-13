const accountNav = document.getElementById('account-nav');
const registerNav = document.getElementById('register-nav');
const dashboardNav = document.getElementById('dashboard-nav');
const logoutButton = document.getElementById('logout-btn');

async function updateAccountNavigation() {
  try {
    const response = await fetch('/api/v1/auth/me');
    const signedIn = response.ok;
    if (accountNav) {
      accountNav.hidden = signedIn;
      accountNav.textContent = 'Sign in';
    }
    if (registerNav) registerNav.hidden = signedIn;
    if (dashboardNav) dashboardNav.hidden = !signedIn;
    if (logoutButton) logoutButton.hidden = !signedIn;
    document.dispatchEvent(new CustomEvent('accountstatus', {detail: {signedIn}}));
  } catch (error) {
    console.error('Could not check the signed-in account:', error);
  }
}

if (logoutButton) {
  logoutButton.addEventListener('click', async () => {
    logoutButton.disabled = true;
    try {
      const response = await fetch('/api/v1/auth/logout', {method: 'POST'});
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || 'Could not sign out.');
      try {
        sessionStorage.removeItem('lahorefinder-last-search-v1');
      } catch (error) {
        console.warn('Could not clear previous search results from this browser session:', error);
      }
      location.assign('/');
    } catch (error) {
      logoutButton.disabled = false;
      const message = document.getElementById('dashboard-message');
      if (message) {
        message.textContent = error.message || 'Could not sign out.';
        message.classList.add('error');
      } else {
        alert(error.message || 'Could not sign out.');
      }
    }
  });
}

updateAccountNavigation();
