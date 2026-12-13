const dashboardContent = document.getElementById('dashboard-content');
const dashboardMessage = document.getElementById('dashboard-message');

function showDashboardMessage(message, error = false) {
  dashboardMessage.textContent = message;
  dashboardMessage.classList.toggle('error', error);
}

function historyRow(item) {
  const row = document.createElement('div');
  row.className = 'dashboard-history-row';
  const description = document.createElement('span');
  description.textContent = item.description;
  const date = document.createElement('time');
  date.dateTime = item.created_at;
  date.textContent = new Date(item.created_at).toLocaleString();
  const amount = document.createElement('strong');
  amount.className = item.amount < 0 ? 'credit-debit' : 'credit-grant';
  amount.textContent = `${item.amount > 0 ? '+' : ''}${item.amount} ${Math.abs(item.amount) === 1 ? 'credit' : 'credits'}`;
  row.append(description, date, amount);
  return row;
}

async function loadDashboard() {
  try {
    const userResponse = await fetch('/api/v1/auth/me');
    if (userResponse.status === 401) {
      location.replace('/login?next=%2Fdashboard');
      return;
    }
    if (!userResponse.ok) throw new Error('Could not load your account.');
    const {user} = await userResponse.json();
    const [subscriptionResponse, creditsResponse, historyResponse] = await Promise.all([
      fetch('/api/v1/subscriptions/me'),
      fetch('/api/v1/credits/me'),
      fetch('/api/v1/credits/history?limit=100')
    ]);
    if (!subscriptionResponse.ok || !creditsResponse.ok || !historyResponse.ok) {
      throw new Error('Could not load your subscription and credit history.');
    }
    const {subscription, active} = await subscriptionResponse.json();
    const credits = await creditsResponse.json();
    const history = (await historyResponse.json()).transactions;

    document.getElementById('dashboard-title').textContent = `Welcome, ${user.name}.`;
    const planName = subscription?.plan_id
      ? subscription.plan_id.charAt(0).toUpperCase() + subscription.plan_id.slice(1)
      : 'No active plan';
    document.getElementById('dashboard-plan-name').textContent = active ? planName : 'No active plan';
    document.getElementById('dashboard-plan-expiry').textContent = active
      ? `Active until ${new Date(subscription.expiry_date).toLocaleDateString()}`
      : 'Choose a plan to start searching.';

    document.getElementById('credits-remaining').textContent = credits.available;
    document.getElementById('credits-used').textContent = credits.used;
    document.getElementById('credits-total').textContent = credits.total;
    document.getElementById('credits-note').textContent = credits.reserved
      ? `${credits.reserved} search credit currently reserved while a search is running.`
      : active
        ? `${credits.used} successful ${credits.used === 1 ? 'search' : 'searches'} used in this plan.`
        : 'Activate the free plan for 5 searches over 30 days.';
    const progress = credits.total > 0 ? Math.min(100, credits.used / credits.total * 100) : 0;
    const progressBar = document.getElementById('credit-progress-bar');
    progressBar.style.width = `${progress}%`;
    progressBar.parentElement.setAttribute('aria-valuenow', String(credits.used));
    progressBar.parentElement.setAttribute('aria-valuemax', String(credits.total));

    const historyList = document.getElementById('credit-history-list');
    if (history.length) {
      historyList.replaceChildren(...history.map(historyRow));
    } else {
      const empty = document.createElement('p');
      empty.className = 'history-empty';
      empty.textContent = 'No credit activity yet. Activate a plan to get started.';
      historyList.replaceChildren(empty);
    }
    dashboardContent.hidden = false;
  } catch (error) {
    showDashboardMessage(error.message || 'Could not load your dashboard.', true);
  }
}

loadDashboard();
