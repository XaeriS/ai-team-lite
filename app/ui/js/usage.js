/* AI Team Lite - usage.
   The usage meter and the Usage window (cost, periods, agents, phases, time, plan room).
   Classic scripts loaded in order by index.html; they share globals (TOKEN, $, S, cur, view...). */
/* ------------------------------------------------------------------ usage */
const pctBar = v => `<div class="bar"><i class="${v >= 90 ? 'max' : v >= 75 ? 'hi' : ''}" style="width:${Math.min(100, v || 0)}%"></i></div>`;
const resetTxt = r => r ? 'resets ' + new Date(r * 1000).toLocaleString([], {weekday: 'short', hour: '2-digit', minute: '2-digit'}) : '';
const hm = t => new Date(t * 1000).toLocaleTimeString([], {hour: 'numeric', minute: '2-digit'});
const pctTxt = v => v && v.percent != null ? `${Math.round(v.percent)}%` : v && v.status === 'rejected' ? 'limit reached' : 'OK';
const cacheTxt = v => v == null ? '-' : Number(v).toLocaleString('en-US');
const shareTxt = v => v == null ? '-' : Math.round(v * 100) + '%';
const usd = v => v == null ? '–' : v < 0.01 && v > 0 ? '<$0.01' : '$' + Number(v).toFixed(2);
function renderCost(p) {
  const c = $('cost'), est = p && p.estimate; renderMemHead();
  if (S?.auth_mode === 'subscription') {
    const pu = S.plan_usage || {}, five = pu.five_hour, week = pu.seven_day;
    const plan = five || week ? [five && `Session ${pctTxt(five)}`, week && `Week ${pctTxt(week)}`].filter(Boolean).join(' · ') : 'Using your Claude subscription';
    c.textContent = plan;
    c.title = 'Covered by your subscription: nothing is billed. Click the usage meter (bottom left) for details.';
  } else {
    c.textContent = p && (p.cost_usd || (est && est.so_far)) ? `API cost for this project: ${usd(p.cost_usd || est.so_far)}` : '';
    c.title = 'Billed to your Anthropic API account (helper brains by their providers)';
  }
}
function renderMeter() {
  const m = $('usageMeter'); if (!S || !S.has_api_key) { m.hidden = true; return; }
  m.hidden = false;
  if (S.auth_mode === 'subscription') {
    const pu = S.plan_usage || {};
    const rows = ['five_hour', 'seven_day'].map(k => { const v = pu[k] || {status: 'allowed', percent: null};
      const when = v.percent == null ? '' : resetOf(v) ? ` <span style="opacity:.7">· ${esc(resetOf(v))}</span>` : v.percent_at ? ` <span style="opacity:.7">· reported ${hm(v.percent_at)}</span>` : '';
      return `${k === 'five_hour' ? 'Session (5 h)' : 'Week'} ${planPct(v)}${when}${pctBar(v.percent)}`; });
    m.innerHTML = rows.join('');
  } else m.innerHTML = `API cost today: <b>$${Number(S.cost_today || 0).toFixed(2)}</b>`;
  m.innerHTML += `<div class="row" style="margin-top:3px;gap:4px"><span style="opacity:.7;flex:1">Refreshed ${hm(USE_AT / 1000)}</span><button type="button" class="ghost" id="meterRefresh" title="Refresh now" style="padding:0 6px;font-size:12px">↻</button></div>`;
  $('meterRefresh').onclick = e => { e.stopPropagation(); refreshUsage(true); };
}
async function refreshUsage(manual) {
  // Every 2 minutes (and on ↻): ask Claude for the real plan figures (no tokens), then re-read counts and costs.
  if (S && S.auth_mode === 'subscription') { try { await api('/api/usage/refresh', {manual: !!manual}); } catch (e) {} }
  try { await loadState(); } catch (e) {}
  if ($('useDlg').open) { try { await openUsage(); } catch (e) {} }
  if (manual) alertBox('Usage refreshed.', true);
}
setInterval(() => refreshUsage(false), 120000);
let USE = null;
/* ------------------------------------------------------------------ usage in plain words (L6, L9, L13, L14, L15) */
const fmtTok = n => { n = n || 0; return n >= 1e6 ? (n / 1e6).toFixed(n >= 1e7 ? 0 : 1) + ' M' : n >= 1e3 ? (n / 1e3).toFixed(n >= 1e4 ? 0 : 1) + ' k' : String(n); };
let UQ = {scope: null, tab: 'overview', unit: 'all', open: {}};
const isSub = () => (USE?.mode || S?.auth_mode) === 'subscription';
const priceAge = () => { const d = USE?.prices_checked ? Math.floor((Date.now() - new Date(USE.prices_checked + 'T00:00:00')) / 864e5) : null; return {date: USE?.prices_checked, days: d, old: d !== null && d > 60}; };
// L45: say when the prices were last checked, and warn when that is long ago
const priceNote = () => { const a = priceAge(); return !a.date ? '' : a.old ? ` <span class="pricewarn">Prices last checked on ${a.date} (${a.days} days ago): the figures may be out of date; a newer version of AI Team Lite brings current prices.</span>` : ` Prices checked on ${a.date}.`; };
const costNote = () => (isSub() ? 'At Anthropic\'s API prices. Not billed: your Claude subscription covers it.' : 'At Anthropic\'s list prices; your Anthropic invoice has the exact figure.') + priceNote();
function barsSvg(vals, labels, w, h, opts = {}) {
  const max = Math.max(1, ...vals), n = vals.length, gap = 2, bw = Math.min(48, Math.max(1, (w - gap * (n - 1)) / n));
  const bars = vals.map((v, i) => { const bh = v ? Math.max(2, (h - 14) * v / max) : 0, x = i * (bw + gap);
    return `<rect x="${x.toFixed(1)}" y="${(h - 14 - bh).toFixed(1)}" width="${bw.toFixed(1)}" height="${bh.toFixed(1)}" rx="${Math.min(3, bw / 2)}" fill="var(--accent)"/>
      <rect x="${x.toFixed(1)}" y="0" width="${(bw + gap).toFixed(1)}" height="${h - 14}" fill="transparent" data-tip="${esc(labels[i])}: ${fmtTok(v)} tokens"/>`; }).join('');
  const base = `<line x1="0" x2="${w}" y1="${h - 14}" y2="${h - 14}" stroke="var(--line)"/>`;
  const ticks = (opts.ticks || []).map(([i, t], k, all) => `<span style="white-space:nowrap;position:absolute;left:${(100 * (i + 0.5) / n).toFixed(1)}%;transform:translateX(${k === 0 ? '-10%' : k === all.length - 1 ? '-90%' : '-50%'})">${esc(t)}</span>`).join('');
  return `<div class="chartbox"><svg viewBox="0 0 ${w} ${h - 14}" width="100%" height="${h - 14}" preserveAspectRatio="none" role="img" aria-label="${esc(opts.label || '')}">${base}${bars}</svg><div class="hint" style="position:relative;height:16px;font-size:11px">${ticks}</div></div>`;
}
function wireTips(root) {
  root.querySelectorAll('.chartbox').forEach(box => {
    let tip = null;
    box.querySelectorAll('[data-tip]').forEach(r => {
      r.addEventListener('mouseenter', () => { tip = tip || box.appendChild(el('<div class="tip"></div>')); tip.textContent = r.dataset.tip; tip.hidden = false; });
      r.addEventListener('mousemove', e => { const b = box.getBoundingClientRect(); tip.style.left = (e.clientX - b.left) + 'px'; tip.style.top = (e.clientY - b.top) + 'px'; });
      r.addEventListener('mouseleave', () => { if (tip) tip.hidden = true; });
    });
  });
}
/* Plan limits: your Claude plan, the 5-hour limit and the weekly limit (from the "plan" of GET /api/usage). */
function planHtml(plan) {
  const sub = isSub();
  const head = `<div class="gauge" data-plan="plan"><b>Your Claude plan</b><span>${sub ? 'Claude subscription' : 'Anthropic API (pay as you go)'}</span><span></span></div>`;
  if (!sub) return `<div class="usec"><h4>Plan limits</h4>${head}<div class="hint">Billed by use: there are no plan limits to watch.</div></div>`;
  const rows = [['five_hour', '5-hour limit'], ['seven_day', 'Weekly limit']].map(([k, label]) => {
    const v = (plan || {})[k] || {}, pct = v.percent;
    const when = v.reset_text ? 'resets ' + v.reset_text : v.resets_at ? resetTxt(v.resets_at) : '';
    const src = pct == null ? 'not reported yet' : v.source === 'claude_usage' ? `read from Claude at ${hm(v.percent_at)}` : `last reported ${v.percent_at ? hm(v.percent_at) : ''} (may be out of date)`;
    return `<div class="gauge" data-plan="${k}"><b>${label}</b><div>${pctBar(pct)}</div><span>${pct == null ? '–' : `${Math.round(pct)}% used · <b>${Math.round(Math.max(0, 100 - pct))}% left</b>`}</span></div>
      <div class="hint" style="margin:-4px 0 4px 118px">${esc([when, src].filter(Boolean).join(' · '))}</div>`; }).join('');
  return `<div class="usec"><h4>Plan limits</h4>${head}${rows}</div>`;
}
/* Three graphs: last 60 minutes, last 24 hours (per hour), all records by week (time order). */
function graphsHtml(s) {
  const day = t => new Date(t * 1000).toLocaleDateString([], {day: 'numeric', month: 'short', year: 'numeric'});
  const one = (title, pts, tick, tip) => {
    const vals = pts.length ? pts.map(p => p.tokens) : [0], n = vals.length, any = vals.some(v => v > 0);
    const labels = pts.length ? pts.map(tip) : ['no records'], last = n - 1;
    const ticks = n > 2 ? [[0, tick(pts[0].t)], [last, tick(pts[last].t)]] : [];
    return `<div class="hint" style="margin-top:8px">${title}</div>${barsSvg(vals, labels, 600, 70, {ticks, label: title})}${any ? '' : '<div class="hint">No tokens used in this period.</div>'}`;
  };
  return `<div class="usec"><h4>Activity (${UQ.tab === 'project' ? 'this project' : 'all projects'})</h4>
    ${one('Tokens per minute, last 60 minutes', s.minutes || [], hm, p => hm(p.t))}
    ${one('Tokens per hour, last 24 hours', s.hours || [], hm, p => hm(p.t))}
    ${one('Tokens per week, all records', s.weeks || [], day, p => 'Week of ' + day(p.t))}</div>`;
}
/* Output and cache reads (CR-9): two lines over the chosen time base; a bucket without a figure is a gap (no marker, line breaks). */
function ioHtml(u) {
  const pts = (u.series || {}).io || [], head = '<h4>Output and cache reads</h4>';
  if (u.no_records || !pts.some(p => p.out || p.cache_read)) return `<div class="usec" data-graph="io">${head}<p class="hint" style="margin:0">No records in this period.</p></div>`;
  const W = 600, H = 120, L = 6, T = 8, B = 8, n = pts.length;
  const max = Math.max(1, ...pts.map(p => Math.max(p.out || 0, p.cache_read || 0)));
  const x = i => L + (n > 1 ? (W - 2 * L) * i / (n - 1) : (W - 2 * L) / 2), y = v => T + (H - T - B) * (1 - v / max);
  const when = t => new Date(t * 1000).toLocaleString([], u.base === 'day' ? {hour: 'numeric', minute: '2-digit'} : {day: 'numeric', month: 'short', year: 'numeric'});
  const series = [['out', 'out', 'Output', 'var(--accent)'], ['cache', 'cache_read', 'Cache reads', 'var(--matline)']].map(([id, key, name, col]) => {
    let d = '', pen = false, dots = '';
    pts.forEach((p, i) => {
      const v = p[key];
      if (!v) { pen = false; return; }   // no figure (or 0): a gap, never a marker
      d += `${pen ? 'L' : 'M'}${x(i).toFixed(1)} ${y(v).toFixed(1)} `; pen = true;
      dots += `<circle data-series="${id}" data-v="${v}" cx="${x(i).toFixed(1)}" cy="${y(v).toFixed(1)}" r="4" fill="${col}" data-tip="${esc(`${name}, ${when(p.t)}: ${fmtTok(v)} tokens`)}"/>`;
    });
    return `<path d="${d}" fill="none" stroke="${col}" stroke-width="2"/>${dots}`;
  }).join('');
  const legend = `<div class="row" style="gap:14px;flex-wrap:wrap;font-size:12px;margin-top:4px"><span><i style="display:inline-block;width:10px;height:10px;border-radius:50%;background:var(--accent);margin-right:5px"></i>Output</span>
    <span><i style="display:inline-block;width:10px;height:10px;border-radius:50%;background:var(--matline);margin-right:5px"></i>Cache reads</span>
    <span class="hint">Output share of all tokens: <b>${shareTxt((u.totals || {}).output_share)}</b> · highest point ${fmtTok(max)}</span></div>`;
  const ends = n > 1 ? `<div class="hint" style="display:flex;justify-content:space-between;font-size:11px"><span>${esc(when(pts[0].t))}</span><span>${esc(when(pts[n - 1].t))}</span></div>` : '';
  return `<div class="usec" data-graph="io">${head}<div class="chartbox"><svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Output and cache reads over time">
    <line x1="0" x2="${W}" y1="${H - B}" y2="${H - B}" stroke="var(--line)"/>${series}</svg>${ends}</div>${legend}</div>`;
}
const UNIT_BUTTONS = [['day', 'Today'], ['week', '7 days'], ['month', '30 days'], ['year', '1 year'], ['all', 'All time']];
function totalsHtml(u) {
  const t = u.totals || {};
  return `<div class="usec"><h4>Totals</h4><div class="row" style="flex-wrap:wrap;gap:10px"><span class="hint">Summary by</span><div class="useg">${UNIT_BUTTONS.map(([k, l]) => `<button type="button" data-unit="${k}" class="${UQ.unit === k ? 'on' : ''}">${l}</button>`).join('')}</div></div>
    <table class="ut"><tr><th class="n">Tokens</th><th class="n">Cache reads</th><th class="n">Output share</th><th class="n">Time running</th><th class="n">${isSub() ? 'Would cost (estimate)' : 'Estimated cost'}</th></tr>
    <tr><td class="n"><b>${fmtTok(t.tokens)}</b></td><td class="n"><b>${cacheTxt(t.cache_read)}</b></td><td class="n"><b>${shareTxt(t.output_share)}</b></td><td class="n"><b>${t.seconds_running ? took(t.seconds_running) : '–'}</b></td><td class="n"><b>${usd(t.cost)}</b></td></tr></table>
    <p class="hint" style="margin:6px 0 0">${costNote()}</p></div>`;
}
function breakHtml(key, title, rows) {
  const body = rows.length ? `<table class="ut"><tr><th>${key[0].toUpperCase() + key.slice(1)}</th><th class="n">Tokens</th>${key === 'agent' ? '<th class="n" title="Part of everything the team wrote. Fred manages: his target is under 30%.">Wrote</th>' : ''}<th class="n">Cache reads</th><th class="n">Estimated cost</th><th class="n">Time running</th><th class="n">Waiting on you</th></tr>
    ${rows.map(x => `<tr><td>${esc(x.name)}</td><td class="n">${fmtTok(x.tokens)}</td>${key === 'agent' ? `<td class="n">${shareTxt(x.wrote)}</td>` : ''}<td class="n">${cacheTxt(x.cache_read)}</td><td class="n">${usd(x.cost)}</td><td class="n">${x.seconds_running ? took(x.seconds_running) : '–'}</td><td class="n">${x.seconds_waiting ? took(x.seconds_waiting) : '–'}</td></tr>`).join('')}</table>` : '<p class="hint">Nothing in this period.</p>';
  return `<details class="usebreak" data-sec="${key}"${UQ.open[key] ? ' open' : ''}><summary>${title}</summary>${body}</details>`;
}
// One layout for both tabs: the Overview adds the by-project breakdown, the By project tab leaves it out.
/* Memory now (CR-9): GET /api/memory, shown in Usage (Overview table, By project section) and as a header warning above 1 GB. */
let MEM = null, MEM_FAIL = false, memTimer = null;
const memTxt = mb => mb == null ? '–' : mb < 1024 ? `${Math.round(mb)} MB` : `${(mb / 1024).toFixed(1)} GB`;
const MEM_GROUPS = [['engine_mb', 'Claude engine', 'engine'], ['tests_mb', 'Tests and launch', 'tests'], ['other_mb', 'Other', 'other']];
function memHtml() {
  if (!MEM) return `<h4>Memory now${UQ.tab === 'project' ? '' : ' by project'}</h4><p class="hint" style="margin:0">${MEM_FAIL ? '–' : 'Reading…'}</p>`;
  if (UQ.tab === 'project') {
    const p = (MEM.projects || []).find(x => x.slug === UQ.scope);
    if (!p) return '<h4>Memory now</h4><p class="hint" style="margin:0">–</p>';
    return `<h4>Memory now</h4><table class="ut"><tr><th class="n">Total</th>${MEM_GROUPS.map(g => `<th class="n">${g[1]}</th>`).join('')}</tr>
      <tr><td class="n"><b>${memTxt(p.total_mb)}</b></td>${MEM_GROUPS.map(g => `<td class="n">${memTxt(p[g[0]])}</td>`).join('')}</tr></table>`;
  }
  const rows = (MEM.projects || []).map(p => `<tr><td>${esc(p.name)}</td><td class="n"><b>${memTxt(p.total_mb)}</b></td>${MEM_GROUPS.map(g => `<td class="n">${memTxt(p[g[0]])}</td>`).join('')}</tr>`).join('');
  return `<h4>Memory now by project</h4><table class="ut"><tr><th>Project</th><th class="n">Total</th>${MEM_GROUPS.map(g => `<th class="n">${g[1]}</th>`).join('')}</tr>${rows}
    <tr><td>AI Team Lite itself</td><td class="n"><b>${memTxt(MEM.app_mb)}</b></td><td class="n"></td><td class="n"></td><td class="n"></td></tr>
    <tr><td><b>All together</b></td><td class="n"><b>${memTxt(MEM.total_mb)}</b></td><td class="n"></td><td class="n"></td><td class="n"></td></tr></table>`;
}
function renderMemHead() {
  const w = $('memWarn'); if (!w) return;
  const p = MEM && (MEM.projects || []).find(x => x.slug === cur);
  if (!p || !(p.total_mb > 1024)) { w.hidden = true; w.textContent = ''; return; }
  const big = MEM_GROUPS.reduce((a, g) => p[g[0]] > p[a[0]] ? g : a, MEM_GROUPS[0]);
  w.textContent = `Memory ${memTxt(p.total_mb)} (${big[2]} ${memTxt(p[big[0]])})`; w.hidden = false;
}
async function loadMem() {
  try { MEM = await api('/api/memory'); MEM_FAIL = false; } catch (e) { MEM = null; MEM_FAIL = true; }
  renderMemHead();
  const box = $('memBox'); if (box && $('useDlg').open) box.innerHTML = memHtml();
}
function memTimers(on) {
  clearInterval(memTimer); memTimer = setInterval(loadMem, on ? 15000 : 60000);
}
$('useDlg').addEventListener('close', () => memTimers(false));
memTimers(false); loadMem();
function overviewHtml(u, perProject) {
  const mem = `<div class="usec" id="memBox">${memHtml()}</div>`;
  const breaks = breakHtml('agent', 'By agent', u.by_agent || []) + (perProject ? '' : breakHtml('project', 'By project', u.by_project || [])) + breakHtml('phase', 'By phase', u.by_phase || []);
  const plan = UQ.tab === 'project' ? '' : planHtml(u.plan);
  if (u.no_records) return plan + mem + '<div class="usec"><p class="hint" style="margin:0">No records yet. Tokens and time appear here once the team starts working.</p></div>' + ioHtml(u) + totalsHtml(u) + breaks;
  return plan + mem + graphsHtml(u.series || {}) + ioHtml(u) + totalsHtml(u) + breaks;
}
function projectPickHtml() {
  const list = (S?.projects || []).filter(p => !p.hidden || p.slug === UQ.scope);
  if (!list.length) return '<div class="usec"><p class="hint" style="margin:0">No projects yet.</p></div>';
  return `<div class="usec"><label class="row" style="gap:8px">Project <select id="useProj" aria-label="Project">${list.map(p => `<option value="${esc(p.slug)}"${p.slug === UQ.scope ? ' selected' : ''}>${esc(p.name)}</option>`).join('')}</select></label></div>`;
}
function renderUsage() {
  const u = USE, b = $('useBody'); if (!u) return;
  $('useChecked').textContent = u.checked ? ' · refreshed ' + hm(u.checked) : ' · refreshed ' + hm(USE_AT / 1000);
  const tabs = [['overview', 'Overview'], ['project', 'By project']];
  const bar = `<div class="useg" role="tablist" aria-label="Usage">${tabs.map(([k, l]) => `<button type="button" role="tab" data-tab="${k}" aria-selected="${UQ.tab === k}" class="${UQ.tab === k ? 'on' : ''}">${l}</button>`).join('')}</div>`;
  const panel = UQ.tab === 'overview' ? overviewHtml(u) : projectPickHtml() + overviewHtml(u, true);
  b.innerHTML = bar + panel;
  wireTips(b);
  b.querySelectorAll('[data-tab]').forEach(x => x.onclick = () => {
    UQ.tab = x.dataset.tab; UQ.open = {};   // each tab and each project starts with the breakdowns collapsed
    b.querySelectorAll('[data-tab]').forEach(y => { const on = y === x; y.classList.toggle('on', on); y.setAttribute('aria-selected', on); });
    openUsage();
  });
  const pick = $('useProj'); if (pick) pick.onchange = () => { UQ.scope = pick.value; UQ.open = {}; openUsage(); };
  b.querySelectorAll('[data-unit]').forEach(x => x.onclick = () => { UQ.unit = x.dataset.unit; openUsage(); });
  b.querySelectorAll('details.usebreak').forEach(d => d.addEventListener('toggle', () => { UQ.open[d.dataset.sec] = d.open; }));
}
async function openUsage() {
  if (UQ.tab === 'project' && !(S?.projects || []).some(p => p.slug === UQ.scope)) {   // default: the open project
    const list = S?.projects || [];
    UQ.scope = list.some(p => p.slug === cur) ? cur : (list.find(p => !p.hidden) || {}).slug || null;
  }
  const scope = UQ.tab === 'project' && UQ.scope ? encodeURIComponent(UQ.scope) : 'all';
  USE = await api(`/api/usage?scope=${scope}&base=${UQ.unit}`);
  if (UQ.tab === 'project' && !UQ.scope) USE = {...USE, no_records: true, by_agent: [], by_phase: []};   // no project to show
  renderUsage(); if (!$('useDlg').open) { $('useDlg').showModal(); memTimers(true); loadMem(); }
}
$('useRefresh').onclick = () => refreshUsage(true);
$('usageMeter').onclick = () => { UQ.tab = 'overview'; UQ.scope = null; openUsage(); };
$('folderBtn').onclick = () => cur && api(`/api/projects/${cur}/open-folder`, {});
$('pauseBtn').onclick = async () => {
  if (!view) return;
  await api(`/api/projects/${cur}/${view.project.paused ? 'resume' : 'pause'}`, {}); await refreshView(); loadState();
};
