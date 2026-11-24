// The buyer's catalogue page (/catalogue/<token>): the "colour almanac".
//
// Renders the payload of upande_crm.api.catalogue_public.catalogue_view, which
// is built by api/catalogue_display.build_display from the catalogue and its
// magazine template: theme, wording, section switches, groups (a product
// repeats in each group it has lines in), mixes and frequencies. No framework.
// Every string from the server goes through esc(); the catalogue's terms are
// the one piece of HTML, as before. What the buyer typed lives in `state`, so
// switching currency or opening the form never loses an entry.
//
// Preview mode (data-preview = catalogue name, CRM users only): the template
// editor's iframe. It reads crm_catalogue_preview, re-renders on a
// {type: 'catalogue-preview', template} postMessage from this origin, records
// nothing and cannot submit.
(function () {
  const app = document.getElementById('cat-app');
  const token = app.dataset.token;
  const csrf = app.dataset.csrf;
  const previewName = app.dataset.preview || '';
  const M = '/api/method/upande_crm.api.';
  const state = { data: null, currency: null, picks: {}, view: 'list', error: '', form: null, mixed: {} };

  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => (
    { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const safeUrl = (u) => (/^(https?:\/\/|\/)/i.test(String(u || '')) ? String(u) : '');
  const num = (v, d) => (v == null || v === '' ? '' : Number(v).toLocaleString(undefined, { maximumFractionDigits: d }));
  const money = (v, digits = 2) => (v == null ? null : Number(v).toLocaleString(undefined, {
    style: 'currency', currency: state.currency, minimumFractionDigits: Math.min(2, digits), maximumFractionDigits: digits }));
  const day = (iso) => {
    if (!iso) return '';
    const [y, m, d] = iso.split('-').map(Number); // local date: no UTC shift
    return new Date(y, m - 1, d).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' });
  };

  function call(method, args) {
    const headers = { Accept: 'application/json', 'Content-Type': 'application/json' };
    if (csrf) headers['X-Frappe-CSRF-Token'] = csrf;
    return fetch(M + method, { method: 'POST', headers, body: JSON.stringify(args) }).then(async (r) => {
      const body = await r.json().catch(() => ({}));
      if (!r.ok) {
        let msg = 'Something went wrong. Please try again.';
        try { msg = JSON.parse(JSON.parse(body._server_messages)[0]).message || msg; } catch (e) { /* default */ }
        if (r.status === 429) msg = 'Too many attempts from here. Please try again in a while.';
        throw new Error(msg);
      }
      return body.message;
    });
  }

  // ---- the estimate: a port of catalogue_display.estimate (keep in step)
  function estimate(lines, picks, currency, tierQty, frequencies) {
    const byLine = {};
    lines.forEach((l) => { byLine[l.line] = l; });
    const totals = {};
    picks.forEach((p) => {
      const line = byLine[p.line];
      const qty = Number(p.qty) || 0;
      if (!line || qty <= 0 || !line.pack_qty) return;
      const pr = (line.prices || {})[currency] || {};
      const rate = tierQty && qty > tierQty && pr.tier != null ? pr.tier : pr.price;
      if (rate == null) return;
      totals[p.frequency] = (totals[p.frequency] || 0) + qty * Number(line.pack_qty) * Number(rate);
    });
    return frequencies.map((f) => ({ frequency: f.label, period_text: f.period_text || 'once',
      amount: Math.round((totals[f.label] || 0) * 100) / 100 })).filter((e) => e.amount);
  }

  // ---- lookups
  function index() {
    const idx = {};
    state.data.groups.forEach((g) => g.products.forEach((p) => p.lines.forEach((l) => {
      idx[l.line] = { group: g, product: p, line: l };
    })));
    return idx;
  }
  const allLines = () => Object.values(index()).map((x) => x.line);
  const defaultFreq = () => (state.data.frequencies[0] || { label: 'One-off' }).label;
  const picked = () => Object.entries(state.picks).filter(([, p]) => Number(p.qty) > 0);
  const t = () => state.data.text;
  // The template's page text (every fixed phrase), with {placeholders} filled.
  const P = (key, vars = {}) => {
    let v = ((state.data && state.data.text.page) || {})[key] || '';
    Object.entries(vars).forEach(([k, val]) => { v = v.split(`{${k}}`).join(val); });
    return v;
  };
  const plural = (n, one, many) => `${n} ${P(n === 1 ? one : many)}`;

  // ---- theme
  let fontsLinked = '';
  function applyTheme(root) {
    const th = state.data.theme;
    ['brand', 'brand_ink', 'paper', 'ink', 'accent', 'accent_ink'].forEach((k) => {
      if (/^#[0-9a-f]{6}$/i.test(th[k] || '')) root.style.setProperty('--' + k.replace('_', '-'), th[k]);
    });
    const f = th.fonts || {};
    root.style.setProperty('--font-head', `'${f.head}', system-ui, sans-serif`);
    root.style.setProperty('--font-text', `'${f.text}', system-ui, sans-serif`);
    root.style.setProperty('--font-note', `'${f.note}', Georgia, serif`);
    document.body.style.background = th.paper;
    const lay = state.data.layout || {};
    root.className = ['alm', `card-${(lay.card_style || 'Photo left').toLowerCase().replace(/\s+/g, '-')}`,
      `density-${(lay.density || 'Airy').toLowerCase()}`, `heads-${(lay.heading_size || 'Medium').toLowerCase()}`].join(' ');
    // Uploaded fonts (validated server-side as /files/ fonts) replace the pair per role.
    const own = ['head', 'text', 'note'].filter((r) => /^\/files\/[^"'()\s]+$/.test(f[`${r}_url`] || ''));
    let faces = document.getElementById('cat-own-fonts');
    if (!faces) { faces = document.createElement('style'); faces.id = 'cat-own-fonts'; document.head.appendChild(faces); }
    faces.textContent = own.map((r) => `@font-face { font-family: 'CatOwn-${r}'; src: url("${f[`${r}_url`]}"); font-display: swap; }`).join('\n');
    own.forEach((r) => root.style.setProperty(`--font-${r}`, `'CatOwn-${r}', ${r === 'note' ? 'Georgia, serif' : 'system-ui, sans-serif'}`));
    if (f.css && fontsLinked !== f.css && safeUrl(f.css)) {
      const old = document.getElementById('cat-fonts');
      if (old) old.remove();
      const link = document.createElement('link');
      link.id = 'cat-fonts'; link.rel = 'stylesheet'; link.href = f.css;
      document.head.appendChild(link);
      fontsLinked = f.css;
    }
  }

  // ---- pieces
  function coverHtml() {
    const d = state.data, th = d.theme, x = t();
    const logo = safeUrl(th.logo) ? `<img class="logo" src="${esc(th.logo)}" alt="${esc(d.company)}">`
      : `<div class="wordmark">${esc(d.company)}</div>`;
    const curs = d.currencies.join(' or ');
    const valid = d.valid_to ? ` · ${esc(d.valid_from ? P('valid_range', { from: day(d.valid_from), to: day(d.valid_to) })
      : P('valid_until', { to: day(d.valid_to) }))}` : '';
    let art = '';
    if (th.cover_mode === 'Image' && safeUrl(th.cover_image)) {
      art = `<div class="cover-img"><img src="${esc(th.cover_image)}" alt=""></div>`;
    } else {
      const imgs = [];
      d.groups.forEach((g) => g.products.forEach((p) => { if (safeUrl(p.image) && !imgs.includes(p.image)) imgs.push(p.image); }));
      d.groups.forEach((g) => { if (safeUrl(g.image) && !imgs.includes(g.image)) imgs.push(g.image); });
      // A collage needs pictures or colours; with neither, the headline takes
      // the whole cover rather than sitting next to three empty tiles.
      const swatches = d.groups.map((g) => g.swatch).filter(Boolean);
      if (imgs.length || swatches.length) {
        const tiles = [0, 1, 2].map((i) => (imgs[i]
          ? `<div><img src="${esc(imgs[i])}" alt=""></div>`
          : `<div style="background:${esc(swatches[i] || '')}"></div>`)).join('');
        art = `<div class="collage" aria-hidden="true">${tiles}</div>`;
      }
    }
    return `
      <header class="cover${art ? '' : ' solo'}"><div class="wrap">
        <div class="left">
          ${logo}
          ${x.issue ? `<div class="issue">${esc(x.issue)}</div>` : ''}
          <h1>${esc(x.headline || d.title)}</h1>
          ${x.dek ? `<p class="dek">${esc(x.dek)}</p>` : ''}
          <div class="valid">${esc(d.title)} · ${esc(P('prices_in', { currencies: curs }))}${valid}</div>
        </div>
        ${art}
      </div></header>`;
  }

  function mastheadHtml() {
    const d = state.data;
    return `<div class="wrap masthead"><div class="wordmark">${esc(d.company)}</div><h1>${esc(t().headline || d.title)}</h1></div>`;
  }

  function letterHtml() {
    const d = state.data, x = t();
    if (!d.terms) return '';
    return `<section class="wrap letter"><h2>${esc(x.letter_heading)}</h2>
      <div><div class="body">${d.terms}</div>${x.letter_signoff ? `<div class="sig">${esc(x.letter_signoff)}</div>` : ''}</div></section>`;
  }

  function tint(i) {
    const pct = [100, 78, 60, 46, 34, 24][i % 6];
    return `color-mix(in srgb, var(--brand) ${pct}%, var(--paper))`;
  }

  function indexHtml() {
    const d = state.data;
    const tabs = d.sections.tabs && d.groups.length > 1 ? d.groups.map((g, i) => {
      const bg = g.swatch || tint(i);
      const ink = g.swatch_ink || (i < 3 ? 'var(--brand-ink)' : 'var(--ink)');
      const n = g.products.length;
      return `<button type="button" class="tab" data-jump="${i}" style="background:${esc(bg)};color:${esc(ink)}">
        ${esc(g.label)} <small>${esc(plural(n, 'item_one', 'item_many'))}</small></button>`;
    }).join('') : '';
    const cur = d.currencies.length > 1 ? `<span class="cur" role="group" aria-label="Currency">${
      d.currencies.map((c) => `<button type="button" data-cur="${esc(c)}" aria-pressed="${c === state.currency}">${esc(c)}</button>`).join('')}</span>` : '';
    if (!tabs && !cur) return '';
    return `<nav class="index" aria-label="Sections"><div class="wrap"><div class="tabs">${tabs}</div>${cur}</div></nav>`;
  }

  function mixesHtml() {
    const d = state.data;
    if (!d.sections.mixes || !d.mixes.length || !d.open) return '';
    const cards = d.mixes.map((m, i) => {
      const boxes = m.items.reduce((s, it) => s + Number(it.boxes || 0), 0);
      return `<div class="mix">
        <div class="stripes">${m.colours.map((c) => `<i style="background:${esc(c)}"></i>`).join('')}</div>
        <b>${esc(m.title)}</b><div class="m">${esc(m.summary)} — ${num(boxes)} ${esc(boxes === 1 ? t().pack : t().packs)}</div>
        <button type="button" data-mix="${i}" class="${state.mixed[i] ? 'done' : ''}">${esc(P(state.mixed[i] ? 'mix_added' : 'mix_add'))}</button></div>`;
    }).join('');
    return `<section class="wrap mixes"><h2>${esc(P('mixes_heading'))}</h2><div class="mixrow">${cards}</div></section>`;
  }

  function priceCell(l) {
    const p = (l.prices || {})[state.currency] || {};
    if (p.price == null) return '<span class="none">—</span>';
    let h = `<b>${esc(money(p.price))}</b>`;
    if (p.tier != null && state.data.tier_qty) h += ` <span class="tier">${esc(money(p.tier))} ${esc(t().tier.toLowerCase())}</span>`;
    return h;
  }

  // The card's table columns, in the offer sheet's order (user's decision,
  // 2026-11-24): Box · Colour · Length · specs · Bunch · Packrate · Price ·
  // Weight · Box size · Vol. weight. Crop name and VBN head the card. A column
  // shows only when one of the card's lines has a value for it.
  function columns(lines) {
    const d = state.data, x = t();
    const has = (f) => lines.some((l) => l[f] != null && l[f] !== '');
    const packShown = lines.some((l) => l.pack_qty && !(Number(l.pack_qty) === 1 && x.unit === x.pack));
    const cols = [];
    if (has('box_type')) cols.push({ head: P('box_heading'), cls: 'xs', cell: (l) => esc(l.box_type || '') });
    if (has('color')) cols.push({ head: P('colour_heading'), cls: 'xs', cell: (l) => esc(l.color || '') });
    cols.push({ head: x.grade, cls: 'g', cell: (l) => esc(l.grade || '') });
    d.specs.filter((s) => s.display === 'Column').forEach((s) => {
      if (lines.some((l) => l.specs && l.specs[s.key] != null)) {
        cols.push({ head: s.label, cls: 'xs', cell: (l) => (l.specs && l.specs[s.key] != null ? esc(l.specs[s.key]) : '') });
      }
    });
    if (x.bunch && has('bunch')) cols.push({ head: x.bunch, cls: 'xs', cell: (l) => esc(l.bunch || '') });
    if (packShown) cols.push({ head: P('packrate_heading'), cls: 'xs', cell: (l) => (l.pack_qty ? num(l.pack_qty) : '') });
    cols.push({ head: x.price, cls: 'pr', price: true, cell: (l) => priceCell(l) });
    if (has('weight')) {
      cols.push({ head: P('weight_heading'), cls: 'xs', cell: (l) => (l.weight ? `${num(l.weight, 2)} ${esc(x.weight)}${
        l.chargeable ? ` <small class="chg" title="${esc(num(l.weight_actual || 0, 2))} ${esc(x.weight)} actual">${esc(P('chargeable'))}</small>` : ''}` : '') });
    }
    if (has('box_size')) cols.push({ head: P('box_size_heading'), cls: 'xs', cell: (l) => esc(l.box_size || '') });
    if (has('vol_weight')) cols.push({ head: P('vol_weight_heading'), cls: 'xs', cell: (l) => (l.vol_weight ? `${num(l.vol_weight, 2)} ${esc(x.weight)}` : '') });
    return cols;
  }

  function rowHtml(l, open, cols) {
    const d = state.data, x = t();
    const pick = state.picks[l.line] || { qty: '', frequency: defaultFreq() };
    const cells = cols.map((c) => {
      const v = c.cell(l);
      if (c.price) return `<td class="pr">${v}</td>`;
      const label = c.cls === 'g' ? '' : `<span class="m-only">${esc(c.head)}: </span>`;
      return `<td class="${c.cls}" data-label="${esc(c.head)}">${v ? label + v : '<span class="none">—</span>'}</td>`;
    }).join('');
    const freq = d.frequencies.length > 1 ? `<select data-line="${esc(l.line)}" data-k="frequency" aria-label="How often">${
      d.frequencies.map((f) => `<option ${f.label === pick.frequency ? 'selected' : ''}>${esc(f.label)}</option>`).join('')}</select>` : '';
    const q = open ? `<td class="q"><input type="number" min="0" step="1" inputmode="numeric" placeholder="0"
        aria-label="${esc(x.qty)}" data-line="${esc(l.line)}" data-k="qty" value="${esc(pick.qty)}">${freq}</td>` : '';
    return `<tr class="${Number(pick.qty) > 0 ? 'picked' : ''}">${cells}${q}</tr>`;
  }

  function productHtml(g, p) {
    const d = state.data, x = t();
    // No photo yet: a tile in the group's colour with the variety's initial,
    // set large in the headline face — reads as a design choice, not a hole.
    const initial = (p.item_name.replace(/^[^A-Za-z]+/, '')[0] || '•').toUpperCase();
    const photo = safeUrl(p.image) ? `<img src="${esc(p.image)}" alt="" loading="lazy">`
      : `<div class="ph" style="background:${esc(g.swatch || '')};color:${esc(g.swatch_ink || '')}"><span>${esc(initial)}</span></div>`;
    const code = (p.lines.find((l) => l.vbn) || {}).vbn;
    const sw = g.swatch ? `<div class="sw" style="background:${esc(g.swatch)};color:${esc(g.swatch_ink || 'inherit')}">
      <span>${esc(g.label)}</span>${code ? `<span>${esc(code)}</span>` : ''}</div>` : '';
    const more = (p.lines.find((l) => safeUrl(l.info_url) && /^https?:/i.test(l.info_url)) || {}).info_url;
    const cols = columns(p.lines);
    const head = `<thead><tr>${cols.map((c) => `<th${c.price ? ' style="text-align:right"' : ''}>${esc(c.head)}</th>`).join('')}
      ${d.open ? `<th style="text-align:right">${esc(x.qty)}</th>` : ''}</tr></thead>`;
    return `<article class="var${sw ? '' : ' nosw'}">
      <div class="photo">${photo}</div>${sw}
      <div class="body">
        <h3>${esc(p.item_name)}</h3>
        ${p.subtitle.length ? `<div class="sub">${p.subtitle.map((s) => `${esc(s.label)}: ${esc(s.value)}`).join(' · ')}</div>` : ''}
        ${p.badges.length ? `<div class="badges">${p.badges.map((b) => `<span class="badge" style="background:${esc(b.background)};color:${esc(b.ink)}">${esc(b.label)}</span>`).join('')}</div>` : ''}
        ${p.note ? `<p class="note">${esc(p.note)}</p>` : ''}
        <table class="specs">${head}<tbody>${p.lines.map((l) => rowHtml(l, d.open, cols)).join('')}</tbody></table>
        ${more ? `<a class="more" href="${esc(more)}" target="_blank" rel="noopener">${esc(P('more_about', { name: p.item_name }))}</a>` : ''}
      </div></article>`;
  }

  function groupsHtml() {
    const d = state.data;
    if (!d.groups.length) return `<p class="wrap cat-notice">${esc(P('empty'))}</p>`;
    return d.groups.map((g, i) => {
      const lines = g.products.reduce((s, p) => s + p.lines.length, 0);
      // A group photo sits behind the heading, washed from the left in the
      // group's swatch so the name stays readable on any picture.
      const pic = safeUrl(g.image) ? ` photo" style="--sw:${esc(g.swatch || 'var(--brand)')};--swink:${esc(g.swatch_ink || 'var(--brand-ink)')}`
        : '';
      const img = pic ? `<img src="${esc(g.image)}" alt="" loading="lazy">` : '';
      return `<section class="wrap">
        <div class="band${pic}" id="grp-${i}">${img}<h2>${esc(g.label)}</h2>
          <span>${esc(plural(g.products.length, 'item_one', 'item_many'))} · ${esc(plural(lines, 'line_one', 'line_many'))}</span></div>
        ${g.products.map((p) => productHtml(g, p)).join('')}</section>`;
    }).join('');
  }

  function barSummary() {
    const d = state.data, x = t();
    const n = picked().length;
    if (!n) return `<span>${esc(P('bar_empty'))}</span>`;
    const boxes = picked().reduce((s, [, p]) => s + Number(p.qty), 0);
    let h = `<b>${n}</b> ${esc(P(n === 1 ? 'line_one' : 'line_many'))} · <b>${num(boxes)}</b> ${esc(boxes === 1 ? x.pack : x.packs)}`;
    if (d.sections.estimate) {
      const est = estimate(allLines(), picked().map(([line, p]) => ({ line, qty: p.qty, frequency: p.frequency || defaultFreq() })),
        state.currency, d.tier_qty, d.frequencies);
      if (est.length) h += `<br><span>${esc(P('estimate_prefix'))} ${est.map((e) => `${esc(money(e.amount, 0))} ${esc(e.period_text)}`).join(' + ')}</span>`;
    }
    return h;
  }

  function listHtml() {
    const d = state.data;
    const bar = d.open ? `<div class="bar"><div class="wrap"><div class="sum">${barSummary()}</div>
      <button class="btn" data-act="form" ${picked().length ? '' : 'disabled'}>${esc(t().cta)}</button></div></div>` : '';
    return `${d.sections.cover ? coverHtml() : mastheadHtml()}
      ${d.open ? '' : `<div class="wrap"><div class="closed">${esc(t().closed)}</div></div>`}
      ${(d.layout.order || ['letter', 'mixes', 'products']).map((b) => (b === 'letter' ? (d.sections.letter ? letterHtml() : '')
        : b === 'mixes' ? mixesHtml() : indexHtml() + groupsHtml())).join('')}${bar}`;
  }

  function formHtml() {
    const d = state.data, x = t();
    const f = state.form || d.prefill || {};
    const idx = index();
    const items = picked().map(([id, pk]) => {
      const { product, line } = idx[id];
      return `<li>${esc(product.item_name)} · ${esc(line.grade || '')} ${esc(line.box_type || '')} — <b>${num(pk.qty)}</b> ${esc(x.packs)} ${esc(pk.frequency || defaultFreq())}</li>`;
    }).join('');
    const field = (k, label, type, wide, req) => `<label class="${wide ? 'wide' : ''}">${label}${req ? ' *' : ''}
      ${type === 'textarea' ? `<textarea data-f="${k}">${esc(f[k] || '')}</textarea>`
        : `<input data-f="${k}" type="${type}" value="${esc(f[k] || '')}" ${req ? 'required' : ''}>`}</label>`;
    return `${mastheadHtml()}
      <div class="wrap"><form class="form" novalidate>
        <h2>${esc(P(d.personal ? 'form_title_personal' : 'form_title'))}</h2>
        <p class="hint">${esc(P('form_hint'))}</p>
        <ul>${items}</ul>
        <div class="fields">
          ${field('name', esc(P('field_name')), 'text', false, true)}${field('company', esc(P('field_company')), 'text')}
          ${field('email', esc(P('field_email')), 'email', false, !d.personal)}${field('phone', esc(P('field_phone')), 'tel')}
          ${field('country', esc(P('field_country')), 'text')}${field('message', esc(P('field_message')), 'textarea', true)}
        </div>
        <div class="hp" aria-hidden="true"><label>Website<input data-f="website" tabindex="-1" autocomplete="off"></label></div>
        ${state.error ? `<div class="err" role="alert">${esc(state.error)}</div>` : ''}
        <div class="actions">
          <button class="btn" type="submit" ${state.sending || d.preview ? 'disabled' : ''}>${d.preview ? 'Preview — sending is off' : state.sending ? esc(P('sending')) : esc(x.cta)}</button>
          <button class="btn ghost" type="button" data-act="back">${esc(P('back'))}</button>
        </div></form></div>`;
  }

  function render() {
    const d = state.data;
    let root = app.querySelector('.alm');
    if (!root) { app.innerHTML = '<div class="alm"></div>'; root = app.querySelector('.alm'); }
    applyTheme(root);
    if (state.view === 'thanks') {
      root.innerHTML = `<div class="thanks"><h1>${esc(P('thanks_heading'))}</h1><p>${esc(t().thank_you)}</p>
        <button class="btn ghost" data-act="again">${esc(P('back'))}</button></div>`;
    } else {
      root.innerHTML = state.view === 'form' ? formHtml() : listHtml();
    }
    if (d.preview && !document.querySelector('.preview-flag')) {
      document.body.insertAdjacentHTML('beforeend', '<div class="preview-flag">Preview</div>');
    }
  }

  function readForm() {
    const f = {};
    app.querySelectorAll('[data-f]').forEach((el) => { f[el.dataset.f] = el.value; });
    state.form = f;
    return f;
  }

  function refreshBar() {
    const sum = app.querySelector('.bar .sum');
    if (sum) sum.innerHTML = barSummary();
    const btn = app.querySelector('[data-act="form"]');
    if (btn) btn.disabled = !picked().length;
  }

  app.addEventListener('input', (e) => {
    const el = e.target;
    if (!el.dataset.line) return;
    const p = state.picks[el.dataset.line] || (state.picks[el.dataset.line] = { qty: '', frequency: defaultFreq() });
    p[el.dataset.k] = el.value;
    el.closest('tr').classList.toggle('picked', Number(p.qty) > 0);
    refreshBar();
  });

  app.addEventListener('click', (e) => {
    const el = e.target.closest('[data-cur],[data-act],[data-jump],[data-mix]');
    if (!el) return;
    if (el.dataset.cur) { state.currency = el.dataset.cur; render(); return; }
    if (el.dataset.jump != null) {
      const target = document.getElementById(`grp-${el.dataset.jump}`);
      app.querySelectorAll('.tab').forEach((b) => b.setAttribute('aria-current', b === el ? 'true' : 'false'));
      if (target) target.scrollIntoView({ block: 'start' });
      return;
    }
    if (el.dataset.mix != null) {
      const mix = state.data.mixes[Number(el.dataset.mix)];
      mix.items.forEach((it) => {
        const p = state.picks[it.line] || (state.picks[it.line] = { qty: '', frequency: defaultFreq() });
        p.qty = String((Number(p.qty) || 0) + Number(it.boxes || 0));
      });
      state.mixed[el.dataset.mix] = true;
      const y = window.scrollY;
      render();
      window.scrollTo(0, y);
      return;
    }
    const act = el.dataset.act;
    if (act === 'form') { state.view = 'form'; state.error = ''; render(); window.scrollTo(0, 0); }
    if (act === 'back') { readForm(); state.view = 'list'; render(); }
    if (act === 'again') { state.view = 'list'; state.picks = {}; state.mixed = {}; render(); }
  });

  app.addEventListener('submit', (e) => {
    e.preventDefault();
    if (state.data.preview) return;
    const f = readForm();
    if (!f.name || !f.name.trim()) { state.error = P('error_name'); render(); return; }
    if (!state.data.personal && !(f.email || '').includes('@')) { state.error = P('error_email'); render(); return; }
    state.sending = true; state.error = ''; render();
    const idx = index();
    // item/grade/box ride along so a submission still lands if the catalogue
    // was re-saved while this page was open.
    const lines = picked().map(([line, p]) => ({
      line, qty: Number(p.qty), frequency: p.frequency || defaultFreq(),
      item: idx[line].product.item, grade: idx[line].line.grade, box_type: idx[line].line.box_type }));
    call('catalogue_public.catalogue_submit', {
      token, currency: state.currency, website: f.website || '',
      contact: JSON.stringify({ name: f.name, company: f.company, email: f.email, phone: f.phone,
        country: f.country, message: f.message }),
      lines: JSON.stringify(lines),
    }).then(() => {
      state.sending = false; state.view = 'thanks'; render(); window.scrollTo(0, 0);
    }).catch((err) => { state.sending = false; state.error = err.message; render(); });
  });

  function take(d) {
    state.data = d;
    if (!state.currency || !d.currencies.includes(state.currency)) state.currency = d.currencies[0];
    const allowed = d.frequencies.map((f) => f.label);
    Object.values(state.picks).forEach((p) => { if (!allowed.includes(p.frequency)) p.frequency = allowed[0]; });
    render();
  }

  function unavailable(text) {
    // Without a payload (a bad link) there is no template, so the default heading.
    const title = (state.data && P('unavailable_title')) || "This offer isn't available";
    app.innerHTML = `<div class="cat-notice"><h1>${esc(title)}</h1><p>${esc(text)}</p></div>`;
  }

  if (previewName) {
    call('catalogues.crm_catalogue_preview', { name: previewName }).then(take)
      .catch((e) => unavailable(e.message));
    window.addEventListener('message', (e) => {
      if (e.origin !== window.location.origin || !e.data || e.data.type !== 'catalogue-preview') return;
      call('catalogues.crm_catalogue_preview', { name: previewName, template: JSON.stringify(e.data.template) })
        .then(take).catch(() => { /* an invalid draft keeps the last good render */ });
    });
    return;
  }

  // POST, not GET: the view records the open, and Frappe does not commit
  // writes made during a GET request.
  call('catalogue_public.catalogue_view', { token }).then((d) => {
    if (!d.groups.length && !d.open) { state.data = d; unavailable(P('unavailable_withdrawn')); return; }
    take(d);
  }).catch((e) => {
    if (window.console) console.error(e); // a render fault, not only a bad link
    unavailable('The link may be mistyped, or the offer withdrawn.');
  });
})();
