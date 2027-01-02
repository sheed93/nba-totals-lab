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
const state = {index: null, coach: null, ultimate: null, teams: null, bridge: null, study: null, live: {}, boxes: {}, error: null, day: '', home: '', lines: {}, open: new Set(), mood: 'balanced', rubric: 'all', liveGame: '', liveAt: 0, liveLost: false, game: '', sort: 'total', club: '', market: 'all', journalTab: 'nights', journalDay: '', labSignal: 'all', labSpan: 'all', labSide: 'all', labLuna: 'all'};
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
  await Promise.all(['coach', 'ultimate', 'teams', 'bridge'].map(async name => { state[name] = await getJSON(DATA + name + '.json?t=' + Date.now()).catch(() => state[name]); }));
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
function slate(games) {
  const card = g => {
    const score = scoreOf(g), shown = score || g.points, over = g.status === 'FINAL' || state.live[g.id]?.over;
    const side = (code, value, best) => `<span class="${best ? 'best' : ''}">${tile(code)}<b class="num">${ok(value) ? Math.round(value) : '–'}</b></span>`;
    return `<button type="button" data-pick="home:${esc(g.id)}" aria-pressed="${state.home === g.id}" aria-label="${esc(team(g.away))} – ${esc(team(g.home))}">${gameTime(g)}${side(g.away, shown[1], shown[1] > shown[0])}${side(g.home, shown[0], shown[0] > shown[1])}<small>${over ? 'score final' : score ? 'en direct' : 'score prévu'}</small></button>`;
  };
  return `<div class="slate" role="group" aria-label="Match"><button type="button" class="every" data-pick="home:" aria-pressed="${!state.home}"><b>Tous les matchs</b><small>${plural(games.length, 'match')}</small></button>${games.map(card).join('')}</div>`;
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

/* ---------- Matchs ---------- */
function brief(games, past) {
  const cell = (title, value, note, href) => `<a class="say" href="${href}"><span>${title}</span><b>${value}</b><small>${note}</small></a>`, out = [], told = games.filter(g => g.venus), link = g => '#/match/' + esc(g.id);
  if (!told.length) return '';
  if (past) {
    const miss = g => sumOf(g) - g.venus.total, lined = told.filter(g => ok(g.line)), right = lined.filter(g => sideOf(g.venus.total, g.line) === sideOf(sumOf(g), g.line)), best = [...told].sort((a, b) => Math.abs(miss(a)) - Math.abs(miss(b)))[0], wow = [...told].sort((a, b) => Math.abs(miss(b)) - Math.abs(miss(a)))[0];
    if (lined.length) out.push(cell('Bon côté de la ligne', `${right.length} / ${lined.length}`, 'totaux de match', '#/journal'));
    out.push(cell('Erreur moyenne', num(average(told.map(g => Math.abs(miss(g))))), 'points sur le total', '#/lab'));
    out.push(cell('Le plus juste', esc(nameOf(best)), `prévu ${num(best.venus.total)}, réel ${sumOf(best)}`, link(best)));
    out.push(cell('Plus grosse surprise', esc(nameOf(wow)), `${signed(miss(wow), 0)} points face au prévu`, link(wow)));
  } else {
    const high = [...told].sort((a, b) => b.venus.total - a.venus.total)[0], low = [...told].sort((a, b) => a.venus.total - b.venus.total)[0], ids = new Set(games.map(g => g.id));
    const top = told.flatMap(g => [[g, g.home, g.venus.points[0]], [g, g.away, g.venus.points[1]]]).sort((a, b) => b[2] - a[2])[0], choice = (state.coach?.board?.lines || []).find(l => l.backed && ids.has(l.game_id) && Date.parse(l.tipoff) > Date.now());
    out.push(cell('Match le plus prolifique', esc(nameOf(high)), `${num(high.venus.total)} points prévus`, link(high)));
    if (told.length > 1) out.push(cell('Match le plus fermé', esc(nameOf(low)), `${num(low.venus.total)} points prévus`, link(low)));
    out.push(cell('Meilleure attaque', esc(team(top[1])), `${num(top[2])} points prévus`, link(top[0])));
    if (choice) out.push(cell('Premier choix de Coach', esc(coachName(choice)), esc(coachWhat(choice)), '#/coach'));
  }
  return `<section class="panel brief" aria-label="À retenir"><h2>À retenir</h2><div class="says four">${out.join('')}</div></section>`;
}
function totalsPanel(games) {
  const list = games.filter(g => g.venus || g.jupiter), all = list.flatMap(g => marksOf(g).map(m => m[1])), low = Math.min(...all) - 4, high = Math.max(...all) + 4;
  return `<section class="panel"><div class="headline"><h2>Total de chaque match</h2></div>${legend(['Vénus', 'Jupiter', 'Marché', ...(list.some(g => g.score) ? ['Réel'] : [])])}<div class="totlist">${list.map(g => `<a href="#/match/${esc(g.id)}"><b>${esc(g.away)} – ${esc(g.home)}</b>${dots(marksOf(g), nameOf(g) + ', total', [low, high])}<span class="num">${g.score ? sumOf(g) : num(g.venus?.total ?? g.jupiter?.total)}</span></a>`).join('')}</div><p class="small soft">À droite : Vénus, ou le réel quand le match est fini.</p></section>`;
}
function pointsPanel(games) {
  const list = games.filter(g => g.venus), most = Math.max(4, ...list.map(g => Math.abs(g.venus.points[0] - g.venus.points[1])));
  return list.length ? `<section class="panel"><div class="headline"><h2>Points par équipe</h2><a class="small" href="#/equipes">Toutes les équipes</a></div><div class="clashes">${list.map(g => {
    const [h, a] = g.venus.points, wide = Math.abs(h - a) / most * 50, up = h >= a ? g.home : g.away;
    return `<a class="clash" href="#/match/${esc(g.id)}"${tip(nameOf(g), [[team(g.away), num(a)], [team(g.home), num(h)], ...(g.jupiter ? [['Jupiter', `${num(g.jupiter.points[1])} – ${num(g.jupiter.points[0])}`]] : []), ...(g.score ? [['Réel', `${g.score[1]} – ${g.score[0]}`]] : [])])}><span class="end">${tile(g.away)}<b class="num ${a > h ? 'up' : ''}">${num(a)}</b></span><span class="lean"><i style="${h >= a ? 'left:50%' : `left:${(50 - wide).toFixed(1)}%`};width:${wide.toFixed(1)}%;background:${color(up)}"></i></span><span class="end"><b class="num ${h >= a ? 'up' : ''}">${num(h)}</b>${tile(g.home)}</span>${g.score ? `<small class="soft">Réel ${g.score[1]} – ${g.score[0]}</small>` : ''}</a>`;
  }).join('')}</div><p class="small soft" style="margin-top:10px">Points prévus par Vénus. La barre penche vers l'équipe qui en marquerait le plus.</p></section>` : '';
}
function absentPanel(games) {
  const list = games.filter(g => g.status !== 'FINAL' && g.out.length);
  return list.length ? `<section class="panel"><div class="headline"><h2>Absents qui comptent</h2><a class="small" href="#/luna">Voir LUNA</a></div><div class="flows">${list.map(g => `<div><span style="white-space:nowrap">${esc(g.away)} – ${esc(g.home)}</span><b style="text-align:right">${esc(g.out.join(', '))}</b></div>`).join('')}</div></section>` : '';
}
function coachPanel(games) {
  const rows = (state.coach?.board?.lines || []).filter(l => l.backed && Date.parse(l.tipoff) > Date.now() && games.some(g => g.id === l.game_id)).slice(0, 4);
  return rows.length ? `<section class="panel night"><h2>Les choix de Coach</h2><div style="margin-top:8px">${rows.map(l => `<div class="move"${tip(`${coachName(l)}, ${coachWhat(l)}`, [['Marché', pct(own(l, l.market))], ['Vénus', pct(own(l, l.venus))], ['Coach', pct(own(l, l.coach))]])}><span><b>${esc(coachName(l))}</b><br><span class="soft small">${esc(coachWhat(l))}</span></span><b class="num">${signed(l.edge * 100)} c</b></div>`).join('')}</div><p class="small" style="margin-top:12px"><a href="#/coach">Voir tous ses choix</a></p></section>` : '';
}
async function pageGames() {
  const days = state.index.days.filter(d => d.day >= shiftDay(state.index.today, -1));
  if (!days.length) return '<h1>Aucun match au programme</h1><p class="lead">Les prochains matchs apparaissent ici 36 heures avant leur début.</p>';
  if (!days.some(d => d.day === state.day)) state.day = (days.find(d => d.day >= state.index.today) || days[days.length - 1]).day;
  const now = days.find(d => d.day === state.day), past = now.games.every(g => g.status === 'FINAL');
  if (!now.games.some(g => g.id === state.home)) state.home = '';
  const one = now.games.find(g => g.id === state.home), kept = one ? [one] : now.games;
  return `<h1>${plural(now.games.length, 'match')} ${dayName(now.day).toLowerCase().replace('nuit dernière', 'la nuit dernière')}</h1>
    <p class="lead">${past ? 'Ce que Vénus prévoyait, et ce qui s\'est passé.' : 'Les points de chaque match et de chaque équipe. Touche un match pour ne voir que lui.'}</p>
    <div class="pick days" role="group" aria-label="Jour">${days.map(d => `<button type="button" data-day="${d.day}" aria-pressed="${d === now}">${dayName(d.day)}</button>`).join('')}</div>
    ${slate(now.games.map(shown))}${one ? `<p class="openone"><a class="solid" href="#/match/${esc(one.id)}">Ouvrir ${esc(nameOf(one))}</a></p>` : ''}
    ${brief(kept, past)}<div class="two homecols" style="margin-top:var(--gap)"><div class="stack">${totalsPanel(kept)}${past ? '' : absentPanel(kept)}</div><div class="stack">${pointsPanel(kept)}${past ? '' : coachPanel(kept)}</div></div>`;
}

/* ---------- one match ---------- */
/* The band is the shape of what can happen: eight times out of ten, one time out of two. */
function castLine(key, name, sub, mean, group, start, actual, [min, max]) {
  const wide = wideOf(group), line = state.lines[key] ?? start, over = above(mean, line, wide), at = v => Math.max(0, Math.min(100, (v - min) / (max - min) * 100)).toFixed(1) + '%', w = (a, b) => ((Math.min(b, max) - Math.max(a, min)) / (max - min) * 100).toFixed(1) + '%';
  const low = mean - 1.2816 * wide, high = mean + 1.2816 * wide, q1 = mean - .6745 * wide, q3 = mean + .6745 * wide;
  return `<article class="cast"><div class="line"><div class="who">${group === 'team' ? tile(sub[0]) : ''}<span><b>${esc(name)}</b><small>${esc(sub[1])}</small></span></div>
    <div class="band"${tip(name, [['Prévu', num(mean)], ['8 fois sur 10', `${Math.round(low)} à ${Math.round(high)}`], ['1 fois sur 2', `${Math.round(q1)} à ${Math.round(q3)}`], ...(ok(actual) ? [['Réel', actual]] : [])])} role="img" aria-label="Prévu ${num(mean)}"><i class="wide" style="left:${at(low)};width:${w(low, high)}"></i><i class="core" style="left:${at(q1)};width:${w(q1, q3)}"></i><i class="cut" style="left:${at(line)}"></i><i class="mean" style="left:${at(mean)}"></i>${ok(actual) ? `<i class="real" style="left:${at(actual)}"></i>` : ''}<small style="left:0">${Math.round(min)}</small><strong class="num" style="left:${at(mean)}">${num(mean)}</strong><small class="end">${Math.round(max)}</small></div>
    <div class="step" role="group" aria-label="Ligne"><button type="button" data-line="${key}" data-to="${line - 1}" aria-label="Baisser la ligne">−</button><output class="num">${num(line)}</output><button type="button" data-line="${key}" data-to="${line + 1}" aria-label="Monter la ligne">+</button></div>
    <div class="odd"><div><span class="side-over">Plus</span><span class="num">${pct(over)}</span></div><div><span class="side-under">Moins</span><span class="num">${pct(1 - over)}</span></div></div></div></article>`;
}
/* How the total is built, step by step: level of the league, matchup, absences, recent form. */
function recipe(g) {
  const v = g.venus;
  if (!ok(v.memory) || !ok(g.level)) return '';
  const luna = v.luna || 0, steps = [['Niveau de la ligue', g.level, 'Le total moyen des matchs, ces deux dernières semaines.', true], ['Cette affiche', v.memory - g.level - luna, 'Les deux équipes, selon tous leurs matchs et leurs adversaires.'], ['Les absents', luna, 'Ce que LUNA ajoute ou retire.'], ['La forme récente', v.total - v.memory, 'Un quart du poids va aux cinq derniers matchs.']], most = Math.max(3, ...steps.filter(s => !s[3]).map(s => Math.abs(s[1])));
  return `<section class="panel"><h2>D'où vient ce total</h2><div class="total"><span>${steps[0][0]}</span><b class="num">${num(g.level)}</b></div><div class="shifts">${steps.slice(1).map(([n, by, why]) => `<div class="shift"${tip(n, [['Points', signed(by)]], why)}><b>${n}<br><span class="small soft">${why}</span></b><span class="mid"><i class="${by > 0 ? 'up' : 'down'}" style="${by > 0 ? 'left' : 'right'}:50%;width:${(Math.abs(by) / most * 50).toFixed(1)}%"></i></span><span class="num side-${by > 0 ? 'over' : 'under'}">${signed(by)}</span></div>`).join('')}</div><div class="total end"><span>Total prévu par Vénus</span><b class="num">${num(v.total)}</b></div></section>`;
}
function memories(g) {
  const v = g.venus;
  if (!ok(v.memory) || !ok(v.form)) return '';
  const rows = [['Mémoire longue', v.memory, 'tous les matchs de la saison, absences comprises'], ['Forme récente', v.form, 'les cinq derniers matchs']], l = lineOf(g.id, 'total')[0], market = marketOf(g);
  return `<section class="panel"><h2>Les deux mémoires de Vénus</h2><div class="voices">${rows.map(([n, x, why]) => `<div class="voice" style="grid-template-columns:minmax(0,1fr) auto auto"><span><b style="text-align:left">${n}</b><br><span class="small soft">${why}</span></span><b class="num">${num(x)}</b>${ok(market) ? `<span class="tag light">${x > market ? 'au-dessus' : 'au-dessous'}</span>` : ''}</div>`).join('')}</div>
    ${ok(market) ? `<p class="small soft" style="margin-top:10px">Par rapport au total attendu par le marché : <b>${num(market)}</b>.</p>` : ''}${l ? `<p style="margin-top:10px">${signalTag(l.signal)} ${SIGNAL[l.signal][2]}</p>` : g.status === 'FINAL' ? '' : '<p class="small soft" style="margin-top:14px">Le signal se calcule dès que le prix de ce match est ouvert.</p>'}</section>`;
}
function teamCard(code, g) {
  const t = state.teams?.teams?.[code], rest = g.rest?.[code === g.home ? 0 : 1];
  if (!t) return '';
  return `<section class="panel"><h2 class="placehead">${tile(code)} ${esc(team(code))}</h2><p class="small soft" style="margin-top:6px">${ok(rest) ? `${plural(rest, 'jour')} depuis le dernier match. ` : ''}Marque ${num(t.scored)}, encaisse ${num(t.allowed)}.</p>${formBars(t)}</section>`;
}
function formBars(t) {
  const sums = t.form.map(([d, a, b]) => [d, a + b, a, b]), top = Math.max(...sums.map(s => s[1])), low = Math.min(...sums.map(s => s[1])) - 15, height = v => (v - low) / (top - low) * 82, usual = state.teams.level;
  return `<div class="bars" role="img" aria-label="Total des huit derniers matchs">${sums.map(([d, s, a, b]) => `<span${tip(zurich(d + 'T12:00:00Z', {day: 'numeric', month: 'long'}), [['Total', s], ['Marqués', a], ['Encaissés', b]])}>${s}<i class="${s > usual ? 'up' : ''}" style="height:${height(s).toFixed(1)}%"></i></span>`).join('')}</div><div class="names">${sums.map(([d]) => `<span>${zurich(d + 'T12:00:00Z', {day: 'numeric', month: 'numeric'})}</span>`).join('')}</div><p class="small soft" style="margin-top:8px">Total de ses huit derniers matchs. Bleu : plus que le niveau de la ligue (${num(usual, 0)}).</p>`;
}
async function pageMatch(id) {
  const g = allGames().find(x => x.id === id);
  if (!g) return '<a class="back" href="#/">‹ Matchs</a><h1>Ce match n\'est plus affiché</h1><p class="lead">Vénus garde ici les derniers jours. Reviens à la liste pour en choisir un autre.</p>';
  const final = g.status === 'FINAL', score = scoreOf(g), live = state.live[id], v = g.venus, l = lineOf(id, 'total')[0], line = l?.line ?? g.line;
  const side = (code, i) => `<div>${tile(code)}<h1>${esc(team(code))}</h1><span class="pts num">${score ? score[i] : v ? Math.round(v.points[i]) : '–'}</span><span class="small soft">${score && v ? 'prévu ' + num(v.points[i], 0) : i ? 'à l\'extérieur' : 'à domicile'}</span></div>`;
  const status = final || live?.over ? '<b>Terminé</b>' : live ? `<b>En cours</b>${live.period > 4 ? 'Prolongation' : 'Quart-temps ' + live.period}, ${esc(live.clock)}` : `<b class="num">${hour(g.tipoff)}</b>${zurich(g.tipoff, {weekday: 'long', day: 'numeric', month: 'long'})}`;
  const head = `<a class="back" href="#/">‹ Matchs</a><section class="panel"><div class="duel">${side(g.away, 1)}<div class="mid">${status}</div>${side(g.home, 0)}</div></section>`;
  if (!v) return head + '<p class="empty">Vénus n\'avait pas encore de prévision pour ce match.</p>';
  const cell = (name, value, note, tint) => `<div class="say"><span><i style="background:${tint}"></i>${name}</span><b class="num">${value}</b><small>${note}</small></div>`, market = marketOf(g), gap = ok(market) ? v.total - market : null, start = Math.floor(v.points[0]) + .5, ends = [...v.points.flatMap(p => [p - 24, p + 24])];
  return `${head}<section class="panel brief" aria-label="En bref"><h2>Total du match</h2><div class="says four">${cell('Vénus', num(v.total), `${num(v.pace, 0)} possessions prévues`, 'var(--ochre)')}${cell('Marché', num(market), ok(market) ? `total attendu, ligne ${num(line)}` : 'pas encore de prix', '#fff')}${cell('Jupiter', num(g.jupiter?.total), 'son propre total', '#8fb4ee')}${cell(final ? 'Réel' : 'Écart', final ? sumOf(g) : signed(gap), final ? `${signed(sumOf(g) - v.total, 0)} face à Vénus` : 'Vénus face au marché', 'var(--good)')}</div>
      ${ok(gap) ? `<p>Vénus voit ce match <b>${Math.abs(gap) < 1 ? 'comme le marché' : gap > 0 ? 'plus prolifique que le marché' : 'plus fermé que le marché'}</b>.${final ? ` Le total est tombé ${sideOf(v.total, line) === sideOf(sumOf(g), line) ? 'de son côté' : 'de l\'autre côté'} de la ligne.` : ''}</p>` : ''}</section>
    <section class="panel list">${castLine('total|' + id, 'Total du match', ['', 'les deux équipes ensemble'], v.total, 'total', ok(line) ? line : Math.floor(v.total) + .5, final ? sumOf(g) : null, [v.total - 40, v.total + 40])}
      ${[[g.away, 1], [g.home, 0]].map(([c, i]) => castLine('team|' + id + c, team(c), [c, 'points de l\'équipe'], v.points[i], 'team', lineOf(id, 'team').find(x => x.subject_id === c)?.line ?? Math.floor(v.points[i]) + .5, final ? g.score[i] : null, [Math.min(...ends), Math.max(...ends)])).join('')}</section>
    <p class="small soft" style="margin:12px 2px 0">La bande montre où le résultat tombe huit fois sur dix, sa partie foncée une fois sur deux. Pointillé : la ligne, que tu peux changer.</p>
    <div class="two" style="margin-top:var(--gap)">${recipe(g)}${memories(g)}</div><div class="two" style="margin-top:var(--gap)">${teamCard(g.away, g)}${teamCard(g.home, g)}</div>`;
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
  const told = going.filter(g => g.venus && scoreOf(g)), fast = told.filter(g => scoreOf(g)[0] + scoreOf(g)[1] >= g.venus.total * partOf(g)), bets = (state.coach?.lines || []).filter(l => l.day === night.day), wait = next ? Math.max(0, Math.round((Date.parse(next.tipoff) - Date.now()) / 6e4)) : 0;
  const cell = (title, value, note) => `<div class="say"><span>${title}</span><b class="num">${value}</b><small>${note}</small></div>`;
  const now = l => { const g = games.find(x => x.id === l.game_id), s = g && scoreOf(g), v = g?.venus; if (!s || !v) return ['', '<span class="tag light">à venir</span>']; const i = l.subject_id === g.home ? 0 : 1, done = l.group === 'total' ? s[0] + s[1] : s[i], mean = l.group === 'total' ? v.total : v.points[i], part = partOf(g); if (ended(g)) return [done, mark((done > l.line) === (l.side === 'over'), (done > l.line) === (l.side === 'over') ? 'Gagné' : 'Perdu')]; const chance = above(L.finish(done, mean, part), l.line, Math.max(.5, wideOf(l.group) * Math.sqrt(1 - part))); return [done, `<span class="tag light">${pct(l.side === 'over' ? chance : 1 - chance)} de chance</span>`]; };
  return `<h1>En direct</h1><p class="lead">Les points marqués, face au rythme prévu par Vénus. <span class="pulse ${state.liveLost ? 'off' : ''}"><i></i><span id="liveAge">${state.liveAt ? 'à jour' : state.liveLost ? 'scores injoignables, nouvel essai bientôt' : 'connexion…'}</span></span></p>
    <section class="panel brief" style="margin-top:20px" aria-label="En ce moment"><h2>En ce moment</h2><div class="says four">${cell('Matchs en cours', going.length, `${plural(over.length, 'fini')}${next ? `, prochain ${wait >= 60 ? `dans ${Math.floor(wait / 60)} h ${String(wait % 60).padStart(2, '0')}` : `dans ${wait} min`}` : ''}`)}${cell('Au-dessus du rythme', told.length ? `${fast.length} / ${told.length}` : '–', 'matchs plus prolifiques que prévu')}${cell('Choix de Coach', bets.length, 'pour cette soirée')}${cell('Total moyen prévu', num(average(games.filter(g => g.venus).map(g => g.venus.total)), 0), 'points par match')}</div></section>
    <section class="panel"><h2>Match par match</h2><div class="prows wide">${games.map(liveRow).join('')}</div><p class="small soft">Barre : les points déjà marqués. Trait : le total prévu par Vénus.</p></section>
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
    <h3 style="margin-top:18px">${name} : ${plural(size, 'pari')}</h3><p class="soft">${goal}${now.curve && now.of > size ? ` Avec ces ${size} paris, on a déjà ${Math.floor(now.curve[Math.min(size, now.curve.length) - 1] * 100)} % du meilleur équilibre possible : en ajouter n'apporterait presque rien.` : ''}</p>
    ${late ? '<p class="small soft" style="margin-top:8px">Des matchs ont commencé : les intuitions se refont avec les matchs restants à la prochaine mise à jour.</p>' : ''}
    <div class="gains">${now.picks.map(p => moodRow(p, most, begun(p))).join('')}</div>
    <h3 style="margin-top:22px">${list.length > 1 ? 'Laquelle choisir ?' : 'Ce qu\'elle peut donner'}</h3><p class="small soft">${list.length > 1 ? 'En vert, la meilleure de chaque colonne. ' : ''}Tout est en pourcentage de la somme jouée.</p><div class="scroll" style="margin-top:8px"><table class="faceoff ways moodtable"><thead><tr><th></th><th>Gain moyen</th><th>Finit gagnante</th><th>Bon soir (1 sur 10)</th><th>Mauvais soir (1 sur 10)</th><th>Tout perdre</th></tr></thead><tbody>${list.map(m => `<tr class="${m === now ? 'mine' : ''}"><td>${MOODS[m.mood][0]}</td>${cell(m, 'mean', share(m.mean))}${cell(m, 'ahead', tiny(m.ahead))}${cell(m, 'good', share(m.good))}${cell(m, 'bad', share(m.bad))}${cell(m, 'nothing', tiny(m.nothing))}</tr>`).join('')}</tbody></table></div>
    <p class="small soft" style="margin-top:14px">Exemple fictif : aucun pari n'est passé. Ces chiffres supposent que les chances de Coach sont justes, ce qui n'est pas encore prouvé, et que les paris ne dépendent pas les uns des autres. Chaque soirée est enregistrée avant son premier match, puis jugée : <a href="#/lab">voir le suivi dans le Lab</a>.</p></section>`;
}
function coachUltimate(told) {
  if (!told) return '';
  const nights = told.live || [], shut = n => Date.parse(n.lock) <= Date.now(), when = t => zurich(t, {weekday: 'long', hour: '2-digit', minute: '2-digit'});
  const head = '<h2>L\'ultime <span class="tag light">À l\'essai</span></h2><p class="soft">Coach refait ses pronostics à chaque mise à jour, toute la journée, et note chaque fois les plus rentables. À 19h, il fait la moyenne et propose les 5 meilleurs, à parts égales. Ensuite, il continue en direct avec les matchs qui restent.</p>';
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
const SIGNAL_OF = {total: 'Total du match', team: 'Points d\'équipe'};
function learned(c) {
  const s = state.study?.signals;
  return `<section class="panel" style="margin-top:var(--gap)"><h2>Ce que Coach a appris</h2><p class="small soft">Un écart avec le marché ne vaut pas toujours quelque chose. Coach le trie en trois cas.</p>
    ${s ? `<div class="gains">${Object.keys(SIGNAL).map(k => { const x = s[k], share = x.won / x.games; return `<div class="gain" style="grid-template-columns:minmax(110px,170px) 1fr 84px"${tip(SIGNAL[k][0], [['Bon côté', `${x.won} / ${x.games}`], ['À 95 %', `${pct(x.right[1])} à ${pct(x.right[2])}`]], SIGNAL[k][2])}><span>${SIGNAL[k][0]}</span>${meter(share, .5, 1, `var(--${k === 'agree' ? 'good' : 'faint'})`)}<b class="num">${pct(share)} <span class="small soft">/ ${x.games}</span></b></div>`; }).join('')}</div><p class="small soft">Total du bon côté, sur ${state.study.market.games} matchs rejoués cette saison. Trait : une fois sur deux. Cette règle a été trouvée sur ces mêmes matchs : seul le suivi en direct peut la confirmer.</p>` : ''}
    <h3 style="margin-top:20px">En direct</h3><div class="scroll" style="margin-top:8px"><table class="faceoff"><thead><tr><th></th><th>Justes</th><th>Part gardée</th></tr></thead><tbody>${c.experience.filter(e => e.signal === 'agree' || e.lines).map(e => `<tr><td>${SIGNAL_OF[e.group]} <span class="small soft">${SIGNAL[e.signal][0].toLowerCase()}</span></td><td>${e.lines ? `${e.won} / ${e.lines}` : '–'}</td><td>${Math.round(e.weight * 100)} %</td></tr>`).join('')}</tbody></table></div></section>`;
}
async function pageCoach() {
  const c = state.coach;
  if (!c?.board) return '<h1>Coach</h1><p class="lead">Coach donne ses premiers choix à la prochaine mise à jour des données.</p>';
  const all = c.board.lines.filter(l => Date.parse(l.tipoff) > Date.now()), list = all.filter(l => state.rubric === 'all' || l.group === state.rubric), good = list.filter(l => l.backed), rest = list.filter(l => !l.backed), past = c.lines.filter(l => l.result).sort((a, b) => a.tipoff < b.tipoff ? 1 : -1), s = c.score, teams = all.filter(l => l.group === 'team').length;
  const block = (title, note, rows, from) => rows.length ? `<div class="dayhead"><h2>${title}</h2><span class="small soft">${note}</span></div><section class="panel list">${rows.map((l, i) => boardLine(l, from + i + 1)).join('')}</section>` : '';
  return `<h1>Coach</h1><p class="lead">Ses intuitions sur les totaux, puis tous les pronostics à venir.</p>${all.length ? priceAge(c.board.generated_at) : ''}
    ${coachMoods(c.intuitions)}${coachUltimate(state.ultimate)}
    <h2 style="margin:28px 2px 10px">Tous les pronostics</h2>${pick('rubric', [['all', 'Tout', all.length], ['total', 'Total du match', all.length - teams], ['team', 'Points d\'équipe', teams]], 'Type de pronostic')}
    ${state.rubric === 'team' && !teams ? '<p class="empty">Aucun prix sur les points d\'équipe pour l\'instant. Ils ouvrent plus tard que les totaux, en général quelques heures avant les matchs.</p>' : ''}
    ${block('Choix possibles', 'deux mémoires d\'accord', good, 0)}${block('À surveiller', 'sans choix de Coach', rest, good.length)}
    ${all.length ? '' : '<p class="empty">Aucun prix ouvert pour l\'instant. Les prix arrivent quelques heures avant les matchs.</p>'}
    ${past.length ? `<section class="panel" style="margin-top:var(--gap)"><h2>Derniers choix jugés</h2><p class="small soft">${s ? `${s.won} gagnés sur ${s.settled}. Premier verdict à 100 choix : avant, c'est surtout du hasard.` : ''}</p><div class="bets">${past.slice(0, 10).map(l => `<div class="bet"><span><b>${esc(coachName(l))}</b><small class="soft">${esc(coachWhat(l))}, ${zurich(l.day + 'T12:00:00Z', {day: 'numeric', month: 'short'})}</small></span><span class="num">${l.actual ?? ''} ${l.result === 'VOID' ? '<span class="tag light">Annulé</span>' : mark(l.result === 'WON', l.result === 'WON' ? 'Gagné' : 'Perdu')}</span></div>`).join('')}</div></section>` : ''}
    ${learned(c)}`;
}

/* ---------- Équipes ---------- */
const SORTS = {total: ['Total de ses matchs', t => t.total, 'points par match, les deux équipes ensemble'], last: ['En ce moment', t => t.last - t.total, 'écart entre ses 5 derniers matchs et sa saison'], attack: ['Attaque', t => t.attack, 'points de plus que la moyenne, pour 100 possessions'], defence: ['Défense', t => -t.defence, 'points évités, pour 100 possessions'], pace: ['Rythme', t => t.pace, 'possessions par match']};
async function pageTeams() {
  const all = Object.entries(state.teams?.teams || {});
  if (!all.length) return '<h1>Les équipes</h1><p class="lead">Les notes des équipes arrivent à la prochaine mise à jour.</p>';
  const [, value, unit] = SORTS[state.sort], rows = all.map(([c, t]) => [c, t, value(t)]).sort((a, b) => b[2] - a[2]), values = rows.map(r => r[2]), centred = ['last', 'attack', 'defence'].includes(state.sort), most = Math.max(...values.map(Math.abs)), low = Math.min(...values) * .96;
  if (!state.teams.teams[state.club]) state.club = '';
  const t = state.teams.teams[state.club], next = state.club && upcoming().find(g => [g.home, g.away].includes(state.club));
  const bar = (c, v) => centred ? `<span class="mid"><i class="${v > 0 ? 'up' : 'down'}" style="${v > 0 ? 'left' : 'right'}:50%;width:${(Math.abs(v) / most * 50).toFixed(1)}%"></i></span>` : meter(v - low, null, Math.max(...values) - low, color(c));
  return `<h1>Les équipes</h1><p class="lead">Ce qui fait monter ou descendre un total : l'attaque, la défense et le rythme. Touche une équipe pour voir ses derniers matchs.</p>
    <div style="margin-top:22px">${pick('sort', Object.entries(SORTS).map(([k, v]) => [k, v[0]]), 'Classer')}</div>
    ${t ? `<section class="panel" style="margin-top:14px"><div class="headline"><h2 class="placehead">${tile(state.club)} ${esc(team(state.club))}</h2><button type="button" class="link" data-pick="club:">Fermer</button></div><div class="verdict"><div><b class="num">${num(t.total)}</b>total moyen de ses matchs</div><div><b class="num">${num(t.scored)}</b>points marqués</div><div><b class="num">${num(t.allowed)}</b>points encaissés</div><div><b class="num">${num(t.pace)}</b>possessions, ${num(state.teams.pace)} en moyenne</div></div>${formBars(t)}${next?.venus ? `<p style="margin-top:12px">Prochain match : <a href="#/match/${esc(next.id)}">${esc(nameOf(next))}</a>, Vénus lui prévoit <b>${num(next.venus.points[state.club === next.home ? 0 : 1])}</b> points.</p>` : ''}</section>` : ''}
    <section class="panel" style="margin-top:14px"><p class="small soft">${unit[0].toUpperCase() + unit.slice(1)}.</p><div class="leads wide">${rows.map(([c, x, v], i) => `<button type="button" class="lead-row" data-pick="club:${c}"${tip(team(c), [['Attaque', signed(x.attack)], ['Défense', signed(-x.defence)], ['Rythme', num(x.pace)], ['Total moyen', num(x.total)], ['5 derniers', num(x.last)]])}><b class="club">${tile(c)}<span>${esc(team(c))}</span></b><span class="num">${centred ? signed(v) : num(v)}</span>${centred ? `<span class="shift" style="grid-column:1/-1;padding:0;display:block">${bar(c, v)}</span>` : bar(c, v)}</button>`).join('')}</div></section>`;
}

/* ---------- LUNA ---------- */
async function pageLuna() {
  const games = upcoming().filter(g => ok(g.venus?.luna)), sorted = [...games].sort((a, b) => Math.abs(b.venus.luna) - Math.abs(a.venus.luna));
  if (!games.some(g => g.id === state.game)) state.game = sorted[0]?.id || '';
  const g = games.find(x => x.id === state.game), people = [...(g?.people || [])].sort((a, b) => b[2] - a[2]), most = Math.max(1, ...people.map(p => Math.abs(p[2])));
  return `<h1>Ce que changent les absences</h1><p class="lead">LUNA regarde qui manque, et combien de points cela ajoute ou retire au total.</p>
    ${g ? `<div style="margin-top:22px">${pick('game', sorted.map(x => [x.id, `${x.away} – ${x.home}`, signed(x.venus.luna)]), 'Match')}</div>
    <section class="panel brief" style="margin-top:14px"><h2>${esc(nameOf(g))}</h2><div class="chain"><div class="say"><span>Sans les absences</span><b class="num">${num(g.venus.total - .75 * g.venus.luna)}</b></div><em>${g.venus.luna < 0 ? '−' : '+'}</em><div class="say"><span>LUNA</span><b class="num">${num(Math.abs(.75 * g.venus.luna))}</b></div><em>=</em><div class="say"><span>Vénus</span><b class="num">${num(g.venus.total)}</b></div></div><p>${Math.abs(g.venus.luna) < .5 ? 'Les absences ne changent presque rien à ce total.' : `Les absences font <b>${g.venus.luna > 0 ? 'monter' : 'baisser'}</b> ce total.`}</p></section>
    <section class="panel"><h2>Qui déplace le total</h2>${people.length ? `<div class="shifts">${people.map(([n, c, by]) => `<div class="shift"><b>${esc(n)} <span class="soft small">${esc(c)}</span></b><span class="mid"><i class="${by > 0 ? 'up' : 'down'}" style="${by > 0 ? 'left' : 'right'}:50%;width:${(Math.abs(by) / most * 50).toFixed(1)}%"></i></span><span class="num side-${by > 0 ? 'over' : 'under'}">${signed(by)}</span></div>`).join('')}</div>` : '<p class="soft" style="margin-top:10px">Personne ne déplace ce total de façon notable.</p>'}<p class="small soft" style="margin-top:10px">Un marqueur absent fait baisser le total. Un joueur qui protège le cercle le fait monter quand il manque. Un retour compte dans l'autre sens.</p></section>` : '<p class="empty">Aucun match à venir. Les absences arrivent avec les prochaines prévisions.</p>'}`;
}

/* ---------- Marché ---------- */
async function pageMarket() {
  const all = (state.coach?.board?.lines || []).filter(l => Date.parse(l.tipoff) > Date.now()).sort((a, b) => Math.abs(b.venus - b.market) - Math.abs(a.venus - a.market)), list = all.filter(l => state.market === 'all' || l.signal === state.market), m = state.study?.market;
  return `<h1>Vénus ou le marché ?</h1><p class="lead">Un prix de 41 centimes veut dire : « 41 % de chances ». C'est l'avis de la foule. Ici, on le compare à celui de Vénus.</p>
    <div class="two" style="margin-top:22px"><section class="panel"><h2>Qui a raison pour l'instant</h2>${m ? `<p style="margin-top:8px">Presque à égalité, avec un petit avantage au marché. Sur ${m.games} totaux, il se trompe de <b>${num(m.market, 2)}</b> points, Vénus de <b>${num(m.venus, 2)}</b>.</p>` : ''}</section><section class="panel"><h2>Ce que ça change</h2><p style="margin-top:8px">Vénus ne bat pas le marché partout. La question est de savoir <b>dans quels cas</b> son désaccord vaut quelque chose. C'est le travail du <a href="#/lab">Lab</a>.</p></section></div>
    <h2 style="margin:28px 2px 10px">Les désaccords du moment</h2>${pick('market', [['all', 'Tout'], ...Object.entries(SIGNAL).map(([k, v]) => [k, v[0]])], 'Filtrer')}
    <p class="legend small"><span><i style="background:var(--ink)"></i>Marché</span><span><i style="background:var(--ochre)"></i>Vénus</span></p>
    <section class="panel list">${list.map(l => { const a = l.market * 100, b = l.venus * 100; return `<a class="vrow" href="#/match/${esc(l.game_id)}"><div><b>${esc(coachName(l))}</b><span class="small soft">plus de ${num(l.line)} ${l.group === 'total' ? 'points au total' : 'points'}</span></div><div class="versusbar"${tip(coachName(l), [['Marché', pct(l.market)], ['Vénus', pct(l.venus)], ['Acheter / vendre', `${cents(l.ask)} / ${cents(l.bid)}`]])}><s style="left:${Math.min(a, b).toFixed(1)}%;width:${Math.abs(a - b).toFixed(1)}%"></s><i style="left:${a.toFixed(1)}%;background:var(--ink)"></i><i style="left:${b.toFixed(1)}%;background:var(--ochre)"></i></div><span class="num side-${b > a ? 'over' : 'under'}">${signed(Math.round(b) - Math.round(a), 0)}</span></a>`; }).join('') || '<p class="empty">Aucun prix pour ce filtre.</p>'}</section><p class="small soft" style="margin:10px 2px 0">À droite : l'écart en points de pourcentage.</p>`;
}

/* ---------- Journal: the nights, and the link with Jupiter ---------- */
function journalNights() {
  const days = [...state.index.days].reverse().filter(d => d.games.some(g => g.status === 'FINAL' && g.venus));
  if (!days.length) return '<p class="empty">Les résultats arrivent après les premiers matchs.</p>';
  if (!days.some(d => d.day === state.journalDay)) state.journalDay = days[0].day;
  const all = days.flatMap(d => d.games).filter(g => g.status === 'FINAL' && g.venus), lined = all.filter(g => ok(g.line)), won = g => sideOf(g.venus.total, g.line) === sideOf(sumOf(g), g.line), both = all.filter(g => g.jupiter), miss = who => num(average(both.map(g => Math.abs(g[who].total - sumOf(g)))));
  const day = days.find(d => d.day === state.journalDay), games = day.games.filter(g => g.status === 'FINAL' && g.venus), ends = games.flatMap(g => marksOf(g).map(m => m[1]));
  return `<section class="panel"><h2>Ces derniers jours</h2><div class="tally"><div><b class="num">${lined.filter(won).length} / ${lined.length}</b>bon côté de la ligne</div><div><b class="num">${miss('venus')}</b>erreur de Vénus</div><div><b class="num">${miss('jupiter')}</b>erreur de Jupiter</div></div><div class="run" aria-hidden="true">${[...lined].reverse().map(g => `<i class="${won(g) ? 'yes' : 'no'}"${tip(nameOf(g), [['Total réel', sumOf(g)], ['Ligne', num(g.line)], ['Vénus', num(g.venus.total)]])}></i>`).join('')}</div><p class="small soft" style="margin-top:10px">${both.length} matchs seulement : trop peu pour conclure.</p></section>
    <div style="margin-top:var(--gap)">${pick('journalDay', days.map(d => [d.day, dayName(d.day)]), 'Soirée')}</div>${legend(['Réel', 'Vénus', 'Jupiter', 'Marché'])}
    <section class="panel">${games.map(g => `<a class="duelrow plain" href="#/match/${esc(g.id)}"><div><b>${esc(nameOf(g))}</b><span class="small soft">Total réel <b class="ink">${sumOf(g)}</b>${ok(g.line) ? `, ligne ${num(g.line)}` : ''}</span></div><div>${dots(marksOf(g), nameOf(g) + ', total', [Math.min(...ends) - 4, Math.max(...ends) + 4])}</div><div class="small near"><span>Vénus <b>${num(g.venus.total)}</b>, ${signed(sumOf(g) - g.venus.total, 0)}</span>${ok(g.line) ? mark(won(g), won(g) ? 'bon côté' : 'mauvais côté') : ''}</div></a>`).join('')}</section>`;
}
function journalBridge() {
  const b = state.bridge, s = state.study?.jupiter, coming = (b?.coming || []).filter(g => Date.parse(g.tipoff) > Date.now());
  const range = r => `${signed(r[0], 2)} <span class="small soft">(${signed(r[1], 2)} à ${signed(r[2], 2)})</span>`;
  return `<section class="panel"><h2>Ce que Vénus peut apprendre à Jupiter</h2><p style="margin-top:8px">Vénus ne fait qu'une chose, les totaux, et elle la fait <b>mieux que Jupiter</b>. Le Pont prend les points prévus par Jupiter pour chaque équipe et les rapproche de Vénus aux trois quarts.</p>
    ${s ? `<div class="scroll" style="margin-top:12px"><table class="faceoff"><thead><tr><th>Erreur sur le total</th><th>Jupiter</th><th>Vénus</th><th>Pont</th></tr></thead><tbody>${Object.entries(s).map(([y, x]) => `<tr><td>${y} <span class="small soft">${x.games} matchs</span></td><td>${num(x.jupiter.total, 2)}</td><td class="best">${num(x.venus.total, 2)}</td><td>${num(x.bridge.total, 2)}</td></tr>`).join('')}</tbody></table></div><div class="flows">${Object.entries(s).map(([y, x]) => `<div><span>Gain du Pont sur le total, ${y}</span><b class="side-${x.bridge_gain.total[2] < 0 ? 'good' : 'plain'}">${range(x.bridge_gain.total)}</b></div><div><span>Gain du Pont par équipe, ${y}</span><b class="side-${x.bridge_gain.team[2] < 0 ? 'good' : 'plain'}">${range(x.bridge_gain.team)}</b></div>`).join('')}</div><p class="small soft" style="margin-top:8px">Matchs rejoués avec les données d'avant chaque match, absences réelles connues. Entre parenthèses, l'intervalle à 95 %. En vert : gain net.</p>` : ''}</section>
    <section class="panel"><h2>Le Pont en direct <span class="tag light">À l'essai</span></h2><p class="small soft">${b?.games ? `${plural(b.games, 'match jugé', 'matchs jugés')}` : 'Aucun match jugé'}, verdict à 200 puis 400. D'ici là, rien ne change dans les prévisions de Jupiter.</p>
      ${b?.score ? `<div class="verdict">${[['jupiter', 'Jupiter'], ['venus', 'Vénus'], ['bridge', 'Pont']].map(([k, n]) => `<div><b class="num">${num(b.score[k].total)}</b>${n}, erreur sur le total</div>`).join('')}</div>` : ''}
      ${coming.length ? `<h3 style="margin-top:20px">Les prochains matchs</h3><p class="small soft">Points des deux équipes, visiteurs puis équipe à domicile.</p><div class="scroll"><table class="faceoff ways"><thead><tr><th></th><th>Jupiter</th><th>Vénus</th><th>Pont</th></tr></thead><tbody>${coming.map(g => `<tr><td><a href="#/match/${esc(g.id)}">${esc(g.away)} – ${esc(g.home)}</a></td>${['jupiter', 'venus', 'bridge'].map(k => `<td${k === 'bridge' ? ' class="best"' : ''}>${num(g[k][1], 0)}–${num(g[k][0], 0)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>` : ''}</section>`;
}
async function pageJournal() {
  return `<h1>Journal</h1><p class="lead">Ce que Vénus avait prévu, ce qui est arrivé, et ce que Jupiter peut en tirer.</p><div style="margin:22px 0 14px">${pick('journalTab', [['nights', 'Les soirées'], ['bridge', 'Vénus et Jupiter']], 'Journal')}</div>${state.journalTab === 'bridge' ? journalBridge() : journalNights()}`;
}

/* ---------- Lab: where can we go further? ---------- */
function labRows() {
  const c = Object.fromEntries(state.study.columns.map((name, i) => [name, i])), all = state.study.rows.map(r => Object.fromEntries(Object.entries(c).map(([k, i]) => [k, r[i]])));
  const days = all.map(r => r.day).sort(), from = {all: '', half: days[Math.floor(days.length / 2)], month: shiftDay(days[days.length - 1], -30)}[state.labSpan];
  return all.filter(r => r.day >= from && (state.labSignal === 'all' || r.signal === state.labSignal) && (state.labSide === 'all' || (r.line !== null && (r.chance > r.price ? 'over' : 'under') === state.labSide)) && (state.labLuna === 'all' || (Math.abs(r.luna) >= 2) === (state.labLuna === 'strong')));
}
function wilson(won, n) { const p = won / n, z = 1.96, d = 1 + z * z / n, c = (p + z * z / 2 / n) / d, h = z * Math.sqrt(p * (1 - p) / n + z * z / 4 / n / n) / d; return [c - h, c + h]; }
function labCurve(rows) {
  const first = rows.reduce((a, r) => r.day < a ? r.day : a, '9'), bins = {};
  for (const r of rows) (bins[Math.floor((Date.parse(r.day) - Date.parse(first)) / 6048e5)] ||= []).push(r);
  const points = Object.entries(bins).filter(([, l]) => l.length >= 4).map(([k, l]) => [shiftDay(first, k * 7), average(l.map(r => Math.abs(r.venus - r.real))), l.length]);
  if (points.length < 2) return '<p class="soft" style="margin-top:12px">Pas assez de matchs avec ce filtre.</p>';
  const top = Math.max(...points.map(p => p[1])) * 1.1, low = Math.min(...points.map(p => p[1])) * .8, px = i => 40 + i / (points.length - 1) * 540, py = v => 200 - (v - low) / (top - low) * 180, date = d => zurich(d + 'T12:00:00Z', {day: 'numeric', month: 'short'});
  return `<svg class="plot" viewBox="0 0 600 232" role="img" aria-label="Erreur de Vénus semaine après semaine">${[low, (top + low) / 2, top].map(v => `<path d="M40 ${py(v)}H580" stroke="#dfe5ee"/><text x="34" y="${py(v) + 4}" text-anchor="end">${num(v, 0)}</text>`).join('')}<path d="${points.map((p, i) => `${i ? 'L' : 'M'}${px(i).toFixed(1)} ${py(p[1]).toFixed(1)}`).join('')}" fill="none" stroke="#d9a14a" stroke-width="3" stroke-linejoin="round"/>${points.map((p, i) => `<circle cx="${px(i).toFixed(1)}" cy="${py(p[1]).toFixed(1)}" r="5" fill="#d9a14a"${tip(`Semaine du ${date(p[0])}`, [['Erreur moyenne', num(p[1])], ['Matchs', p[2]]])}/>`).join('')}<text x="40" y="226">${date(points[0][0])}</text><text x="580" y="226" text-anchor="end">${date(points[points.length - 1][0])}</text></svg>`;
}
function labSpread(rows) {
  const size = 5, half = 8, bins = Array(half * 2 + 1).fill(0);
  for (const r of rows) bins[Math.max(0, Math.min(half * 2, Math.round((r.real - r.venus) / size) + half))]++;
  const most = Math.max(...bins);
  return `<div class="hist" role="img" aria-label="Répartition des erreurs">${bins.map((n, i) => `<span${tip(i === half ? 'Pile sur la prévision' : `${signed((i - half) * size, 0)} points`, [['Matchs', n], ['Part', pct(n / rows.length)]])}><i class="${i > half ? 'up' : i < half ? 'down' : ''}" style="height:${(n / most * 100).toFixed(1)}%"></i></span>`).join('')}</div><div class="axis small soft"><span>−40 et moins</span><span>pile</span><span>+40 et plus</span></div>`;
}
async function pageLab() {
  const s = state.study;
  if (!s) return '<h1>Lab</h1><p class="empty">Le laboratoire ne répond pas. Recharge la page.</p>';
  const rows = labRows(), lined = rows.filter(r => r.line !== null && r.signal), won = lined.filter(r => (r.real > r.line) === (r.chance > r.price)).length, wide = lined.length ? wilson(won, lined.length) : null, c = state.coach, j = s.jupiter[Object.keys(s.jupiter).pop()];
  const goal = (name, done, target, note) => `<div class="trial"><div><b>${name}</b><span class="num">${done} / ${target}</span></div><progress value="${Math.min(done, target)}" max="${target}" aria-label="${name}"></progress><p class="small soft">${note}</p></div>`;
  return `<h1>Lab</h1><p class="lead">Où Vénus peut-elle aller plus loin ? Choisis un cas et regarde ce qu'il a donné sur la saison.</p>
    <section class="panel controls">${pick('labSignal', [['all', 'Tous les matchs'], ...Object.entries(SIGNAL).map(([k, v]) => [k, v[0]])], 'Signal')}${pick('labSide', [['all', 'Plus et moins'], ['over', 'Vénus dit plus'], ['under', 'Vénus dit moins']], 'Côté')}${pick('labLuna', [['all', 'Toutes absences'], ['strong', 'Absences fortes'], ['weak', 'Peu d\'absences']], 'Absences')}${pick('labSpan', [['all', 'Saison'], ['half', '2e moitié'], ['month', '30 derniers jours']], 'Période')}</section>
    ${rows.length ? `<section class="panel"><div class="verdict"><div><b class="num">${rows.length}</b>${rows.length > 1 ? 'matchs rejoués' : 'match rejoué'}</div><div><b class="num">${lined.length ? pct(won / lined.length) : '–'}</b>bon côté de la ligne${lined.length ? `, ${won} sur ${lined.length}` : ''}</div><div><b class="num">${wide ? `${pct(wide[0])} à ${pct(wide[1])}` : '–'}</b>ce qui reste possible à 95 %</div><div><b class="num">${num(average(rows.map(r => Math.abs(r.venus - r.real))))}</b>erreur moyenne sur le total</div></div><p class="small soft" style="margin-top:14px">${!wide ? 'Aucun match avec une ligne de marché dans ce cas.' : lined.length < 30 ? 'Trop peu de matchs pour en dire quelque chose.' : wide[0] > .53 ? 'Au-dessus de ce qu\'il faut pour couvrir les frais. À confirmer en direct : à force de filtrer, on finit toujours par trouver un cas qui brille.' : wide[1] < .5 ? 'Vénus s\'est plutôt trompée dans ce cas.' : 'Le hasard peut encore tout expliquer.'}</p></section>
    <div class="two even" style="margin-top:var(--gap)"><section class="panel"><h2>L'erreur au fil du temps</h2><p class="small soft">Plus bas, c'est mieux.</p>${labCurve(rows)}</section><section class="panel"><h2>De combien elle se trompe</h2><p class="small soft">À droite, le total réel était plus haut que prévu.</p>${labSpread(rows)}</section></div>` : '<p class="empty">Aucun match avec ces filtres.</p>'}
    <section class="panel" style="margin-top:var(--gap)"><h2>Les pistes à l'essai</h2><p class="small soft">Chaque seuil est fixé avant le premier match jugé.</p><div class="trials">${goal('Les deux mémoires d\'accord', c?.score?.settled || 0, 100, 'Un écart modéré et deux mémoires du même avis. Le cœur des choix de Coach.')}${goal('Les points par équipe', c?.experience?.find(e => e.group === 'team' && e.signal === 'agree')?.lines || 0, 200, 'Aucun historique de prix : on apprend en direct.')}${goal('Le Pont vers Jupiter', state.bridge?.games || 0, 200, `Sur la saison rejouée, ${num(Math.abs(j.bridge_gain.total[0]), 2)} point d'erreur en moins sur le total de Jupiter.`)}</div></section>
    ${moodLab(c?.intuitions)}${ultimateLab(c?.intuitions, state.ultimate)}`;
}

/* ---------- navigation ---------- */
const PAGES = {'': ['games', pageGames], direct: ['live', pageLive], coach: ['coach', pageCoach], equipes: ['teams', pageTeams], luna: ['luna', pageLuna], marche: ['market', pageMarket], journal: ['journal', pageJournal], lab: ['trust', pageLab]};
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
