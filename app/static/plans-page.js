const plansMessage = document.getElementById('plans-message');
const plansList = document.getElementById('plans-list');
const currentPlanCard = document.getElementById('current-plan-card');
const plansAuthLinks = document.getElementById('plans-auth-links');

function showPlansMessage(message, error = false) {
  plansMessage.textContent = message;
  plansMessage.classList.toggle('error', error);
}

function planCard(plan, subscription, signedIn) {
  const card = document.createElement('article');
  card.className = `plan-page-card${plan.available ? ' plan-page-available' : ' plan-page-unavailable'}`;
  const name = document.createElement('h2');
  name.textContent = plan.name;
  const price = document.createElement('p');
  price.className = 'plan-price';
  price.textContent = plan.available ? 'Free' : 'Coming soon';
  const details = document.createElement('p');
  details.className = 'plan-details';
  details.textContent = plan.available
    ? `${plan.credits} search credits · ${plan.duration_days} days`
    : 'Paid subscription · payment processing is not configured';
  card.append(name, price, details);

  const isCurrent = Boolean(subscription?.active && subscription.plan_id === plan.id);
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'search-btn plan-action';
  button.textContent = isCurrent
    ? 'Current plan'
    : !plan.available
      ? 'Unavailable'
      : signedIn
        ? 'Activate free plan'
        : 'Sign in to activate';
  button.disabled = isCurrent || !plan.available;
  if (plan.available && !signedIn) {
    button.addEventListener('click', () => location.assign('/login?next=%2Fplans'));
  } else if (plan.available && signedIn) {
    button.addEventListener('click', () => activatePlan(button, plan.id));
  }
  card.append(button);
  return card;
}

async function activatePlan(button, planId) {
  button.disabled = true;
  showPlansMessage('');
  try {
    const response = await fetch('/api/v1/subscriptions/activate', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({plan_id: planId})
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || 'Could not activate this plan.');
    showPlansMessage('Free plan activated. Your dashboard now shows the updated credits.');
    await loadPlansPage();
  } catch (error) {
    showPlansMessage(error.message || 'Could not activate this plan.', true);
    button.disabled = false;
  }
}

async function loadPlansPage() {
  try {
    const plansResponse = await fetch('/api/v1/plans');
    if (!plansResponse.ok) throw new Error('Could not load subscription plans.');
    const {plans} = await plansResponse.json();
    const accountResponse = await fetch('/api/v1/auth/me');
    const signedIn = accountResponse.ok;
    let subscription = null;
    let credits = null;
    if (signedIn) {
      const [subscriptionResponse, creditsResponse] = await Promise.all([
        fetch('/api/v1/subscriptions/me'),
        fetch('/api/v1/credits/me')
      ]);
      if (!subscriptionResponse.ok || !creditsResponse.ok) {
        throw new Error('Could not load your current plan.');
      }
      subscription = (await subscriptionResponse.json()).subscription;
      credits = await creditsResponse.json();
    }

    plansAuthLinks.hidden = signedIn;
    if (signedIn && subscription?.active) {
      const plan = plans.find(item => item.id === subscription.plan_id);
      currentPlanCard.hidden = false;
      currentPlanCard.replaceChildren();
      const heading = document.createElement('strong');
      heading.textContent = `Your current plan: ${plan?.name || subscription.plan_id}`;
      const balance = document.createElement('span');
      balance.textContent = `${credits.available} of ${credits.total} credits available · ${credits.used} used`;
      const expiry = document.createElement('span');
      expiry.textContent = `Renews/expires ${new Date(subscription.expiry_date).toLocaleDateString()}`;
      currentPlanCard.append(heading, balance, expiry);
    } else {
      currentPlanCard.hidden = true;
      currentPlanCard.replaceChildren();
    }
    plansList.replaceChildren(...plans.map(plan => planCard(plan, subscription, signedIn)));
  } catch (error) {
    showPlansMessage(error.message || 'Could not load subscription plans.', true);
  }
}

loadPlansPage();
