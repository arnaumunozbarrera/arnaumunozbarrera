// GitHub contributions heatmap in the site palette. Data: github-contributions-api.jogruber.de (public, CORS).
(() => {
  const box = document.getElementById('heatmap');
  if (!box) return;
  const user = box.dataset.user;
  const set = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = v; };
  const CELL = 11, GAP = 3, STEP = CELL + GAP, LEFT = 30, TOP = 18;
  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

  fetch(`https://github-contributions-api.jogruber.de/v4/${user}?y=last`)
    .then(r => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(({ total, contributions: days }) => {
      // Stats
      let longest = 0, run = 0, best = 0;
      for (const d of days) { run = d.count ? run + 1 : 0; longest = Math.max(longest, run); best = Math.max(best, d.count); }
      let current = 0, i = days.length - 1;
      if (i >= 0 && !days[i].count) i--; // today may still be empty
      for (; i >= 0 && days[i].count; i--) current++;
      set('hTotal', (total.lastYear ?? days.reduce((s, d) => s + d.count, 0)).toLocaleString('en-US'));
      set('hLongest', `${longest}d`);
      set('hCurrent', `${current}d`);
      set('hBest', best);

      // Grid: one column per week, Sunday on top
      const first = new Date(days[0].date + 'T00:00:00');
      const offset = first.getDay();
      const weeks = Math.ceil((days.length + offset) / 7);
      const W = LEFT + weeks * STEP - GAP, H = TOP + 7 * STEP - GAP;
      let cells = '', labels = '', lastMonth = -1;
      days.forEach((d, k) => {
        const idx = k + offset, w = Math.floor(idx / 7), dow = idx % 7;
        const date = new Date(d.date + 'T00:00:00');
        if (dow === 0 || k === 0) {
          const m = date.getMonth();
          if (m !== lastMonth && date.getDate() <= 7 && w < weeks - 1) {
            labels += `<text x="${LEFT + w * STEP}" y="10">${MONTHS[m]}</text>`;
            lastMonth = m;
          }
        }
        const tip = `${d.count} contribution${d.count === 1 ? '' : 's'} · ${d.date}`;
        cells += `<rect class="l${d.level}" x="${LEFT + w * STEP}" y="${TOP + dow * STEP}" width="${CELL}" height="${CELL}" rx="2.5"><title>${tip}</title></rect>`;
      });
      const dayLabels = [[1, 'Mon'], [3, 'Wed'], [5, 'Fri']]
        .map(([r, t]) => `<text x="0" y="${TOP + r * STEP + CELL - 2}">${t}</text>`).join('');
      box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="GitHub contributions over the last year">${labels}${dayLabels}${cells}</svg>`;
      box.dataset.ready = '1';
    })
    .catch(() => {
      box.innerHTML = `<img src="https://ghchart.rshah.org/ff5b4a/${user}" alt="GitHub contributions" />`;
      box.dataset.ready = '1';
    });
})();
