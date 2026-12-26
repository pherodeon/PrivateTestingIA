// Collage — interfaz web (sin dependencias ni paso de compilación).
// Pantallas: proyectos, nuevo/importar, configuración, vista general y editor de página.

// ======================================================================= utilidades
const $ = (sel, root = document) => root.querySelector(sel);
const app = $('#app');

function h(tag, attrs = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2).toLowerCase(), v);
    else if (k === 'class') el.className = v;
    else if (k === 'style') el.style.cssText = v;
    else if (k === 'html') el.innerHTML = v; // solo para iconos internos
    else if (k === 'value') el.value = v;
    else if (v === true) el.setAttribute(k, '');
    else el.setAttribute(k, v);
  }
  for (const kid of kids.flat(Infinity)) {
    if (kid == null || kid === false) continue;
    el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  }
  return el;
}

const ICON = {
  back: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M15 18l-6-6 6-6"/></svg>',
  next: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 18l6-6-6-6"/></svg>',
  undo: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 14L4 9l5-5"/><path d="M4 9h10a6 6 0 010 12h-3"/></svg>',
  redo: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M15 14l5-5-5-5"/><path d="M20 9H10a6 6 0 000 12h3"/></svg>',
  lock: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 018 0v4"/></svg>',
  grid: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="8" height="10" rx="1"/><rect x="13" y="3" width="8" height="6" rx="1"/><rect x="13" y="11" width="8" height="10" rx="1"/><rect x="3" y="15" width="8" height="6" rx="1"/></svg>',
  more: '<svg viewBox="0 0 24 24" fill="currentColor"><circle cx="5" cy="12" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="19" cy="12" r="2"/></svg>',
  pages: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="4" y="3" width="12" height="15" rx="1"/><path d="M8 21h11a1 1 0 001-1V7"/></svg>',
  home: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></svg>',
};
const icon = (name) => h('span', { html: ICON[name], style: 'display:inline-flex' });

function toast(msg, kind = '') {
  const t = h('div', { class: `toast ${kind}` }, msg);
  $('#toasts').append(t);
  setTimeout(() => t.remove(), kind === 'err' ? 6000 : 3000);
}

async function api(method, url, body, { raw = false } = {}) {
  const opt = { method, headers: {} };
  if (body instanceof FormData) opt.body = body;
  else if (body !== undefined) { opt.body = JSON.stringify(body); opt.headers['Content-Type'] = 'application/json'; }
  const res = await fetch(url, opt);
  if (!res.ok) {
    let detail = res.statusText;
    try { const j = await res.json(); detail = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail); } catch {}
    const err = new Error(detail); err.status = res.status; throw err;
  }
  if (raw || res.status === 204) return res;
  return res.json();
}

function debounce(fn, ms) { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; }
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const fmtDate = (s) => s ? new Date(s).toLocaleString('es-ES', { dateStyle: 'medium', timeStyle: 'short' }) : '';

// ---------------------------------------------------------------- diálogos
function openDialog(build, { dismissable = true } = {}) {
  return new Promise((resolve) => {
    const close = (v) => { bd.remove(); document.removeEventListener('keydown', onKey); resolve(v); };
    const box = h('div', { class: 'dialog', role: 'dialog', 'aria-modal': 'true' });
    const bd = h('div', { class: 'backdrop', onclick: (e) => { if (dismissable && e.target === bd) close(null); } }, box);
    const onKey = (e) => { if (e.key === 'Escape' && dismissable) close(null); };
    document.addEventListener('keydown', onKey);
    build(box, close);
    document.body.append(bd);
    const f = box.querySelector('input,select,button.primary'); if (f) setTimeout(() => f.focus(), 30);
  });
}

function choose(title, text, options) {
  return openDialog((box, close) => {
    box.append(h('h2', {}, title));
    if (text) box.append(h('p', { class: 'muted small', style: 'margin:0' }, text));
    for (const o of options) box.append(h('button', { class: 'choice', onclick: () => close(o.value) }, h('b', {}, o.label), o.hint ? h('span', {}, o.hint) : null));
    box.append(h('div', { class: 'actions' }, h('button', { class: 'btn', onclick: () => close(null) }, 'Cancelar')));
  });
}

function confirmDlg(title, text, okLabel = 'Aceptar', danger = false) {
  return openDialog((box, close) => {
    box.append(h('h2', {}, title), h('p', { class: 'muted', style: 'margin:0' }, text),
      h('div', { class: 'actions' }, h('button', { class: 'btn', onclick: () => close(false) }, 'Cancelar'),
        h('button', { class: `btn ${danger ? 'danger' : 'primary'}`, onclick: () => close(true) }, okLabel)));
  });
}

function promptDlg(title, label, value = '', type = 'text') {
  return openDialog((box, close) => {
    const inp = h('input', { type, value, style: 'width:100%' });
    const ok = () => close(inp.value);
    inp.addEventListener('keydown', (e) => { if (e.key === 'Enter') ok(); });
    box.append(h('h2', {}, title), h('label', { class: 'field' }, label, inp),
      h('div', { class: 'actions' }, h('button', { class: 'btn', onclick: () => close(null) }, 'Cancelar'), h('button', { class: 'btn primary', onclick: ok }, 'Aceptar')));
  });
}

let openMenuEl = null;
function closeMenu() { if (openMenuEl) { openMenuEl.remove(); openMenuEl = null; } }
function showMenu(x, y, items) {
  closeMenu();
  const m = h('div', { class: 'menu', role: 'menu' });
  for (const it of items) {
    if (!it) continue;
    m.append(h('button', { class: it.danger ? 'danger' : '', onclick: (e) => { e.stopPropagation(); closeMenu(); it.action(); } }, it.label));
  }
  document.body.append(m);
  const r = m.getBoundingClientRect();
  m.style.left = clamp(x, 8, innerWidth - r.width - 8) + 'px';
  m.style.top = clamp(y, 8, innerHeight - r.height - 8) + 'px';
  openMenuEl = m;
  setTimeout(() => document.addEventListener('pointerdown', function off(e) {
    if (!m.contains(e.target)) { closeMenu(); document.removeEventListener('pointerdown', off, true); }
  }, true), 0);
}
function menuFromButton(btn, items) { const r = btn.getBoundingClientRect(); showMenu(r.left, r.bottom + 4, items); }

// ======================================================================= estado
const state = {
  project: null,
  pid: null,
  pageId: null,
  undo: [],
  redo: [],
  selected: null,
  cropping: null,
  rerender: null,
  info: null,
};
const P = () => state.project;

async function loadProject(pid, force = false) {
  if (!force && state.project && state.pid === pid) return state.project;
  const p = await api('GET', `/api/projects/${pid}`);
  if (state.pid !== pid) { state.undo = []; state.redo = []; }
  state.project = p; state.pid = pid;
  return p;
}

function pageById(id) { return P().pages.find((p) => p.id === id); }
function pageIndex(id) { return P().pages.findIndex((p) => p.id === id); }

function snapshot() {
  const p = P();
  return {
    pages: p.pages.map((pg) => ({ id: pg.id, n: pg.n, tree: structuredClone(pg.tree), crops: structuredClone(pg.crops || {}), locked: pg.locked, edited: pg.edited })),
    tray: [...p.tray],
    rotations: Object.fromEntries(Object.entries(p.photos).map(([k, v]) => [k, v.rotation_user || 0])),
  };
}

function applyOpsResult(res) {
  const p = P();
  p.rev = res.rev;
  const byId = new Map(p.pages.map((pg) => [pg.id, pg]));
  for (const pg of res.pages) byId.set(pg.id, pg);
  p.pages = res.page_order.map((id) => byId.get(id)).filter(Boolean);
  p.tray = res.tray;
  for (const [k, v] of Object.entries(res.rotations || {})) if (p.photos[k]) p.photos[k].rotation_user = v;
}

let opQueue = Promise.resolve();
function sendOps(ops, { undoable = true } = {}) {
  opQueue = opQueue.then(async () => {
    const snap = undoable ? snapshot() : null;
    try {
      const res = await api('POST', `/api/projects/${state.pid}/ops`, { rev: P().rev, ops });
      if (snap) { state.undo.push(snap); if (state.undo.length > 50) state.undo.shift(); state.redo = []; }
      applyOpsResult(res);
    } catch (e) {
      if (e.status === 409) { await loadProject(state.pid, true); toast('El proyecto se actualizó desde otro dispositivo; se ha recargado.'); }
      else toast(e.message, 'err');
    }
    state.rerender && state.rerender();
  });
  return opQueue;
}

async function undo() {
  if (!state.undo.length) return;
  const snap = state.undo.pop();
  state.redo.push(snapshot());
  await sendOps([{ op: 'restore_state', state: snap }], { undoable: false });
}
async function redo() {
  if (!state.redo.length) return;
  const snap = state.redo.pop();
  state.undo.push(snapshot());
  await sendOps([{ op: 'restore_state', state: snap }], { undoable: false });
}

// ======================================================================= render de páginas
function photoUrl(pid, kind = 'thumb') {
  const ph = P().photos[pid];
  const rot = ph?.rotation_user || 0;
  return `/api/photos/${state.pid}/${pid}/${kind}${rot ? `?rot=${rot}` : ''}`;
}
function orientedSize(ph) {
  const r = (ph.rotation_user || 0) % 180 === 90;
  return r ? [ph.height, ph.width] : [ph.width, ph.height];
}

// Debe coincidir con imaging.crop_box (Python)
function cropBox(pw, ph, cw, ch, cx, cy, zoom) {
  if (!Number.isFinite(zoom)) zoom = 1;
  if (!Number.isFinite(cx)) cx = 0.5;
  if (!Number.isFinite(cy)) cy = 0.5;
  const s = Math.max(cw / pw, ch / ph) * Math.max(1, zoom);
  const vw = Math.min(cw / s, pw), vh = Math.min(ch / s, ph);
  const x = clamp(cx * pw, vw / 2, pw - vw / 2);
  const y = clamp(cy * ph, vh / 2, ph - vh / 2);
  const x0 = Math.max(0, Math.min(x - vw / 2, pw - vw));
  const y0 = Math.max(0, Math.min(y - vh / 2, ph - vh));
  return { s, x0, y0, vw, vh, cx: x / pw, cy: y / ph };
}

function applyCrop(img, pw, ph, cw, ch, crop) {
  const b = cropBox(pw, ph, cw, ch, crop.cx ?? 0.5, crop.cy ?? 0.5, crop.zoom ?? 1);
  img.style.width = `${(pw * b.s / cw) * 100}%`;
  img.style.height = `${(ph * b.s / ch) * 100}%`;
  img.style.left = `${(-b.x0 * b.s / cw) * 100}%`;
  img.style.top = `${(-b.y0 * b.s / ch) * 100}%`;
  return b;
}

function renderPageEl(page, { kind = 'thumb', cells = null, interactive = false, emptyText = null } = {}) {
  const p = P();
  const [mmW, mmH] = p.page_mm;
  const el = h('div', { class: 'page', style: `aspect-ratio:${mmW}/${mmH};background:${p.settings.bg_color}` });
  el.dataset.ratio = mmW / mmH;
  const list = cells || page.cells || [];
  if (!list.length && emptyText) el.append(h('div', { class: 'page-empty' }, emptyText));
  for (const c of list) {
    const ph = p.photos[c.photo_id];
    if (!ph) continue;
    const [pw, phh] = orientedSize(ph);
    const cw = c.rect.w * mmW, ch = c.rect.h * mmH;
    const img = h('img', { src: photoUrl(c.photo_id, kind), alt: ph.filename, loading: 'lazy', draggable: 'false' });
    applyCrop(img, pw, phh, cw, ch, c.crop || {});
    const cell = h('div', {
      class: `cell${ph.status === 'missing' ? ' missing' : ''}`,
      style: `left:${c.rect.x * 100}%;top:${c.rect.y * 100}%;width:${c.rect.w * 100}%;height:${c.rect.h * 100}%`,
    }, img);
    if (interactive) {
      cell.dataset.drop = 'cell';
      cell.dataset.photo = c.photo_id;
      cell.dataset.page = page.id;
      cell._geom = { pw, ph: phh, cw, ch, img, crop: { cx: 0.5, cy: 0.5, zoom: 1, ...(c.crop || {}) } };
    }
    el.append(cell);
  }
  return el;
}

// Ajusta una página al contenedor manteniendo la proporción
function fitInto(pageEl, container) {
  const fit = () => {
    const r = parseFloat(pageEl.dataset.ratio);
    const cs = getComputedStyle(container);
    const W = container.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
    const H = container.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
    let w = W, hh = W / r;
    if (hh > H) { hh = H; w = H * r; }
    pageEl.style.width = `${Math.max(40, w)}px`;
    pageEl.style.height = `${Math.max(40, hh)}px`;
  };
  fit();
  const ro = new ResizeObserver(fit);
  ro.observe(container);
  return ro;
}

// ======================================================================= arrastrar y soltar
// Ratón: arrastre tras moverse 6 px. Táctil: pulsación larga de 300 ms.
const drag = { active: null };

function attachDrag(el, getPayload, { onTap, onDoubleTap, onContext, ghostSrc } = {}) {
  let start = null, timer = null, lastTap = 0;
  el.addEventListener('contextmenu', (e) => {
    e.preventDefault();
    // En táctil el menú lo abre la pulsación larga sin mover (ver onUp)
    if (onContext && e.pointerType !== 'touch' && !(start && start.touch) && !drag.active) onContext(e.clientX, e.clientY);
  });
  el.addEventListener('pointerdown', (e) => {
    if (e.button !== 0) return;
    if (state.cropping && state.cropping.el === el) return;
    const touch = e.pointerType !== 'mouse';
    start = { x: e.clientX, y: e.clientY, touch, long: false, moved: false, id: e.pointerId };
    if (touch) {
      timer = setTimeout(() => {
        if (!start) return;
        start.long = true;
        if (navigator.vibrate) navigator.vibrate(15);
        beginDrag(getPayload(), start.x, start.y, ghostSrc ? ghostSrc() : null);
      }, 300);
    }
    document.addEventListener('pointermove', onMove);
    document.addEventListener('pointerup', onUp);
    document.addEventListener('pointercancel', onCancel);
  });
  function cleanup() {
    clearTimeout(timer);
    document.removeEventListener('pointermove', onMove);
    document.removeEventListener('pointerup', onUp);
    document.removeEventListener('pointercancel', onCancel);
  }
  function onMove(e) {
    if (!start || e.pointerId !== start.id) return;
    const d = Math.hypot(e.clientX - start.x, e.clientY - start.y);
    if (drag.active) { if (d > 8) start.moved = true; moveDrag(e.clientX, e.clientY); return; }
    if (start.touch) { if (d > 10) { cleanup(); start = null; } return; }
    if (d > 6) { start.moved = true; beginDrag(getPayload(), e.clientX, e.clientY, ghostSrc ? ghostSrc() : null); }
  }
  function onUp(e) {
    if (!start || e.pointerId !== start.id) return;
    cleanup();
    const s = start; start = null;
    if (drag.active) {
      if (s.long && !s.moved) { cancelDrag(); onContext && onContext(e.clientX, e.clientY); return; }
      endDrag(e.clientX, e.clientY);
      return;
    }
    const now = Date.now();
    if (onDoubleTap && now - lastTap < 320) { lastTap = 0; onDoubleTap(); return; }
    lastTap = now;
    onTap && onTap(e);
  }
  function onCancel() { cleanup(); start = null; if (drag.active) cancelDrag(); }
}

// Listener permanente y no pasivo: Chrome solo respeta preventDefault() en touchmove si el
// listener existía al empezar el gesto. Bloquea el scroll únicamente durante un arrastre.
document.addEventListener('touchmove', (e) => { if (drag.active || state.cropping) e.preventDefault(); }, { passive: false });

function beginDrag(payload, x, y, src) {
  if (!payload) return;
  closeMenu();
  const g = h('div', { class: 'ghost' });
  if (src) g.style.backgroundImage = `url("${src}")`;
  document.body.append(g);
  drag.active = { payload, ghost: g, over: null, hoverTimer: null };
  document.body.classList.add('dragging');
  moveDrag(x, y);
}
function dropTargetAt(x, y) {
  const el = document.elementFromPoint(x, y);
  return el ? el.closest('[data-drop]') : null;
}
function moveDrag(x, y) {
  const d = drag.active; if (!d) return;
  d.ghost.style.left = `${x}px`; d.ghost.style.top = `${y}px`;
  const t = dropTargetAt(x, y);
  if (t !== d.over) {
    d.over && d.over.classList.remove('drop-over');
    clearTimeout(d.hoverTimer);
    d.over = t;
    if (t) {
      t.classList.add('drop-over');
      // Mantener el arrastre sobre una miniatura de la tira abre esa página (intercambio entre páginas)
      if (t.dataset.drop === 'strippage' && t.dataset.page !== state.pageId && d.payload.type !== 'pagecard') {
        d.hoverTimer = setTimeout(() => { if (drag.active && drag.active.over === t) gotoPage(t.dataset.page, { keepDrag: true }); }, 650);
      }
    }
  }
}
function finishDrag() {
  const d = drag.active; if (!d) return null;
  clearTimeout(d.hoverTimer);
  d.ghost.remove();
  d.over && d.over.classList.remove('drop-over');
  document.body.classList.remove('dragging');
  drag.active = null;
  return d;
}
function cancelDrag() { finishDrag(); }
function endDrag(x, y) {
  const d = finishDrag(); if (!d) return;
  const t = dropTargetAt(x, y);
  if (t) handleDrop(d.payload, t);
}

function handleDrop(src, t) {
  const kind = t.dataset.drop;
  if (src.type === 'pagecard') {
    if (kind === 'pagecard' && t.dataset.page !== src.page) sendOps([{ op: 'move_page', page: src.page, to: pageIndex(t.dataset.page) }]);
    return;
  }
  if (src.type === 'cell') {
    if (kind === 'cell' && t.dataset.photo !== src.photo) return sendOps([{ op: 'swap', a: src.photo, b: t.dataset.photo }]);
    if (kind === 'trayitem') return sendOps([{ op: 'replace_from_tray', photo: src.photo, tray_photo: t.dataset.photo }]);
    if (kind === 'tray') return sendOps([{ op: 'remove_to_tray', photo: src.photo }]);
    if ((kind === 'stage' || kind === 'strippage') && t.dataset.page !== src.page) return sendOps([{ op: 'move_photo', photo: src.photo, page: t.dataset.page }]);
    return;
  }
  if (src.type === 'tray') {
    if (kind === 'cell') return sendOps([{ op: 'replace_from_tray', photo: t.dataset.photo, tray_photo: src.photo }]);
    if (kind === 'stage' || kind === 'strippage') return sendOps([{ op: 'add_from_tray', photo: src.photo, page: t.dataset.page }]);
  }
}

// ======================================================================= trabajos (SSE)
function runJob(jobId, { bar, label } = {}) {
  return new Promise((resolve) => {
    let done = false;
    const update = (j) => {
      if (bar) bar.style.width = `${j.total ? (100 * j.done / j.total) : (j.status === 'running' ? 5 : 100)}%`;
      if (label) label.textContent = `${j.message || ''} ${j.total ? `(${j.done}/${j.total})` : ''}`;
      if (j.status !== 'running' && !done) { done = true; es && es.close(); resolve(j); }
    };
    let es = null;
    try {
      es = new EventSource(`/api/jobs/${jobId}/events`);
      es.onmessage = (ev) => update(JSON.parse(ev.data));
      es.onerror = () => { es.close(); es = null; poll(); };
    } catch { poll(); }
    async function poll() {
      while (!done) {
        try { update(await api('GET', `/api/jobs/${jobId}`)); } catch {}
        await new Promise((r) => setTimeout(r, 400));
      }
    }
  });
}

function importSummary(result) {
  const box = h('div', { class: 'small' });
  box.append(h('p', { style: 'margin:4px 0' }, `${result.added} fotos importadas.`));
  const list = (title, items) => items.length ? [h('b', {}, title), h('ul', { class: 'warnlist' }, items.slice(0, 200).map((t) => h('li', {}, t)))] : null;
  box.append(...(list(`Sin fecha EXIF (se usa la fecha del archivo): ${result.no_exif.length}`, result.no_exif) || []));
  box.append(...(list(`Duplicadas: ${result.duplicates.length}`, result.duplicates.map((d) => `${d.filename} = ${d.duplicate_of}`)) || []));
  box.append(...(list(`Ilegibles (excluidas): ${result.errors.length}`, result.errors.map((d) => `${d.filename}: ${d.error}`)) || []));
  return box;
}

async function uploadFiles(pid, files, { bar, label }) {
  const batch = 10;
  for (let i = 0; i < files.length; i += batch) {
    const fd = new FormData();
    files.slice(i, i + batch).forEach((f) => fd.append('files', f, f.name));
    await api('POST', `/api/projects/${pid}/upload`, fd);
    const done = Math.min(files.length, i + batch);
    bar.style.width = `${100 * done / files.length}%`;
    label.textContent = `Subiendo fotos (${done}/${files.length})`;
  }
}

function pickFiles() {
  return new Promise((resolve) => {
    const inp = h('input', { type: 'file', multiple: true, accept: 'image/*,.heic,.heif' });
    inp.addEventListener('change', () => resolve([...inp.files]));
    inp.click();
  });
}

// Añadir fotos a un proyecto existente (RF-06): van a la bandeja
async function addPhotos() {
  const p = P();
  let files = null;
  if (p.source.type === 'upload') { files = await pickFiles(); if (!files.length) return; }
  await openDialog(async (box, close) => {
    const bar = h('div'); const label = h('div', { class: 'small muted' }, 'Preparando…');
    const cancel = h('button', { class: 'btn' }, 'Cancelar');
    box.append(h('h2', {}, 'Añadir fotos'), h('div', { class: 'progress' }, bar), label, h('div', { class: 'actions' }, cancel));
    try {
      if (files) await uploadFiles(p.id, files, { bar, label });
      const { job_id } = await api('POST', `/api/projects/${p.id}/import`);
      cancel.onclick = () => api('DELETE', `/api/jobs/${job_id}`);
      const j = await runJob(job_id, { bar, label });
      cancel.textContent = 'Cerrar'; cancel.onclick = () => close();
      if (j.status === 'done') { box.insertBefore(importSummary(j.result), box.lastChild); if (j.result.added) toast(`${j.result.added} fotos nuevas en la bandeja`, 'ok'); }
      else label.textContent = j.message;
    } catch (e) { label.textContent = e.message; cancel.textContent = 'Cerrar'; cancel.onclick = () => close(); }
  }, { dismissable: false });
  await loadProject(p.id, true);
  state.rerender && state.rerender();
}

// ======================================================================= exportar
async function exportDialog(defaultPages = '') {
  const p = P();
  const ex = p.settings.export;
  await openDialog((box, close) => {
    const fmt = h('select', {}, h('option', { value: 'jpg' }, 'JPG'), h('option', { value: 'png' }, 'PNG'));
    fmt.value = ex.format;
    const q = h('input', { type: 'number', min: 60, max: 100, value: ex.quality, style: 'width:80px' });
    const qWrap = h('label', { class: 'field' }, 'Calidad JPG (60–100)', q);
    const pages = h('input', { type: 'text', value: defaultPages, placeholder: `Todas (1-${p.pages.length})` });
    const dest = h('select', {}, h('option', { value: 'zip' }, 'Descargar ZIP'), h('option', { value: 'folder' }, 'Carpeta del equipo'), h('option', { value: 'both' }, 'Ambos'));
    dest.value = ex.dest;
    const folder = h('input', { type: 'text', value: ex.folder || '', placeholder: 'Por defecto: carpeta export del proyecto' });
    const folderWrap = h('label', { class: 'field' }, 'Carpeta de salida', folder);
    const sync = () => { qWrap.classList.toggle('hidden', fmt.value !== 'jpg'); folderWrap.classList.toggle('hidden', dest.value === 'zip'); };
    fmt.onchange = dest.onchange = sync; sync();
    const bar = h('div'); const prog = h('div', { class: 'progress hidden' }, bar);
    const label = h('div', { class: 'small muted' });
    const result = h('div', { class: 'small' });
    const go = h('button', { class: 'btn primary' }, 'Exportar');
    const cancel = h('button', { class: 'btn', onclick: () => close() }, 'Cerrar');
    const [W, H] = p.page_px;
    box.append(h('h2', {}, 'Exportar collages'),
      h('p', { class: 'muted small', style: 'margin:0' }, `Tamaño de salida: ${W}×${H} px a ${p.settings.dpi} ppp, sRGB.`),
      h('div', { class: 'row' }, h('label', { class: 'field' }, 'Formato', fmt), qWrap),
      h('label', { class: 'field' }, 'Páginas (p. ej. 1-10, 15)', pages),
      h('label', { class: 'field' }, 'Destino', dest), folderWrap, prog, label, result,
      h('div', { class: 'actions' }, cancel, go));
    go.onclick = async () => {
      go.disabled = true; prog.classList.remove('hidden'); result.textContent = '';
      // Guardar preferencias de exportación
      const exportSettings = { format: fmt.value, quality: +q.value || 92, dest: dest.value, folder: folder.value.trim() || null };
      try {
        const np = await api('PATCH', `/api/projects/${p.id}`, { settings: { export: exportSettings } });
        p.settings = np.settings; p.rev = np.rev;
        const { job_id } = await api('POST', `/api/projects/${p.id}/export`, { pages: pages.value, ...exportSettings });
        cancel.textContent = 'Cancelar'; cancel.onclick = () => api('DELETE', `/api/jobs/${job_id}`);
        const j = await runJob(job_id, { bar, label });
        cancel.textContent = 'Cerrar'; cancel.onclick = () => close();
        go.disabled = false;
        if (j.status !== 'done') { label.textContent = j.message; return; }
        const r = j.result;
        result.append(h('p', { style: 'margin:4px 0' }, `${r.files.length} imágenes generadas.`));
        if (r.folder) result.append(h('p', { style: 'margin:4px 0' }, `Guardadas en: ${r.folder}`));
        if (r.skipped.length) {
          result.append(h('p', { style: 'margin:8px 0 0;color:var(--err)' }, `${r.skipped.length} página(s) no se han podido exportar:`),
            h('ul', { class: 'warnlist' }, r.skipped.map((s) => h('li', {}, `Página ${s.page}: ${s.reason}`))));
        }
        if (r.zip) {
          const a = h('a', { class: 'btn primary', href: `/api/jobs/${j.id}/download`, download: r.zip_name }, 'Descargar ZIP');
          result.append(a); a.click();
        }
      } catch (e) { label.textContent = e.message; go.disabled = false; }
    };
  });
}

// ======================================================================= vistas
function setChrome(crumbs = [], actions = []) {
  const c = $('#crumbs'); c.replaceChildren();
  crumbs.forEach((cr, i) => {
    if (i) c.append(h('span', { class: 'sep' }, '/'));
    c.append(cr.href ? h('a', { href: cr.href }, cr.label) : h('span', {}, cr.label));
  });
  $('#topActions').replaceChildren(...actions);
}

function cleanupView() {
  state.rerender = null;
  state.cropping = null;
  state.selected = null;
  closeMenu();
  (state.observers || []).forEach((o) => o.disconnect());
  state.observers = [];
  document.onkeydown = null;
}

// ---------------------------------------------------------------- proyectos
async function viewProjects() {
  setChrome([{ label: 'Proyectos' }], [h('a', { class: 'btn primary', href: '#/new' }, 'Nuevo proyecto')]);
  const list = await api('GET', '/api/projects');
  const wrap = h('div', { class: 'wrap' }, h('h1', {}, 'Proyectos'));
  if (!list.length) {
    wrap.append(h('div', { class: 'panel empty' }, h('p', {}, 'Todavía no hay proyectos.'), h('a', { class: 'btn primary', href: '#/new' }, 'Crear el primero')));
  } else {
    const cards = h('div', { class: 'cards' });
    for (const p of list) {
      const open = () => { location.hash = p.n_pages ? `#/p/${p.id}` : `#/p/${p.id}/config`; };
      const more = h('button', { class: 'btn icon small', 'aria-label': 'Más acciones', html: ICON.more });
      more.onclick = () => menuFromButton(more, [
        { label: 'Abrir', action: open },
        { label: 'Renombrar', action: async () => { const n = await promptDlg('Renombrar proyecto', 'Nombre', p.name); if (n) { await api('PATCH', `/api/projects/${p.id}`, { name: n }); route(); } } },
        { label: 'Duplicar', action: async () => { await api('POST', `/api/projects/${p.id}/duplicate`); toast('Proyecto duplicado', 'ok'); route(); } },
        { label: 'Eliminar', danger: true, action: async () => {
          if (await confirmDlg('Eliminar proyecto', `Se eliminará «${p.name}». Las fotos originales no se borran.`, 'Eliminar', true)) {
            await api('DELETE', `/api/projects/${p.id}`); if (state.pid === p.id) { state.project = null; state.pid = null; } route();
          }
        } },
      ]);
      cards.append(h('div', { class: 'card' },
        h('div', { class: 'cover', onclick: open, style: p.cover ? `background-image:url("/api/photos/${p.id}/${p.cover}/thumb")` : '' }),
        h('div', { class: 'body' },
          h('div', { class: 'grow' }, h('div', { class: 'title', onclick: open }, p.name),
            h('div', { class: 'muted small' }, `${p.n_photos} fotos · ${p.n_pages} páginas`),
            h('div', { class: 'muted small' }, fmtDate(p.updated_at))),
          more)));
    }
    wrap.append(cards);
  }
  app.replaceChildren(wrap);
}

// ---------------------------------------------------------------- nuevo proyecto
async function folderBrowser(initial = '') {
  return openDialog(async (box, close) => {
    const pathLabel = h('div', { class: 'small muted', style: 'overflow-wrap:anywhere' });
    const list = h('div', { class: 'fsbrowser' });
    const choose = h('button', { class: 'btn primary' }, 'Elegir esta carpeta');
    let current = '';
    async function load(path) {
      try {
        const r = await api('GET', `/api/fs/browse?path=${encodeURIComponent(path)}`);
        current = r.path;
        pathLabel.textContent = r.path ? `${r.path} — ${r.images} fotos` : 'Raíces permitidas';
        choose.disabled = !r.path;
        list.replaceChildren();
        if (r.parent !== null && r.path) list.append(h('button', { onclick: () => load(r.parent) }, '⬑  ..'));
        for (const d of r.dirs) list.append(h('button', { onclick: () => load(d.path) }, `📁  ${d.name}`));
        if (!r.dirs.length) list.append(h('div', { class: 'small muted', style: 'padding:10px' }, 'Sin subcarpetas'));
      } catch (e) { toast(e.message, 'err'); if (path) load(''); }
    }
    choose.onclick = () => close(current);
    box.append(h('h2', {}, 'Elegir carpeta'), pathLabel, list, h('div', { class: 'actions' }, h('button', { class: 'btn', onclick: () => close(null) }, 'Cancelar'), choose));
    load(initial);
  });
}

async function viewNew() {
  setChrome([{ label: 'Proyectos', href: '#/' }, { label: 'Nuevo' }]);
  if (!state.info) state.info = await api('GET', '/api/info');
  let mode = 'folder';
  let files = [];
  const name = h('input', { type: 'text', value: `Collage ${new Date().toLocaleDateString('es-ES')}`, style: 'width:100%' });
  const path = h('input', { type: 'text', placeholder: 'Ruta de la carpeta, p. ej. /home/angel/Fotos/Verano', class: 'grow' });
  const recursive = h('input', { type: 'checkbox' });
  const browse = h('button', { class: 'btn', type: 'button', onclick: async () => { const r = await folderBrowser(path.value); if (r) path.value = r; } }, 'Explorar…');
  const folderBox = h('div', { style: 'display:grid;gap:10px' },
    h('div', { class: 'row' }, path, browse),
    h('label', { class: 'check' }, recursive, h('span', {}, 'Incluir subcarpetas')),
    h('div', { class: 'muted small' }, `Raíces permitidas: ${state.info.allowed_roots.join(', ')}`));
  const fileInfo = h('div', { class: 'small muted' }, 'Ninguna foto seleccionada');
  const fileInput = h('input', { type: 'file', multiple: true, accept: 'image/*,.heic,.heif', class: 'hidden' });
  const dz = h('div', { class: 'dropzone', onclick: () => fileInput.click() }, h('p', {}, 'Toca para elegir fotos o arrástralas aquí'), fileInfo);
  const setFiles = (fl) => { files = [...fl].filter((f) => /\.(jpe?g|png|webp|heic|heif)$/i.test(f.name)); fileInfo.textContent = `${files.length} fotos seleccionadas`; };
  fileInput.onchange = () => setFiles(fileInput.files);
  dz.addEventListener('dragover', (e) => { e.preventDefault(); dz.classList.add('over'); });
  dz.addEventListener('dragleave', () => dz.classList.remove('over'));
  dz.addEventListener('drop', (e) => { e.preventDefault(); dz.classList.remove('over'); setFiles(e.dataTransfer.files); });
  const uploadBox = h('div', { class: 'hidden' }, dz, fileInput);
  const tabFolder = h('button', { class: 'btn active', type: 'button' }, 'Carpeta del equipo');
  const tabUpload = h('button', { class: 'btn', type: 'button' }, 'Subir fotos');
  const setMode = (m) => { mode = m; tabFolder.classList.toggle('active', m === 'folder'); tabUpload.classList.toggle('active', m === 'upload'); folderBox.classList.toggle('hidden', m !== 'folder'); uploadBox.classList.toggle('hidden', m !== 'upload'); };
  tabFolder.onclick = () => setMode('folder'); tabUpload.onclick = () => setMode('upload');
  if (matchMedia('(pointer: coarse)').matches) setMode('upload');

  const bar = h('div'); const prog = h('div', { class: 'progress hidden' }, bar);
  const label = h('div', { class: 'small muted' }); const summary = h('div');
  const go = h('button', { class: 'btn primary' }, 'Crear e importar');
  go.onclick = async () => {
    if (mode === 'folder' && !path.value.trim()) return toast('Indica la carpeta de las fotos', 'err');
    if (mode === 'upload' && !files.length) return toast('Elige alguna foto', 'err');
    go.disabled = true; prog.classList.remove('hidden');
    try {
      const p = await api('POST', '/api/projects', { name: name.value, source: mode === 'folder' ? { type: 'folder', path: path.value.trim(), recursive: recursive.checked } : { type: 'upload' } });
      if (mode === 'upload') await uploadFiles(p.id, files, { bar, label });
      const { job_id } = await api('POST', `/api/projects/${p.id}/import`);
      const j = await runJob(job_id, { bar, label });
      if (j.status !== 'done') { label.textContent = j.message; go.disabled = false; return; }
      summary.replaceChildren(importSummary(j.result), h('div', { class: 'row', style: 'margin-top:12px' }, h('a', { class: 'btn primary', href: `#/p/${p.id}/config` }, 'Configurar páginas →')));
      go.classList.add('hidden');
    } catch (e) { toast(e.message, 'err'); label.textContent = e.message; go.disabled = false; }
  };
  app.replaceChildren(h('div', { class: 'wrap', style: 'max-width:640px' },
    h('h1', {}, 'Nuevo proyecto'),
    h('div', { class: 'panel', style: 'display:grid;gap:14px' },
      h('label', { class: 'field' }, 'Nombre', name),
      h('div', { class: 'row' }, tabFolder, tabUpload), folderBox, uploadBox,
      prog, label, summary, h('div', { class: 'row' }, go))));
}

// ---------------------------------------------------------------- configuración
async function viewConfig(pid) {
  const p = await loadProject(pid, true);
  if (!state.info) state.info = await api('GET', '/api/info');
  setChrome([{ label: 'Proyectos', href: '#/' }, { label: p.name, href: p.pages.length ? `#/p/${pid}` : null }, { label: 'Configuración' }],
    [p.pages.length ? h('a', { class: 'btn', href: `#/p/${pid}` }, 'Páginas') : null, h('button', { class: 'btn', onclick: addPhotos }, 'Añadir fotos')].filter(Boolean));
  const s = { ...p.settings };
  const presets = state.info.presets;
  const preset = h('select', {}, h('option', { value: '' }, 'Personalizado'), Object.keys(presets).map((k) => h('option', { value: k }, k)));
  const orient = h('select', {}, h('option', { value: 'v' }, 'Vertical'), h('option', { value: 'h' }, 'Horizontal'));
  const num = (v, step = 'any', min = 0) => h('input', { type: 'number', value: v, step, min });
  const pw = num(s.page_w), ph = num(s.page_h);
  const unit = h('select', {}, ['mm', 'cm', 'in', 'px'].map((u) => h('option', { value: u }, u))); unit.value = s.unit;
  const dpi = num(s.dpi, 1, 36);
  const n = num(s.n_per_page, 1, 1); n.max = 12;
  const spacing = num(s.spacing), margin = num(s.margin);
  const color = h('input', { type: 'color', value: s.bg_color });
  const hex = h('input', { type: 'text', value: s.bg_color, style: 'width:100px' });
  const respect = h('input', { type: 'checkbox' }); respect.checked = s.respect_reading_order;
  const pxInfo = h('div', { class: 'small muted' });

  const syncPreset = () => {
    const toMm = { mm: 1, cm: 10, in: 25.4 }[unit.value];
    let found = '';
    if (toMm) for (const [k, [w, hh]] of Object.entries(presets)) {
      const a = +pw.value * toMm, b = +ph.value * toMm;
      if ((Math.abs(a - w) < 0.6 && Math.abs(b - hh) < 0.6) || (Math.abs(a - hh) < 0.6 && Math.abs(b - w) < 0.6)) found = k;
    }
    preset.value = found;
    orient.value = +pw.value > +ph.value ? 'h' : 'v';
  };
  preset.onchange = () => {
    if (!preset.value) return;
    let [w, hh] = presets[preset.value];
    if (orient.value === 'h') [w, hh] = [hh, w];
    const f = { mm: 1, cm: 10, in: 25.4 }[unit.value];
    if (!f) unit.value = 'mm';
    const div = { mm: 1, cm: 10, in: 25.4 }[unit.value];
    pw.value = +(w / div).toFixed(2); ph.value = +(hh / div).toFixed(2);
    changed();
  };
  orient.onchange = () => { const a = +pw.value, b = +ph.value; if ((orient.value === 'h') !== (a > b)) { pw.value = b; ph.value = a; } changed(); };
  color.oninput = () => { hex.value = color.value; changed(); };
  hex.onchange = () => { if (/^#[0-9a-f]{6}$/i.test(hex.value)) { color.value = hex.value; changed(); } else toast('Color no válido (#RRGGBB)', 'err'); };

  const previewBox = h('div', { class: 'preview-box' }, h('div', { class: 'spinner' }));
  const previewNote = h('div', { class: 'small muted', style: 'margin-top:8px;text-align:center' });
  let pending = null;
  const save = debounce(async () => {
    const settings = {
      page_w: +pw.value, page_h: +ph.value, unit: unit.value, dpi: Math.round(+dpi.value), n_per_page: clamp(Math.round(+n.value), 1, 12),
      spacing: +spacing.value, margin: +margin.value, bg_color: color.value, respect_reading_order: respect.checked,
    };
    try {
      const np = await api('PATCH', `/api/projects/${pid}`, { settings });
      state.project = np;
      pxInfo.textContent = `Salida: ${np.page_px[0]}×${np.page_px[1]} px`;
      const r = await api('POST', `/api/projects/${pid}/preview-layout`, { settings: {} });
      const pg = renderPageEl(r.page, { kind: 'preview', emptyText: 'Sin fotos importadas' });
      previewBox.replaceChildren(pg);
      (state.observers || []).forEach((o) => o.disconnect());
      state.observers = [fitInto(pg, previewBox)];
      previewNote.textContent = `Vista previa con las primeras ${r.page.cells.length} fotos`;
    } catch (e) { toast(e.message, 'err'); }
  }, 300);
  const changed = () => { syncPreset(); save(); };
  for (const el of [pw, ph, unit, dpi, n, spacing, margin, respect]) el.addEventListener('change', changed);
  for (const el of [pw, ph, spacing, margin, n]) el.addEventListener('input', save);
  syncPreset();

  const gen = h('button', { class: 'btn primary', style: 'width:100%' }, p.pages.length ? 'Regenerar collages' : 'Generar collages');
  gen.onclick = async () => {
    await save.flush?.();
    let scope = 'all';
    const cur = P();
    if (cur.pages.length) {
      const edited = cur.pages.filter((x) => x.edited || x.locked).length;
      scope = await choose('Regenerar collages', edited ? `Hay ${edited} páginas editadas o bloqueadas.` : 'Las páginas actuales se sustituirán.', [
        { value: 'all', label: 'Regenerar todas', hint: 'Reparte de nuevo todas las fotos con la configuración actual. Descarta las ediciones manuales.' },
        { value: 'unedited', label: 'Solo páginas no editadas', hint: 'Recalcula la plantilla de las páginas no editadas ni bloqueadas, manteniendo sus fotos.' },
      ]);
      if (!scope) return;
    }
    gen.disabled = true;
    try {
      await new Promise((r) => setTimeout(r, 350)); // deja terminar el guardado pendiente
      state.project = await api('POST', `/api/projects/${pid}/generate`, { scope });
      state.undo = []; state.redo = [];
      location.hash = `#/p/${pid}`;
    } catch (e) { toast(e.message, 'err'); gen.disabled = false; }
  };

  const nPhotos = Object.values(p.photos).filter((x) => x.status !== 'error').length;
  app.replaceChildren(h('div', { class: 'wrap' },
    h('h1', {}, 'Configuración de página'),
    h('div', { class: 'config' },
      h('div', { class: 'panel' }, h('form', { onsubmit: (e) => e.preventDefault() },
        h('div', { class: 'two' }, h('label', { class: 'field' }, 'Formato', preset), h('label', { class: 'field' }, 'Orientación', orient)),
        h('div', { class: 'three' }, h('label', { class: 'field' }, 'Ancho', pw), h('label', { class: 'field' }, 'Alto', ph), h('label', { class: 'field' }, 'Unidad', unit)),
        h('div', { class: 'two' }, h('label', { class: 'field' }, 'Resolución (ppp)', dpi), h('label', { class: 'field' }, 'Fotos por página (1–12)', n)),
        h('div', { class: 'two' }, h('label', { class: 'field' }, 'Espaciado', spacing), h('label', { class: 'field' }, 'Margen exterior', margin)),
        h('label', { class: 'field' }, 'Color de fondo', h('div', { class: 'row' }, color, hex)),
        h('label', { class: 'check' }, respect, h('span', {}, 'Respetar orden de lectura (no reordenar fotos dentro de la página)')),
        pxInfo,
        h('div', { class: 'small muted' }, `${nPhotos} fotos · ${Math.ceil(nPhotos / Math.max(1, +n.value))} páginas aprox.`),
        gen)),
      h('div', {}, previewBox, previewNote))));
  save();
}

// ---------------------------------------------------------------- vista general
async function viewOverview(pid) {
  const p = await loadProject(pid);
  setChrome([{ label: 'Proyectos', href: '#/' }, { label: p.name }],
    [h('a', { class: 'btn hide-mobile', href: `#/p/${pid}/config` }, 'Configuración'), h('button', { class: 'btn primary', onclick: () => exportDialog() }, 'Exportar')]);
  if (!p.pages.length) { location.hash = `#/p/${pid}/config`; return; }
  const render = () => {
    const p = P();
    const missing = new Set(Object.entries(p.photos).filter(([, v]) => v.status === 'missing').map(([k]) => k));
    const grid = h('div', { class: 'pages-grid' });
    p.pages.forEach((pg, i) => {
      const open = () => { location.hash = `#/p/${pid}/page/${pg.id}`; };
      const pageEl = renderPageEl(pg, { emptyText: 'Página vacía' });
      const more = h('button', { class: 'btn icon small', 'aria-label': 'Acciones', html: ICON.more });
      const menu = (x, y) => showMenu(x, y, [
        { label: 'Editar', action: open },
        { label: 'Insertar página antes', action: () => sendOps([{ op: 'insert_page', index: i, n: p.settings.n_per_page }]) },
        { label: 'Insertar página después', action: () => sendOps([{ op: 'insert_page', index: i + 1, n: p.settings.n_per_page }]) },
        { label: pg.locked ? 'Desbloquear' : 'Bloquear', action: () => sendOps([{ op: 'lock_page', page: pg.id, locked: !pg.locked }]) },
        { label: 'Exportar esta página', action: () => exportDialog(String(i + 1)) },
        { label: 'Eliminar página', danger: true, action: () => sendOps([{ op: 'delete_page', page: pg.id }]) },
      ]);
      more.onclick = (e) => { e.stopPropagation(); const r = more.getBoundingClientRect(); menu(r.left, r.bottom + 4); };
      const hasMissing = pg.photo_ids.some((x) => missing.has(x));
      const card = h('div', { class: 'pcard', 'data-drop': 'pagecard', 'data-page': pg.id }, pageEl,
        h('div', { class: 'meta' }, h('b', {}, `${i + 1}`), h('span', { class: 'badge', title: 'Fotos / objetivo' }, `${pg.photo_ids.length}/${pg.n}`),
          pg.edited ? h('span', { class: 'badge edit' }, 'editada') : null, pg.locked ? h('span', { class: 'badge lock' }, 'bloqueada') : null,
          hasMissing ? h('span', { class: 'badge warn' }, 'faltan fotos') : null, h('span', { class: 'grow' }), more));
      attachDrag(pageEl, () => ({ type: 'pagecard', page: pg.id }), {
        onTap: open, onContext: menu,
        ghostSrc: () => pg.photo_ids[0] ? photoUrl(pg.photo_ids[0]) : null,
      });
      grid.append(card);
    });
    const nPhotos = Object.values(p.photos).filter((x) => x.status !== 'error').length;
    app.replaceChildren(h('div', { class: 'overview' },
      h('div', { class: 'overview-head' },
        h('h1', { style: 'margin:0' }, `${p.pages.length} páginas`),
        h('span', { class: 'muted small grow' }, `${nPhotos} fotos · ${p.tray.length} en la bandeja · arrastra para reordenar`),
        h('button', { class: 'btn', onclick: undo, disabled: !state.undo.length, title: 'Deshacer (Ctrl+Z)' }, icon('undo')),
        h('button', { class: 'btn', onclick: redo, disabled: !state.redo.length, title: 'Rehacer (Ctrl+Y)' }, icon('redo')),
        h('button', { class: 'btn', onclick: addPhotos }, 'Añadir fotos'),
        h('button', { class: 'btn', onclick: () => sendOps([{ op: 'insert_page', index: p.pages.length, n: p.settings.n_per_page }]) }, 'Añadir página')),
      grid));
  };
  state.rerender = render;
  document.onkeydown = (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') { e.preventDefault(); e.shiftKey ? redo() : undo(); }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'y') { e.preventDefault(); redo(); }
  };
  render();
}

// ---------------------------------------------------------------- editor
function gotoPage(pageId, { keepDrag = false } = {}) {
  if (!pageById(pageId)) return;
  exitCrop(false);
  state.pageId = pageId;
  state.selected = null;
  history.replaceState(null, '', `#/p/${state.pid}/page/${pageId}`);
  state.rerender && state.rerender(keepDrag);
}

function exitCrop(commit = true) {
  const c = state.cropping;
  if (!c) return;
  state.cropping = null;
  c.el.classList.remove('cropping');
  c.hint && c.hint.remove();
  c.detach();
  if (commit && c.changed) sendOps([{ op: 'set_crop', photo: c.photo, cx: c.crop.cx, cy: c.crop.cy, zoom: c.crop.zoom }]);
}

function enterCrop(cellEl) {
  exitCrop();
  const g = cellEl._geom;
  const pg = pageById(cellEl.dataset.page);
  if (pg?.locked) return toast('La página está bloqueada', 'err');
  const c = { el: cellEl, photo: cellEl.dataset.photo, crop: { ...g.crop }, changed: false };
  const norm = () => { const b = cropBox(g.pw, g.ph, g.cw, g.ch, c.crop.cx, c.crop.cy, c.crop.zoom); c.crop.cx = b.cx; c.crop.cy = b.cy; };
  norm();
  const redraw = () => { applyCrop(g.img, g.pw, g.ph, g.cw, g.ch, c.crop); c.changed = true; };
  const pointers = new Map();
  let pinch0 = null;
  const onDown = (e) => { e.preventDefault(); e.stopPropagation(); cellEl.setPointerCapture(e.pointerId); pointers.set(e.pointerId, { x: e.clientX, y: e.clientY }); if (pointers.size === 2) { const [a, b] = [...pointers.values()]; pinch0 = { d: Math.hypot(a.x - b.x, a.y - b.y), z: c.crop.zoom }; } };
  const onMove = (e) => {
    const prev = pointers.get(e.pointerId); if (!prev) return;
    const cur = { x: e.clientX, y: e.clientY };
    pointers.set(e.pointerId, cur);
    if (pointers.size === 1) {
      const r = g.img.getBoundingClientRect();
      c.crop.cx -= (cur.x - prev.x) / r.width;
      c.crop.cy -= (cur.y - prev.y) / r.height;
    } else if (pointers.size === 2 && pinch0) {
      const [a, b] = [...pointers.values()];
      c.crop.zoom = clamp(pinch0.z * Math.hypot(a.x - b.x, a.y - b.y) / pinch0.d, 1, 4);
    }
    norm(); redraw();
  };
  const onUp = (e) => { pointers.delete(e.pointerId); if (pointers.size < 2) pinch0 = null; };
  const onWheel = (e) => { e.preventDefault(); c.crop.zoom = clamp(c.crop.zoom * Math.exp(-e.deltaY * 0.0015), 1, 4); norm(); redraw(); };
  cellEl.addEventListener('pointerdown', onDown);
  cellEl.addEventListener('pointermove', onMove);
  cellEl.addEventListener('pointerup', onUp);
  cellEl.addEventListener('pointercancel', onUp);
  cellEl.addEventListener('wheel', onWheel, { passive: false });
  c.detach = () => {
    cellEl.removeEventListener('pointerdown', onDown); cellEl.removeEventListener('pointermove', onMove);
    cellEl.removeEventListener('pointerup', onUp); cellEl.removeEventListener('pointercancel', onUp); cellEl.removeEventListener('wheel', onWheel);
  };
  cellEl.classList.add('cropping');
  c.hint = h('div', { class: 'crop-hint' }, 'Arrastra para encuadrar · rueda o pellizco para zoom  ',
    h('button', { class: 'btn small', style: 'margin-left:6px', onclick: (e) => { e.stopPropagation(); exitCrop(); } }, 'Listo'));
  cellEl.closest('.stage').append(c.hint);
  state.cropping = c;
}

function cellMenu(photo, pageId, x, y) {
  const p = P();
  const ph = p.photos[photo];
  showMenu(x, y, [
    { label: 'Reencuadrar', action: () => { const el = document.querySelector(`.stage .cell[data-photo="${photo}"]`); el && enterCrop(el); } },
    { label: 'Rotar 90°', action: () => sendOps([{ op: 'rotate_photo', photo, deg: 90 }]) },
    { label: 'Quitar a la bandeja', action: () => sendOps([{ op: 'remove_to_tray', photo }]) },
    { label: 'Enviar a otra página…', action: async () => {
      const v = await promptDlg('Enviar a otra página', `Número de página (1–${p.pages.length})`, '', 'number');
      const i = parseInt(v, 10) - 1;
      if (p.pages[i] && p.pages[i].id !== pageId) sendOps([{ op: 'move_photo', photo, page: p.pages[i].id }]);
    } },
    { label: `Ver original (${ph.filename})`, action: () => window.open(`/api/photos/${state.pid}/${photo}/original`, '_blank') },
  ]);
}

let changingN = false;
async function changePageN(pg, n) {
  if (changingN || (n === pg.n && n === pg.photo_ids.length)) return;
  changingN = true;
  const mode = await choose(`Cambiar a ${n} fotos`, 'Elige cómo reajustar las fotos:', [
    { value: 'shift', label: 'Desplazar a las páginas siguientes', hint: 'Mantiene el orden cronológico; toma o cede fotos de las páginas siguientes hasta la primera bloqueada.' },
    { value: 'local', label: 'Solo esta página', hint: 'Las sobrantes van a la bandeja y las que faltan se toman de ella.' },
  ]);
  changingN = false;
  if (mode) sendOps([{ op: 'set_page_n', page: pg.id, n, mode }]);
  else state.rerender && state.rerender();
}

async function showAlternatives(pg) {
  let alts;
  try { alts = await api('POST', `/api/projects/${state.pid}/pages/${pg.id}/alternatives`); } catch (e) { return toast(e.message, 'err'); }
  if (!alts.length) return toast('La página no tiene fotos');
  await openDialog((box, close) => {
    const grid = h('div', { class: 'alts' });
    alts.forEach((a, i) => {
      const b = h('button', { class: `alt${a.current ? ' current' : ''}`, onclick: () => { close(); if (!a.current) sendOps([{ op: 'set_layout', page: pg.id, tree: a.tree }]); } },
        renderPageEl(pg, { cells: a.cells }), `${i === 0 ? 'Mejor · ' : ''}recorte ${(a.crop * 100).toFixed(0)} %`);
      grid.append(b);
    });
    box.append(h('h2', {}, 'Plantillas alternativas'), grid, h('div', { class: 'actions' }, h('button', { class: 'btn', onclick: () => close() }, 'Cerrar')));
  });
}

async function viewEditor(pid, pageId) {
  const p = await loadProject(pid);
  if (!p.pages.length) { location.hash = `#/p/${pid}/config`; return; }
  state.pageId = pageById(pageId) ? pageId : p.pages[0].id;
  setChrome([{ label: 'Proyectos', href: '#/' }, { label: p.name, href: `#/p/${pid}` }, { label: 'Editor' }],
    [h('button', { class: 'btn primary', onclick: () => exportDialog() }, 'Exportar')]);

  const strip = h('div', { class: 'strip' });
  const stage = h('div', { class: 'stage', 'data-drop': 'stage' });
  const toolbar = h('div', { class: 'toolbar' });
  const tray = h('div', { class: 'tray', 'data-drop': 'tray' });
  const editor = h('div', { class: 'editor' }, toolbar, strip, stage, tray);
  app.replaceChildren(editor);
  let stripSheet = false;
  let stageRO = null;

  stage.addEventListener('pointerdown', (e) => {
    if (state.cropping && !state.cropping.el.contains(e.target) && !e.target.closest('.crop-hint')) exitCrop();
    if (!e.target.closest('.cell') && state.selected) { state.selected = null; stage.querySelectorAll('.cell.selected').forEach((c) => c.classList.remove('selected')); }
  });

  function renderToolbar(pg, idx) {
    const nInput = h('input', { type: 'number', min: 1, max: 12, value: pg.n, title: 'Fotos en esta página' });
    nInput.onchange = () => changePageN(pg, clamp(parseInt(nInput.value, 10) || pg.n, 1, 12));
    const more = h('button', { class: 'btn icon', 'aria-label': 'Más', html: ICON.more });
    more.onclick = () => menuFromButton(more, [
      { label: 'Insertar página antes', action: () => sendOps([{ op: 'insert_page', index: idx, n: P().settings.n_per_page }]).then(() => gotoPage(P().pages[idx].id)) },
      { label: 'Insertar página después', action: () => sendOps([{ op: 'insert_page', index: idx + 1, n: P().settings.n_per_page }]).then(() => gotoPage(P().pages[idx + 1].id)) },
      { label: 'Añadir fotos al proyecto', action: addPhotos },
      { label: 'Exportar esta página', action: () => exportDialog(String(idx + 1)) },
      { label: 'Configuración del proyecto', action: () => { location.hash = `#/p/${pid}/config`; } },
      { label: 'Eliminar página', danger: true, action: async () => {
        const nextId = (P().pages[idx + 1] || P().pages[idx - 1] || {}).id;
        await sendOps([{ op: 'delete_page', page: pg.id }]);
        if (nextId) gotoPage(nextId); else location.hash = `#/p/${pid}/config`;
      } },
    ]);
    const nPages = P().pages.length;
    toolbar.replaceChildren(
      h('a', { class: 'btn icon', href: `#/p/${pid}`, title: 'Vista general', html: ICON.home }),
      h('button', { class: 'btn icon only-mobile', title: 'Páginas', html: ICON.pages, onclick: () => { stripSheet = !stripSheet; strip.classList.toggle('sheet', stripSheet); } }),
      h('span', { class: 'sep' }),
      h('button', { class: 'btn icon', title: 'Anterior (←)', html: ICON.back, disabled: idx === 0, onclick: () => gotoPage(P().pages[idx - 1].id) }),
      h('span', { class: 'pnum' }, `${idx + 1} / ${nPages}`),
      h('button', { class: 'btn icon', title: 'Siguiente (→)', html: ICON.next, disabled: idx === nPages - 1, onclick: () => gotoPage(P().pages[idx + 1].id) }),
      h('span', { class: 'sep' }),
      h('label', {}, h('span', { class: 'hide-mobile' }, 'Fotos'), nInput),
      h('button', { class: 'btn', title: 'Plantillas alternativas', onclick: () => showAlternatives(pg) }, icon('grid'), h('span', { class: 'hide-mobile' }, 'Plantillas')),
      h('button', { class: `btn${pg.locked ? ' active' : ''}`, title: 'Bloquear página (L)', onclick: () => sendOps([{ op: 'lock_page', page: pg.id, locked: !pg.locked }]) }, icon('lock'), h('span', { class: 'hide-mobile' }, pg.locked ? 'Bloqueada' : 'Bloquear')),
      h('span', { class: 'sep' }),
      h('button', { class: 'btn icon', title: 'Deshacer (Ctrl+Z)', html: ICON.undo, disabled: !state.undo.length, onclick: undo }),
      h('button', { class: 'btn icon', title: 'Rehacer (Ctrl+Y)', html: ICON.redo, disabled: !state.redo.length, onclick: redo }),
      h('span', { class: 'grow' }),
      more,
    );
  }

  function renderStrip() {
    const p = P();
    strip.replaceChildren(...p.pages.map((pg, i) => {
      const sp = h('div', { class: `sp${pg.id === state.pageId ? ' current' : ''}`, 'data-drop': 'strippage', 'data-page': pg.id, onclick: () => { stripSheet = false; strip.classList.remove('sheet'); gotoPage(pg.id); } },
        renderPageEl(pg), h('span', { class: 'num' }, `${i + 1}${pg.locked ? ' 🔒' : ''}`));
      return sp;
    }));
    const cur = strip.querySelector('.sp.current');
    if (cur) cur.scrollIntoView({ block: 'nearest' });
  }

  function renderStage() {
    const pg = pageById(state.pageId);
    const pageEl = renderPageEl(pg, { kind: 'preview', interactive: true, emptyText: 'Página vacía: arrastra fotos desde la bandeja o desde otras páginas' });
    stage.dataset.page = pg.id;
    stage.replaceChildren(pageEl);
    stageRO && stageRO.disconnect();
    stageRO = fitInto(pageEl, stage);
    state.observers = [stageRO];
    for (const cell of pageEl.querySelectorAll('.cell')) {
      const photo = cell.dataset.photo;
      attachDrag(cell, () => (pg.locked ? (toast('La página está bloqueada', 'err'), null) : { type: 'cell', photo, page: pg.id }), {
        ghostSrc: () => photoUrl(photo),
        onTap: () => { stage.querySelectorAll('.cell.selected').forEach((c) => c.classList.remove('selected')); cell.classList.add('selected'); state.selected = photo; },
        onDoubleTap: () => enterCrop(cell),
        onContext: (x, y) => cellMenu(photo, pg.id, x, y),
      });
      cell.addEventListener('dblclick', () => enterCrop(cell));
    }
  }

  function renderTray() {
    const p = P();
    const items = h('div', { class: 'tray-items' });
    if (!p.tray.length) items.append(h('span', { class: 'tray-empty' }, 'Bandeja vacía. Arrastra aquí una foto para quitarla de la página.'));
    for (const photo of p.tray) {
      const img = h('img', { src: photoUrl(photo), alt: p.photos[photo]?.filename || '', loading: 'lazy', draggable: 'false', 'data-drop': 'trayitem', 'data-photo': photo, title: p.photos[photo]?.filename });
      attachDrag(img, () => ({ type: 'tray', photo }), {
        ghostSrc: () => photoUrl(photo),
        onContext: (x, y) => showMenu(x, y, [
          { label: 'Añadir a esta página', action: () => sendOps([{ op: 'add_from_tray', photo, page: state.pageId }]) },
          { label: 'Rotar 90°', action: () => sendOps([{ op: 'rotate_photo', photo, deg: 90 }]) },
          { label: 'Ver original', action: () => window.open(`/api/photos/${state.pid}/${photo}/original`, '_blank') },
        ]),
        onDoubleTap: () => sendOps([{ op: 'add_from_tray', photo, page: state.pageId }]),
      });
      items.append(img);
    }
    tray.replaceChildren(h('div', { class: 'tray-head' }, h('b', {}, `Bandeja (${p.tray.length})`), h('span', { class: 'hide-mobile' }, '· arrastra sobre una foto para sustituirla o sobre la página para añadirla')), items);
  }

  const render = (keepDrag = false) => {
    if (!pageById(state.pageId)) state.pageId = P().pages[0]?.id;
    if (!state.pageId) { location.hash = `#/p/${pid}/config`; return; }
    const idx = pageIndex(state.pageId);
    const pg = P().pages[idx];
    renderToolbar(pg, idx);
    renderStage();
    if (!keepDrag || !drag.active) { renderStrip(); renderTray(); }
    else strip.querySelectorAll('.sp').forEach((sp) => sp.classList.toggle('current', sp.dataset.page === state.pageId));
  };
  state.rerender = render;

  document.onkeydown = (e) => {
    if (e.target.closest('input,select,textarea') || document.querySelector('.backdrop')) return;
    const k = e.key;
    if ((e.ctrlKey || e.metaKey) && k.toLowerCase() === 'z') { e.preventDefault(); e.shiftKey ? redo() : undo(); return; }
    if ((e.ctrlKey || e.metaKey) && k.toLowerCase() === 'y') { e.preventDefault(); redo(); return; }
    if (k === 'Escape' || k === 'Enter') { if (state.cropping) { exitCrop(k === 'Enter' || true); } return; }
    if (state.cropping) return;
    const idx = pageIndex(state.pageId);
    if (k === 'ArrowLeft' && idx > 0) gotoPage(P().pages[idx - 1].id);
    else if (k === 'ArrowRight' && idx < P().pages.length - 1) gotoPage(P().pages[idx + 1].id);
    else if (k.toLowerCase() === 'l') { const pg = P().pages[idx]; sendOps([{ op: 'lock_page', page: pg.id, locked: !pg.locked }]); }
    else if ((k === 'Delete' || k === 'Backspace') && state.selected) sendOps([{ op: 'remove_to_tray', photo: state.selected }]);
    else if (k.toLowerCase() === 'r' && state.selected) sendOps([{ op: 'rotate_photo', photo: state.selected, deg: 90 }]);
  };
  render();
}

// ======================================================================= router
async function route() {
  if (state.cropping) exitCrop();
  cleanupView();
  const parts = location.hash.replace(/^#\/?/, '').split('/').filter(Boolean);
  try {
    if (!parts.length) return await viewProjects();
    if (parts[0] === 'new') return await viewNew();
    if (parts[0] === 'p' && parts[1]) {
      if (parts[2] === 'config') return await viewConfig(parts[1]);
      if (parts[2] === 'page') return await viewEditor(parts[1], parts[3]);
      return await viewOverview(parts[1]);
    }
    location.hash = '#/';
  } catch (e) {
    if (e.status === 404) { toast('No encontrado', 'err'); location.hash = '#/'; }
    else { console.error(e); toast(e.message, 'err'); }
  }
}
window.addEventListener('hashchange', route);
route();
