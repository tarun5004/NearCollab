const backendOrigin = document.querySelector('meta[name="nearcollab-backend"]').content;
const status = document.querySelector('[data-edge-handoff]');
const locality = document.querySelector('#locality');

if (locality) {
  const requested = new URLSearchParams(location.search).get('locality');
  if (Array.from(locality.options).some((option) => option.value === requested)) {
    locality.value = requested;
  }

  function syncLocality() {
    const links = document.querySelectorAll('a[href*="locality="], .market-path.business-entry');
    for (const link of links) {
      const url = new URL(link.href);
      url.searchParams.set('locality', locality.value);
      link.href = url.href;
    }
    const data = document.querySelector('#near-showcase-data');
    if (data) {
      const examples = JSON.parse(data.textContent);
      const url = new URL(examples[0].destination, location.origin);
      url.searchParams.set('locality', locality.value);
      examples[0].destination = url.pathname + url.search;
      data.textContent = JSON.stringify(examples);
    }
  }

  syncLocality();
  locality.addEventListener('change', syncLocality);
}

function showHandoff(destination) {
  const url = new URL(destination, location.href);
  if (url.origin !== backendOrigin) return;
  status.textContent = url.pathname === '/discover'
    ? 'Opening creator search… This can take a moment.'
    : 'Opening NearCollab… This can take a moment.';
}

document.addEventListener('click', (event) => {
  if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  const link = event.target.closest('a[href]');
  if (!link || (link.target && link.target !== '_self')) return;
  const url = new URL(link.href);
  if (locality && url.origin === location.origin && url.pathname === '/for-business') {
    url.searchParams.set('locality', locality.value);
    link.href = url.href;
  }
  showHandoff(url.href);
});

document.addEventListener('submit', (event) => {
  if (event.defaultPrevented || event.target.target) return;
  const destination = event.submitter?.hasAttribute('formaction')
    ? event.submitter.formAction
    : event.target.action;
  showHandoff(destination);
});

window.addEventListener('pageshow', () => { status.textContent = ''; });
