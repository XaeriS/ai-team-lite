/* AI Team Lite - the Ideas page (REQ-31, CR-14; was "Requested features", item 51). Loaded after screens.js. */
const IDEA_STATUS = {inbox: 'New', reviewed: 'Reviewed', acted: 'Acted on', 'not-now': 'Not now', dropped: 'Dropped'};
const IDEA_SOURCE = {me: 'Mine', feedback: 'Feedback', imported: 'Imported'};
let IDEAS = {items: [], targets: [], allowed: {}, manage: false};
const ideaMsg = (text, bad) => { $('ideaMsg').textContent = text; $('ideaMsg').style.color = bad ? 'var(--bad)' : 'var(--ok)'; };
const IDEA_REC = {'do-it': 'Do it', simpler: 'A simpler way', drop: 'Drop it'};
const ideaAdvice = c => !c ? '' : typeof c === 'string' ? c
  : [IDEA_REC[c.recommendation] || c.recommendation || c.verdict, c.text || c.summary].filter(Boolean).join(': ');
const targetOptions = withApp => [...(withApp ? [['ai-team-lite', 'AI Team Lite']] : []),
  ...IDEAS.targets.map(t => [t.id, t.name]), ['new', 'New project']].map(([v, n]) => `<option value="${esc(v)}">${esc(n)}</option>`).join('');
function fillTargets() {
  const html = targetOptions(true);
  const keep = (id, first) => { const old = $(id).value; $(id).innerHTML = first + html; if ([...$(id).options].some(o => o.value === old)) $(id).value = old; };
  keep('ideaTarget', ''); keep('fltTarget', '<option value="">All projects</option>');
}
function relinkPicker(i) {   // REQ-31: its project was deleted; the owner picks where it goes now (never automatic)
  return `<label class="hint" for="relink-${esc(i.id)}">Link it to</label>
    <select id="relink-${esc(i.id)}" data-relink>${targetOptions(false)}</select><button type="button" data-act="relink">Link</button>`;
}
// council ee782c19: action -> its button, in display order; which ones a row shows comes from the server's table
const IDEA_BTN = {
  relink: i => i.target_missing ? relinkPicker(i) : '',
  act: i => i.target_missing ? '' : '<button type="button" class="primary" data-act="act" title="Starts the work: a new project, or a change request on its project that you approve on the usual card">Act on it</button>',
  review: i => `<button type="button" data-act="review" title="Fred challenges this idea in the Ideas chat and recommends what to do">${i.challenge ? 'Review again' : 'Review'}</button>`,
  restore: () => '<button type="button" data-act="inbox" title="Put this idea back in the inbox">Restore</button>',
  'not-now': () => '<button type="button" data-act="not-now">Not now</button>',
  drop: () => '<button type="button" class="danger" data-act="drop">Drop</button>',
};
const ideaCan = i => new Set(IDEAS.allowed[i.status] || []);
function ideaDate(i) {   // REQ-31: the day it was saved, local and plain; an old item without a date shows nothing
  const t = Number(i.created), d = new Date(t * 1000);
  if (!Number.isFinite(t) || t <= 0 || isNaN(d)) return '';
  const day = d.toLocaleDateString('en-GB', {day: 'numeric', month: 'short', year: 'numeric'});
  const iso = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  return `<time class="hint idea-date" datetime="${iso}">Added ${esc(day)}</time>`;
}
function ideaRow(i) {
  const where = i.target_missing ? '<span class="pill warn" title="The project this idea was for is no longer in AI Team Lite">Project not found</span>'
    : `<span class="pill acc">${esc(i.target_name)}</span>`;
  const advice = ideaAdvice(i.challenge), can = ideaCan(i);
  const btns = Object.entries(IDEA_BTN).filter(([a]) => can.has(a)).map(([, b]) => b(i)).join('');
  const acts = IDEAS.manage && btns ? `<div class="row" style="margin-top:5px">${btns}</div>` : '';
  return `<div class="idea" data-id="${esc(i.id)}">
    <div class="row"><b>${esc(i.title)}</b>${where}<span class="pill">${esc(IDEA_SOURCE[i.source] || i.source)}${i.author ? ' · ' + esc(i.author) : ''}</span>
      <span class="pill${i.status === 'dropped' ? ' bad' : i.status === 'inbox' ? ' warn' : ''}">${esc(IDEA_STATUS[i.status] || i.status)}</span>${ideaDate(i)}</div>
    ${i.body ? `<div class="hint" style="white-space:pre-wrap;margin:3px 0">${esc(i.body)}</div>` : ''}
    ${advice ? `<div class="hint" style="margin:3px 0"><b>Fred recommends:</b> ${esc(advice)}</div>` : ''}
    ${i.status === 'dropped' && i.reason ? `<div class="hint" style="color:var(--bad)">Reason: ${esc(i.reason)}</div>` : ''}
    ${i.status === 'acted' && i.outcome ? `<div class="hint idea-outcome"><b>Done:</b> ${esc(i.outcome)}.</div>` : ''}
    ${i.status !== 'acted' && i.act_waiting ? `<div class="hint idea-waiting" role="status" style="color:var(--warn)"><b>Waiting:</b> sent to Fred in ${esc(i.act_waiting.project)}, it starts when he is free there. If you stopped that project or closed the app before it started, press Act on it again.</div>` : ''}
    ${IDEAS.manage && i.needs_plan && can.has('act') ?'<div class="hint idea-noplan">No approved plan yet: Fred will add it to the requirements instead of a change request.</div>' : ''}
    ${acts}</div>`;
}
function showIdeas() {
  const t = $('fltTarget').value, s = $('fltStatus').value, src = $('fltSource').value;
  const shown = IDEAS.items.filter(i => (!t || i.target === t) && (!s || i.status === s) && (!src || i.source === src));
  $('ideaList').innerHTML = shown.length ? shown.map(ideaRow).join('')
    : `<p class="hint">${IDEAS.items.length ? 'No idea matches these filters.' : 'No ideas yet. Write one above.'}</p>`;
  $('ideaList').querySelectorAll('.idea').forEach(row => row.querySelectorAll('[data-act]').forEach(b => b.onclick = () => {
    const it = IDEAS.items.find(x => x.id === row.dataset.id); if (!it) return;
    if (b.dataset.act === 'drop') return openDrop(it);
    if (b.dataset.act === 'review') return reviewIdea(it, b);
    if (b.dataset.act === 'act') return actOnIdea(it, b);
    if (b.dataset.act === 'relink') return relinkIdea(it, row.querySelector('[data-relink]').value, b);
    setIdeaStatus(it.id, b.dataset.act, '');
  }));
}
async function renderIdeas() {
  let d; try { d = await api('/api/features'); } catch (e) { $('ideaList').innerHTML = '<p class="hint">Could not load the ideas. Try again in a moment.</p>'; return; }
  IDEAS = {items: d.items || [], targets: d.targets || [], allowed: d.allowed || {}, manage: !!d.can_manage};
  $('featImport').hidden = !d.is_owner;
  $('ideasChat').hidden = !IDEAS.manage;
  $('ideaAddBox').hidden = !IDEAS.manage;   // people using a shared copy suggest ideas with "Send feedback"
  $('featIntro').textContent = IDEAS.manage
    ? 'Your ideas, and feedback from people using the app, for AI Team Lite or any of your projects. Nothing is lost: put one aside with "Not now", or drop it with a reason.'
    : 'Ideas the author is keeping, and the ones dropped (with the reason). Use "Send feedback" to suggest your own.';
  fillTargets(); showIdeas();
}
async function refreshIdeas() { await renderIdeas(); loadState(); }   // the list, then the sidebar counts
async function openIdeasChat() { $('ideasPage').close(); await open('ideas'); }   // REQ-31: Fred's own Ideas chat
async function reviewIdea(it, btn) {   // the only moment an idea reaches Fred (plan usage starts here)
  btn.disabled = true; ideaMsg('');
  try { await api('/api/features/review', {id: it.id}); await openIdeasChat(); }
  catch (e) { ideaMsg(e.message, true); btn.disabled = false; }
}
async function actOnIdea(it, btn) {   // a new project, or a change request on its project; then open that chat
  btn.disabled = true; ideaMsg('');
  try { const r = await api('/api/features/act', {id: it.id}); await loadState(); $('ideasPage').close(); await open(r.slug); }
  catch (e) { ideaMsg(e.message, true); btn.disabled = false; await renderIdeas(); }
}
async function relinkIdea(it, target, btn) {
  btn.disabled = true; ideaMsg('');
  try { await api('/api/features/relink', {id: it.id, target}); ideaMsg('Linked.'); await refreshIdeas(); }
  catch (e) { ideaMsg(e.message, true); btn.disabled = false; }
}
async function setIdeaStatus(id, status, reason) {
  try { await api('/api/features/status', {id, status, reason}); await refreshIdeas(); }
  catch (e) { ideaMsg(e.message, true); await renderIdeas(); }   // refused (e.g. acted on in another tab): show it as it is now
}
let DROP_ID = '';
function openDrop(it) {
  DROP_ID = it.id; $('dropWhat').textContent = it.title; $('dropReason').value = ''; $('dropMsg').textContent = '';
  $('dropDlg').showModal(); $('dropReason').focus();
}
$('dropOk').onclick = async () => {
  const reason = $('dropReason').value.trim();
  if (!reason) { $('dropMsg').textContent = 'A reason is needed: write in a few words why you drop this idea.'; $('dropReason').focus(); return; }
  $('dropOk').disabled = true;
  try { await api('/api/features/status', {id: DROP_ID, status: 'dropped', reason}); $('dropDlg').close(); await refreshIdeas(); }
  catch (e) { $('dropMsg').textContent = e.message; renderIdeas(); }
  $('dropOk').disabled = false;
};
$('dropReason').addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); $('dropOk').click(); } });   // Enter drops, never "Keep it"
$('ideaAdd').onclick = async () => {
  const title = $('ideaTitle').value.trim();
  if (!title) { ideaMsg('Please write the idea in a few words.', true); $('ideaTitle').focus(); return; }
  $('ideaAdd').disabled = true; ideaMsg('');
  try {
    await api('/api/features/add', {title, body: $('ideaBody').value, target: $('ideaTarget').value});
    $('ideaTitle').value = ''; $('ideaBody').value = ''; ideaMsg('Added.');
    await refreshIdeas();
  } catch (e) { ideaMsg(e.message, true); }
  $('ideaAdd').disabled = false;
};
$('ideaTitle').addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); $('ideaAdd').click(); } });
['fltTarget', 'fltStatus', 'fltSource'].forEach(id => $(id).onchange = showIdeas);
$('ideasBtn').onclick = async () => { $('ideaMsg').textContent = ''; await renderIdeas(); $('ideasPage').showModal(); $('ideaTitle').focus(); };
$('ideasChat').onclick = openIdeasChat;
$('featImport').onclick = async () => {
  $('featImport').disabled = true;
  try { const r = await api('/api/features/import', {}); alertBox(r.added ? `${r.added} new idea(s) imported.` : 'No new feedback to import.', true); await refreshIdeas(); }
  catch (e) { alertBox(e.message); }
  $('featImport').disabled = false;
};
