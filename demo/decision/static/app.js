'use strict';
const $ = id => document.getElementById(id);
let presets = [], selected = null, uploadData = null, hasImage = false, questions = [], last = null, busy = false, maxImageBytes = 8 * 1024 * 1024, publicModel = 'wepocket-1.0-4b';
let uploadedURL = null, activeController = null, uploadGeneration = 0, readingImage = false;
function cancelUpload() {
  uploadGeneration += 1; readingImage = false;
  $('run').disabled = busy;
}
const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = text; return n; };
const error = message => { $('error').textContent = message; $('error').hidden = !message; };
function dirty() {
  if (last) { $('result-state').textContent = 'Inputs changed · run again to update'; $('result-state').className = 'result-state stale'; }
  document.querySelectorAll('.preset').forEach(n => n.classList.remove('active'));
}
function syncCount() {
  $('question-count').textContent = questions.length > 1 ? `${questions.length} questions` : '';
  $('add-question').disabled = busy || questions.length >= 12;
}
function showImage(src, name) {
  hasImage = !!src;
  document.querySelector('.input-panel').classList.toggle('has-image', hasImage);
  $('image-controls').hidden = !src;
  $('preview').hidden = !src; $('no-image').hidden = !!src;
  $('enlarge').hidden = !src; $('remove-image').hidden = !src;
  if (src) { $('preview').src = src; $('full-image').src = src; }
  else { $('preview').removeAttribute('src'); $('full-image').removeAttribute('src'); }
  $('image-name').textContent = name;
}
function selectPreset(p) {
  cancelUpload();
  selected = p; uploadData = null;
  if (uploadedURL) { URL.revokeObjectURL(uploadedURL); uploadedURL = null; }
  $('upload').value = '';
  questions = Object.entries(p.request.questions).map(([id, q]) => Object.assign({id}, structuredClone(q)));
  const state = p.request.state;
  $('state').value = typeof state === 'string' ? state : state && typeof state.task === 'string' && Object.keys(state).length === 1 ? state.task : JSON.stringify(state);
  showImage(`/media/${encodeURIComponent(p.file)}`, p.source);
  dirty(); renderQuestions(); error('');
  document.querySelectorAll('.preset').forEach(n => n.classList.toggle('active', n.dataset.id === p.id));
}
function resetInputs() {
  cancelUpload();
  selected = null; uploadData = null;
  if (uploadedURL) { URL.revokeObjectURL(uploadedURL); uploadedURL = null; }
  $('upload').value = ''; $('state').value = '';
  questions = [{id: 'answer', type: 'noul', instructions: ''}];
  last = null; $('results').replaceChildren(); $('metrics').replaceChildren();
  $('metrics').hidden = true; $('raw-details').hidden = true; $('raw').textContent = '';
  $('download').disabled = true; $('summary-time').textContent = '';
  $('technical').open = false;
  $('result-state').textContent = 'Your answer will appear here.'; $('result-state').className = 'result-state';
  showImage(null, ''); dirty(); renderQuestions(); error('');
}
function renderQuestions() {
  $('questions').replaceChildren();
  questions.forEach((q, index) => {
    const card = el('div', 'question');
    if (questions.length > 1) {
      const top = el('div', 'question-label'); top.append(el('span', '', `Question ${index + 1}`));
      const remove = el('button', 'text-button', 'Remove');
      remove.onclick = () => { questions.splice(index, 1); dirty(); renderQuestions(); };
      top.append(remove); card.append(top);
    }
    const prompt = el('textarea'); prompt.id = `prompt-${index}`; prompt.rows = 2; prompt.value = q.instructions || '';
    prompt.setAttribute('aria-label', `Question ${index + 1}`); prompt.placeholder = 'What would you like to decide?';
    prompt.oninput = () => { q.instructions = prompt.value; dirty(); };
    card.append(prompt);
    const options = el('details', 'question-options'); options.open = !!q._editing;
    const description = q.type === 'noul' ? 'Yes / no' : q.type === 'score' ? `Score · ${q.criteria.length} levels` : `Choose from ${Object.keys(q.criteria).length} answers`;
    options.append(el('summary', '', `${description} · Edit`));
    options.ontoggle = () => { q._editing = options.open; };
    const format = el('div', 'format-row'); format.append(el('span', '', 'Answer format'));
    const type = el('select'); type.setAttribute('aria-label', `Question ${index + 1} type`);
    [['choice', 'Choice'], ['noul', 'Yes / no'], ['score', 'Score']].forEach(([value, name]) => { const opt = el('option', '', name); opt.value = value; type.append(opt); });
    type.value = q.type;
    type.onchange = () => { q.type = type.value; q._editing = true; q.criteria = q.type === 'score' ? ['Low', 'Medium', 'High'] : q.type === 'choice' ? {A: 'Option A', B: 'Option B'} : undefined; dirty(); renderQuestions(); };
    format.append(type); options.append(format);
    if (q.type !== 'noul') {
      const entries = q.type === 'score' ? q.criteria.map((value, i) => [String(i), value]) : Object.entries(q.criteria);
      entries.forEach(([key, value]) => {
        const row = el('div', 'option'); const field = el('textarea'); field.rows = 2; field.value = value; field.setAttribute('aria-label', `Question ${index + 1}, option ${key}`);
        field.oninput = () => { q.criteria[key] = field.value; field.style.height = 'auto'; field.style.height = Math.min(140, field.scrollHeight) + 'px'; dirty(); };
        const rm = el('button', 'remove-option', '×'); rm.setAttribute('aria-label', `Remove option ${key}`); rm.disabled = entries.length <= 2;
        rm.onclick = () => { if (q.type === 'score') q.criteria.splice(Number(key), 1); else delete q.criteria[key]; dirty(); renderQuestions(); };
        row.append(el('span', 'option-key', key), field, rm); options.append(row);
      });
      const add = el('button', 'text-button', '+ Add option'); add.disabled = entries.length >= 12;
      add.onclick = () => {
        if (q.type === 'score') q.criteria.push(`Level ${q.criteria.length}`);
        else { const key = 'ABCDEFGHIJKL'.split('').find(k => !(k in q.criteria)); q.criteria[key] = ''; }
        dirty(); renderQuestions();
      };
      options.append(add);
    } else options.append(el('p', 'hint', 'Returns the probability of Yes. No answer choices are needed.'));
    card.append(options);
    $('questions').append(card);
  });
  syncCount();
  requestAnimationFrame(() => document.querySelectorAll('.option textarea').forEach(n => { n.style.height = 'auto'; n.style.height = Math.min(140, n.scrollHeight) + 'px'; }));
}
function buildRequest() {
  let state = $('state').value;
  if (selected && typeof selected.request.state === 'object' && selected.request.state !== null && Object.keys(selected.request.state).length === 1 && state === selected.request.state.task) state = structuredClone(selected.request.state);
  const qs = {};
  for (const q of questions) {
    if (!q.instructions.trim()) throw new Error('Enter instructions for every question.');
    const entry = {type: q.type, instructions: q.instructions};
    if (q.type !== 'noul') {
      const vals = Object.values(q.criteria);
      if (vals.length < 2 || vals.some(v => !v.trim())) throw new Error('Fill in at least two nonempty options for every choice or score question.');
      entry.criteria = structuredClone(q.criteria);
    }
    qs[q.id] = entry;
  }
  return {model: publicModel, state, questions: qs};
}
function renderResults(data, request) {
  const response = data.response; $('results').replaceChildren();
  for (const [id, answer] of Object.entries(response.answers)) {
    const q = request.questions[id]; const logits = response.decision.logits[id];
    const max = Math.max(...logits.logits); const weights = logits.logits.map(x => Math.exp(x - max)); const sum = weights.reduce((a, b) => a + b, 0); const probs = weights.map(x => x / sum);
    const label = key => q.type === 'noul' ? (key === 'true' ? 'True' : 'False') : q.type === 'score' ? q.criteria[Number(key)] : q.criteria[key];
    const best = probs.indexOf(Math.max(...probs));
    const chosen = answer.type === 'choice' ? label(answer.choice) : answer.type === 'noul' ? (answer.noul >= .5 ? 'Yes' : 'No') : `${answer.score.toFixed(2)} / ${q.criteria.length - 1}`;
    const card = el('article', 'decision');
    if (Object.keys(response.answers).length > 1) card.append(el('h3', '', q.instructions));
    card.append(el('div', 'answer', chosen));
    card.append(el('div', 'confidence', answer.type === 'noul' ? `P(true) ${(answer.noul * 100).toFixed(2)}%` : answer.type === 'score' ? 'Expected score across the ordered levels' : `Selected option · ${(answer.confidence * 100).toFixed(2)}%`));
    const distribution = el('details', 'probabilities'); distribution.append(el('summary', '', 'All answer probabilities'));
    logits.options.forEach((key, i) => {
      const row = el('div', `prob-row${i === best ? ' winner' : ''}`); const title = el('div', 'prob-label');
      title.append(el('span', '', `${q.type === 'noul' ? '' : key + ' · '}${label(key)}`), el('span', '', `${(probs[i] * 100).toFixed(2)}%`));
      const track = el('div', 'track'); const fill = el('div', 'fill'); fill.style.width = `${probs[i] * 100}%`; track.append(fill); row.append(title, track); distribution.append(row);
    });
    if (data.reference && id in data.reference && label(data.reference[id]) !== undefined) distribution.append(el('div', 'reference', `Dataset reference: ${label(data.reference[id])}`));
    card.append(distribution);
    $('results').append(card);
  }
  const tm = response.decision.timing;
  $('summary-time').textContent = `${(tm.total_ms / 1000).toFixed(2)} s`;
  $('metrics').replaceChildren(); const grid = el('div', 'metrics-grid');
  [['Inference', `${(tm.total_ms / 1000).toFixed(2)} s`], ['Tokens / slices', `${tm.tokens} / ${tm.slices}`], ['Vision encoder', `${tm.vit_ms.toFixed(0)} ms`], ['Prefill', `${tm.prefill_ms.toFixed(0)} ms`], ['Decision head', `${tm.head_ms.toFixed(0)} ms`], ['Image / encoding', `${(tm.image_prep_ms + tm.encode_ms).toFixed(0)} ms`]].forEach(([name, value]) => { const cell = el('div', 'metric'); cell.append(el('span', '', name), el('strong', '', value)); grid.append(cell); });
  $('metrics').append(grid); $('metrics').hidden = false;
  $('raw').textContent = JSON.stringify(Object.assign({request}, data), null, 2); $('raw-details').hidden = false;
  $('result-state').textContent = 'Complete'; $('result-state').className = 'result-state success'; $('download').disabled = false;
}
function setBusy(value) {
  busy = value;
  document.querySelectorAll('.input-panel input,.input-panel button,.input-panel textarea,.question-panel button,.question-panel textarea,.question-panel select').forEach(n => n.disabled = value);
  $('run').disabled = value; $('run').textContent = value ? 'Running…' : 'Run decision →';
  if (!value) renderQuestions();
}
async function run() {
  if (readingImage) { error('Wait for the image to finish loading.'); return; }
  error(''); let request;
  try { request = buildRequest(); } catch (e) { error(`Check the question configuration: ${e.message}`); return; }
  setBusy(true); const start = performance.now();
  $('result-state').textContent = 'Running on the device…'; $('result-state').className = 'result-state';
  const timer = setInterval(() => $('elapsed').textContent = `${((performance.now() - start) / 1000).toFixed(1)} s elapsed`, 100);
  activeController = new AbortController();
  const timeout = setTimeout(() => activeController.abort(), 180000);
  try {
    const body = {request};
    if (hasImage) { if (uploadData !== null) body.image_base64 = uploadData; else body.preset_id = selected.id; }
    const res = await fetch('/api/run', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body), signal: activeController.signal});
    const data = await res.json(); if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
    last = Object.assign({request}, data); renderResults(data, request);
  } catch (e) {
    error(e.name === 'AbortError' ? 'The request timed out. The device may still be finishing it; wait before retrying.' : e.message);
    $('result-state').textContent = last ? 'Request failed · previous results are out of date' : 'No result · request failed'; $('result-state').className = 'result-state stale';
  } finally { clearInterval(timer); clearTimeout(timeout); activeController = null; $('elapsed').textContent = ''; setBusy(false); }
}
$('state').oninput = dirty;
$('upload-button').onclick = () => $('upload').click();
$('no-image').onclick = () => $('upload').click();
$('reset').onclick = resetInputs;
$('remove-image').onclick = () => { cancelUpload(); uploadData = null; $('upload').value = ''; if (uploadedURL) { URL.revokeObjectURL(uploadedURL); uploadedURL = null; } showImage(null, 'No image · text-only'); dirty(); };
$('add-question').onclick = () => { const id = `q_${Date.now()}_${questions.length}`; questions.push({id, type: 'noul', instructions: ''}); dirty(); renderQuestions(); $('questions').lastElementChild.querySelector('textarea').focus(); };
$('run').onclick = run;
$('upload').onchange = async () => {
  const file = $('upload').files[0]; if (!file) return;
  const generation = ++uploadGeneration;
  readingImage = false; $('run').disabled = busy;
  error('');
  if (!['image/jpeg', 'image/png'].includes(file.type) || file.size > maxImageBytes) { error(`Choose a JPEG or PNG image up to ${Math.round(maxImageBytes / (1024 * 1024))} MiB.`); $('upload').value = ''; return; }
  readingImage = true; $('run').disabled = true;
  try {
    const data = await new Promise((resolve, reject) => { const reader = new FileReader(); reader.onload = () => resolve(reader.result.split(',')[1]); reader.onerror = () => reject(new Error('Could not read this image.')); reader.readAsDataURL(file); });
    if (generation !== uploadGeneration) return;
    uploadData = data;
    if (uploadedURL) URL.revokeObjectURL(uploadedURL); uploadedURL = URL.createObjectURL(file);
    showImage(uploadedURL, file.name); dirty();
  } catch (e) { if (generation === uploadGeneration) error(e.message); }
  finally { if (generation === uploadGeneration) { readingImage = false; $('run').disabled = busy; } }
};
$('enlarge').onclick = () => $('image-dialog').showModal();
$('close-image').onclick = () => $('image-dialog').close();
$('download').onclick = () => { if (!last) return; const url = URL.createObjectURL(new Blob([JSON.stringify(last, null, 2)], {type: 'application/json'})); const a = el('a'); a.href = url; a.download = 'decision-studio.json'; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000); };
async function init() {
  try {
    const [infoRes, presetRes] = await Promise.all([fetch('/api/info'), fetch('/api/presets')]);
    if (!infoRes.ok || !presetRes.ok) throw new Error('The demo server is unavailable.');
    const info = await infoRes.json(); presets = await presetRes.json();
    if (typeof info.max_image_bytes === 'number' && info.max_image_bytes > 0) maxImageBytes = info.max_image_bytes;
    if (typeof info.model === 'string' && info.model) publicModel = info.model;
    if (typeof info.context_length === 'number' && info.context_length > 0 && $('context-hint')) {
      $('context-hint').textContent = `Each question runs sequentially against the current state. The context limit is ${info.context_length} tokens; long State text may be truncated.`;
    }
    const names = ['Skiing', 'Sandwich', 'Food web'];
    for (const [i, p] of presets.entries()) { const button = el('button', 'preset', names[i] || p.subtitle); button.dataset.id = p.id; button.title = `Load template: ${p.subtitle}`; button.onclick = () => selectPreset(p); $('presets').append(button); }
    resetInputs(); $('run').disabled = false;
    $('connection').textContent = 'Device ready'; $('connection').className = 'status ready';
  } catch (e) { $('connection').textContent = 'Device unavailable'; error(e.message + ' Refresh after the server is ready.'); }
}
init();
