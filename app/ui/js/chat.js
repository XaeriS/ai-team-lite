/* AI Team Lite - chat.
   Messages and cards in the conversation, live events, the working indicator.
   Classic scripts loaded in order by index.html; they share globals (TOKEN, $, S, cur, view...). */
/* ------------------------------------------------------------------ chat rendering */
let items = [];            // events of the current conversation
/* ------------------------------------------------------------------ messages: times + attachments */
const CLIP_SM = '<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M21.44 11.05 12.25 20.24a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48"/></svg>';
let lastUserTs = null, answered = true, deletedFiles = new Set();
function when(ts) {
  const d = new Date(ts * 1000), now = new Date();
  const time = d.toLocaleTimeString([], {hour: 'numeric', minute: '2-digit'});
  return d.toDateString() === now.toDateString() ? time : d.toLocaleDateString([], {month: 'short', day: 'numeric'}) + ', ' + time;
}
function took(s) { s = Math.max(0, Math.round(s || 0)); return s < 60 ? `${s} s` : s < 3600 ? `${Math.floor(s / 60)} min ${s % 60} s` : `${Math.floor(s / 3600)} h ${Math.floor(s % 3600 / 60)} min`; }
const ATT_RE = /^\[Attached file: (inputs\/[^\]]+)\]$/gm;
const isImg = p => /\.(png|jpe?g|gif|webp)$/i.test(p);
function chipHtml(path, sent) {
  const gone = deletedFiles.has(path);
  const thumb = isImg(path) && !gone ? `<img class="thumb" src="${fileUrl(path)}" alt="">` : CLIP_SM;
  return `<span class="chip ${gone ? 'gone' : ''} ${isImg(path) && !gone ? 'img' : ''}" data-path="${esc(path)}" title="${esc(path)}">${thumb}${esc(path.split('/').pop())}${gone ? ' <span class="hint">(deleted)</span>' : `<button type="button" class="x" title="Delete this file" aria-label="Delete ${esc(path.split('/').pop())}">×</button>`}</span>`;
}
function wireChips(node, sent) {
  node.querySelectorAll('.chip img.thumb').forEach(i => i.onclick = () => lightbox(i.src));
  node.querySelectorAll('.chip .x').forEach(b => b.onclick = async () => {
    const path = b.closest('.chip').dataset.path, name = path.split('/').pop();
    if (sent && !confirm(`Delete ${name}?\n\nThe file is removed from the project and Fred is told not to use it anymore.`)) return;
    try {
      await api(`/api/projects/${cur}/delete-attachment`, {path, sent});
      if (sent) { deletedFiles.add(path); refreshChips(path); }
      else { attachments = attachments.filter(a => a !== path); renderChips(); }
    } catch (e) { alertBox(e.message); }
  });
}
function refreshChips(path) {
  $('msgs').querySelectorAll(`.uchips .chip[data-path="${CSS.escape(path)}"]`).forEach(c => { const n = el(chipHtml(path, true)); c.replaceWith(n); });
}
function userMsg(ev) {
  const files = [...String(ev.text).matchAll(ATT_RE)].map(m => m[1]);
  const text = String(ev.text).replace(ATT_RE, '').trim();
  lastUserTs = ev.ts; answered = false;
  const n = el(`<div class="uwrap">${text ? '<div class="m user"></div>' : ''}${files.length ? `<div class="uchips">${files.map(f => chipHtml(f, true)).join('')}</div>` : ''}
    <div class="meta">${ev.queued ? 'Queued · ' : ''}Sent ${esc(when(ev.ts))}</div></div>`);
  if (text) n.querySelector('.m').textContent = text;
  if (ev.queued) n.title = 'Delivered to Fred as soon as he finishes the current step';
  wireChips(n, true);
  if (text) n.querySelector('.meta').append(copyButton(() => text));   // L28
  return n;
}
function fredMsg(ev) {
  const who = ev.speaker || 'Fred', mat = who === 'Mat';
  const n = el(`<div><div class="who ${mat ? 'mat' : ''}">${mat ? 'Mat · lead architect' : esc(who)}</div><div class="m fred doc ${mat ? 'mat' : ''}"></div><div class="meta"></div></div>`);
  n.querySelector('.m').innerHTML = md(ev.text);
  let meta = when(ev.ts);
  if (!answered && lastUserTs) { meta += ` · replied after ${took(ev.ts - lastUserTs)}`; answered = true; }
  n.querySelector('.meta').textContent = meta;
  n.querySelector('.meta').append(copyButton(() => n.querySelector('.m').innerText.trim()));   // L28
  return n;
}

function renderAll() {
  items = view ? view.history.slice() : [];
  lastUserTs = null; answered = true;
  deletedFiles = new Set(items.filter(e => e.type === 'attachment_deleted').map(e => e.path));
  const box = $('msgs'); box.innerHTML = ''; CARD_INBOX.clear();   // ideas cards ask the inbox again when drawn
  if (!cur) { box.innerHTML = welcomeHtml(); maybeInterrupted(); return; }
  if (view.history_from > 0) box.appendChild(earlierButton());   // L59: long chats open with their latest part
  items.forEach(ev => box.appendChild(renderEvent(ev)));
  groupActivities(); scrollDown(true);
}
function earlierButton() {
  const b = el(`<div class="earlier"><button>Show earlier messages</button></div>`);
  b.querySelector('button').onclick = async () => {
    const box = $('msgs'), slug = cur, btn = b.querySelector('button');
    btn.disabled = true; btn.textContent = 'Loading…';
    let d; try { d = await api(`/api/projects/${slug}/history?before=${view.history_from}`); } catch (e) { btn.disabled = false; btn.textContent = 'Show earlier messages'; alertBox(e.message); return; }
    if (slug !== cur) return;
    const have = new Set(items.map(x => x.seq + ':' + x.ts)), older = d.items.filter(x => !have.has(x.seq + ':' + x.ts));
    const keep = box.scrollHeight - box.scrollTop, frag = document.createDocumentFragment();
    older.forEach(ev => frag.appendChild(renderEvent(ev)));
    b.after(frag); items = older.concat(items); view.history_from = d.from;
    if (d.from > 0) { btn.disabled = false; btn.textContent = 'Show earlier messages'; } else b.remove();
    groupActivities(); box.scrollTop = box.scrollHeight - keep;
  };
  return b;
}
/* CR-8: a long live session keeps at most 300 messages on the page; older ones return with "Show earlier messages" */
const MAX_ON_PAGE = 300;
function trimChat() {
  const box = $('msgs');
  if (box.scrollHeight - box.scrollTop - box.clientHeight >= 240) return;   // scrolled up: remove nothing
  const weight = n => n.matches('details.act') ? n.querySelectorAll('li').length : 1;
  const nodes = [...box.children].filter(n => !n.matches('.earlier, .typing'));
  let total = nodes.reduce((s, n) => s + weight(n), 0), removed = 0;
  if (total <= MAX_ON_PAGE) return;
  const fromBottom = box.scrollHeight - box.scrollTop;
  for (const n of nodes) {
    if (total <= MAX_ON_PAGE) break;
    if (n.matches('.pending') || n.querySelector('.pending')) continue;     // waiting cards stay
    const w = weight(n); n.remove(); total -= w; removed += w;
  }
  if (!removed) return;
  items.splice(0, removed); view.history_from += removed;
  if (!box.querySelector('.earlier')) box.prepend(earlierButton());
  box.scrollTop = box.scrollHeight - fromBottom;
}
function maybeInterrupted() {
  const items = (S?.interrupted || []).filter(x => !dismissedInterrupt.has(x.slug));
  if (!items.length) return;
  const box = $('msgs');
  const when = t => t ? new Date(t * 1000).toLocaleString() : '';
  const b = el(`<div class="banner"><h3>⚠ Work was interrupted</h3>
    <div class="hint">AI Team Lite did not close cleanly last time (closed during work, a crash, or a Windows update). Nothing committed was lost. Pick up where each project stopped:</div>
    ${items.map(x => `<div class="irow" data-s="${esc(x.slug)}"><div style="flex:1"><b>${esc(x.name || x.slug)}</b>${x.iteration ? ` <span class="hint">· iteration ${x.iteration}${x.iteration_name ? ' (' + esc(x.iteration_name) + ')' : ''}${x.task ? ', ' + esc(x.task) : ''}</span>` : ''}
      <div class="hint">stopped ${esc(when(x.time))}${(x.changes || []).length ? ` · ${x.changes.length} file(s) changed, not committed` : ''}</div></div>
      <button class="primary" data-a="resume">Resume</button><button data-a="restart">Restart the step</button><button data-a="dismiss">Leave paused</button></div>`).join('')}
    <label class="row" style="margin-top:8px"><input type="checkbox" id="autoResume" ${S?.settings.auto_resume ? 'checked' : ''} style="width:auto"> Resume interrupted work automatically next time</label></div>`);
  box.prepend(b);
  b.querySelector('#autoResume').onchange = e => api('/api/settings', {auto_resume: e.target.checked});
  b.querySelectorAll('.irow').forEach(row => {
    const slug = row.dataset.s;
    row.querySelectorAll('[data-a]').forEach(btn => btn.onclick = async () => {
      if (btn.dataset.a === 'restart' && !confirm('Restart the current step from the last commit? Unfinished changes are set aside (recoverable with Git), not deleted.')) return;
      row.querySelectorAll('button').forEach(x => x.disabled = true);
      try { await api(`/api/interrupted/${slug}/${btn.dataset.a}`, {}); } catch (e) { alertBox(e.message); }
      dismissedInterrupt.add(slug); S.interrupted = (S.interrupted || []).filter(x => x.slug !== slug);
      row.remove(); if (!b.querySelector('.irow')) b.remove();
      if (btn.dataset.a !== 'dismiss') { await loadState(); open(slug); }
    });
  });
}
let dismissedInterrupt = new Set();
function welcomeHtml() {
  return `<div class="welcome"><h2>Welcome back${S?.settings.user_name ? ', ' + esc(S.settings.user_name) : ''}</h2>
  <p>Pick a project on the left, or click <b>+ New project</b> and tell Fred your idea.</p></div>`;
}
function scrollDown(force) { const b = $('msgs'); if (force || b.scrollHeight - b.scrollTop - b.clientHeight < 240) b.scrollTop = b.scrollHeight; }

function el(html) { const t = document.createElement('template'); t.innerHTML = html.trim(); return t.content.firstChild; }
function renderEvent(ev) {
  let node;
  switch (ev.type) {
    case 'message': node = ev.role === 'user' ? userMsg(ev) : fredMsg(ev); break;
    case 'attachment_deleted': deletedFiles.add(ev.path); refreshChips(ev.path); node = el(`<div class="notice">You deleted ${esc(ev.path.split('/').pop())}</div>`); break;
    case 'activity':
      node = el(`<div class="act" data-act="1"><span>${ev.who === 'Fred' ? '' : esc(ev.who) + ' · '}${esc(ev.text)}</span></div>`); break;
    case 'agent': node = agentCard(ev); break;
    case 'approval': node = approvalCard(ev); break;
    case 'secret': node = secretCard(ev); break;
    case 'folder': node = folderCard(ev); break;
    case 'choice': node = choiceCard(ev); break;
    case 'plan': node = planCard(ev); break;
    case 'architecture': node = archCard(ev); break;
    case 'change': node = changeCard(ev); break;
    case 'council': node = councilCard(ev); break;
    case 'prior_art': node = priorArtCard(ev); break;
    case 'problem': node = el(`<div class="card"><h4>🎯 The problem we are solving</h4>${problemHtml(ev)}</div>`); break;
    case 'challenge': node = challengeCard(ev); break;
    case 'ideas': node = ideasCard(ev); break;
    case 'hardpart': node = hardPartCard(ev); break;   // V2-3
    case 'proof': node = el(`<div class="card"><h4>🔎 Real proof of ${esc(ev.requirement)} ${proofPill(ev.proof)}</h4><div class="hint">${esc(ev.text || '')}</div>${proofHtml(ev.proof)}</div>`); wireProof(node); break;   // V2-4
    case 'questions': node = el(`<div class="card" style="border-color:var(--accent)"><h4>🧭 The questions that changed your project</h4>${questionsHtml(ev)}</div>`); break;
    case 'diagram': node = el(`<div class="itcard" style="border-left-color:var(--acc)"><b>🗺 New diagram: ${esc(ev.title)}</b>
      <div class="hint">${esc(ev.question || '')}</div><div class="acts" style="margin-top:6px"><button class="primary" data-open>Open</button>${ev.compare ? '<button data-cmp>What changed</button>' : ''}</div>${diagramChanges(ev)}</div>`);
      node.querySelector('[data-open]').onclick = () => openDiagram(cur, ev.id, 'html', ev.title);
      if (ev.compare) node.querySelector('[data-cmp]').onclick = () => openDiagram(cur, ev.id, 'compare', ev.title);
      break;
    case 'release_wait': node = el(`<div class="itcard" style="border-left-color:var(--warn)"><b>⏸ Iteration ${ev.n} is waiting for your release:</b> ${esc(ev.name)}
      <div class="acts" style="margin-top:6px"><button class="primary" data-rel>Release iteration ${ev.n}</button><span class="hint">or later from the Pipeline screen</span></div></div>`);
      node.querySelector('[data-rel]').onclick = async b => { try { await api(`/api/projects/${cur}/release`, {n: ev.n}); b.target.disabled = true; b.target.textContent = 'Released'; } catch (e) { alertBox(e.message); } }; break;
    case 'handoff': node = el(`<div class="handoff"><span class="av ${ev.from === 'Mat' ? 'mat' : 'fred'}">${esc(ev.from[0])}</span>→<span class="av ${ev.to === 'Mat' ? 'mat' : 'fred'}">${esc(ev.to[0])}</span>
      <div><b>${ev.to === 'Mat' ? 'Fred handed over to Mat, the lead architect' : 'Mat handed back to Fred'}</b><div class="hint">${ev.to === 'Mat' ? 'Mat asks how things should work (data, storage, security, where it runs) with his recommendations, then shows you the architecture to approve.' : esc(ev.summary || '')}</div></div></div>`); break;
    case 'screenshot':
      node = el(`<div class="card shot"><h4>📸 Screenshot</h4><div class="hint">${esc(ev.caption || '')}</div><img alt="" src="${fileUrl(ev.path)}"></div>`);
      node.querySelector('img').onclick = () => lightbox(fileUrl(ev.path));
      node.querySelector('img').onerror = e => e.target.replaceWith(el(`<div class="hint">This screenshot was replaced by a newer test run.</div>`)); break;   // L64
    case 'launched': node = el(`<div class="card"><h4>▶ Your app was started</h4><div class="hint">${esc(ev.command)}${ev.url ? ' · ' + esc(ev.url) : ''}. Try it, then tell Fred what you think.</div></div>`); break;
    case 'setup_done': node = el(`<div class="card" style="border-color:var(--ok)"><h4>✅ Setup complete</h4><div class="doc">${md(ev.summary || '')}</div><div class="acts"><button class="primary">+ Start my first project</button></div></div>`);
      node.querySelector('button').onclick = () => $('newBtn').click(); break;
    case 'error': node = el(`<div class="err"></div>`); node.textContent = '⚠ ' + ev.text; break;
    case 'notice': node = el(`<div class="notice">${esc(ev.text)}</div>`); break;
    case 'limit': node = limitCard(ev); break;
    case 'signin': node = signinCard(ev); break;
    case 'wentback': node = wentBackCard(ev); break;
    case 'scorecard': node = scorecardCard(ev); break;   // L49
    case 'package':   // L52b: the installer of this version
      node = el(`<div class="card"><h4>📦 Installer ready: ${esc(ev.name)} ${esc(ev.version)}</h4>
        <div class="hint">${esc(ev.installer)} · ${Math.round((ev.bytes || 0) / 1048576)} MB. Double-click it to install ${esc(ev.name)} like any other app (Start menu, and a desktop shortcut if you tick the box), or share this one file. Windows may say it does not know the publisher because the installer is not signed: click More info, then Run anyway.</div>
        <div class="acts" style="margin-top:6px"><button data-folder>Show in folder</button></div></div>`);
      node.querySelector('[data-folder]').onclick = () => api(`/api/projects/${cur}/open-folder`, {sub: 'delivery'}).catch(e => alertBox(e.message)); break;
    case 'watch': node = el(`<div class="notice watch">⏱ ${esc(ev.text)}</div>`); break;
    case 'headroom': node = el(`<div class="itcard" style="border-left-color:var(--warn)"><b>Your Claude plan:</b> ${esc(ev.text)} <a href="#" data-u>See usage</a></div>`);
      node.querySelector('[data-u]').onclick = e => { e.preventDefault(); UQ.scope = null; openUsage(); }; break;
    case 'stuck': node = stuckCard(ev); break;
    case 'telegram': node = phoneCard(ev); break;
    case 'iteration': node = ev.status === 'done'
      ? el(`<div class="itcard done"><b>✅ Iteration ${ev.n}${ev.total ? ' of ' + ev.total : ''} committed:</b> ${esc(ev.name)} <span class="hint">· tests passed · commit <code>${esc(ev.commit || '')}</code></span>${ev.summary ? `<div class="hint">${esc(ev.summary)}</div>` : ''}<div><a href="#" data-changes="${ev.n}">What changed</a></div></div>`)
      : el(`<div class="itcard"><b>▶ Iteration ${ev.n}${ev.total ? ' of ' + ev.total : ''} started:</b> ${esc(ev.name)}${(ev.requirements || []).length ? ` <span class="hint">· ${esc(ev.requirements.join(', '))}</span>` : ''}</div>`); break;
    default: node = document.createComment(ev.type);
  }
  if (ev.via === 'phone' && node.querySelector) node.querySelector('h4')?.insertAdjacentHTML('beforeend', ' <span class="pill acc">📱 from your phone</span>');
  node.querySelector?.('a[data-changes]')?.addEventListener('click', e => { e.preventDefault(); showChanges(+e.target.dataset.changes); });
  if (ev.id && node.dataset) node.dataset.id = ev.id;
  return node;
}
const fileUrl = p => `/files/${cur}/${encodeURI(p)}?token=${TOKEN}`;
function statusPill(s) {
  const cls = {approved: 'ok', saved: 'ok', answered: 'ok', done: 'ok', declined: 'bad', failed: 'bad', cancelled: '', expired: '', 'changes requested': 'warn', pending: 'acc', working: 'acc'}[s] || '';
  return `<span class="pill ${cls}">${esc(s === 'pending' ? 'waiting for you' : s)}</span>`;
}
function agentCard(ev) {
  const st = ev.status || 'working';
  const receipt = /Async agent launched/i.test(ev.summary || '');  // engine bookkeeping from 0.6.0, never a report
  const n = el(`<div class="agent ${st}"><div class="row"><b>${esc(ev.name)}</b>${st === 'working' ? `<span class="spin"></span><span class="hint">working${ev.background ? ' in the background (AI Team Lite brings its report to Fred as soon as it finishes)' : ''}…</span>` : receipt ? '<span class="pill">started in the background</span>' : statusPill(st)}</div>
    <div class="hint">${esc(ev.description || '')}</div>${ev.summary && !receipt ? `<details><summary class="hint" style="cursor:pointer">Report</summary><div class="doc">${md(ev.summary)}</div></details>` : ''}</div>`);
  return n;
}
function approvalCard(ev) {
  const pend = ev.status === 'pending';
  const n = el(`<div class="card ${pend ? 'pending' : ''}"><h4>🔐 ${esc(ev.title)} ${statusPill(ev.status)} ${ev.risk ? `<span class="risk ${esc(ev.risk)}">${esc(ev.risk)} risk</span>` : ''}</h4>
    <div><span class="hint">${esc(ev.who || 'Fred')} wants to do this${ev.reason ? ' · ' + esc(ev.reason) : ''}</span></div>
    ${ev.what ? `<div class="what"><b>What this does:</b> ${esc(ev.what)}</div>` : ''}
    ${ev.risk_reason ? `<div class="what"><b>Risk:</b> ${esc(ev.risk_reason)}</div>` : ''}
    ${ev.quality ? `<div class="what sc-warn"><b>⚠ Quality check:</b> ${esc(ev.quality)}</div>` : ''}
    ${ev.says ? `<div class="says doc"><span class="hint">${esc(ev.who || 'Fred')} explained:</span> ${md(ev.says)}</div>` : (ev.explanation ? `<div class="says">${inline(ev.explanation)}</div>` : '')}
    ${ev.details ? `<details ${pend ? 'open' : ''}><summary class="hint" style="cursor:pointer">Exact command / change</summary><pre></pre><button type="button" data-a="copy">Copy command</button></details>` : ''}
    ${pend ? `<div class="acts"><button class="primary" data-a="yes">Approve</button><button data-a="no">Decline</button><input type="text" placeholder="Optional note for Fred" style="flex:1;min-width:160px"></div>` : (ev.note ? `<div class="hint">Your note: ${esc(ev.note)}</div>` : '')}
  </div>`);
  if (ev.details) n.querySelector('pre').textContent = ev.details;
  const cp = n.querySelector('[data-a=copy]');
  if (cp) cp.onclick = async () => {
    try { await navigator.clipboard.writeText(ev.details); cp.textContent = 'Copied'; }
    catch (e) { cp.textContent = 'Copy failed: select the text instead'; }
  };
  if (pend) n.querySelectorAll('button[data-a=yes],button[data-a=no]').forEach(b => b.onclick = () => respond(ev.id, {approved: b.dataset.a === 'yes', note: n.querySelector('input').value}, n));
  return n;
}
/* L17: linking the phone during setup */
function phoneCard(ev) {
  const st = ev.state || 'linking';
  const n = el(`<div class="card ${st === 'linking' ? 'pending' : ''}"><h4>📱 Link your phone ${st === 'linked' ? '<span class="pill ok">linked</span>' : st === 'expired' ? '<span class="pill">code expired</span>' : ''}</h4>
    ${st === 'linking' ? `<ol style="margin:4px 0;padding-left:20px"><li>On your phone, open <a href="${esc(ev.url)}" target="_blank" rel="noopener">${esc('@' + (ev.bot || 'your bot'))}</a> in Telegram and tap <b>Start</b>.</li>
      <li>Send this code to the bot: <b style="font-size:20px;letter-spacing:3px">${esc(ev.code)}</b></li></ol><div class="hint"><span class="spin"></span> Waiting for the code (valid 10 minutes)…</div>`
      : st === 'linked' ? `<div>Your phone is linked to ${esc('@' + (ev.bot || 'your bot'))}. Approvals and alerts now arrive there too.</div>` : '<div class="hint">The code was not received in time. Ask Fred to try again.</div>'}</div>`);
  return n;
}
/* L8: the watchdog says plainly when nothing moves, and offers help */
function stuckCard(ev) {
  const open = ev.status === 'open';
  const n = el(`<div class="card ${open ? 'pending' : ''}" style="${open ? 'border-color:var(--warn);box-shadow:0 0 0 3px var(--warnbg)' : ''}">
    <h4>⏱ Nothing is moving ${open ? '' : '<span class="pill ok">' + esc(ev.status === 'resolved' ? 'moving again' : ev.status) + '</span>'}</h4>
    <div>${esc(ev.text)}</div>
    ${open ? `<div class="acts"><button class="primary" data-a="wake">Wake ${esc(leadName())} up</button><button data-a="restart">Stop and restart this step</button></div>
      <div class="hint">Waking him up asks him to check what is going on and continue. Restarting stops the current step and starts it again from the beginning.</div>` : ''}
    ${ev.note ? `<div class="hint">${esc(ev.note)}</div>` : ''}</div>`);
  if (open) n.querySelectorAll('[data-a]').forEach(b => b.onclick = async () => {
    if (b.dataset.a === 'restart' && !confirm('Stop the current step and start it again from the beginning?')) return;
    n.querySelectorAll('button').forEach(x => x.disabled = true);
    try { await api(`/api/projects/${cur}/${b.dataset.a === 'wake' ? 'wake' : 'restart-step'}`, {}); }
    catch (e) { n.querySelectorAll('button').forEach(x => x.disabled = false); alertBox(e.message); }
  });
  return n;
}
function signinCard(ev) {   // L37: Claude refused the sign-in
  const waiting = ev.status === 'waiting', key = ev.mode === 'api_key';
  const n = el(`<div class="card ${waiting ? 'pending' : ''}" style="${waiting ? 'border-color:var(--warn);box-shadow:0 0 0 3px var(--warnbg)' : ''}">
    <div class="row"><b>${key ? 'Anthropic refused the API key' : 'Your Claude sign-in has expired'}</b><span class="pill ${waiting ? 'warn' : 'ok'}">${waiting ? 'waiting for you' : 'signed in'}</span></div>
    <div class="hint" style="margin-top:6px">${waiting ? (key ? 'Fred cannot think until a working key is saved. The work continues by itself after that.'
      : 'Claude could not renew your sign-in, so the work stopped. Sign in again in your browser: the work then continues by itself.') : esc(ev.note || '')}</div>
    ${waiting ? `<div class="acts"><button class="primary" data-a="go">${key ? 'Change the API key' : 'Sign in again'}</button></div><div class="hint" data-st style="margin-top:6px"></div>` : ''}</div>`);
  const go = n.querySelector('[data-a=go]');
  if (go) go.onclick = () => key ? ($('onboard').hidden = false, $('keyIn').focus()) : signInAgain(go, n.querySelector('[data-st]'));
  return n;
}
async function signInAgain(btn, status) {
  btn.disabled = true;
  try { await api('/api/auth/subscription/start', {}); }
  catch (e) { status.textContent = e.message; btn.disabled = false; return; }
  status.innerHTML = '<span class="spin"></span> Finish signing in in your browser… (a small window also opened; leave it open)';
  for (let i = 0; i < 100; i++) {
    await new Promise(r => setTimeout(r, 3000));
    let st = {}; try { st = await api('/api/auth/subscription/check', {}); } catch (e) {}
    if (st.signed_in) { status.textContent = 'Signed in. The work continues.'; await loadState(); return; }
  }
  status.textContent = 'Not signed in yet. Click the button to try again.'; btn.disabled = false;
}
function limitCard(ev) {
  const fmt = s => new Date(s * 1000).toLocaleTimeString([], {hour: '2-digit', minute: '2-digit'});
  const waiting = ev.status === 'waiting';
  const n = el(`<div class="card ${waiting ? 'pending' : ''}" style="${waiting ? 'border-color:var(--warn);box-shadow:0 0 0 3px var(--warnbg)' : ''}">
    <h4>⏸ Work stopped: plan usage limit reached ${waiting ? '' : statusPill(ev.status)}</h4>
    <div>Your Claude plan's ${esc((ev.label || 'usage').toLowerCase())} limit was reached, so Fred and the team stopped. ${ev.resets_at ? `It resets at <b>${fmt(ev.resets_at)}</b>.` : 'The reset time is not known.'}</div>
    ${waiting && ev.auto && ev.continue_at ? `<div class="hint" data-cd style="margin-top:4px"></div>` : ''}
    ${waiting && ev.checking && !ev.continue_at ? `<div class="hint" style="margin-top:4px">AI Team Lite looks at your plan every 15 minutes and continues by itself as soon as there is room again.</div>` : ''}
    ${waiting ? `<div class="acts"><button class="primary" data-a="go">Continue now</button>${ev.auto || ev.checking ? '<button data-a="cancel">Cancel auto-continue</button>' : ''}</div>` : ''}
    ${ev.note ? `<div class="hint">${esc(ev.note)}</div>` : ''}</div>`);
  if (waiting) {
    n.querySelector('[data-a=go]').onclick = () => api(`/api/projects/${cur}/limit-continue`, {});
    const c = n.querySelector('[data-a=cancel]'); if (c) c.onclick = () => api(`/api/projects/${cur}/limit-cancel`, {});
    const cd = n.querySelector('[data-cd]');
    if (cd) { const tick = () => { const s = Math.max(0, Math.round(ev.continue_at - Date.now() / 1000)); cd.textContent = s > 0 ? `Continues automatically in ${Math.floor(s / 3600) ? Math.floor(s / 3600) + ' h ' : ''}${Math.floor(s % 3600 / 60)} min ${s % 60} s (about 10 seconds after the reset).` : 'Continuing…'; if (s > 0 && document.body.contains(cd)) setTimeout(tick, 1000); }; setTimeout(tick, 0); }
  }
  return n;
}
function secretCard(ev) {
  const pend = ev.status === 'pending';
  const n = el(`<div class="card ${pend ? 'pending' : ''}"><h4>🔑 ${esc(ev.title)} ${statusPill(ev.status)}</h4>
    ${ev.explanation ? `<div class="doc">${md(ev.explanation)}</div>` : ''}
    ${ev.help_url ? `<div><a href="${esc(ev.help_url)}" target="_blank" rel="noopener">Open the page in your browser ↗</a></div>` : ''}
    ${pend ? `<div class="acts"><input type="password" placeholder="Paste here" autocomplete="off" style="flex:1"><button class="primary" data-a="save">Save securely</button><button data-a="skip">Skip</button></div><div class="hint">Saved in Windows Credential Manager. The AI never sees it.</div>` : ''}
  </div>`);
  if (pend) {
    const inp = n.querySelector('input');
    n.querySelector('[data-a=save]').onclick = () => { if (inp.value.trim()) respond(ev.id, {value: inp.value.trim()}, n); };
    n.querySelector('[data-a=skip]').onclick = () => respond(ev.id, {cancelled: true}, n);
    inp.onkeydown = e => { if (e.key === 'Enter') n.querySelector('[data-a=save]').click(); };
  }
  return n;
}
function folderCard(ev) {
  const pend = ev.status === 'pending';
  const n = el(`<div class="card ${pend ? 'pending' : ''}"><h4>📁 ${esc(ev.title)} ${statusPill(ev.status)}</h4>
    ${ev.explanation ? `<div class="doc">${md(ev.explanation)}</div>` : ''}
    ${pend ? `<div class="acts"><input type="text" style="flex:1" value="${esc(ev.suggested || '')}">${S?.desktop ? '<button data-a="browse">Browse…</button>' : ''}<button class="primary" data-a="ok">Use this folder</button></div>`
          : (ev.value ? `<div class="hint">Chosen: <code>${esc(ev.value)}</code></div>` : '')}
  </div>`);
  if (pend) {
    const inp = n.querySelector('input');
    const b = n.querySelector('[data-a=browse]'); if (b) b.onclick = async () => { const r = await api('/api/pick-folder', {start: inp.value}); if (r.path) inp.value = r.path; };
    n.querySelector('[data-a=ok]').onclick = () => { if (inp.value.trim()) respond(ev.id, {value: inp.value.trim()}, n); };
  }
  return n;
}
function choiceCard(ev) {
  const pend = ev.status === 'pending';
  const n = el(`<div class="card ${pend ? 'pending' : ''}"><h4>❓ ${inline(ev.title)} ${statusPill(ev.status)}</h4>
    ${pend ? `<div class="acts">${(ev.options || []).map((o, i) => `<button data-i="${i}" title="${esc((ev.hints || [])[i] || '')}">${esc(o)}</button>`).join('')}</div>
      ${(ev.hints || []).some(Boolean) ? `<ul class="hint" style="margin:4px 0;padding-left:18px">${ev.options.map((o, i) => (ev.hints[i] ? `<li><b>${esc(o)}</b>: ${esc(ev.hints[i])}</li>` : '')).join('')}</ul>` : ''}
      <div class="hint">${ev.note ? esc(ev.note) + ' ' : ''}Or type your own answer in the box below.</div>` : (ev.value ? `<div class="hint">You answered: ${esc(ev.value)}</div>` : '')}</div>`);
  if (pend) n.querySelectorAll('button').forEach(b => b.onclick = () => respond(ev.id, {value: ev.options[+b.dataset.i]}, n));
  return n;
}
function planCard(ev) {
  const pend = ev.status === 'pending';
  const its = (ev.iterations || []).filter(i => i.status !== 'done');
  const n = el(`<div class="card ${pend ? 'pending' : ''}"><h4>🗺 ${esc(ev.title || 'Plan of action')} ${statusPill(ev.status)}</h4>
    <div class="doc">${md(ev.markdown)}</div>
    ${pend && its.length ? `<div style="margin-top:8px"><b>When each iteration is finished</b><table class="mini" style="margin-top:4px">${its.map((it, i) => `<tr><td>${it.n}. ${esc(it.name)}</td><td style="width:46%">${i === its.length - 1 ? '<span class="hint">last iteration</span>' : `<select data-after="${it.n}"><option value="continue" ${it.after !== 'pause' ? 'selected' : ''}>Continue automatically</option><option value="pause" ${it.after === 'pause' ? 'selected' : ''}>Pause for my release</option></select>`}</td></tr>`).join('')}</table></div>` : ''}
    ${objectionsHtml(ev.objections)}
    ${pend ? `<div class="acts"><button class="primary" data-a="yes">Approve plan and start iteration ${((ev.iterations || []).find(i => i.status !== 'done') || {n: 1}).n}</button><button data-a="no">Request changes</button></div>
      <div data-fb hidden style="margin-top:8px"><textarea rows="3" placeholder="What should change?"></textarea><div class="acts"><button class="primary" data-a="send">Send to Fred</button></div></div>`
      : (ev.feedback ? `<div class="hint">Your feedback: ${esc(ev.feedback)}</div>` : '')}
  </div>`);
  if (pend) {
    n.querySelector('[data-a=yes]').onclick = () => { const after = {}; n.querySelectorAll('[data-after]').forEach(x => after[x.dataset.after] = x.value); respond(ev.id, {approved: true, after}, n); };
    n.querySelector('[data-a=no]').onclick = () => { n.querySelector('[data-fb]').hidden = false; n.querySelector('textarea').focus(); };
    n.querySelector('[data-a=send]').onclick = () => respond(ev.id, {approved: false, feedback: n.querySelector('textarea').value}, n);
  }
  return n;
}
function archCard(ev) {
  const pend = ev.status === 'pending';
  const n = el(`<div class="card arch ${pend ? 'pending' : ''}"><h4>🏛 ${esc(ev.title || 'Architecture')} ${statusPill(ev.status)}</h4>
    <div class="hint">Mat, the lead architect, proposes how the software will be built. Nothing is planned or built until you approve it.</div>
    <table class="dec"><tr><th>Decision</th><th>What we do</th><th>Why</th></tr>${(ev.decisions || []).map(d => `<tr><td><b>${esc(d.topic)}</b></td><td>${esc(d.decision)}</td><td class="hint">${esc(d.reason)}</td></tr>`).join('')}</table>
    ${objectionsHtml(ev.objections)}<details><summary class="hint" style="cursor:pointer">Full architecture document</summary><div class="doc">${md(ev.markdown)}</div></details>
    ${pend ? `<div class="acts"><button class="primary" data-a="yes">Approve architecture</button><button data-a="no">Request changes</button></div>
      <div data-fb hidden style="margin-top:8px"><textarea rows="3" placeholder="What should change? (e.g. refresh every hour instead)"></textarea><div class="acts"><button class="primary" data-a="send">Send to Mat</button></div></div>`
      : (ev.feedback ? `<div class="hint">Your feedback: ${esc(ev.feedback)}</div>` : '')}
  </div>`);
  if (pend) {
    n.querySelector('[data-a=yes]').onclick = () => respond(ev.id, {approved: true}, n);
    n.querySelector('[data-a=no]').onclick = () => { n.querySelector('[data-fb]').hidden = false; n.querySelector('textarea').focus(); };
    n.querySelector('[data-a=send]').onclick = () => respond(ev.id, {approved: false, feedback: n.querySelector('textarea').value}, n);
  }
  return n;
}

function objectionsHtml(objs) {
  if (!objs || !objs.length) return '';
  return `<details style="margin-top:6px"><summary class="hint" style="cursor:pointer">Devil's advocate: ${objs.length} objection(s) considered</summary><ul class="obj">${objs.map(o => `<li><b>${esc(o.objection)}</b><br>${esc(o.answer)}</li>`).join('')}</ul></details>`;
}
/* ------------------------------------------------------------------ item 79: problem first, challenge, proof */
const PROBLEM_FIELDS = [['who', 'Who is affected'], ['how_often', 'How often'], ['cost_today', 'What it costs today'], ['how_now', 'How it is done now'], ['success', 'What success looks like']];
const PROBLEM_WHY = () => S?.why?.problem || {};  // the texts come from the app (challenge.PROBLEM_WHY)
const whyHtml = t => t ? `<details class="why"><summary>Why Fred asked this</summary><div>${esc(t)}</div></details>` : '';
function problemHtml(pr) {
  pr = pr || {};
  const miss = PROBLEM_FIELDS.filter(([k]) => !(pr[k] || '').trim());
  return `${pr.statement ? `<div style="margin-bottom:4px"><b>${esc(pr.statement)}</b></div>` : ''}<table class="mini">${PROBLEM_FIELDS.map(([k, l]) => `<tr><td style="width:38%" class="hint">${l}${whyHtml(PROBLEM_WHY()[k])}</td><td>${pr[k] ? esc(pr[k]) : '<span class="hint">not known yet</span>'}</td></tr>`).join('')}</table>
    <div class="hint" style="margin-top:4px">${miss.length ? `Fred still needs: ${miss.map(m => m[1].toLowerCase()).join(', ')}.` : '✓ Complete. Fred checks the idea against it before writing requirements.'}</div>`;
}
const CH_KIND = {objection: ['🤔', 'Objection'], contradiction: ['⚖️', 'Contradiction'], assumption: ['❓', 'Assumption to confirm'], clarification: ['🔍', 'Needs clarification']};
// L68: keep the current behaviour, accept Fred's recommendation in one click, or say what to do instead
const CH_THREE = [['keep', 'Keep current behaviour'], ['recommend', "Accept Fred's recommendation"], ['other', 'Do something else']];
const CH_OPTS = {objection: CH_THREE, contradiction: CH_THREE, clarification: CH_THREE,
  assumption: [['confirm', 'Correct'], ['correct', 'Not correct']]};
const CH_WORD = {change: 'change it', keep: 'keep the current behaviour', accept: 'accept the risk', confirm: 'confirmed', correct: 'not correct',
  answer: 'answered', recommend: "accept Fred's recommendation", other: 'something else'};
function challengeCard(ev) {
  const pend = ev.status === 'pending', ans = ev.answers || {};
  const items = (ev.findings || []).map(f => {
    const [ic, label] = CH_KIND[f.kind] || CH_KIND.objection, a = ans[f.id] || {};
    const reqs = (f.requirements || []).length ? ` <span class="pill acc">${esc(f.requirements.join(', '))}</span>` : '';
    return `<div class="chf" data-f="${esc(f.id)}" data-kind="${esc(f.kind)}" style="border-top:1px solid var(--line);padding:8px 0">
      <div><span class="hint">${ic} ${label}</span>${reqs}</div>
      ${f.current ? `<div class="chcur"><b>Current behaviour:</b> ${esc(f.current)}</div>` : ''}
      <b>${esc(f.title)}</b>
      ${f.detail ? `<div class="hint">${esc(f.detail)}</div>` : ''}${f.recommendation ? `<div class="chrec">💡 <b>Fred recommends:</b> ${esc(f.recommendation)}</div>` : ''}${whyHtml(f.why)}
      ${pend ? `<div class="acts" style="margin-top:4px">${(CH_OPTS[f.kind] || CH_OPTS.objection).filter(([v]) => v !== 'recommend' || f.recommendation).map(([v, t]) => `<button type="button" data-d="${v}">${t}</button>`).join('')}</div>
        <input type="text" data-why hidden placeholder="" style="margin-top:4px">`
      : `<div class="hint" style="margin-top:2px">Your decision: <b>${esc(CH_WORD[a.decision] || 'not decided')}</b>${a.reason ? ' · “' + esc(a.reason) + '”' : ''}</div>`}</div>`;
  }).join('');
  const n = el(`<div class="card ${pend ? 'pending' : ''}"><h4>😈 Devil's advocate: ${(ev.findings || []).length} point(s) to decide ${statusPill(ev.status)}</h4>
    <div class="hint">An independent reviewer who has not seen your conversation read the problem and the requirements cold. You decide on each point; you can always overrule, and your reason is kept so the people who take this over later understand why.</div>
    ${items}
    ${pend ? `<div class="acts"><button class="primary" data-send disabled>Send my decisions to Fred</button><span class="hint" data-left></span></div>` : ''}</div>`);
  if (pend) {
    const choice = {};
    const why = {keep: 'Why keep it? (optional, kept for whoever takes the project over)', recommend: '', other: 'What should be done instead?', correct: 'What is right instead?', confirm: ''};
    const refresh = () => {
      const all = [...n.querySelectorAll('.chf')], left = all.filter(x => { const c = choice[x.dataset.f]; return !c || ((c === 'other' || c === 'correct') && !x.querySelector('[data-why]').value.trim()); }).length;
      n.querySelector('[data-send]').disabled = left > 0;
      n.querySelector('[data-left]').textContent = left ? `${left} point(s) left to decide` : 'All decided.';
    };
    n.querySelectorAll('.chf').forEach(box => {
      box.querySelectorAll('[data-d]').forEach(b => b.onclick = () => {
        choice[box.dataset.f] = b.dataset.d;
        box.querySelectorAll('[data-d]').forEach(x => x.classList.toggle('primary', x === b));
        const inp = box.querySelector('[data-why]'); inp.placeholder = why[b.dataset.d] || ''; inp.hidden = !why[b.dataset.d]; if (!inp.hidden) inp.focus();
        refresh();
      });
      box.querySelector('[data-why]').oninput = refresh;
    });
    n.querySelector('[data-send]').onclick = () => {
      const answers = {};
      n.querySelectorAll('.chf').forEach(box => answers[box.dataset.f] = {decision: choice[box.dataset.f], reason: box.querySelector('[data-why]').value.trim()});
      respond(ev.id, {answers}, n);
    };
    refresh();
  }
  return n;
}
// REQ-30 (L72): improvement ideas after an iteration, a Yes or No on each row
const sentToInbox = new Set();   // "card id/idea id" sent to the Ideas inbox (REQ-31), kept when the card is redrawn
const inboxBtn = (ev, r) => {
  if (!S?.can_manage_features) return '';
  const sent = sentToInbox.has(ev.id + '/' + r.id);
  return `<button type="button" class="to-inbox" ${sent ? 'disabled' : ''} title="Keep this idea on the Ideas page for this project">${sent ? 'In Ideas' : 'Send to Ideas'}</button>`;
};
const parkBtn = (slug, i, k) => !S?.can_manage_features ? '' : sentToInbox.has('park/' + slug + '/' + i.title)
  ? '<button type="button" class="to-inbox" disabled>In Ideas</button>'
  : `<button type="button" class="to-inbox" data-park="${k}" title="Keep this idea on the Ideas page for this project">Send to Ideas</button>`;
async function sendToInbox(b, slug, idea, key, parked = false) {   // REQ-30/31: one idea into the Ideas inbox
  const done = () => { sentToInbox.add(key); b.textContent = 'In Ideas'; b.disabled = true; };
  b.disabled = true;
  try { await api('/api/ideas/to-inbox', {slug, idea, parked}); done(); }
  catch (e) {
    if (/already in your ideas/i.test(e.message)) done();   // sent before (or typed in by hand): it is there
    else b.disabled = false;
    alertBox(e.message);
  }
}
// REQ-31: the Ideas inbox owns a row once it is dropped, acted on or sent there; the server says which ("handled")
const CARD_INBOX = new Map();   // card id -> {rows, inbox_ok} from /api/ideas/card
async function refreshIdeasCard(slug, id) {
  let d; try { d = await api('/api/ideas/card', {slug, id}); } catch (e) { d = {rows: [], inbox_ok: false}; }
  if (slug !== cur) return;
  CARD_INBOX.set(id, d); applyUpdate({id, changes: {}});
}
window.addEventListener('focus', () => items.filter(e => e.type === 'ideas' && (e.ideas || []).some(r => !r.decision))
  .forEach(e => refreshIdeasCard(cur, e.id)));   // the owner may have dropped or sent one in the Ideas page meanwhile
const HANDLED_WORDS = {dropped: 'Dropped on the Ideas page.', acted: 'Acted on from the Ideas page.', sent: 'Sent to the Ideas page: you decide there.'};
function ideasCard(ev) {
  const served = CARD_INBOX.get(ev.id), slug = cur;   // the project this card belongs to
  const handled = new Map((served?.rows || []).filter(r => r.handled).map(r => [r.id, r.handled]));   // row id -> dropped | acted | sent
  const rows = ev.ideas || [], left = rows.filter(r => !r.decision && !handled.has(r.id)).length;
  if (!served && slug && rows.some(r => !r.decision)) setTimeout(() => refreshIdeasCard(slug, ev.id));
  const body = rows.map(r => {
    const link = r.source ? ` <a href="${esc(r.source)}" target="_blank" rel="noopener noreferrer">source</a>` : '';
    const act = r.decision ? `<b>${r.decision === 'yes' ? 'Yes, do it' : 'No, not now'}</b>${r.reason ? `<div class="hint">“${esc(r.reason)}”</div>` : ''}`
      : handled.has(r.id) ? `<b>Handled in Ideas</b><div class="hint">${esc(HANDLED_WORDS[handled.get(r.id)] || HANDLED_WORDS.sent)}</div>`
      : inboxBtn(ev, r) + `<input type="text" class="idea-reason" maxlength="500" placeholder="Why? (optional)" aria-label="Reason for: ${esc(r.title)}">
         <div class="acts"><button type="button" class="primary" data-d="yes">Yes</button><button type="button" data-d="no">No</button></div>`;
    return `<tr class="idea-row" data-i="${esc(r.id)}"><td data-l="Idea"><b>${esc(r.title)}</b>${link}</td><td data-l="Why it helps">${esc(r.why || '')}</td><td data-l="Effort">${esc(r.effort || '')}</td><td class="idea-act">${act}</td></tr>`;
  }).join('');
  const n = el(`<div class="card ideas-card ${left ? 'pending' : ''}"><h4>💡 Ideas to improve the project ${statusPill(left ? 'pending' : (ev.status || 'answered'))}</h4>
    <div class="hint">Answer Yes for what you want, No for what you do not. Your answers are saved in reports/IDEAS.md.</div>
    ${served && !served.inbox_ok ? '<div class="hint" role="status" style="color:var(--warn)">The Ideas page could not be read just now, so an idea handled there may still show Yes and No here.</div>' : ''}
    <table class="ideas"><thead><tr><th>Idea</th><th>Why it helps</th><th>Effort</th><th>Your answer</th></tr></thead><tbody>${body}</tbody></table></div>`);
  n.querySelectorAll('tr.idea-row').forEach(tr => tr.querySelectorAll('[data-d]').forEach(b => b.onclick = async () => {
    tr.querySelectorAll('[data-d]').forEach(x => x.disabled = true);
    try { await api('/api/ideas/answer', {id: ev.id, idea: tr.dataset.i, decision: b.dataset.d, reason: tr.querySelector('.idea-reason').value.trim()}); }
    catch (e) {   // e.g. 409 "already handled on the Ideas page" (another tab): say so, then show the row as it is now
      tr.querySelectorAll('[data-d]').forEach(x => x.disabled = false); alertBox(e.message); refreshIdeasCard(slug, ev.id);
    }
  }));
  n.querySelectorAll('tr.idea-row .to-inbox').forEach(b => b.onclick = async () => {
    const r = rows.find(x => String(x.id) === b.closest('tr').dataset.i); if (!r) return;
    await sendToInbox(b, slug, {title: r.title, why: r.why || '', effort: r.effort || ''}, ev.id + '/' + r.id);
    refreshIdeasCard(slug, ev.id);
  });
  return n;
}
/* V2-3, V2-4: real results the owner can open and judge */
const MEETS = {yes: ['ok', '✓ meets it'], partly: ['warn', 'partly'], no: ['bad', 'does not meet it']};
function proofPill(p) { const [c, t] = MEETS[(p || {}).meets] || ['', '']; return `<span class="pill ${c}">${t}</span>`; }
function proofHtml(p) {
  p = p || {};
  const ev = p.evidence || [], inp = p.inputs || [], pics = [...inp.map(f => [f, 'What went in']), ...ev.map(f => [f, 'What came out'])].filter(([f]) => f.picture && f.file);
  const other = ev.filter(f => !(f.picture && f.file));
  return `<div class="proof" data-folder="${esc(p.folder || '')}">
    <div><b>What was run:</b> ${esc(p.what_was_run || '')}</div><div><b>What came out:</b> ${esc(p.result || '')}</div>
    ${(p.measures || []).length ? `<div class="hint">Measured: ${esc(p.measures.join(' · '))}</div>` : ''}
    ${pics.length ? `<div class="proofpics">${pics.map(([f, t]) => `<figure><img alt="${esc(t + ': ' + f.name)}" src="${fileUrl(f.file)}"><figcaption class="hint">${t}: ${esc(f.name)}</figcaption></figure>`).join('')}</div>` : ''}
    ${(p.runs || []).map(r => `<details><summary class="hint">What the program printed: ${esc(r.command)}</summary><pre>${esc(r.output || '(nothing)')}</pre></details>`).join('')}
    ${other.length ? `<div class="hint">Files: ${esc(other.map(f => f.name).join(', '))}</div>` : ''}
    ${councilLine(p.council)}
    <div class="acts"><button type="button" data-pfolder>Open the files</button></div></div>`;
}
function wireProof(n) {
  n.querySelectorAll('.proofpics img').forEach(i => i.onclick = () => lightbox(i.src));
  n.querySelectorAll('[data-pfolder]').forEach(b => b.onclick = () => api(`/api/projects/${cur}/open-folder`, {proof: b.closest('.proof').dataset.folder}).catch(e => alertBox(e.message)));
}
function hardPartCard(ev) {
  const pend = ev.status === 'pending', word = {works: ['ok', 'it works'], partly: ['warn', 'it partly works'], fails: ['bad', 'it does not work']}[ev.outcome] || ['', ''];
  const go = ev.outcome === 'works' ? 'Go: build on this' : 'Go on anyway';
  const said = {go: 'Go', change: 'Change the goal', stop: 'Stop the project'}[ev.decision];
  const n = el(`<div class="card hardpart ${pend ? 'pending' : ''}"><h4>🧗 The hardest part, tried for real <span class="pill ${word[0]}">${word[1]}</span> ${statusPill(ev.status)}</h4>
    <div><b>${esc(ev.title || '')}</b></div>${ev.check ? `<div class="hint">It works when: ${esc(ev.check)}</div>` : ''}
    ${proofHtml(ev.proof)}
    ${(ev.alternatives || []).length ? `<div style="margin-top:6px"><b>Other ways to get there</b><ul class="obj">${ev.alternatives.map(a => `<li>${esc(a.option)}${a.cost ? `<div class="hint">Cost: ${esc(a.cost)}</div>` : ''}${a.privacy ? `<div class="hint">Privacy: ${esc(a.privacy)}</div>` : ''}</li>`).join('')}</ul></div>` : ''}
    ${pend ? `<div class="hint" style="margin-top:6px">Look at the result yourself. Nothing else is built until you decide.</div>
      <textarea data-note rows="2" maxlength="4000" aria-label="Your note" placeholder="What do you think of it? (optional; say what to change if you change the goal)"></textarea>
      <div class="acts"><button ${ev.outcome === 'works' ? 'class="primary"' : ''} data-d="go">${go}</button><button ${ev.outcome === 'works' ? '' : 'class="primary"'} data-d="change">Change the goal</button><button data-d="stop">Stop the project</button></div>`
      : (said ? `<div class="hint">Your decision: <b>${said}</b>${ev.note ? ' · “' + esc(ev.note) + '”' : ''}</div>` : '')}</div>`);
  wireProof(n);
  if (pend) n.querySelectorAll('[data-d]').forEach(b => b.onclick = () => {
    if (b.dataset.d === 'stop' && !confirm('Stop this project here? Its files stay where they are.')) return;
    respond(ev.id, {decision: b.dataset.d, note: n.querySelector('[data-note]').value.trim()}, n);
  });
  return n;
}
const LEVEL = {real: ['ok', '✓ proven for real'], tested: ['warn', 'tested only'], none: ['', 'not proven']};
function reqRow(r) {
  const [c, t] = LEVEL[r.level] || LEVEL.none, p = r.record, failing = r.checks && r.checks.failing;
  const own = p && p.owner, judged = own ? `<div class="hint">You said: <b>${own.verdict === 'yes' ? 'good enough' : 'not good enough'}</b>${own.note ? ' · “' + esc(own.note) + '”' : ''}</div>` : '';
  return `<div class="reqrow" data-r="${esc(r.id)}"><div class="reqhead"><b>${esc(r.id)}</b><span class="reqtext">${esc(r.text)}</span><span class="pill ${failing ? 'bad' : c}">${failing ? 'test failing' : t}</span></div>
    ${!r.proven && p && r.why_not ? `<div class="hint">${esc(r.why_not)}</div>` : ''}
    ${p ? `<details><summary>See the proof</summary>${proofHtml(p)}${judged}
      <textarea data-note rows="2" maxlength="4000" aria-label="What is wrong with the proof of ${esc(r.id)}" placeholder="If it is not good enough: what is wrong?"></textarea>
      <div class="acts"><button data-v="yes" data-id="${esc(p.id)}">Good enough</button><button data-v="no" data-id="${esc(p.id)}">Not good enough</button></div></details>` : ''}</div>`;
}
async function renderReq() {
  const p = $('pane'), slug = cur, pr = view.project.problem || {}, ch = view.project.challenge || {};
  const hasProblem = PROBLEM_FIELDS.some(([k]) => pr[k]) || pr.statement;
  let rows = [];
  try { rows = (await api(`/api/projects/${slug}/traceability`)).rows || []; } catch (e) { rows = []; }
  if (slug !== cur || tab !== 'req') return;
  const live = rows.filter(r => r.status !== 'dropped');
  const proven = live.filter(r => r.proven).length;
  const hp = view.project.hard_part || {}, hpWord = {proving: ['acc', 'being proven'], proven: ['ok', '✓ proven for real'], overruled: ['bad', 'not proven, you went on anyway'], changing: ['warn', 'goal being changed'], stopped: ['bad', 'stopped']}[hp.status];
  const hard = hpWord ? `<div class="card" style="margin:0 0 8px"><h4>🧗 The hardest part <span class="pill ${hpWord[0]}">${hpWord[1]}</span></h4><div>${esc(hp.what || '')}</div><div class="hint">It works when: ${esc(hp.check || '')}</div></div>` : '';
  const park = (view.project.parked || []).length ? `<details style="margin-top:8px"><summary class="hint" style="cursor:pointer">🅿 ${view.project.parked.length} idea(s) parked until the hardest part is proven</summary><ul class="obj">${view.project.parked.map((i, k) => `<li>${esc(i.title)} ${parkBtn(slug, i, k)}</li>`).join('')}</ul></details>` : '';
  const proof = live.length ? `<h4 style="margin:12px 0 4px">Proven for real <span class="pill ${proven === live.length ? 'ok' : ''}">${proven} of ${live.length}</span></h4>
    <div id="proofTable">${live.map(reqRow).join('')}</div>
    <div class="hint">Proven means the app was really run with real input and you can open the result. "Tested only" means the automatic tests pass, but nobody has seen it work for real yet.</div>` : '';
  const decided = (ch.findings || []);
  const chal = decided.length ? `<details style="margin-top:10px"><summary class="hint" style="cursor:pointer">😈 Devil's advocate review (round ${ch.round || 1}): ${decided.length} point(s), ${decided.filter(f => f.decision === 'keep' || f.decision === 'accept').length} overruled by you</summary>
    <ul class="obj">${decided.map(f => `<li><b>${esc(f.title)}</b> <span class="hint">· ${esc(CH_WORD[f.decision] || 'not decided')}${f.reason ? ' · “' + esc(f.reason) + '”' : ''}</span></li>`).join('')}</ul></details>` : '';
  const prob = (hasProblem ? `<div class="card" style="margin:0 0 8px"><h4>🎯 The problem we are solving</h4>${problemHtml(pr)}</div>` : '')
    + (view.project.questions ? `<details class="card" style="margin:0 0 8px"><summary style="cursor:pointer"><b>🧭 The questions that changed your project</b></summary>${questionsHtml(view.project.questions)}</details>` : '');
  const doc = view.docs.requirements ? `<div class="doc" style="margin-top:10px">${md(view.docs.requirements)}</div>` : '';
  p.innerHTML = (prob || doc || proof || hard) ? prob + hard + proof + park + chal + doc
    : '<p class="empty">Fred first agrees with you what problem you are solving, then writes the requirements here as you talk.</p>';
  wireProof(p);
  p.querySelectorAll('[data-park]').forEach(b => b.onclick = () => {   // REQ-31: a parked idea into the Ideas inbox
    const i = view.project.parked[+b.dataset.park]; if (!i) return;
    sendToInbox(b, slug, {title: i.title, why: i.why || ''}, 'park/' + slug + '/' + i.title, true);
  });
  p.querySelectorAll('.reqrow [data-v]').forEach(b => b.onclick = async () => {
    const row = b.closest('.reqrow'), note = row.querySelector('[data-note]').value.trim();
    if (b.dataset.v === 'no' && !note) { row.querySelector('[data-note]').focus(); return; }
    row.querySelectorAll('[data-v]').forEach(x => x.disabled = true);
    try { await api(`/api/projects/${slug}/proof`, {requirement: row.dataset.r, id: b.dataset.id, verdict: b.dataset.v, note}); renderReq(); }
    catch (e) { row.querySelectorAll('[data-v]').forEach(x => x.disabled = false); alertBox(e.message); }
  });
}
function questionsHtml(q) {
  q = q || {};
  return `<table class="mini"><tr><td style="width:34%" class="hint">What you first asked for</td><td>${esc(q.first_ask || '–')}</td></tr><tr><td class="hint">What you actually need</td><td><b>${esc(q.real_need || '–')}</b></td></tr></table>
    <ol style="margin:8px 0 4px;padding-left:20px">${(q.questions || []).map(x => `<li style="margin:4px 0"><b>${esc(x.question)}</b>${x.changed ? `<div>➜ ${esc(x.changed)}</div>` : ''}${x.why ? `<div class="hint">Why it matters: ${esc(x.why)}</div>` : ''}</li>`).join('')}</ol>
    <div class="hint">Saved in your project as reports/QUESTIONS.md, with the questions to ask on your next project.</div>`;
}
function changeCard(ev) {
  const pend = ev.status === 'pending';
  const chips = (label, arr) => (arr && arr.length) ? `<div class="hint">${label}: ${esc(arr.join(', '))}</div>` : '';
  const n = el(`<div class="card ${pend ? 'pending' : ''}"><h4>🔁 Change request ${esc(ev.cr || '')}: ${esc(ev.title || '')} ${statusPill(ev.status)}</h4>
    <div class="doc">${md(ev.description || '')}</div>
    ${chips('Affects requirements', ev.affects_requirements)}${chips('Affects architecture', ev.affects_decisions)}${chips('Affects built iterations', ev.affects_iterations)}
    ${ev.effort ? `<div class="hint">Estimated effort: ${esc(ev.effort)}</div>` : ''}
    ${pend ? `<div class="acts"><button class="primary" data-a="yes">Approve change</button><button data-a="no">Reject</button><input type="text" placeholder="Optional note" style="flex:1;min-width:140px"></div>` : (ev.note ? `<div class="hint">Your note: ${esc(ev.note)}</div>` : '')}</div>`);
  if (pend) n.querySelectorAll('button').forEach(b => b.onclick = () => respond(ev.id, {approved: b.dataset.a === 'yes', note: n.querySelector('input').value}, n));
  return n;
}
/* V2-7: the council. A decision shows every position; a real result shows the votes. */
const votePill = g => `<span class="pill ${g ? 'ok' : 'bad'}">${g ? '✓ good enough' : '✗ not good enough'}</span>`;
const voteRow = v => `<div class="op"><div class="row"><span class="who">${esc(v.who)}</span><span class="hint">${esc(v.role || '')}</span><span class="sp"></span>${votePill(v.good)}</div><div>${esc(v.why || '')}</div>${v.worst && v.worst.toLowerCase() !== 'none' ? `<div class="hint">Worst flaw: ${esc(v.worst)}</div>` : ''}${v.changed ? '<div class="hint">Changed its mind after reading the others.</div>' : ''}</div>`;
const councilLine = c => !c ? '' : `<details class="councilline"><summary>🏛 The council looked at it: <b>${c.yes} of ${c.yes + c.no}</b> say good enough${c.decision ? ` · ${esc(c.decision)} after all: ${esc(c.reason || '')}` : ''}</summary>${(c.votes || []).map(voteRow).join('')}</details>`;
function councilCard(ev) {
  const working = ev.status === 'working', judge = ev.kind === 'judge', est = ev.estimate || {}, chair = ev.chairman || 'Fred';
  const op = o => `<details class="op"><summary><span class="who">${esc(o.who)}</span> <span class="hint">${esc(o.role || '')}${ev.scores && ev.scores[o.who] != null ? ' · average place ' + ev.scores[o.who] : ''}</span><div class="hint">${esc((o.answer || '').replace(/[#*_`]/g, '').replace(/\s+/g, ' ').slice(0, 170))}…</div></summary><div class="doc">${md((o.answer || '').slice(0, 3000))}</div></details>`;
  const cost = ev.cost != null ? `Cost about ${usd(ev.cost)} at API prices${est.cost != null ? ` (estimated ${usd(est.cost)})` : ''}` : est.cost != null ? `Estimated cost: about ${usd(est.cost)} at API prices` : '';
  const failed = (ev.failed || []).map(f => `<div class="hint">${esc(f.who)} could not answer${f.error ? ': ' + esc(f.error) : ''}</div>`).join('');
  const result = working ? '' : judge
    ? `${ev.votes ? `<div class="what"><b>${ev.yes} of ${ev.yes + ev.no} say good enough.</b> ${esc(ev.agreement || '')}</div>${ev.votes.map(voteRow).join('')}` : ''}`
    : `${ev.agreement ? `<div class="what"><b>${esc(ev.agreement)}</b></div>` : ''}${(ev.opinions || []).map(op).join('')}`;
  return el(`<div class="card council ${working ? 'pending' : ''}"><h4>🏛 ${judge ? 'The council looks at the result' : 'Council'} ${working ? '<span class="spin"></span>' : ev.status === 'failed' ? '<span class="pill bad">no answer</span>' : statusPill('done')}</h4>
    <div>${esc(ev.question || '')}</div>
    ${(ev.pictures || []).length ? `<div class="proofpics">${ev.pictures.map(p => `<figure><img alt="Judged picture" src="${fileUrl(p)}"></figure>`).join('')}</div>` : ''}
    <div style="margin:4px 0">${(ev.members || []).map(m => `<span class="mem">${esc(m)}${ev.roles && ev.roles[m] ? ', ' + esc(ev.roles[m]) : ''}</span>`).join('')}</div>
    ${working ? `<div class="hint">${judge ? 'Each member looks at it and votes; if they disagree they look again.' : 'They answer on their own, then review each other without knowing who wrote what.'}</div>` : ''}
    ${ev.error ? `<div class="hint">${esc(ev.error)}</div>` : ''}${result}${failed}
    ${ev.decision ? `<div class="what decided"><b>${esc(ev.decided_by || chair)} decided:</b> ${esc(ev.decision)}<div class="hint">${esc(ev.reason || '')}</div></div>` : (!working && !judge && ev.status === 'done') ? `<div class="hint">${esc(chair)} reads this and decides.</div>` : ''}
    <div class="hint">${esc(cost)}${(ev.left_out || []).length ? `${cost ? ' · ' : ''}Not asked: ${esc(ev.left_out.join(', '))}` : ''}</div>
    ${(ev.warnings || []).length ? `<div class="hint" style="color:var(--warn)">⚠ ${ev.warnings.map(esc).join(' · ')}</div>` : ''}</div>`);
}
function priorArtCard(ev) {
  const cl = c => `<span class="close ${c === 'same' ? 'same' : c === 'similar' ? 'similar' : 'different'}">${esc(c || 'different')}</span>`;
  const items = (ev.items || []).map(i => `<div class="item"><div class="row"><b>${i.url ? `<a href="${esc(i.url)}" target="_blank" rel="noopener">${esc(i.name)}</a>` : esc(i.name)}</b><span class="sp"></span>${cl(i.closeness)}</div>
    <div>${esc(i.what || '')}</div>${i.cost_licence ? `<div class="hint">${esc(i.cost_licence)}</div>` : ''}${i.reuse ? `<div class="hint">Reuse: ${esc(i.reuse)}</div>` : ''}</div>`).join('');
  return el(`<div class="card pa"><h4>🔭 Existing solutions found</h4>${items || '<div class="hint">Nothing close was found: this looks worth building.</div>'}${ev.recommendation ? `<div class="what" style="margin-top:6px"><b>Recommendation:</b> ${esc(ev.recommendation)}</div>` : ''}</div>`);
}
async function respond(id, payload, node) {
  node.querySelectorAll('button,input,textarea').forEach(x => x.disabled = true);
  try { await api('/api/respond', {id, ...payload}); }
  catch (e) { node.querySelectorAll('button,input,textarea').forEach(x => x.disabled = false); alertBox(e.message); }
}
function applyUpdate(ev) {
  const target = items.find(x => x.id === ev.id); if (!target) return;
  Object.assign(target, ev.changes || {});
  const old = $('msgs').querySelector(`[data-id="${ev.id}"]`);
  if (!old) return;
  const typed = new Map();   /* keep reasons typed in rows that are still unanswered */
  old.querySelectorAll('tr.idea-row').forEach(tr => { const r = tr.querySelector('.idea-reason'); if (r && r.value) typed.set(tr.dataset.i, r.value); });
  const fresh = renderEvent(target);
  old.replaceWith(fresh);
  fresh.querySelectorAll('tr.idea-row').forEach(tr => { const r = tr.querySelector('.idea-reason'); if (r && typed.has(tr.dataset.i)) r.value = typed.get(tr.dataset.i); });
}
/* collapse runs of activity lines into one expandable line */
function groupActivities() {
  const box = $('msgs'); const kids = [...box.children]; let run = [];
  const flush = () => {
    if (run.length > 1) {
      const d = el(`<details class="act" data-grp="1"><summary>▸ ${esc(run[run.length - 1].textContent)} <span class="hint">(+${run.length - 1} more steps)</span></summary><ul></ul></details>`);
      run.forEach(r => { const li = document.createElement('li'); li.textContent = r.textContent; d.querySelector('ul').appendChild(li); });
      run[0].before(d); run.forEach(r => r.remove());
    }
    run = [];
  };
  kids.forEach(k => { if (k.dataset && k.dataset.act) run.push(k); else flush(); }); flush();
}

/* ------------------------------------------------------------------ live events */
function connect() {
  if (es) es.close();
  es = new EventSource(`/api/stream?token=${TOKEN}&since=${lastSeq}`);
  es.onmessage = m => { const ev = JSON.parse(m.data); lastSeq = Math.max(lastSeq, ev.seq); onEvent(ev); };
  es.onopen = () => { loadState().catch(() => {}); if (cur && !notProject(cur) && typeof refreshView === 'function') refreshView(); };   // CR-11: re-read after a reconnect
  es.onerror = () => { es.close(); setTimeout(connect, 2000); };
}
let docTimer = null;
function onEvent(ev) {
  if (ev.type === 'brainjob') { onBrainJob(ev); return; }
  if (ev.type === 'project_list') { loadState(); if (ev.transient) installerDone(); return; }
  if (ev.type === 'voice' && /^test_/.test(ev.state || '')) { onMicTest(ev); return; }
  if (ev.type === 'telegram' && ev.transient) { loadState().then(() => { if ($('setDlg').open) renderPhoneBox(); }); return; }
  if (!['voice', 'team', 'docs_changed', 'activity', 'message', 'cost'].includes(ev.type)) softState();
  if (ev.type === 'usage') { loadState(); return; }
  if (ev.type === 'team' && ev.slug === cur) { if (view) view.team = ev.team; if (tab === 'team') renderTeam(); return; }
  if (ev.type === 'tests_changed' && ev.slug === cur) { markSide(); if (tab === 'tests') renderSide(); return; }
  if (ev.slug !== cur) { if (ev.type === 'busy') loadState(); return; }
  if (ev.type === 'busy') { setBusy(ev.value); if (!ev.value) { refreshView(); autoListen(); } loadState(); return; }
  if (ev.type === 'docs_changed') { markSide(); clearTimeout(docTimer); docTimer = setTimeout(refreshDocs, 400); return; }
  if (ev.type === 'cost') { if (view) view.project.cost_usd = ev.usd; renderCost(view?.project); return; }
  if (ev.type === 'voice') { onVoice(ev); return; }
  if (ev.type === 'update') { applyUpdate(ev); return; }
  if (!view) { early.push(ev); return; }  // still loading this project: open() adds it after the history
  if (items.some(x => x.seq === ev.seq && x.ts === ev.ts)) return;  // a true duplicate: same number and same moment (L26)
  items.push(ev); $('msgs').querySelector('.typing')?.remove();
  $('msgs').appendChild(renderEvent(ev)); groupActivities();
  if (busy) $('msgs').appendChild(typingEl());
  if (ev.type === 'screenshot' && tab === 'shots') renderSide();
  if (['setup_done', 'plan', 'iteration', 'handoff', 'architecture', 'release_wait'].includes(ev.type)) { loadState(); refreshDocs(); markSide(); }
  scrollDown(['approval', 'secret', 'folder', 'plan', 'choice', 'limit', 'signin', 'wentback', 'architecture', 'handoff', 'change', 'council', 'prior_art', 'challenge', 'ideas', 'hardpart', 'stuck'].includes(ev.type));
  trimChat();
}
async function refreshView() { if (!cur) return; try { view = await api('/api/projects/' + cur); renderHeader(); renderSide(); } catch (e) {} }
async function refreshDocs() { await refreshView(); }

/* L9 + L15: a mini chart of the last 30 minutes and the plan's room left, next to the working indicator */
let SPARK = '', sparkTimer = null;
function typingEl() { return el(`<div class="typing"><span class="spin"></span> ${leadName()} is working…<span class="spark">${SPARK}</span></div>`); }
async function refreshSpark() {
  if (!busy || !cur || notProject(cur)) { SPARK = ''; return; }
  let a; try { a = await api(`/api/projects/${cur}/activity`); } catch (e) { return; }
  const m = a.minutes.slice(-30), max = Math.max(1, ...m), w = 90, hh = 16, bw = w / 30;
  const bars = m.map((v, i) => v ? `<rect x="${(i * bw).toFixed(1)}" y="${(hh - Math.max(1.5, hh * v / max)).toFixed(1)}" width="${(bw - 0.6).toFixed(1)}" height="${Math.max(1.5, hh * v / max).toFixed(1)}" rx="1" fill="var(--accent)"/>` : '').join('');
  const room = (a.headroom || []).find(h => h.kind === 'five_hour' && h.percent != null);
  SPARK = `<svg width="${w}" height="${hh}" viewBox="0 0 ${w} ${hh}" role="img" aria-label="Tokens per minute, last 30 minutes"><title>Tokens per minute, last 30 minutes (${fmtTok(m.reduce((x, y) => x + y, 0))} tokens)</title><line x1="0" x2="${w}" y1="${hh - 0.5}" y2="${hh - 0.5}" stroke="var(--line)"/>${bars}</svg>`
    + (room ? `<span title="Your Claude plan: 5-hour limit">· ${Math.round(room.left)}% of the 5-hour limit left</span>` : '');
  const t = $('msgs').querySelector('.typing .spark'); if (t) t.innerHTML = SPARK;
}
let busy = false;
function setBusy(v) {
  busy = !!v; $('stopBtn').hidden = !busy; $('sendBtn').disabled = !cur;
  clearInterval(sparkTimer); if (busy) { refreshSpark(); sparkTimer = setInterval(refreshSpark, 30000); } else SPARK = '';
  $('msgs').querySelector('.typing')?.remove();
  if (busy) { $('msgs').appendChild(typingEl()); scrollDown(); }
  $('status').textContent = '';
}
