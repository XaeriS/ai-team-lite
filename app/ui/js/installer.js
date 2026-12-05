/* CR-6: the "Generate the installer" button in the project header. */
const INST = {seq: 0};
function paintInstaller(st) {
  const b = $('installerBtn'), slug = view?.project?.slug;
  if (!slug || slug === 'setup' || !st) { b.hidden = true; return; }
  b.hidden = false;
  if (st.installing) { b.disabled = true; b.textContent = 'Building...'; b.title = 'The installer is being made. The chat tells you when it is ready.'; return; }
  b.textContent = 'Generate the installer';
  b.disabled = !st.enabled;
  b.title = st.enabled ? 'Build the Windows installer for this project on this PC and save it in your installers folder'
    : 'Not ready yet: ' + st.missing.join('; ') + '.';
}
async function refreshInstaller() {
  const slug = view?.project?.slug, n = ++INST.seq;
  if (!slug || slug === 'setup') { $('installerBtn').hidden = true; return; }
  try {
    const st = await api(`/api/projects/${slug}/installer-state`);
    if (n === INST.seq && view?.project?.slug === slug) paintInstaller(st);
  } catch (e) { if (n === INST.seq) $('installerBtn').hidden = true; }
}
$('installerBtn').onclick = async () => {
  const slug = view?.project?.slug; if (!slug) return;
  $('installerBtn').disabled = true;   // until the server's state says what is going on
  try { await api(`/api/projects/${slug}/installer`, {}); }
  catch (e) { if (!/already being made/.test(e.message)) alertBox(e.message); }
  refreshInstaller();
};
function installerDone() { refreshInstaller(); }   // the button follows the server's "installing" field, nothing is cleared here
