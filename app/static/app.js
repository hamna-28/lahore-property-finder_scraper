const form = document.getElementById('search-form');
const searchButton = document.getElementById('search-btn');
const statusBox = document.getElementById('status');
const grid = document.getElementById('property-grid');
const resultTitle = document.getElementById('results-title');
const resultCount = document.getElementById('result-count');
const exportButton = document.getElementById('export-btn');
let lastSearch = null;
let latestResults = [];
const SEARCH_STATE_KEY = 'lahorefinder-last-search-v1';
let currentSearchSummary = null;

document.addEventListener('accountstatus', async event => {
  const label = searchButton.querySelector('span');
  if (!event.detail.signedIn) {
    label.textContent = 'Sign in to search';
    return;
  }
  try {
    const [subscriptionResponse, creditsResponse] = await Promise.all([
      fetch('/api/v1/subscriptions/me'),
      fetch('/api/v1/credits/me')
    ]);
    if (!subscriptionResponse.ok || !creditsResponse.ok) throw new Error('Could not load search credits.');
    const {active} = await subscriptionResponse.json();
    const credits = await creditsResponse.json();
    label.textContent = !active
      ? 'Choose a plan to search'
      : credits.available > 0
        ? 'Explore properties'
        : 'No credits · View plans';
  } catch (error) {
    console.error(error.message || 'Could not load search credits.');
  }
});

function saveSearchState() {
  try {
    sessionStorage.setItem(SEARCH_STATE_KEY, JSON.stringify({
      payload: lastSearch, properties: latestResults, searchSummary: currentSearchSummary, savedAt: Date.now()
    }));
  } catch (error) {
    console.warn('Could not preserve search results in this browser session:', error);
  }
}

function restoreSearchState() {
  try {
    const raw = sessionStorage.getItem(SEARCH_STATE_KEY);
    if (!raw) return;
    const state = JSON.parse(raw);
    if (!state || !state.payload || !Array.isArray(state.properties)) return;
    lastSearch = state.payload;
    latestResults = state.properties;
    const values = {
      category: state.payload.category || '', place: state.payload.place || '',
      'min-price': state.payload.min_price ?? '', 'max-price': state.payload.max_price ?? '',
      bedrooms: state.payload.bedrooms ?? ''
    };
    Object.entries(values).forEach(([id, value]) => {
      const field = document.getElementById(id);
      if (field) field.value = value;
    });
    resultTitle.textContent = 'Properties for sale in Lahore';
    currentSearchSummary = state.searchSummary || null;
    const renderedCount = renderProperties(latestResults);
    resultCount.textContent = `${renderedCount} ${renderedCount === 1 ? 'property' : 'properties'} shown`;
    updateResultsSummary(renderedCount, currentSearchSummary);
    exportButton.disabled = latestResults.length === 0;
    if (new URLSearchParams(location.search).has('restore')) {
      requestAnimationFrame(() => document.getElementById('results-section')?.scrollIntoView({behavior: 'instant', block: 'start'}));
    }
  } catch (error) {
    console.warn('Could not restore previous search results:', error);
    sessionStorage.removeItem(SEARCH_STATE_KEY);
  }
}

const money = value => {
  const n = Number(value);
  if (!Number.isFinite(n)) return 'Price on request';
  if (n >= 10000000) return `PKR ${(n / 10000000).toFixed(n % 10000000 === 0 ? 0 : 2)} crore`;
  if (n >= 100000) return `PKR ${(n / 100000).toFixed(n % 100000 === 0 ? 0 : 1)} lakh`;
  return `PKR ${n.toLocaleString('en-PK')}`;
};
const imageUrlOf = value => {
  if (typeof value === 'string') return value;
  if (value && typeof value === 'object') {
    let url = '';
    for (const key of ['url', 'src', 'imageUrl', 'photoUrl', 'original', 'large', 'medium', 'thumbnail', 'path']) {
      if (typeof value[key] === 'string' && value[key].trim()) {
        url = value[key].trim();
        break;
      }
    }
    if (url && !url.includes('zameen-dev.s3.eu-west-1.amazonaws.com')) return url;
    const id = String(value.id ?? '');
    if (/^\d+$/.test(id)) return `https://media.zameen.com/thumbnails/${id}-800x600.webp`;
    return url;
  }
  return '';
};
const scalar = value => (typeof value === 'string' || typeof value === 'number') ? String(value) : '';
const safe = value => String(value ?? '').replace(/[&<>"']/g, ch => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[ch]));
const showMessage = (title, message, error = false) => {
  statusBox.className = `empty-state${error ? ' error-state' : ''}`;
  statusBox.innerHTML = `<div class="empty-art">${error ? '!' : '⌕'}</div><h3>${safe(title)}</h3><p>${safe(message)}</p>`;
  statusBox.hidden = false;
};

function renderProperties(properties) {
  grid.innerHTML = '';
  if (!properties.length) {
    showMessage('No matching properties found', 'We checked the available Lahore result pages. Try a broader locality, a wider price range, or fewer bedroom restrictions.');
    return 0;
  }
  statusBox.hidden = true;
  grid.innerHTML = properties.map(p => {
    const location = [p['Sub-Area'], p.Area].filter(Boolean).join(' · ') || 'Lahore';
    const features = [
      p.Bedrooms != null ? `<span>▦ ${safe(p.Bedrooms)} beds</span>` : '',
      p.Bathrooms != null ? `<span>♧ ${safe(p.Bathrooms)} baths</span>` : '',
      p['Area (Marla)'] != null ? `<span>⌑ ${safe(p['Area (Marla)'])} marla</span>` : (p['Area (Sq Ft)'] != null ? `<span>⌑ ${safe(p['Area (Sq Ft)'])} sq ft</span>` : '')
    ].filter(Boolean).join('');
    const date = p['Date Posted (PKT)'] ? new Date(p['Date Posted (PKT)']).toLocaleDateString() : '';
    const image = imageUrlOf((p.Images || [])[0]) || imageUrlOf(p.coverPhoto);
    const imageUrl = image ? `/api/v1/media/image?url=${encodeURIComponent(image)}` : '/static/property-placeholder.svg';
    const imageBlock = `<img class="card-image" src="${safe(imageUrl)}" alt="Property ${safe(p['Listing ID'])}" loading="lazy" onerror="this.onerror=null;this.src='/static/property-placeholder.svg'">`;
    const detailUrl = `/property?id=${encodeURIComponent(scalar(p['Listing ID']))}&slug=${encodeURIComponent(scalar(p['Listing Slug']))}`;
    const tier = p['Listing Tier'] ? `<span class="listing-tier ${String(p['Listing Tier']).toLowerCase().includes('super') ? 'tier-superhot' : String(p['Listing Tier']).toLowerCase().includes('hot') ? 'tier-hot' : 'tier-standard'}">${safe(p['Listing Tier'])}</span>` : '';
    const phone = p.Mobile ? `<a class="card-phone" href="tel:${safe(p.Mobile)}">☎ ${safe(p.Mobile)}</a>` : '';
    return `<article class="property-card">${imageBlock}<div class="card-content"><div class="card-top"><span class="type-pill">${safe(p['Property Type'] || 'Property')}</span><span class="listing-id">ID ${safe(p['Listing ID'] || '—')}</span></div><div class="card-badges">${tier}</div><div class="price">${safe(money(p['Price (PKR)']))}</div><div class="location">⌖ &nbsp;${safe(location)}</div><div class="features">${features || '<span>Details not provided</span>'}</div><div class="card-bottom"><span class="agency">${safe(p.Agency || 'Private advertiser')}</span><span>${safe(date)}</span></div>${phone}<a class="details-link" href="${detailUrl}">View property details <b>→</b></a></div></article>`;
  }).join('');
  return grid.querySelectorAll('.property-card').length;
}

function updateResultsSummary(renderedCount, summary) {
  const summaryNode = document.getElementById('results-summary');
  if (!summaryNode) return;
  const candidateCount = Number(summary?.candidate_count);
  if (Number.isFinite(candidateCount) && candidateCount > renderedCount) {
    summaryNode.textContent =
      `${candidateCount} listings matched property type, area and price; ` +
      `${renderedCount} remain after bedroom filtering.`;
    return;
  }
  summaryNode.textContent = `${renderedCount} listings match your selected filters.`;
}

form.addEventListener('submit', async event => {
  event.preventDefault();
  const min = document.getElementById('min-price').value;
  const max = document.getElementById('max-price').value;
  if (min && max && Number(min) > Number(max)) {
    showMessage('Check your price range', 'Minimum price cannot be higher than maximum price.', true);
    return;
  }
  const payload = {
    category: document.getElementById('category').value || null,
    place: document.getElementById('place').value.trim() || null,
    min_price: min ? Number(min) : null,
    max_price: max ? Number(max) : null,
    bedrooms: document.getElementById('bedrooms').value ? Number(document.getElementById('bedrooms').value) : null,
    max_pages: 25
  };
  lastSearch = payload;
  searchButton.disabled = true;
  searchButton.querySelector('span').textContent = 'Searching…';
  exportButton.disabled = true;
  resultTitle.textContent = 'Finding properties…';
  resultCount.textContent = '';
  grid.innerHTML = '';
  showMessage('Searching all Lahore pages', 'Scanning up to 25 pages (up to 625 listings) and reading property details directly from the search API.');
  try {
    const response = await fetch('/api/v1/properties/search', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)
    });
    const data = await response.json();
    if (!response.ok) {
      if (response.status === 401) {
        location.assign(`/login?next=${encodeURIComponent('/')}`);
        return;
      }
      if (response.status === 403 || response.status === 402) {
        location.assign('/plans');
        return;
      }
      throw new Error(data.detail || 'The search could not be completed.');
    }
    latestResults = Array.isArray(data.properties) ? data.properties : [];
    currentSearchSummary = data.search_summary || null;
    saveSearchState();
    resultTitle.textContent = 'Properties for sale in Lahore';
    const renderedCount = renderProperties(latestResults);
    resultCount.textContent = `${renderedCount} ${renderedCount === 1 ? 'property' : 'properties'} shown`;
    updateResultsSummary(renderedCount, currentSearchSummary);
    exportButton.disabled = renderedCount === 0;
  } catch (error) {
    latestResults = [];
    resultTitle.textContent = 'Search could not be completed';
    showMessage('We couldn’t load the listings', error.message || 'Please try again in a moment.', true);
  } finally {
    searchButton.disabled = false;
    searchButton.querySelector('span').textContent = 'Explore properties';
  }
});

form.addEventListener('reset', () => {
  lastSearch = null;
  latestResults = [];
  grid.innerHTML = '';
  sessionStorage.removeItem(SEARCH_STATE_KEY);
  resultTitle.textContent = 'Ready when you are';
  resultCount.textContent = '';
  exportButton.disabled = true;
  showMessage('Your Lahore search starts here', 'Choose your filters above and hit Search properties to see matching listings.');
});

exportButton.addEventListener('click', async () => {
  if (!lastSearch || !latestResults.length) return;
  exportButton.disabled = true;
  exportButton.textContent = 'Preparing…';
  try {
    const response = await fetch('/api/v1/properties/export', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(lastSearch)
    });
    if (!response.ok) {
      const err = await response.json().catch(() => ({}));
      throw new Error(err.detail || 'Excel export failed.');
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = 'lahore_properties_for_sale.xlsx';
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  } catch (error) {
    alert(error.message || 'Excel export failed.');
  } finally {
    exportButton.disabled = false;
    exportButton.innerHTML = '↓ &nbsp;Download Excel';
  }
});

const themeToggle = document.getElementById('theme-toggle');
if (themeToggle) {
  const savedTheme = localStorage.getItem('lahorefinder-theme');
  if (savedTheme === 'dark') document.documentElement.dataset.theme = 'dark';
  const paintThemeButton = () => {
    themeToggle.textContent = document.documentElement.dataset.theme === 'dark' ? '☀' : '☾';
  };
  paintThemeButton();
  themeToggle.addEventListener('click', () => {
    const dark = document.documentElement.dataset.theme !== 'dark';
    if (dark) document.documentElement.dataset.theme = 'dark';
    else delete document.documentElement.dataset.theme;
    localStorage.setItem('lahorefinder-theme', dark ? 'dark' : 'light');
    paintThemeButton();
  });
}

restoreSearchState();
