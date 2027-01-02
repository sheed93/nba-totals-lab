'use strict';
/* Jupiter site: reads the files written by jupiter/publish.py on the data branch. No figure is invented here. */
const LOCAL = ['localhost', '127.0.0.1'].includes(location.hostname);
const DATA = LOCAL ? 'data/' : 'https://raw.githubusercontent.com/sheed93/nba-totals-lab/data/data/jupiter/site/';
/* Live data: our own relay first (api/live.js), ESPN itself as a fallback. */
const RELAY = 'https://nba-totals-lab-preview.vercel.app/api/live?', ESPN = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/';
const liveJSON = (short, full) => getJSON(RELAY + short, 7000).catch(() => getJSON(ESPN + full, 7000));
const O = window.JupiterOdds, L = window.JupiterLive;
const TEAMS = {
  ATL: ['Hawks', '#c8102e'], BOS: ['Celtics', '#007a33'], BKN: ['Nets', '#2b2b2b'], CHA: ['Hornets', '#1d1160'], CHI: ['Bulls', '#b3112e'],
  CLE: ['Cavaliers', '#6f263d'], DAL: ['Mavericks', '#00538c'], DEN: ['Nuggets', '#0e2240'], DET: ['Pistons', '#1d42ba'], GSW: ['Warriors', '#1d428a'],
  HOU: ['Rockets', '#ba0c2f'], IND: ['Pacers', '#002d62'], LAC: ['Clippers', '#12173f'], LAL: ['Lakers', '#552583'], MEM: ['Grizzlies', '#42588f'],
  MIA: ['Heat', '#98002e'], MIL: ['Bucks', '#00471b'], MIN: ['Timberwolves', '#0c2340'], NOP: ['Pelicans', '#0c2340'], NYK: ['Knicks', '#0061a8'],
  OKC: ['Thunder', '#0072b5'], ORL: ['Magic', '#0067a8'], PHI: ['76ers', '#00559b'], PHX: ['Suns', '#3d2280'], POR: ['Trail Blazers', '#b81d24'],
  SAC: ['Kings', '#5a2d81'], SAS: ['Spurs', '#4a5358'], TOR: ['Raptors', '#b3123a'], UTA: ['Jazz', '#3b2a6e'], WAS: ['Wizards', '#002b5c']};
const SUM = 'points_rebounds_assists';
const STAT = {
  points: ['Points', 'points'], rebounds: ['Rebonds', 'rebonds'], assists: ['Passes', 'passes'], three_pointers_made: ['Tirs à 3 pts', 'tirs à 3 points'],
  steals: ['Interceptions', 'interceptions'], blocks: ['Contres', 'contres'], turnovers: ['Balles perdues', 'balles perdues'],
  [SUM]: ['Pts + reb + passes', 'points, rebonds et passes']};
const state = {index: null, days: {}, replay: null, live: {}, error: null, day: null, luna: true, tab: 'summary', team: '', priced: false, touched: false,
  sort: 'mean', search: '', stat: 'points', lines: {}, open: new Set(), market: 'all', lead: 'points',
  view: 'match', game: '', club: '', all: false, lunaStat: 'minutes', placeStat: 'points', lab: null, daily: null, night: 'all', labKind: 'player', labStat: 'points', labTeam: '', labWho: '', labSpan: '0', labSide: 'under', coach: null, ultimate: null, coachList: 'CHOICE', coachStat: 'all', sims: {}, replayed: 0,
  liveGame: '', boxes: {}, liveAt: 0, liveLost: false, home: '', homeOrder: '', homeTeam: 'winner', rubric: 'top', mood: 'balanced', coachGame: '', journal: null, duel: null, duelNight: '', journalTab: 'why', journalDay: '', journalGame: '', journalTeam: '', planet: 'results'};
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const ok = v => v !== null && v !== undefined && Number.isFinite(Number(v));
const num = (v, d = 1) => ok(v) ? (Number(v) + 1e-9).toFixed(d).replace('.', ',') : '–';
const signed = (v, d = 1) => ok(v) ? (Math.abs(v) < .5 / 10 ** d ? '' : v > 0 ? '+' : '−') + num(Math.abs(v), d) : '–';
const pct = v => ok(v) ? Math.round(v * 100) + ' %' : '–';
const cents = v => ok(v) ? Math.round(v * 100) + ' c' : '–';
const zurich = (t, o) => new Date(t).toLocaleString('fr-CH', {timeZone: 'Europe/Zurich', ...o});
const hour = t => zurich(t, {hour: '2-digit', minute: '2-digit'});
const team = c => (TEAMS[c] || [c])[0];
const color = c => (TEAMS[c] || ['', '#56627a'])[1];
const tile = c => `<span class="tile" style="background:${color(c)}">${esc(c)}</span>`;
const plural = (n, one, many) => `${n} ${n > 1 ? many || one + 's' : one}`;

/* A bubble with the detail of whatever is pointed at, or touched. */
const tip = (title, rows = [], note = '') => ` data-tip="${esc(JSON.stringify([title, rows, note]))}"`;
const pick = (key, options, label) => `<div class="pick" role="group" aria-label="${esc(label)}">${options.map(([value, text, extra]) => `<button type="button" data-pick="${key}:${esc(value)}" aria-pressed="${String(state[key]) === String(value)}">${esc(text)}${extra ? ` <small>${esc(extra)}</small>` : ''}</button>`).join('')}</div>`;
const average = list => list.reduce((a, b) => a + b, 0) / list.length;

/* ---------- data ---------- */
async function getJSON(url, timeout = 12000) {
  const stop = new AbortController(), timer = setTimeout(() => stop.abort(), timeout);
  try {
    const answer = await fetch(url, {cache: 'no-store', signal: stop.signal});
    if (!answer.ok) throw Error('HTTP ' + answer.status);
    return await answer.json();
  } finally { clearTimeout(timer); }
}
async function loadIndex() {
  try {
    const before = state.index?.generated_at;
    state.index = await getJSON(DATA + 'index.json?t=' + Date.now());
    if (before !== state.index.generated_at) state.journal = state.duel = null;
    state.error = null;
  } catch (error) { state.error = error; }
  [state.coach, state.ultimate] = await Promise.all(['coach', 'ultimate'].map(name => getJSON(DATA + name + '.json?t=' + Date.now()).catch(() => state[name])));
  state.venus = Object.fromEntries(await Promise.all(['coach', 'bridge'].map(async name => [name, await getJSON(DATA.replace('/jupiter/', '/venus/').replace(/^data\/$/, 'data/venus/') + name + '.json?t=' + Date.now()).catch(() => state.venus?.[name] || null)])));
  if (!state.replay) state.replay = await getJSON('replay.json').catch(() => null);
}
async function loadDay(day) {
  const entry = state.index?.days.find(d => d.day === day);
  if (!entry) return null;
  const known = state.days[day];
  if (known && known.stamp === state.index.generated_at) return known.data;
  try {
    const data = await getJSON(DATA + entry.file + '?t=' + Date.now());
    if (data.day !== day) return known?.data || null;
    state.days[day] = {stamp: state.index.generated_at, data};
    return data;
  } catch { return known?.data || null; }
}
async function loadLab() {
  if (state.lab?.stamp !== state.index.generated_at) {
    const data = await getJSON(DATA + 'lab.json?t=' + Date.now(), 25000).catch(() => null);
    if (data) state.lab = {stamp: state.index.generated_at, data};
  }
  return state.lab?.data || null;
}
async function loadDaily() {
  if (state.daily?.stamp !== state.index.generated_at) {
    const data = await getJSON(DATA + 'daily.json?t=' + Date.now(), 15000).catch(() => null);
    if (data) state.daily = {stamp: state.index.generated_at, data};
  }
  return state.daily?.data || null;
}
async function loadScores() {
  const wants = (state.index?.days || []).filter(d => d.games.some(g => g.status !== 'FINAL' && Date.parse(g.tipoff) < Date.now() + 6e5 && Date.parse(g.tipoff) > Date.now() - 864e5)).map(d => d.day);
  let good = true;
  for (const wanted of wants) {
    try {
      const board = await liveJSON('date=' + wanted.replaceAll('-', ''), 'scoreboard?dates=' + wanted.replaceAll('-', ''));
      for (const event of board.events || []) {
        const type = event.status?.type || {}, sides = event.competitions?.[0]?.competitors || [];
        if (type.state === 'pre') { delete state.live[event.id]; continue; }
        const points = where => Number(sides.find(s => s.homeAway === where)?.score) || 0;
        state.live[event.id] = {home: points('home'), away: points('away'), over: !!type.completed, period: event.status.period, clock: event.status.displayClock};
      }
    } catch { good = false; /* The forecasts stay readable without live scores. */ }
  }
  return good;
}
const shiftDay = (day, n) => new Date(Date.parse(day + 'T12:00:00Z') + n * 864e5).toISOString().slice(0, 10);
const allGames = () => (state.index?.days || []).flatMap(d => d.games.map(g => ({...g, day: d.day})));

/* ---------- one forecast ---------- */
const model = person => state.luna && person.candidate ? 'candidate' : 'base';
const teamMean = t => state.luna && t.candidate ? t.candidate : t.mean;
const gameOf = game => state.luna && game.game_luna ? game.game_luna : game.game;
function meanOf(list, stat) {
  if (!list) return null;
  const at = name => list[state.index.stats.indexOf(name)];
  return stat === SUM ? at('points') + at('rebounds') + at('assists') : at(stat);
}
/* `last` and `actual` rows carry other cells first. */
const played = (row, stat, skip) => meanOf(row.slice(skip), stat);
function quotesFor(game, kind, id, stat) {
  return game.quotes.filter(q => q[0] === kind && q[1] === id && q[2] === stat);
}
function startLine(game, kind, id, stat, average) {
  /* The market's own line when one is balanced, else the season average. */
  const quotes = quotesFor(game, kind, id, stat).filter(q => Math.abs((q[4] + q[5]) / 2 - .5) <= .2);
  if (quotes.length) return quotes.reduce((a, b) => Math.abs((a[4] + a[5]) / 2 - .5) <= Math.abs((b[4] + b[5]) / 2 - .5) ? a : b)[3];
  return Math.max(0, Math.floor(average)) + .5;
}
function read(game, gameId, kind, item, stat) {
  const isTeam = kind === 'team', which = model(item);
  const mean = meanOf(isTeam ? teamMean(item) : item[which], stat), average = meanOf(item.average, stat);
  const key = [gameId, kind, item.id, stat].join('|');
  const line = state.lines[key] ?? startLine(game, kind, item.id, stat, average);
  const chance = O.over(state.index.odds, kind, stat, mean, line, which);
  const quote = quotesFor(game, kind, item.id, stat).find(q => q[3] === line);
  let actual = null;
  if (Array.isArray(item.actual)) actual = played(item.actual, stat, isTeam ? 0 : 1);
  return {key, mean, average, line, chance, which, quote, actual, range: O.range(state.index.odds, kind, stat, mean, which)};
}
function band(view, [min, max], without, name = '') {
  const at = v => Math.max(0, Math.min(100, (v - min) / (max - min) * 100)).toFixed(1) + '%', wide = (a, b) => ((Math.min(b, max) - Math.max(a, min)) / (max - min) * 100).toFixed(1) + '%';
  const [low, q1, q3, high] = view.range, place = parseFloat(at(view.mean));
  const facts = [['Prévu', num(view.mean)], ['Moyenne de saison', num(view.average)], ...(ok(without) ? [['Sans LUNA', num(without)]] : []), ['8 fois sur 10', `${Math.round(low)} à ${Math.round(high)}`], ['1 fois sur 2', `${Math.round(q1)} à ${Math.round(q3)}`], [`Plus de ${num(view.line)}`, pct(view.chance)], ...(ok(view.actual) ? [['Réel', view.actual]] : [])];
  return `<div class="band"${tip(name, facts)} role="img" aria-label="Prévu ${num(view.mean)}. Huit fois sur dix entre ${Math.round(low)} et ${Math.round(high)}.${ok(view.actual) ? ' Réel ' + view.actual + '.' : ''}">
    <i class="wide" style="left:${at(low)};width:${wide(low, high)}"></i><i class="core" style="left:${at(q1)};width:${wide(q1, Math.max(q3, q1 + (max - min) * .012))}"></i>
    ${ok(without) ? `<i class="ghost" style="left:${at(without)}"></i>` : ''}<i class="cut" style="left:${at(view.line)}"></i><i class="mean" style="left:${at(view.mean)}"></i>${ok(view.actual) ? `<i class="real" style="left:${at(view.actual)}"></i>` : ''}
    ${place > 9 ? `<small style="left:0">${Math.round(min)}</small>` : ''}<strong class="num" style="left:${at(view.mean)}">${num(view.mean)}</strong>${place < 88 ? `<small class="end">${Math.round(max)}</small>` : ''}</div>`;
}
function chip(person, final) {
  if (final) return person.actual === 'DID_NOT_PLAY' ? '<span class="chip">N\'a pas joué</span>' : '';
  if (person.listed === 'Out') return '<span class="chip">Annoncé absent</span>';
  if (person.listed === 'Day-To-Day') return '<span class="chip maybe">Incertain</span>';
  const moved = person.minutes[1] === null ? 0 : person.minutes[1] - person.minutes[0];
  return state.luna && Math.abs(moved) >= 2 ? `<span class="chip ${moved > 0 ? 'plus' : 'maybe'}">LUNA ${signed(moved, 0)} min</span>` : '';
}
function castRow(game, gameId, kind, item, stat, scale) {
  const view = read(game, gameId, kind, item, stat), open = state.open.has(view.key), isTeam = kind === 'team';
  const side = view.chance >= .5 ? 'over' : 'under', final = game.status === 'FINAL';
  const without = view.which === 'candidate' ? meanOf(isTeam ? item.mean : item.base, stat) : null, shift = ok(without) && num(without) !== num(view.mean);
  const minutes = isTeam ? '' : item.minutes[view.which === 'candidate' ? 1 : 0];
  const outcome = ok(view.actual) ? `Réel ${view.actual}` : view.quote ? `Marché ${cents(view.quote[4])} à ${cents(view.quote[5])}` : 'Pas de prix serré';
  return `<article class="cast"><div class="line">
    <div class="who">${tile(isTeam ? item.id : item.team)}<div><b>${esc(isTeam ? team(item.id) : item.name)}</b>
      <small>${isTeam ? (item.rest === null ? '' : item.rest === 1 ? 'a joué hier' : plural(item.rest, 'jour') + ' de repos') : num(minutes, 0) + ' min prévues'}${shift ? `<br>Sans LUNA : ${num(without)}` : ''}</small> ${isTeam ? '' : chip(item, final)}</div></div>
    ${band(view, scale, shift ? without : null, (isTeam ? team(item.id) : item.name) + ', ' + STAT[stat][1])}
    <div class="step" role="group" aria-label="Ligne ${esc(STAT[stat][0])}"><button type="button" data-line="${esc(view.key)}" data-to="${Math.max(.5, view.line - 1)}" aria-label="Baisser la ligne">−</button><output class="num">${num(view.line)}</output><button type="button" data-line="${esc(view.key)}" data-to="${view.line + 1}" aria-label="Monter la ligne">+</button></div>
    <div class="odd num"><div class="side-${side}"><span>${side === 'over' ? 'Plus' : 'Moins'} de ${num(view.line)}</span><span>${pct(side === 'over' ? view.chance : 1 - view.chance)}</span></div><small>${outcome}</small></div>
    <button class="more" type="button" data-open="${esc(view.key)}" aria-expanded="${open}" aria-label="Détail de ${esc(isTeam ? team(item.id) : item.name)}">›</button>
  </div>${open ? detail(game, kind, item, stat, view) : ''}</article>`;
}
function detail(game, kind, item, stat, view) {
  const isTeam = kind === 'team';
  const past = isTeam ? [] : item.last.map(r => ({label: (r[2] ? '' : '@') + r[1], value: played(r, stat, 4), day: r[0], minutes: r[3]})).filter(r => ok(r.value));
  const top = Math.max(view.line * 1.15, ...past.map(p => p.value), 1), hits = past.filter(p => p.value > view.line).length;
  const chart = isTeam ? teamForm(item) : past.length ? `<h3>${plural(past.length, 'dernier match', 'derniers matchs')}</h3>
    <p class="small soft">${hits} fois sur ${past.length} au-dessus de ${num(view.line)} ${esc(STAT[stat][1])}.</p>
    <div class="bars"><hr style="bottom:${(view.line / top * 86).toFixed(1)}%">${past.map(p => `<span${tip(p.label, [[STAT[stat][0], p.value], ['Minutes', p.minutes], ['Date', zurich(p.day + 'T12:00:00Z', {day: 'numeric', month: 'long'})]])}><em style="font-style:normal">${p.value}</em><i class="${p.value > view.line ? 'up' : ''}" style="height:${(p.value / top * 86).toFixed(1)}%"></i></span>`).join('')}</div>
    <div class="names">${past.map(p => `<span>${esc(p.label)}</span>`).join('')}</div>` : '<p class="soft">Aucun match récent.</p>';
  const names = [...state.index.stats, ...(isTeam ? [] : [SUM])], real = Array.isArray(item.actual);
  const cell = (list, name) => `<td>${num(meanOf(list, name))}</td>`;
  const table = `<div class="scroll"><table><thead><tr><th>Statistique</th><th>Moyenne de saison</th><th>${isTeam && !item.candidate ? 'Jupiter' : 'Sans LUNA'}</th>${isTeam && !item.candidate ? '' : '<th>Avec LUNA</th>'}${real ? '<th>Réel</th>' : ''}</tr></thead><tbody>
    ${isTeam ? '' : `<tr><td>Minutes</td><td>${num(item.average_minutes)}</td><td>${num(item.minutes[0])}</td><td>${num(item.minutes[1])}</td>${real ? `<td><b>${item.actual[0]}</b></td>` : ''}</tr>`}
    ${names.map(n => `<tr><td>${esc(STAT[n][0])}</td>${cell(item.average, n)}${cell(isTeam ? item.mean : item.base, n)}${isTeam && !item.candidate ? '' : cell(item.candidate, n)}${real ? `<td><b>${played(item.actual, n, isTeam ? 0 : 1)}</b></td>` : ''}</tr>`).join('')}</tbody></table></div>`;
  const quotes = quotesFor(game, kind, item.id, stat);
  const prices = quotes.length ? `<div class="scroll" style="margin-top:16px"><table><thead><tr><th>Ligne du marché</th><th>Vendre</th><th>Acheter</th><th>Jupiter</th></tr></thead><tbody>${quotes.map(q =>
    `<tr><td>Plus de ${num(q[3])}</td><td>${cents(q[4])}</td><td>${cents(q[5])}</td><td><b>${pct(O.over(state.index.odds, kind, stat, view.mean, q[3], view.which))}</b></td></tr>`).join('')}</tbody></table></div>` : '';
  return `<div class="detail"><div>${chart}${prices}</div>${table}</div>`;
}
function teamForm(item) {
  return `<h3 class="small" style="margin-top:10px">Cinq derniers matchs</h3><div class="form">${item.form.map(f => `<span class="${f[3] > f[4] ? 'w' : ''}">${f[2] ? '' : '@'}${esc(f[1])}<br>${f[3]}–${f[4]}</span>`).join('')}</div>`;
}

/* ---------- pages ---------- */
function gameTime(g) {
  const live = state.live[g.id];
  if (g.status === 'FINAL' || live?.over) return '<div class="when">Terminé</div>';
  if (live) return `<div class="when on">${live.period > 4 ? 'Prol.' : 'QT ' + live.period}<small>${esc(live.clock)}</small></div>`;
  return `<div class="when num">${hour(g.tipoff)}</div>`;
}
function scoreOf(g) {
  if (g.score) return g.score;
  const live = state.live[g.id];
  return live ? [live.home, live.away] : null;
}
function dayName(day) {
  const gap = Math.round((Date.parse(day) - Date.parse(state.index.today)) / 864e5);
  return {'-1': 'Nuit dernière', 0: 'Cette nuit', 1: 'Demain'}[gap] || new Date(day + 'T12:00:00Z').toLocaleDateString('fr-CH', {weekday: 'long', day: 'numeric', month: 'long'});
}
/* A finished game: what was forecast, what happened. */
const MARKS = {Réel: 'var(--good)', Jupiter: 'var(--ochre)', Neptune: 'var(--over)', Marché: 'var(--ink)', Duo: '#7a4fa3'};
const totals = g => [['Marché', g.neptune?.line], ['Neptune', g.neptune?.total], ['Jupiter', g.game?.total], ['Réel', g.score ? g.score[0] + g.score[1] : null]].filter(m => ok(m[1]));
const legend = names => `<p class="legend small">${names.map(n => `<span><i style="background:${MARKS[n]}"></i>${n}</span>`).join('')}</p>`;
function dots(marks, title, [low, high], unit = '') {
  const at = v => (Math.max(0, Math.min(1, (v - low) / (high - low))) * 100).toFixed(1);
  return `<div class="dots"${tip(title, marks.map(m => [m[0], num(m[1]) + unit]))} role="img" aria-label="${esc(title + ' : ' + marks.map(m => m[0] + ' ' + num(m[1]) + unit).join(', '))}">${marks.map(m => `<i class="${m[0] === 'Réel' ? 'real' : ''}" style="left:${at(m[1])}%;background:${MARKS[m[0]]}"></i>`).join('')}</div>`;
}
/* One rule for everybody: the total of both teams, over or under the market line. */
const sumOf = g => g.score[0] + g.score[1];
const sideOf = (total, line) => total > line ? 'plus' : 'moins';
const callOf = (g, who) => { const total = who === 'neptune' ? g.neptune?.total : g.game?.total, line = g.neptune?.line; return ok(total) && ok(line) ? {side: sideOf(total, line), line, won: sideOf(total, line) === sideOf(sumOf(g), line)} : null; };
const callsOf = (games, who) => games.filter(g => g.score && callOf(g, who));
const sums = g => `<div class="sums num">${[['Neptune', g.neptune?.total], ['Jupiter', g.game?.total], ['Ligne', g.neptune?.line]].filter(m => ok(m[1])).map(([n, v]) => `<span><b>${num(v)}</b><small>${n}</small></span>`).join('')}</div>`;
const mark = (good, text) => `<span class="mark ${good ? 'yes' : 'no'}">${good ? '✓' : '✗'} ${esc(text)}</span>`;
function pastRow(g) {
  const side = (code, value, low) => `<div class="side ${low ? 'low' : ''}">${tile(code)}<span>${esc(team(code))}</span><span class="num">${ok(value) ? value : '–'}</span></div>`;
  const home = g.score[0] > g.score[1], facts = [];
  for (const [who, name, total] of [['neptune', 'Neptune', g.neptune?.total], ['jupiter', 'Jupiter', g.game?.total]]) {
    if (!ok(total)) continue;
    const call = callOf(g, who);
    facts.push(call ? `${mark(call.won, name)} prévu ${num(total)}, donc ${call.side} de ${num(call.line)}` : `<b>${name}</b> prévu ${num(total)}, écart ${signed(sumOf(g) - total, 0)}, pas de ligne`);
  }
  if (!facts.length) facts.push('Pas de prévision pour ce match');
  return `<a class="row" href="#/match/${esc(g.id)}"><div class="when">Terminé</div>
    <div>${side(g.away, g.score[1], home)}${side(g.home, g.score[0], !home)}</div>
    <div class="win"><span class="whole num"><small>Total</small> ${sumOf(g)}</span>${dots(totals(g), `${team(g.away)} – ${team(g.home)}, total`, [180, 270])}</div>
    <div class="facts">${facts.map(f => `<span>${f}</span>`).join('')}</div><span class="go" aria-hidden="true">›</span></a>`;
}
const again = games => games.some(g => g.recomputed) ? '<p class="small soft" style="margin:12px 2px 0">Jupiter enregistre ses prévisions depuis le 30 décembre. Avant cette date, elles sont recalculées avec les seules données connues avant chaque match, et ne comptent pas dans les verdicts.</p>' : '';
/* Horizontal bar with the season average as a tick. */
function meter(value, usual, max, tint) {
  const at = v => Math.max(0, Math.min(100, v / max * 100)).toFixed(1);
  return `<div class="track"><i style="width:${at(value)}%;background:${tint}"></i>${ok(usual) ? `<u style="left:${at(usual)}%"></u>` : ''}</div>`;
}
function proof() {
  const r = state.index.results, duel = r.comparison, base = r.models?.[state.index.models.base], paper = r.market;
  const meter = (label, done, goal) => `<div class="meter"><div><span>${label}</span><b class="num">${done} / ${goal}</b></div><progress value="${done}" max="${goal}" aria-label="${label}"></progress></div>`;
  return meter('Matchs jugés, moteur sans LUNA', base?.games_settled || 0, 400) + meter('Joueurs avec LUNA, matchs jugés', duel?.games || 0, 400) + meter('Équipes avec LUNA, matchs jugés', r.team_comparison?.games || 0, 400) + meter('Choix de Coach jugés', state.coach?.score?.choices?.settled || 0, 300) + meter('Matchs avec un prix à l\'épreuve', paper?.all?.games || 0, 200);
}
/* New formulas running beside the current ones: how far the live verdict is. */
function trials() {
  const r = state.index.results, next = r.next_comparison, luna = state.index.luna_next, doubt = state.index.doubt, bar = (done, goal) => `<progress value="${Math.min(done, goal)}" max="${goal}" aria-label="${done} sur ${goal}"></progress>`;
  const goal = (next?.games || 0) < 400 ? 400 : 700, said = next?.checkpoints?.[(next?.games || 0) >= 700 ? '700' : '400']?.status, gain = next?.players?.minutes;
  const row = (name, what, done, target, unit, words) => `<div class="trial"><div><b>${name}</b><span class="num">${done} / ${target} ${unit}</span></div>${bar(done, target)}<p class="small soft">${what} ${words}</p></div>`;
  return `<section class="panel" style="margin-top:var(--gap)"><h2>Formules à l'essai</h2><p class="small soft">Elles tournent à côté des formules actuelles, sans rien changer aux prévisions affichées. Les seuils ont été fixés avant le premier match.</p><div class="trials">
    ${row('Équipe : poids des stars', 'Un joueur qui marque beaucoup, ou dont l\'absence a vraiment pesé, compte davantage.', luna?.games || 0, luna?.games_required || 200, 'matchs', {helps: '<b>Verdict : mieux que la formule actuelle.</b>', hurts: '<b>Verdict : moins bien, on garde l\'actuelle.</b>', 'not proven': '<b>Verdict : pas de différence prouvée.</b>'}[luna?.status] || (luna?.games > 1 ? `Pour l'instant ${signed(-luna.gain, 2)} point d'erreur.` : 'Premiers résultats demain matin.'))}
    ${row('Joueurs : qui prend la place', 'Rôle, histoire sans l\'absent et place de titulaire.', next?.games || 0, goal, 'matchs', {SHOWN: '<b>Verdict : mieux que la formule actuelle.</b>', NOT_SHOWN: '<b>Verdict : gain pas encore prouvé.</b>'}[said] || (gain ? `Pour l'instant ${signed(gain.candidate_mae - gain.base_mae, 2)} minute d'erreur.` : 'Premiers résultats demain matin.'))}
    ${row('Joueurs incertains', 'On suppose qu\'ils jouent une fois sur deux.', doubt?.announced || 0, doubt?.required || 100, 'annonces', {KEEP: '<b>Verdict : l\'hypothèse tient.</b>', CHANGE: `<b>Verdict : à corriger, ils jouent ${pct(doubt?.share)} du temps.</b>`}[doubt?.status] || (doubt?.announced ? `En réalité, ${doubt.played} sur ${doubt.announced} ont joué (entre ${pct(doubt.low)} et ${pct(doubt.high)} possible).` : 'Le comptage commence.'))}</div></section>`;
}
/* ---------- home: the whole night, players and teams ---------- */
const HOME_TEAM = {winner: 'Vainqueur', points: 'Points', rebounds: 'Rebonds', assists: 'Passes', three_pointers_made: 'Tirs à 3 pts', steals: 'Interceptions', blocks: 'Contres', turnovers: 'Balles perdues', total: 'Total du match'};
const sumPoints = p => played(p.actual, 'points', 1), isPlayed = p => Array.isArray(p.actual);
/* One small card per game. It filters the whole page. */
function slate(games) {
  const card = g => {
    const score = scoreOf(g), shown = score || g.points, over = g.status === 'FINAL' || state.live[g.id]?.over;
    const side = (code, value, best) => `<span class="${best ? 'best' : ''}">${tile(code)}<b class="num">${ok(value) ? Math.round(value) : '–'}</b></span>`;
    return `<button type="button" data-pick="home:${esc(g.id)}" aria-pressed="${state.home === g.id}" aria-label="${esc(team(g.away))} – ${esc(team(g.home))}">${gameTime(g)}${side(g.away, shown[1], shown[1] > shown[0])}${side(g.home, shown[0], shown[0] > shown[1])}<small>${over ? 'score final' : score ? 'en direct' : 'score prévu'}</small></button>`;
  };
  return `<div class="slate" role="group" aria-label="Match"><button type="button" class="every" data-pick="home:" aria-pressed="${!state.home}"><b>Tous les matchs</b><small>${plural(games.length, 'match')}</small></button>${games.map(card).join('')}</div>`;
}
function homeBrief(rows, games, past) {
  const cell = (title, value, note, href, goto) => `<a class="say" href="${href}"${goto ? ` data-goto="${goto}"` : ''}><span>${title}</span><b>${value}</b><small>${note}</small></a>`, link = r => `#/match/${esc(r.id)}`, out = [];
  if (past) {
    const done = rows.filter(r => isPlayed(r.p)), won = games.filter(([, g]) => g.game && g.teams[g.home]?.actual), right = won.filter(([, g]) => (gameOf(g).home_wins >= .5) === (meanOf(g.teams[g.home].actual, 'points') > meanOf(g.teams[g.away].actual, 'points')));
    const best = [...done].sort((a, b) => sumPoints(b.p) - sumPoints(a.p))[0], gap = r => sumPoints(r.p) - meanOf(r.p[model(r.p)], 'points'), wow = [...done].sort((a, b) => Math.abs(gap(b)) - Math.abs(gap(a)))[0];
    if (won.length) out.push(cell('Vainqueurs trouvés', `${right.length} / ${won.length}`, 'par Jupiter', '#/journal'));
    if (best) out.push(cell('Meilleur marqueur', esc(best.p.name), `${sumPoints(best.p)} points, prévu ${num(meanOf(best.p[model(best.p)], 'points'))}`, link(best), 'points'));
    if (wow) out.push(cell('Plus grosse surprise', esc(wow.p.name), `${signed(gap(wow), 0)} points face au prévu`, link(wow), 'points'));
    if (done.length) out.push(cell('Points par joueur', num(average(done.map(r => Math.abs(gap(r))))), 'd\'erreur moyenne', '#/lab'));
  } else {
    const mean = r => meanOf(r.p[model(r.p)], 'points'), rise = r => mean(r) - meanOf(r.p.average, 'points'), top = [...rows].sort((a, b) => mean(b) - mean(a))[0], up = [...rows].sort((a, b) => rise(b) - rise(a))[0];
    const sure = games.filter(([, g]) => g.game).map(([id, g]) => { const h = gameOf(g).home_wins; return {id, code: h >= .5 ? g.home : g.away, foe: h >= .5 ? g.away : g.home, chance: Math.max(h, 1 - h)}; }).sort((a, b) => b.chance - a.chance)[0];
    const ids = new Set(games.map(([id]) => id)), choice = comingLines('CHOICE').find(l => ids.has(l.game_id));
    if (top) out.push(cell('Meilleur marqueur prévu', esc(top.p.name), `${num(mean(top))} points`, link(top), 'points'));
    if (up && rise(up) > .05) out.push(cell('Plus forte hausse', esc(up.p.name), `${signed(rise(up))} points face à sa moyenne`, link(up), 'points'));
    if (sure) out.push(cell(games.length > 1 ? 'Plus gros favori' : 'Favori', esc(team(sure.code)), `${pct(sure.chance)} de chance contre ${esc(team(sure.foe))}`, link(sure), 'simulation'));
    if (choice) out.push(cell('Premier choix de Coach', esc(coachName(choice)), esc(coachWhat(choice)), '#/coach'));
  }
  return out.length ? `<section class="panel brief" aria-label="À retenir"><h2>À retenir</h2><div class="says four">${out.join('')}</div></section>` : '';
}
/* A finished game shows what happened beside the forecast. */
function homePlayer(r, max, many) {
  if (!isPlayed(r.p)) return playerRow(r, max, many);
  const real = r.v.actual, gap = real - r.v.mean;
  return `<a class="prow" href="#/match/${esc(r.id)}" data-goto="${state.stat}"${tip(r.p.name, [['Prévu', num(r.v.mean)], ['Réel', real], ['Moyenne de saison', num(r.v.average)]])}><b>${esc(r.p.name)} <span class="soft small">${esc(r.p.team)}</span></b><span class="num big">${real}</span>
    <div class="track thin"><s style="left:${(Math.min(r.v.mean, real) / max * 100).toFixed(1)}%;width:${(Math.abs(gap) / max * 100).toFixed(1)}%;background:var(--${gap > 0 ? 'over' : 'under'})"></s><u style="left:${(r.v.mean / max * 100).toFixed(1)}%"></u></div><span class="small soft num">Prévu ${num(r.v.mean)}, <span class="side-${gap > 0 ? 'over' : 'under'}">${signed(gap)}</span></span></a>`;
}
function homePlayers(rows, past, many) {
  const orders = past ? {gap: 'Surprises', high: 'Meilleurs'} : {high: 'Les plus hauts', up: 'En hausse', down: 'En baisse'}, order = orders[state.homeOrder] ? state.homeOrder : Object.keys(orders)[0], list = past ? rows.filter(r => isPlayed(r.p) && ok(r.v.actual)) : rows;
  const by = {high: r => past ? r.v.actual : r.v.mean, up: r => r.v.mean - r.v.average, down: r => r.v.average - r.v.mean, gap: r => Math.abs(r.v.actual - r.v.mean)}[order];
  const shown = [...list].sort((a, b) => by(b) - by(a)).filter(r => order === 'high' || by(r) > .05).slice(0, 8), max = Math.max(1, ...shown.flatMap(r => [r.v.mean, r.v.average, r.v.actual ?? 0]));
  return `<section class="panel"><div class="headline"><h2>Joueurs</h2><a class="small" href="#/joueurs">Tous les joueurs</a></div>${pick('stat', Object.entries(STAT).map(([k, v]) => [k, v[0]]), 'Statistique des joueurs')}
    <div style="margin-top:6px">${pick('homeOrder', Object.entries(orders).map(([k, v]) => [k, v]), 'Classement').replaceAll(`data-pick="homeOrder:${order}" aria-pressed="false"`, `data-pick="homeOrder:${order}" aria-pressed="true"`).replace('class="pick"', 'class="pick quiet"')}</div>
    <div class="prows">${shown.map(r => homePlayer(r, max, many)).join('') || '<p class="soft" style="padding:0 10px">Rien à signaler sur cette statistique.</p>'}</div><p class="small soft">${past ? 'À droite, le réel. Trait : ce que Jupiter prévoyait.' : 'Barre : la prévision. Trait : la moyenne de saison.'}</p></section>`;
}
/* Two teams face to face: the bar leans towards the one that has more. */
function homeTeams(games) {
  const stat = HOME_TEAM[state.homeTeam] ? state.homeTeam : 'winner', tabs = pick('homeTeam', Object.entries(HOME_TEAM), 'Statistique des équipes');
  let body, note;
  if (stat === 'total') {
    const list = games.map(([id]) => allGames().find(x => x.id === id)).filter(g => g && (ok(g.neptune?.total) || g.game)), all = list.flatMap(g => totals(g).map(m => m[1])), low = Math.min(...all) - 4, high = Math.max(...all) + 4;
    body = `${legend(['Neptune', 'Jupiter', 'Marché', ...(list.some(g => g.score) ? ['Réel'] : [])])}<div class="totlist">${list.map(g => `<a href="#/match/${esc(g.id)}"><b>${esc(g.away)} – ${esc(g.home)}</b>${dots(totals(g), `${team(g.away)} – ${team(g.home)}, total`, [low, high])}<span class="num">${g.score ? sumOf(g) : num(g.neptune?.total ?? g.game?.total)}</span></a>`).join('')}</div>`;
    note = 'Points des deux équipes ensemble. À droite : Neptune, ou le réel quand le match est fini.';
  } else {
    const rows = games.filter(([, g]) => stat !== 'winner' || g.game).map(([id, g]) => {
      const own = c => stat === 'winner' ? (c === g.home ? Math.round(gameOf(g).home_wins * 100) : 100 - Math.round(gameOf(g).home_wins * 100)) : meanOf(teamMean(g.teams[c]), stat), real = c => g.teams[c].actual ? meanOf(g.teams[c].actual, stat === 'winner' ? 'points' : stat) : null;
      return {id, g, a: own(g.away), h: own(g.home), ra: real(g.away), rh: real(g.home)};
    }), most = stat === 'winner' ? 100 : Math.max(1, ...rows.map(r => Math.abs(r.h - r.a))), show = v => stat === 'winner' ? Math.round(v) + '\u00a0%' : num(v);
    body = `<div class="clashes">${rows.map(r => {
      const lean = r.h - r.a, wide = Math.abs(lean) / most * 50, up = lean >= 0 ? r.g.home : r.g.away, done = ok(r.ra) && ok(r.rh), found = done && (r.rh > r.ra) === (lean >= 0);
      const usual = c => stat === 'winner' ? [] : [[`Moyenne ${team(c)}`, num(meanOf(r.g.teams[c].average, stat))]];
      return `<a class="clash" href="#/match/${esc(r.id)}" data-goto="${stat === 'winner' ? 'simulation' : 'teams'}"${tip(`${team(r.g.away)} – ${team(r.g.home)}`, [[team(r.g.away), show(r.a)], [team(r.g.home), show(r.h)], ...usual(r.g.away), ...usual(r.g.home), ...(done ? [['Réel', `${r.ra} – ${r.rh}`]] : [])])}><span class="end">${tile(r.g.away)}<b class="num ${lean < 0 ? 'up' : ''}">${show(r.a)}</b></span><span class="lean"><i style="${lean >= 0 ? 'left:50%' : `left:${(50 - wide).toFixed(1)}%`};width:${wide.toFixed(1)}%;background:${color(up)}"></i></span><span class="end"><b class="num ${lean >= 0 ? 'up' : ''}">${show(r.h)}</b>${tile(r.g.home)}</span>${done ? `<small class="soft">Réel ${r.ra} – ${r.rh} ${stat === 'winner' ? mark(found, found ? 'trouvé' : 'raté') : ''}</small>` : ''}</a>`;
    }).join('')}</div>`;
    note = stat === 'winner' ? 'Chance de gagner de chaque équipe, selon Jupiter.' : 'La barre penche vers l\'équipe qui en aurait le plus.';
  }
  return `<section class="panel"><div class="headline"><h2>Équipes</h2></div>${tabs}${body}<p class="small soft" style="margin-top:10px">${note}</p></section>`;
}
function homeAbsent(games) {
  const list = games.filter(g => g.status !== 'FINAL' && g.luna?.out.length);
  return list.length ? `<section class="panel"><div class="headline"><h2>Absents qui comptent</h2><a class="small" href="#/luna">Voir LUNA</a></div><div class="flows">${list.map(g => `<div><span style="white-space:nowrap">${esc(g.away)} – ${esc(g.home)}</span><b style="text-align:right">${esc(g.luna.out.join(', '))}</b></div>`).join('')}</div></section>` : '';
}
async function pageGames() {
  const days = state.index.days.filter(d => d.day >= state.index.today || d.day === shiftDay(state.index.today, -1));
  if (!days.length) return '<h1>Aucun match au programme</h1><p class="lead">Les prochains matchs apparaissent ici 36 heures avant leur début.</p>';
  if (!days.some(d => d.day === state.day)) state.day = (days.find(d => d.day >= state.index.today) || days[days.length - 1]).day;
  const now = days.find(d => d.day === state.day), n = now.games.length, past = now.games.every(g => g.status === 'FINAL'), full = await loadDay(now.day);
  if (!now.games.some(g => g.id === state.home)) state.home = '';
  const one = now.games.find(g => g.id === state.home), kept = one ? [one] : now.games, games = kept.map(g => [g.id, full?.games[g.id]]).filter(([, g]) => g);
  const rows = games.flatMap(([id, game]) => game.players.filter(p => past || p.listed !== 'Out').map(p => ({id, game, p, v: read(game, id, 'player', p, state.stat)})));
  return `<h1>${plural(n, 'match')} ${dayName(now.day).toLowerCase().replace('nuit dernière', 'la nuit dernière')}</h1>
    <p class="lead">${past ? 'Ce que Jupiter prévoyait, et ce qui s\'est passé.' : 'Joueurs et équipes : l\'essentiel de la nuit. Touche un match pour ne voir que lui.'}</p>
    <div class="pick days" role="group" aria-label="Jour">${days.map(d => `<button type="button" data-day="${d.day}" aria-pressed="${d === now}">${dayName(d.day)}</button>`).join('')}</div>
    ${slate(now.games)}${one ? `<p class="openone"><a class="solid" href="#/match/${esc(one.id)}">Ouvrir ${esc(team(one.away))} – ${esc(team(one.home))}</a></p>` : ''}
    ${games.length ? `${homeBrief(rows, games, past)}<div class="two homecols" style="margin-top:var(--gap)"><div class="stack">${homePlayers(rows, past, !one)}${past ? '' : homeAbsent(kept)}</div><div class="stack">${homeTeams(games)}${past ? '' : coachPanel(kept)}</div></div>` : '<p class="empty">Les pronostics de cette journée arrivent à la prochaine mise à jour.</p>'}${again(now.games)}`;
}

/* ---------- live: the night as it goes ---------- */
const liveNight = () => {
  const days = state.index.days, on = days.find(d => d.games.some(g => state.live[g.id] && !state.live[g.id].over)), near = days.find(d => d.day === state.index.today) || days.find(d => d.day > state.index.today);
  return on || near;
};
/* 0 before the start, 1 at the end. */
const partOf = g => { const live = state.live[g.id]; return g.status === 'FINAL' || live?.over ? 1 : live ? L.elapsed(live.period, live.clock) : 0; };
const begun = g => g.status === 'FINAL' || !!state.live[g.id];
const ended = g => g.status === 'FINAL' || !!state.live[g.id]?.over;
/* What a player or a team has done so far: ESPN's box score, else our own file once the game is settled. */
function doneBy(g, game, kind, id, stat) {
  const box = state.boxes[g.id]?.data;
  if (kind === 'team') {
    const where = id === g.home ? 'home' : 'away', score = scoreOf(g);
    if (stat === 'points' && score) return score[where === 'home' ? 0 : 1];
    return box?.teams[where] ? meanOf(box.teams[where], stat) : game?.teams[id]?.actual ? meanOf(game.teams[id].actual, stat) : null;
  }
  if (box?.players[id]) return meanOf(box.players[id].values, stat);
  const person = game?.players.find(p => p.id === id);
  if (Array.isArray(person?.actual)) return played(person.actual, stat, 1);
  return box && Object.keys(box.players).length && begun(g) ? 0 : null;
}
const minutesOf = (g, person) => state.boxes[g.id]?.data.players[person.id]?.minutes ?? (Array.isArray(person.actual) ? person.actual[0] : 0);
/* One bet of Coach right now: what is done, the line, and the chance that is left. */
function betNow(l, night, full) {
  const g = night.games.find(x => x.id === l.game_id), game = full?.games[l.game_id];
  if (!g || !begun(g)) return {word: g ? hour(g.tipoff) : '–', state: 'wait', now: null, chance: null};
  const part = partOf(g), over = ended(g), score = scoreOf(g), person = game?.players.find(p => p.id === l.subject_id);
  let now = null, mean = null, model_ = 'base', kind = 'player';
  if (l.group === 'props' || l.group === 'defense') { now = doneBy(g, game, 'player', l.subject_id, l.stat); if (person) { model_ = model(person); mean = meanOf(person[model_], l.stat); } }
  else if (l.group === 'team') { kind = 'team'; now = doneBy(g, game, 'team', l.subject_id, l.stat); const t = game?.teams[l.subject_id]; if (t) { model_ = model(t); mean = meanOf(teamMean(t), l.stat); } }
  else if (l.group === 'total') now = score ? score[0] + score[1] : null;
  else now = score ? (l.subject_id === g.home ? 1 : -1) * (score[0] - score[1]) : null;
  if (now === null) return {word: 'En attente', state: 'wait', now, chance: null, part};
  const counting = !['winner', 'spread'].includes(l.group), past = now > l.line, wantOver = l.side === 'over';
  if (over) { if (kind === 'player' && ['props', 'defense'].includes(l.group) && person && !minutesOf(g, person)) return {word: 'Annulé', state: 'wait', now, chance: null, part}; return {word: past === wantOver ? 'Gagné' : 'Perdu', state: past === wantOver ? 'won' : 'lost', now, chance: past === wantOver ? 1 : 0, part}; }
  if (counting && past) return {word: wantOver ? 'Déjà gagné' : 'Déjà perdu', state: wantOver ? 'won' : 'lost', now, chance: wantOver ? 1 : 0, part};
  const above = mean === null ? null : O.over(state.index.odds, kind, l.stat, mean * (1 - part), l.line - now, model_), chance = above === null ? null : wantOver ? above : 1 - above;
  return {word: 'En cours', state: 'run', now, chance, part};
}
function betRow(l, night, full) {
  const b = betNow(l, night, full), g = night.games.find(x => x.id === l.game_id), first = own(l, l.coach) ?? l.chance, goal = Math.ceil(Math.max(1, l.line)), bar = b.now !== null && l.line > 0;
  return `<a class="bet" href="#/direct" data-pick="liveGame:${esc(l.game_id)}"><span><b>${esc(coachName(l))}</b><small class="soft">${esc(coachWhat(l))}, ${fixture(l, g)}</small></span><span class="num"><b>${b.now === null ? '–' : ['winner', 'spread'].includes(l.group) ? signed(b.now, 0) : `${b.now} <small class="soft">/ ${goal}</small>`}</b></span>
    <div class="track">${bar ? `<i style="width:${Math.min(100, b.now / goal * 100).toFixed(0)}%;background:var(--${b.state === 'won' ? 'good' : b.state === 'lost' ? 'under' : 'ochre'})"></i>` : ''}</div><span class="small num">${b.state === 'won' ? mark(true, b.word) : b.state === 'lost' ? mark(false, b.word) : b.chance !== null ? `${pct(b.chance)} de chance <span class="soft">(${pct(first)} au départ)</span>` : `<span class="soft">${b.word}</span>`}</span></a>`;
}
/* Error so far, against what was expected at that minute, for Jupiter and for the season average. */
function liveScore(night, full, stat) {
  let mine = 0, usual = 0, n = 0;
  for (const g of night.games.filter(begun)) {
    const game = full?.games[g.id], part = partOf(g);
    if (!game || !part || (!state.boxes[g.id] && g.status !== 'FINAL')) continue;
    for (const p of game.players) {
      const now = doneBy(g, game, 'player', p.id, stat);
      if (now === null || !minutesOf(g, p)) continue;
      mine += Math.abs(now - meanOf(p[model(p)], stat) * part); usual += Math.abs(now - meanOf(p.average, stat) * part); n++;
    }
  }
  return n ? {mine: mine / n, usual: usual / n, n} : null;
}
function liveCards(games, chosen) {
  return `<div class="slate" role="group" aria-label="Match">${games.map(g => {
    const score = scoreOf(g), shown = score || [null, null], side = (code, value, best) => `<span class="${best ? 'best' : ''}">${tile(code)}<b class="num">${ok(value) ? value : '–'}</b></span>`;
    return `<button type="button" data-pick="liveGame:${esc(g.id)}" aria-pressed="${g === chosen}" aria-label="${esc(team(g.away))} – ${esc(team(g.home))}">${gameTime(g)}${side(g.away, shown[1], shown[1] > shown[0])}${side(g.home, shown[0], shown[0] > shown[1])}</button>`;
  }).join('')}</div>`;
}
/* Total points minute after minute, against the pace Jupiter expected. */
function liveCurve(g, game) {
  const mean = gameOf(game)?.total ?? null, part = partOf(g), score = scoreOf(g), track = [...(state.boxes[g.id]?.data.track || [])].map(([p, a, h]) => [p, a + h]);
  if (mean === null || !score) return '';
  const now = score[0] + score[1], line = g.neptune?.line, all = [[0, 0], ...track, ...(!track.length || track[track.length - 1][0] < part ? [[part, now]] : [])], end = L.finish(now, mean, part), top = Math.max(mean, end, line || 0, now) * 1.08;
  const px = p => 44 + p * 520, py = v => 206 - v / top * 190, gap = now - mean * part;
  return `<section class="panel"><h2>Le total au fil du match</h2><p class="soft">${ended(g) ? `Terminé à <b>${now}</b> points, Jupiter prévoyait ${num(mean)}.` : `<b>${now}</b> points marqués, Jupiter en attendait ${num(mean * part, 0)} à ce moment. Fin estimée : <b>${num(end, 0)}</b> (prévu ${num(mean, 0)}).`}</p>
    <svg class="plot" viewBox="0 0 600 236" role="img" aria-label="Total de points au fil du match, face au rythme prévu par Jupiter">${[0, .25, .5, .75, 1].map((p, i) => `<path d="M${px(p)} 16V206" stroke="#dfe5ee"/><text x="${px(p)}" y="226" text-anchor="middle">${['Début', 'QT 1', 'Mi-temps', 'QT 3', 'Fin'][i]}</text>`).join('')}
      <path d="M${px(0)} ${py(0)}L${px(1)} ${py(mean).toFixed(1)}" stroke="#8590a5" stroke-width="2" stroke-dasharray="5 5"/>${ok(line) ? `<circle cx="${px(1)}" cy="${py(line).toFixed(1)}" r="5" fill="#161d33"${tip('Ligne du marché', [['Total', num(line)]])}/>` : ''}
      ${ended(g) ? '' : `<path d="M${px(part).toFixed(1)} ${py(now).toFixed(1)}L${px(1)} ${py(end).toFixed(1)}" stroke="#d9a14a" stroke-width="2" stroke-dasharray="2 5"/>`}<path d="${all.map(([p, v], i) => `${i ? 'L' : 'M'}${px(p).toFixed(1)} ${py(v).toFixed(1)}`).join('')}" fill="none" stroke="${gap >= 0 ? '#2c5aa0' : '#a8512f'}" stroke-width="3" stroke-linejoin="round"/><circle cx="${px(part).toFixed(1)}" cy="${py(now).toFixed(1)}" r="5" fill="${gap >= 0 ? '#2c5aa0' : '#a8512f'}"/></svg>
    <p class="small soft">Trait plein : le réel. Pointillé gris : le rythme prévu.${ok(line) ? ' Point noir : la ligne du marché.' : ''}</p></section>`;
}
function liveTeams(g, game) {
  const part = partOf(g), cell = (code, stat) => {
    const now = doneBy(g, game, 'team', code, stat), mean = meanOf(teamMean(game.teams[code]), stat);
    return `<td${tip(`${team(code)}, ${STAT[stat][1]}`, [['Maintenant', now ?? '–'], ['Attendu à ce moment', num(mean * part)], ['Prévu à la fin', num(mean)], ...(now === null ? [] : [['Fin estimée', num(L.finish(now, mean, part))]])])}>${now ?? '–'} <small class="side-${now === null || now >= mean * part ? 'over' : 'under'}">${now === null ? '' : signed(now - mean * part)}</small></td>`;
  };
  const lead = gameOf(game), score = scoreOf(g), favourite = lead.home_wins >= .5 ? g.home : g.away, ahead = score && score[0] !== score[1] ? (score[0] > score[1] ? g.home : g.away) : null;
  return `<section class="panel"><h2>Équipes</h2><p class="soft">Jupiter voyait <b>${esc(team(favourite))}</b> gagner, à ${pct(Math.max(lead.home_wins, 1 - lead.home_wins))}. ${!ahead ? 'Égalité.' : ahead === favourite ? mark(true, ended(g) ? 'gagné' : 'devant') : mark(false, ended(g) ? 'perdu' : 'derrière')}</p>
    <table class="faceoff"><thead><tr><th></th><th>${esc(team(g.away))}</th><th>${esc(team(g.home))}</th></tr></thead><tbody>${state.index.stats.map(s => `<tr><td>${STAT[s][0]}</td>${cell(g.away, s)}${cell(g.home, s)}</tr>`).join('')}</tbody></table><p class="small soft" style="margin-top:8px">À côté : l'écart avec ce que Jupiter attendait à cette minute.</p></section>`;
}
function livePlayers(g, game) {
  const stat = state.stat, part = partOf(g), rows = game.players.map(p => ({p, now: doneBy(g, game, 'player', p.id, stat), mean: meanOf(p[model(p)], stat), minutes: minutesOf(g, p)})).filter(r => r.now !== null && (r.minutes || r.p.listed !== 'Out') && (r.minutes || !ended(g))).sort((a, b) => b.mean - a.mean).slice(0, 16), max = Math.max(1, ...rows.map(r => Math.max(r.now, r.mean)));
  return `<section class="panel" style="margin-top:var(--gap)"><h2>Joueurs</h2>${pick('stat', Object.entries(STAT).map(([k, v]) => [k, v[0]]), 'Statistique')}${rows.length ? `<div class="prows wide">${rows.map(({p, now, mean, minutes}) => {
    const due = mean * part, end = L.finish(now, mean, part), up = now >= due;
    return `<div class="prow"${tip(p.name, [['Maintenant', now], ['Attendu à ce moment', num(due)], ['Fin estimée', num(end)], ['Prévu avant le match', num(mean)], ['Moyenne de saison', num(meanOf(p.average, stat))], ['Minutes', minutes]])}><b>${esc(p.name)} <span class="soft small">${esc(p.team)}, ${minutes} min</span></b><span class="num big">${now}</span>
      <div class="track"><i style="width:${(now / max * 100).toFixed(1)}%;background:${color(p.team)}"></i><u style="left:${(mean / max * 100).toFixed(1)}%"></u></div><span class="small soft num">${ended(g) ? `Prévu ${num(mean)}, <span class="side-${now >= mean ? 'over' : 'under'}">${signed(now - mean)}</span>` : `<span class="side-${up ? 'over' : 'under'}">${signed(now - due)}</span> sur son rythme. Fin estimée ${num(end)}, prévu ${num(mean)}`}</span></div>`;
  }).join('')}</div>` : '<p class="soft" style="margin-top:12px">La feuille de match n\'est pas encore arrivée.</p>'}<p class="small soft">Barre : le réel. Trait : la prévision pour tout le match.</p></section>`;
}
async function pageLive() {
  const night = liveNight();
  if (!night) return '<h1>En direct</h1><p class="lead">Aucun match au programme pour l\'instant.</p>';
  const full = await loadDay(night.day), order = g => ended(g) ? 2 : begun(g) ? 0 : 1, games = [...night.games].sort((a, b) => order(a) - order(b) || (a.tipoff < b.tipoff ? -1 : 1)), going = games.filter(g => order(g) === 0), over = games.filter(ended), next = games.find(g => order(g) === 1);
  const g = games.find(x => x.id === state.liveGame) || games[0], game = full?.games[g.id], score = liveScore(night, full, 'points');
  const led = games.filter(x => begun(x) && x.game && scoreOf(x) && scoreOf(x)[0] !== scoreOf(x)[1]), right = led.filter(x => ((gameOf(full?.games[x.id] || x) || x.game).home_wins >= .5) === (scoreOf(x)[0] > scoreOf(x)[1]));
  const bets = (state.coach?.lines || []).filter(l => l.list === 'CHOICE' && l.day === night.day), states = bets.map(l => betNow(l, night, full)), plan = state.coach?.intuitions?.nights?.find(n => n.day === night.day);
  const cell = (title, value, note) => `<div class="say"><span>${title}</span><b class="num">${value}</b><small>${note}</small></div>`, wait = next ? Math.max(0, Math.round((Date.parse(next.tipoff) - Date.now()) / 6e4)) : 0;
  const moods = plan ? Object.entries(plan.moods).filter(([, m]) => m.picks).map(([k, m]) => { const now = m.picks.map(p => betNow(p, night, full)), known = now.every(b => b.chance !== null || b.state === 'wait'); return {k, n: m.picks.length, won: now.filter(b => b.state === 'won').length, lost: now.filter(b => b.state === 'lost').length, hope: known ? m.picks.reduce((a, p, i) => a + p.share * (now[i].word === 'Annulé' ? 0 : (now[i].chance ?? p.chance) / p.cost - 1), 0) : null, sure: m.picks.reduce((a, p, i) => a + (now[i].state === 'won' ? p.share / p.cost : 0), 0)}; }) : [];
  return `<h1 class="livehead">En direct</h1><p class="lead">Ce que Jupiter avait prévu, face à ce qui se passe. <span class="pulse ${state.liveLost ? 'off' : ''}"><i></i><span id="liveAge">${state.liveAt ? 'à jour' : state.liveLost ? 'scores injoignables, nouvel essai dans 5 s' : 'connexion…'}</span></span></p>
    <section class="panel brief" style="margin-top:20px" aria-label="En ce moment"><h2>En ce moment</h2><div class="says four">
      ${cell('Matchs en cours', going.length, `${plural(over.length, 'fini')}${next ? `, prochain ${wait ? `dans ${wait >= 60 ? `${Math.floor(wait / 60)} h ${String(wait % 60).padStart(2, '0')}` : wait + ' min'}` : 'maintenant'}` : ''}`)}
      ${cell('Favoris devant', led.length ? `${right.length} / ${led.length}` : '–', 'équipes que Jupiter voyait gagner')}
      ${cell('Écart par joueur', score ? num(score.mine) : '–', score ? `point${score.mine >= 2 ? 's' : ''}, contre ${num(score.usual)} avec la moyenne de saison` : 'dès les premiers points')}
      ${cell('Choix de Coach', `${states.filter(b => b.state === 'won').length} / ${bets.length}`, `gagnés, ${plural(states.filter(b => b.state === 'lost').length, 'perdu')}`)}</div>
      ${score ? `<p>${Math.abs(score.mine - score.usual) < .1 ? 'Pour l\'instant, Jupiter et la moyenne de saison font <b>jeu égal</b>' : score.mine < score.usual ? 'Pour l\'instant, Jupiter est <b>plus proche du réel</b> que la moyenne de saison' : 'Pour l\'instant, Jupiter est <b>moins proche du réel</b> que la moyenne de saison'}, sur les points de ${plural(score.n, 'joueur')}. Une soirée ne suffit pas pour conclure.</p>` : ''}</section>
    ${liveCards(games, g)}
    ${begun(g) && game ? `<div class="two" style="margin-top:var(--gap)">${liveCurve(g, game)}${liveTeams(g, game)}</div>${livePlayers(g, game)}` : `<section class="panel"><h2>${esc(team(g.away))} – ${esc(team(g.home))}</h2><p class="soft">Le match commence à ${hour(g.tipoff)}. ${game?.game ? `Jupiter prévoit ${num(g.points[1], 0)} – ${num(g.points[0], 0)}.` : ''} <a href="#/match/${esc(g.id)}">Voir les pronostics</a></p></section>`}
    ${bets.length ? `<section class="panel" style="margin-top:var(--gap)"><h2>Les choix de Coach</h2><p class="small soft">La chance se recalcule avec ce qui est déjà fait et le temps qui reste. C'est une estimation.</p><div class="bets">${bets.map((l, i) => [l, states[i]]).sort((a, b) => ['run', 'won', 'lost', 'wait'].indexOf(a[1].state) - ['run', 'won', 'lost', 'wait'].indexOf(b[1].state)).map(([l]) => betRow(l, night, full)).join('')}</div></section>` : ''}
    ${moods.length ? `<section class="panel" style="margin-top:var(--gap)"><h2>Les intuitions du Coach</h2><p class="small soft">Celles enregistrées avant le premier match. Exemple fictif, en pourcentage de la somme.</p><div class="scroll" style="margin-top:8px"><table class="faceoff ways moodtable four"><thead><tr><th></th><th>Gagnés</th><th>Perdus</th><th>Déjà récupéré</th><th>Bilan estimé</th></tr></thead><tbody>${moods.map(m => `<tr><td><i style="background:${MOODS[m.k][2]}"></i>${MOODS[m.k][0]}</td><td>${m.won} / ${m.n}</td><td>${m.lost}</td><td>${num(m.sure, 0)} %</td><td><b class="side-${m.hope >= 0 ? 'good' : 'under'}">${m.hope === null ? '–' : share(m.hope)}</b></td></tr>`).join('')}</tbody></table></div></section>` : ''}`;
}
/* Every 5 seconds while the page is open: the scores, the game on screen, and one other game in turn. */
let liveBusy = false, liveTurn = 0;
const onLive = () => location.hash.startsWith('#/direct');
async function readBox(g) {
  const data = L.box(await liveJSON('game=' + g.id, 'summary?event=' + g.id));
  if (Object.keys(data.players).length || !state.boxes[g.id]) state.boxes[g.id] = {over: ended(g), data};
}
async function liveTick() {
  if (liveBusy || document.hidden || !state.index || !onLive()) return;
  liveBusy = true;
  try {
    const good = await loadScores(), night = liveNight(), open = (night?.games || []).filter(g => begun(g) && g.status !== 'FINAL' && !state.boxes[g.id]?.over), shown = open.find(g => g.id === state.liveGame) || open.find(g => !ended(g)), missing = open.filter(g => !state.boxes[g.id]), others = open.filter(g => g !== shown);
    const asked = new Set([shown, ...missing, others[liveTurn++ % Math.max(1, others.length)]].filter(Boolean)), read = await Promise.allSettled([...asked].map(readBox));
    state.liveLost = !good || (read.length > 0 && read.every(r => r.status === 'rejected'));
    if (!state.liveLost) state.liveAt = Date.now();
    if (onLive()) await render();
  } finally { liveBusy = false; }
}
function liveClock() {
  const slot = $('#liveAge');
  if (slot && state.liveAt) { const s = Math.round((Date.now() - state.liveAt) / 1000); slot.textContent = state.liveLost ? `connexion perdue, données d'il y a ${s} s` : s < 2 ? 'à jour' : `il y a ${s} s`; }
}

/* ---------- LUNA ---------- */
const LUNA_STATS = [['minutes', 'Minutes'], ['points', 'Points'], ['rebounds', 'Rebonds'], ['assists', 'Passes']];
const lunaPair = (p, stat) => stat === 'minutes' ? p.minutes : [meanOf(p.base, stat), p.candidate ? meanOf(p.candidate, stat) : null];
function lunaShifts(game, stat, most) {
  const floor = stat === 'minutes' ? 1 : .3;
  return game.players.filter(p => p.candidate && p.listed !== 'Out').map(p => [p, ...lunaPair(p, stat)]).filter(r => Math.abs(r[2] - r[1]) >= floor)
    .sort((a, b) => Math.abs(b[2] - b[1]) - Math.abs(a[2] - a[1])).slice(0, most).sort((a, b) => (b[2] - b[1]) - (a[2] - a[1]));
}
function lunaBars(game, stat, most = 14) {
  const rows = lunaShifts(game, stat, most), max = Math.max(...rows.map(r => Math.abs(r[2] - r[1])), 1);
  if (!rows.length) return '<p class="soft" style="margin-top:14px">Aucun changement notable pour cette statistique.</p>';
  return `<div class="shifts">${rows.map(([p, before, after]) => { const by = after - before, up = by > 0;
    return `<div class="shift"${tip(`${p.name}, ${p.team}`, LUNA_STATS.map(([k, name]) => { const [b, a] = lunaPair(p, k); return [name, `${num(b)} → ${num(a)}`]; }), 'Sans LUNA → avec LUNA')}><b>${esc(p.name)} <span class="soft small">${esc(p.team)}</span></b><span class="mid"><i class="${up ? 'up' : 'down'}" style="${up ? 'left' : 'right'}:50%;width:${(Math.abs(by) / max * 50).toFixed(1)}%"></i></span><span class="num side-${up ? 'over' : 'under'}">${signed(by)}</span></div>`; }).join('')}</div>`;
}
/* A long absence is already in every average: only the recent ones move the forecasts. */
function lunaAbsences(game) {
  const recent = p => p.last.length && game.teams[p.team].form.length && p.last[p.last.length - 1][0] >= game.teams[p.team].form[0][0];
  const list = (word, keep) => game.players.filter(p => p.listed === word && keep(p)).sort((a, b) => b.average[0] - a.average[0]);
  const people = (title, who, kind) => who.length ? `<h3 class="gapless">${title}</h3><div class="faces">${who.map(p => `<span class="face ${kind}"${tip(`${p.name}, ${p.team}`, [['Points de moyenne', num(p.average[0])], ['Minutes de moyenne', num(p.average_minutes)], ['Dernier match', p.last.length ? zurich(p.last[p.last.length - 1][0] + 'T12:00:00Z', {day: 'numeric', month: 'long'}) : '–'], ...(p.return ? [['Retour annoncé', zurich(p.return.slice(0, 10) + 'T12:00:00Z', {day: 'numeric', month: 'long'})]] : [])])}>${tile(p.team)}${esc(p.name)}</span>`).join('')}</div>` : '';
  const out = list('Out', recent), maybe = list('Day-To-Day', () => true), long = list('Out', p => !recent(p));
  return people('Absents récents', out, 'out') + people('Incertains', maybe, 'maybe') + people('Absents depuis longtemps', long, 'long') || '<p style="margin-top:12px">Aucun absent, aucun joueur incertain.</p>';
}
async function pageLuna() {
  const games = await upcoming(), r = state.replay;
  if (!games.some(([id]) => id === state.game)) state.game = games[0]?.[0] || '';
  const chosen = games.find(([id]) => id === state.game), game = chosen?.[1];
  const gain = key => 100 * (r.comparison[key].base_mae - r.comparison[key].candidate_mae) / r.comparison[key].base_mae;
  const keys = ['minutes', ...state.index.stats], best = r ? Math.max(...keys.map(gain), .1) : 1;
  return `<h1>Ce que changent les absences</h1><p class="lead">Choisis un match : le résumé dit ce que prévoit Neptune, ce que LUNA y change et ce qu'en pense Jupiter.</p>
    ${game ? `${gamePicker(games, g => { const n = g.players.filter(p => p.listed === 'Out').length; return n ? plural(n, 'absent') : 'complet'; })}
    <div style="margin-top:var(--gap)">${recap(game, state.game)}</div>
    ${placeSection(game)}
    <div class="two" style="margin-top:var(--gap)"><section class="panel"><h2>Qui déplace le total</h2><p class="small soft">Effet de chacun sur les points du match, dans le calcul de Neptune.</p>${lunaMoves(game)}<p class="small soft" style="margin-top:10px">Un marqueur absent fait baisser le total. Un joueur qui protège le cercle le fait monter quand il manque. Un retour compte dans l'autre sens.</p></section>
    <section class="panel"><h2>Qui manque</h2>${lunaAbsences(game)}<p class="small" style="margin-top:16px"><a href="#/match/${esc(state.game)}">Ouvrir le match</a></p></section></div>
    <section class="panel" style="margin-top:var(--gap)"><h2>Ce qui change depuis leurs derniers matchs</h2><p class="small soft">Plus haut, on compare à toute la saison. Ici, aux derniers matchs : un joueur peut jouer plus que d'habitude, mais moins que la semaine dernière si un titulaire revient.</p>${pick('lunaStat', LUNA_STATS, 'Statistique')}${lunaBars(game, state.lunaStat, 10)}<p class="small soft" style="margin-top:10px">À droite : LUNA prévoit plus que ces derniers matchs. À gauche : moins.</p></section>` : '<p class="empty">Aucun match à venir. Les absences arrivent avec les prochaines prévisions.</p>'}
    ${r ? `<details class="panel"><summary>Est-ce que LUNA aide vraiment ?</summary><p class="small soft">Part d'erreur en moins grâce à LUNA, recalcul sur ${r.games} matchs. En direct : ${state.index.results.comparison?.games || 0} matchs jugés sur 400.</p>
      <div class="gains">${keys.map(k => { const v = r.comparison[k], sure = v.difference_95[1] < 0, name = k === 'minutes' ? 'Minutes' : STAT[k][0]; return `<div class="gain"${tip(name, [['Erreur sans LUNA', num(v.base_mae, 2)], ['Erreur avec LUNA', num(v.candidate_mae, 2)], ['Lignes de joueurs', v.rows]], sure ? 'Gain net dans le recalcul' : 'Différence trop petite pour être sûre')}><span>${name}</span><div class="track"><i style="width:${Math.max(1, gain(k) / best * 100).toFixed(1)}%;background:var(--${sure ? 'ochre' : 'faint'})"></i></div><b class="num">${signed(-gain(k))} %</b></div>`; }).join('')}</div>
      <p class="small soft" style="margin-top:12px">En gris : non démontré. Depuis la version 2.3, les absences corrigent aussi les équipes. Chez Neptune, LUNA retire en moyenne 0,11 point d'erreur sur le total, mesuré sur 2 493 matchs rejoués.</p></details>` : ''}`;
}
/* Shared by Joueurs and LUNA. */
function gamePicker(games, extra) {
  const days = [...new Set(games.map(([id]) => allGames().find(g => g.id === id).day))];
  return days.map(day => `<h3 class="gapless">${dayName(day)}</h3>${pick('game', games.filter(([id]) => allGames().find(g => g.id === id).day === day).map(([id, g]) => [id, `${g.away} – ${g.home}`, extra(g)]), dayName(day))}`).join('');
}

async function pageMatch(id) {
  const summary = allGames().find(g => g.id === id), day = summary && await loadDay(summary.day), game = day?.games[id];
  if (!game) return `<a class="back" href="#/">‹ Matchs</a><h1>Ce match n'est plus affiché</h1><p class="lead">Jupiter garde ici les cinq derniers jours. Reviens à la liste pour en choisir un autre.</p>`;
  for (const code of [game.home, game.away]) game.teams[code].id = code;
  const final = game.status === 'FINAL', score = scoreOf(summary), live = state.live[id], hasForecast = !!game.game;
  const points = code => score ? score[code === game.home ? 0 : 1] : Math.round(teamMean(game.teams[code])?.[0]);
  const side = code => `<div>${tile(code)}<h1>${esc(team(code))}</h1><span class="pts num">${ok(points(code)) ? points(code) : '–'}</span><span class="small soft">${score && hasForecast ? 'prévu ' + num(teamMean(game.teams[code])[0], 0) : code === game.home ? 'à domicile' : 'à l\'extérieur'}</span></div>`;
  const status = final || live?.over ? '<b>Terminé</b>' : live ? `<b>En cours</b>${live.period > 4 ? 'Prolongation' : 'Quart-temps ' + live.period}, ${esc(live.clock)}` : `<b class="num">${hour(game.tipoff)}</b>${zurich(game.tipoff, {weekday: 'long', day: 'numeric', month: 'long'})}`;
  const touched = game.players.filter(p => p.candidate && Math.abs(p.minutes[1] - p.minutes[0]) >= 2).length;
  const tabs = [['summary', 'Résumé'], ...(final || game.recomputed ? [] : [['simulation', 'Simulation']]), ...Object.entries(STAT).map(([k, v]) => [k, v[0]]), ['teams', 'Équipes']];
  if (!tabs.some(t => t[0] === state.tab)) state.tab = 'summary';
  return `<a class="back" href="#/">‹ Matchs</a>
  <section class="panel"><div class="duel">${side(game.away)}<div class="mid">${status}</div>${side(game.home)}</div>
    </section>
  ${recap(game, id, (final || live?.over) && score ? score[0] + score[1] : null, live && !live.over && score ? score[0] + score[1] : null)}
  ${final && hasForecast ? `<p style="margin-top:14px"><a href="#/journal" data-autopsy="${esc(id)}|${esc(summary.day)}">Pourquoi ce résultat ? Voir l'autopsie</a></p>` : ''}
  ${!hasForecast ? '<p class="empty">Jupiter n\'avait pas encore de prévision pour ce match.</p>' : `
  ${game.recomputed ? '<p class="warn" style="margin-top:var(--gap)"><b>Pronostics recalculés</b> avec les seules données connues avant le match. Ils ne comptent pas dans les verdicts.</p>' : `<section class="lens" aria-label="Lunette LUNA"><p><b>Lunette LUNA</b><br>${state.luna ? `Les absences annoncées sont prises en compte, pour les équipes et les joueurs : ${plural(touched, 'joueur gagne ou perd', 'joueurs gagnent ou perdent')} au moins 2 minutes.` : 'Les absences sont ignorées : chaque joueur garde son rythme habituel.'}</p>
    <div class="switch" role="group" aria-label="Lunette LUNA"><button type="button" data-luna="0" aria-pressed="${!state.luna}">Sans LUNA</button><button type="button" data-luna="1" aria-pressed="${state.luna}">Avec LUNA</button></div></section>`}
  <div class="tabs"><div class="pick" role="tablist" aria-label="Catégories">${tabs.map(([k, v]) => `<button type="button" role="tab" data-tab="${k}" aria-selected="${k === state.tab}">${esc(v)}</button>`).join('')}</div></div>
  ${state.tab === 'summary' ? matchSummary(game, id) : state.tab === 'simulation' ? matchSimulation(game, id) : state.tab === 'teams' ? matchTeams(game, id) : matchPlayers(game, id)}`}`;
}
const castHelp = final => `<p class="small soft" style="margin:12px 2px 0">La bande montre où le résultat tombe huit fois sur dix, sa partie foncée une fois sur deux. Trait noir : la prévision. Pointillé : la ligne, que tu peux changer.${state.luna ? ' Trait gris : la prévision sans LUNA.' : ''}${final ? ' Point vert : le résultat.' : ' Les chances supposent que le joueur joue.'}</p>`;
function matchPlayers(game, id) {
  const stat = state.tab;
  let people = game.players.filter(p => (!state.team || p.team === state.team) && (!state.priced || !game.quotes.length || quotesFor(game, 'player', p.id, stat).length)
    && (!state.touched || game.recomputed || (p.candidate && Math.abs(p.minutes[1] - p.minutes[0]) >= 2)));
  const views = new Map(people.map(p => [p, read(game, id, 'player', p, stat)]));
  const by = {mean: p => -views.get(p).mean, chance: p => -Math.abs(views.get(p).chance - .5), rise: p => -(views.get(p).mean - views.get(p).average)}[state.sort];
  people = people.sort((a, b) => by(a) - by(b));
  const max = Math.max(...game.players.map(p => O.range(state.index.odds, 'player', stat, meanOf(p[model(p)], stat), model(p))[3]), ...people.map(p => views.get(p).actual || 0), 1) * 1.05, scale = [0, max];
  return `<div class="tools"><select data-set="team" aria-label="Équipe"><option value="">Les deux équipes</option>${[game.away, game.home].map(c => `<option value="${c}" ${state.team === c ? 'selected' : ''}>${esc(team(c))}</option>`).join('')}</select>
    <select data-set="sort" aria-label="Trier"><option value="mean">Plus haute prévision</option><option value="chance" ${state.sort === 'chance' ? 'selected' : ''}>Chance la plus nette</option><option value="rise" ${state.sort === 'rise' ? 'selected' : ''}>En hausse sur sa moyenne</option></select>
    ${game.quotes.length ? `<label class="check"><input type="checkbox" data-flag="priced" ${state.priced ? 'checked' : ''}>Avec un prix de marché</label>` : ''}
    ${game.recomputed ? '' : `<label class="check"><input type="checkbox" data-flag="touched" ${state.touched ? 'checked' : ''}>Touchés par LUNA</label>`}</div>
    <section class="panel list">${people.length ? people.map(p => castRow(game, id, 'player', p, stat, scale)).join('') : '<p class="empty">Aucun joueur avec ces filtres. Retires-en un pour revoir la liste.</p>'}</section>${castHelp(game.status === 'FINAL')}`;
}
function matchTeams(game, id) {
  return state.index.stats.map(stat => {
    const both = [game.away, game.home].map(c => game.teams[c]);
    const ends = both.flatMap(t => [...O.range(state.index.odds, 'team', stat, meanOf(teamMean(t), stat), model(t)), ...(t.actual ? [meanOf(t.actual, stat)] : [])]);
    const margin = (Math.max(...ends) - Math.min(...ends)) * .35, scale = [Math.max(0, Math.floor(Math.min(...ends) - margin)), Math.ceil(Math.max(...ends) + margin)];
    return `<section class="panel list"><h2 style="padding:16px 20px 4px">${esc(STAT[stat][0])}</h2>${both.map(t => castRow(game, id, 'team', t, stat, scale)).join('')}</section>`;
  }).join('') + castHelp(game.status === 'FINAL') + '<p class="small soft" style="margin:6px 2px 0">Avec LUNA, le moteur d\'équipe tient compte des absences des deux côtés, du repos et des adversaires déjà affrontés.</p>';
}
function matchSummary(game, id) {
  const leaders = ['points', 'rebounds', 'assists', 'three_pointers_made'].map(stat => {
    const top = game.players.filter(p => p.listed !== 'Out' || game.status === 'FINAL').map(p => [p, meanOf(p[model(p)], stat)]).sort((a, b) => b[1] - a[1]).slice(0, 5), max = top[0]?.[1] || 1;
    return `<section class="panel"><h2>${esc(STAT[stat][0])}</h2><div class="leaders">${top.map(([p, v]) => `<div class="leader"><b>${esc(p.name)} <span class="soft small">${esc(p.team)}</span></b><span class="num">${num(v)}</span><div class="bar"><i style="width:${v / max * 100}%;background:${color(p.team)}"></i></div></div>`).join('')}</div>
      <p class="small" style="margin-top:6px"><button class="link" type="button" data-tab="${stat}">Tous les joueurs</button></p></section>`;
  });
  const forms = [game.away, game.home].map(c => `<section class="panel"><h2>${esc(team(c))}</h2><p class="small soft">${game.teams[c].rest === null ? '' : plural(game.teams[c].rest, 'jour') + ' depuis le dernier match.'}</p>${teamForm(game.teams[c])}</section>`).join('');
  return `${placeSection(game)}<div class="two"><div class="stack">${forms}</div>${lunaPanel(game)}</div><div class="two" style="margin-top:var(--gap)">${leaders.join('')}</div>`;
}
/* ---------- simulation ---------- */
function simulation(game, id) {
  const lens = state.luna ? 'candidate' : 'base', key = [id, lens, state.index.generated_at].join('|');
  if (state.sims.key === key) return state.sims;
  const players = game.players.filter(p => p.listed !== 'Out'), which = game.teams[game.home].candidate && state.luna ? 'candidate' : 'base';
  const run = O.simulate(state.index.odds, {home: teamMean(game.teams[game.home])[0], away: teamMean(game.teams[game.away])[0], model: which,
    players: players.map(p => ({model: model(p), means: [0, 1, 2].map(i => p[model(p)][i])}))}, 4000, Number(id) % 1e9);
  return state.sims = {key, players, run};
}
function matchSimulation(game, id) {
  const {players, run} = simulation(game, id), {n, home, away, lines} = run, count = test => { let k = 0; for (let i = 0; i < n; i++) if (test(i)) k++; return k / n; };
  const lineKey = 'sim|' + id, line = state.lines[lineKey] ?? game.neptune?.line ?? Math.floor(gameOf(game).total) + .5;
  const bars = (value, size, hit, label, name) => {
    const bins = {}; for (let i = 0; i < n; i++) { const b = Math.floor(value(i) / size); bins[b] = (bins[b] || 0) + 1; }
    const keys = Object.keys(bins).map(Number).filter(k => bins[k] > n / 400), low = Math.min(...keys), high = Math.max(...keys), most = Math.max(...Object.values(bins));
    return `<div class="bars2" role="img" aria-label="${esc(name)}">${Array.from({length: high - low + 1}, (_, i) => low + i).map(k => `<span${tip(label(k * size, k * size + size - 1), [['Parties', bins[k] || 0], ['Part', pct((bins[k] || 0) / n)]])}><i class="${hit(k * size + size / 2) ? 'hit' : ''}" style="height:${((bins[k] || 0) / most * 100).toFixed(1)}%"></i></span>`).join('')}</div><div class="axis small soft"><span>${label(low * size, low * size + size - 1)}</span><span>${label(high * size, high * size + size - 1)}</span></div>`;
  };
  const best = players.map(() => 0), doubles = players.map(() => 0), thirty = players.map(() => 0);
  for (let i = 0; i < n; i++) {
    let top = 0; for (let k = 1; k < players.length; k++) if (lines[k][0][i] > lines[top][0][i]) top = k;
    best[top]++;
    lines.forEach((l, k) => { if ((l[0][i] >= 10) + (l[1][i] >= 10) + (l[2][i] >= 10) >= 2) doubles[k]++; if (l[0][i] >= 30) thirty[k]++; });
  }
  const ranking = (list, title, note) => { const rows = players.map((p, k) => [p, list[k] / n]).sort((a, b) => b[1] - a[1]).slice(0, 5).filter(r => r[1] >= .01), max = rows[0]?.[1] || 1;
    return `<section class="panel"><h2>${title}</h2><p class="small soft">${note}</p><div class="leads">${rows.map(([p, v]) => `<div class="lead-row"${tip(p.name, [['Chance', pct(v)], ['Parties', Math.round(v * n)], ['Points prévus', num(p[model(p)][0])], ['Rebonds prévus', num(p[model(p)][1])], ['Passes prévues', num(p[model(p)][2])]])}><b>${esc(p.name)} <span class="soft small">${esc(p.team)}</span></b><span class="num">${pct(v)}</span>${meter(v, null, max, color(p.team))}</div>`).join('') || '<p class="soft small">Très improbable ce soir.</p>'}</div></section>`; };
  const one = state.replayed % n, stars = players.map((p, k) => [p, lines[k][0][one], lines[k][1][one], lines[k][2][one]]).sort((a, b) => b[1] - a[1]).slice(0, 3);
  return `<section class="panel"><h2>Le match joué ${n.toLocaleString('fr-CH')} fois</h2><p class="small soft">Chaque partie suit les prévisions de Jupiter${state.luna ? ', absences comprises' : ', sans les absences'}. Les blessures en cours de match ne sont pas simulées.</p>
      <div class="played num"><span>${tile(game.away)} ${away[one]}</span><button class="solid" type="button" data-again="1">Jouer un autre match</button><span>${home[one]} ${tile(game.home)}</span></div>
      <p class="small soft" style="margin-top:10px">Dans cette partie : ${stars.map(s => `${esc(s[0].name)} ${s[1]} points, ${s[2]} rebonds, ${s[3]} passes`).join(' ; ')}.</p></section>
    <div class="two" style="margin-top:var(--gap)"><section class="panel"><h2>Total de points</h2><p class="small soft">En doré : les parties au-dessus de la ligne.</p>${bars(i => home[i] + away[i], 5, v => v > line, (a, b) => `${a} à ${b}`, 'Répartition du total')}
      <div class="tools" style="margin:14px 0 0"><div class="step" style="width:140px" role="group" aria-label="Ligne du total"><button type="button" data-line="${lineKey}" data-to="${line - 1}" aria-label="Baisser la ligne">−</button><output class="num">${num(line)}</output><button type="button" data-line="${lineKey}" data-to="${line + 1}" aria-label="Monter la ligne">+</button></div><span>Plus de ${num(line)} : <b>${pct(count(i => home[i] + away[i] > line))}</b></span></div></section>
    <section class="panel"><h2>Écart final</h2><p class="small soft">En doré : ${esc(team(game.home))} gagne. Sinon, ${esc(team(game.away))}.</p>${bars(i => home[i] - away[i], 3, v => v > 0, (a, b) => { const x = (a + b) / 2; return Math.abs(x) < 1.5 ? 'à 1 ou 2 points' : `${x > 0 ? game.home : game.away} +${Math.round(Math.abs(x))}`; }, 'Répartition de l\'écart')}
      <p class="small" style="margin-top:14px">${esc(team(game.home))} gagne <b>${pct(count(i => home[i] > away[i]))}</b> des parties. Match décidé par 5 points ou moins : <b>${pct(count(i => Math.abs(home[i] - away[i]) <= 5))}</b>.</p></section>
    ${ranking(best, 'Meilleur marqueur', 'Joueur avec le plus de points du match.')}${ranking(doubles, 'Double-double', 'Au moins 10 dans deux statistiques : points, rebonds, passes.')}</div>`;
}

/* ---------- Coach ---------- */
const COACH_STAT = {...STAT, total: ['Total du match', 'points au total'], winner: ['Vainqueur', ''], margin: ['Écart', 'points d\'écart']};
/* "The Bucks lose" reads better as "the Hawks win": always name the side that is backed. */
const turned = l => ['winner', 'margin'].includes(l.stat) && l.side === 'under' ? {...l, name: l.opponent, side: 'over', line: -l.line} : l;
function coachWhat(raw) {
  const l = turned(raw), points = Math.ceil(Math.abs(l.line));
  if (l.stat === 'winner') return 'gagnent le match';
  if (l.stat === 'margin') return l.line >= 0 ? `gagnent de ${points} points ou plus` : points <= 1 ? 'gagnent le match' : `gagnent, ou perdent de moins de ${points} points`;
  return `${l.side === 'over' ? 'plus' : 'moins'} de ${num(l.line)} ${COACH_STAT[l.stat][1]}`;
}
const coachName = raw => { const l = turned(raw); return l.group === 'total' ? l.name.split('-').map(team).join(' – ') : ['team', 'winner', 'spread'].includes(l.group) ? team(l.name) : l.name; };
const own = (l, v) => ok(v) ? l.side === 'over' ? v : 1 - v : null;
const strength = l => l.list !== 'CHOICE' ? ['À surveiller', 'light'] : l.edge >= .03 ? ['Écart fort', 'strong'] : l.edge >= .01 ? ['Écart moyen', ''] : ['Petit écart', 'light'];
function coachBar(l) {
  const at = v => (own(l, v) * 100).toFixed(1), marks = [[l.market, 'var(--ink)', ''], [l.jupiter, 'var(--ochre)', ''], [l.coach, '', 'mine']], ends = marks.map(m => Number(at(m[0])));
  return `<span class="versusbar"${tip(`${coachName(l)}, ${coachWhat(l)}`, [['Marché', pct(own(l, l.market))], ['Jupiter', pct(own(l, l.jupiter))], ...(ok(l.neptune) ? [['Neptune', pct(own(l, l.neptune))]] : []), ['Coach', pct(own(l, l.coach))], ['Prix payé, frais compris', num(l.cost * 100) + ' c'], ['Marge attendue', signed(l.edge * 100) + ' c']])}><s style="left:${Math.min(...ends)}%;width:${(Math.max(...ends) - Math.min(...ends)).toFixed(1)}%"></s>${marks.map(m => `<i class="${m[2]}" style="left:${at(m[0])}%;${m[1] ? 'background:' + m[1] : ''}"></i>`).join('')}</span>`;
}
function coachWhy(l) {
  const voices = [['Le marché', l.market, 'var(--ink)'], ['Jupiter sans LUNA', l.without_luna, 'var(--sand)'], ['Jupiter avec LUNA', l.jupiter, 'var(--ochre)'], ...(ok(l.neptune) ? [['Neptune', l.neptune, 'var(--over)']] : []), ['Coach', l.coach, 'var(--good)']];
  const luna = own(l, l.jupiter) - own(l, l.without_luna), gap = Math.round(own(l, l.jupiter) * 100) - Math.round(own(l, l.market) * 100), g = allGames().find(x => x.id === l.game_id);
  const reasons = [`Jupiter voit ${gap} points de chance de plus que le marché.`,
    Math.abs(luna) < .02 ? 'Les absences ne changent presque rien ici.' : luna > 0 ? `LUNA renforce ce choix de ${Math.round(luna * 100)} points : les absences aident.` : `LUNA est plus prudente : les absences retirent ${Math.round(-luna * 100)} points.`,
    l.list === 'CHOICE' ? `Expérience : ${Math.round(l.weight * 100)} % d'un écart de ce type s'est confirmé jusqu'ici. Coach n'en garde donc que cette part.` : 'Expérience : les écarts de ce type ne se sont pas confirmés jusqu\'ici, ou pas encore mesurés. Coach les note sans les choisir.'];
  return `<div class="why"><div><h3>Ce que dit chacun</h3><div class="voices">${voices.map(([name, v, tint]) => `<div class="voice"><span>${name}</span>${meter(own(l, v), null, 1, tint)}<b class="num">${pct(own(l, v))}</b></div>`).join('')}</div></div>
    <div><h3>Pourquoi</h3>${reasons.map(r => `<p>${r}</p>`).join('')}<p class="small soft">Prix relevé ${zurich(l.recorded_at, {weekday: 'long', hour: '2-digit', minute: '2-digit'})} : ${num(l.cost * 100)} centimes, frais compris. Au-dessus de ${num(own(l, l.coach) * 100)} centimes, l'écart disparaît.</p>${g ? `<p><a href="#/match/${esc(l.game_id)}" data-goto="${STAT[l.stat] ? l.group === 'team' ? 'teams' : l.stat : 'simulation'}">Ouvrir le match</a></p>` : ''}</div></div>`;
}
function coachLine(l, rank) {
  const key = 'coach|' + [l.list, l.game_id, l.subject_id, l.stat].join('|'), open = state.open.has(key), g = allGames().find(x => x.id === l.game_id), [word, kind] = strength(l);
  const result = {WON: mark(true, 'Gagné'), LOST: mark(false, 'Perdu'), VOID: '<span class="tag light">Annulé, n\'a pas joué</span>'}[l.result];
  return `<article class="cast"><button type="button" class="pickline" data-open="${esc(key)}" aria-expanded="${open}"><span class="rank num">${rank}</span><span><b>${esc(coachName(l))}</b>${esc(coachWhat(l))}<br><span class="small soft">${fixture(l, g)}${g ? ', ' + hour(g.tipoff) : ''} </span> ${result || `<span class="tag ${kind}">${word}</span>`}${l.result && l.actual !== null && l.stat !== 'winner' ? ` <span class="small soft">réel ${l.actual}</span>` : ''}</span>
    ${coachBar(l)}<span class="edge num ${l.list === 'CHOICE' ? '' : 'flat'}"><b>${signed((l.list === 'CHOICE' ? l.edge : own(l, l.jupiter) - l.cost) * 100)} c</b><span class="small soft">${l.list === 'CHOICE' ? 'marge' : 'écart brut'}</span></span><span class="go" aria-hidden="true">›</span></button>${open ? coachWhy(l) : ''}</article>`;
}
const comingLines = list => (state.coach?.lines || []).filter(l => l.list === list && !l.result && Date.parse(l.tipoff) > Date.now()).sort((a, b) => list === 'CHOICE' ? b.edge - a.edge : own(b, b.jupiter) - b.cost - own(a, a.jupiter) + a.cost);
function coachPanel(games) {
  const rows = comingLines('CHOICE').filter(l => games.some(g => g.id === l.game_id)).slice(0, 4);
  if (!rows.length) return '';
  return `<section class="panel night"><h2>Les choix de Coach</h2><div style="margin-top:8px">${rows.map(l => `<div class="move"${tip(`${coachName(l)}, ${coachWhat(l)}`, [['Marché', pct(own(l, l.market))], ['Jupiter', pct(own(l, l.jupiter))], ['Coach', pct(own(l, l.coach))]])}><span><b>${esc(coachName(l))}</b><br><span class="soft small">${esc(coachWhat(l))}</span></span><b class="num">${signed(l.edge * 100)} c</b></div>`).join('')}</div><p class="small" style="margin-top:12px"><a href="#/coach">Voir tous ses choix</a></p></section>`;
}
const RUBRICS = {total: ['Total du match', g => g === 'total'], team: ['Stats d\'équipe', g => g === 'team'], props: ['Stats des joueurs', g => g === 'props' || g === 'defense'], winner: ['Vainqueur', g => g === 'winner'], spread: ['Écart', g => g === 'spread']};
const rubricOf = l => Object.keys(RUBRICS).find(k => RUBRICS[k][1](l.group));
/* Prices move: say how old they are, and warn past one hour. */
function priceAge(at) {
  const minutes = Math.max(0, Math.round((Date.now() - Date.parse(at)) / 6e4)), said = minutes < 60 ? `${minutes} min` : `${Math.floor(minutes / 60)} h ${String(minutes % 60).padStart(2, '0')}`;
  return minutes > 60 ? `<p class="warn" style="margin-top:18px"><b>Prix relevés il y a ${said}</b> : ils ont pu bouger. Vérifie le prix réel avant de te fier à une marge.</p>` : `<p class="small soft" style="margin:12px 2px 0">Prix relevés il y a ${said}.</p>`;
}
/* Always away – home, like everywhere else on the site. */
const fixture = (l, g) => g ? `${esc(g.away)} – ${esc(g.home)}` : `${esc(l.team)} – ${esc(l.opponent)}`;
const count0 = lines => lines.filter(l => rubricOf(l) === 'team').length;
const leadOf = l => l.lead === 'neptune' ? ['Neptune', l.neptune] : ['Jupiter', l.jupiter];
function boardLine(l, rank) {
  const key = 'board|' + [l.game_id, l.subject_id, l.stat].join('|'), open = state.open.has(key), g = allGames().find(x => x.id === l.game_id), [who, chance] = leadOf(l);
  const marks = [[own(l, l.market), 'var(--ink)'], [own(l, chance), who === 'Neptune' ? 'var(--over)' : 'var(--ochre)']], at = v => (v * 100).toFixed(1), ends = marks.map(m => Number(at(m[0])));
  return `<article class="cast"><button type="button" class="pickline" data-open="${esc(key)}" aria-expanded="${open}"><span class="rank num">${rank}</span><span><b>${esc(coachName(l))}</b>${esc(coachWhat(l))}<br><span class="small soft">${RUBRICS[rubricOf(l)][0]}, ${l.group === 'total' ? '' : `${fixture(l, g)}, `}${g ? hour(g.tipoff) : ''}</span></span>
    <span class="two-say"><span class="versusbar"><s style="left:${Math.min(...ends)}%;width:${Math.abs(ends[0] - ends[1]).toFixed(1)}%"></s>${marks.map(m => `<i style="left:${at(m[0])}%;background:${m[1]}"></i>`).join('')}</span><small><span>Marché <b>${pct(marks[0][0])}</b></span><span>${who} <b>${pct(marks[1][0])}</b></span></small></span>
    <span class="edge num ${l.backed ? '' : 'flat'}"><b>${signed(l.margin * 100)} c</b><span class="small soft">${l.backed ? 'marge' : 'à confirmer'}</span></span><span class="go" aria-hidden="true">›</span></button>${open ? boardWhy(l) : ''}</article>`;
}
function boardWhy(l) {
  const [who] = leadOf(l), g = allGames().find(x => x.id === l.game_id), luna = own(l, l.jupiter) - own(l, l.without_luna);
  const voices = [['Le marché', l.market, 'var(--ink)'], ...(ok(l.neptune) ? [['Neptune', l.neptune, 'var(--over)']] : []), ['Jupiter', l.jupiter, 'var(--ochre)']];
  const agree = ok(l.neptune) && (own(l, l.neptune) > own(l, l.market)) === (own(l, l.jupiter) > own(l, l.market));
  return `<div class="why"><div><h3>Chance selon chacun</h3><div class="voices">${voices.map(([name, v, tint]) => `<div class="voice"><span>${name}</span>${meter(own(l, v), null, 1, tint)}<b class="num">${pct(own(l, v))}</b></div>`).join('')}</div></div>
    <div><h3>En clair</h3><p>${who} y croit plus que le marché. Prix à payer : ${num(l.cost * 100)} centimes, frais compris.</p>${ok(l.neptune) ? `<p>${agree ? 'Neptune et Jupiter penchent du même côté.' : 'Neptune et Jupiter ne sont pas d\'accord : prudence.'}</p>` : ''}${l.group !== 'total' && Math.abs(luna) >= .02 ? `<p>Les absences ${luna > 0 ? 'renforcent' : 'affaiblissent'} ce pronostic de ${Math.round(Math.abs(luna) * 100)} points de chance.</p>` : ''}
    <p>${l.backed ? `<b>Soutenu par l'expérience</b> : ${Math.round(l.weight * 100)} % d'un écart de ce type s'est confirmé. La marge en tient compte.` : '<b>À confirmer</b> : les écarts de ce type ne se sont pas encore confirmés. La marge est celle du moteur, sans correction.'}</p>${g ? `<p><a href="#/match/${esc(l.game_id)}" data-goto="${STAT[l.stat] ? l.group === 'team' ? 'teams' : l.stat : 'summary'}">Ouvrir le match</a></p>` : ''}</div></div>`;
}
/* Team statistics have few prices, and late: the forecasts are shown meanwhile. */
function teamPreview(games) {
  const stats = ['points', 'rebounds', 'assists', 'three_pointers_made'], cell = (t, stat) => { const v = meanOf(teamMean(t), stat), usual = meanOf(t.average, stat); return `<td>${num(v, 1)} <small class="side-${v > usual ? 'over' : 'under'}">${signed(v - usual)}</small></td>`; };
  return `<section class="panel" style="margin-top:14px"><h2>Ce que Jupiter prévoit pour les équipes</h2><p class="small soft">À côté, l'écart avec la moyenne de saison. Coach les comparera au marché dès que des prix ouvrent.</p><div class="scroll" style="margin-top:8px"><table class="faceoff teamstats"><thead><tr><th></th>${stats.map(k => `<th>${STAT[k][0]}</th>`).join('')}</tr></thead><tbody>${games.flatMap(([id, g]) => [g.away, g.home].map(c => `<tr><td><a href="#/match/${esc(id)}" data-goto="teams">${esc(team(c))}</a> <span class="soft small">${c === g.home ? 'reçoit ' + esc(g.away) : 'chez ' + esc(g.home)}, ${hour(g.tipoff)}</span></td>${stats.map(k => cell(g.teams[c], k)).join('')}</tr>`)).join('')}</tbody></table></div></section>`;
}
/* The intuitions of Coach: five ways to share one sum, computed and recorded by jupiter/intuition.py. */
const MOODS = {
  calm: ['La tranquille', 'Celle qui perd le moins un mauvais soir.', '#2c5aa0'],
  steady: ['La régulière', 'Celle qui finit gagnante le plus souvent, sans gros risque de tout perdre.', '#1f7a55'],
  balanced: ['L\'équilibrée', 'Le meilleur compromis entre gain et risque, avec le moins de paris possible.', '#d9a14a'],
  attack: ['L\'offensive', 'Celle qui vise un gros gain moyen, sans gros risque de tout perdre.', '#a8512f'],
  bold: ['L\'audacieuse', 'Celle qui rapporte le plus un bon soir, et peut tout perdre.', '#7a4a9c']};
const share = v => `${signed(v, Math.abs(v) < 10 ? 1 : 0)}\u00a0%`, tiny = v => v < .005 ? '< 1\u00a0%' : pct(v).replace(' ', '\u00a0');
const nightName = day => zurich(day + 'T12:00:00Z', {weekday: 'long', day: 'numeric', month: 'long'});
function moodRow(p, most, started) {
  const win = p.share * (1 / p.cost - 1), result = {WON: mark(true, 'Gagné'), LOST: mark(false, 'Perdu'), VOID: '<span class="tag light">Annulé, part rendue</span>'}[p.result];
  return `<div class="gain stake"${tip(`${coachName(p)}, ${coachWhat(p)}`, [['Chance selon Coach', pct(p.chance)], ['Prix, frais compris', num(p.cost * 100) + ' c'], ['Part de la somme', p.share + ' %'], ['Gain si gagné', share(win)], ['Perte si perdu', '−' + p.share + ' %']])}><span><b>${esc(coachName(p))}</b><small class="soft">${esc(coachWhat(p))}, ${tiny(p.chance)} de chance</small>${result || (started ? '<span class="tag light">Match commencé</span>' : '')}</span><span class="num put"><b>${p.share} %</b><small class="soft">${share(win)} si\u00a0gagné</small></span><div class="track"><i style="width:${(p.share / most * 100).toFixed(0)}%;background:var(--good)"></i></div></div>`;
}
/* Are the prices of the whole night there? As long as some are missing, the intuitions can still change. */
function moodProgress(day, size) {
  const board = state.coach?.board, priced = new Set([...(board?.lines || []).map(l => l.game_id), ...Object.keys(board?.totals || {})]);
  const games = (state.index?.days.find(d => d.day === day)?.games || []).filter(g => g.status !== 'FINAL' && Date.parse(g.tipoff) > Date.now()), ready = games.filter(g => priced.has(g.id)).length;
  const shown = size === 1 ? 'une seule intuition s\'affiche' : `seulement ${size} intuitions s'affichent`;
  if (ready < games.length) return `<p class="warn" style="margin-top:12px"><b>Calculs pas encore terminés</b> : les prix sont ouverts pour ${ready} match${ready > 1 ? 's' : ''} sur ${games.length}. ${size < 5 ? `Pour l'instant, ${shown}. D'autres peuvent` : 'Les intuitions peuvent encore'} ${size < 5 ? 's\'ajouter' : 'changer'} quand les prix manquants ouvrent.</p>`;
  return size < 5 ? `<p class="small soft" style="margin-top:8px">Tous les prix disponibles sont comptés : ${shown}, car trop peu de paris passent le filtre de Coach.</p>` : '';
}
function coachMoods(told) {
  const begun = p => Date.parse(p.tipoff) <= Date.now(), night = told?.live?.find(n => n.moods.some(m => m.picks.some(p => !begun(p))));
  const head = '<h2>Les intuitions du Coach</h2>';
  if (!night) return `<section class="panel" style="margin-top:14px">${head}<p class="soft">Aucun pronostic soutenu par l'expérience pour l'instant. Les intuitions reviennent dès que les prix des prochains matchs ouvrent.</p></section>`;
  const list = night.moods, now = list.find(m => m.mood === state.mood) || list.find(m => m.mood === 'balanced'), [name, goal] = MOODS[now.mood], most = Math.max(...now.picks.map(p => p.share)), late = list.some(m => m.picks.some(begun));
  const best = {mean: Math.max(...list.map(m => m.mean)), ahead: Math.max(...list.map(m => m.ahead)), good: Math.max(...list.map(m => m.good)), bad: Math.max(...list.map(m => m.bad)), nothing: Math.min(...list.map(m => m.nothing))};
  const cell = (m, key, text) => `<td class="${list.length > 1 && m[key] === best[key] ? 'winner' : ''}">${text}</td>`, size = now.picks.length;
  return `<section class="panel" style="margin-top:14px">${head}<p class="soft">${list.length === 1 ? 'Une seule façon de miser pour l\'instant.' : `${list.length === 5 ? 'Cinq' : list.length} façons de miser, de la plus calme à la plus osée. Choisis selon ton humeur.`} Soirée du ${nightName(night.day)}.</p>
    ${moodProgress(night.day, list.length)}
    <div class="moods" role="group" aria-label="Intuition">${list.map(m => `<button type="button" data-pick="mood:${m.mood}" aria-pressed="${m === now}" style="--tint:${MOODS[m.mood][2]}"><b>${MOODS[m.mood][0]}</b><small>${plural(m.picks.length, 'pari')}</small></button>`).join('')}</div>
    <h3 style="margin-top:18px">${name} : ${plural(size, 'pari')}</h3><p class="soft">${goal}${now.curve && now.of > size ? ` Avec ces ${size} paris, on a déjà ${Math.floor(now.curve[Math.min(size, now.curve.length) - 1] * 100)} % du meilleur équilibre possible : en ajouter n'apporterait presque rien.` : ''}</p>
    ${late ? '<p class="small soft" style="margin-top:8px">Des matchs ont commencé : les intuitions se refont avec les matchs restants à la prochaine mise à jour.</p>' : ''}
    <div class="gains">${now.picks.map(p => moodRow(p, most, begun(p))).join('')}</div>
    <h3 style="margin-top:22px">${list.length > 1 ? 'Laquelle choisir ?' : 'Ce qu\'elle peut donner'}</h3><p class="small soft">${list.length > 1 ? 'En vert, la meilleure de chaque colonne. ' : ''}Tout est en pourcentage de la somme jouée.</p><div class="scroll" style="margin-top:8px"><table class="faceoff ways moodtable"><thead><tr><th></th><th>Gain moyen</th><th>Finit gagnante</th><th>Bon soir (1 sur 10)</th><th>Mauvais soir (1 sur 10)</th><th>Tout perdre</th></tr></thead><tbody>${list.map(m => `<tr class="${m === now ? 'mine' : ''}"><td>${MOODS[m.mood][0]}</td>${cell(m, 'mean', share(m.mean))}${cell(m, 'ahead', tiny(m.ahead))}${cell(m, 'good', share(m.good))}${cell(m, 'bad', share(m.bad))}${cell(m, 'nothing', tiny(m.nothing))}</tr>`).join('')}</tbody></table></div>
    <p class="small soft" style="margin-top:14px">Exemple fictif : aucun pari n'est passé. Ces chiffres supposent que les chances de Coach sont justes, ce qui n'est pas encore prouvé, et que les paris ne dépendent pas les uns des autres. Chaque soirée est enregistrée avant son premier match, puis jugée : <a href="#/lab">voir le suivi dans le Statistic Lab</a>.</p></section>`;
}
/* The ultimate intuition, on trial: jupiter/ultimate.py keeps the picks that came back all day. */
function coachUltimate(told) {
  if (!told) return '';
  const nights = told.live || [], shut = n => Date.parse(n.lock) <= Date.now(), when = t => zurich(t, {weekday: 'long', hour: '2-digit', minute: '2-digit'});
  const head = '<h2>L\'ultime <span class="tag light">À l\'essai</span></h2><p class="soft">Coach refait ses pronostics toutes les 5 minutes, toute la journée, et note chaque fois les plus rentables. À 19h, il fait la moyenne et propose les 5 meilleurs, à parts égales. Ensuite, il continue en direct avec les matchs qui restent.</p>';
  const evening = night => {
    const on = night.evening; if (!on) return '';
    const id = p => [p.game_id, p.subject_id, p.stat, p.side].join(), old = new Set(night.picks.map(id)), now = new Set(on.picks.map(id)), to = p => Date.parse(p.tipoff) > Date.now();
    const picks = on.picks.filter(to), most = Math.max(...picks.map(p => p.share)), fresh = picks.filter(p => !old.has(id(p))), gone = night.picks.filter(p => to(p) && !now.has(id(p))), names = list => list.map(p => `${esc(coachName(p))} (${esc(coachWhat(p))})`).join(', ');
    return `<h3 style="margin-top:22px">En direct${on.last_pass ? `, dernier calcul à ${hour(on.last_pass)}` : ''}</h3><p class="small soft">Seulement les matchs pas encore commencés, avec les dernières absences et les derniers prix. Cette liste change pendant la soirée : elle est indicative, seule celle du dessus est jugée.</p>
      ${picks.length ? `<div class="gains">${picks.map(p => moodRow(p, most, false)).join('')}</div>` : '<p class="small soft" style="margin-top:8px">Plus aucun pari rentable pour l\'instant.</p>'}
      ${fresh.length ? `<p class="small" style="margin-top:10px"><b>Nouveau :</b> ${names(fresh)}.</p>` : ''}${gone.length ? `<p class="small" style="margin-top:10px"><b>Plus retenu :</b> ${names(gone)}.</p>` : ''}`;
  };
  const block = night => {
    const closed = shut(night), seen = `${plural(night.slots, 'calcul')}${night.last_pass ? `, dernier à ${hour(night.last_pass)}` : ''}`, title = `<h3 style="margin-top:16px">Soirée du ${nightName(night.day)}</h3>`;
    if (!night.picks.length) return `${title}<p class="small soft">${closed ? (night.slots ? `Pas d'ultime : aucun pronostic n'est revenu assez souvent (${seen}).` : 'Pas d\'ultime : cette soirée n\'a pas été observée.') : night.slots ? `Rien d'assez régulier pour l'instant (${seen}). Il faut au moins 2 heures d'observation. Blocage ${when(night.lock)}.` : `L'observation commence dès que les prix ouvrent. Blocage ${when(night.lock)}.`}</p>${evening(night)}`;
    const most = Math.max(...night.picks.map(p => p.share));
    return `${title}<p class="small soft"><b>${closed ? 'Bloquée' : 'Provisoire'}</b>, ${seen}. ${closed ? 'Elle ne bouge plus et sera jugée telle quelle.' : `Elle se bloque ${when(night.lock)}${Date.parse(night.first) - Date.parse(night.lock) <= 36e5 ? ', une heure avant le premier match' : ''}.`}</p>
      <div class="gains">${night.picks.map(p => moodRow(p, most, Date.parse(p.tipoff) <= Date.now())).join('')}</div>
      ${night.picks.length < 5 ? `<p class="small soft" style="margin-top:12px">${closed ? 'Moins de 5 paris' : 'Moins de 5 paris pour l\'instant'} : les autres ne sont pas rentables au prix actuel, ou ne reviennent pas assez souvent.</p>` : ''}
      <div class="scroll" style="margin-top:12px"><table class="faceoff"><thead><tr><th></th><th>Du jour</th><th>Actuel</th><th>Vu</th></tr></thead><tbody>${night.picks.map(p => `<tr><td>${esc(coachName(p))}</td><td>${ok(p.average) ? share(p.average * 100) : '–'}</td><td>${share((p.chance / p.cost - 1) * 100)}</td><td>${Math.round(p.seen / p.slots * 100)} %</td></tr>`).join('')}</tbody></table></div>
      <p class="small soft" style="margin-top:10px">Gain moyen par franc misé, sur la journée et au dernier prix. « Vu » : dans combien de calculs le pari était retenu. Un calcul où il n'était pas compte pour zéro. Un bon gain moyen peut venir d'un pari peu probable mais bien payé : il perd alors plus souvent qu'il ne gagne.</p>${evening(night)}`;
  };
  return `<section class="panel" style="margin-top:var(--gap)">${head}${nights.length ? nights.map(block).join('') : '<p class="small soft" style="margin-top:8px">Elle se prépare dès que la prochaine soirée est connue.</p>'}
    <p class="small soft" style="margin-top:12px">Ce gain suppose que les chances de Coach sont justes, ce qui n'est pas encore prouvé. Exemple fictif, pas un conseil de pari.</p></section>`;
}
/* The ultimate against the five others, on the nights they were all judged. */
function ultimateLab(told, mine) {
  if (!mine || !told?.nights) return '';
  const gain = new Map(mine.nights.map(n => [n.day, n.moods.ultimate?.gain]).filter(([, g]) => g !== null && g !== undefined));
  const nights = told.nights.filter(n => gain.has(n.day) && Object.keys(MOODS).every(k => typeof n.moods[k]?.gain === 'number')), size = nights.length;
  const line = (name, tint, gains) => ({name, tint, total: gains.reduce((a, b) => a + b, 0), won: gains.filter(g => g > 0).length});
  const rows = size ? [line('L\'ultime', '#182033', nights.map(n => gain.get(n.day))), ...Object.keys(MOODS).map(k => line(MOODS[k][0], MOODS[k][2], nights.map(n => n.moods[k].gain)))] : [];
  return `<section class="panel" style="margin-top:var(--gap)"><h2>L'ultime face aux cinq autres <span class="tag light">À l'essai</span></h2><p class="small soft">${size ? `${plural(size, 'soirée comparée', 'soirées comparées')}, les mêmes pour toutes. Premier verdict à 50 : avant, c'est surtout du hasard.` : 'Aucune soirée comparée pour l\'instant. Premier verdict à 50 soirées jugées.'}</p>${size ? `<div class="scroll" style="margin-top:12px"><table class="faceoff ways moodtable"><thead><tr><th></th><th>Total</th><th>Par soir</th><th>Soirs gagnants</th></tr></thead><tbody>${rows.map(r => `<tr><td><i style="background:${r.tint}"></i>${r.name}</td><td>${share(r.total)}</td><td>${share(r.total / size)}</td><td>${r.won} / ${size}</td></tr>`).join('')}</tbody></table></div>` : ''}</section>`;
}
/* Statistic Lab: what each intuition really gave, the same sum played every night. */
function moodLab(told) {
  const nights = told?.nights || [], score = told?.score || {}, keys = Object.keys(MOODS).filter(k => score[k]), last = [...nights].reverse().find(n => Object.values(n.moods).some(m => m.picks)), size = Math.max(0, ...keys.map(k => score[k].nights));
  const intro = '<h2 style="margin:30px 2px 12px">Les intuitions du Coach</h2>';
  if (!nights.length) return `${intro}<section class="panel"><p class="soft">Le suivi commence avec la prochaine soirée : les cinq intuitions sont enregistrées avant le premier match, puis jugées.</p></section>`;
  const table = keys.length ? `<div class="scroll" style="margin-top:12px"><table class="faceoff ways moodtable"><thead><tr><th></th><th>Total</th><th>Par soir</th><th>Annoncé par soir</th><th>Soirs gagnants</th><th>Pire soir</th></tr></thead><tbody>${keys.map(k => { const s = score[k]; return `<tr><td><i style="background:${MOODS[k][2]}"></i>${MOODS[k][0]}</td><td>${share(s.total)}</td><td>${share(s.mean)}</td><td>${share(s.told_mean)}</td><td>${s.ahead} / ${s.nights}</td><td>${share(s.worst)}</td></tr>`; }).join('')}</tbody></table></div>` : '';
  const key = last?.moods[state.mood] ? state.mood : Object.keys(last?.moods || {})[0], shown = key && last.moods[key];
  return `${intro}<section class="panel"><h2>Ce qu'elles ont vraiment donné</h2><p class="small soft">En jouant la même somme chaque soir, en pourcentage de cette somme. ${size ? `${plural(size, 'soirée jugée', 'soirées jugées')}, premier verdict à 50 : avant, c'est surtout du hasard.` : 'Aucune soirée jugée pour l\'instant : la première attend la fin de ses matchs.'}</p>${size > 1 ? moodCurve(nights, keys) : ''}${table}</section>
    ${shown?.picks ? `<section class="panel" style="margin-top:var(--gap)"><h2>Soirée du ${nightName(last.day)}</h2><p class="small soft">Enregistrée le ${zurich(last.recorded_at, {day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit'})}, avant le premier match. Jamais modifiée ensuite.</p><div style="margin-top:12px">${pick('mood', Object.entries(last.moods).map(([k, m]) => [k, MOODS[k][0], m.gain === null ? 'en attente' : share(m.gain)]), 'Intuition')}</div><div class="gains">${shown.picks.map(p => moodRow(p, Math.max(...shown.picks.map(x => x.share)), !p.result && Date.parse(p.tipoff) <= Date.now())).join('')}</div></section>` : ''}`;
}
function moodCurve(nights, keys) {
  const lines = keys.map(k => { let sum = 0; return [k, nights.map((n, i) => n.moods[k] && n.moods[k].gain !== null ? [i, sum += n.moods[k].gain, n.day] : null).filter(Boolean)]; });
  const all = [0, ...lines.flatMap(([, l]) => l.map(p => p[1]))], top = Math.max(...all) + 5, low = Math.min(...all) - 5, px = i => 64 + i / Math.max(1, nights.length - 1) * 518, py = v => 200 - (v - low) / (top - low) * 180, date = d => zurich(d + 'T12:00:00Z', {day: 'numeric', month: 'short'});
  return `<svg class="plot" viewBox="0 0 600 232" style="max-width:680px" role="img" aria-label="Gain total de chaque intuition, soirée après soirée">${[low, 0, top].map(v => `<path d="M64 ${py(v)}H582" stroke="${v ? '#dfe5ee' : '#8590a5'}"/>`).join('')}<text x="58" y="${py(0) + 4}" text-anchor="end">0</text><text x="58" y="${py(top) + 4}" text-anchor="end">${signed(top, 0)} %</text><text x="58" y="${py(low) + 4}" text-anchor="end">${signed(low, 0)} %</text>
    ${lines.map(([k, l]) => `<path d="${l.map((p, i) => `${i ? 'L' : 'M'}${px(p[0]).toFixed(1)} ${py(p[1]).toFixed(1)}`).join('')}" fill="none" stroke="${MOODS[k][2]}" stroke-width="2.5" stroke-linejoin="round"/>${l.map(p => `<circle cx="${px(p[0]).toFixed(1)}" cy="${py(p[1]).toFixed(1)}" r="4" fill="${MOODS[k][2]}"${tip(MOODS[k][0], [['Soirée', date(p[2])], ['Total', share(p[1])]])}/>`).join('')}`).join('')}
    <text x="64" y="226">${date(nights[0].day)}</text><text x="582" y="226" text-anchor="end">${date(nights[nights.length - 1].day)}</text></svg>`;
}
/* What VENUS says on the totals, and what JUPITER could take from it. Read only: nothing enters JUPITER's forecasts. */
function venusPanel() {
  const {coach: c, bridge: b} = state.venus || {}, soon = x => Date.parse(x.tipoff) > Date.now(), lines = (c?.board?.lines || []).filter(l => l.backed && soon(l)).slice(0, 5), coming = (b?.coming || []).filter(soon), sum = p => p[0] + p[1], apart = [...coming].sort((x, y) => Math.abs(sum(y.venus) - sum(y.jupiter)) - Math.abs(sum(x.venus) - sum(x.jupiter))).slice(0, 4);
  if (!lines.length && !coming.length) return '';
  return `<section class="panel" style="margin-top:var(--gap)"><div class="headline"><h2>Ce que voit Vénus</h2><a class="small" href="../../VENUS/site/#/coach">Ouvrir Vénus</a></div><p class="small soft">Vénus ne fait que les totaux. Rejouée sur 1432 matchs, elle s'y trompe moins que Jupiter.</p>
    ${lines.length ? `<h3 style="margin-top:14px">Ses choix</h3>${lines.map(l => `<div class="move"><span><b>${esc(coachName(l))}</b><br><span class="soft small">${esc(coachWhat(l))}</span></span><b class="num side-good">${signed(l.edge * 100)} c</b></div>`).join('')}` : ''}
    ${apart.length ? `<h3 style="margin-top:18px">Où elle n'est pas d'accord avec Jupiter</h3><table class="faceoff"><thead><tr><th>Total</th><th>Jupiter</th><th>Vénus</th></tr></thead><tbody>${apart.map(g => `<tr><td><a href="#/match/${esc(g.id)}">${esc(g.away)} – ${esc(g.home)}</a></td><td>${num(sum(g.jupiter))}</td><td class="best">${num(sum(g.venus))}</td></tr>`).join('')}</tbody></table>` : ''}
    <p class="small soft" style="margin-top:12px">Le Pont, à l'essai, rapproche les points d'équipe de Jupiter de ceux de Vénus : ${b?.games || 0} matchs jugés sur 200. Rien ne change ici avant le verdict.</p></section>`;
}
async function pageCoach() {
  const c = state.coach;
  if (!c?.board) return '<h1>Coach</h1><p class="lead">Coach donne ses premiers choix à la prochaine mise à jour des données.</p>';
  const soon = l => Date.parse(l.tipoff) > Date.now(), all = c.board.lines.filter(soon), top = c.board.top.map(i => c.board.lines[i]).filter(l => l && soon(l));
  const nights = state.index.days.filter(d => d.day >= state.index.today).flatMap(d => d.games).filter(g => g.status !== 'FINAL' && soon(g)), priced = new Set(all.map(l => l.game_id)), waiting = nights.filter(g => !priced.has(g.id));
  if (state.rubric !== 'top' && !RUBRICS[state.rubric]) state.rubric = 'top';
  if (state.coachGame && !priced.has(state.coachGame)) state.coachGame = '';
  const preview = state.rubric === 'team' && !count0(all) ? (await upcoming()).filter(([id, g]) => soon(g) && (!state.coachGame || id === state.coachGame)) : [], count = k => all.filter(l => rubricOf(l) === k).length, pool = state.rubric === 'top' && !state.coachGame ? top : all.filter(l => (state.rubric === 'top' || rubricOf(l) === state.rubric) && (!state.coachGame || l.game_id === state.coachGame)).slice(0, 15);
  const good = pool.filter(l => l.backed), rest = pool.filter(l => !l.backed && l.likely), long = pool.filter(l => !l.backed && !l.likely), first = top[0], s = c.score.choices, past = c.lines.filter(l => l.list === 'CHOICE' && l.result).sort((a, b) => a.tipoff < b.tipoff ? 1 : -1);
  const block = (title, note, list, from) => list.length ? `<div class="dayhead"><h2>${title}</h2><span class="small soft">${note}</span></div><section class="panel list">${list.map((l, i) => boardLine(l, from + i + 1)).join('')}</section>` : '';
  return `<h1>Coach</h1><p class="lead">Ses intuitions du moment, puis tous les pronostics à venir.</p>
    ${c.paused ? `<p class="warn" style="margin-top:18px"><b>Coach fait une pause</b> : ${esc(c.paused)}. Il reprend dès qu'elles sont à jour.</p>` : ''}
    ${priceAge(c.board.generated_at)}
    ${c.paused ? '' : coachMoods(c.intuitions) + coachUltimate(state.ultimate)}
    <section class="panel brief" style="margin-top:20px" aria-label="En bref"><h2>En bref</h2><div class="says four">
      <div class="say"><span>Pronostics proposés</span><b class="num">${top.length}</b><small>sur ${plural(priced.size, 'match')}</small></div>
      <div class="say"><span>Soutenus par l'expérience</span><b class="num">${top.filter(l => l.backed).length}</b><small>les autres sont à confirmer</small></div>
      <div class="say"><span>Matchs sans prix</span><b class="num">${waiting.length}</b><small>${waiting.length ? 'ils ouvrent avant chaque match' : 'tous les prix sont là'}</small></div>
      <div class="say"><span>Son bilan</span><b class="num">${s ? `${s.won} / ${s.settled}` : '–'}</b><small>${s ? 'choix gagnés, trop peu pour juger' : 'aucun choix jugé'}</small></div></div>
      <p>${first ? `En tête : <b>${esc(coachName(first))}</b>, ${esc(coachWhat(first))}. ${first.backed ? `Marge de ${num(first.margin * 100)} centimes par part, frais compris.` : 'Marge à confirmer.'}` : 'Aucun écart intéressant pour l\'instant. Les prix se resserrent dans les heures avant les matchs.'}</p></section>
    <div style="margin:20px 0 10px">${pick('rubric', [['top', 'Top 15', top.length], ...Object.entries(RUBRICS).map(([k, v]) => [k, v[0], String(count(k))])], 'Rubrique')}</div>
    ${pick('coachGame', [['', 'Tous les matchs'], ...nights.filter(g => priced.has(g.id)).map(g => [g.id, `${g.away} – ${g.home}`, hour(g.tipoff)])], 'Match')}
    ${block('Soutenus par l\'expérience', 'Ce type d\'écart s\'est déjà confirmé', good, 0)}${block('À confirmer', 'Le moteur voit un écart, l\'expérience ne le prouve pas encore', rest, good.length)}${block('Peu probables, mais bien payés', 'Ils perdent plus souvent qu\'ils ne gagnent', long, good.length + rest.length)}
    ${pool.length ? '<p class="small soft" style="margin:10px 2px 0">Marge : ce que rapporterait en moyenne une part de 1 dollar si la chance indiquée est juste. Clique sur une ligne pour voir le détail.</p>' : preview.length ? `<p class="soft" style="margin:22px 2px 0">Le marché n'a encore ouvert aucun prix sur les stats d'équipe.</p>${teamPreview(preview)}` : '<p class="empty">Rien dans cette rubrique pour l\'instant.</p>'}
    ${waiting.length ? `<section class="panel" style="margin-top:var(--gap)"><h2>En attente de prix</h2><p class="small soft">Les prévisions sont prêtes. Coach les comparera au marché dès que les prix ouvrent.</p><div class="scroll" style="margin-top:8px"><table class="faceoff"><thead><tr><th></th><th>Total Neptune</th><th>Total Jupiter</th></tr></thead><tbody>${waiting.map(g => `<tr><td><a href="#/match/${esc(g.id)}">${esc(g.away)} – ${esc(g.home)}</a> <span class="soft small">${hour(g.tipoff)}</span></td><td>${ok(g.neptune?.total) ? num(g.neptune.total) : '–'}</td><td>${g.game ? num(g.game.total) : '–'}</td></tr>`).join('')}</tbody></table></div></section>` : ''}
    <details class="panel"><summary>Le bilan de Coach et ses derniers choix</summary>${s ? `<div class="tally"><div><b class="num">${s.won} / ${s.settled}</b>choix gagnés</div><div><b class="num side-${s.mean_gain >= 0 ? 'good' : 'under'}">${signed(s.mean_gain * 100)} c</b>par part, frais compris</div><div><b class="num">${s.settled} / 300</b>avant le premier verdict</div></div><p class="small soft" style="margin-top:12px">Vrai gain probable, à 95 % : ${signed(s.gain_95[0] * 100)} à ${signed(s.gain_95[1] * 100)} c. Seuls les choix soutenus par l'expérience comptent dans ce bilan. Suivi sur le papier : aucun pari n'est passé, aucune mise n'est conseillée.</p>` : ''}<div class="list" style="margin-top:12px">${past.slice(0, 20).map((l, i) => coachLine(l, i + 1)).join('')}</div></details>
    ${venusPanel()}
    ${coachLearned(c)}`;
}
function coachLearned(c) {
  const kinds = {'props.over': 'Joueurs, plus de', 'props.under': 'Joueurs, moins de', 'defense.over': 'Interceptions et contres, plus de', 'defense.under': 'Interceptions et contres, moins de', 'team.over': 'Stats d\'équipe', 'total.over': 'Total du match', 'winner.over': 'Vainqueur', 'spread.over': 'Écart'};
  return `<details class="panel"><summary>Ce que l'expérience lui a appris</summary><p class="small soft">Sur un écart entre le moteur et le marché, la part qui s'est confirmée.</p><div class="gains">${c.experience.filter(e => kinds[e.group + '.' + e.side]).map(e => `<div class="gain" style="grid-template-columns:minmax(0,1.3fr) 1fr 48px"><span>${kinds[e.group + '.' + e.side]}</span><div class="track"><i style="width:${Math.max(1, e.weight * 100).toFixed(0)}%;background:var(--${e.weight > .1 ? 'good' : 'faint'})"></i></div><b class="num">${pct(e.weight)}</b></div>`).join('')}</div><p class="small soft" style="margin-top:10px">Départ : 85 812 prix de la saison. Chaque match jugé corrige ces parts, et une rubrique passe dans « soutenus » quand elle le mérite.</p></details>`;
}
/* The same summary on every page about one game: Neptune, what LUNA adds, Jupiter, the market. */
function recap(game, id, final = null, now = null) {
  const n = game.neptune || {}, l = n.luna, plan = gameOf(game), mine = plan?.total, real = final, names = `${team(game.away)} – ${team(game.home)}`;
  if (!ok(n.total) && !ok(mine)) return '';
  const shown = v => Math.round(v * 10) / 10, alone = l && ok(n.total) ? shown(n.total) - shown(l.effect) : null, line = n.line ?? (final === null ? state.coach?.board?.totals?.[id] : null), both = ok(n.total) && ok(mine), off = both ? mine - n.total : 0;
  const cell = (name, value, note, tint) => `<div class="say"><span><i style="background:${tint}"></i>${name}</span><b class="num">${value}</b><small>${note}</small></div>`;
  const chain = l ? `<div class="chain">${cell('Neptune sans LUNA', num(alone), 'forme et adversaires', 'var(--over)')}<em>${l.effect < 0 ? '−' : '+'}</em>${cell('LUNA', num(Math.abs(l.effect)), 'absences et retours', 'var(--ochre)')}<em>=</em>${cell('Neptune', num(n.total), 'son total final', 'var(--over)')}</div>`
    : ok(n.total) ? `<div class="chain">${cell('Neptune', num(n.total), 'total prévu', 'var(--over)')}</div>` : '';
  const said = [];
  if (both) said.push(Math.abs(off) < 2 ? `Neptune et Jupiter sont d'accord : environ <b>${num((n.total + mine) / 2, 0)} points</b> dans le match.` : `Neptune prévoit <b>${num(n.total, 0)} points</b>, Jupiter ${num(Math.abs(off), 0)} de ${off > 0 ? 'plus' : 'moins'}. ${Math.abs(off) >= 6 ? 'Ils sont loin l\'un de l\'autre : prudence.' : ''}`);
  if (l) { const who = l.people.filter(p => Math.sign(p[2]) === Math.sign(l.effect)).slice(0, 2).map(p => esc(p[0])); said.push(Math.abs(l.effect) < .5 ? 'LUNA ne change presque rien : les absences se compensent.' : `LUNA ${l.effect > 0 ? 'ajoute' : 'retire'} ${num(Math.abs(l.effect))} point${Math.abs(l.effect) >= 2 ? 's' : ''}${who.length ? `, surtout à cause de ${who.join(' et ').replace(/\.$/, '')}` : ''}.`); }
  if (ok(line) && ok(n.total)) said.push(real !== null ? '' : Math.abs(shown(n.total) - line) < .5 ? `Le marché attend ${num(line)}, presque comme Neptune : <b>neutre</b>.` : `Le marché attend ${num(line)} : Neptune penche pour <b>${sideOf(n.total, line)}</b>.`);
  else if (real === null) said.push('Le marché n\'a pas encore ouvert de ligne sur ce total.');
  if (now !== null) said.push(`En ce moment : <b>${now} points</b> marqués.`);
  if (real !== null) said.push(`Résultat : <b>${real} points</b>.${ok(n.total) ? ` Neptune s'est trompé de ${num(Math.abs(real - n.total), 0)}` : ''}${ok(mine) ? `${ok(n.total) ? ', ' : ' '}Jupiter de ${num(Math.abs(real - mine), 0)}` : ''}.`);
  return `<section class="panel brief" aria-label="En bref"><h2>En bref${final === null && !location.hash.startsWith('#/match') ? ', ' + esc(names) : ''}</h2>${chain}
    <div class="says">${ok(mine) ? cell('Jupiter', num(mine), 'absences comprises', 'var(--sand)') : ''}${cell('Marché', ok(line) ? num(line) : '–', ok(line) ? 'ligne du total' : 'pas encore ouvert', 'var(--paper)')}${now !== null ? cell('En direct', now, 'points marqués', '#58c08f') : ''}${real !== null ? cell('Réel', real, 'total du match', '#58c08f') : ok(line) && ok(n.total) ? cell('Écart', signed(n.total - line), 'Neptune face au marché', n.total > line ? 'var(--over)' : 'var(--under)') : ''}</div>
    <p>${said.filter(Boolean).join(' ')}</p></section>`;
}
/* Who moves the total tonight, from NEPTUNE's own calculation. */
function lunaMoves(game) {
  const l = game.neptune?.luna, rows = l?.people || [], max = Math.max(...rows.map(p => Math.abs(p[2])), 1);
  if (!rows.length) return '<p class="soft" style="margin-top:12px">Aucun joueur ne déplace vraiment le total de ce match.</p>';
  const listed = name => game.players.find(p => p.name === name)?.listed;
  return `<div class="shifts">${[...rows].sort((a, b) => b[2] - a[2]).map(([name, code, by]) => `<div class="shift"><b>${esc(name)} <span class="soft small">${esc(code)}, ${{Out: 'absent', 'Day-To-Day': 'incertain'}[listed(name)] || (by !== 0 && listed(name) === '' ? 'de retour' : 'absent')}</span></b><span class="mid"><i class="${by > 0 ? 'up' : 'down'}" style="${by > 0 ? 'left' : 'right'}:50%;width:${(Math.abs(by) / max * 50).toFixed(1)}%"></i></span><span class="num side-${by > 0 ? 'over' : 'under'}">${signed(by)}</span></div>`).join('')}</div>`;
}
/* The account of one team: what is missing, who takes it back, what the rest of the squad does. It always adds up. */
function placeAccount(game, code) {
  const p = game.place?.[code], k = state.placeStat, i = k === 'minutes' ? 0 : 1, title = `<h3 class="placehead">${tile(code)}${esc(team(code))}</h3>`;
  if (!p) return `<section class="panel">${title}<p class="soft" style="margin-top:12px">Le rapport des blessés n'est pas encore disponible pour cette équipe.</p></section>`;
  const maybe = p.maybe.length ? `<p class="small soft" style="margin-top:10px">Incertain${p.maybe.length > 1 ? 's' : ''} : ${p.maybe.map(esc).join(', ')}. ${p.maybe.length > 1 ? 'Ils comptent' : 'Il compte'} pour moitié.</p>` : '';
  if (!p.out.length) return `<section class="panel">${title}<p style="margin-top:12px">Aucun joueur important absent.</p>${maybe}</section>`;
  const a = p[k], unit = k === 'minutes' ? 'min' : 'pts', real = id => { const seen = game.status === 'FINAL' && game.players.find(x => x.id === id)?.actual; return Array.isArray(seen) ? `, réel ${seen[i]}` : ''; };
  const rows = [...p.out.map(x => [x.name, `absent, ${num(x[k])} ${unit} quand il joue, ${x.games} match${x.games > 1 ? 's' : ''} sur ${p.games}`, -x.brings[i]]),
    ...[...p.takers].sort((x, y) => y.gain[i] - x.gain[i]).map(x => [x.name, x.back ? `de retour ou arrivé, ${x.games} match${x.games > 1 ? 's' : ''} sur ${p.games}, prévu ${num(x[k][1])} ${unit}${real(x.id)}` : `${num(x[k][0])} → ${num(x[k][1])} ${unit}${real(x.id)}`, x.gain[i]]), [k === 'minutes' ? 'Autres joueurs' : 'Autres joueurs et adversaire', '', a.rest]];
  const max = Math.max(...rows.map(r => Math.abs(r[2])), 1), names = p.takers.slice(0, 2).map(x => esc(x.name)).join(' et ');
  return `<section class="panel">${title}<p style="margin-top:10px">${names ? `<b>${names}</b> ${p.takers.length > 1 ? 'gagnent' : 'gagne'} le plus de minutes.` : 'Personne ne se détache : la place est partagée.'}</p>
    <div class="total"><span>${k === 'minutes' ? 'Minutes de l\'équipe' : 'Points d\'habitude'}</span><b class="num">${num(a.usual)}</b></div>
    <div class="shifts">${rows.map(([name, note, by]) => `<div class="shift"><b>${esc(name)}${note ? `<small>${esc(note)}</small>` : ''}</b><span class="mid"><i class="${by > 0 ? 'up' : 'down'}" style="${by > 0 ? 'left' : 'right'}:50%;width:${(Math.abs(by) / max * 50).toFixed(1)}%"></i></span><span class="num side-${by > 0 ? 'over' : 'under'}">${signed(by)}</span></div>`).join('')}</div>
    <div class="total end"><span>${k === 'minutes' ? 'Minutes à jouer' : 'Points prévus'}</span><b class="num">${num(a.tonight)}</b></div>${maybe}</section>`;
}
function placeSection(game) {
  if (!game.place) return '';
  return `<section class="place" aria-label="Qui manque, qui prend la place"><h2>Qui manque ? Qui prend la place ?</h2>${pick('placeStat', [['points', 'Points'], ['minutes', 'Minutes']], 'Compter en')}
    <div class="two">${[game.away, game.home].map(c => placeAccount(game, c)).join('')}</div>
    <p class="small soft" style="margin:10px 2px 0">Un absent compte pour ce qu'il apporte en moyenne à chaque match de l'équipe : un blessé de longue date pèse peu, les autres l'ont déjà remplacé.</p></section>`;
}
function lunaPanel(game) {
  if (game.recomputed) return '';
  return `<section class="panel"><h2>Ce que voit LUNA</h2>${game.luna ? `<p class="small soft">Indice d'absence du match : ${esc(game.luna.level.toLowerCase())}.</p>` : ''}${lunaAbsences(game)}
    <h3 style="margin-top:18px">Ce qui change depuis leurs derniers matchs</h3>${pick('lunaStat', LUNA_STATS, 'Statistique')}${lunaBars(game, state.lunaStat, 8)}</section>`;
}

async function upcoming() {
  const list = [];
  for (const d of state.index.days.filter(d => d.day >= state.index.today)) {
    const day = await loadDay(d.day);
    for (const [id, game] of Object.entries(day?.games || {})) if (game.status !== 'FINAL' && game.game) list.push([id, game]);
  }
  return list;
}
function lunaShift(person, stat) {
  const by = person.candidate ? meanOf(person.candidate, stat) - meanOf(person.base, stat) : 0;
  return Math.abs(by) < .05 ? '' : `<span class="side-${by > 0 ? 'over' : 'under'}">LUNA ${signed(by)}</span>`;
}
function playerRow({id, game, p, v}, max, away) {
  const names = [...state.index.stats, SUM], list = p[model(p)];
  return `<a class="prow" href="#/match/${esc(id)}" data-goto="${state.stat}"${tip(`${p.name}, ${team(p.team)}`, [['Minutes', num(p.minutes[state.luna && p.candidate ? 1 : 0], 0)], ...names.map(n => [STAT[n][0], `${num(meanOf(list, n))} (moy. ${num(meanOf(p.average, n))})`])], 'Prévision, et moyenne de saison entre parenthèses')}>
    <b>${esc(p.name)} ${away ? `<span class="soft small">${esc(game.away)}–${esc(game.home)}</span>` : ''}${p.listed ? ' ' + chip(p, false) : ''}</b><span class="num big">${num(v.mean)}</span>
    ${meter(v.mean, v.average, max, color(p.team))}<span class="small soft num">Plus de ${num(v.line)} : ${pct(v.chance)} ${lunaShift(p, state.stat)}</span></a>`;
}
function playersBrief(rows, stat, game) {
  if (!rows.length) return '';
  const top = rows[0], rise = [...rows].sort((a, b) => (b.v.mean - b.v.average) - (a.v.mean - a.v.average)), up = rise[0], down = rise[rise.length - 1];
  const shift = r => r.p.candidate ? meanOf(r.p.candidate, stat) - meanOf(r.p.base, stat) : 0, helped = [...rows].sort((a, b) => shift(b) - shift(a))[0];
  const card = (title, r, value, note) => `<div class="say"><span>${title}</span><b>${esc(r.p.name)}</b><small><b class="num">${value}</b> ${note}</small></div>`;
  return `<section class="panel brief" style="margin-top:var(--gap)" aria-label="En bref"><h2>En bref, ${esc(STAT[stat][0].toLowerCase())}</h2><div class="says four">${card('La plus haute prévision', top, num(top.v.mean), `prévus, moyenne ${num(top.v.average)}`)}${up.v.mean - up.v.average > .05 ? card('Au-dessus de sa moyenne', up, signed(up.v.mean - up.v.average), 'face à sa saison') : ''}${down.v.mean - down.v.average < -.05 ? card('En dessous de sa moyenne', down, signed(down.v.mean - down.v.average), 'face à sa saison') : ''}${shift(helped) > .05 ? card('Aidé par LUNA', helped, signed(shift(helped)), 'grâce aux absences') : ''}</div>
    <p>Neptune prévoit <b>${ok(game.neptune?.total) ? num(game.neptune.total, 0) : '–'} points</b> dans ce match, Jupiter ${num(gameOf(game).total, 0)}.</p></section>`;
}
async function pagePlayers() {
  const stat = state.stat, clean = s => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, ''), words = clean(state.search.trim());
  const games = await upcoming(), view = words ? 'all' : state.view;
  const rows = games.flatMap(([id, game]) => game.players.filter(p => p.listed !== 'Out').map(p => ({id, game, p, v: read(game, id, 'player', p, stat)}))).sort((a, b) => b.v.mean - a.v.mean);
  const max = Math.max(...rows.map(r => Math.max(r.v.mean, r.v.average)), 1), clubs = [...new Set(games.flatMap(([, g]) => [g.away, g.home]))].sort((a, b) => team(a).localeCompare(team(b)));
  if (!games.some(([id]) => id === state.game)) state.game = games[0]?.[0] || '';
  if (!clubs.includes(state.club)) state.club = clubs[0] || '';
  const block = (code, list, title) => `<section class="panel"><h2 class="club">${tile(code)} ${esc(title || team(code))}</h2><div class="prows">${list.map(r => playerRow(r, max)).join('') || '<p class="soft">Aucun joueur suivi.</p>'}</div></section>`;
  let body;
  if (!games.length) body = '<p class="empty">Aucun match à venir pour le moment.</p>';
  else if (view === 'match') {
    const game = games.find(([id]) => id === state.game)[1];
    body = `${gamePicker(games, g => hour(g.tipoff))}${playersBrief(rows.filter(r => r.id === state.game), stat, game)}<div class="two" style="margin-top:var(--gap)">${[game.away, game.home].map(c => block(c, rows.filter(r => r.id === state.game && r.p.team === c))).join('')}</div>`;
  } else if (view === 'team') {
    const own = games.filter(([, g]) => [g.away, g.home].includes(state.club));
    body = `<div class="clubs">${clubs.map(c => `<button type="button" data-pick="club:${c}" aria-pressed="${c === state.club}" style="--club:${color(c)}">${tile(c)}<span>${esc(team(c))}</span></button>`).join('')}</div>
      <div class="${own.length > 1 ? 'two' : ''}" style="margin-top:var(--gap)">${own.map(([id, g]) => block(state.club, rows.filter(r => r.id === id && r.p.team === state.club), `${team(state.club)} contre ${team(g.away === state.club ? g.home : g.away)}`)).join('')}</div>`;
  } else {
    const found = rows.filter(r => !words || clean(r.p.name + ' ' + team(r.p.team) + ' ' + r.p.team).includes(words)), shown = found.slice(0, state.all ? 400 : 40);
    body = `<section class="panel"><div class="prows wide">${shown.map(r => playerRow(r, max, true)).join('') || '<p class="soft">Aucun joueur trouvé. Vérifie le nom ou efface la recherche.</p>'}</div>${found.length > shown.length ? `<p><button class="link" type="button" data-pick="all:1">Voir les ${found.length} joueurs</button></p>` : ''}</section>`;
  }
  return `<h1>Les joueurs à venir</h1><p class="lead">Pointe un joueur pour voir toutes ses statistiques, clique pour ouvrir son match.</p>
    <div class="tools" style="margin:22px 0 10px">${pick('view', [['match', 'Par match'], ['team', 'Par équipe'], ['all', 'Classement']], 'Classer')}<input id="search" type="search" placeholder="Chercher un joueur ou une équipe" value="${esc(state.search)}" aria-label="Chercher un joueur ou une équipe"></div>
    ${pick('stat', Object.entries(STAT).map(([k, v]) => [k, v[0]]), 'Statistique')}${body}<p class="small soft" style="margin:12px 2px">Barre : la prévision. Trait : la moyenne de saison. Les joueurs annoncés absents ne sont pas listés.</p>`;
}
async function pageMarket() {
  const lines = [], rule = state.index.rule, trust = state.index.results.confidence || {}, x = state.replay?.market_teams;
  for (const [id, game] of await upcoming()) for (const q of game.quotes) {
    const [kind, who, stat, line, bid, ask, liquidity] = q, person = kind === 'player' ? game.players.find(p => p.id === who) : null;
    if (kind === 'player' && (!person || person.listed)) continue;
    const side = game.teams[who], which = (kind === 'team' ? side : person).candidate ? 'candidate' : 'base', mean = meanOf(kind === 'team' ? side.candidate || side.mean : person[which], stat);
    const chance = O.over(state.index.odds, kind, stat, mean, line, which);
    lines.push({id, game, kind, who, name: kind === 'team' ? team(who) : person.name, stat, line, bid, ask, liquidity, chance, market: (bid + ask) / 2, best: O.best(rule, chance, bid, ask), trust: trust[kind + '.' + stat]?.trust || 0});
  }
  /* Neighbouring lines tell the same story: keep the most balanced one of each subject. */
  const main = {};
  for (const l of lines) { const key = [l.id, l.who, l.stat].join('|'); if (!main[key] || Math.abs(l.market - .5) < Math.abs(main[key].market - .5)) main[key] = l; }
  const every = Object.values(main).sort((a, b) => Math.abs(b.chance - b.market) - Math.abs(a.chance - a.market));
  const shown = every.filter(l => state.market === 'all' || (state.market === 'edge' ? l.best.edge >= rule.min_edge : l.kind === state.market)), show = every.find(l => l.kind === 'team') || every[0];
  const what = l => `plus de ${num(l.line)} ${STAT[l.stat][1]}`;
  return `<h1>Jupiter ou le marché ?</h1><p class="lead">Sur Polymarket, des gens achètent et vendent des pronostics. Un prix de 41 centimes veut dire : « 41 % de chances ». C'est l'avis de la foule. Ici, on le compare à l'avis de Jupiter.</p>
    ${show ? `<section class="panel example"><div><h2>Un exemple de ce soir</h2><p>${esc(show.name)}, ${esc(what(show))}. La foule dit <b>${pct(show.market)}</b>, Jupiter dit <b>${pct(show.chance)}</b>. ${Math.abs(show.chance - show.market) < .03 ? 'Ils sont d\'accord.' : `Jupiter y croit ${show.chance > show.market ? 'plus' : 'moins'} que la foule.`} Après le match, on note qui avait raison.</p></div>${versus(show, true)}</section>` : ''}
    <div class="two" style="margin-top:var(--gap)"><section class="panel"><h2>À quoi ça sert</h2><p style="margin-top:8px">À savoir si Jupiter voit des choses que la foule ne voit pas. Si oui, ses désaccords vaudront quelque chose. Si non, il faut croire le marché.</p></section>
    <section class="panel"><h2>Qui a raison pour l'instant</h2>${x ? `<p style="margin-top:8px">Le marché. Sur les points d'équipe, il se trompe de <b>${num(x.market_mae)}</b> points, Jupiter de <b>${num(x.jupiter_mae)}</b> (${x.cases} cas).</p>` : ''}<p class="small soft" style="margin-top:8px">Pour l'instant, un gros désaccord n'annonce rien : ce n'est pas une raison de parier.</p></section></div>
    <h2 style="margin:28px 2px 10px">Les désaccords du moment</h2>
    ${pick('market', [['all', 'Tout'], ['team', 'Équipes'], ['player', 'Joueurs'], ['edge', `${Math.round(rule.min_edge * 100)} centimes d'écart et plus`]], 'Filtrer')}
    <p class="legend small"><span><i style="background:var(--ink)"></i>Marché</span><span><i style="background:var(--ochre)"></i>Jupiter</span></p>
    <section class="panel list">${shown.slice(0, 80).map(l => `<a class="vrow" href="#/match/${esc(l.id)}" data-goto="${l.kind === 'team' ? 'teams' : l.stat}"><div><b>${esc(l.name)}</b><span class="small soft">${esc(what(l))}, ${esc(l.game.away)}–${esc(l.game.home)}</span></div>${versus(l)}<span class="num side-${l.chance > l.market ? 'over' : 'under'}">${signed(Math.round(l.chance * 100) - Math.round(l.market * 100), 0)}</span></a>`).join('') || '<p class="empty">Aucun prix serré pour ce filtre. Les prix arrivent 12 heures avant chaque match.</p>'}</section>
    <p class="small soft" style="margin:10px 2px 0">À droite : l'écart en points de pourcentage. Pointe une ligne pour voir les prix d'achat, de vente et les frais.</p>
    ${paperPanel(state.index.results.market)}`;
}
function versus(l, big) {
  const a = l.market * 100, b = l.chance * 100;
  return `<div class="versusbar ${big ? 'big' : ''}"${tip(`${l.name}, plus de ${num(l.line)}`, [['Marché', pct(l.market)], ['Jupiter', pct(l.chance)], ['Acheter / vendre', `${cents(l.ask)} / ${cents(l.bid)}`], ['Prix payé, frais compris', num(l.best.cost * 100) + ' c'], ['Écart après frais', signed(l.best.edge * 100) + ' c'], ['Confiance', pct(l.trust)], ['Liquidité', l.liquidity.toLocaleString('fr-CH') + ' $']], `Écart calculé en achetant « ${l.best.side === 'over' ? 'plus' : 'moins'} »`)}>
    <s style="left:${Math.min(a, b).toFixed(1)}%;width:${Math.abs(a - b).toFixed(1)}%"></s><i style="left:${a.toFixed(1)}%;background:var(--ink)"></i><i style="left:${b.toFixed(1)}%;background:var(--ochre)"></i>${big ? `<em style="left:${a.toFixed(1)}%">Marché ${pct(l.market)}</em><em class="low" style="left:${b.toFixed(1)}%">Jupiter ${pct(l.chance)}</em>` : ''}</div>`;
}
function pageResults() {
  const days = [...state.index.days].reverse().map(d => [d.day, d.games.filter(g => g.status === 'FINAL')]).filter(d => d[1].length);
  const all = days.flatMap(d => d[1]), both = all.filter(g => g.game && ok(g.neptune?.total)), n = state.index.neptune || {}, bets = (n.market_wins || 0) + (n.market_losses || 0);
  const miss = at => num(average(both.map(g => Math.abs(at(g) - sumOf(g)))));
  const panel = (who, extra) => { const list = callsOf(all, who).sort((a, b) => a.tipoff < b.tipoff ? -1 : 1);
    return `<section class="panel"><h2>${VOICE[who]}, total de points</h2><div class="tally"><div><b class="num">${list.filter(g => callOf(g, who).won).length} / ${list.length}</b>bon côté de la ligne, derniers jours</div>${extra}</div><div class="run" aria-hidden="true">${list.map(g => `<i class="${callOf(g, who).won ? 'yes' : 'no'}"${tip(`${team(g.away)} – ${team(g.home)}`, [['Total réel', sumOf(g)], ['Ligne', num(g.neptune.line)], [VOICE[who], num(who === 'neptune' ? g.neptune.total : g.game.total)]])}></i>`).join('')}</div></section>`; };
  return `<p class="soft" style="margin:0 2px 14px">Tout est jugé sur le total du match : les points des deux équipes ensemble. Vert : le total réel est tombé du côté prévu, plus ou moins que la ligne du marché.</p><div class="two">${panel('neptune', bets ? `<div><b class="num">${n.market_wins} / ${bets}</b>depuis le début</div>` : '')}${panel('jupiter', '')}</div>
    ${both.length ? `<p class="soft" style="margin:14px 2px 0">Sur les ${both.length} matchs prévus par les deux, l'erreur moyenne sur le total est de <b>${miss(g => g.game.total)}</b> points pour Jupiter et <b>${miss(g => g.neptune.total)}</b> pour Neptune.${both.length < 100 ? ' Trop peu de matchs pour les départager.' : ''}</p>` : ''}
    ${days.map(([day, games]) => `<div class="dayhead"><h2>${dayName(day)}</h2>${legend(['Réel', 'Jupiter', 'Neptune', 'Marché'])}</div><section class="panel games">${games.map(pastRow).join('')}</section>`).join('')}${again(all)}`;
}
function paperPanel(paper) {
  const a = paper?.all;
  return `<section class="panel"><h2>Suivi sur le papier</h2><p class="small soft">Première fois où l'écart atteint ${Math.round(state.index.rule.min_edge * 100)} centimes, au prix réel et frais compris. Aucun pari n'est passé.</p>
    ${a ? `<div class="verdict"><div><b class="num">${a.won} / ${a.positions}</b>positions gagnées</div><div><b class="num">${signed(a.mean_gain * 100)} c</b>gain moyen par part</div><div><b class="num">${signed(a.gain_95[0] * 100)} à ${signed(a.gain_95[1] * 100)} c</b>intervalle à 95 %</div><div><b class="num">${a.games}</b>${a.games > 1 ? 'matchs' : 'match'}, verdict à 200 puis 400</div></div>` : '<p style="margin-top:12px">Aucune position réglée pour l\'instant.</p>'}</section>`;
}
/* ---------- Journal ---------- */
const CAUSE = {
  pace: ['Rythme du match', 'Plus ou moins de possessions que d\'habitude'], volume: ['Nombre de tirs', 'Rebonds offensifs, balles perdues et choix des tirs'],
  threes: ['Adresse à 3 points', 'Réussite au-dessus ou au-dessous de l\'habitude'], twos: ['Adresse à 2 points', 'Réussite au-dessus ou au-dessous de l\'habitude'],
  free_throws: ['Lancers francs', 'Points marqués aux lancers francs'], overtime: ['Prolongation', 'Points des minutes en plus'],
  engine: ['Vision du moteur', 'Ce que Jupiter attendait en plus ou en moins de la simple moyenne']};
const PLAYER_CAUSE = {minutes: 'temps de jeu', attempts: 'nombre de tirs', shooting: 'adresse'};
const PLANETS = {
  results: ['Résultats', 50, 50, 'var(--ochre)', 'Les scores et statistiques réels. Tout le monde tourne autour.', 'espn'],
  neptune: ['Neptune', 23, 30, '#2c5aa0', 'Le total de points de chaque match et le prix du marché.', 'neptune'],
  venus: ['Vénus', 12, 66, '#b9803a', 'Les totaux de match et d\'équipe, avec son propre Coach.', null],
  luna: ['LUNA', 40, 84, '#8590a5', 'Les absences annoncées et leur poids.', 'luna'],
  jupiter: ['Jupiter', 77, 27, '#a8512f', 'Toutes les prévisions d\'équipes et de joueurs.', 'jupiter'],
  coach: ['Coach', 86, 70, '#1d7a52', 'Les écarts avec le marché qui valent le coup d\'œil.', 'coach'],
  orbit: ['ORBIT', 50, 13, '#161d33', 'La surveillance de tout le système, toutes les 2 heures.', null]};
/* [from, to, open, what flows] */
const LINKS = [['results', 'neptune', 1, 'les scores, pour noter ses totaux'], ['results', 'venus', 1, 'les matchs passés, pour ses calculs'], ['results', 'luna', 1, 'qui a vraiment joué'],
  ['results', 'jupiter', 1, 'les statistiques de chaque joueur'], ['results', 'coach', 1, 'le résultat de chaque choix'], ['venus', 'neptune', 1, 'le total prévu'], ['jupiter', 'venus', 1, 'les prix et les statistiques, pour son Coach'], ['venus', 'jupiter', 1, 'ses totaux, pour le Pont à l\'essai'],
  ['luna', 'jupiter', 1, 'les absences, qui déplacent minutes et points'], ['neptune', 'coach', 1, 'son avis sur les totaux'], ['jupiter', 'coach', 1, 'une chance pour chaque ligne'],
  ['luna', 'venus', 1, 'l\'effet des absences sur le total'], ['orbit', 'neptune', 1, 'ses contrôles'], ['orbit', 'jupiter', 1, 'ses contrôles'], ['orbit', 'coach', 1, 'ses contrôles']];
const sumCauses = (g, side) => Object.fromEntries(Object.keys(CAUSE).map(k => [k, (side ? [side] : [g.away, g.home]).reduce((a, t) => a + (g.causes[t]?.[k] || 0), 0)]));
function journalGame(g) {
  const names = `${team(g.away)} – ${team(g.home)}`, total = g.score[0] + g.score[1], whole = g.causes[g.home] && g.causes[g.away];
  const marks = [['Marché', g.voices.market], ['Neptune', g.voices.neptune], ['Jupiter', g.voices.jupiter], ['Réel', total]].filter(m => ok(m[1])), ends = marks.map(m => m[1]);
  const head = `<section class="panel"><h2>${esc(names)}, ${g.score[1]}–${g.score[0]}</h2><p class="small soft">${g.overtime ? 'Après prolongation. ' : ''}${g.live ? 'Prévisions enregistrées avant le match.' : 'Prévisions de Jupiter recalculées.'}</p>
    <h3 class="gapless" style="margin-top:16px">Total de points : qui était le plus près ?</h3>${dots(marks, names + ', total', [Math.min(...ends) - 8, Math.max(...ends) + 8])}${legend(marks.map(m => m[0]))}
    <div class="voices">${marks.filter(m => m[0] !== 'Réel').map(m => [m[0], m[1], total - m[1]]).sort((a, b) => Math.abs(a[2]) - Math.abs(b[2])).map(([n, v, e]) => `<div class="voice"><span>${n}</span><span class="small soft">prévu ${num(v)}, réel ${total}</span><b class="num">${signed(e, 0)}</b></div>`).join('')}</div>`;
  if (!whole) return `<div class="two">${head}</section><section class="panel"><h2>Pourquoi</h2><p class="soft" style="margin-top:8px">Pas assez de matchs avant celui-ci pour en chercher les causes.</p></section></div>`;
  if (![g.home, g.away].includes(state.journalTeam)) state.journalTeam = '';
  const side = state.journalTeam, parts = sumCauses(g, side), real = side ? g.score[side === g.home ? 0 : 1] : total, said = side ? g.forecast[side] : g.voices.jupiter, gap = real - said;
  const rows = Object.entries(parts).filter(([, v]) => Math.abs(v) >= .5).sort((a, b) => b[1] - a[1]), max = Math.max(...rows.map(r => Math.abs(r[1])), 1), main = [...rows].filter(r => Math.sign(r[1]) === Math.sign(gap)).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))[0];
  const why = Math.abs(gap) < 3 ? `Presque pile : ${signed(gap, 0)} ${Math.abs(gap) >= 1.5 ? 'points' : 'point'}. Les causes se sont annulées entre elles.` : `${Math.abs(Math.round(gap))} points de ${gap > 0 ? 'plus' : 'moins'} que prévu. ${main ? `Première cause : <b>${CAUSE[main[0]][0].toLowerCase()}</b>, ${signed(main[1], 0)} points.` : ''}`;
  const people = g.players.map(([name, code, f, r, p]) => { const top = Object.entries(p).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1])).find(e => Math.sign(e[1]) === Math.sign(r - f)) || ['shooting', 0];
    return `<div class="lead-row"${tip(name, [['Prévu', num(f)], ['Marqué', r], ...Object.entries(p).map(([k, v]) => [PLAYER_CAUSE[k][0].toUpperCase() + PLAYER_CAUSE[k].slice(1), signed(v)])])}><b>${esc(name)} <span class="soft small">${esc(code)}, surtout ${PLAYER_CAUSE[top[0]]}</span></b><span class="num side-${r > f ? 'over' : 'under'}">${signed(r - f, 0)}</span></div>`; }).join('');
  const luna = [...g.late.map(([n, c, s, p]) => `${esc(n)} (${esc(c)}, ${num(p)} points de moyenne) n'a pas joué, ${s === 'Day-To-Day' ? 'il était annoncé incertain' : 'sans être annoncé'}.`), ...g.wrong.map(([n, c]) => `${esc(n)} (${esc(c)}) était annoncé absent, mais il a joué.`)];
  return `<div class="two">${head}
      <h3 class="gapless" style="margin-top:18px">Ce que LUNA avait vu</h3><p class="small">${!g.live ? 'Les absences annoncées ne sont archivées que depuis le 30 décembre.' : luna.length ? luna.join('<br>') : 'Aucune surprise : les annonces étaient justes.'}</p>
      ${g.coach.length ? `<h3 class="gapless">Les choix de Coach</h3>${g.coach.map(([n, s, l, st, won, v]) => `<p class="small">${won === null ? '<span class="tag light">Annulé</span>' : mark(won, won ? 'Gagné' : 'Perdu')} ${esc(n)}, ${s === 'over' ? 'plus' : 'moins'} de ${num(l)} ${esc(COACH_STAT[st][1])}${v === null ? '' : `, réel ${v}`}</p>`).join('')}` : ''}</section>
    <section class="panel"><h2>Pourquoi cet écart avec Jupiter ?</h2><div style="margin-top:10px">${pick('journalTeam', [['', 'Le match'], [g.away, team(g.away)], [g.home, team(g.home)]], 'Équipe')}</div><p style="margin-top:12px">${why}</p>
      <div class="shifts">${rows.map(([k, v]) => `<div class="shift"${tip(CAUSE[k][0], [['Points', signed(v)]], CAUSE[k][1])}><b>${CAUSE[k][0]}</b><span class="mid"><i class="${v > 0 ? 'up' : 'down'}" style="${v > 0 ? 'left' : 'right'}:50%;width:${(Math.abs(v) / max * 50).toFixed(1)}%"></i></span><span class="num side-${v > 0 ? 'over' : 'under'}">${signed(v, 0)}</span></div>`).join('')}</div>
      <p class="small soft" style="margin-top:8px">À droite, ce qui a ajouté des points. À gauche, ce qui en a retiré. Le tout fait ${signed(gap, 0)}.</p></section></div>
    ${people ? `<section class="panel" style="margin-top:var(--gap)"><h2>Les joueurs qui ont le plus surpris</h2><div class="leads wide">${people}</div></section>` : ''}`;
}
function journalSeason(j) {
  const v = j.season_view, s = j.scores;
  if (!v) return '';
  const rows = Object.entries(v.causes).filter(([k]) => k !== 'engine').sort((a, b) => b[1].share - a[1].share), max = Math.max(...rows.map(r => r[1].share), .01), hand = v.causes.threes.share + v.causes.twos.share, back = rows.filter(([, c]) => c.repeats && c.repeats[1] > 0);
  return `<section class="panel" style="margin-top:var(--gap)"><h2>Sur toute la saison</h2><p style="margin-top:8px">L'adresse aux tirs explique <b>${pct(hand)}</b> de nos erreurs sur les points d'équipe. ${back.length ? `Une cause revient au match suivant : <b>${back.map(b => CAUSE[b[0]][0].toLowerCase()).join(', ')}</b>. C'est là qu'il y a quelque chose à corriger.` : 'Aucune cause ne revient de façon nette au match suivant : cela ressemble surtout à du hasard, pas à un défaut à corriger.'}</p>
    <div class="gains">${rows.map(([k, c]) => `<div class="gain" style="grid-template-columns:minmax(110px,170px) 1fr 52px"${tip(CAUSE[k][0], [['Part des erreurs', pct(c.share)], ['Effet moyen', num(c.size) + ' points'], ...(c.repeats ? [['Revient au match suivant', `${num(c.repeats[0], 2)} (${num(c.repeats[1], 2)} à ${num(c.repeats[2], 2)})`]] : [])], '0 : aucun lien d\'un match au suivant. 1 : lien parfait.')}><span>${CAUSE[k][0]}</span><div class="track"><i style="width:${Math.max(0, c.share / max * 100).toFixed(1)}%;background:var(--ochre)"></i></div><b class="num">${pct(Math.max(0, c.share))}</b></div>`).join('')}</div>
    <p class="small soft" style="margin-top:10px">${v.lines} lignes d'équipe. ${s.market && s.jupiter ? `Sur les mêmes ${s.market.games} totaux de match, le marché se trompe de ${num(s.market.error)} points et Jupiter de ${num(s.jupiter.error)}.` : ''}${s.neptune ? ` Neptune : ${num(s.neptune.error)} points sur ${s.neptune.games} matchs réglés.` : ''}</p></section>`;
}
function journalNetwork(j) {
  const now = PLANETS[state.planet] ? state.planet : 'results', p = PLANETS[now], linked = LINKS.filter(l => l[0] === now || l[1] === now), near = new Set(linked.flatMap(l => [l[0], l[1]]));
  const days = [...new Set(Object.values(j.intake).flatMap(d => Object.keys(d)))].sort().reverse().slice(0, 7), kinds = [['espn', 'Statistiques ESPN'], ['neptune', 'Neptune et Vénus'], ['luna', 'LUNA'], ['jupiter', 'Jupiter'], ['prices', 'Prix des lignes'], ['coach', 'Coach']];
  const d = state.index.data, age = t => t ? (Date.now() - Date.parse(t)) / 36e5 : 99, checks = [...(state.index.sources || []).map(([name, at]) => [name, age(at) <= 9, at ? `il y a ${age(at) < 1 ? 'moins d\'une heure' : Math.round(age(at)) + ' h'}` : 'jamais']), ['Matchs de la saison', d.games_complete >= d.games_expected * .99, `${d.games_complete} / ${d.games_expected}`], ['Coach', !state.coach?.paused, state.coach?.paused ? 'en pause' : 'actif']];
  const flow = (title, list, at) => list.length ? `<h3 class="gapless">${title}</h3>${list.map(l => `<p class="small">${l[2] ? '' : '<span class="tag light">Fermé</span> '}<b>${PLANETS[l[at]][0]}</b> : ${l[3]}</p>`).join('')}` : '';
  const last = p[5] && Object.entries(j.intake[p[5]] || {}).pop();
  return `<div class="cols"><section class="panel"><div class="system"><svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><ellipse cx="50" cy="50" rx="25" ry="25"/><ellipse cx="50" cy="50" rx="42" ry="40"/>${LINKS.map(l => { const a = PLANETS[l[0]], b = PLANETS[l[1]], on = l[0] === now || l[1] === now; return `<line x1="${a[1]}" y1="${a[2]}" x2="${b[1]}" y2="${b[2]}" class="${on ? 'on' : ''} ${l[2] ? '' : 'shut'}"/>`; }).join('')}</svg>
      ${Object.entries(PLANETS).map(([k, q]) => `<button type="button" class="planet ${k === 'results' ? 'sun' : ''} ${near.has(k) ? '' : 'far'}" data-pick="planet:${k}" aria-pressed="${k === now}" style="left:${q[1]}%;top:${q[2]}%;--tint:${q[3]}"><i></i><span>${q[0]}</span></button>`).join('')}</div><p class="small soft">Chaque trait montre une donnée qui circule.</p></section>
    <aside><section class="panel"><h2>${p[0]}</h2><p style="margin-top:8px">${p[4]}</p>${last ? `<p class="small soft">${last[1].toLocaleString('fr-CH')} données reçues le ${zurich(last[0] + 'T12:00:00Z', {day: 'numeric', month: 'long'})}.</p>` : ''}${flow('Reçoit de', linked.filter(l => l[1] === now), 0)}${flow('Donne à', linked.filter(l => l[0] === now), 1)}</section></aside></div>
    <div class="two" style="margin-top:var(--gap)"><section class="panel"><h2>Ce qui entre chaque jour</h2><div class="scroll" style="margin-top:10px"><table><thead><tr><th>Source</th>${days.map(x => `<th>${zurich(x + 'T12:00:00Z', {day: 'numeric', month: 'numeric'})}</th>`).join('')}</tr></thead><tbody>${kinds.map(([k, name]) => `<tr><td>${name}</td>${days.map(x => `<td>${(j.intake[k]?.[x] || 0).toLocaleString('fr-CH')}</td>`).join('')}</tr>`).join('')}</tbody></table></div><p class="small soft" style="margin-top:10px">Nombre de lignes enregistrées, jamais modifiées ensuite. L'historique des statistiques est entré d'un coup le 30 décembre.</p></section>
    <section class="panel"><h2>État du système</h2><div class="flows">${checks.map(([n, good, t]) => `<div><span>${esc(n)}</span><b class="side-${good ? 'good' : 'under'}">${esc(t)}</b></div>`).join('')}</div><p class="small soft" style="margin-top:10px">ORBIT refait ses propres contrôles toutes les 2 heures et t'écrit en cas de problème.</p></section></div>`;
}
/* ---------- Duel: Neptune, Jupiter and the forecast made from both ---------- */
const VOICE = {neptune: 'Neptune', jupiter: 'Jupiter', duo: 'Duo', market: 'Marché'};
function duelTable(s) {
  const three = ['neptune', 'jupiter', 'duo'], low = Math.min(...three.map(v => s[v].total)), top = Math.max(...three.map(v => s[v].right || 0));
  const cell = (v, good) => `<td${good ? ' class="best"' : ''}>${v}</td>`;
  return `<div class="scroll"><table class="faceoff"><thead><tr><th></th><th>Erreur sur le total</th><th>Bon côté de la ligne</th></tr></thead><tbody>${three.map(v => `<tr><td><i style="background:${MARKS[VOICE[v]]}"></i>${VOICE[v]}</td>${cell(num(s[v].total) + ' pts', s[v].total === low)}${cell(s.lined ? `${s[v].right} / ${s.lined}` : '–', s.lined && s[v].right === top)}</tr>`).join('')}${s.market ? `<tr class="soft"><td><i style="background:${MARKS.Marché}"></i>Marché</td><td>${num(s.market.total)} pts</td><td>–</td></tr>` : ''}</tbody></table></div>
    <p class="small soft" style="margin-top:8px">Total : les points des deux équipes ensemble. Plus l'erreur est petite, mieux c'est. En gras, le meilleur des trois.</p>`;
}
function duelWhy(g) {
  const [n, j] = [g.neptune, g.jupiter], off = j[0] - n[0], close = v => Math.abs(v[0] - g.real[0]), [pn, pj, pr] = g.pace, said = [];
  if (Math.abs(off) < 2) said.push('Presque le même total.');
  else {
    const pace = g.gap && Math.abs(g.gap.pace) >= Math.abs(g.gap.efficiency);
    said.push(`Jupiter voyait ${num(Math.abs(off))} points de ${off > 0 ? 'plus' : 'moins'}${!g.gap ? '.' : pace ? `, car il attendait un match plus ${pj > pn ? 'rapide' : 'lent'} : ${num(pj, 0)} possessions contre ${num(pn, 0)}, et ${num(pr, 0)} en vrai.` : `, car il attendait des attaques ${off > 0 ? 'plus' : 'moins'} efficaces.`}`);
  }
  return {text: said.join(' '), total: Math.abs(close(n) - close(j)) < .5 ? 'Égalité' : close(n) < close(j) ? 'Neptune' : 'Jupiter'};
}
function duelGame(g) {
  const names = `${team(g.away)} – ${team(g.home)}`, marks = [...(ok(g.market) ? [['Marché', g.market]] : []), ['Neptune', g.neptune[0]], ['Jupiter', g.jupiter[0]], ['Duo', g.duo[0]], ['Réel', g.real[0]]], ends = marks.map(m => m[1]), why = duelWhy(g);
  const call = v => ok(g.line) ? mark(sideOf(g[v][0], g.line) === sideOf(g.real[0], g.line), VOICE[v]) : '';
  return `<div class="duelrow"><div><b>${esc(names)}</b><span class="small soft">Total réel <b class="ink">${g.real[0]}</b>${ok(g.line) ? `, ligne ${num(g.line)}` : ''}</span></div>
    <div>${dots(marks, names + ', total', [Math.min(...ends) - 6, Math.max(...ends) + 6])}<p class="small">${why.text}</p></div>
    <div class="small near"><span>Le plus près : <b>${why.total}</b></span><span class="calls">${call('neptune')} ${call('jupiter')}</span></div></div>`;
}
function duelComing(d) {
  const list = d.coming.filter(g => Date.parse(g.tipoff) > Date.now());
  return `<section class="panel"><h2>Les prochains totaux</h2><p class="small soft">Points des deux équipes ensemble. Duo mélange Neptune et Jupiter.</p>${list.length ? `<div class="scroll" style="margin-top:8px"><table class="faceoff"><thead><tr><th></th><th>Neptune</th><th>Jupiter</th><th>Duo</th></tr></thead><tbody>${list.map(g => `<tr><td><a href="#/match/${esc(g.id)}">${esc(g.away)} – ${esc(g.home)}</a> <span class="soft small">${hour(g.tipoff)}</span></td><td>${num(g.neptune[0])}</td><td>${num(g.jupiter[0])}</td><td class="best">${num(g.duo[0])}</td></tr>`).join('')}</tbody></table></div>` : '<p style="margin-top:12px">Rien à venir pour l\'instant. Duo parle dès que Neptune et Jupiter ont tous les deux prévu un match.</p>'}</section>`;
}
function duelLuna(l) {
  if (!l) return '';
  const gain = ok(l.with) ? l.without - l.with : null;
  return `<section class="panel"><h2>LUNA cette nuit-là</h2>${ok(gain) ? `<p style="margin-top:8px">Sur les points de ${l.players} joueurs, Jupiter se trompe de <b>${num(l.with, 2)}</b> avec LUNA et de <b>${num(l.without, 2)}</b> sans elle. ${gain > .02 ? 'Elle a aidé.' : gain < -.02 ? 'Elle a gêné.' : 'Aucune différence.'}</p>` : ''}<p>${l.out ? `Absents annoncés : <b>${l.out_right} sur ${l.out}</b> n'ont pas joué.` : 'Aucun titulaire annoncé absent.'} ${l.missed ? `${plural(l.missed, 'joueur')} ${l.missed > 1 ? 'ont manqué' : 'a manqué'} le match sans annonce ferme.` : 'Aucune absence surprise.'}</p><p class="small soft">Joueurs à 20 minutes ou plus de moyenne.</p></section>`;
}
function duelSeason(s, d) {
  const v = d.verdict, left = 200 - v.games, range = r => `${signed(r[0], 2)} (${signed(r[1], 2)} à ${signed(r[2], 2)})`;
  return `<section class="panel" style="margin-top:var(--gap)"><h2>Sur la saison, qui prévoit le mieux le total</h2><p class="small soft">${s.games} matchs rejoués avec les seules données connues avant chacun, jusqu'au ${zurich(s.to + 'T12:00:00Z', {day: 'numeric', month: 'long'})}. Les absences y sont celles qui ont vraiment eu lieu, ce qui avantage un peu Jupiter.</p>
    <div class="two" style="margin-top:12px"><div>${duelTable(s)}</div><div class="roles">
      <p><b>Neptune est devant Jupiter</b>, avec sa nouvelle formule Vénus 2.0 : ${num(Math.abs(s.neptune_jupiter[0]), 2)} point d'erreur en moins, un écart net. L'ancienne Vénus se trompait de ${num(s.previous.total)} points.</p>
      <p><b>Jupiter prévoit un peu trop haut</b>, de ${num(s.bias.jupiter)} point. Correction testée sur trois saisons : elle ne gagne presque rien, donc rien n'est changé.</p>
      <p><b>LUNA</b> retire ${num(Math.abs(s.luna.total[0]))} point d'erreur au total de Jupiter. Petit gain, pas encore prouvé.</p>
      <p><b>Duo</b>, moitié Neptune, moitié Jupiter, n'apporte plus rien : Neptune seul est un peu meilleur. Duo reste enregistré pour le vérifier en direct.</p></div></div>
    <details style="margin-top:14px"><summary>Le gain de Duo est-il réel ?</summary><div class="flows">${[['Face à Neptune', 'total_neptune'], ['Face à Jupiter', 'total_jupiter'], ['Face au marché', 'total_market']].map(([n, k]) => `<div><span>${n}</span><b class="side-${s.duo_against[k][2] < 0 ? 'good' : 'plain'}">${range(s.duo_against[k])}</b></div>`).join('')}</div><p class="small soft">Différence d'erreur sur le total, en points, avec l'intervalle à 95 %. En vert : gain net. Ces matchs ont servi à choisir le dosage, il faut donc le confirmer en direct. Le marché reste le plus précis.</p></details>
    <p style="margin-top:14px"><b>Verdict en direct :</b> ${plural(v.games, 'match jugé', 'matchs jugés')}${left > 0 ? `, encore ${left} avant le premier bilan` : ''}. D'ici là, Duo ne change rien chez Neptune, Jupiter ou Coach.</p></section>`;
}
async function duelPage() {
  const d = state.duel ||= await getJSON(DATA + 'duel.json?t=' + Date.now()).catch(() => null), s = state.duelSeason ||= await getJSON('duel_season.json').catch(() => null);
  if (!d) return '<p class="empty">Le duel s\'écrit à la prochaine mise à jour des données.</p>';
  if (!d.nights.some(n => n.day === state.duelNight)) state.duelNight = d.nights[0]?.day || '';
  const night = d.nights.find(n => n.day === state.duelNight);
  if (!night) return duelComing(d) + (s ? duelSeason(s, d) : '');
  return `${d.nights.length > 1 ? `<div style="margin-bottom:var(--gap)">${pick('duelNight', d.nights.map(n => [n.day, dayName(n.day)]), 'Nuit')}</div>` : ''}<div class="two"><div class="stack"><section class="panel"><h2>${dayName(night.day)}, ${plural(night.score.games, 'match')}</h2><div style="margin-top:8px">${duelTable(night.score)}</div>${night.score.games < 30 ? '<p class="small">Une nuit ne suffit pas à désigner le meilleur : la chance pèse trop.</p>' : ''}${night.games.some(g => !g.recorded) ? '<p class="small soft">Neptune et Jupiter avaient parlé avant les matchs. Duo est calculé après coup à partir de leurs prévisions, et ne compte pas dans le verdict.</p>' : ''}</section>${duelLuna(night.luna)}</div>${duelComing(d)}</div>
    <section class="panel" style="margin-top:var(--gap)"><h2>Match par match</h2><p class="small soft">Qui était le plus près, et pourquoi leurs totaux étaient différents.</p>${legend(['Réel', 'Neptune', 'Jupiter', 'Duo', 'Marché'])}${night.games.map(duelGame).join('')}</section>${s ? duelSeason(s, d) : ''}`;
}
async function pageJournal() {
  const j = state.journal ||= await getJSON(DATA + 'journal.json?t=' + Date.now()).catch(() => null), tabs = [['why', 'Pourquoi'], ['duel', 'Duel'], ['results', 'Résultats'], ['network', 'Réseau']];
  const head = `<h1>Journal</h1><p class="lead">Ce que chacun avait dit, ce qui s'est passé, et pourquoi.</p><div style="margin:20px 0">${pick('journalTab', tabs, 'Partie du journal')}</div>`;
  if (state.journalTab === 'results') return head + pageResults();
  if (state.journalTab === 'duel') return head + await duelPage();
  if (!j) return head + '<p class="empty">Le journal s\'écrit à la prochaine mise à jour des données.</p>';
  if (state.journalTab === 'network') return head + journalNetwork(j);
  if (!j.games.length) return head + '<p class="empty">Aucun match terminé ces derniers jours.</p>';
  if (!j.games.some(g => g.id === state.journalGame)) state.journalGame = j.games[0].id;
  const days = [...new Set(j.games.map(g => g.day))];
  if (!days.includes(state.journalDay) || !j.games.some(g => g.day === state.journalDay && g.id === state.journalGame)) { if (days.includes(state.journalDay)) state.journalGame = j.games.find(g => g.day === state.journalDay).id; else state.journalDay = j.games.find(g => g.id === state.journalGame).day; }
  return `${head}${pick('journalDay', days.map(x => [x, dayName(x)]), 'Jour')}<div style="margin:10px 0 var(--gap)">${pick('journalGame', j.games.filter(g => g.day === state.journalDay).map(g => [g.id, `${g.away} – ${g.home}`, ok(g.voices.jupiter) ? signed(g.score[0] + g.score[1] - g.voices.jupiter, 0) : '']), 'Match')}</div>
    ${journalGame(j.games.find(g => g.id === state.journalGame))}${journalSeason(j)}`;
}

/* ---------- Statistic Lab ---------- */
/* One line of lab.json: [game, subject, team, opponent, live, forecast, average, actual, minutes, average_minutes, actual_minutes, with_luna]. */
function labRows(lab) {
  const teams = state.labKind === 'team', from = Number(state.labSpan) ? shiftDay(state.index.today, -Number(state.labSpan)) : '', stat = state.labStat;
  return lab[teams ? 'teams' : 'players'].filter(r => (!from || lab.games[r[0]][1] >= from) && (!state.labTeam || r[2] === state.labTeam) && (teams || !state.labWho || r[1] === state.labWho))
    .map(r => ({r, day: lab.games[r[0]][1], mean: meanOf(r[5], stat), usual: meanOf(r[6], stat), real: meanOf(r[7], stat)})).filter(x => ok(x.mean) && ok(x.usual) && r7(x.r, stat));
}
const r7 = (r, stat) => stat === SUM ? [0, 1, 2].every(i => r[7][i] !== null) : r[7][state.index.stats.indexOf(stat)] !== null;
/* Error against the season average, with an interval computed by game: lines of one game are linked. */
function labScore(rows) {
  const own = average(rows.map(x => Math.abs(x.mean - x.real))), usual = average(rows.map(x => Math.abs(x.usual - x.real))), gap = own - usual, games = {};
  for (const x of rows) { const g = games[x.r[0]] ||= [0, 0]; g[0] += Math.abs(x.mean - x.real) - Math.abs(x.usual - x.real); g[1]++; }
  const all = Object.values(games), se = Math.sqrt(all.reduce((a, [sum, n]) => a + (sum - gap * n) ** 2, 0)) / rows.length;
  return {own, usual, gap, low: gap - 1.96 * se, high: gap + 1.96 * se, games: all.length, bias: average(rows.map(x => x.mean - x.real))};
}
function labTime(rows) {
  const first = rows.reduce((a, x) => x.day < a ? x.day : a, '9999'), step = Number(state.labSpan) && Number(state.labSpan) <= 30 ? 1 : 7, bins = {};
  for (const x of rows) (bins[Math.floor((Date.parse(x.day) - Date.parse(first)) / 864e5 / step)] ||= []).push(x);
  const points = Object.entries(bins).map(([k, list]) => ({day: shiftDay(first, k * step), n: list.length, own: average(list.map(x => Math.abs(x.mean - x.real))), usual: average(list.map(x => Math.abs(x.usual - x.real)))}));
  if (points.length < 2) return '<p class="soft" style="margin-top:12px">Il faut au moins deux périodes pour tracer une courbe.</p>';
  const top = Math.max(...points.map(p => Math.max(p.own, p.usual))) * 1.1, bottom = Math.min(...points.map(p => Math.min(p.own, p.usual))) * .85;
  const px = i => 40 + i / (points.length - 1) * 540, py = v => 200 - (v - bottom) / (top - bottom) * 180, path = key => points.map((p, i) => `${i ? 'L' : 'M'}${px(i).toFixed(1)} ${py(p[key]).toFixed(1)}`).join('');
  const date = d => zurich(d + 'T12:00:00Z', {day: 'numeric', month: 'short'});
  return `<svg class="plot" viewBox="0 0 600 232" role="img" aria-label="Erreur de Jupiter et de la moyenne de saison au fil du temps">${[bottom, (top + bottom) / 2, top].map(v => `<path d="M40 ${py(v)}H580" stroke="#dfe5ee"/><text x="34" y="${py(v) + 4}" text-anchor="end">${num(v)}</text>`).join('')}
    <path d="${path('usual')}" fill="none" stroke="#8590a5" stroke-width="2" stroke-dasharray="5 5"/><path d="${path('own')}" fill="none" stroke="#d9a14a" stroke-width="3" stroke-linejoin="round"/>
    ${points.map((p, i) => `<circle cx="${px(i).toFixed(1)}" cy="${py(p.own).toFixed(1)}" r="4" fill="#d9a14a"/><rect x="${(px(i) - 270 / points.length).toFixed(1)}" y="10" width="${(540 / points.length).toFixed(1)}" height="200" fill="transparent"${tip(step === 7 ? `Semaine du ${date(p.day)}` : date(p.day), [['Erreur de Jupiter', num(p.own, 2)], ['Moyenne de saison', num(p.usual, 2)], ['Pronostics', p.n]])}/>`).join('')}
    <text x="40" y="226">${date(points[0].day)}</text><text x="580" y="226" text-anchor="end">${date(points[points.length - 1].day)}</text></svg>`;
}
function labSpread(rows) {
  const errors = rows.map(x => x.real - x.mean), sorted = [...errors].map(Math.abs).sort((a, b) => a - b), wide = Math.max(1, Math.ceil(sorted[Math.floor(sorted.length * .97)] || 1)), size = Math.max(1, Math.ceil(wide * 2 / 21)), half = Math.ceil(wide / size);
  const bins = Array(half * 2 + 1).fill(0);
  for (const e of errors) bins[Math.max(0, Math.min(half * 2, Math.round(e / size) + half))]++;
  const most = Math.max(...bins);
  return `<div class="hist" role="img" aria-label="Répartition des écarts entre le réel et la prévision">${bins.map((n, i) => { const at = (i - half) * size; return `<span${tip(at === 0 ? 'Pile sur la prévision' : `${signed(at, 0)} ${STAT[state.labStat][1]}`, [['Pronostics', n], ['Part', pct(n / rows.length)]], at > 0 ? 'Mieux que prévu' : at < 0 ? 'Moins bien que prévu' : '')}><i class="${at > 0 ? 'up' : at < 0 ? 'down' : ''}" style="height:${(n / most * 100).toFixed(1)}%"></i></span>`; }).join('')}</div>
    <div class="axis small soft"><span>${signed(-half * size, 0)} et moins</span><span>pile</span><span>+${half * size} et plus</span></div>`;
}
function labChances(rows) {
  const bins = {}, kind = state.labKind, stat = state.labStat;
  for (const x of rows) {
    const line = Math.floor(x.usual) + .5, chance = O.over(state.index.odds, kind, stat, x.mean, line, 'base');
    if (chance === null) continue;
    const b = bins[Math.min(9, Math.floor(chance * 10))] ||= [0, 0, 0]; b[0] += chance; b[1] += x.real > line; b[2]++;
  }
  const points = Object.values(bins).filter(b => b[2] >= 15).map(b => [b[0] / b[2], b[1] / b[2], b[2]]);
  return points.length > 1 ? calibration(points) : '<p class="soft" style="margin-top:12px">Pas assez de cas avec ce filtre.</p>';
}
function calibration(points) {
  const at = v => 34 + v * 250, up = v => 264 - v * 250, most = Math.max(...points.map(p => p[2]));
  return `<svg class="plot" viewBox="0 0 300 296" style="max-width:340px" role="img" aria-label="Chances annoncées et résultats observés"><path d="M34 264H284M34 264V14" stroke="#dfe5ee" fill="none"/><path d="M34 264L284 14" stroke="#8590a5" stroke-dasharray="4 5"/>
    ${[0, .5, 1].map(v => `<text x="${at(v)}" y="282" text-anchor="middle">${v * 100} %</text><text x="28" y="${up(v) + 4}" text-anchor="end">${v * 100}</text>`).join('')}
    ${points.map(p => `<circle cx="${at(p[0]).toFixed(1)}" cy="${up(p[1]).toFixed(1)}" r="${(4 + 9 * Math.sqrt(p[2] / most)).toFixed(1)}" fill="#d9a14a" stroke="#161d33"${tip(`Annoncé ${pct(p[0])}`, [['Arrivé', pct(p[1])], ['Cas', p[2]]])}/>`).join('')}</svg>`;
}
function labRanking(rows, lab) {
  const teams = state.labKind === 'team', people = {};
  for (const x of rows) (people[teams ? x.r[2] : x.r[1]] ||= []).push(x);
  const list = Object.entries(people).filter(([, l]) => l.length >= 8).map(([id, l]) => ({id, n: l.length, code: l[l.length - 1].r[2], by: average(l.map(x => x.real - x.mean)), own: average(l.map(x => Math.abs(x.mean - x.real)))}));
  if (list.length < 3) return '<p class="soft" style="margin-top:12px">Il faut au moins trois noms avec huit matchs chacun.</p>';
  const under = state.labSide === 'under', shown = list.sort((a, b) => under ? b.by - a.by : a.by - b.by).slice(0, 8).filter(p => under ? p.by > 0 : p.by < 0), max = Math.max(...shown.map(p => Math.abs(p.by)), .1);
  return `<div class="leads wide">${shown.map(p => `<button type="button" class="lead-row" data-pick="${teams ? 'labTeam' : 'labWho'}:${esc(p.id)}"${tip(teams ? team(p.id) : lab.names[p.id], [['Écart moyen', signed(p.by, 2)], ['Erreur moyenne', num(p.own, 2)], ['Matchs', p.n]], 'Clique pour ne voir que lui')}><b>${esc(teams ? team(p.id) : lab.names[p.id])} <span class="soft small">${esc(p.code)}</span></b><span class="num side-${under ? 'over' : 'under'}">${signed(p.by)}</span><div class="track"><i style="width:${(Math.abs(p.by) / max * 100).toFixed(1)}%;background:var(--${under ? 'over' : 'under'})"></i></div></button>`).join('')}</div>`;
}
/* The cloud: one dot per forecast, on a canvas because there can be thousands. */
let cloud = null;
function drawCloud() {
  const canvas = $('#cloud');
  if (!canvas || !cloud?.rows.length) return;
  const w = canvas.clientWidth, h = canvas.clientHeight, ratio = devicePixelRatio || 1, g = canvas.getContext('2d'), {rows} = cloud;
  canvas.width = w * ratio; canvas.height = h * ratio; g.scale(ratio, ratio);
  const values = rows.flatMap(x => [x.mean, x.real]), floor = state.labKind === 'team' ? values.reduce((a, b) => Math.min(a, b)) : 0, top = values.reduce((a, b) => Math.max(a, b));
  const step = [1, 2, 5, 10, 20, 25, 50].find(k => (top - floor) / k <= 6) || 100, low = Math.floor(floor / step) * step, high = Math.ceil(top / step) * step;
  const px = v => 38 + (v - low) / (high - low || 1) * (w - 50), py = v => h - 28 - (v - low) / (high - low || 1) * (h - 40);
  g.font = '500 11px Archivo,sans-serif'; g.fillStyle = '#56627a'; g.strokeStyle = '#dfe5ee';
  for (let v = low; v <= high; v += step) { g.beginPath(); g.moveTo(38, py(v)); g.lineTo(w - 12, py(v)); g.stroke(); g.textAlign = 'right'; g.fillText(Math.round(v), 32, py(v) + 4); g.textAlign = 'center'; g.fillText(Math.round(v), px(v), h - 10); }
  g.strokeStyle = '#8590a5'; g.setLineDash([4, 5]); g.beginPath(); g.moveTo(px(low), py(low)); g.lineTo(px(high), py(high)); g.stroke(); g.setLineDash([]);
  const size = rows.length > 1200 ? 2.2 : rows.length > 200 ? 3 : 4.5;
  g.globalAlpha = rows.length > 1200 ? .35 : .6;
  cloud.at = rows.map(x => { const p = [px(x.mean), py(x.real), x]; g.fillStyle = x.real >= x.mean ? '#2c5aa0' : '#a8512f'; g.beginPath(); g.arc(p[0], p[1], size, 0, 7); g.fill(); return p; });
  g.globalAlpha = 1;
}
function cloudAt(canvas, event) {
  const box = canvas.getBoundingClientRect(), x = event.clientX - box.left, y = event.clientY - box.top;
  let best = null, near = 200;
  for (const p of cloud?.at || []) { const far = (p[0] - x) ** 2 + (p[1] - y) ** 2; if (far < near) { near = far; best = p[2]; } }
  if (!best) return null;
  const r = best.r, name = state.labKind === 'team' ? team(r[2]) : state.lab.data.names[r[1]];
  return [`${name} contre ${team(r[3])}`, [['Prévu', num(best.mean)], ['Réel', best.real], ['Moyenne de saison', num(best.usual)], ...(r.length > 8 ? [['Minutes', `${r[10]} (prévu ${num(r[8], 0)})`]] : []), ['Date', zurich(best.day + 'T12:00:00Z', {day: 'numeric', month: 'long'})]], r[4] ? 'Prévision enregistrée avant le match' : 'Prévision recalculée'];
}
/* Everything Jupiter said, night after night (jupiter/daily.py), not only what Coach picked. */
const BETS = {props: 'Joueurs', defense: 'Interceptions, contres', team: 'Points d\'équipe', total: 'Total du match', winner: 'Vainqueur', spread: 'Écart'};
function dailyLab(told) {
  if (!told?.all) return '';
  const nights = [...told.nights].reverse(), now = nights.find(n => n.day === state.night) || told.all, m = now.market, p = now.forecasts.player, t = now.forecasts.team;
  const figures = p.figures + t.figures, closer = p.closer + t.closer, farther = p.farther + t.farther, big = v => v.toLocaleString('fr-CH'), gain = v => `${signed(v * 100)}\u00a0c`;
  const days = nights.slice(0, 7).map(n => [n.day, zurich(n.day + 'T12:00:00Z', {day: 'numeric', month: 'short'})]);
  const table = (heads, rows) => `<div class="scroll" style="margin-top:8px"><table class="faceoff ways moodtable four"><thead><tr><th></th>${heads.map(h => `<th>${h}</th>`).join('')}</tr></thead><tbody>${rows.join('')}</tbody></table></div>`;
  const errors = f => table(['Erreur Jupiter', 'Erreur moyenne de saison', 'Jupiter plus proche'], Object.entries(f.stats).map(([k, s]) => `<tr><td>${STAT[k][0]}</td><td class="${s.own < s.usual ? 'winner' : ''}">${num(s.own, 2)}</td><td>${num(s.usual, 2)}</td><td>${s.closer} / ${s.figures}</td></tr>`));
  const bet = (name, b, strong) => b ? `<tr class="${strong ? 'mine' : ''}"><td>${name}</td><td>${b.won} / ${b.lines}</td><td>${pct(b.price)}</td><td class="${b.gain > 0 ? 'winner' : ''}">${gain(b.gain)}</td></tr>` : '';
  const heads = ['Gagnés', 'À gagner pour être à l\'équilibre', 'Gain par part d\'un dollar'], sure = m.all && m.all.games > 1 ? (m.all.gain_95[0] > 0 ? 'Gain net à 95 %.' : m.all.gain_95[1] < 0 ? 'Perte nette à 95 %.' : 'Le hasard peut encore tout expliquer.') : '';
  return `<section class="panel" style="margin-bottom:var(--gap)"><h2>Jupiter, tout compris</h2><p class="small soft">Tout ce que Jupiter a annoncé avant les matchs, pas seulement les choix de Coach. Mis à jour quand les matchs sont finis.</p>
    <div style="margin-top:12px">${pick('night', [['all', 'Tous les soirs'], ...days], 'Soirée')}</div>
    <div class="verdict"><div><b class="num">${now.winners} / ${now.games}</b>vainqueurs trouvés</div><div><b class="num">${big(figures)}</b>chiffres prévus et vérifiés</div><div><b class="num">${closer} contre ${farther}</b>fois plus proche, ou plus loin, que la moyenne de saison</div><div><b class="num">${m.all ? `${m.all.won} / ${m.all.lines}` : '–'}</b>${m.all ? `paris gagnés en suivant tout Jupiter, ${gain(m.all.gain)} par part` : 'aucun prix enregistré ce soir-là'}</div></div>
    ${m.all ? `<h3 style="margin-top:22px">Coach trie-t-il bien ?</h3><p class="small soft">Un pari par joueur ou équipe et par statistique, du côté préféré par Jupiter, au premier prix enregistré, frais compris. ${sure}</p>${table(heads, [bet('Tout Jupiter', m.all, true), bet('Choix de Coach', m.coach), bet('Laissés par Coach', m.left)])}
    <h3 style="margin-top:22px">Tout Jupiter, par type de pari</h3>${table(heads, Object.keys(BETS).map(k => bet(BETS[k], m.groups[k])))}` : ''}
    <details style="margin-top:18px"><summary>Joueurs : toutes les statistiques</summary>${errors(p)}<p class="small soft">${now.absent ? `${plural(now.absent, 'joueur prévu n\'a pas joué', 'joueurs prévus n\'ont pas joué')} : ils ne comptent pas.` : ''}</p></details>
    <details style="margin-top:10px"><summary>Équipes : toutes les statistiques</summary>${errors(t)}<p class="small soft">${now.games ? `Erreur moyenne sur le total d'un match : ${num(now.total_error)} points. Sur l'écart : ${num(now.margin_error)}.` : ''}</p></details>
    <p class="small soft" style="margin-top:14px">Paris fictifs. Une seule soirée ne prouve rien.</p></section>`;
}
async function pageLab() {
  const lab = await loadLab(), daily = await loadDaily(), r = state.index.results, d = state.index.data, trust = r.confidence || {}, status = r.announced_status || {}, word = {COLLECTING: 'En collecte', NOT_PROVEN: 'Non prouvé', PROVEN: 'Prouvé'};
  if (state.labKind === 'team') { state.labWho = ''; if (state.labStat === SUM) state.labStat = 'points'; }
  const rows = lab ? labRows(lab) : [], s = rows.length ? labScore(rows) : null, live = rows.filter(x => x.r[4]).length, codes = Object.keys(TEAMS).sort((a, b) => team(a).localeCompare(team(b)));
  cloud = {rows, at: []};
  const stats = Object.entries(STAT).filter(([k]) => state.labKind === 'player' || k !== SUM).map(([k, v]) => [k, v[0]]);
  const verdict = s && (s.high < 0 ? ['Mieux que la moyenne', 'yes'] : s.low > 0 ? ['Moins bien que la moyenne', 'no'] : ['Pas de différence nette', '']);
  const age = t => { const m = Math.round((Date.now() - Date.parse(t)) / 6e4); return m < 60 ? `il y a ${Math.max(0, m)} min` : m < 2880 ? `il y a ${Math.round(m / 60)} h` : `il y a ${Math.round(m / 1440)} jours`; };
  return `<h1>Statistic Lab</h1><p class="lead">Tous les pronostics de la saison face à la réalité. Choisis ce que tu veux regarder, puis pointe les graphiques.</p>
    ${dailyLab(daily)}
    <section class="panel controls">${pick('labKind', [['player', 'Joueurs'], ['team', 'Équipes']], 'Joueurs ou équipes')}${pick('labStat', stats, 'Statistique')}
      <div class="tools">${pick('labSpan', [['0', 'Saison'], ['30', '30 jours'], ['7', '7 jours']], 'Période')}<select data-set="labTeam" aria-label="Équipe"><option value="">Toutes les équipes</option>${codes.map(c => `<option value="${c}" ${state.labTeam === c ? 'selected' : ''}>${esc(team(c))}</option>`).join('')}</select>
      ${state.labKind === 'player' && lab ? `<input id="labFind" list="labNames" type="search" placeholder="Chercher un joueur" value="${esc(lab.names[state.labWho] || '')}" aria-label="Chercher un joueur"><datalist id="labNames">${Object.values(lab.names).sort().map(n => `<option value="${esc(n)}">`).join('')}</datalist>` : ''}
      ${state.labWho || state.labTeam ? '<button type="button" class="link" data-reset="1">Tout revoir</button>' : ''}</div></section>
    ${s ? `<section class="panel"><div class="verdict"><div${tip('Erreur moyenne', [['Jupiter', num(s.own, 2)], ['Moyenne de saison', num(s.usual, 2)]], 'Écart moyen entre la prévision et le réel')}><b class="num">${num(s.own, 2)}</b>erreur moyenne de Jupiter</div><div><b class="num">${num(s.usual, 2)}</b>erreur de la moyenne de saison</div><div${tip('Jupiter face à la moyenne', [['Différence', signed(s.gap, 2)], ['À 95 %', `${signed(s.low, 2)} à ${signed(s.high, 2)}`]], 'Négatif : Jupiter se trompe moins')}><b class="${verdict[1] ? 'side-' + (verdict[1] === 'yes' ? 'good' : 'under') : ''}">${verdict[0]}</b>différence ${signed(s.gap, 2)}</div><div><b class="num">${rows.length.toLocaleString('fr-CH')}</b>pronostics, ${s.games} matchs</div></div></section>
    <div class="two even" style="margin-top:var(--gap)"><section class="panel"><h2>Prévu et réel</h2><p class="small soft">Un point par pronostic. De gauche à droite : le prévu. De bas en haut : le réel. Bleu : au-dessus de la prévision.</p><canvas id="cloud" role="img" aria-label="Nuage de points, prévision et résultat"></canvas></section>
    <section class="panel"><h2>L'erreur au fil du temps</h2><p class="small soft">Trait doré : Jupiter. Pointillé : la moyenne de saison. Plus bas, c'est mieux.</p>${labTime(rows)}</section>
    <section class="panel"><h2>De combien il se trompe</h2><p class="small soft">Au centre, la prévision était juste. À droite, le résultat était plus haut.</p>${labSpread(rows)}</section>
    <section class="panel"><h2>Les chances sont-elles justes ?</h2><p class="small soft">Sur la diagonale, ce qui est annoncé arrive aussi souvent que prévu.</p>${labChances(rows)}</section></div>
    ${state.labWho ? '' : `<section class="panel" style="margin-top:var(--gap)"><h2>Qui surprend Jupiter</h2>${pick('labSide', [['under', 'Font mieux que prévu'], ['over', 'Font moins bien']], 'Sens')}${labRanking(rows, lab)}</section>`}
    <p class="small soft" style="margin:12px 2px">${live ? `${live} pronostics enregistrés avant le match, ${rows.length - live} recalculés.` : 'Pronostics recalculés avec les seules données connues avant chaque match. Les premiers enregistrés en direct arrivent après les matchs de cette nuit.'}</p>` : `<p class="empty">${lab ? 'Aucun pronostic avec ces filtres.' : 'Le laboratoire se remplit à la prochaine mise à jour des données.'}</p>`}
    ${moodLab(state.coach?.intuitions)}
    ${ultimateLab(state.coach?.intuitions, state.ultimate)}
    <h2 style="margin:30px 2px 12px">Les preuves officielles</h2>
    <div class="two"><section class="panel"><h2>En direct, depuis le 30 décembre</h2><p class="small soft">Seules ces mesures comptent pour les verdicts. Les seuils ont été fixés avant.</p>${proof()}</section>
    <section class="panel"><h2>D'où viennent les données</h2><div class="flows">${(state.index.sources || []).map(([name, at]) => `<div><span>${esc(name)}</span><b>${at ? age(at) : '–'}</b></div>`).join('')}<div><span>Matchs de la saison</span><b>${d.games_complete} / ${d.games_expected}</b></div><div><span>Lignes de joueurs</span><b>${Number(d.played_rows || 0).toLocaleString('fr-CH')}</b></div><div><span>Écarts avec les totaux officiels</span><b>${d.differences} sur ${Number(d.comparisons || 0).toLocaleString('fr-CH')}</b></div></div></section></div>
    ${trials()}
    <details class="panel"><summary>Note de confiance par statistique</summary><p class="small soft">Part de l'écart avec le marché que Jupiter a le droit de croire. Elle quitte 0 % après 200 matchs et une preuve à 95 %.</p>
      ${Object.keys(trust).length ? `<div class="scroll"><table><thead><tr><th>Pronostic</th><th>Matchs</th><th>État</th><th>Confiance</th></tr></thead><tbody>${Object.entries(trust).map(([k, v]) => { const [kind, n] = k.split('.'); return `<tr><td>${esc(STAT[n][0])}, ${kind === 'team' ? 'équipes' : 'joueurs'}</td><td>${v.games} / ${v.games_required}</td><td>${word[v.status]}</td><td><b>${pct(v.trust)}</b></td></tr>`; }).join('')}</tbody></table></div>` : '<p style="margin-top:12px">Premiers prix en cours de collecte. Confiance : <b>0 %</b> partout.</p>'}</details>
    <details class="panel"><summary>Joueurs annoncés incertains</summary><p class="small soft">Jupiter suppose qu'ils jouent une fois sur deux. Voici la réalité.</p>${Object.keys(status).length ? `<div class="scroll"><table><thead><tr><th>Annonce</th><th>Joueurs</th><th>Ont joué</th></tr></thead><tbody>${Object.entries(status).map(([k, v]) => `<tr><td>${{'Day-To-Day': 'Incertain', Out: 'Absent', NOT_LISTED: 'Rien annoncé', UNKNOWN: 'Rapport manquant'}[k] || esc(k)}</td><td>${v.forecasts}</td><td>${pct(v.played / v.forecasts)}</td></tr>`).join('')}</tbody></table></div>` : '<p style="margin-top:12px">Les premiers matchs seront comptés demain matin.</p>'}</details>`;
}

/* ---------- navigation ---------- */
const PAGES = {'': ['games', pageGames], direct: ['live', pageLive], coach: ['coach', pageCoach], joueurs: ['players', pagePlayers], luna: ['luna', pageLuna], marche: ['market', pageMarket], journal: ['journal', pageJournal], resultats: ['journal', pageJournal], fiabilite: ['trust', pageLab], lab: ['trust', pageLab]};
let turn = 0;
async function render({top = false} = {}) {
  const mine = ++turn, [name, id] = location.hash.replace(/^#\/?/, '').split('/'), main = $('#main');
  freshness();
  const page = name === 'match' ? 'games' : (PAGES[name] || PAGES[''])[0];
  document.querySelectorAll('.nav a').forEach(a => a.dataset.page === page ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
  if (!state.index) {
    main.innerHTML = state.error ? '<h1>Les données ne répondent pas</h1><p class="lead">Vérifie ta connexion, puis touche le bouton en haut à droite pour réessayer.</p>' : '<p class="empty">Chargement des matchs…</p>';
    return;
  }
  const html = await (name === 'match' ? pageMatch(id) : (PAGES[name] || PAGES[''])[1]());
  if (mine !== turn) return;
  const field = document.activeElement, focus = field && main.contains(field) ? field.id || ['data-line', 'data-open', 'data-tab', 'data-day', 'data-luna', 'data-set', 'data-flag', 'data-pick', 'data-again'].map(k => field.hasAttribute(k) ? `[${k}="${CSS.escape(field.getAttribute(k))}"]${field.getAttribute('aria-label') ? `[aria-label="${CSS.escape(field.getAttribute('aria-label'))}"]` : ''}` : '').find(Boolean) : null;
  const caret = field?.selectionStart, scroll = main.querySelector('.tabs .pick')?.scrollLeft || 0;
  hideTip();
  const rails = [...main.querySelectorAll('.pick')].map(p => p.scrollLeft);
  main.innerHTML = html;
  if (!top) main.querySelectorAll('.pick').forEach((p, i) => { p.scrollLeft = rails[i] || 0; });
  drawCloud();
  const strip = main.querySelector('.tabs .pick');
  if (strip) {
    strip.scrollLeft = scroll;
    const on = strip.querySelector('[aria-selected=true]');
    if (on && (on.offsetLeft < strip.scrollLeft || on.offsetLeft + on.offsetWidth > strip.scrollLeft + strip.clientWidth)) strip.scrollLeft = on.offsetLeft - 20;
  }
  if (focus) {
    const next = focus[0] === '[' ? main.querySelector(focus) : document.getElementById(focus);
    next?.focus({preventScroll: true});
    if (next?.type === 'search') next.setSelectionRange(caret, caret);
  }
  if (top) { scrollTo(0, 0); main.focus({preventScroll: true}); }
}
function freshness() {
  const dot = $('#freshDot'), text = $('#freshText');
  if (!state.index) { dot.className = state.error ? 'down' : ''; text.textContent = state.error ? 'Réessayer' : 'Chargement'; return; }
  const minutes = Math.max(0, Math.round((Date.now() - Date.parse(state.index.generated_at)) / 6e4));
  dot.className = state.error ? 'down' : minutes <= 120 ? 'ok' : 'old';
  text.textContent = state.error ? 'Hors ligne' : minutes < 60 ? `Mis à jour il y a ${minutes} min` : `Mis à jour il y a ${Math.round(minutes / 60)} h`;
}
document.addEventListener('click', event => {
  const hit = event.target.closest('[data-line],[data-open],[data-tab],[data-day],[data-luna],[data-pick],[data-again],[data-reset],[data-autopsy],[data-goto]');
  if (!hit) return;
  const d = hit.dataset;
  if (d.autopsy) { [state.journalGame, state.journalDay] = d.autopsy.split('|'); state.journalTab = 'why'; return; }
  if (d.goto) { state.tab = d.goto; return; }
  if (d.line) state.lines[d.line] = Number(d.to);
  else if (d.open) state.open.has(d.open) ? state.open.delete(d.open) : state.open.add(d.open);
  else if (d.tab) {
    state.tab = d.tab;
    render().then(() => { const tabs = $('.tabs'); if (tabs && tabs.getBoundingClientRect().top <= 70) scrollTo(0, tabs.offsetTop - 60); });
    return;
  }
  else if (d.day) state.day = d.day;
  else if (d.luna) state.luna = d.luna === '1';
  else if (d.again) state.replayed++;
  else if (d.reset) { state.labWho = ''; state.labTeam = ''; }
  else if (d.pick) { const at = d.pick.indexOf(':'); state[d.pick.slice(0, at)] = d.pick.slice(at + 1); }
  render();
});
/* ---------- bubble ---------- */
const bubble = $('#tip');
function hideTip() { bubble.hidden = true; }
function fillTip([title, rows, note], x, y) {
  bubble.innerHTML = `<b>${esc(title)}</b>${rows.map(r => `<div><span>${esc(r[0])}</span><strong class="num">${esc(r[1])}</strong></div>`).join('')}${note ? `<p>${esc(note)}</p>` : ''}`;
  bubble.hidden = false;
  const w = bubble.offsetWidth, h = bubble.offsetHeight, left = x + 16 + w > innerWidth - 8 ? x - w - 16 : x + 16;
  bubble.style.left = Math.max(8, Math.min(innerWidth - w - 8, left)) + 'px';
  bubble.style.top = Math.max(8, y - h - 14 > 70 ? y - h - 14 : Math.min(innerHeight - h - 8, y + 20)) + 'px';
}
function pointed(event) {
  const cloud = event.target.closest?.('#cloud');
  if (cloud) { const hit = cloudAt(cloud, event); return hit ? fillTip(hit, event.clientX, event.clientY) : hideTip(); }
  const target = event.target.closest?.('[data-tip]');
  if (target) fillTip(JSON.parse(target.dataset.tip), event.clientX, event.clientY); else hideTip();
}
document.addEventListener('pointermove', event => { if (event.pointerType !== 'touch') pointed(event); });
document.addEventListener('pointerdown', event => { if (event.pointerType === 'touch') pointed(event); });
document.addEventListener('focusin', event => {
  if (!event.target.matches?.('[data-tip]:focus-visible')) return;
  const box = event.target.getBoundingClientRect(); fillTip(JSON.parse(event.target.dataset.tip), box.left + 20, box.top);
});
addEventListener('scroll', hideTip, {passive: true});
document.documentElement.addEventListener('pointerleave', hideTip);
addEventListener('resize', () => drawCloud());
document.addEventListener('change', event => {
  const d = event.target.dataset;
  if (event.target.id === 'labFind') { const hit = Object.entries(state.lab?.data.names || {}).find(([, n]) => n === event.target.value); state.labWho = hit ? hit[0] : ''; if (hit) { state.labKind = 'player'; state.labTeam = ''; } }
  else if (d.set) state[d.set] = event.target.value;
  else if (d.flag) state[d.flag] = event.target.checked;
  else return;
  render();
});
document.addEventListener('input', event => { if (event.target.id === 'search') { state.search = event.target.value; render(); } });
$('#refresh').addEventListener('click', async () => { $('#freshText').textContent = 'Mise à jour'; await update(); $('#live').textContent = 'Données actualisées'; });
let last = location.hash;
addEventListener('hashchange', () => {
  const [name] = location.hash.replace(/^#\/?/, '').split('/');
  if (last.startsWith('#/match') === false && name === 'match' && !['summary'].includes(state.tab) && !document.activeElement?.dataset?.goto) state.tab = 'summary';
  last = location.hash; state.open.clear(); state.team = ''; render({top: true}); liveTick();
});
async function update() { await loadIndex(); await loadScores(); await render(); }
render(); update().then(liveTick);
setInterval(liveTick, 5000); setInterval(liveClock, 1000);
document.addEventListener('visibilitychange', liveTick);
setInterval(() => { if (!document.hidden) update(); }, 120000);
setInterval(async () => { if (!document.hidden && state.index && Object.values(state.live).some(g => !g.over)) { await loadScores(); render(); } }, 30000);
document.addEventListener('visibilitychange', () => { if (!document.hidden) update(); });
if ('serviceWorker' in navigator && !LOCAL) navigator.serviceWorker.register('sw.js').catch(() => {});
