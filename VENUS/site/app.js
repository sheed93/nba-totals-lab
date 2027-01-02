'use strict';
/* Venus site: same look and same habits as Jupiter's. Reads the files written by vcoach/publish.py on the data branch. No figure is invented here. */
const LOCAL = ['localhost', '127.0.0.1'].includes(location.hostname);
const DATA = LOCAL ? 'data/' : 'https://raw.githubusercontent.com/sheed93/nba-totals-lab/data/data/venus/site/';
const RELAY = 'https://nba-totals-lab-preview.vercel.app/api/live?', ESPN = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/';
const liveJSON = (short, full) => getJSON(RELAY + short, 7000).catch(() => getJSON(ESPN + full, 7000));
const L = window.JupiterLive;
const TEAMS = {
  ATL: ['Hawks', '#c8102e'], BOS: ['Celtics', '#007a33'], BKN: ['Nets', '#2b2b2b'], CHA: ['Hornets', '#1d1160'], CHI: ['Bulls', '#b3112e'],
  CLE: ['Cavaliers', '#6f263d'], DAL: ['Mavericks', '#00538c'], DEN: ['Nuggets', '#0e2240'], DET: ['Pistons', '#1d42ba'], GSW: ['Warriors', '#1d428a'],
  HOU: ['Rockets', '#ba0c2f'], IND: ['Pacers', '#002d62'], LAC: ['Clippers', '#12173f'], LAL: ['Lakers', '#552583'], MEM: ['Grizzlies', '#42588f'],
  MIA: ['Heat', '#98002e'], MIL: ['Bucks', '#00471b'], MIN: ['Timberwolves', '#0c2340'], NOP: ['Pelicans', '#0c2340'], NYK: ['Knicks', '#0061a8'],
  OKC: ['Thunder', '#0072b5'], ORL: ['Magic', '#0067a8'], PHI: ['76ers', '#00559b'], PHX: ['Suns', '#3d2280'], POR: ['Trail Blazers', '#b81d24'],
  SAC: ['Kings', '#5a2d81'], SAS: ['Spurs', '#4a5358'], TOR: ['Raptors', '#b3123a'], UTA: ['Jazz', '#3b2a6e'], WAS: ['Wizards', '#002b5c']};
const STAT = {points: ['Points', 'points']};
const state = {index: null, coach: null, ultimate: null, teams: null, bridge: null, study: null, games: null, learn: null, live: {}, boxes: {}, error: null, day: '', home: '', lines: {}, open: new Set(), mood: 'balanced', rubric: 'all', liveAt: 0, liveLost: false, luna: '1', bilan: 'perf', era: 'said', journalDay: '', labSignal: 'all', labSpan: 'all', labSide: 'all', labLuna: 'all'};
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
async function getJSON(url, timeout = 12000) {
  const stop = new AbortController(), timer = setTimeout(() => stop.abort(), timeout);
  try {
    const answer = await fetch(url, {cache: 'no-store', signal: stop.signal});
    if (!answer.ok) throw Error('HTTP ' + answer.status);
    return await answer.json();
  } finally { clearTimeout(timer); }
}
async function loadIndex() {
  try { state.index = await getJSON(DATA + 'index.json?t=' + Date.now()); state.error = null; } catch (error) { state.error = error; }
  await Promise.all(['coach', 'ultimate', 'teams', 'bridge', 'games', 'learn'].map(async name => { state[name] = await getJSON(DATA + name + '.json?t=' + Date.now()).catch(() => state[name]); }));
  state.study ||= await getJSON('study.json').catch(() => null);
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
const allGames = () => (state.index?.days || []).flatMap(d => d.games.map(g => ({...g, day: d.day})));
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
const MARKS = {Réel: 'var(--good)', Vénus: 'var(--ochre)', Jupiter: 'var(--over)', Marché: 'var(--ink)', Pont: '#7a4fa3'};
const legend = names => `<p class="legend small">${names.map(n => `<span><i style="background:${MARKS[n]}"></i>${n}</span>`).join('')}</p>`;
function dots(marks, title, [low, high], unit = '') {
  const at = v => (Math.max(0, Math.min(1, (v - low) / (high - low))) * 100).toFixed(1);
  return `<div class="dots"${tip(title, marks.map(m => [m[0], num(m[1]) + unit]))} role="img" aria-label="${esc(title + ' : ' + marks.map(m => m[0] + ' ' + num(m[1]) + unit).join(', '))}">${marks.map(m => `<i class="${m[0] === 'Réel' ? 'real' : ''}" style="left:${at(m[1])}%;background:${MARKS[m[0]]}"></i>`).join('')}</div>`;
}
const sumOf = g => g.score[0] + g.score[1];
const sideOf = (total, line) => total > line ? 'plus' : 'moins';
const mark = (good, text) => `<span class="mark ${good ? 'yes' : 'no'}">${good ? '✓' : '✗'} ${esc(text)}</span>`;
function meter(value, usual, max, tint) {
  const at = v => Math.max(0, Math.min(100, v / max * 100)).toFixed(1);
  return `<div class="track"><i style="width:${at(value)}%;background:${tint}"></i>${ok(usual) ? `<u style="left:${at(usual)}%"></u>` : ''}</div>`;
}
const shiftDay = (day, n) => new Date(Date.parse(day + 'T12:00:00Z') + n * 864e5).toISOString().slice(0, 10);
/* ---------- chances: a normal curve around Venus's forecast ---------- */
function cdf(z) {
  const t = 1 / (1 + .2316419 * Math.abs(z)), d = .3989423 * Math.exp(-z * z / 2), p = d * t * (.3193815 + t * (-.3565638 + t * (1.781478 + t * (-1.821256 + t * 1.330274))));
  return z > 0 ? 1 - p : p;
}
const above = (mean, line, wide) => 1 - cdf((line - mean) / wide);
/* A line at 86 % is not where the market sees the total: turn line and price into the total it expects. */
function expected(line, price) {
  if (!ok(line) || !ok(price) || price <= .03 || price >= .97) return ok(line) ? line : null;
  let low = -3, high = 3;
  for (let i = 0; i < 40; i++) { const mid = (low + high) / 2; cdf(mid) < price ? low = mid : high = mid; }
  return line + low * state.index.deviation[0];
}
const marketOf = g => { const l = g.status === 'FINAL' ? null : lineOf(g.id, 'total')[0]; return l ? expected(l.line, l.market) : expected(g.line, ok(g.over) ? g.over / 100 : null); };
const wideOf = group => state.index.deviation[group === 'total' ? 0 : 1];
const SIGNAL = {
  agree: ['Mémoires d\'accord', 'strong', 'Les deux mémoires de Vénus sont du même côté du marché, avec un écart modéré.'],
  apart: ['Mémoires divisées', 'light', 'La mémoire longue et la forme récente ne sont pas du même avis.'],
  far: ['Écart trop grand', '', 'Quand Vénus est très loin du marché, c\'est le marché qui avait raison jusqu\'ici.']};
const signalTag = kind => `<span class="tag ${SIGNAL[kind][1]}">${SIGNAL[kind][0]}</span>`;
const nameOf = g => `${team(g.away)} – ${team(g.home)}`;
const marksOf = g => [['Marché', marketOf(g)], ['Jupiter', g.jupiter?.total], ['Vénus', g.venus?.total], ['Réel', g.score ? sumOf(g) : null]].filter(m => ok(m[1]));
const upcoming = () => allGames().filter(g => g.status !== 'FINAL' && Date.parse(g.tipoff) > Date.now());
const lineOf = (id, group) => (state.coach?.board?.lines || []).filter(l => l.game_id === id && (!group || l.group === group));
const shown = g => ({...g, points: g.venus?.points || g.jupiter?.points || [null, null]});

/* ---------- the forecast on screen: with or without the absences ---------- */
const withLuna = () => state.luna === '1';
const lunaShare = g => (1 - state.index.mix[0]) * state.index.mix[1] * (g.venus?.luna || 0);  // what LUNA really weighs in the total
const totalOf = g => g.venus.total - (withLuna() ? 0 : lunaShare(g));
const pointsOf = g => g.venus.points.map(p => p - (withLuna() ? 0 : lunaShare(g) / 2));
const lineFor = g => (g.status === 'FINAL' ? null : lineOf(g.id, 'total')[0]?.line) ?? g.line ?? null;
/* A finished game comes from the register: what was written that day first, else today's formula. */
function fromRegister(r, era = 'said') {
  const v = r[era] || r.today || r.said;
  return v && {id: r.game, day: r.day, tipoff: r.tipoff, status: 'FINAL', home: r.home, away: r.away, score: r.score, venus: v, replayed: v !== r.said, line: r.line, over: ok(r.over) ? r.over * 100 : null, level: r.today?.level, jupiter: r.jupiter ? {points: r.jupiter, total: r.jupiter[0] + r.jupiter[1]} : null, rest: [], people: r.today?.people || [], out: [], register: r};
}
function matchById(id) {
  const r = state.games?.games.find(x => x.game === id), g = allGames().find(x => x.id === id);
  return r ? {...g, ...fromRegister(r)} : g;
}
const won = g => sideOf(g.venus.total, g.line) === sideOf(sumOf(g), g.line);

/* ---------- the gauge: red for less, blue for more ---------- */
function gaugeBar(over, small) {
  const no = Math.round((1 - over) * 100);
  return `<div class="gbar ${small ? 'small' : ''}" role="img" aria-label="Moins ${no} %, plus ${100 - no} %"><i style="width:${no}%">${small && no >= 12 ? no + '\u00a0%' : ''}</i><u style="width:${100 - no}%">${small && no <= 88 ? 100 - no + '\u00a0%' : ''}</u></div>`;
}
function gauge(mean, line, group, marks, actual = null) {
  const wide = wideOf(group), over = above(mean, line, wide), no = Math.round((1 - over) * 100), reach = Math.max(34, ...[line, actual, ...marks.map(m => m[1])].filter(ok).map(v => Math.abs(v - mean) + 5)), px = v => 300 + (v - mean) / reach * 290, y = v => 150 - Math.exp(-(((v - mean) / wide) ** 2) / 2) * 128;
  const area = (a, b) => { let d = `M${px(a).toFixed(1)} 150`; for (let i = 0; i <= 40; i++) { const v = a + (b - a) * i / 40; d += `L${px(v).toFixed(1)} ${y(v).toFixed(1)}`; } return d + `L${px(b).toFixed(1)} 150Z`; };
  return `<div class="gauge"><div class="gends"><span class="no"><b class="num">${no} %</b>moins de ${num(line)}</span><span class="yes"><b class="num">${100 - no} %</b>plus de ${num(line)}</span></div>${gaugeBar(over)}
    <svg class="gcurve" viewBox="0 0 600 176" role="img" aria-label="Où le total peut tomber"><path d="${area(mean - reach, line)}" class="no"/><path d="${area(line, mean + reach)}" class="yes"/><path d="M${px(line).toFixed(1)} 6V160" class="cut"/><path d="M4 150H596" class="floor"/>
      ${marks.map(m => `<circle cx="${px(m[1]).toFixed(1)}" cy="150" r="11" fill="${m[2]}"/>`).join('')}${ok(actual) ? `<circle cx="${px(actual).toFixed(1)}" cy="150" r="14" fill="var(--good)"/>` : ''}</svg>
    <div class="gmarks">${[['Ligne', line, null], ...marks, ...(ok(actual) ? [['Réel', actual, 'var(--good)']] : [])].map(m => `<span><small>${m[2] ? `<i style="background:${m[2]}"></i>` : '<i class="dash"></i>'}${m[0]}</small><b class="num">${m[0] === 'Réel' ? m[1] : num(m[1])}</b></span>`).join('')}</div></div>`;
}

/* ---------- Matchs ---------- */
function gameCard(g) {
  const final = g.status === 'FINAL', score = scoreOf(g), line = lineFor(g), choice = (state.coach?.board?.lines || []).find(l => l.game_id === g.id && l.backed && Date.parse(l.tipoff) > Date.now());
  const side = (code, i) => `<span class="gside">${tile(code)}<b>${esc(team(code))}</b><em class="num">${score ? score[i] : g.venus ? Math.round(pointsOf(g)[i]) : '–'}</em></span>`;
  const foot = !g.venus ? 'Pas encore de prévision' : final ? `Total ${sumOf(g)}, prévu ${num(g.venus.total, 0)} ${ok(g.line) ? mark(won(g), won(g) ? 'bon côté' : 'mauvais côté') : ''}` : `Vénus <b>${num(totalOf(g), 0)}</b>${ok(marketOf(g)) ? `, marché <b>${num(marketOf(g), 0)}</b>` : ', prix pas encore ouvert'}`;
  return `<a class="panel gcard" href="#/match/${esc(g.id)}"><div class="ghead">${gameTime(g)}${choice ? '<span class="tag strong">Choix de Coach</span>' : ''}</div>${side(g.away, 1)}${side(g.home, 0)}
    ${g.venus && ok(line) ? `<div class="gline small"><span class="side-no">Moins de ${num(line)}</span><span class="side-over">Plus</span></div>${gaugeBar(above(final ? g.venus.total : totalOf(g), line, wideOf('total')), true)}` : ''}<p class="small soft">${foot}</p></a>`;
}
async function pageGames() {
  const days = state.index.days.filter(d => d.day >= shiftDay(state.index.today, -1));
  if (!days.length) return '<h1>Aucun match au programme</h1><p class="lead">Les prochains matchs apparaissent ici 36 heures avant leur début.</p>';
  if (!days.some(d => d.day === state.day)) state.day = (days.find(d => d.day >= state.index.today) || days[days.length - 1]).day;
  const now = days.find(d => d.day === state.day), games = now.games.map(g => matchById(g.id));
  return `<h1>${plural(games.length, 'match')} ${dayName(now.day).toLowerCase().replace('nuit dernière', 'la nuit dernière')}</h1><p class="lead">Rouge : moins de points que la ligne. Bleu : plus. Touche un match pour comprendre.</p>
    <div class="pick days" role="group" aria-label="Jour">${days.map(d => `<button type="button" data-day="${d.day}" aria-pressed="${d === now}">${dayName(d.day)}</button>`).join('')}</div><div class="gcards">${games.map(gameCard).join('')}</div>`;
}

/* ---------- one match, in one page ---------- */
function lunaBox(g) {
  const by = lunaShare(g), people = (g.people || []).filter(p => Math.abs(p[2]) >= .2).slice(0, 4);
  return `<section class="lens" aria-label="LUNA"><p><b>LUNA, les absences</b><br>${Math.abs(by) < .1 ? 'Rien d\'important ne change ce soir-là.' : `Elles ${by > 0 ? 'ajoutent' : 'retirent'} <b>${num(Math.abs(by))} ${Math.abs(by) >= 2 ? 'points' : 'point'}</b>. Sans elles, Vénus dirait ${num(g.venus.total - by)}.`}</p>
    <div class="switch" role="group" aria-label="LUNA"><button type="button" data-pick="luna:0" aria-pressed="${!withLuna()}">Sans LUNA</button><button type="button" data-pick="luna:1" aria-pressed="${withLuna()}">Avec LUNA</button></div>
    ${people.length ? `<div class="lfaces">${people.map(([n, c, e]) => `<span>${tile(c)}${esc(n)} <b class="num">${signed(e)}</b></span>`).join('')}</div><p class="lnote">Un marqueur absent fait baisser le total. Un bon défenseur près du cercle le fait monter quand il manque. Un retour compte à l'envers.</p>` : ''}</section>`;
}
/* Today's influences, in points. They add up to the forecast. */
function influences(g) {
  const v = g.register && !ok(g.venus.memory) ? g.register.today : g.venus, league = state.teams?.pace;
  if (!v || !ok(v.memory) || !ok(v.form) || !ok(g.level) || !ok(league)) return '';
  const [s, k] = g.register ? [.25, 1] : state.index.mix, luna = (v.luna || 0), pace = (v.pace - league) * g.level / league, base = v.memory - luna - g.level;
  const rows = [['Le rythme', (1 - s) * pace, `${num(v.pace, 0)} possessions par équipe attendues, ${num(league, 0)} d'habitude.`], ['Attaques et défenses', (1 - s) * (base - pace), base - pace > 0 ? 'Ces équipes marquent ou encaissent plus que la moyenne.' : 'Ces équipes marquent ou encaissent moins que la moyenne.'],
    ...(withLuna() ? [['Les absences', (1 - s) * k * luna, 'Ce que LUNA ajoute ou retire.']] : []), ['La forme', s * (v.form - g.level), `Leurs 5 derniers matchs ont été ${v.form > g.level ? 'plus' : 'moins'} prolifiques.`]];
  const most = Math.max(4, ...rows.map(r => Math.abs(r[1]))), end = g.level + rows.reduce((a, r) => a + r[1], 0);
  return `<section class="panel"><h2>Les influences du jour</h2><p class="small soft">On part du total moyen de la ligue, puis chaque point pousse vers le haut ou vers le bas.</p><div class="total"><span>Moyenne de la ligue</span><b class="num">${num(g.level, 0)}</b></div>
    <div class="infl">${rows.map(([n, by, why]) => `<div><div class="ihead"><b>${n}</b><b class="num side-${by > 0 ? 'over' : 'no'}">${signed(by)}</b></div><span class="imid"><i class="${by > 0 ? 'up' : 'down'}" style="${by > 0 ? 'left' : 'right'}:50%;width:${(Math.abs(by) / most * 50).toFixed(1)}%"></i></span><small class="soft">${why}</small></div>`).join('')}</div><div class="total end"><span>Total prévu${g.register && !ok(g.venus.memory) ? ', formule actuelle' : ''}</span><b class="num">${num(end, 0)}</b></div></section>`;
}
function forecasts(g) {
  const final = g.status === 'FINAL', [h, a] = pointsOf(g), row = (code, mean, i) => {
    const key = 'team|' + g.id + code, start = lineOf(g.id, 'team').find(x => x.subject_id === code)?.line ?? Math.floor(g.venus.points[i]) + .5, line = state.lines[key] ?? start, over = above(mean, line, wideOf('team'));
    return `<div class="fteam"><div class="ihead"><span class="club">${tile(code)}<b>${esc(team(code))}</b></span><b class="num big">${num(mean, 0)} pts${final ? ` <span class="small soft">réel ${g.score[i]}</span>` : ''}</b></div>${gaugeBar(over, true)}<div class="step" role="group" aria-label="Ligne ${esc(team(code))}"><button type="button" data-line="${key}" data-to="${line - 1}" aria-label="Baisser la ligne">−</button><output class="num">${num(line)}</output><button type="button" data-line="${key}" data-to="${line + 1}" aria-label="Monter la ligne">+</button></div></div>`;
  };
  return `<section class="panel"><h2>Points par équipe</h2>${row(g.away, a, 1)}${row(g.home, h, 0)}</section>`;
}
function coachSays(g) {
  if (g.status === 'FINAL') {
    const l = (state.coach?.lines || []).find(x => x.game_id === g.id && x.result);
    return l ? `<section class="panel"><h2>Coach</h2><p style="margin-top:6px"><b>${esc(coachName(l))}</b>, ${esc(coachWhat(l))} ${l.result === 'VOID' ? '' : mark(l.result === 'WON', l.result === 'WON' ? 'Gagné' : 'Perdu')}</p></section>` : '';
  }
  const l = lineOf(g.id).sort((x, y) => y.edge - x.edge)[0];
  if (!l) return '<section class="panel"><h2>Coach</h2><p class="soft" style="margin-top:6px">Il attend l\'ouverture des prix de ce match.</p></section>';
  return `<section class="panel"><h2>Coach</h2><p style="margin-top:6px">${l.backed ? `Il choisit <b>${l.group === 'team' ? esc(coachName(l)) + ', ' : ''}${esc(coachWhat(l))}</b>, ${pct(own(l, l.coach))} de chance pour un prix de ${num(l.cost * 100, 0)} centimes.` : 'Il passe son tour sur ce match.'}</p><p class="small soft" style="margin-top:6px">${signalTag(l.signal)} ${SIGNAL[l.signal][2]}</p></section>`;
}
function teamStats(g) {
  const t = state.teams?.teams || {}, a = t[g.away], h = t[g.home];
  if (!a || !h) return '';
  const rest = i => ok(g.rest?.[i]) ? plural(g.rest[i], 'jour') : '–', rows = [['Points marqués', num(a.scored), num(h.scored)], ['Points encaissés', num(a.allowed), num(h.allowed)], ['Possessions', num(a.pace), num(h.pace)], ['Total de ses matchs', num(a.total), num(h.total)], ['5 derniers matchs', num(a.last), num(h.last)], ...(g.status === 'FINAL' ? [] : [['Repos', rest(1), rest(0)]])];
  return `<section class="panel"><h2>Les deux équipes</h2><table class="faceoff"><thead><tr><th></th><th>${tile(g.away)}</th><th>${tile(g.home)}</th></tr></thead><tbody>${rows.map(r => `<tr><td>${r[0]}</td><td>${r[1]}</td><td>${r[2]}</td></tr>`).join('')}</tbody></table><details style="margin-top:12px"><summary>Leurs huit derniers matchs</summary>${[[g.away, a], [g.home, h]].map(([c, x]) => `<h3 class="gapless">${esc(team(c))}</h3>${formBars(x)}`).join('')}</details></section>`;
}
/* After the game: where the gap comes from. */
function whyReal(g) {
  const r = g.register, v = r && (ok(r.said?.pace) ? r.said : r.today);
  if (!r || !v || !ok(r.pace)) return '';
  const gap = sumOf(g) - v.total, pace = (r.pace - v.pace) * v.total / v.pace, rest = gap - pace, made = r.threes[0][0] + r.threes[1][0], tried = r.threes[0][1] + r.threes[1][1], rows = [['Le rythme', pace, `${num(r.pace, 0)} possessions, ${num(v.pace, 0)} prévues.`], ['L\'adresse' + (r.overtimes ? ' et la prolongation' : ''), rest, `${made} tirs à 3 points réussis sur ${tried}, soit ${pct(made / tried)}.`]], most = Math.max(6, ...rows.map(x => Math.abs(x[1])));
  return `<section class="panel"><h2>Pourquoi ce résultat</h2><p style="margin-top:6px">${Math.abs(gap) < 4 ? 'Presque pile sur la prévision.' : `<b>${Math.abs(Math.round(gap))} points de ${gap > 0 ? 'plus' : 'moins'}</b> que prévu, surtout à cause ${Math.abs(pace) > Math.abs(rest) ? 'du rythme' : 'de l\'adresse'}.`}</p><div class="infl">${rows.map(([n, by, why]) => `<div><div class="ihead"><b>${n}</b><b class="num side-${by > 0 ? 'over' : 'no'}">${signed(by)}</b></div><span class="imid"><i class="${by > 0 ? 'up' : 'down'}" style="${by > 0 ? 'left' : 'right'}:50%;width:${(Math.abs(by) / most * 50).toFixed(1)}%"></i></span><small class="soft">${why}</small></div>`).join('')}</div></section>`;
}
function formBars(t) {
  const sums = t.form.map(([d, a, b]) => [d, a + b, a, b]), top = Math.max(...sums.map(s => s[1])), low = Math.min(...sums.map(s => s[1])) - 15, height = v => (v - low) / (top - low) * 82, usual = state.teams.level;
  return `<div class="bars" role="img" aria-label="Total des huit derniers matchs">${sums.map(([d, s, a, b]) => `<span${tip(zurich(d + 'T12:00:00Z', {day: 'numeric', month: 'long'}), [['Total', s], ['Marqués', a], ['Encaissés', b]])}>${s}<i class="${s > usual ? 'up' : ''}" style="height:${height(s).toFixed(1)}%"></i></span>`).join('')}</div><div class="names">${sums.map(([d]) => `<span>${zurich(d + 'T12:00:00Z', {day: 'numeric', month: 'numeric'})}</span>`).join('')}</div><p class="small soft" style="margin-top:8px">Total de ses huit derniers matchs. Bleu : plus que le niveau de la ligue (${num(usual, 0)}).</p>`;
}
async function pageMatch(id) {
  const g = matchById(id);
  if (!g) return '<a class="back" href="#/">‹ Matchs</a><h1>Match introuvable</h1><p class="lead">Vénus garde tous les matchs depuis le 28 décembre. Tu les trouves dans le <a href="#/bilan">Bilan</a>.</p>';
  const final = g.status === 'FINAL', score = scoreOf(g), live = state.live[id], v = g.venus;
  const side = (code, i) => `<div>${tile(code)}<h1>${esc(team(code))}</h1><span class="pts num">${score ? score[i] : v ? Math.round(pointsOf(g)[i]) : '–'}</span><span class="small soft">${score && v ? 'prévu ' + num(pointsOf(g)[i], 0) : 'prévu'}</span></div>`;
  const status = final || live?.over ? `<b>Terminé</b>${zurich(g.tipoff, {day: 'numeric', month: 'long'})}` : live ? `<b>En cours</b>${live.period > 4 ? 'Prolongation' : 'Quart-temps ' + live.period}, ${esc(live.clock)}` : `<b class="num">${hour(g.tipoff)}</b>${zurich(g.tipoff, {weekday: 'long', day: 'numeric', month: 'long'})}`;
  const head = `<a class="back" href="${final ? '#/bilan' : '#/'}">‹ ${final ? 'Bilan' : 'Matchs'}</a><section class="panel"><div class="duel">${side(g.away, 1)}<div class="mid">${status}</div>${side(g.home, 0)}</div></section>`;
  if (!v) return head + '<p class="empty">Vénus n\'avait pas encore de prévision pour ce match.</p>';
  const key = 'total|' + id, mean = totalOf(g), base = lineFor(g), line = state.lines[key] ?? base ?? Math.floor(v.total) + .5, market = marketOf(g), gap = ok(market) ? mean - market : null;
  const marks = [...(ok(market) ? [['Marché', market, 'var(--ink)']] : []), ['Vénus', mean, 'var(--ochre)']];
  return `${head}<section class="panel"><div class="headline"><h2>Total du match</h2>${ok(base) ? '' : '<span class="tag light">prix pas ouvert</span>'}</div>${gauge(mean, line, 'total', marks, final ? sumOf(g) : null)}
      <div class="gtools"><div class="step" role="group" aria-label="Ligne du total"><button type="button" data-line="${key}" data-to="${line - 1}" aria-label="Baisser la ligne">−</button><output class="num">${num(line)}</output><button type="button" data-line="${key}" data-to="${line + 1}" aria-label="Monter la ligne">+</button></div><span class="small soft">Change la ligne pour voir les chances bouger.</span></div>
      <p style="margin-top:14px">${final ? (ok(g.line) ? `Total réel <b>${sumOf(g)}</b>, ${sideOf(sumOf(g), g.line)} que la ligne de ${num(g.line)}. ${mark(won(g), won(g) ? 'Vénus était du bon côté' : 'Vénus était du mauvais côté')}` : `Total réel <b>${sumOf(g)}</b>.`) : ok(gap) ? `Vénus voit <b>${Math.abs(gap) < 1 ? 'à peu près comme le marché' : `${num(Math.abs(gap))} ${Math.abs(gap) >= 2 ? 'points' : 'point'} de ${gap > 0 ? 'plus' : 'moins'} que le marché`}</b>.` : 'Le marché n\'a pas encore de prix.'}</p>${g.replayed ? '<p class="small soft">Prévision recalculée après coup, avec les seules données d\'avant le match.</p>' : ''}</section>
    ${ok(v.luna) ? lunaBox(g) : ''}<div class="two" style="margin-top:var(--gap)">${final ? whyReal(g) : ''}${influences(g)}${forecasts(g)}${coachSays(g)}${teamStats(g)}</div>`;
}
/* ---------- Direct ---------- */
const liveNight = () => {
  const days = state.index.days, going = days.find(d => d.games.some(g => state.live[g.id] && !state.live[g.id].over && g.status !== 'FINAL'));
  return going || days.find(d => d.games.some(g => g.status !== 'FINAL')) || days[days.length - 1];
};
const partOf = g => { const live = state.live[g.id]; return g.status === 'FINAL' || live?.over ? 1 : live ? L.elapsed(live.period, live.clock) : 0; };
const begun = g => g.status === 'FINAL' || !!state.live[g.id];
const ended = g => g.status === 'FINAL' || !!state.live[g.id]?.over;
function liveRow(g) {
  const v = g.venus, score = scoreOf(g), part = partOf(g), now = score ? score[0] + score[1] : 0, end = score && v ? L.finish(now, v.total, part) : null, l = lineOf(g.id, 'total')[0], line = l?.line ?? g.line;
  const due = v ? v.total * part : 0, top = Math.max(v?.total || 0, end || 0, line || 0, now, 1) * 1.05;
  return `<a class="prow" href="#/match/${esc(g.id)}"${tip(nameOf(g), [['Marqués', score ? now : '–'], ['Attendus à ce moment', num(due, 0)], ['Fin estimée', num(end, 0)], ['Prévu avant le match', num(v?.total)], ['Ligne', num(line)]])}><b>${esc(nameOf(g))} <span class="soft small">${ended(g) ? 'terminé' : begun(g) ? `QT ${state.live[g.id]?.period}, ${esc(state.live[g.id]?.clock)}` : hour(g.tipoff)}</span></b><span class="num big">${score ? now : '–'}</span>
    <div class="track"><i style="width:${(now / top * 100).toFixed(1)}%;background:var(--ochre)"></i>${v ? `<u style="left:${(v.total / top * 100).toFixed(1)}%"></u>` : ''}</div><span class="small soft num">${!v ? 'Pas de prévision' : ended(g) ? `Prévu ${num(v.total)}, <span class="side-${now >= v.total ? 'over' : 'under'}">${signed(now - v.total)}</span>` : begun(g) ? `<span class="side-${now >= due ? 'over' : 'under'}">${signed(now - due)}</span> sur son rythme. Fin estimée ${num(end, 0)}${ok(line) ? `, ligne ${num(line)}` : ''}` : `Prévu ${num(v.total)}${ok(line) ? `, ligne ${num(line)}` : ''}`}</span></a>`;
}
async function pageLive() {
  const night = liveNight();
  if (!night) return '<h1>En direct</h1><p class="lead">Aucun match au programme pour l\'instant.</p>';
  const order = g => ended(g) ? 2 : begun(g) ? 0 : 1, games = [...night.games].sort((a, b) => order(a) - order(b) || (a.tipoff < b.tipoff ? -1 : 1)), going = games.filter(g => order(g) === 0), over = games.filter(ended), next = games.find(g => order(g) === 1);
  const bets = (state.coach?.lines || []).filter(l => l.day === night.day), wait = next ? Math.max(0, Math.round((Date.parse(next.tipoff) - Date.now()) / 6e4)) : 0;
  const now = l => { const g = games.find(x => x.id === l.game_id), s = g && scoreOf(g), v = g?.venus; if (!s || !v) return ['', '<span class="tag light">à venir</span>']; const i = l.subject_id === g.home ? 0 : 1, done = l.group === 'total' ? s[0] + s[1] : s[i], mean = l.group === 'total' ? v.total : v.points[i], part = partOf(g); if (ended(g)) return [done, mark((done > l.line) === (l.side === 'over'), (done > l.line) === (l.side === 'over') ? 'Gagné' : 'Perdu')]; const chance = above(L.finish(done, mean, part), l.line, Math.max(.5, wideOf(l.group) * Math.sqrt(1 - part))); return [done, `<span class="tag light">${pct(l.side === 'over' ? chance : 1 - chance)} de chance</span>`]; };
  return `<h1>En direct</h1><p class="lead">Les points marqués, face au rythme prévu par Vénus. <span class="pulse ${state.liveLost ? 'off' : ''}"><i></i><span id="liveAge">${state.liveAt ? 'à jour' : state.liveLost ? 'scores injoignables, nouvel essai bientôt' : 'connexion…'}</span></span></p>
    <section class="panel" style="margin-top:20px"><h2>${going.length ? plural(going.length, 'match') + ' en cours' : next ? `Prochain match ${wait >= 60 ? `dans ${Math.floor(wait / 60)} h ${String(wait % 60).padStart(2, '0')}` : `dans ${wait} min`}` : 'Soirée terminée'}</h2><div class="prows wide">${games.map(liveRow).join('')}</div><p class="small soft">Barre : les points déjà marqués. Trait : le total prévu par Vénus.</p></section>
    ${bets.length ? `<section class="panel"><h2>Les choix de Coach</h2><p class="small soft">La chance se recalcule avec les points déjà marqués et le temps qui reste. C'est une estimation.</p><div class="bets">${bets.map(l => { const [done, tag] = now(l); return `<a class="bet" href="#/match/${esc(l.game_id)}"><span><b>${esc(coachName(l))}</b><small class="soft">${esc(coachWhat(l))}</small></span><span class="num">${done} ${tag}</span></a>`; }).join('')}</div></section>` : ''}`;
}
let liveBusy = false;
async function liveTick() {
  if (liveBusy || document.hidden || !state.index || !location.hash.startsWith('#/direct')) return;
  liveBusy = true;
  try { state.liveLost = !(await loadScores()); if (!state.liveLost) state.liveAt = Date.now(); if (location.hash.startsWith('#/direct')) await render(); } finally { liveBusy = false; }
}
function liveClock() {
  const slot = $('#liveAge');
  if (slot && state.liveAt) { const s = Math.round((Date.now() - state.liveAt) / 1000); slot.textContent = state.liveLost ? `connexion perdue, données d'il y a ${s} s` : s < 2 ? 'à jour' : `il y a ${s} s`; }
}

/* ---------- Coach ---------- */
function coachWhat(raw) {
  const l = raw;
  return `${l.side === 'over' ? 'plus' : 'moins'} de ${num(l.line)} ${l.group === 'total' ? 'points au total' : 'points'}`;
}
const coachName = raw => { const l = raw; return l.group === 'total' ? l.name.split('-').map(team).join(' – ') : ['team', 'winner', 'spread'].includes(l.group) ? team(l.name) : l.name; };
const own = (l, v) => ok(v) ? l.side === 'over' ? v : 1 - v : null;
function priceAge(at) {
  const minutes = Math.max(0, Math.round((Date.now() - Date.parse(at)) / 6e4)), said = minutes < 60 ? `${minutes} min` : `${Math.floor(minutes / 60)} h ${String(minutes % 60).padStart(2, '0')}`;
  return minutes > 60 ? `<p class="warn" style="margin-top:18px"><b>Prix relevés il y a ${said}</b> : ils ont pu bouger. Vérifie le prix réel avant de te fier à une marge.</p>` : `<p class="small soft" style="margin:12px 2px 0">Prix relevés il y a ${said}.</p>`;
}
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
    <h3 style="margin-top:18px">${name} : ${plural(size, 'pari')}</h3><p class="soft">${goal}</p>
    ${late ? '<p class="small soft" style="margin-top:8px">Des matchs ont commencé : les intuitions se refont avec les matchs restants à la prochaine mise à jour.</p>' : ''}
    <div class="gains">${now.picks.map(p => moodRow(p, most, begun(p))).join('')}</div>
    <details style="margin-top:18px"><summary>${list.length > 1 ? 'Comparer les intuitions' : 'Ce qu\'elle peut donner'}</summary><p class="small soft">${list.length > 1 ? 'En vert, la meilleure de chaque colonne. ' : ''}Tout est en pourcentage de la somme jouée.</p><div class="scroll" style="margin-top:8px"><table class="faceoff ways moodtable"><thead><tr><th></th><th>Gain moyen</th><th>Finit gagnante</th><th>Bon soir (1 sur 10)</th><th>Mauvais soir (1 sur 10)</th><th>Tout perdre</th></tr></thead><tbody>${list.map(m => `<tr class="${m === now ? 'mine' : ''}"><td>${MOODS[m.mood][0]}</td>${cell(m, 'mean', share(m.mean))}${cell(m, 'ahead', tiny(m.ahead))}${cell(m, 'good', share(m.good))}${cell(m, 'bad', share(m.bad))}${cell(m, 'nothing', tiny(m.nothing))}</tr>`).join('')}</tbody></table></div>
</details><p class="small soft" style="margin-top:12px">Exemple fictif, pas un conseil de pari. Les chances de Coach ne sont pas encore prouvées.</p></section>`;
}
function coachUltimate(told) {
  if (!told) return '';
  const nights = told.live || [], shut = n => Date.parse(n.lock) <= Date.now(), when = t => zurich(t, {weekday: 'long', hour: '2-digit', minute: '2-digit'});
  const head = '<h2>L\'ultime <span class="tag light">À l\'essai</span></h2><p class="soft">Les 5 meilleurs paris en moyenne sur toute la journée, à parts égales. Liste fixée à 19h, puis suivie en direct.</p>';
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
      ${evening(night)}`;
  };
  return `<section class="panel" style="margin-top:var(--gap)">${head}${nights.length ? nights.map(block).join('') : '<p class="small soft" style="margin-top:8px">Elle se prépare dès que la prochaine soirée est connue.</p>'}
</section>`;
}
function ultimateLab(told, mine) {
  if (!mine || !told?.nights) return '';
  const gain = new Map(mine.nights.map(n => [n.day, n.moods.ultimate?.gain]).filter(([, g]) => g !== null && g !== undefined));
  const nights = told.nights.filter(n => gain.has(n.day) && Object.keys(MOODS).every(k => typeof n.moods[k]?.gain === 'number')), size = nights.length;
  const line = (name, tint, gains) => ({name, tint, total: gains.reduce((a, b) => a + b, 0), won: gains.filter(g => g > 0).length});
  const rows = size ? [line('L\'ultime', '#182033', nights.map(n => gain.get(n.day))), ...Object.keys(MOODS).map(k => line(MOODS[k][0], MOODS[k][2], nights.map(n => n.moods[k].gain)))] : [];
  return `<section class="panel" style="margin-top:var(--gap)"><h2>L'ultime face aux cinq autres <span class="tag light">À l'essai</span></h2><p class="small soft">${size ? `${plural(size, 'soirée comparée', 'soirées comparées')}, les mêmes pour toutes. Premier verdict à 50 : avant, c'est surtout du hasard.` : 'Aucune soirée comparée pour l\'instant. Premier verdict à 50 soirées jugées.'}</p>${size ? `<div class="scroll" style="margin-top:12px"><table class="faceoff ways moodtable"><thead><tr><th></th><th>Total</th><th>Par soir</th><th>Soirs gagnants</th></tr></thead><tbody>${rows.map(r => `<tr><td><i style="background:${r.tint}"></i>${r.name}</td><td>${share(r.total)}</td><td>${share(r.total / size)}</td><td>${r.won} / ${size}</td></tr>`).join('')}</tbody></table></div>` : ''}</section>`;
}
function moodLab(told) {
  const nights = told?.nights || [], score = told?.score || {}, keys = Object.keys(MOODS).filter(k => score[k]), last = [...nights].reverse().find(n => Object.values(n.moods).some(m => m.picks)), size = Math.max(0, ...keys.map(k => score[k].nights));
  const intro = '<h2 style="margin:30px 2px 12px">Les intuitions du Coach</h2>';
  if (!nights.length) return `${intro}<section class="panel"><p class="soft">Le suivi commence avec la prochaine soirée : les intuitions sont enregistrées avant le premier match, puis jugées.</p></section>`;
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
function boardLine(l, rank) {
  const key = 'board|' + [l.game_id, l.subject_id].join('|'), open = state.open.has(key), g = allGames().find(x => x.id === l.game_id), marks = [[own(l, l.market), 'var(--ink)'], [own(l, l.venus), 'var(--ochre)']], at = v => (v * 100).toFixed(1), ends = marks.map(m => Number(at(m[0])));
  return `<article class="cast"><button type="button" class="pickline" data-open="${esc(key)}" aria-expanded="${open}"><span class="rank num">${rank}</span><span><b>${esc(coachName(l))}</b>${esc(coachWhat(l))}<br><span class="small soft">${l.group === 'total' ? 'Total du match' : 'Points d\'équipe'}${g ? `, ${hour(g.tipoff)}` : ''}</span> ${signalTag(l.signal)}</span>
    <span class="two-say"><span class="versusbar"><s style="left:${Math.min(...ends)}%;width:${Math.abs(ends[0] - ends[1]).toFixed(1)}%"></s>${marks.map(m => `<i style="left:${at(m[0])}%;background:${m[1]}"></i>`).join('')}</span><small><span>Marché <b>${pct(marks[0][0])}</b></span><span>Vénus <b>${pct(marks[1][0])}</b></span></small></span>
    <span class="edge num ${l.backed ? '' : 'flat'}"><b>${signed((l.backed ? l.edge : l.raw) * 100)} c</b><span class="small soft">${l.backed ? 'marge' : 'écart brut'}</span></span><span class="go" aria-hidden="true">›</span></button>${open ? boardWhy(l, g) : ''}</article>`;
}
function boardWhy(l, g) {
  const voices = [['Le marché', l.market, 'var(--ink)'], ['Mémoire longue', l.memory, 'var(--sand)'], ['Forme récente', l.form, 'var(--sand)'], ['Vénus', l.venus, 'var(--ochre)'], ...(ok(l.jupiter) ? [['Jupiter', l.jupiter, 'var(--over)']] : []), ['Coach', l.coach, 'var(--good)']];
  const same = ok(l.jupiter) && (own(l, l.jupiter) > own(l, l.market));
  return `<div class="why"><div><h3>Chance selon chacun</h3><div class="voices">${voices.map(([name, v, tint]) => `<div class="voice"><span>${name}</span>${meter(own(l, v), null, 1, tint)}<b class="num">${pct(own(l, v))}</b></div>`).join('')}</div></div>
    <div><h3>En clair</h3><p>${SIGNAL[l.signal][2]}</p>${ok(l.jupiter) ? `<p>${same ? 'Jupiter penche du même côté.' : 'Jupiter n\'est pas d\'accord : prudence.'}</p>` : ''}<p>${l.backed ? `Coach garde ${Math.round(l.weight * 100)} % de l'écart entre Vénus et le marché. <b>À l'essai</b> : ce n'est pas encore prouvé.` : l.signal === 'agree' ? 'L\'écart est trop petit pour couvrir le prix et les frais.' : 'Ce type d\'écart ne s\'est pas confirmé jusqu\'ici. Coach le note sans le choisir.'}</p><p class="small soft">Prix à payer : ${num(l.cost * 100)} centimes, frais compris.</p>${g ? `<p><a href="#/match/${esc(l.game_id)}">Ouvrir le match</a></p>` : ''}</div></div>`;
}
function journalBridge() {
  const b = state.bridge, s = state.study?.jupiter, coming = (b?.coming || []).filter(g => Date.parse(g.tipoff) > Date.now());
  const range = r => `${signed(r[0], 2)} <span class="small soft">(${signed(r[1], 2)} à ${signed(r[2], 2)})</span>`;
  return `<section class="panel"><h2>Ce que Vénus peut apprendre à Jupiter</h2><p style="margin-top:8px">Vénus ne fait qu'une chose, les totaux, et elle la fait <b>mieux que Jupiter</b>. Le Pont prend les points prévus par Jupiter pour chaque équipe et les rapproche de Vénus aux trois quarts.</p>
    ${s ? `<div class="scroll" style="margin-top:12px"><table class="faceoff"><thead><tr><th>Erreur sur le total</th><th>Jupiter</th><th>Vénus</th><th>Pont</th></tr></thead><tbody>${Object.entries(s).map(([y, x]) => `<tr><td>${y} <span class="small soft">${x.games} matchs</span></td><td>${num(x.jupiter.total, 2)}</td><td class="best">${num(x.venus.total, 2)}</td><td>${num(x.bridge.total, 2)}</td></tr>`).join('')}</tbody></table></div><details style="margin-top:10px"><summary>Le gain est-il réel ?</summary><div class="flows">${Object.entries(s).map(([y, x]) => `<div><span>Gain du Pont sur le total, ${y}</span><b class="side-${x.bridge_gain.total[2] < 0 ? 'good' : 'plain'}">${range(x.bridge_gain.total)}</b></div><div><span>Gain du Pont par équipe, ${y}</span><b class="side-${x.bridge_gain.team[2] < 0 ? 'good' : 'plain'}">${range(x.bridge_gain.team)}</b></div>`).join('')}</div><p class="small soft" style="margin-top:8px">Matchs rejoués avec les données d'avant chaque match, absences réelles connues. Entre parenthèses, l'intervalle à 95 %. En vert : gain net.</p></details>` : ''}</section>
    <section class="panel"><h2>Le Pont en direct <span class="tag light">À l'essai</span></h2><p class="small soft">${b?.games ? `${plural(b.games, 'match jugé', 'matchs jugés')}` : 'Aucun match jugé'}, verdict à 200 puis 400. D'ici là, rien ne change dans les prévisions de Jupiter.</p>
      ${b?.score ? `<div class="verdict">${[['jupiter', 'Jupiter'], ['venus', 'Vénus'], ['bridge', 'Pont']].map(([k, n]) => `<div><b class="num">${num(b.score[k].total)}</b>${n}, erreur sur le total</div>`).join('')}</div>` : ''}
      ${coming.length ? `<details style="margin-top:14px"><summary>Les prochains matchs</summary><p class="small soft">Points des deux équipes, visiteurs puis équipe à domicile.</p><div class="scroll"><table class="faceoff ways"><thead><tr><th></th><th>Jupiter</th><th>Vénus</th><th>Pont</th></tr></thead><tbody>${coming.map(g => `<tr><td><a href="#/match/${esc(g.id)}">${esc(g.away)} – ${esc(g.home)}</a></td>${['jupiter', 'venus', 'bridge'].map(k => `<td${k === 'bridge' ? ' class="best"' : ''}>${num(g[k][1], 0)}–${num(g[k][0], 0)}</td>`).join('')}</tr>`).join('')}</tbody></table></div></details>` : ''}</section>`;
}
/* ---------- Lab: where can we go further? ---------- */
function labRows() {
  const c = Object.fromEntries(state.study.columns.map((name, i) => [name, i])), all = state.study.rows.map(r => Object.fromEntries(Object.entries(c).map(([k, i]) => [k, r[i]])));
  const days = all.map(r => r.day).sort(), from = {all: '', half: days[Math.floor(days.length / 2)], month: shiftDay(days[days.length - 1], -30)}[state.labSpan];
  return all.filter(r => r.day >= from && (state.labSignal === 'all' || r.signal === state.labSignal) && (state.labSide === 'all' || (r.line !== null && (r.chance > r.price ? 'over' : 'under') === state.labSide)) && (state.labLuna === 'all' || (Math.abs(r.luna) >= 2) === (state.labLuna === 'strong')));
}
function wilson(won, n) { const p = won / n, z = 1.96, d = 1 + z * z / n, c = (p + z * z / 2 / n) / d, h = z * Math.sqrt(p * (1 - p) / n + z * z / 4 / n / n) / d; return [c - h, c + h]; }
function labSpread(rows) {
  const size = 5, half = 8, bins = Array(half * 2 + 1).fill(0);
  for (const r of rows) bins[Math.max(0, Math.min(half * 2, Math.round((r.real - r.venus) / size) + half))]++;
  const most = Math.max(...bins);
  return `<div class="hist" role="img" aria-label="Répartition des erreurs">${bins.map((n, i) => `<span${tip(i === half ? 'Pile sur la prévision' : `${signed((i - half) * size, 0)} points`, [['Matchs', n], ['Part', pct(n / rows.length)]])}><i class="${i > half ? 'up' : i < half ? 'down' : ''}" style="height:${(n / most * 100).toFixed(1)}%"></i></span>`).join('')}</div><div class="axis small soft"><span>−40 et moins</span><span>pile</span><span>+40 et plus</span></div>`;
}
async function pageCoach() {
  const c = state.coach;
  if (!c?.board) return '<h1>Coach</h1><p class="lead">Coach donne ses premiers choix à la prochaine mise à jour des données.</p>';
  const all = c.board.lines.filter(l => Date.parse(l.tipoff) > Date.now()), good = all.filter(l => l.backed), past = c.lines.filter(l => l.result).sort((a, b) => a.tipoff < b.tipoff ? 1 : -1), s = c.score;
  return `<h1>Coach</h1><p class="lead">Ses intuitions de la soirée, puis l'ultime.</p>${all.length ? priceAge(c.board.generated_at) : ''}
    ${coachMoods(c.intuitions)}${coachUltimate(state.ultimate)}
    ${good.length ? `<div class="dayhead"><h2>Ses choix du moment</h2><span class="small soft">touche pour comprendre</span></div><section class="panel list">${good.map((l, i) => boardLine(l, i + 1)).join('')}</section>` : '<p class="empty">Aucun choix pour l\'instant. Les prix arrivent quelques heures avant les matchs.</p>'}
    ${past.length ? `<details class="panel"><summary>Derniers choix : ${s ? `${s.won} gagnés sur ${s.settled}` : ''}</summary><div class="bets">${past.slice(0, 10).map(l => `<a class="bet" href="#/match/${esc(l.game_id)}"><span><b>${esc(coachName(l))}</b><small class="soft">${esc(coachWhat(l))}</small></span><span class="num">${l.result === 'VOID' ? '<span class="tag light">Annulé</span>' : mark(l.result === 'WON', l.result === 'WON' ? 'Gagné' : 'Perdu')}</span></a>`).join('')}</div><p class="small soft">Premier verdict à 100 choix. Avant, c'est surtout du hasard.</p></details>` : ''}`;
}

/* ---------- Bilan: what VENUS is really worth ---------- */
const ERAS = {said: ['Annoncé', 'Ce qui était écrit avant chaque match depuis le 28 décembre, par la formule de ce jour-là.'], today: ['Formule actuelle', 'Les mêmes matchs, recalculés avec la formule d\'aujourd\'hui et les seules données d\'avant.'], season: ['Saison', 'Tous les matchs rejoués depuis le 9 novembre avec la formule d\'aujourd\'hui.']};
/* One shape for the three sources: [forecast, real, line, price, chance]. */
function eraRows(era) {
  if (era === 'season') { const c = Object.fromEntries(state.study.columns.map((n, i) => [n, i])); return state.study.rows.map(r => ({v: r[c.venus], real: r[c.real], line: r[c.line], over: r[c.price], chance: r[c.chance], signal: r[c.signal]})); }
  return state.games.games.filter(r => r[era]).map(r => ({v: r[era].total, real: r.score[0] + r.score[1], line: r.line, over: r.over, chance: r[era].chance, signal: r[era].signal}));
}
function performance() {
  const rows = eraRows(state.era), lined = rows.filter(r => ok(r.line) && ok(r.chance)), hit = r => (r.real > r.line) === (r.v > r.line), right = lined.filter(hit).length, priced = lined.filter(r => ok(expected(r.line, r.over))), miss = average(rows.map(r => Math.abs(r.v - r.real))), crowd = average(priced.map(r => Math.abs(expected(r.line, r.over) - r.real))), same = average(priced.map(r => Math.abs(r.v - r.real))), range = wilson(right, lined.length);
  const close = rows.filter(r => Math.abs(r.v - r.real) <= 10).length, bands = [[.5, .53, '50 à 53 %'], [.53, .57, '53 à 57 %'], [.57, 1.01, '57 % et plus']].map(([a, b, name]) => { const list = lined.filter(r => { const p = Math.max(r.chance, 1 - r.chance); return p >= a && p < b; }); return [name, list.length, list.filter(r => (r.chance > .5) === (r.real > r.line)).length, list.length ? average(list.map(r => Math.max(r.chance, 1 - r.chance))) : 0]; });
  return `${pick('era', Object.entries(ERAS).map(([k, v]) => [k, v[0]]), 'Source')}<p class="small soft" style="margin:8px 2px 14px">${ERAS[state.era][1]}</p>
    <section class="panel"><h2>${plural(rows.length, 'match')}</h2><div class="gends" style="margin-top:12px"><span class="good"><b class="num">${pct(right / lined.length)}</b>bon côté, ${right} sur ${lined.length}</span><span class="no"><b class="num">${pct(1 - right / lined.length)}</b>mauvais côté</span></div><div class="gbar duo"><i class="good" style="width:${(right / lined.length * 100).toFixed(0)}%"></i><u class="bad" style="width:${(100 - right / lined.length * 100).toFixed(0)}%"></u></div>
      <p class="small soft" style="margin-top:10px">Il faut environ 53 % pour couvrir les frais. Avec si ${rows.length < 100 ? 'peu' : 'relativement peu'} de matchs, la vraie valeur peut être entre ${pct(range[0])} et ${pct(range[1])}.</p></section>
    <section class="panel"><h2>De combien elle se trompe</h2><div class="leads">${[['Vénus', same, 'var(--ochre)'], ['Le marché', crowd, 'var(--ink)']].map(([n, x, t]) => `<div class="lead-row"><b>${n}</b><span class="num">${num(x)} points</span>${meter(x, null, Math.max(same, crowd) * 1.15, t)}</div>`).join('')}</div><p class="small soft">${same < crowd - .3 ? 'Vénus est plus précise que le marché sur ces matchs.' : same > crowd + .3 ? 'Le marché est un peu plus précis.' : 'Presque à égalité.'} Un match sur ${num(rows.length / close, 1)} tombe à moins de 10 points de sa prévision.</p></section>
    <section class="panel"><h2>Ses pourcentages sont-ils justes ?</h2><p class="small soft">Quand Vénus annonce une chance, combien de fois cela arrive vraiment.</p><div class="infl">${bands.filter(b => b[1]).map(([name, n, yes, said]) => `<div><div class="ihead"><b>Annoncé ${name}</b><b class="num">${pct(yes / n)}</b></div>${meter(yes / n, said, 1, 'var(--ochre)')}<small class="soft">${yes} sur ${n}. Trait : ce qui était annoncé.</small></div>`).join('')}</div>${bands[2][1] >= 50 && bands[2][2] / bands[2][1] < bands[2][3] - .05 ? '<p class="warn" style="margin-top:16px"><b>Attention à ses grandes certitudes.</b> Quand Vénus s\'éloigne beaucoup du marché, elle a plus souvent tort que prévu. C\'est pour cela que Coach ne la suit pas dans ces cas.</p>' : ''}</section>
    ${state.era === 'season' ? '' : nightsList()}`;
}
function nightsList() {
  const list = state.games.games.map(r => fromRegister(r, state.era)).filter(Boolean), days = [...new Set(list.map(g => g.day))].reverse();
  if (!days.includes(state.journalDay)) state.journalDay = days[0];
  const games = list.filter(g => g.day === state.journalDay);
  return `<h2 style="margin:28px 2px 10px">Match par match</h2>${pick('journalDay', days.map(d => [d, zurich(d + 'T12:00:00Z', {weekday: 'short', day: 'numeric', month: 'short'})]), 'Soirée')}<div class="gcards">${games.map(gameCard).join('')}</div>`;
}
const RECIPE = {current: ['Formule actuelle', ''], more_form: ['Plus de forme récente', 'Les 5 derniers matchs comptent pour 40 %, au lieu de 25 %.'], less_form: ['Moins de forme récente', 'Les 5 derniers matchs comptent pour 10 %.'], no_luna: ['Sans LUNA', 'Les absences ne comptent plus.'], strong_luna: ['LUNA plus forte', 'Les absences comptent une fois et demie.']};
function improving() {
  const l = state.learn, s = state.study?.signals;
  if (!l) return '<p class="empty">Le suivi commence à la prochaine mise à jour.</p>';
  const trust = [['total_agree', 'Totaux de match'], ['team_agree', 'Points d\'équipe']];
  return `<section class="panel"><h2>Comment Vénus s'améliore</h2><p style="margin-top:8px">Après chaque soirée, elle compare ses prévisions au réel et corrige trois choses. Les règles sont fixées d'avance, pour qu'elle apprenne sans courir après le hasard.</p></section>
    <section class="panel"><h2>1. Sa marge d'erreur</h2><p style="margin-top:6px"><b class="num">${num(l.deviation)} points</b> <span class="soft">au lieu de ${num(l.start)} au départ.</span></p><p class="small soft">Elle règle tous les pourcentages : plus la marge est petite, plus Vénus ose s'éloigner de 50 %. Corrigée un peu après chaque match.</p></section>
    <section class="panel"><h2>2. Sa confiance face au marché</h2><p class="small soft">Part de l'écart que Coach ose garder, quand les deux mémoires sont d'accord.</p><div class="leads">${trust.map(([k, n]) => { const t = l.trust[k]; return `<div class="lead-row"><b>${n} <span class="soft small">${t.lines ? `${t.won} justes sur ${t.lines}` : 'pas encore jugé'}</span></b><span class="num">${Math.round(t.weight * 100)} %</span>${meter(t.weight, t.prior, 1, 'var(--good)')}</div>`; }).join('')}</div><p class="small soft">Trait : le départ. Dans les autres cas, Coach ne suit pas Vénus${s ? ` : ${pct(s.apart.won / s.apart.games)} du bon côté quand les mémoires sont divisées, ${pct(s.far.won / s.far.games)} quand l'écart est trop grand, contre ${pct(s.agree.won / s.agree.games)} quand tout va bien` : ''}.</p></section>
    <section class="panel"><h2>3. Sa recette</h2><p class="small soft">${plural(l.trials.length, 'autre recette tourne', 'autres recettes tournent')} à côté. Tous les ${200} matchs, la meilleure peut prendre la place, seulement si son gain est presque certain. Prochain verdict : ${l.games} matchs sur ${l.next}.</p><progress class="bigbar" value="${l.games}" max="${l.next}" aria-label="Matchs jugés"></progress>
      <div class="infl">${l.trials.map(t => { const g = t.live; return `<div><div class="ihead"><b>${RECIPE[t.name][0]}</b><b class="num side-${g && g[0] < 0 ? 'good' : 'plain'}">${g ? signed(g[0], 2) : '–'}</b></div><small class="soft">${RECIPE[t.name][1]}</small></div>`; }).join('')}</div><p class="small soft">Différence d'erreur en points face à la recette actuelle. En dessous de zéro : plus proche du réel. Sur ${l.games} matchs, cela ne veut encore rien dire.</p></section>
    ${l.diary.length ? `<section class="panel"><h2>Son carnet</h2><div class="scroll"><table class="faceoff ways"><thead><tr><th></th><th>Bon côté</th><th>Erreur</th><th>Marché</th></tr></thead><tbody>${[...l.diary].reverse().slice(0, 10).map(d => `<tr><td>${zurich(d.day + 'T12:00:00Z', {day: 'numeric', month: 'short'})}</td><td>${d.right} / ${d.lined}</td><td class="${Number(d.venus) < Number(d.market) ? 'best' : ''}">${num(Number(d.venus))}</td><td>${d.market ? num(Number(d.market)) : '–'}</td></tr>`).join('')}</tbody></table></div></section>` : ''}
    <details class="panel"><summary>Suivi des intuitions</summary>${moodLab(state.coach?.intuitions)}${ultimateLab(state.coach?.intuitions, state.ultimate)}</details>`;
}
function laboratory() {
  if (!state.study) return '<p class="empty">Le laboratoire ne répond pas. Recharge la page.</p>';
  const rows = labRows(), lined = rows.filter(r => r.line !== null && r.signal), won = lined.filter(r => (r.real > r.line) === (r.chance > r.price)).length, range = lined.length ? wilson(won, lined.length) : null;
  return `<p class="soft" style="margin:0 2px 12px">Et si on suivait Vénus chaque fois qu'elle voit plus de chances que le marché ? Choisis un cas.</p>${pick('labSignal', [['all', 'Tous les matchs'], ...Object.entries(SIGNAL).map(([k, v]) => [k, v[0]])], 'Signal')}<div style="margin-top:8px">${pick('labSide', [['all', 'Plus et moins'], ['over', 'Vénus dit plus'], ['under', 'Vénus dit moins']], 'Côté')}</div>
    ${range ? `<section class="panel" style="margin-top:14px"><div class="gends"><span class="good"><b class="num">${pct(won / lined.length)}</b>gagnés, ${won} sur ${lined.length}</span><span class="no"><b class="num">${pct(1 - won / lined.length)}</b>perdus</span></div><div class="gbar duo"><i class="good" style="width:${(won / lined.length * 100).toFixed(0)}%"></i><u class="bad" style="width:${(100 - won / lined.length * 100).toFixed(0)}%"></u></div><p class="small soft" style="margin-top:10px">${lined.length < 30 ? 'Trop peu de matchs pour en dire quelque chose.' : range[0] > .53 ? 'Mieux que le hasard, mais à confirmer en direct : à force de filtrer, on finit toujours par trouver un cas qui brille.' : range[1] < .5 ? 'Vénus s\'est plutôt trompée dans ce cas.' : 'Le hasard peut encore tout expliquer.'} La vraie valeur peut être entre ${pct(range[0])} et ${pct(range[1])}.</p></section><section class="panel"><h2>De combien elle se trompe</h2><p class="small soft">À droite, le total réel était plus haut que prévu.</p>${labSpread(rows)}</section>` : '<p class="empty">Aucun match avec ces filtres.</p>'}`;
}
async function pageBilan() {
  const tabs = {perf: ['Performance', performance], learn: ['Elle s\'améliore', improving], bridge: ['Avec Jupiter', journalBridge], lab: ['Labo', laboratory]};
  if (!tabs[state.bilan]) state.bilan = 'perf';
  if (!state.games?.games.length && state.bilan === 'perf') return '<h1>Bilan</h1><p class="empty">Le registre des matchs arrive à la prochaine mise à jour.</p>';
  return `<h1>Bilan</h1><p class="lead">Ce que valent vraiment les prévisions de Vénus.</p><div style="margin:20px 0 14px">${pick('bilan', Object.entries(tabs).map(([k, v]) => [k, v[0]]), 'Bilan')}</div>${tabs[state.bilan][1]()}`;
}

/* ---------- navigation ---------- */
const PAGES = {'': ['games', pageGames], direct: ['live', pageLive], coach: ['coach', pageCoach], bilan: ['trust', pageBilan], lab: ['trust', pageBilan], journal: ['trust', pageBilan]};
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
  const caret = field?.selectionStart;
  hideTip();
  const rails = [...main.querySelectorAll('.pick')].map(p => p.scrollLeft);
  main.innerHTML = html;
  if (!top) main.querySelectorAll('.pick').forEach((p, i) => { p.scrollLeft = rails[i] || 0; });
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
  const hit = event.target.closest('[data-line],[data-open],[data-day],[data-pick]');
  if (!hit) return;
  const d = hit.dataset;
  if (d.line) state.lines[d.line] = Number(d.to);
  else if (d.open) state.open.has(d.open) ? state.open.delete(d.open) : state.open.add(d.open);
  else if (d.day) state.day = d.day;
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
document.addEventListener('change', event => {
  const d = event.target.dataset;
  if (d.set) state[d.set] = event.target.value;
  else if (d.flag) state[d.flag] = event.target.checked;
  else return;
  render();
});
$('#refresh').addEventListener('click', async () => { $('#freshText').textContent = 'Mise à jour'; await update(); $('#live').textContent = 'Données actualisées'; });
addEventListener('hashchange', () => {
  state.open.clear(); render({top: true}); liveTick();
});
async function update() { await loadIndex(); await loadScores(); await render(); }
render(); update().then(liveTick);
setInterval(liveTick, 5000); setInterval(liveClock, 1000);
document.addEventListener('visibilitychange', liveTick);
setInterval(() => { if (!document.hidden) update(); }, 120000);
setInterval(async () => { if (!document.hidden && state.index && Object.values(state.live).some(g => !g.over)) { await loadScores(); render(); } }, 30000);
document.addEventListener('visibilitychange', () => { if (!document.hidden) update(); });
if ('serviceWorker' in navigator && !LOCAL) navigator.serviceWorker.register('sw.js').catch(() => {});
