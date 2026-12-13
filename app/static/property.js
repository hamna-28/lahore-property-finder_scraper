const statusBox = document.getElementById('detail-status');
const content = document.getElementById('detail-content');
const params = new URLSearchParams(location.search);
const id = params.get('id');
const imageUrlOf = value => {
  if (typeof value === 'string') return value;
  if (value && typeof value === 'object') {
    let url = '';
    for (const key of ['url','src','imageUrl','photoUrl','original','large','medium','thumbnail','path']) {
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
const safe = value => String(value ?? '').replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
const money = value => {
  const n = Number(value);
  if (!Number.isFinite(n)) return 'Price on request';
  if (n >= 10000000) return `PKR ${(n / 10000000).toFixed(n % 10000000 === 0 ? 0 : 2)} crore`;
  if (n >= 100000) return `PKR ${(n / 100000).toFixed(n % 100000 === 0 ? 0 : 1)} lakh`;
  return `PKR ${n.toLocaleString('en-PK')}`;
};
function showError(message) {
  statusBox.hidden = false;
  statusBox.innerHTML = `<div class="empty-art">!</div><h3>Property details unavailable</h3><p>${safe(message)}</p><p><a href="/">Return to search</a></p>`;
}
function tierMarkup(tier) {
  if (!tier) return '';
  const value = String(tier).toLowerCase();
  const klass = value.includes('super') ? 'tier-superhot' : value.includes('hot') ? 'tier-hot' : 'tier-standard';
  return `<span class="listing-tier ${klass}">${safe(tier)}</span>`;
}
function descriptionMarkup(description) {
  let text = String(description || '')
    .replace(/\r\n?/g, '\n')
    .replace(/\u00a0/g, ' ')
    .replace(/-{3,}/g, '\n\n');
  text = text
    .replace(/\*\s*([A-Z][A-Z\s&/]{2,})\s*\*/g, '\n## $1\n')
    .replace(/\*\s*([^*\n]{2,60}:)\s*\*/g, '\n## $1\n')
    .replace(/\s+-\s+(?=(?:\*|[A-Za-z0-9]))/g, '\n- ')
    .replace(/[ \t]*\n[ \t]*/g, '\n')
    .replace(/\n{3,}/g, '\n\n')
    .trim();

  const formatInline = value => safe(value)
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/\*([^*]+)\*/g, '<strong>$1</strong>')
    .replace(/_([^_]+)_/g, '<em>$1</em>');
  const blocks = [];
  let listItems = [];
  const flushList = () => {
    if (listItems.length) {
      blocks.push(`<ul>${listItems.map(item => `<li>${formatInline(item)}</li>`).join('')}</ul>`);
      listItems = [];
    }
  };

  for (const line of text.split('\n')) {
    const trimmed = line.trim();
    if (!trimmed) {
      flushList();
    } else if (trimmed.startsWith('## ')) {
      flushList();
      blocks.push(`<h3>${formatInline(trimmed.slice(3).replace(/\*+$/g, '').trim())}</h3>`);
    } else if (/^-\s+/.test(trimmed)) {
      listItems.push(trimmed.replace(/^-\s+/, ''));
    } else {
      flushList();
      blocks.push(`<p>${formatInline(trimmed)}</p>`);
    }
  }
  flushList();
  return blocks.join('') || '<p>No description was provided in the source listing.</p>';
}
function renderMap(p) {
  const lat = Number(p.Latitude), lon = Number(p.Longitude);
  if (!Number.isFinite(lat) || !Number.isFinite(lon)) {
    return `<section class="detail-section location-section"><h2>Location & nearby</h2><p class="muted">The source listing did not provide map coordinates for this property. Open the original listing to check its location.</p></section>`;
  }
  return `<section class="detail-section location-section"><div class="nearby-heading"><h2>Location & nearby</h2><a class="map-link" href="https://www.openstreetmap.org/?mlat=${lat}&mlon=${lon}#map=16/${lat}/${lon}" target="_blank" rel="noopener noreferrer">Open full map ↗</a></div><div id="property-map" class="property-map" data-lat="${lat}" data-lon="${lon}"></div><div class="nearby-content"><div id="nearby-list" class="nearby-list"></div></div></section>`;
}
function initMap(p) {
  const mapNode = document.getElementById('property-map');
  if (!mapNode) return;
  const lat = Number(p.Latitude), lon = Number(p.Longitude);
  const loadMap = () => {
    if (!window.L) {
      return;
    }
    const map = L.map(mapNode, {scrollWheelZoom: false}).setView([lat, lon], 15);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19, attribution: '&copy; OpenStreetMap contributors'
    }).addTo(map);
    L.marker([lat, lon]).addTo(map).bindPopup('<b>Property location</b>').openPopup();
    fetch(`/api/v1/properties/${encodeURIComponent(id)}/nearby?lat=${lat}&lon=${lon}&radius=1500`)
      .then(r => r.json().then(data => ({ok:r.ok, data})))
      .then(({ok, data}) => {
        if (!ok) throw new Error(data.detail || 'Nearby places are unavailable.');
        const places = data.places || [];
        const list = document.getElementById('nearby-list');
        list.innerHTML = places.map(place => {
          const distance = place.distance_m < 1000 ? `${place.distance_m} m` : `${(place.distance_m/1000).toFixed(1)} km`;
          L.circleMarker([place.lat, place.lon], {radius:6, color:'#176b4b', fillColor:'#ffffff', fillOpacity:1, weight:2})
            .addTo(map).bindPopup(`<b>${safe(place.name)}</b><br>${safe(place.category)} · ${distance}`);
          return `<div class="nearby-item"><span class="nearby-dot"></span><span><b>${safe(place.name)}</b><small>${safe(place.category)}</small></span><em>${distance}</em></div>`;
        }).join('');
        if (places.length) {
          const bounds = L.latLngBounds([[lat, lon], ...places.map(x => [x.lat, x.lon])]);
          map.fitBounds(bounds.pad(0.18), {maxZoom: 15});
        }
      })
      .catch(() => { /* Keep the location section clean if nearby data is unavailable. */ });
  };
  if (window.L) loadMap();
  else {
    const existing = document.querySelector('script[data-leaflet]');
    if (existing) {
      existing.addEventListener('load', loadMap, {once:true});
      existing.addEventListener('error', () => {}, {once:true});
      return;
    }
    const script = document.createElement('script');
    script.dataset.leaflet = 'true';
    script.src = 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.js';
    script.onload = loadMap;
    script.onerror = () => {}; 
    document.head.appendChild(script);
  }
}
function render(p) {
  const images = (Array.isArray(p.Images) ? p.Images : []).map(imageUrlOf).filter(Boolean);
  if (!images.length) {
    const coverPhoto = imageUrlOf(p.coverPhoto);
    if (coverPhoto) images.push(coverPhoto);
  }
  const amenities = Array.isArray(p.Amenities) ? p.Amenities : (p.Amenities ? String(p.Amenities).split(';').map(x => x.trim()).filter(Boolean) : []);
  const location = [p['Sub-Area'], p.Area].filter(Boolean).join(' · ') || 'Lahore';
  const gallery = images.length ? `<div class="detail-gallery">${images.map((url, i) => `<img src="/api/v1/media/image?url=${encodeURIComponent(url)}" alt="Property photo ${i+1}" loading="${i ? 'lazy' : 'eager'}" onerror="this.onerror=null;this.src='/static/property-placeholder.svg'">`).join('')}</div>` : `<div class="detail-no-image">⌂<span>No property photos were available from the source listing.</span></div>`;
  const facts = [
    ['Property type', p['Property Type']], ['Bedrooms', p.Bedrooms], ['Bathrooms', p.Bathrooms],
    ['Area', p['Area (Marla)'] != null ? `${p['Area (Marla)']} marla` : (p['Area (Sq Ft)'] != null ? `${p['Area (Sq Ft)']} sq ft` : null)],
    ['Locality', location], ['Agency', p.Agency], ['Listing ID', p['Listing ID']]
  ].filter(([,v]) => v !== null && v !== undefined && v !== '');
  const phone = p.Mobile ? `<a class="contact-action" href="tel:${safe(p.Mobile)}">Call ${safe(p.Mobile)}</a>` : '<span class="muted">Phone number not available in source listing.</span>';
  const whatsappDigits = String(p.WhatsApp || p.Mobile || '').replace(/\D/g, '');
  const whatsapp = whatsappDigits ? `<a class="contact-action contact-whatsapp" href="https://wa.me/${whatsappDigits}" target="_blank" rel="noopener noreferrer">WhatsApp</a>` : '';
  const agency = `<section class="detail-section agency-section"><h2>Agency & contact information</h2><div class="agency-panel"><div class="agency-info"><strong>${safe(p.Agency || 'Agency information unavailable')}</strong><span>${safe(p['Contact Name'] || 'Agent name not provided')}</span><div class="agency-actions">${phone}${whatsapp}</div></div>${p['Agency URL'] && typeof p['Agency URL'] === 'string' ? `<a class="agency-profile" href="${safe(p['Agency URL'])}" target="_blank" rel="noopener noreferrer">Agency profile ↗</a>` : ''}</div><p class="nearby-attribution">Contact details are displayed only when provided in the public listing. No agency logos are displayed.</p></section>`;
  content.innerHTML = `${gallery}<section class="detail-summary"><div><div class="detail-badges"><span class="type-pill">${safe(p['Property Type'] || 'Property')}</span>${tierMarkup(p['Listing Tier'])}</div><h1>${safe(p['Property Type'] || 'Property')} for sale in ${safe(location)}</h1><p class="detail-location">⌖ ${safe(location)}</p></div><div class="detail-price">${safe(money(p['Price (PKR)']))}</div></section><section class="detail-section"><h2>Property overview</h2><div class="fact-grid">${facts.map(([k,v]) => `<div class="fact"><span>${safe(k)}</span><strong>${safe(v)}</strong></div>`).join('')}</div></section>${agency}${renderMap(p)}<section class="detail-section"><h2>Key amenities</h2>${amenities.length ? `<div class="amenity-grid">${amenities.map(a => `<div class="amenity"><span>✓</span>${safe(a)}</div>`).join('')}</div>` : '<p class="muted">Amenities were not available in the source listing.</p>'}</section><section class="detail-section"><h2>Description</h2><div class="detail-description">${descriptionMarkup(p.Description)}</div></section><div class="detail-actions"><a class="source-button" href="${safe(p['Listing URL'] || '#')}" target="_blank" rel="noopener noreferrer">Open original Zameen listing ↗</a><a class="back-link" href="/?restore=1">← Back to search results</a></div>`;
  statusBox.hidden = true;
  content.hidden = false;
  initMap(p);
}
// Keep the colour mode consistent between the search page and detail page.
const detailThemeToggle = document.getElementById('theme-toggle');
(function setupDetailTheme() {
  const saved = localStorage.getItem('lahorefinder-theme');
  if (saved === 'dark') document.documentElement.dataset.theme = 'dark';
  const paint = () => {
    if (detailThemeToggle) detailThemeToggle.textContent = document.documentElement.dataset.theme === 'dark' ? '☀' : '☾';
  };
  paint();
  detailThemeToggle?.addEventListener('click', () => {
    const dark = document.documentElement.dataset.theme !== 'dark';
    if (dark) document.documentElement.dataset.theme = 'dark';
    else delete document.documentElement.dataset.theme;
    localStorage.setItem('lahorefinder-theme', dark ? 'dark' : 'light');
    paint();
  });
})();

(async () => {
  if (!id) return showError('The listing reference is incomplete. Go back to search and open the property again.');
  try {
    const response = await fetch(`/api/v1/properties/${encodeURIComponent(id)}/details`);
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || 'The source listing could not be reached.');
    render(data.property);
  } catch (error) { showError(error.message || 'Please try again later.'); }
})();
