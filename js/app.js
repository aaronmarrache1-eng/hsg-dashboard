/* HSG Exams tracker — progress + on-track dashboard.
   Plan lives in data/plan.js (original dates). Progress + reschedules live in localStorage:
   S.done[id]   = {on, part, note}       tick (date it was ticked)
   S.moved[id]  = {date, start, end, why} rescheduled position (overrides the plan)
   S.closed[d]  = true                    day confirmed with "That's all for today" (or auto-closed)
   S.usedCatch[catchupId] = taskId        a Catch-up block that now holds a rescheduled task */
(() => {
'use strict';
const P = window.PLAN;
const KEY = 'hsgTracker:v1';
const DEFAULT = { done: {}, logs: [], moved: {}, closed: {}, usedCatch: {}, dropped: {}, moveLog: [], lastReport: null, seenMoves: 0, reportTo: '', lastSentFor: '', cards: {}, cardDay: {}, cardOpen: {} };
let S;
try { S = Object.assign(structuredClone(DEFAULT), JSON.parse(localStorage.getItem(KEY) || '{}')); } catch (e) { S = structuredClone(DEFAULT); }
const save = () => localStorage.setItem(KEY, JSON.stringify(S));
// Claude replanned (new plan version): the plan already places the missed blocks, so drop the in-browser
// moves made under the old plan (ticks are kept) and treat the days before the replan as handled.
if (P.replannedOn && S.planVersion !== P.version) {
  Object.assign(S, { moved: {}, usedCatch: {}, dropped: {}, moveLog: [], seenMoves: 0 });
  for (const t of P.tasks) if (t.date && t.date < P.replannedOn) S.closed[t.date] = true;
  for (const [id, on] of Object.entries(P.preDone || {})) if (!S.done[id] || S.done[id].part) S.done[id] = { on, part: false, note: 'reported to Claude' };
  S.planVersion = P.version;
  localStorage.setItem(KEY, JSON.stringify(S));
}

const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const SUB = Object.fromEntries(P.subjects.map(s => [s.id, s]));
const pad = n => String(n).padStart(2, '0');
const iso = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const parse = s => { const [y, m, d] = s.split('-').map(Number); return new Date(y, m - 1, d); };
const addDays = (s, n) => { const d = parse(s); d.setDate(d.getDate() + n); return iso(d); };
const diffDays = (a, b) => Math.round((parse(b) - parse(a)) / 864e5);
const fmt = (s, o = { weekday: 'short', day: 'numeric', month: 'short' }) => parse(s).toLocaleDateString('en-GB', o);
const today = new URLSearchParams(location.search).get('today') || iso(new Date());
const COUNTED = t => t.kind === 'study' || t.kind === 'review';
const isDone = id => S.done[id] && !S.done[id].part;
const hm = m => m >= 60 ? `${Math.floor(m / 60)}h${m % 60 ? pad(m % 60) : ''}` : `${m} min`;
const toMin = s => { const [h, m] = s.split(':').map(Number); return h * 60 + m; };
const toHM = m => `${pad(Math.floor(m / 60))}:${pad(m % 60)}`;
const key = t => t.date + (t.start || '00:00');
const ppEndOf = subj => (P.ppEndBy && P.ppEndBy[subj]) || P.ppEnd;
const END = P.end || P.examDay;

function toast(msg) { const t = $('#toast'); t.textContent = msg; t.classList.add('on'); clearTimeout(toast.h); toast.h = setTimeout(() => t.classList.remove('on'), 2200); }

/* ---------------------------------------------------------------- live schedule = plan + moves */
const ORIG = Object.fromEntries(P.tasks.map(t => [t.id, t]));
let T = {}, DAYS = {};
const BASECAP = {}; // study blocks per day in the original plan
P.tasks.forEach(t => { if (COUNTED(t) || t.kind === 'catchup') BASECAP[t.date] = (BASECAP[t.date] || 0) + 1; });
function rebuild() {
  T = {}; DAYS = {};
  P.tasks.forEach(o => {
    const m = S.moved[o.id];
    const t = { ...o, planned: o.date, ...(m ? { date: m.date, start: m.start, end: m.end, why: m.why } : {}) };
    if (o.kind === 'catchup' && S.usedCatch[o.id]) t.hidden = true;
    if (o.extra || S.dropped[o.id]) { t.hidden = true; t.isExtra = true; }
    T[o.id] = t;
    if (!t.hidden) (DAYS[t.date] = DAYS[t.date] || []).push(t.id);
  });
  Object.values(DAYS).forEach(ids => ids.sort((a, b) => (T[a].start !== '') - (T[b].start !== '') || (T[a].start || '').localeCompare(T[b].start || '')));
}
rebuild();

/* ---------------------------------------------------------------- smart rescheduling */
const load = d => (DAYS[d] || []).filter(i => COUNTED(T[i]) && !isDone(i)).length;
function placeOn(d, task) {
  // time: right after the last timed block of that day (+15 min); untimed if it would end after 21:30
  const timed = (DAYS[d] || []).map(i => T[i]).filter(t => t.start && t.kind !== 'exam');
  const endMax = timed.reduce((a, t) => Math.max(a, toMin(t.end)), toMin('08:15'));
  const st = endMax + 15, en = st + (task.min || 90);
  return en <= toMin('21:30') ? { start: toHM(st), end: toHM(en) } : { start: '', end: '' };
}
function findSlot(task, notBefore) {
  const pe = ppEndOf(task.subj);
  const deadline = task.phase === 'content' ? P.contentDeadline[task.subj] : pe;
  const studyDays = Object.keys(BASECAP).filter(d => d >= notBefore && d <= pe).sort();
  // 1) a free Catch-up block before the deadline
  for (const d of studyDays) {
    if (d > deadline) break;
    const c = (DAYS[d] || []).map(i => T[i]).find(t => t.kind === 'catchup' && !S.usedCatch[t.id] && !isDone(t.id));
    if (c) { S.usedCatch[c.id] = task.id; return { date: d, start: c.start, end: c.end, via: 'Catch-up' }; }
  }
  // 2) the lightest day before the deadline that still has room (plan + 1 extra block)
  const room = studyDays.filter(d => d <= deadline && load(d) < BASECAP[d] + 1);
  if (room.length) {
    const d = room.reduce((a, b) => (load(b) - BASECAP[b] < load(a) - BASECAP[a] ? b : a));
    return { date: d, ...placeOn(d, task) };
  }
  // 3) no room: never cut — add an extra block on the lightest day before the deadline (you decide how to fit it)
  const extra = studyDays.filter(d => d <= deadline);
  if (extra.length) {
    const d = extra.reduce((a, b) => (load(b) - BASECAP[b] < load(a) - BASECAP[a] ? b : a));
    return { date: d, ...placeOn(d, task), via: 'extra' };
  }
  // 4) still no room: first day after the deadline with room (= late)
  const late = studyDays.find(d => d > deadline && load(d) < BASECAP[d] + 1) || pe;
  return { date: late, ...placeOn(late, task), late: true };
}
function setPos(id, pos, why) {
  const o = ORIG[id];
  if (pos.date === o.date && pos.start === o.start) delete S.moved[id];
  else S.moved[id] = { date: pos.date, start: pos.start, end: pos.end, why };
}
/* Missed tasks keep their subject's order: each takes the next slot of the same subject,
   the rest of that subject's queue shifts one slot later, and the blocks that fall off the end get a new slot. */
const seq = id => key(ORIG[id]); // canonical order = original plan order
const groupOf = t => Object.values(T).filter(x => !x.hidden && x.subj === t.subj && x.phase === t.phase && COUNTED(x) && !isDone(x.id) && !P.pinned.includes(x.id));
// Try to fit a missed block after its unfinished predecessors and before its next successor; nothing else moves.
function insertBetween(task, start) {
  const g = groupOf(task).filter(x => x.id !== task.id && x.date >= start);
  const preds = g.filter(x => seq(x.id) < seq(task.id)), succs = g.filter(x => seq(x.id) > seq(task.id));
  const lo = preds.reduce((m, x) => (key(x) > m ? key(x) : m), start);
  const hiT = succs.sort((x, y) => key(x).localeCompare(key(y)))[0];
  const deadline = task.phase === 'content' ? P.contentDeadline[task.subj] : ppEndOf(task.subj);
  const loD = lo.slice(0, 10), hiD = hiT ? hiT.date : deadline;
  const days = Object.keys(BASECAP).filter(d => d >= loD && d <= hiD && d <= deadline).sort();
  const fits = (d, st) => { const ck = d + (st || '23:59'); return (lo.length === 10 ? d >= lo : ck > lo) && (!hiT || ck < key(hiT)); };
  for (const d of days) {
    const c = (DAYS[d] || []).map(i => T[i]).find(t => t.kind === 'catchup' && !S.usedCatch[t.id] && !isDone(t.id));
    if (c && fits(d, c.start)) { S.usedCatch[c.id] = task.id; return { date: d, start: c.start, end: c.end, via: 'Catch-up' }; }
  }
  const room = days.filter(d => load(d) < BASECAP[d] + 1 && fits(d, placeOn(d, task).start));
  if (!room.length) return null;
  const d = room.reduce((a, b) => (load(b) - BASECAP[b] < load(a) - BASECAP[a] ? b : a));
  return { date: d, ...placeOn(d, task) };
}
/* Missed blocks: 1) slot each in between its neighbours (only that block moves);
   2) if there's no room, shift the subject's queue one slot later (order kept) and give the overflow a new slot. */
function reschedule(missedIds, fromDay) {
  const start = addDays(fromDay, 1) > today ? addDays(fromDay, 1) : today;
  const moves = [];
  const groups = {};
  missedIds.forEach(id => { const t = T[id]; (groups[t.subj + '|' + t.phase] = groups[t.subj + '|' + t.phase] || []).push(id); });
  Object.values(groups).forEach(ids => {
    let missed = ids.slice().sort((a, b) => seq(a).localeCompare(seq(b)));
    let failed = false;
    missed = missed.filter(id => {
      const from = T[id].date;
      const pos = failed ? null : insertBetween(T[id], start);
      if (!pos) { failed = true; return true; }
      setPos(id, pos, pos.via === 'Catch-up' ? 'catchup' : 'missed'); rebuild();
      moves.push({ id, from, to: pos.date, late: false, missed: true, on: today });
      return false;
    });
    if (!missed.length) return;
    const t0 = T[missed[0]];
    const others = groupOf(t0).filter(x => !missed.includes(x.id) && x.date >= start && seq(x.id) > seq(missed[0]));
    const slots = others.map(x => ({ date: x.date, start: x.start, end: x.end })).sort((a, b) => key(a).localeCompare(key(b)));
    const items = [...missed, ...others.map(x => x.id)].sort((a, b) => seq(a).localeCompare(seq(b)));
    const before = Object.fromEntries(items.map(i => [i, T[i].date]));
    let prev = start;
    items.forEach((id, i) => {
      let pos;
      if (i < slots.length) pos = slots[i];
      else { rebuild(); pos = findSlot(T[id], prev); }
      setPos(id, pos, missed.includes(id) ? (pos.late ? 'late' : pos.via === 'Catch-up' ? 'catchup' : pos.via === 'extra' ? 'extra' : 'missed') : (pos.via === 'extra' ? 'extra' : 'shift'));
      rebuild(); prev = T[id].date;
      if (before[id] !== T[id].date) moves.push({ id, from: before[id], to: T[id].date, late: !!pos.late, missed: missed.includes(id), on: today });
    });
  });
  S.moveLog.push(...moves);
  save(); rebuild();
  return moves;
}
function closeDay(d) {
  const missed = (DAYS[d] || []).filter(i => COUNTED(T[i]) && !isDone(i));
  S.closed[d] = true;
  return missed.length ? reschedule(missed, d) : [];
}
// automatic: every past day you didn't close gets closed now, so nothing is left behind
function autoClose() {
  let moves = [];
  for (let d = P.start; d < today; d = addDays(d, 1)) if (!S.closed[d]) moves = moves.concat(closeDay(d));
  save();
  return moves;
}

/* ---------------------------------------------------------------- status maths */
function subjStatus(sid) {
  const all = Object.values(T).filter(t => t.subj === sid && COUNTED(t) && !t.isExtra);
  const content = all.filter(t => t.phase === 'content');
  const pp = all.filter(t => t.phase === 'pastpaper');
  const dueBefore = all.filter(t => t.planned < today); // vs the ORIGINAL plan
  const dueToday = all.filter(t => t.planned === today);
  const doneAll = all.filter(t => isDone(t.id));
  const net = doneAll.length - dueBefore.length;
  let state, label;
  if (net < 0) { state = 'bad'; label = `Behind · ${-net} block${net === -1 ? '' : 's'}`; }
  else if (net > dueToday.length) { state = 'blue'; label = `Ahead · ${net - dueToday.length} block${net - dueToday.length === 1 ? '' : 's'}`; }
  else { state = 'ok'; label = 'On track'; }
  const cDone = content.filter(t => isDone(t.id));
  const cLeft = content.filter(t => !isDone(t.id));
  const ppStart = P.ppStart[sid], deadline = P.contentDeadline[sid];
  const lastContent = content.map(t => t.date).sort().pop();
  const lateC = cLeft.filter(t => t.date > deadline);
  const lateP = pp.filter(t => !isDone(t.id) && t.date > ppEndOf(sid));
  const moved = all.filter(t => S.moved[t.id] && !isDone(t.id)).length;
  let verdict;
  if (today >= ppStart && cLeft.some(t => t.date < today || t.date >= ppStart)) {
    verdict = { s: 'bad', txt: `❌ Past-paper phase started ${fmt(ppStart)} but ${cLeft.length} content block${cLeft.length > 1 ? 's are' : ' is'} still open. Send the report to Claude to replan.` };
  } else if (today >= ppStart) {
    verdict = { s: 'ok', txt: `✅ Past-paper phase since ${fmt(ppStart)}. All content done.` };
  } else if (lateC.length) {
    verdict = { s: 'bad', txt: `❌ ${lateC.length} content block${lateC.length > 1 ? 's' : ''} no longer fit before ${fmt(ppStart)}, so past papers would start late. Add study time or send the report to Claude.` };
  } else if (moved) {
    verdict = { s: 'warn', txt: `⚠️ Still on time: past papers start ${fmt(ppStart)}, content now finishes ${fmt(lastContent)}. ${moved} block${moved > 1 ? 's were' : ' was'} rescheduled, so some days are fuller.` };
  } else {
    verdict = { s: 'ok', txt: `✅ Past papers start on time: ${fmt(ppStart)} (content finishes ${fmt(lastContent)}).` };
  }
  const extraMin = S.logs.filter(l => l.subj === sid).reduce((a, l) => a + (+l.min || 0), 0);
  const nextUp = all.filter(t => !isDone(t.id)).sort((a, b) => key(a).localeCompare(key(b))).slice(0, 3);
  const lastAll = all.map(t => t.date).sort().pop();
  const extras = Object.values(T).filter(t => t.subj === sid && t.isExtra);
  return { lastAll, extras, all, content, pp, cDone, cLeft, dueBefore, doneAll, state, label, verdict, lastContent, ppStart, extraMin, nextUp,
    lateP, ppDone: pp.filter(t => isDone(t.id)).length };
}
const overdueTasks = () => Object.values(T).filter(t => !t.hidden && t.date < today && COUNTED(t) && !isDone(t.id)).sort((a, b) => key(a).localeCompare(key(b)));

/* ---------------------------------------------------------------- ticking */
function setDone(id, part = false, note = '') { S.done[id] = { on: today, part, ...(note ? { note } : {}) }; save(); }
function toggle(id) {
  if (S.done[id] && !S.done[id].part) { delete S.done[id]; save(); toast('Unticked'); }
  else { setDone(id); toast(T[id].date !== today ? `Ticked (done ${fmt(today)})` : 'Nice — ticked ✓'); }
  render();
}

/* ---------------------------------------------------------------- task card */
function taskHTML(t, showDate = false) {
  const s = SUB[t.subj], d = S.done[t.id];
  const cls = ['task', t.kind, d ? (d.part ? 'part' : 'done') : ''].join(' ');
  const tickable = !['note', 'exam'].includes(t.kind);
  const meta = [];
  if (showDate) meta.push(`<span>${fmt(t.date)}</span>`);
  if (t.start) meta.push(`<span>${t.start}–${t.end}${t.tz ? ' 🌴 local time' : ''}</span>`);
  else if (t.min) meta.push(`<span>${t.min} min${S.moved[t.id] ? ' · fit it in' : ''}</span>`);
  if (s) meta.push(`<span class="pill" style="background:${s.color}1f;color:${s.color}">${s.emoji} ${s.short}</span>`);
  if (t.phase === 'pastpaper') meta.push('<span class="pill bad">Past paper</span>');
  if (t.kind === 'class') meta.push('<span class="pill">Class</span>');
  if (t.isExtra) meta.push('<span class="pill blue">➕ Extra</span>');
  if (t.extraBlock || t.why === 'extra') meta.push('<span class="pill warn">➕ extra block</span>');
  if (S.moved[t.id] && !d && !t.isExtra) meta.push(`<span class="pill ${t.why === 'late' ? 'bad' : 'blue'}">🔁 ${t.why === 'shift' ? 'shifted' : 'moved'} from ${fmt(t.planned, { day: 'numeric', month: 'short' })}</span>`);
  if (d && d.on !== t.date) meta.push(`<span class="pill ${d.part ? 'warn' : 'ok'}">${d.part ? 'partly' : 'done'} ${fmt(d.on, { day: 'numeric', month: 'short' })}</span>`);
  else if (d && d.part) meta.push('<span class="pill warn">partly</span>');
  return `<div class="${cls}" style="border-left-color:${s ? s.color : '#c5cfcd'}">
    ${tickable ? `<button class="box" data-tick="${t.id}" aria-label="tick">${d ? (d.part ? '◐' : '✓') : ''}</button>` : `<div class="box" style="border:0">${t.kind === 'exam' ? '🎯' : '•'}</div>`}
    <div class="body" data-open="${t.id}"><div class="t">${esc(t.title)}</div><div class="m">${meta.join('')}</div></div></div>`;
}
function bindTasks(root = document) {
  root.querySelectorAll('[data-tick]').forEach(b => b.onclick = e => { e.stopPropagation(); toggle(b.dataset.tick); });
  root.querySelectorAll('[data-open]').forEach(b => b.onclick = () => openTask(b.dataset.open));
}
function openTask(id) {
  const t = T[id], d = S.done[id], s = SUB[t.subj];
  sheet(`<div class="row"><span class="pill" style="${s ? `background:${s.color}1f;color:${s.color}` : ''}">${s ? s.emoji + ' ' + s.name : 'General'}</span>
      <span class="small">${t.isExtra ? '➕ Extra — whenever you find time' : fmt(t.date, { weekday: 'long', day: 'numeric', month: 'long' }) + (t.start ? ` · ${t.start}–${t.end}` : '')}</span></div>
    <h2 style="margin-top:10px">${esc(t.title)}</h2>
    ${S.moved[id] && !t.isExtra ? `<p class="small">🔁 Originally planned for ${fmt(t.planned, { weekday: 'long', day: 'numeric', month: 'long' })}.</p>` : ''}
    ${t.kind === 'flash' ? '<button class="btn wide" style="background:#7a4fd6;margin:8px 0" id="tCards">🃏 Start today\'s cards</button>' : ''}
    <p style="white-space:pre-line">${esc(t.desc || '')}</p>
    ${d ? `<p class="small">${d.part ? 'Marked partly done' : 'Ticked'} on ${fmt(d.on)}${d.note ? ` — “${esc(d.note)}”` : ''}</p>` : ''}
    ${['note', 'exam'].includes(t.kind) ? '' : `
    <label>Note (optional, e.g. where you stopped)</label><input type="text" id="tnote" value="${esc(d?.note || '')}">
    <div class="row" style="margin-top:12px">
      <button class="btn ok grow" id="tDone">✓ Done</button>
      <button class="btn warn grow" id="tPart">◐ Partly</button>
      ${d ? '<button class="btn ghost" id="tUndo">↺ Undo</button>' : ''}
    </div>`}
    <button class="btn ghost wide" style="margin-top:10px" id="tClose">Close</button>`);
  const note = () => ($('#tnote')?.value || '').trim();
  $('#tClose').onclick = closeSheet;
  if ($('#tCards')) $('#tCards').onclick = () => startCards();
  if ($('#tDone')) $('#tDone').onclick = () => { setDone(id, false, note()); closeSheet(); render(); toast('Ticked ✓'); };
  if ($('#tPart')) $('#tPart').onclick = () => { setDone(id, true, note()); closeSheet(); render(); toast('Partly done: the rest gets rescheduled when you close the day'); };
  if ($('#tUndo')) $('#tUndo').onclick = () => { delete S.done[id]; save(); closeSheet(); render(); };
}
function sheet(html) { const s = $('#sheet'); s.innerHTML = `<div class="in">${html}</div>`; s.classList.remove('hidden'); s.onclick = e => { if (e.target === s) closeSheet(); }; }
function closeSheet() { $('#sheet').classList.add('hidden'); }

/* ---------------------------------------------------------------- "That's all for today" */
function movesHTML(moves) {
  const cuts = moves.filter(x => x.cut);
  const m = moves.filter(x => x.missed);
  const sh = moves.filter(x => !x.missed && !x.cut);
  return `${m.map(x => `<div class="mv"><b>${esc(T[x.id].title)}</b><br><span class="small">${fmt(x.from)} → <b>${fmt(x.to)}</b>${T[x.id].start ? ' ' + T[x.id].start : ''}${x.late ? ' ⚠️ after its deadline' : ''}${S.usedCatch && Object.values(S.usedCatch).includes(x.id) && T[x.id].why === 'catchup' ? ' (in the Catch-up block)' : ''}</span></div>`).join('')}
    ${cuts.map(x => `<p class="small" style="margin-top:8px">➕ No room left before the deadline, so the practice block <b>${esc(ORIG[x.id].title)}</b> moved to your Extras list (do it when you find time) to make space for ${esc(ORIG[x.for].title)}.</p>`).join('')}
    ${sh.length ? `<p class="small" style="margin-top:8px">To keep the order, ${sh.length} later block${sh.length > 1 ? 's' : ''} of the same subject${sh.length > 1 ? ' each moved' : ' moved'} one slot back.</p>` : ''}`;
}
function openEndDay(d = today) {
  const list = (DAYS[d] || []).map(i => T[i]).filter(t => !['note', 'exam'].includes(t.kind));
  sheet(`<h2 style="margin-top:0">✅ That's all for ${d === today ? 'today' : fmt(d)}</h2>
    <p class="sub">Check what you actually did. Everything left unticked gets rescheduled automatically. Study blocks move to the best free slot before that subject's deadline.</p>
    <div class="endlist">${list.map(t => `<label class="endrow"><input type="checkbox" data-end="${t.id}" ${isDone(t.id) ? 'checked' : ''}>
      <span><b>${esc(t.title)}</b><br><span class="small">${t.start ? t.start + '–' + t.end + ' · ' : ''}${SUB[t.subj] ? SUB[t.subj].short : t.kind === 'flash' ? 'Flashcards' : t.kind === 'routine' ? 'Routine' : ''}${COUNTED(t) ? '' : ' · not rescheduled'}</span></span></label>`).join('')}</div>
    <div class="row" style="margin-top:14px"><button class="btn ok grow" id="endGo">Confirm & reschedule the rest</button><button class="btn ghost" id="endNo">Cancel</button></div>`);
  $('#endNo').onclick = closeSheet;
  $('#endGo').onclick = () => {
    document.querySelectorAll('[data-end]').forEach(c => {
      const id = c.dataset.end;
      if (c.checked && !isDone(id)) S.done[id] = { on: today, part: false };
      if (!c.checked && isDone(id)) delete S.done[id];
    });
    save();
    const moves = closeDay(d);
    S.seenMoves = S.moveLog.length; save();
    render();
    const n = moves.filter(x => x.missed).length;
    sheet(`<h2 style="margin-top:0">${n ? '🔁 Rescheduled' : '🎉 Day closed'}</h2>
      ${n ? `<p class="sub">${n} unfinished block${n > 1 ? 's were' : ' was'} moved:</p>${movesHTML(moves)}` : '<p>Everything done. Nice work!</p>'}
      <button class="btn ok wide" style="margin-top:14px" id="endSend">📤 Send to Claude (updates your calendar)</button>
      <button class="btn ghost wide" style="margin-top:8px" id="endOk">Not now</button>`);
    $('#endOk').onclick = () => { closeSheet(); render(); };
    $('#endSend').onclick = () => { closeSheet(); sendDay(d); };
  };
}

/* ---------------------------------------------------------------- send the day to Claude (e-mail -> calendar sync) */
// The e-mail goes to the user's own inbox; a scheduled Claude job reads it and moves the Google Calendar blocks
// to match the dashboard. The address is asked once and kept on this device only (never in the public code).
function syncBlock() {
  const done = Object.keys(S.done).filter(id => T[id] && isDone(id)).sort();
  const mv = Object.fromEntries(Object.entries(S.moved).filter(([id]) => T[id]).map(([id, m]) => [id, `${m.date} ${m.start || ''} ${m.end || ''}`.trim()]));
  return `HSG-SYNC v1\n${JSON.stringify({ plan: P.version, sent: today, done, mv })}\nEND-HSG-SYNC`;
}
function sendDay(d = today) {
  let to = S.reportTo;
  if (!to) {
    to = (prompt('Your e-mail address. The report goes to your own inbox, where Claude picks it up. Saved on this device only.') || '').trim();
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(to)) { toast('No valid e-mail, nothing sent'); return; }
    S.reportTo = to; save();
  }
  const list = (DAYS[d] || []).map(i => T[i]).filter(t => COUNTED(t));
  const lines = [`HSG dashboard: day report for ${fmt(d, { weekday: 'long', day: 'numeric', month: 'long' })}`, ''];
  list.forEach(t => lines.push(`${isDone(t.id) ? '✓' : '✗'} ${t.title}`));
  const mvNew = S.moveLog.filter(x => x.on === today && x.missed);
  if (mvNew.length) { lines.push('', 'Moved by the dashboard:'); mvNew.forEach(x => lines.push(`- ${T[x.id].title} → ${fmt(x.to)} ${T[x.id].start || ''}`)); }
  const logs = S.logs.filter(l => l.on === d);
  if (logs.length) { lines.push('', 'Other work:'); logs.forEach(l => lines.push(`- ${SUB[l.subj]?.short || 'Other'} ${l.min} min: ${l.text}`)); }
  lines.push('', 'Just tap Send. Claude updates your Google Calendar from this (next run: ~07:30 or ~23:30 Swiss time).', '', syncBlock());
  S.lastSentFor = d > (S.lastSentFor || '') ? d : S.lastSentFor; save();
  location.href = window.__lastMail = `mailto:${encodeURIComponent(to)}?subject=${encodeURIComponent('HSG day report ' + today)}&body=${encodeURIComponent(lines.join('\n'))}`;
  render();
}
const unsentDay = () => { const c = Object.keys(S.closed).filter(d => S.closed[d] && d >= P.start && d <= today).sort().pop(); return c && c > (S.lastSentFor || '') ? c : null; };

/* ---------------------------------------------------------------- log other work */
function openLog(prefSubj = '') {
  const open = Object.values(T).filter(t => COUNTED(t) && !isDone(t.id)).sort((a, b) => key(a).localeCompare(key(b)));
  const opts = sid => open.filter(t => !sid || t.subj === sid).map(t => `<option value="${t.id}">${fmt(t.date, { day: 'numeric', month: 'short' })} · ${esc(t.title)}</option>`).join('');
  sheet(`<h2 style="margin-top:0">📝 I did something else</h2>
    <p class="sub">Log work you did instead of (or on top of) the plan. Then tap “Report to Claude” in the Log tab so the calendar gets updated.</p>
    <label>Subject</label><select id="lSubj"><option value="">— choose —</option>${P.subjects.map(s => `<option value="${s.id}" ${s.id === prefSubj ? 'selected' : ''}>${s.emoji} ${s.name}</option>`).join('')}<option value="other">Other</option></select>
    <label>What did you do?</label><textarea id="lText" placeholder="e.g. Did Micro ch. 9 Game Theory summary instead of Problem Set 1–3"></textarea>
    <div class="row"><div class="grow"><label>Minutes</label><input type="number" id="lMin" value="60" min="5" step="5"></div>
      <div class="grow"><label>Date</label><input type="date" id="lDate" value="${today}"></div></div>
    <label>Does it cover a planned task?</label><select id="lTask"><option value="">No — extra / unplanned work</option>${opts(prefSubj)}</select>
    <div class="row" style="margin-top:8px"><label style="margin:0"><input type="radio" name="how" value="full" checked> fully</label><label style="margin:0"><input type="radio" name="how" value="part"> partly</label></div>
    <div class="row" style="margin-top:14px"><button class="btn ok grow" id="lSave">Save</button><button class="btn ghost" id="lCancel">Cancel</button></div>`);
  $('#lSubj').onchange = e => { $('#lTask').innerHTML = `<option value="">No — extra / unplanned work</option>${opts(e.target.value === 'other' ? '' : e.target.value)}`; };
  $('#lCancel').onclick = closeSheet;
  $('#lSave').onclick = () => {
    const subj = $('#lSubj').value, text = $('#lText').value.trim(), min = +$('#lMin').value || 0, on = $('#lDate').value || today;
    const taskId = $('#lTask').value, part = document.querySelector('input[name=how]:checked').value === 'part';
    if (!subj || !text) return toast('Pick a subject and say what you did');
    S.logs.push({ id: Date.now().toString(36), on, subj, text, min, taskId: taskId || null, part: taskId ? part : null });
    if (taskId) S.done[taskId] = { on, part, note: text };
    save(); closeSheet(); render(); toast('Logged ✓');
  };
}

/* ---------------------------------------------------------------- views */
let tab = location.hash.slice(1) || 'today';
let viewDay = today;

function vToday() {
  const list = (DAYS[viewDay] || []).map(i => T[i]);
  const tick = list.filter(t => !['note', 'exam'].includes(t.kind));
  const doneN = tick.filter(t => isDone(t.id)).length;
  const studyMin = list.filter(t => COUNTED(t)).reduce((a, t) => a + t.min, 0);
  const ppN = Object.values(P.ppStart).filter(d => viewDay >= d).length;
  const phase = ppN === 0 ? 'Content phase' : ppN === P.subjects.length ? 'Past papers only' : 'Past papers start';
  const od = viewDay === today ? overdueTasks() : [];
  const fresh = S.moveLog.slice(S.seenMoves).filter(x => x.missed || x.cut);
  const closed = S.closed[viewDay];
  return `<div class="hero">
    <div class="daynav"><button id="prevD">‹</button>
      <div style="text-align:center;flex:1"><div class="eyebrow">${viewDay === today ? 'Today' : viewDay < today ? 'Past day' : 'Upcoming'} · ${phase}</div>
      <h1>${fmt(viewDay, { weekday: 'long', day: 'numeric', month: 'long' })}</h1>
      <p>${tick.length ? `${doneN}/${tick.length} ticked · ${hm(studyMin)} of study blocks` : 'Nothing planned'}${closed ? ' · day closed ✓' : ''}</p></div>
      <button id="nextD">›</button></div>
    <div class="bar"><i style="width:${tick.length ? doneN / tick.length * 100 : 0}%"></i></div>
    ${viewDay !== today ? '<div style="text-align:center;margin-top:10px"><button class="btn sm ghost" id="toToday">Back to today</button></div>' : ''}
  </div>
  ${viewDay === today ? cardsNudge() : ''}
  ${viewDay === today && unsentDay() ? `<div class="card" style="border-left:5px solid var(--ok)"><b>📤 ${unsentDay() === today ? 'Today' : fmt(unsentDay())} isn't sent to Claude yet</b><p class="small">Send it so Claude moves the unfinished blocks in your Google Calendar too.</p><button class="btn ok wide" id="sendDayBtn">📤 Send to Claude</button></div>` : ''}
  ${viewDay === today && fresh.length ? `<div class="card" style="border-left:5px solid var(--blue)"><div class="row"><b class="grow">🔁 Rescheduled for you (${fresh.length})</b><button class="btn sm ghost" id="seenMv">Got it</button></div>
     <p class="small">Unticked blocks from days you didn't finish were moved automatically:</p>${movesHTML(S.moveLog.slice(S.seenMoves))}</div>` : ''}
  ${od.length ? `<div class="card" style="border-left:5px solid var(--bad)"><b>⏰ Overdue (${od.length})</b>
     <div class="tasks" style="margin-top:10px">${od.slice(0, 6).map(t => taskHTML(t, true)).join('')}</div></div>` : ''}
  <div class="tasks">${list.map(t => taskHTML(t)).join('') || (viewDay < P.start ? `<div class="card">Your plan starts <b>${fmt(P.start, { weekday: 'long', day: 'numeric', month: 'long' })}</b>. Tap › to see it.</div>` : '<p class="sub">No tasks this day.</p>')}</div>
  ${viewDay === today ? (() => { const ex = Object.values(T).filter(t => t.isExtra && (!isDone(t.id) || S.done[t.id].on === today)); return ex.length ? `<div class="card" style="border-left:5px solid var(--blue);margin-top:14px"><b>➕ Extra — whenever you find time (${ex.filter(t => !isDone(t.id)).length})</b><p class="small">Not scheduled on a day. Do one when you have a free hour or finish early. Tick it when done.</p><div class="tasks">${ex.map(t => taskHTML(t)).join('')}</div></div>` : ''; })() : ''}
  ${viewDay === today && !closed && tick.length ? '<button class="btn ok wide" style="margin-top:14px" id="endBtn">✅ That\'s all for today</button>' : ''}
  ${viewDay === today && closed ? '<button class="btn ghost wide" style="margin-top:14px" id="endBtn">✅ Day closed — review again</button>' : ''}
  ${viewDay === today ? `<button class="btn ${closed ? 'ok' : 'ghost'} wide" style="margin-top:8px" id="sendNow">📤 Send to Claude (updates your calendar)</button>` : ''}
  ${viewDay === today && !S.reportTo ? '<div class="card" style="margin-top:10px"><b>✉️ One-time setup</b><p class="small">Add your e-mail so “Send to Claude” works. It stays on this device only.</p><button class="btn wide" id="mailSet2">Add my e-mail</button></div>' : ''}
  <button class="btn ghost wide" style="margin-top:10px" id="logBtn">📝 I did something else / extra</button>
  <p class="small" style="text-align:center;margin-top:10px">Tap a task for the exact ecoreps instructions. Anything you don't tick is rescheduled when you close the day (or automatically the next morning). Send the day to Claude and your Google Calendar follows.</p>`;
}

function progBar(done, total, expected, color, big = false) {
  const pct = total ? Math.round(done / total * 100) : 0, ex = total ? Math.round(expected / total * 100) : 0;
  const diff = done - expected;
  const tag = diff < 0 ? `<b style="color:var(--bad)">${-diff} block${diff === -1 ? '' : 's'} behind</b>` : diff > 0 ? `<b style="color:var(--blue)">${diff} ahead</b>` : '<b style="color:var(--ok)">right on plan</b>';
  return `<div class="pbar${big ? ' big' : ''}"><div class="pfill" style="width:${pct}%;background:${color}"></div><div class="pexp" style="left:${ex}%"><span style="${ex < 15 ? 'left:0;transform:none' : ex > 85 ? 'left:auto;right:0;transform:none' : ''}">today's target</span></div></div>
    <div class="plab"><span>You: <b>${pct}%</b> (${done}/${total} blocks)</span><span>Target today: ${ex}% · ${tag}</span></div>`;
}
function vSubjects() {
  const st = P.subjects.map(s => [s, subjStatus(s.id)]);
  const c = k => st.filter(([, x]) => x.state === k).length;
  return `<h1>Are you on track?</h1><p class="sub">Blocks done vs. the original plan up to yesterday. Each subject: content first, then past papers only for the last 2–3 weeks before its exam.</p>
  ${(() => {
    const all = st.flatMap(([, x]) => x.all), done = all.filter(t => isDone(t.id)).length, exp = st.reduce((n, [, x]) => n + x.dueBefore.length, 0);
    const lastC = st.map(([, x]) => x.lastContent).sort().pop(), lastA = st.map(([, x]) => x.lastAll).sort().pop();
    return `<div class="card"><b>Everything until your last exam</b>${progBar(done, all.length, exp, 'var(--ink)', true)}
      <div class="kv"><b>All content done</b><span>${fmt(lastC, { weekday: 'short', day: 'numeric', month: 'long' })}</span><b>Everything done</b><span>${fmt(lastA, { weekday: 'short', day: 'numeric', month: 'long' })} (last exam ${fmt(END, { day: 'numeric', month: 'short' })})</span></div></div>`;
  })()}
  <div class="sumgrid"><div><b style="color:var(--blue)">${c('blue')}</b>ahead</div><div><b style="color:var(--ok)">${c('ok')}</b>on track</div><div><b style="color:var(--bad)">${c('bad')}</b>behind</div></div>
  ${st.map(([s, x]) => {
    const cp = x.content.length ? x.cDone.length / x.content.length : 1, pp = x.pp.length ? x.ppDone / x.pp.length : 0;
    return `<div class="card subj" style="border-left-color:${s.color}">
      <div class="head"><span style="font-size:24px">${s.emoji}</span><span class="nm">${s.name}</span><span class="pill ${x.state}">${x.label}</span></div>
      <div class="kv">
        ${s.before ? `<b>Done before 10 Dec</b><span>${esc(s.before)}</span>` : ''}
        ${P.exams ? `<b>Exam</b><span>${fmt(P.exams[s.id], { weekday: 'short', day: 'numeric', month: 'short' })}</span>` : ''}
        <b>Content</b><span>${x.cDone.length}/${x.content.length} blocks <span class="small">(${Math.round(cp * 100)}%)</span></span>
        <b>Past papers</b><span>${x.ppDone}/${x.pp.length} blocks · from ${fmt(x.ppStart)}</span>
        <b>Planned to date</b><span>${x.dueBefore.length} blocks due before today, ${x.doneAll.length} done</span>
        ${(P.afterExam[s.id] || []).length ? `<b>After 15 Jan</b><span>${P.afterExam[s.id].length} more past-paper blocks until your exam</span>` : ''}
        ${x.extras.length ? `<b>➕ Extras</b><span>${x.extras.filter(t => isDone(t.id)).length}/${x.extras.length} done (whenever you find time)</span>` : ''}
        ${x.extraMin ? `<b>Extra logged</b><span>${hm(x.extraMin)}</span>` : ''}
        <b>Priority</b><span>${s.priority}</span>
      </div>
      ${progBar(x.doneAll.length, x.all.length, x.dueBefore.length, s.color)}
      <div class="finish"><div><span class="small">Content finished</span><b>${fmt(x.lastContent)}</b></div><div><span class="small">Past papers from</span><b>${fmt(x.ppStart)}</b></div><div><span class="small">All planned work</span><b>${fmt(x.lastAll)}</b></div></div>
      <div class="verdict ${x.verdict.s}">${x.verdict.txt}</div>
      ${x.nextUp.length ? `<div class="small" style="margin-top:8px"><b>Next:</b> ${x.nextUp.map(t => `${fmt(t.date, { day: 'numeric', month: 'short' })} ${esc(t.title)}`).join(' · ')}</div>` : ''}
    </div>`;
  }).join('')}`;
}

function gantt() {
  const start = P.start, end = END, span = diffDays(start, end) + 1;
  const pos = d => Math.max(0, Math.min(100, diffDays(start, d) / span * 100));
  const rows = P.subjects.map(s => {
    const x = subjStatus(s.id);
    const cS = x.content.map(t => t.date).sort()[0] || start;
    const cE = addDays(x.lastContent || start, 1);
    const pE = addDays(x.pp.map(t => t.date).sort().pop() || x.ppStart, 1);
    const prog = x.all.length ? x.doneAll.length / x.all.length : 0;
    return `<div class="g-row"><div class="g-lab" style="color:${s.color}">${s.emoji} ${s.short}</div><div class="g-track">
      <div class="g-seg c" style="left:${pos(cS)}%;width:${pos(cE) - pos(cS)}%;background:${s.color}"></div>
      <div class="g-seg p" style="left:${pos(x.ppStart)}%;width:${pos(pE) - pos(x.ppStart)}%;background:${s.color}"></div>
      <div class="g-done" style="left:${pos(cS)}%;width:${(pos(pE) - pos(cS)) * prog}%"></div>
      ${P.exams ? `<div class="g-today" title="exam" style="left:${pos(P.exams[s.id])}%;background:#111;width:4px"></div>` : ''}
      <div class="g-today" style="left:${pos(today)}%"></div></div></div>`;
  }).join('');
  return `<div class="card"><b>Timeline to ${fmt(END, { day: 'numeric', month: 'short' })}</b>
    <div class="legend"><span><i style="background:#999;opacity:.4"></i>content</span><span><i style="background:#999"></i>past papers only</span><span><i style="background:rgba(15,42,42,.65)"></i>your progress</span><span><i style="background:var(--bad);width:3px"></i>today</span><span><i style="background:#555;width:4px"></i>exam</span></div>
    <div class="gantt">${rows}</div>
    <div class="g-axis"><span>${fmt(start, { day: 'numeric', month: 'short' })}</span><span>1 Jan</span><span>20 Jan</span><span>${fmt(END, { day: 'numeric', month: 'short' })} 🎯</span></div></div>`;
}

function weekTag(ds) {
  const ex = P.exams ? P.subjects.filter(s => ds.includes(P.exams[s.id])).map(s => s.short) : [];
  const vac = P.vacation && ds.some(d => d >= P.vacation[0] && d <= P.vacation[1]);
  return (vac ? ' · 🌴 vacation' : '') + (ex.length ? ` · 🎯 exam: ${ex.join(', ')}` : '');
}
function vPlan() {
  const dates = Object.keys(DAYS).sort();
  const weeks = {};
  dates.forEach(d => { const dt = parse(d); const mon = iso(new Date(dt.getFullYear(), dt.getMonth(), dt.getDate() - ((dt.getDay() + 6) % 7))); (weeks[mon] = weeks[mon] || []).push(d); });
  return `<h1>Plan</h1><p class="sub">Content first → past papers only (2–3 weeks before each exam) → exam. Rescheduled blocks show 🔁. You can tick any task on any day.</p>
  ${gantt()}
  ${P.notes.map(n => `<p class="small">• ${esc(n)}</p>`).join('')}
  ${Object.entries(weeks).map(([mon, ds]) => `<div class="week"><h3>Week of ${fmt(mon, { day: 'numeric', month: 'short' })}${weekTag(ds)}</h3>
    ${ds.map(d => {
      const list = DAYS[d].map(i => T[i]);
      const tick = list.filter(t => !['note', 'exam'].includes(t.kind));
      const subs = [...new Set(list.filter(t => t.subj && COUNTED(t)).map(t => SUB[t.subj].emoji))].join(' ');
      return `<details class="dayblk ${d === today ? 'today' : ''}" data-d="${d}" ${d === today ? 'open' : ''}><summary>
        <span class="d">${fmt(d)}${d === today ? ' · today' : ''}${S.closed[d] ? ' ✓' : ''}</span><span>${subs}</span>
        <span class="dots">${tick.map(t => `<i class="${isDone(t.id) ? 'on' : ''}"></i>`).join('')}</span></summary>
        <div class="tasks">${list.map(t => taskHTML(t)).join('')}</div></details>`;
    }).join('')}</div>`).join('')}`;
}

function report() {
  const since = S.lastReport;
  const lines = [`/replan — HSG dashboard report, ${fmt(today, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })}${since ? ` (changes since ${fmt(since)})` : ''}`, ''];
  const ticks = Object.entries(S.done).filter(([, d]) => !since || d.on >= since).sort((a, b) => a[1].on.localeCompare(b[1].on));
  lines.push('DONE / PARTLY DONE:');
  ticks.forEach(([id, d]) => { const t = T[id]; if (t) lines.push(`- ${d.part ? '◐ partly' : '✓'} ${t.title} (planned ${fmt(t.planned)}, ${d.part ? 'worked' : 'done'} ${fmt(d.on)})${d.note ? ` — note: ${d.note}` : ''}`); });
  if (!ticks.length) lines.push('- nothing ticked');
  const logs = S.logs.filter(l => !since || l.on >= since);
  lines.push('', 'OTHER WORK I DID (not as planned):');
  logs.forEach(l => lines.push(`- ${fmt(l.on)} · ${SUB[l.subj]?.short || 'Other'} · ${l.min} min: ${l.text}${l.taskId ? ` [${l.part ? 'partly covers' : 'covers'} “${T[l.taskId]?.title}”]` : ''}`));
  if (!logs.length) lines.push('- none');
  const mv = Object.keys(S.moved).filter(id => !isDone(id)).map(id => T[id]).sort((a, b) => key(a).localeCompare(key(b)));
  lines.push('', `RESCHEDULED BY THE DASHBOARD (${mv.length}) — please move these in Google Calendar:`);
  mv.forEach(t => lines.push(`- ${t.title}: ${fmt(t.planned)} ${ORIG[t.id].start} → ${fmt(t.date)} ${t.start || '(no fixed time)'}${t.tz ? ' (vacation, local time)' : ''}`));
  if (!mv.length) lines.push('- none');
  const ex = Object.values(T).filter(t => t.isExtra);
  if (ex.length) lines.push('', `EXTRAS LIST (${ex.filter(t => !isDone(t.id)).length} open):`);
  if (ex.length) ex.forEach(t => lines.push(`- ${isDone(t.id) ? '✓' : '☐'} ${t.title}${S.dropped[t.id] ? ' (moved here by the dashboard)' : ''}`));
  lines.push('', 'STATUS:');
  P.subjects.forEach(s => { const x = subjStatus(s.id); lines.push(`- ${s.short}: ${x.label}; content ${x.cDone.length}/${x.content.length}, past papers ${x.ppDone}/${x.pp.length}. ${x.verdict.txt.replace(/^[^ ]+ /, '')}`); });
  lines.push('', 'Please update the plan (dashboard + Google Calendar) to match.');
  return lines.join('\n');
}

function vLog() {
  const logs = [...S.logs].reverse();
  return `<h1>Log & report</h1><p class="sub">When you study something other than the plan, log it here. Then send the report to Claude: it updates the plan and your Google Calendar.</p>
  <button class="btn wide" id="logBtn">📝 Log work I did</button>
  <div class="card"><b>📤 Report to Claude</b><p class="small">Copies what you ticked, what you did instead, what the dashboard rescheduled, and the status per subject${S.lastReport ? ` since your last report (${fmt(S.lastReport)})` : ''}. Paste it into Claude Code.</p>
    <button class="btn ok wide" id="sendLog" style="margin-bottom:8px">📤 Send to Claude by e-mail (updates your calendar)</button>
    <div class="row"><button class="btn ghost grow" id="repBtn">Copy report</button><button class="btn ghost" id="repShow">Preview</button></div>
    <textarea id="repTxt" style="display:none;margin-top:10px;min-height:220px;font-size:13px" readonly></textarea></div>
  <h2>Logged work</h2>
  <div class="card loglist">${logs.map(l => `<div class="it"><div class="row"><b class="grow">${SUB[l.subj] ? SUB[l.subj].emoji + ' ' + SUB[l.subj].short : 'Other'} · ${l.min} min</b><span class="small">${fmt(l.on)}</span><button class="btn sm ghost" data-del="${l.id}">✕</button></div>
      <div>${esc(l.text)}</div>${l.taskId ? `<div class="small">${l.part ? 'Partly covers' : 'Covers'}: ${esc(T[l.taskId]?.title)}</div>` : ''}</div>`).join('') || '<p class="small">Nothing logged yet.</p>'}</div>
  <h2>Backup</h2>
  <div class="card"><p class="small">Progress is saved in this browser only. Export a backup now and then, or to move to another device.</p>
    <div class="row"><button class="btn ghost grow" id="exp">⬇️ Export</button><label class="btn ghost grow" style="margin:0">⬆️ Import<input type="file" id="imp" accept=".json" hidden></label></div>
    <button class="btn ghost wide" style="margin-top:8px" id="mailSet">✉️ Report e-mail: ${S.reportTo ? esc(S.reportTo) : 'not set'} (change)</button>
    <button class="btn ghost wide" style="margin-top:8px" id="unmv">Undo all reschedules (back to the original plan)</button>
    <button class="btn ghost wide" style="margin-top:8px;color:var(--bad)" id="rst">Reset all progress</button>
    <p class="small">Plan version ${esc(P.version)}</p></div>`;
}

/* ---------------------------------------------------------------- flashcards (spaced repetition)
   S.cards[id] = {b: box, due: 'YYYY-MM-DD', n: reviews, l: lapses}   S.cardDay[date] = cards reviewed that day
   S.cardOpen[subj|topic] = true  topic unlocked by hand ("I know this already")
   A card is active once its plan task (c.u) is ticked, and until its subject's exam is over. */
const CARDS = window.CARDS || [];
const IV = [0, 1, 2, 4, 7, 14, 30, 60]; // days until the next review, per box
const NEW_MAX = 12; // new cards per round (more rounds = more new cards)
const cKey = c => c.s + '|' + c.t;
const examOver = s => P.exams && P.exams[s] && P.exams[s] < today;
const unlocked = c => !c.u || isDone(c.u) || !!S.cardOpen[cKey(c)];
const active = c => unlocked(c) && !examOver(c.s);
const recentSubjs = () => { const from = addDays(today, -3); return new Set(Object.entries(S.done).filter(([id, d]) => d.on >= from && T[id] && T[id].subj).map(([id]) => T[id].subj)); };
const nextExamSubj = () => P.exams ? (Object.entries(P.exams).filter(([, d]) => d >= today).sort((a, b) => a[1].localeCompare(b[1]))[0] || [])[0] : null;
function cardStats(subj) {
  const pool = CARDS.filter(c => !subj || c.s === subj);
  const act = pool.filter(active);
  return { total: pool.length, active: act.length, due: act.filter(c => S.cards[c.id] && S.cards[c.id].due <= today).length, fresh: act.filter(c => !S.cards[c.id]).length };
}
function buildSession(subj = null, n = 20) {
  const rec = recentSubjs(), nx = nextExamSubj();
  const w = c => (rec.has(c.s) ? 2 : 0) + (c.s === nx ? 2 : 0);
  const pool = CARDS.filter(c => active(c) && (!subj || c.s === subj));
  const due = pool.filter(c => S.cards[c.id] && S.cards[c.id].due <= today)
    .sort((a, b) => w(b) - w(a) || S.cards[a.id].due.localeCompare(S.cards[b.id].due)).slice(0, n);
  const fresh = pool.filter(c => !S.cards[c.id]).map((c, i) => [c, i]).sort((a, b) => w(b[0]) - w(a[0]) || a[1] - b[1])
    .map(x => x[0]).slice(0, Math.max(0, Math.min(NEW_MAX, n - due.length)));
  let list = [...due, ...fresh];
  if (!list.length && subj) list = pool.filter(c => S.cards[c.id]).sort((a, b) => S.cards[a.id].due.localeCompare(S.cards[b.id].due)).slice(0, n); // nothing due: review ahead
  for (let i = list.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [list[i], list[j]] = [list[j], list[i]]; }
  return list;
}
const nextBox = (c, r) => { // r: 0 again, 1 hard, 2 good, 3 easy
  const o = S.cards[c.id];
  if (!o || !o.n) return [0, 1, 1, 3][r];
  return r === 0 ? 0 : r === 1 ? Math.max(1, o.b) : Math.min(IV.length - 1, o.b + (r === 3 ? 2 : 1));
};
function rate(c, r) {
  const o = S.cards[c.id] || { b: 0, n: 0, l: 0 }, b = nextBox(c, r);
  S.cards[c.id] = { b, due: addDays(today, r === 0 ? 0 : Math.max(1, IV[b])), n: o.n + 1, l: o.l + (r === 0 && o.n ? 1 : 0) };
  S.cardDay[today] = (S.cardDay[today] || 0) + 1;
  save();
}
const ivLabel = (c, r) => { if (r === 0) return 'again soon'; const d = Math.max(1, IV[nextBox(c, r)]); return d === 1 ? '1 day' : d + ' days'; };
function startCards(subj = null) {
  let q = buildSession(subj);
  if (!q.length) { toast(subj ? 'No cards unlocked for this subject yet' : 'Nothing due right now 🎉'); return; }
  const total = q.length; let done = 0, flipped = false;
  const show = () => {
    if (!q.length) return finish();
    const c = q[0], s = SUB[c.s];
    sheet(`<div class="row"><span class="pill" style="background:${s.color}1f;color:${s.color}">${s.emoji} ${s.short}</span><span class="small grow">${esc(c.t)}</span><span class="small">${Math.min(done + 1, total)} / ${total}</span></div>
      <div class="bar" style="margin:10px 0 4px"><i style="width:${done / total * 100}%"></i></div>
      <div class="fcard" id="fcard"><div class="fq">${esc(c.q)}</div>${flipped ? `<hr><div class="fa">${esc(c.a)}</div>` : ''}</div>
      ${flipped ? `<div class="rate">${['Again', 'Hard', 'Good', 'Easy'].map((l, i) => `<button class="btn ${['bad', 'warn', 'ok', ''][i]}" data-rate="${i}">${l}<small>${ivLabel(c, i)}</small></button>`).join('')}</div>`
        : '<button class="btn wide" id="flip" style="margin-top:12px">Show answer</button>'}
      <button class="btn ghost wide sm" style="margin-top:10px" id="fcStop">Stop for now</button>`);
    if ($('#flip')) $('#flip').onclick = () => { flipped = true; show(); };
    document.querySelectorAll('[data-rate]').forEach(b => b.onclick = () => answer(+b.dataset.rate));
    $('#fcStop').onclick = () => finish(true);
  };
  const answer = r => {
    const c = q.shift(); rate(c, r); flipped = false;
    if (r === 0) q.splice(Math.min(3, q.length), 0, c); else done++;
    show();
  };
  const finish = (stopped = false) => {
    document.onkeydown = null;
    const fc = (DAYS[today] || []).find(i => T[i].kind === 'flash');
    const ticked = fc && !isDone(fc) && (done >= Math.min(15, total) || !q.length);
    if (ticked) setDone(fc);
    sheet(`<h2 style="margin-top:0">🃏 ${stopped && q.length ? 'Paused' : 'Done!'}</h2>
      <p>${done} card${done === 1 ? '' : 's'} reviewed${S.cardDay[today] > done ? ` (${S.cardDay[today]} today)` : ''}.${ticked ? ' Your flashcard block is ticked ✓' : ''}</p>
      ${stopped && q.length ? `<p class="small">${q.length} left in this round. They stay due.</p>` : ''}
      ${!stopped && buildSession(subj).length ? `<button class="btn wide" style="background:#7a4fd6" id="fcMore">🃏 Another round (optional)</button>` : ''}
      <button class="btn ${stopped ? '' : 'ghost'} wide" style="margin-top:8px" id="fcOk">${stopped ? 'OK' : 'Done for today'}</button>`);
    $('#fcOk').onclick = () => { closeSheet(); render(); };
    if ($('#fcMore')) $('#fcMore').onclick = () => startCards(subj);
  };
  document.onkeydown = e => {
    if ($('#sheet').classList.contains('hidden')) { document.onkeydown = null; return; }
    if (!flipped && (e.key === ' ' || e.key === 'Enter') && $('#flip')) { e.preventDefault(); flipped = true; show(); }
    else if (flipped && '1234'.includes(e.key)) answer(+e.key - 1);
  };
  show();
}
function cardsNudge() {
  const st = cardStats(); const n = Math.min(20, st.due + Math.min(NEW_MAX, st.fresh));
  if (!n) return '';
  return `<div class="card" style="border-left:5px solid #7a4fd6"><div class="row"><b class="grow">🃏 ${n} flashcards ready</b><span class="small">≈ ${Math.max(5, Math.round(n * 0.5))} min</span></div>
    <p class="small">${st.due ? `${st.due} due for review` : 'Fresh cards'} from what you've studied. One tap, no setup.</p>
    <button class="btn wide" style="background:#7a4fd6" id="cardsGo">Start cards</button></div>`;
}
function vCards() {
  const all = cardStats(), nx = nextExamSubj();
  const subs = P.subjects.filter(s => CARDS.some(c => c.s === s.id));
  return `<h1>Flashcards</h1><p class="sub">Picked for you: cards are due again just before you'd forget them. New cards unlock when you tick the study block that covers them. Your next exam and what you studied lately come first.</p>
  <div class="card" style="border-left:5px solid #7a4fd6"><b>Today's round</b>
    <p>${all.due} due · ${all.fresh} new available · ${S.cardDay[today] || 0} reviewed today</p>
    <button class="btn wide" style="background:#7a4fd6" id="cardsGo">🃏 Start (20 cards max)</button></div>
  <h2>By subject</h2>
  ${subs.map(s => { const st = cardStats(s.id); const topics = [...new Set(CARDS.filter(c => c.s === s.id).map(c => c.t))];
    const locked = topics.filter(t => !CARDS.some(c => c.s === s.id && c.t === t && unlocked(c)));
    return `<div class="card"><div class="row"><b class="grow">${s.emoji} ${s.name}${s.id === nx ? ' <span class="pill bad">next exam</span>' : ''}${examOver(s.id) ? ' <span class="pill">exam done</span>' : ''}</b>
      <button class="btn sm" data-csub="${s.id}" ${st.active ? '' : 'disabled'}>Review</button></div>
      <p class="small">${st.active}/${st.total} unlocked · ${st.due} due · ${st.fresh} new</p>
      ${locked.length ? `<details><summary class="small">🔒 ${locked.length} topic${locked.length > 1 ? 's' : ''} locked until you study them</summary>
        ${locked.map(t => { const c = CARDS.find(x => x.s === s.id && x.t === t); return `<div class="row small" style="margin:6px 0"><span class="grow">${esc(t)}<br><span style="opacity:.7">unlocks with: ${esc(T[c.u] ? T[c.u].title : c.u)}</span></span><button class="btn sm ghost" data-cunlock="${esc(cKey(c))}">I know it</button></div>`; }).join('')}</details>` : ''}</div>`; }).join('')}
  <p class="small">New material (slides, summaries, exercises)? Give it to Claude: it turns it into cards here. ${CARDS.length} cards so far.</p>`;
}
function bindCards(v) {
  v.querySelectorAll('#cardsGo').forEach(b => b.onclick = () => startCards());
  v.querySelectorAll('[data-csub]').forEach(b => b.onclick = () => startCards(b.dataset.csub));
  v.querySelectorAll('[data-cunlock]').forEach(b => b.onclick = () => { S.cardOpen[b.dataset.cunlock] = true; save(); render(); toast('Unlocked'); });
}

const openDays = new Set();
function render(top = false) {
  document.querySelectorAll('#tabs button').forEach(b => b.classList.toggle('on', b.dataset.tab === tab));
  const v = $('#view');
  v.innerHTML = tab === 'subjects' ? vSubjects() : tab === 'plan' ? vPlan() : tab === 'log' ? vLog() : tab === 'cards' ? vCards() : vToday();
  bindCards(v);
  bindTasks(v);
  const nx = P.exams ? P.subjects.filter(s => P.exams[s.id] >= today).sort((a, b) => P.exams[a.id].localeCompare(P.exams[b.id]))[0] : null;
  const d = nx ? diffDays(today, P.exams[nx.id]) : -1;
  $('#count').textContent = !nx ? 'Exams done 🎉' : d === 0 ? `${nx.emoji} ${nx.short} exam today` : `${nx.emoji} ${nx.short} exam in ${d}d`;
  if ($('#logBtn')) $('#logBtn').onclick = () => openLog();
  if (tab === 'today') {
    $('#prevD').onclick = () => { viewDay = addDays(viewDay, -1); render(true); };
    $('#nextD').onclick = () => { viewDay = addDays(viewDay, 1); render(true); };
    if ($('#toToday')) $('#toToday').onclick = () => { viewDay = today; render(); };
    if ($('#endBtn')) $('#endBtn').onclick = () => openEndDay(today);
    if ($('#sendDayBtn')) $('#sendDayBtn').onclick = () => sendDay(unsentDay());
    if ($('#sendNow')) $('#sendNow').onclick = () => sendDay(today);
    if ($('#mailSet2')) $('#mailSet2').onclick = () => { const v = (prompt('Your e-mail address (the day reports go to your own inbox; saved on this device only):') || '').trim(); if (/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v)) { S.reportTo = v; save(); render(); toast('Saved'); } else toast('No valid e-mail'); };
    if ($('#seenMv')) $('#seenMv').onclick = () => { S.seenMoves = S.moveLog.length; save(); render(); };
  }
  if (tab === 'log') {
    $('#repShow').onclick = () => { const t = $('#repTxt'); t.value = report(); t.style.display = 'block'; };
    $('#repBtn').onclick = async () => {
      const txt = report(); const t = $('#repTxt'); t.value = txt; t.style.display = 'block';
      try { await navigator.clipboard.writeText(txt); toast('Copied — paste it into Claude'); } catch (e) { t.select(); toast('Select + copy the text below'); }
      S.lastReport = today; save();
    };
    v.querySelectorAll('[data-del]').forEach(b => b.onclick = () => { if (!confirm('Delete this log entry?')) return; S.logs = S.logs.filter(l => l.id !== b.dataset.del); save(); render(); });
    $('#exp').onclick = () => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(S, null, 1)], { type: 'application/json' })); a.download = `hsg-tracker-${today}.json`; a.click(); };
    $('#imp').onchange = e => { const f = e.target.files[0]; if (!f) return; f.text().then(t => { try { const o = JSON.parse(t); if (!o.done) throw 0; localStorage.setItem(KEY, t); location.reload(); } catch (_) { toast('Not a valid backup'); } }); };
    $('#sendLog').onclick = () => sendDay(today);
    $('#mailSet').onclick = () => { const v = (prompt('E-mail address for the day reports (saved on this device only):', S.reportTo || '') || '').trim(); if (/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v)) { S.reportTo = v; save(); render(); toast('Saved'); } };
    $('#unmv').onclick = () => { if (confirm('Put every task back on its original day? (Ticks are kept.)')) { S.moved = {}; S.usedCatch = {}; S.moveLog = []; S.seenMoves = 0; save(); location.reload(); } };
    $('#rst').onclick = () => { if (confirm('Delete ALL progress? Export a backup first if unsure.')) { localStorage.removeItem(KEY); location.reload(); } };
  }
  v.querySelectorAll('details.dayblk').forEach(el => { if (openDays.has(el.dataset.d)) el.open = true; el.ontoggle = () => el.open ? openDays.add(el.dataset.d) : openDays.delete(el.dataset.d); });
  if (top) window.scrollTo(0, 0);
}
document.querySelectorAll('#tabs button').forEach(b => b.onclick = () => { tab = b.dataset.tab; location.hash = tab; if (tab === 'today') viewDay = today; render(true); });
window.addEventListener('hashchange', () => { const h = location.hash.slice(1); if (h && h !== tab) { tab = h; render(); } });
autoClose();
render();
})();
