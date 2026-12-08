(() => {
  let refreshTimer = 0;
  let refreshInFlight = false;
  let refreshQueued = false;
  const pendingPackages = new Set();

  const openSections = () => Array.from(
    document.querySelectorAll('[data-package-card] details[open]'),
    (details) => details.querySelector('summary')?.textContent?.trim() || '',
  );

  const showStatus = (message, error = false) => {
    const status = document.querySelector('[data-package-status]');
    if (!status) return;
    status.hidden = false;
    status.textContent = message;
    status.classList.toggle('notice--danger', error);
  };

  const refreshCard = async () => {
    if (refreshInFlight) {
      refreshQueued = true;
      return;
    }
    const currentCard = document.querySelector('[data-package-card]');
    if (!currentCard) return;
    refreshInFlight = true;
    try {
      const response = await fetch(window.location.href, {
        credentials: 'same-origin',
        headers: { 'X-WrtMonitor-Refresh': 'packages' },
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const copy = new DOMParser().parseFromString(await response.text(), 'text/html');
      const nextCard = copy.querySelector('[data-package-card]');
      if (!nextCard) throw new Error('Package card is missing');
      if (!currentCard.isConnected) return;
      const expanded = openSections();
      const searchValue = currentCard.querySelector('[data-package-search]')?.value || '';
      const currentStatus = currentCard.querySelector('[data-package-status]');
      nextCard.querySelector('[data-package-status]').replaceWith(currentStatus);
      nextCard.querySelectorAll('details').forEach((details) => {
        const label = details.querySelector('summary')?.textContent?.trim() || '';
        if (expanded.some((value) => value && label.startsWith(value.replace(/\s*\(\d+\)$/, '')))) {
          details.open = true;
        }
      });
      nextCard.querySelectorAll('[data-package-upgrade-form]').forEach((form) => {
        if (pendingPackages.has(form.dataset.packageName)) setUpgradePending(form, true);
      });
      currentCard.replaceWith(nextCard);
      const search = nextCard.querySelector('[data-package-search]');
      if (search) {
        search.value = searchValue;
        search.dispatchEvent(new Event('input', { bubbles: true }));
      }
    } catch (_) {
      showStatus('Не удалось обновить список пакетов. Обновите страницу вручную.', true);
    } finally {
      refreshInFlight = false;
      if (refreshQueued) {
        refreshQueued = false;
        scheduleRefresh(0);
      }
    }
  };

  const scheduleRefresh = (delay = 250) => {
    window.clearTimeout(refreshTimer);
    refreshTimer = window.setTimeout(refreshCard, delay);
  };

  const setUpgradePending = (form, pending) => {
    const button = form.querySelector('button[type="submit"]');
    if (!button) return;
    button.disabled = pending;
    button.textContent = pending ? 'В очереди…' : 'Обновить';
  };

  document.addEventListener('submit', async (event) => {
    const form = event.target.closest('[data-package-upgrade-form]');
    if (!form) return;
    event.preventDefault();
    const packageName = form.dataset.packageName || 'пакет';
    if (pendingPackages.has(packageName) || !window.confirm(`Обновить пакет ${packageName}?`)) return;
    pendingPackages.add(packageName);
    setUpgradePending(form, true);
    try {
      const response = await fetch(form.action, {
        method: 'POST',
        body: new FormData(form),
        credentials: 'same-origin',
        headers: { Accept: 'application/json' },
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const result = await response.json();
      if (!result.command_id) throw new Error('Missing command ID');
      showStatus(`Обновление ${packageName} поставлено в очередь.`);
      scheduleRefresh(800);
    } catch (_) {
      showStatus(`Не удалось поставить обновление ${packageName} в очередь.`, true);
    } finally {
      pendingPackages.delete(packageName);
      document.querySelectorAll('[data-package-upgrade-form]').forEach((currentForm) => {
        if (currentForm.dataset.packageName === packageName) setUpgradePending(currentForm, false);
      });
    }
  });

  window.addEventListener('wrtmonitor:command', () => scheduleRefresh(350));
  window.addEventListener('wrtmonitor:telemetry', () => scheduleRefresh(250));
})();
