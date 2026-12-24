'use strict';
const D = window.REVIEW || { courses: [], built: '' };
const KEY = 'xxt-review-v1', DAY = 864e5, GAPS = [1, 2, 4, 7, 15, 30, 60];
const KIND = { single: '单选', multiple: '多选', judge: '判断', short: '简答' };
const TABS = { outline: '提纲', quiz: '刷题', wrong: '错题本', cards: '卡片', progress: '进度' };
const blank = () => ({ q: {}, c: {}, m: {}, exam: {}, course: '', tab: 'outline' });
let S = blank();
try { S = { ...S, ...JSON.parse(localStorage.getItem(KEY) || '{}') }; } catch { /* 记录损坏时重新开始 */ }
let course = D.courses.find(c => c.id === S.course) || D.courses[0];
let query = '', session = null;
const main = document.getElementById('main');
const today = () => new Date().setHours(0, 0, 0, 0);

function save() {
  try { localStorage.setItem(KEY, JSON.stringify(S)); document.getElementById('foot').textContent = `资料生成于 ${D.built}。学习记录保存在这个浏览器里。`; }
  catch { document.getElementById('foot').textContent = '学习记录没能保存：浏览器禁用了本地存储或空间已满。'; }
}
// 所有内容都以纯文本插入页面，资料里的 HTML 不会被执行
function h(tag, props = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (v === true) el.setAttribute(k, '');
    else if (v !== false && v != null) el.setAttribute(k, v);
  }
  el.append(...kids.flat().filter(x => x != null && x !== false));
  return el;
}
const local = p => '../' + p.split('/').map(encodeURIComponent).join('/');
function rich(text, find = '') {
  return String(text).split(/(\[\[img:.+?\]\])/).flatMap(part => {
    const m = part.match(/^\[\[img:(.+?)\]\]$/);
    if (m) return [h('img', { src: local(m[1]), alt: '资料图片', loading: 'lazy' })];
    if (!find) return [part];
    const out = [], low = part.toLowerCase(); let i = 0, j;
    while ((j = low.indexOf(find, i)) >= 0) { out.push(part.slice(i, j), h('mark', {}, part.slice(j, j + find.length))); i = j + find.length; }
    return [...out, part.slice(i)];
  });
}
const show = (...kids) => main.replaceChildren(...kids.flat().filter(Boolean));
const empty = t => h('div', { class: 'box' }, t);
const shuffle = a => { a = [...a]; for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
// 学习通上答错过的题一开始就在错题本里
const isWrong = q => S.q[q.id] ? S.q[q.id].wrong : q.correct === false;
const isDue = k => !S.c[k.id] || S.c[k.id].due <= Date.now();
const allCards = () => course.chapters.flatMap(c => c.cards);

function outline() {
  const box = h('div');
  const draw = () => {
    const f = query.trim().toLowerCase();
    const hits = course.chapters.filter(c => !f || (c.title + '\n' + c.text + '\n' + JSON.stringify(c.outline)).toLowerCase().includes(f));
    box.replaceChildren(...(hits.length ? hits.map((c, i) => chapter(c, f, f ? hits.length <= 3 : i === 0)) : [empty('没有找到相关内容。')]));
  };
  show(h('h1', {}, course.name), h('div', { class: 'row' }, h('input', { type: 'search', placeholder: '搜索提纲和原文', 'aria-label': '搜索', value: query, oninput: e => { query = e.target.value; draw(); } })), box);
  draw();
}
function chapter(c, f, open) {
  const level = h('select', { 'aria-label': '掌握程度', onchange: e => { S.m[c.id] = +e.target.value; save(); } },
    ['还没复习', '有点印象', '基本掌握', '已经掌握'].map((t, i) => h('option', { value: i, selected: (S.m[c.id] || 0) === i }, t)));
  const el = h('details', { class: 'box', open }, h('summary', {}, rich(c.title, f)));
  let filled = false;
  const fill = () => {
    if (filled || !el.open) return;
    filled = true;
    const raw = h('div', { class: 'raw' }, rich(c.text, f));
    el.append(h('div', { class: 'row' }, level, c.files.map(x => h('a', { href: local(x.path), target: '_blank' }, x.name))),
      ...c.outline.flatMap(s => [h('h3', {}, rich(s.heading, f)), h('ul', {}, s.points.map(p => h('li', {}, rich(p, f))))]),
      ...(c.text ? [c.outline.length ? h('details', { open: !!f && c.text.toLowerCase().includes(f) }, h('summary', { class: 'soft' }, '查看原文'), raw) : raw] : []));
  };
  el.addEventListener('toggle', fill); fill();
  return el;
}

function quiz(onlyWrong) {
  const pool = onlyWrong ? course.questions.filter(isWrong) : course.questions;
  const title = h('h1', {}, onlyWrong ? '错题本' : '刷题');
  if (!pool.length) return show(title, empty(onlyWrong ? '没有错题。答错的题会自动出现在这里，连续答对两次后移出。' : '这门课还没有题目。用 Claude 整理资料后会生成练习题。'));
  const src = h('select', { 'aria-label': '范围' }, h('option', { value: '' }, `全部（${pool.length}）`), [...new Set(pool.map(q => q.source))].map(s => h('option', { value: s }, s)));
  const start = list => { session = { list, i: 0, right: 0, onlyWrong }; question(); };
  const chosen = () => pool.filter(q => !src.value || q.source === src.value);
  show(title, h('div', { class: 'box' }, h('div', { class: 'row' }, src,
    h('button', { class: 'primary', onclick: () => start(shuffle(chosen())) }, '随机练习'),
    h('button', { onclick: () => start(chosen()) }, '按顺序练习'))));
}
function question() {
  const { list, i } = session, q = list[i];
  if (!q) return show(h('h1', {}, '练习完成'), h('div', { class: 'box' }, h('p', {}, h('span', { class: 'big' }, `${session.right} / ${list.length}`), ' 答对'), h('button', { class: 'primary', onclick: render }, '返回')));
  const picked = new Set(), after = h('div', { 'aria-live': 'polite' });
  const choices = q.kind === 'judge' ? ['对', '错'] : q.options;
  const value = n => q.kind === 'judge' ? choices[n] : String.fromCharCode(65 + n);
  const auto = q.answer && q.kind !== 'short';
  const submit = h('button', { class: 'primary', disabled: !!auto, onclick: () => check() }, auto ? '提交' : '查看答案');
  const opts = choices.map((o, n) => h('button', { class: 'opt', 'aria-pressed': 'false', onclick: () => {
    if (q.kind !== 'multiple') picked.clear();
    const v = value(n); picked.has(v) ? picked.delete(v) : picked.add(v);
    opts.forEach((b, k) => b.setAttribute('aria-pressed', String(picked.has(value(k)))));
    if (auto) submit.disabled = !picked.size;
  } }, q.kind === 'judge' ? '' : h('b', {}, value(n)), h('span', {}, rich(o))));
  const record = ok => {
    const r = S.q[q.id] || { n: 0, ok: 0, streak: 0, wrong: isWrong(q) };
    r.n++; if (ok) { r.ok++; r.streak++; session.right++; if (r.streak >= 2) r.wrong = false; } else { r.streak = 0; r.wrong = true; }
    S.q[q.id] = r; save();
  };
  const next = () => { session.i++; question(); };
  const nextBtn = () => h('button', { class: 'primary', onclick: next }, '下一题');
  const check = () => {
    submit.remove(); opts.forEach(b => { b.disabled = true; });
    const notes = [h('p', {}, h('b', {}, '答案：'), ...rich(q.answer || '平台没有公布答案')), q.mine && h('p', { class: 'soft' }, '当时在学习通的答案：', ...rich(q.mine)), q.analysis && h('p', { class: 'raw' }, h('b', {}, '解析：'), ...rich(q.analysis))];
    if (auto) {
      const ok = [...picked].sort().join('') === q.answer;
      opts.forEach((b, n) => { const good = q.kind === 'judge' ? value(n) === q.answer : q.answer.includes(value(n)); if (good) b.classList.add('right'); else if (picked.has(value(n))) b.classList.add('wrong'); });
      record(ok);
      after.append(h('p', { class: ok ? 'good' : 'bad' }, ok ? '答对了' : '答错了'), ...notes.filter(Boolean), nextBtn());
    } else after.append(...notes.filter(Boolean), h('div', { class: 'row' }, '自己判断：', h('button', { onclick: () => { record(true); next(); } }, '我答对了'), h('button', { onclick: () => { record(false); next(); } }, '我答错了')));
    after.querySelector('button')?.focus();
  };
  show(h('p', { class: 'soft' }, `第 ${i + 1} / ${list.length} 题 · ${KIND[q.kind]} · ${q.source} · 来自${q.from}`),
    h('div', { class: 'box' }, h('div', { class: 'raw' }, rich(q.stem)), opts, h('div', { class: 'row' }, submit), after),
    h('button', { onclick: render }, '结束练习'));
}

function cards(all = false) {
  const every = allCards(), deck = shuffle(all ? every : every.filter(isDue));
  if (!every.length) return show(h('h1', {}, '卡片'), empty('这门课还没有卡片。用 Claude 整理资料后会自动生成。'));
  const total = deck.length;
  const step = () => {
    const k = deck[0];
    if (!k) return show(h('h1', {}, '卡片'), h('div', { class: 'box' }, h('p', {}, total ? '今天的卡片复习完了。' : '现在没有到期的卡片。'), h('button', { onclick: () => cards(true) }, `重新过一遍全部 ${every.length} 张`)));
    const grade = g => {
      const old = S.c[k.id]?.box ?? -1;
      const box = g === 2 ? Math.min(old + 1, GAPS.length - 1) : g === 1 ? Math.max(old, 0) : 0;
      S.c[k.id] = { box, due: g ? today() + GAPS[box] * DAY : Date.now() }; save();
      deck.shift(); if (!g) deck.push(k); step();
    };
    const back = h('div', { hidden: true }, h('hr'), h('div', { class: 'raw' }, rich(k.back)));
    const actions = h('div', { class: 'row' }, h('button', { class: 'primary', onclick: () => {
      back.hidden = false;
      actions.replaceChildren(...['忘了', '有点模糊', '记得'].map((t, g) => h('button', { onclick: () => grade(g) }, t))); actions.lastChild.focus();
    } }, '看答案'));
    show(h('h1', {}, '卡片'), h('p', { class: 'soft' }, `还剩 ${deck.length} 张`), h('div', { class: 'box flash' }, h('div', { class: 'raw' }, rich(k.front)), back), actions);
  };
  step();
}

function progress() {
  const qs = course.questions, done = qs.filter(q => S.q[q.id]), tries = done.reduce((n, q) => n + S.q[q.id].n, 0), ok = done.reduce((n, q) => n + S.q[q.id].ok, 0);
  const every = allCards(), exam = S.exam[course.id];
  const days = exam ? Math.round((new Date(exam + 'T00:00') - today()) / DAY) : null;
  const count = h('span', { class: 'big' }, days == null ? '未设置' : days > 0 ? `还有 ${days} 天` : days === 0 ? '就是今天' : '已结束');
  const stat = (name, a, b, extra = '') => h('div', { class: 'row' }, h('span', {}, name), h('div', { class: 'bar' }, h('i', { style: `width:${b ? a / b * 100 : 0}%` })), h('span', { class: 'soft' }, `${a} / ${b}${extra}`));
  const file = h('input', { type: 'file', accept: '.json', hidden: true, onchange: async e => {
    try { const x = JSON.parse(await e.target.files[0].text()); if (!x || typeof x.q !== 'object' || typeof x.c !== 'object') throw 0; S = { ...blank(), ...x }; course = D.courses.find(c => c.id === S.course) || course; save(); render(); }
    catch { alert('这不是复习站导出的记录文件。'); }
  } });
  show(h('h1', {}, `${course.name} 的进度`),
    h('div', { class: 'box' }, h('h2', {}, '考试倒计时'), h('div', { class: 'row' }, count, h('input', { type: 'date', 'aria-label': '考试日期', value: exam || '', onchange: e => { S.exam[course.id] = e.target.value; save(); progress(); } }))),
    h('div', { class: 'box' }, stat('掌握的章节', course.chapters.filter(c => S.m[c.id] >= 2).length, course.chapters.length),
      stat('做过的题', done.length, qs.length, tries ? `，正确率 ${Math.round(ok / tries * 100)}%` : ''), stat('学过的卡片', every.filter(k => S.c[k.id]).length, every.length, `，待复习 ${every.filter(isDue).length}`),
      h('p', { class: 'soft' }, `错题本里有 ${qs.filter(isWrong).length} 道题`)),
    h('div', { class: 'row' }, h('button', { onclick: () => { const a = h('a', { href: URL.createObjectURL(new Blob([JSON.stringify(S)], { type: 'application/json' })), download: '复习记录.json' }); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); } }, '导出学习记录'), h('button', { onclick: () => file.click() }, '导入学习记录'), file));
}

function render() {
  session = null;
  document.getElementById('tabs').replaceChildren(...Object.entries(TABS).map(([k, t]) => h('button', { 'aria-current': S.tab === k ? 'page' : null, onclick: () => { S.tab = k; save(); render(); } }, t)));
  if (!course) return show(empty('还没有资料。'));
  document.getElementById('course').value = course.id;
  ({ outline, quiz: () => quiz(false), wrong: () => quiz(true), cards: () => cards(), progress })[S.tab in TABS ? S.tab : 'outline']();
  scrollTo(0, 0);
}
const pick = document.getElementById('course');
pick.append(...D.courses.map(c => h('option', { value: c.id }, c.name)));
pick.addEventListener('change', () => { course = D.courses.find(c => c.id === pick.value); S.course = course.id; query = ''; save(); render(); });
save(); render();
