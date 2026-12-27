(() => {
  const page = document.querySelector('[data-section]');
  if (!page) return;

  // Keep the original forms, event listeners and server-rendered fallback.
  function switcher(host, labels, select, initial = 0) {
    const bar = document.createElement('div');
    bar.className = 'view-switch';
    labels.forEach((label, index) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = label;
      button.onclick = () => {
        for (const item of bar.children) item.setAttribute('aria-pressed', String(item === button));
        select(index);
      };
      bar.append(button);
    });
    host.before(bar);
    bar.children[initial].click();
  }

  const search = page.querySelector('[data-map-search]');
  if (search) {
    const groups = page.querySelectorAll('[data-group]');
    let selected = '';
    function filter() {
      const query = search.value.trim().toLowerCase();
      let count = 0;
      for (const row of page.querySelectorAll('[data-link]')) {
        row.hidden = (selected && row.dataset.link !== selected) ||
          !row.textContent.toLowerCase().includes(query);
        if (!row.hidden) count++;
      }
      page.querySelector('[data-count]').textContent = count;
      page.querySelector('[data-no-clients]').hidden = count > 0;
      for (const button of groups) button.setAttribute('aria-pressed', String(button.dataset.group === selected));
    }
    for (const button of groups) button.onclick = () => {
      selected = selected === button.dataset.group ? '' : button.dataset.group;
      filter();
    };
    search.oninput = filter;
    page.querySelector('[data-reset]').onclick = () => {
      selected = search.value = '';
      filter();
    };
  }
  if (page.dataset.section === 'clients') {
    const record = document.getElementById(location.hash.slice(1));
    if (record?.matches('.client-list-row')) record.open = true;
  }
  if (page.dataset.section === 'rules') {
    const panels = [...page.querySelectorAll('.settings-workspace > details.settings-panel')];
    if (panels.length) {
      const host = panels[0].parentElement;
      host.classList.add('tabbed-rules');
      switcher(host, panels.map(p => p.querySelector('summary strong').textContent), i => {
        panels.forEach((panel, j) => {
          panel.hidden = i !== j;
          panel.open = i === j;
        });
      });
      const presets = page.querySelector('.workspace-section');
      if (presets) host.after(presets);
    }
    const query = page.querySelector('[data-rule-search]');
    const filter = page.querySelector('[data-rule-filter]');
    if (query && filter) query.oninput = filter.onchange = () => {
      let count = 0;
      for (const rule of page.querySelectorAll('.managed-record[data-target]')) {
        const label = rule.querySelector('summary').textContent.toLowerCase();
        rule.hidden = (filter.value && filter.value !== rule.dataset.target) ||
          !label.includes(query.value.trim().toLowerCase());
        if (!rule.hidden) count++;
      }
      page.querySelector('[data-rule-empty]').hidden = count > 0;
    };
  }
  const tunnels = page.querySelector('[data-tunnels]');
  if (tunnels) {
    const cards = [...tunnels.querySelectorAll('.interface-card')];
    if (cards.length) {
      tunnels.parentElement.classList.add('tunnel-view');
      switcher(tunnels, cards.map(c => c.querySelector('strong').textContent),
        i => cards.forEach((card, j) => card.hidden = i !== j));
    }
  }
  if (page.dataset.section === 'management') {
    const host = page.querySelector('.maintenance-grid');
    const names = {updates:'Обновления', backup:'Резервные копии', services:'Службы', logs:'Диагностика'};
    const keys = Object.keys(names).filter(k => page.querySelector('[data-maintenance="'+k+'"]'));
    if (!host || !keys.length) return;
    const layout = document.createElement('div');
    layout.className = 'maintenance-layout';
    const panels = document.createElement('div');
    const agent = document.createElement('div');
    host.before(layout);
    layout.append(panels, agent);
    const groups = keys.map(() => {
      const group = document.createElement('div');
      panels.append(group);
      return group;
    });
    for (const card of page.querySelectorAll('[data-maintenance]')) {
      const target = card.dataset.maintenance;
      (target === 'agent' ? agent : groups[keys.indexOf(target)]).append(card);
    }
    const summary = page.querySelectorAll('.maintenance-status')[1];
    if (summary) panels.prepend(summary);
    const journal = page.querySelector('[data-command-journal]');
    if (journal) agent.append(journal.parentElement);
    const key = 'maintenance-view:' + location.pathname;
    let initial = 0;
    try { initial = Math.max(0, keys.indexOf(sessionStorage.getItem(key))); } catch {}
    switcher(layout, keys.map(k => names[k]), i => {
      groups.forEach((group, j) => group.hidden = i !== j);
      try { sessionStorage.setItem(key, keys[i]); } catch {}
    }, initial);
  }
})();
