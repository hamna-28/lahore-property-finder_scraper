const loginForm = document.getElementById('login-form');
const registerForm = document.getElementById('register-form');
const authForm = loginForm || registerForm;
const authMessage = document.getElementById('auth-message');

function nextDestination(isRegistration) {
  const requested = new URLSearchParams(location.search).get('next');
  if (requested && requested.startsWith('/') && !requested.startsWith('//')) return requested;
  return isRegistration ? '/plans' : '/dashboard';
}

async function submitAuth(event) {
  event.preventDefault();
  const isRegistration = Boolean(registerForm);
  const button = authForm.querySelector('button[type="submit"]');
  const payload = Object.fromEntries(new FormData(authForm).entries());
  button.disabled = true;
  authMessage.textContent = '';
  authMessage.classList.remove('error');
  try {
    const response = await fetch(
      isRegistration ? '/api/v1/auth/register' : '/api/v1/auth/login',
      {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(payload)
      }
    );
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || 'Could not complete the request.');
    location.assign(nextDestination(isRegistration));
  } catch (error) {
    authMessage.textContent = error.message || 'Could not complete the request.';
    authMessage.classList.add('error');
    button.disabled = false;
  }
}

if (authForm) authForm.addEventListener('submit', submitAuth);

fetch('/api/v1/auth/me')
  .then(response => {
    if (response.ok) location.replace('/dashboard');
  })
  .catch(error => console.error('Could not check the signed-in account:', error));
