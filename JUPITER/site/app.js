'use strict';
/* Jupiter site: reads the files written by jupiter/publish.py on the data branch. No figure is invented here. */
const LOCAL = ['localhost', '127.0.0.1'].includes(location.hostname);
const DATA = LOCAL ? 'data/' : 'https://raw.githubusercontent.com/sheed93/nba-totals-lab/data/data/jupiter/site/';
const SCORES = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=';
const O = window.JupiterOdds;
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
  sort: 'mean', search: '', stat: 'points', lines: {}, open: new Set(), market: 'all', finished: null};
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const ok = v => v !== null && v !== undefined && Number.isFinite(Number(v));
const num = (v, d = 1) => ok(v) ? (Number(v) + 1e-9).toFixed(d).replace('.', ',') : '–';
const signed = (v, d = 1) => ok(v) ? (v > 0 ? '+' : v < 0 ? '−' : '') + num(Math.abs(v), d) : '–';
const pct = v => ok(v) ? Math.round(v * 100) + ' %' : '–';
const cents = v => ok(v) ? Math.round(v * 100) + ' c' : '–';
const zurich = (t, o) => new Date(t).toLocaleString('fr-CH', {timeZone: 'Europe/Zurich', ...o});
const hour = t => zurich(t, {hour: '2-digit', minute: '2-digit'});
const team = c => (TEAMS[c] || [c])[0];
const color = c => (TEAMS[c] || ['', '#56627a'])[1];
const tile = c => `<span class="tile" style="background:${color(c)}">${esc(c)}</span>`;
const plural = (n, one, many) => `${n} ${n > 1 ? many || one + 's' : one}`;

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
    state.index = await getJSON(DATA + 'index.json?t=' + Date.now());
    state.error = null;
  } catch (error) { state.error = error; }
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
async function loadScores() {
  const day = state.index?.today;
  if (!day || !state.index.days.some(d => d.games.some(g => g.status !== 'FINAL' && Date.parse(g.tipoff) < Date.now() + 6e5))) return;
  for (const wanted of new Set([shiftDay(day, -1), day])) {
    try {
      const board = await getJSON(SCORES + wanted.replaceAll('-', ''), 8000);
      for (const event of board.events || []) {
        const type = event.status?.type || {}, sides = event.competitions?.[0]?.competitors || [];
        if (type.state === 'pre') { delete state.live[event.id]; continue; }
        const points = where => Number(sides.find(s => s.homeAway === where)?.score) || 0;
        state.live[event.id] = {home: points('home'), away: points('away'), over: !!type.completed, period: event.status.period, clock: event.status.displayClock};
      }
    } catch { /* The forecasts stay readable without live scores. */ }
  }
}
const shiftDay = (day, n) => new Date(Date.parse(day + 'T12:00:00Z') + n * 864e5).toISOString().slice(0, 10);
const allGames = () => (state.index?.days || []).flatMap(d => d.games.map(g => ({...g, day: d.day})));

/* ---------- one forecast ---------- */
const model = person => state.luna && person.candidate ? 'candidate' : 'base';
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
  const isTeam = kind === 'team', which = isTeam ? 'base' : model(item);
  const mean = meanOf(isTeam ? item.mean : item[which], stat), average = meanOf(item.average, stat);
  const key = [gameId, kind, item.id, stat].join('|');
  const line = state.lines[key] ?? startLine(game, kind, item.id, stat, average);
  const chance = O.over(state.index.odds, kind, stat, mean, line, which);
  const quote = quotesFor(game, kind, item.id, stat).find(q => q[3] === line);
  let actual = null;
  if (Array.isArray(item.actual)) actual = played(item.actual, stat, isTeam ? 0 : 1);
  return {key, mean, average, line, chance, which, quote, actual, range: O.range(state.index.odds, kind, stat, mean, which)};
}
function band(view, [min, max], without) {
  const at = v => Math.max(0, Math.min(100, (v - min) / (max - min) * 100)).toFixed(1) + '%', wide = (a, b) => ((Math.min(b, max) - Math.max(a, min)) / (max - min) * 100).toFixed(1) + '%';
  const [low, q1, q3, high] = view.range, place = parseFloat(at(view.mean));
  return `<div class="band" role="img" aria-label="Prévu ${num(view.mean)}. Huit fois sur dix entre ${Math.round(low)} et ${Math.round(high)}.${ok(view.actual) ? ' Réel ' + view.actual + '.' : ''}">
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
  const without = !isTeam && view.which === 'candidate' ? meanOf(item.base, stat) : null, shift = ok(without) && num(without) !== num(view.mean);
  const minutes = isTeam ? '' : item.minutes[view.which === 'candidate' ? 1 : 0];
  const outcome = ok(view.actual) ? `Réel ${view.actual}` : view.quote ? `Marché ${cents(view.quote[4])} à ${cents(view.quote[5])}` : 'Pas de prix serré';
  return `<article class="cast"><div class="line">
    <div class="who">${tile(isTeam ? item.id : item.team)}<div><b>${esc(isTeam ? team(item.id) : item.name)}</b>
      <small>${isTeam ? (item.rest === null ? '' : plural(item.rest, 'jour') + ' depuis le dernier match') : num(minutes, 0) + ' min prévues'}${shift ? `<br>Sans LUNA : ${num(without)}` : ''}</small> ${isTeam ? '' : chip(item, final)}</div></div>
    ${band(view, scale, shift ? without : null)}
    <div class="step" role="group" aria-label="Ligne ${esc(STAT[stat][0])}"><button type="button" data-line="${esc(view.key)}" data-to="${Math.max(.5, view.line - 1)}" aria-label="Baisser la ligne">−</button><output class="num">${num(view.line)}</output><button type="button" data-line="${esc(view.key)}" data-to="${view.line + 1}" aria-label="Monter la ligne">+</button></div>
    <div class="odd num"><div class="side-${side}"><span>${side === 'over' ? 'Plus' : 'Moins'} de ${num(view.line)}</span><span>${pct(side === 'over' ? view.chance : 1 - view.chance)}</span></div><small>${outcome}</small></div>
    <button class="more" type="button" data-open="${esc(view.key)}" aria-expanded="${open}" aria-label="Détail de ${esc(isTeam ? team(item.id) : item.name)}">›</button>
  </div>${open ? detail(game, kind, item, stat, view) : ''}</article>`;
}
function detail(game, kind, item, stat, view) {
  const isTeam = kind === 'team';
  const past = isTeam ? [] : item.last.map(r => ({label: (r[2] ? '' : '@') + r[1], value: played(r, stat, 4)})).filter(r => ok(r.value));
  const top = Math.max(view.line * 1.15, ...past.map(p => p.value), 1), hits = past.filter(p => p.value > view.line).length;
  const chart = isTeam ? teamForm(item) : past.length ? `<h3>${plural(past.length, 'dernier match', 'derniers matchs')}</h3>
    <p class="small soft">${hits} fois sur ${past.length} au-dessus de ${num(view.line)} ${esc(STAT[stat][1])}.</p>
    <div class="bars"><hr style="bottom:${(view.line / top * 86).toFixed(1)}%">${past.map(p => `<span><em style="font-style:normal">${p.value}</em><i class="${p.value > view.line ? 'up' : ''}" style="height:${(p.value / top * 86).toFixed(1)}%"></i></span>`).join('')}</div>
    <div class="names">${past.map(p => `<span>${esc(p.label)}</span>`).join('')}</div>` : '<p class="soft">Aucun match récent.</p>';
  const names = [...state.index.stats, ...(isTeam ? [] : [SUM])], real = Array.isArray(item.actual);
  const cell = (list, name) => `<td>${num(meanOf(list, name))}</td>`;
  const table = `<div class="scroll"><table><thead><tr><th>Statistique</th><th>Moyenne de saison</th><th>${isTeam ? 'Jupiter' : 'Sans LUNA'}</th>${isTeam ? '' : '<th>Avec LUNA</th>'}${real ? '<th>Réel</th>' : ''}</tr></thead><tbody>
    ${isTeam ? '' : `<tr><td>Minutes</td><td>${num(item.average_minutes)}</td><td>${num(item.minutes[0])}</td><td>${num(item.minutes[1])}</td>${real ? `<td><b>${item.actual[0]}</b></td>` : ''}</tr>`}
    ${names.map(n => `<tr><td>${esc(STAT[n][0])}</td>${cell(item.average, n)}${cell(isTeam ? item.mean : item.base, n)}${isTeam ? '' : cell(item.candidate, n)}${real ? `<td><b>${played(item.actual, n, isTeam ? 0 : 1)}</b></td>` : ''}</tr>`).join('')}</tbody></table></div>`;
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
function gameRow(g) {
  const score = scoreOf(g), shown = score || g.points, best = shown[0] >= shown[1];
  const side = (code, value, low) => `<div class="side ${low ? 'low' : ''}">${tile(code)}<span>${esc(team(code))}</span><span class="num">${ok(value) ? Math.round(value) : '–'}</span></div>`;
  const facts = [];
  if (score && g.points[0] !== null) facts.push(`Prévu <b>${Math.round(g.points[1])}–${Math.round(g.points[0])}</b>`);
  if (g.game) facts.push(`Total prévu <b>${num(g.game.total, 0)}</b>${ok(g.neptune?.line) ? ', marché <b>' + num(g.neptune.line) + '</b>' : ''}`);
  if (g.players) facts.push(`<b>${g.players * 8 + 14}</b> pronostics${g.quotes ? ', ' + plural(g.quotes, 'prix', 'prix') : ''}`);
  if (g.luna) facts.push(`<b class="luna-tag">LUNA</b> ${g.luna.out.length ? `${plural(g.luna.out.length, 'absent récent', 'absents récents')} : ${esc(g.luna.out.slice(0, 2).join(', '))}${g.luna.out.length > 2 ? '…' : ''}` : 'aucun absent récent important'}`);
  if (!g.players) facts.push('Match joué avant le lancement de Jupiter');
  const chance = g.game?.home_wins;
  return `<a class="row" href="#/match/${esc(g.id)}">${gameTime(g)}
    <div>${side(g.away, shown[1], best)}${side(g.home, shown[0], !best)}</div>
    <div class="win">${ok(chance) ? `<div class="chances num"><span>${esc(g.away)} ${pct(1 - chance)}</span><span>${pct(chance)} ${esc(g.home)}</span></div><div class="split"><i style="width:${100 - chance * 100}%;background:${color(g.away)}"></i><i style="width:${chance * 100}%;background:${color(g.home)}"></i></div>` : ''}</div>
    <div class="facts">${facts.map(f => `<span>${f}</span>`).join('')}</div><span class="go" aria-hidden="true">›</span></a>`;
}
function dayName(day) {
  const gap = Math.round((Date.parse(day) - Date.parse(state.index.today)) / 864e5);
  return {'-1': 'Nuit dernière', 0: 'Cette nuit', 1: 'Demain'}[gap] || new Date(day + 'T12:00:00Z').toLocaleDateString('fr-CH', {weekday: 'long', day: 'numeric', month: 'long'});
}
function gapRow(g, item) {
  const [edge, kind, , name, stat, line, side] = item;
  return `<a class="gap" href="#/match/${esc(g.id)}"><b>${esc(kind === 'team' ? team(name) : name)}</b><span class="num side-${side}">${signed(edge * 100, 0)} c</span>
    <span class="small soft">${side === 'over' ? 'Plus' : 'Moins'} de ${num(line)} ${esc(STAT[stat][1])}</span><span class="small soft">${esc(g.away)}–${esc(g.home)}</span></a>`;
}
function proof() {
  const r = state.index.results, duel = r.comparison, base = r.models?.[state.index.models.base], paper = r.market;
  const meter = (label, done, goal) => `<div class="meter"><div><span>${label}</span><b class="num">${done} / ${goal}</b></div><progress value="${done}" max="${goal}" aria-label="${label}"></progress></div>`;
  return meter('Matchs jugés, moteur sans LUNA', base?.games_settled || 0, 400) + meter('Matchs jugés, moteur avec LUNA', duel?.games || 0, 400) + meter('Matchs avec un prix à l\'épreuve', paper?.all?.games || 0, 200);
}
function pageGames() {
  const days = state.index.days.filter(d => d.day >= state.index.today || d.day === shiftDay(state.index.today, -1));
  if (!days.length) return '<h1>Aucun match au programme</h1><p class="lead">Les prochains matchs apparaissent ici 36 heures avant leur début.</p>';
  if (!days.some(d => d.day === state.day)) state.day = (days.find(d => d.day >= state.index.today) || days[days.length - 1]).day;
  const now = days.find(d => d.day === state.day), n = now.games.length;
  const gaps = now.games.filter(g => g.status !== 'FINAL').flatMap(g => g.gaps.map(x => [g, x])).sort((a, b) => b[1][0] - a[1][0]).slice(0, 6);
  return `<h1>${plural(n, 'match')} ${dayName(now.day).toLowerCase()}</h1>
    <p class="lead">Choisis un match pour voir tous les pronostics : équipes, joueurs, et comparaison avec le marché.</p>
    <div class="pick days" role="group" aria-label="Jour">${days.map(d => `<button type="button" data-day="${d.day}" aria-pressed="${d === now}">${dayName(d.day)}</button>`).join('')}</div>
    <div class="cols"><section class="panel games" aria-label="Matchs">${now.games.map(gameRow).join('')}</section>
    <aside>${lunaBrief(now)}<section class="panel"><h2>Écarts avec le marché</h2><p class="small soft">Avantage calculé au prix réel, frais compris. Rien ne prouve encore qu'il existe.</p>
      ${gaps.length ? gaps.map(([g, x]) => gapRow(g, x)).join('') : '<p class="small soft" style="margin-top:12px">Les prix sont relevés 12 heures avant chaque match.</p>'}</section>
    <section class="panel"><h2>Où en est la preuve</h2>${proof()}<p class="small" style="margin-top:14px"><a href="#/fiabilite">Voir la fiabilité</a></p></section></aside></div>`;
}

const moveRow = (name, code, minutes, points) => `<div class="move"><span><b>${esc(name)}</b> <span class="soft small">${esc(code)}</span></span><span class="num side-${minutes > 0 ? 'over' : 'under'}">${signed(minutes, 0)} min, ${signed(points)} pts</span></div>`;
function lunaBrief(day) {
  const moves = day.games.filter(g => g.status !== 'FINAL').flatMap(g => g.moves || []).sort((a, b) => Math.abs(b[3]) - Math.abs(a[3])).slice(0, 5);
  if (!moves.length) return '';
  return `<section class="panel night"><h2>Ce que LUNA change</h2><p class="small soft">Joueurs dont la prévision bouge le plus à cause des absences annoncées.</p>${moves.map(m => moveRow(...m)).join('')}
    <p class="small" style="margin-top:12px"><a href="#/luna">Tout voir avec LUNA</a></p></section>`;
}
async function pageLuna() {
  const games = await upcoming(), v = state.replay?.comparison, r = state.replay;
  const row = (name, key) => `<tr><td>${name}</td><td>${num(r.base.players[key].engine_mae, 2)}</td><td><b>${num(r.candidate.players[key].engine_mae, 2)}</b></td><td>${v[key].difference_95[1] < 0 ? 'gain en rejeu' : 'non démontré'}</td></tr>`;
  const days = [...new Set(games.map(([id]) => allGames().find(g => g.id === id).day))];
  return `<h1>Les matchs vus par LUNA</h1><p class="lead">LUNA lit les absences annoncées. Jupiter en déduit qui jouera plus, qui jouera moins, et corrige les pronostics des joueurs.</p>
    ${games.length ? days.map(day => `<h2 style="margin:28px 2px 12px">${dayName(day)}</h2><div class="two">${games.filter(([id]) => allGames().find(g => g.id === id).day === day).map(([id, game]) => lunaCard(id, game)).join('')}</div>`).join('') : '<p class="empty">Aucun match à venir. Les absences arrivent avec les prochaines prévisions.</p>'}
    ${v ? `<section class="panel" style="margin-top:28px"><h2>Est-ce que LUNA aide ?</h2><p class="small soft">Erreur moyenne par joueur, rejeu sur ${r.games} matchs. En direct : ${state.index.results.comparison?.games || 0} matchs jugés sur 400.</p>
      <div class="scroll" style="margin-top:12px"><table><thead><tr><th>Statistique</th><th>Sans LUNA</th><th>Avec LUNA</th><th>Résultat</th></tr></thead><tbody>${row('Minutes', 'minutes')}${state.index.stats.map(s => row(STAT[s][0], s)).join('')}</tbody></table></div>
      <p class="small soft" style="margin-top:12px">LUNA change les joueurs, pas les équipes : pour elles, aucun gain n'a été démontré.</p></section>` : ''}`;
}
/* A long absence is already in every average: only the recent ones move the forecasts. */
function lunaAbsences(game) {
  const recent = p => p.last.length && game.teams[p.team].form.length && p.last[p.last.length - 1][0] >= game.teams[p.team].form[0][0];
  const list = (word, keep) => game.players.filter(p => p.listed === word && keep(p)).sort((a, b) => b.average[0] - a.average[0]);
  const names = people => people.map(p => `${esc(p.name)} <span class="soft small">${esc(p.team)}, ${num(p.average[0])} pts de moyenne</span>`).join('<br>');
  const out = list('Out', recent), maybe = list('Day-To-Day', () => true), long = list('Out', p => !recent(p));
  return `${out.length ? `<h3 class="gapless">Absents récents</h3><p>${names(out)}</p>` : ''}${maybe.length ? `<h3 class="gapless">Incertains</h3><p>${names(maybe)}</p>` : ''}
    ${!out.length && !maybe.length ? '<p style="margin-top:12px">Aucun absent récent, aucun joueur incertain.</p>' : ''}
    ${long.length ? `<p class="small soft" style="margin-top:12px">Absents depuis longtemps, déjà compris dans les moyennes : ${long.map(p => esc(p.name)).join(', ')}.</p>` : ''}`;
}
function lunaCard(id, game) {
  const moves = lunaMoves(game, 5);
  return `<section class="panel"><h2><a class="plain" href="#/match/${esc(id)}">${esc(team(game.away))} – ${esc(team(game.home))}</a></h2>
    <p class="small soft">${hour(game.tipoff)}${game.luna ? `, absence selon l\'indice LUNA : ${esc(game.luna.level.toLowerCase())}` : ''}</p>${lunaAbsences(game)}
    ${moves.length ? `<h3 class="gapless">Ce que ça change</h3>${moves.map(m => moveRow(...m)).join('')}` : '<p class="small soft" style="margin-top:12px">Aucun joueur ne gagne ou ne perd 2 minutes.</p>'}</section>`;
}
const lunaMoves = (game, most) => game.players.filter(p => p.candidate && p.listed !== 'Out' && Math.abs(p.minutes[1] - p.minutes[0]) >= 2)
  .map(p => [p.name, p.team, p.minutes[1] - p.minutes[0], p.candidate[0] - p.base[0]]).sort((a, b) => Math.abs(b[2]) - Math.abs(a[2])).slice(0, most);

async function pageMatch(id) {
  const summary = allGames().find(g => g.id === id), day = summary && await loadDay(summary.day), game = day?.games[id];
  if (!game) return `<a class="back" href="#/">‹ Matchs</a><h1>Ce match n'est plus affiché</h1><p class="lead">Jupiter garde ici les cinq derniers jours. Reviens à la liste pour en choisir un autre.</p>`;
  for (const code of [game.home, game.away]) game.teams[code].id = code;
  const final = game.status === 'FINAL', score = scoreOf(summary), live = state.live[id], hasForecast = !!game.game;
  const points = code => score ? score[code === game.home ? 0 : 1] : Math.round(game.teams[code].mean?.[0]);
  const side = code => `<div>${tile(code)}<h1>${esc(team(code))}</h1><span class="pts num">${ok(points(code)) ? points(code) : '–'}</span><span class="small soft">${score && hasForecast ? 'prévu ' + num(game.teams[code].mean[0], 0) : code === game.home ? 'à domicile' : 'à l\'extérieur'}</span></div>`;
  const status = final || live?.over ? '<b>Terminé</b>' : live ? `<b>En cours</b>${live.period > 4 ? 'Prolongation' : 'Quart-temps ' + live.period}, ${esc(live.clock)}` : `<b class="num">${hour(game.tipoff)}</b>${zurich(game.tipoff, {weekday: 'long', day: 'numeric', month: 'long'})}`;
  const chance = game.game?.home_wins;
  const touched = game.players.filter(p => p.candidate && Math.abs(p.minutes[1] - p.minutes[0]) >= 2).length;
  const tabs = [['summary', 'Résumé'], ...Object.entries(STAT).map(([k, v]) => [k, v[0]]), ['teams', 'Équipes']];
  if (!tabs.some(t => t[0] === state.tab)) state.tab = 'summary';
  return `<a class="back" href="#/">‹ Matchs</a>
  <section class="panel"><div class="duel">${side(game.away)}<div class="mid">${status}</div>${side(game.home)}</div>
    ${ok(chance) ? `<div class="versus"><div class="chances num"><span>${esc(team(game.away))}, chance de gagner ${pct(1 - chance)}</span><span>${pct(chance)}, ${esc(team(game.home))}</span></div><div class="split"><i style="width:${100 - chance * 100}%;background:${color(game.away)}"></i><i style="width:${chance * 100}%;background:${color(game.home)}"></i></div></div>` : ''}</section>
  ${!hasForecast ? '<p class="empty">Jupiter n\'avait pas encore de prévision pour ce match.</p>' : `
  <section class="lens" aria-label="Lunette LUNA"><p><b>Lunette LUNA</b><br>${state.luna ? `Les absences annoncées sont prises en compte : ${plural(touched, 'joueur gagne ou perd', 'joueurs gagnent ou perdent')} au moins 2 minutes.` : 'Les absences sont ignorées : chaque joueur garde son rythme habituel.'}</p>
    <div class="switch" role="group" aria-label="Lunette LUNA"><button type="button" data-luna="0" aria-pressed="${!state.luna}">Sans LUNA</button><button type="button" data-luna="1" aria-pressed="${state.luna}">Avec LUNA</button></div></section>
  <div class="tabs"><div class="pick" role="tablist" aria-label="Catégories">${tabs.map(([k, v]) => `<button type="button" role="tab" data-tab="${k}" aria-selected="${k === state.tab}">${esc(v)}</button>`).join('')}</div></div>
  ${state.tab === 'summary' ? matchSummary(game, id) : state.tab === 'teams' ? matchTeams(game, id) : matchPlayers(game, id)}`}`;
}
const castHelp = final => `<p class="small soft" style="margin:12px 2px 0">La bande montre où le résultat tombe huit fois sur dix, sa partie foncée une fois sur deux. Trait noir : la prévision. Pointillé : la ligne, que tu peux changer.${state.luna ? ' Trait gris : la prévision sans LUNA.' : ''}${final ? ' Point vert : le résultat.' : ' Les chances supposent que le joueur joue.'}</p>`;
function matchPlayers(game, id) {
  const stat = state.tab;
  let people = game.players.filter(p => (!state.team || p.team === state.team) && (!state.priced || quotesFor(game, 'player', p.id, stat).length)
    && (!state.touched || (p.candidate && Math.abs(p.minutes[1] - p.minutes[0]) >= 2)));
  const views = new Map(people.map(p => [p, read(game, id, 'player', p, stat)]));
  const by = {mean: p => -views.get(p).mean, chance: p => -Math.abs(views.get(p).chance - .5), rise: p => -(views.get(p).mean - views.get(p).average)}[state.sort];
  people = people.sort((a, b) => by(a) - by(b));
  const max = Math.max(...game.players.map(p => O.range(state.index.odds, 'player', stat, meanOf(p[model(p)], stat), model(p))[3]), ...people.map(p => views.get(p).actual || 0), 1) * 1.05, scale = [0, max];
  return `<div class="tools"><select data-set="team" aria-label="Équipe"><option value="">Les deux équipes</option>${[game.away, game.home].map(c => `<option value="${c}" ${state.team === c ? 'selected' : ''}>${esc(team(c))}</option>`).join('')}</select>
    <select data-set="sort" aria-label="Trier"><option value="mean">Plus haute prévision</option><option value="chance" ${state.sort === 'chance' ? 'selected' : ''}>Chance la plus nette</option><option value="rise" ${state.sort === 'rise' ? 'selected' : ''}>En hausse sur sa moyenne</option></select>
    <label class="check"><input type="checkbox" data-flag="priced" ${state.priced ? 'checked' : ''}>Avec un prix de marché</label>
    <label class="check"><input type="checkbox" data-flag="touched" ${state.touched ? 'checked' : ''}>Touchés par LUNA</label></div>
    <section class="panel list">${people.length ? people.map(p => castRow(game, id, 'player', p, stat, scale)).join('') : '<p class="empty">Aucun joueur avec ces filtres. Retires-en un pour revoir la liste.</p>'}</section>${castHelp(game.status === 'FINAL')}`;
}
function matchTeams(game, id) {
  return state.index.stats.map(stat => {
    const both = [game.away, game.home].map(c => game.teams[c]);
    const ends = both.flatMap(t => [...O.range(state.index.odds, 'team', stat, meanOf(t.mean, stat), 'base'), ...(t.actual ? [meanOf(t.actual, stat)] : [])]);
    const margin = (Math.max(...ends) - Math.min(...ends)) * .35, scale = [Math.max(0, Math.floor(Math.min(...ends) - margin)), Math.ceil(Math.max(...ends) + margin)];
    return `<section class="panel list"><h2 style="padding:16px 20px 4px">${esc(STAT[stat][0])}</h2>${both.map(t => castRow(game, id, 'team', t, stat, scale)).join('')}</section>`;
  }).join('') + castHelp(game.status === 'FINAL') + '<p class="small soft" style="margin:6px 2px 0">La lunette LUNA ne change pas les équipes : aucun gain n\'a été démontré pour elles.</p>';
}
function matchSummary(game, id) {
  const leaders = ['points', 'rebounds', 'assists', 'three_pointers_made'].map(stat => {
    const top = game.players.filter(p => p.listed !== 'Out' || game.status === 'FINAL').map(p => [p, meanOf(p[model(p)], stat)]).sort((a, b) => b[1] - a[1]).slice(0, 5), max = top[0]?.[1] || 1;
    return `<section class="panel"><h2>${esc(STAT[stat][0])}</h2><div class="leaders">${top.map(([p, v]) => `<div class="leader"><b>${esc(p.name)} <span class="soft small">${esc(p.team)}</span></b><span class="num">${num(v)}</span><div class="bar"><i style="width:${v / max * 100}%;background:${color(p.team)}"></i></div></div>`).join('')}</div>
      <p class="small" style="margin-top:6px"><button class="link" type="button" data-tab="${stat}">Tous les joueurs</button></p></section>`;
  });
  const forms = [game.away, game.home].map(c => `<section class="panel"><h2>${esc(team(c))}</h2><p class="small soft">${game.teams[c].rest === null ? '' : plural(game.teams[c].rest, 'jour') + ' depuis le dernier match.'}</p>${teamForm(game.teams[c])}</section>`).join('');
  return `<div class="two"><div class="stack">${totalPanel(game)}${forms}</div>${lunaPanel(game)}</div><div class="two" style="margin-top:var(--gap)">${leaders.join('')}</div>`;
}
function totalPanel(game) {
  const n = game.neptune || {}, total = game.game.total, real = game.teams[game.home].actual ? game.teams[game.home].actual[0] + game.teams[game.away].actual[0] : null;
  const marks = [['Jupiter', total, '#96651a'], ['Neptune', n.total, 'var(--good)'], ['Marché', n.line, 'var(--ink)'], ['Réel', real, 'var(--bad)']].filter(m => ok(m[1])).sort((a, b) => a[1] - b[1]);
  const low = Math.min(...marks.map(m => m[1])) - 6, high = Math.max(...marks.map(m => m[1])) + 6;
  return `<section class="panel"><h2>Total de points</h2><p class="small soft">Les deux équipes ensemble.</p>
    <div class="scale">${marks.map((m, i) => `<span class="num ${i % 2 ? 'dn' : 'up'}" style="left:${((m[1] - low) / (high - low) * 100).toFixed(1)}%;color:${m[2]}"><b>${m[0]} ${num(m[1])}</b></span>`).join('')}</div>
    <p class="small" style="margin-top:14px">${ok(n.line) ? `Pour Jupiter, plus de ${num(n.line)} points : <b>${pct(O.total(state.index.odds, total, n.line))}</b>. Marché : <b>${ok(n.over) ? pct(n.over / 100) : '–'}</b>.` : 'Pas de ligne de marché reconnue pour ce total.'}</p>
    <p class="small soft">Écart prévu : ${esc(team(game.game.margin >= 0 ? game.home : game.away))} de ${num(Math.abs(game.game.margin))} points.</p></section>`;
}
function lunaPanel(game) {
  const luna = game.luna, moves = lunaMoves(game, 6);
  return `<section class="panel"><h2>Ce que voit LUNA</h2>${luna ? `<p class="small soft">Indice d'absence du match : ${esc(luna.level.toLowerCase())}.</p>` : ''}${lunaAbsences(game)}
    ${moves.length ? `<h3 style="margin-top:16px">Qui en profite, qui y perd</h3>${moves.map(m => moveRow(...m)).join('')}` : ''}</section>`;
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
  return Math.abs(by) < .05 ? '<span class="soft">0</span>' : `<span class="side-${by > 0 ? 'over' : 'under'}">${signed(by)}</span>`;
}
async function pagePlayers() {
  const stat = state.stat, words = state.search.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  const clean = s => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  const rows = (await upcoming()).flatMap(([id, game]) => game.players.map(p => ({id, game, p})))
    .filter(r => r.p.listed !== 'Out' && (!words || clean(r.p.name + ' ' + team(r.p.team) + ' ' + r.p.team).includes(words)))
    .map(r => ({...r, v: read(r.game, r.id, 'player', r.p, stat)})).sort((a, b) => b.v.mean - a.v.mean);
  return `<h1>Tous les joueurs à venir</h1><p class="lead">Classés par prévision. Les joueurs annoncés absents ne sont pas listés. Lunette LUNA ${state.luna ? 'active' : 'coupée'}.</p>
    <div class="tools" style="margin-top:22px"><input id="search" type="search" placeholder="Chercher un joueur ou une équipe" value="${esc(state.search)}" aria-label="Chercher un joueur ou une équipe">
    <select data-set="stat" aria-label="Statistique">${Object.entries(STAT).map(([k, v]) => `<option value="${k}" ${k === stat ? 'selected' : ''}>${esc(v[0])}</option>`).join('')}</select></div>
    <section class="panel scroll">${rows.length ? `<table class="people"><thead><tr><th>Joueur</th><th>Match</th><th>Moyenne</th><th>Prévu</th><th>LUNA</th><th>Ligne</th><th>Plus</th><th>Moins</th></tr></thead><tbody>${rows.slice(0, 120).map(r =>
    `<tr><td><a href="#/match/${esc(r.id)}" data-goto="${stat}"><b>${esc(r.p.name)}</b></a> ${chip(r.p, false)}</td><td>${esc(r.game.away)}–${esc(r.game.home)}</td><td>${num(r.v.average)}</td><td><b>${num(r.v.mean)}</b></td><td>${lunaShift(r.p, stat)}</td><td>${num(r.v.line)}</td><td>${pct(r.v.chance)}</td><td>${pct(1 - r.v.chance)}</td></tr>`).join('')}</tbody></table>${rows.length > 120 ? `<p class="small soft" style="margin-top:12px">120 premiers sur ${rows.length}. Affine la recherche pour voir les autres.</p>` : ''}` : '<p class="empty">Aucun joueur trouvé. Vérifie le nom ou efface la recherche.</p>'}</section>`;
}
async function pageMarket() {
  const lines = [], rule = state.index.rule, trust = state.index.results.confidence || {};
  for (const [id, game] of await upcoming()) for (const q of game.quotes) {
    const [kind, who, stat, line, bid, ask, liquidity] = q, person = kind === 'player' ? game.players.find(p => p.id === who) : null;
    if (kind === 'player' && (!person || person.listed)) continue;
    const which = kind === 'team' ? 'base' : person.candidate ? 'candidate' : 'base', mean = meanOf(kind === 'team' ? game.teams[who].mean : person[which], stat);
    const chance = O.over(state.index.odds, kind, stat, mean, line, which), best = O.best(rule, chance, bid, ask);
    lines.push({id, game, kind, name: kind === 'team' ? team(who) : person.name, stat, line, bid, ask, liquidity, chance, best, trust: trust[kind + '.' + stat]?.trust || 0});
  }
  const shown = lines.filter(l => state.market === 'all' || (state.market === 'team' ? l.kind === 'team' : state.market === 'edge' ? l.best.edge >= rule.min_edge : l.kind === 'player')).sort((a, b) => b.best.edge - a.best.edge);
  const capture = state.index.prices.last_capture || {}, seen = Object.values(capture).reduce((a, c) => a + (c.markets || 0), 0), kept = Object.values(capture).reduce((a, c) => a + (c.kept || 0), 0);
  return `<h1>Jupiter face au marché</h1><p class="lead">Chaque ligne Polymarket avec un écart d'au plus ${Math.round(rule.max_spread * 100)} centimes entre achat et vente, relevée dans les 12 heures avant le match.</p>
    <p class="warn" style="margin-top:18px"><b>Avantage non démontré.</b> Sur les points d'équipe déjà réglés cette saison, le marché s'est moins trompé que Jupiter. La confiance reste à 0 % tant que les vrais prix n'ont pas prouvé le contraire.</p>
    <div class="pick days" role="group" aria-label="Filtrer">${[['all', 'Tout'], ['team', 'Équipes'], ['player', 'Joueurs'], ['edge', `Écart d'au moins ${Math.round(rule.min_edge * 100)} c`]].map(([k, v]) => `<button type="button" data-market="${k}" aria-pressed="${state.market === k}">${v}</button>`).join('')}</div>
    <section class="panel scroll" style="margin-top:16px">${shown.length ? `<table class="market"><thead><tr><th>Pronostic</th><th>Match</th><th>Jupiter</th><th>Prix <span class="wide-only">payé, frais compris</span></th><th>Écart</th><th>Confiance</th><th>Liquidité</th></tr></thead><tbody>${shown.slice(0, 150).map(l =>
    `<tr><td><a href="#/match/${esc(l.id)}" data-goto="${l.kind === 'team' ? 'teams' : l.stat}"><b>${esc(l.name)}</b></a><br><span class="small side-${l.best.side}">${l.best.side === 'over' ? 'Plus' : 'Moins'} de ${num(l.line)} ${esc(STAT[l.stat][1])}</span></td><td>${esc(l.game.away)}–${esc(l.game.home)}</td><td><b>${pct(l.best.side === 'over' ? l.chance : 1 - l.chance)}</b></td><td>${num(l.best.cost * 100)} c</td><td>${signed(l.best.edge * 100)} c</td><td>${pct(l.trust)}</td><td>${l.liquidity.toLocaleString('fr-CH')} $</td></tr>`).join('')}</tbody></table>` : '<p class="empty">Aucun prix serré pour ce filtre. Les prix arrivent 12 heures avant chaque match.</p>'}</section>
    ${seen ? `<p class="small soft" style="margin:12px 2px">Dernier relevé ${zurich(state.index.prices.generated_at, {weekday: 'long', hour: '2-digit', minute: '2-digit'})} : ${seen} marchés vus, ${kept} avec un écart assez serré pour être retenus.</p>` : ''}`;
}
async function pageResults() {
  const days = [];
  for (const d of [...state.index.days].reverse()) {
    const day = await loadDay(d.day), done = Object.entries(day?.games || {}).filter(([, g]) => g.status === 'FINAL');
    if (done.length) days.push([d.day, done, d.games]);
  }
  const judged = days.flatMap(([, list]) => list).filter(([, g]) => g.game), r = state.index.results, base = r.models?.[state.index.models.base], duel = r.comparison?.players || {};
  const rows = judged.flatMap(([, g]) => g.players.filter(p => Array.isArray(p.actual) && p.average_minutes >= 20));
  const mae = (list, stat, key) => { const e = list.map(p => Math.abs(meanOf(p[key] || p.base, stat) - played(p.actual, stat, 1))); return e.reduce((a, b) => a + b, 0) / e.length; };
  const right = judged.filter(([, g]) => (g.teams[g.home].actual[0] > g.teams[g.away].actual[0]) === (g.game.home_wins > .5)).length;
  return `<h1>Résultats</h1><p class="lead">Chaque prévision est enregistrée avant le match et n'est jamais modifiée. Voici ce qu'elle valait.</p>
    ${judged.length ? `<section class="panel" style="margin-top:22px"><h2>Cinq derniers jours</h2><p class="soft small">${plural(judged.length, 'match')}, ${plural(rows.length, 'joueur')} à 20 minutes ou plus. Vainqueur trouvé ${right} fois sur ${judged.length}.${judged.length < 30 ? ' Trop peu pour conclure.' : ''}</p>
      <div class="scroll" style="margin-top:12px"><table><thead><tr><th>Erreur moyenne</th><th>Moyenne de saison</th><th>Sans LUNA</th><th>Avec LUNA</th></tr></thead><tbody>${rows.length ? Object.keys(STAT).map(s => `<tr><td>${esc(STAT[s][0])}</td><td>${num(mae(rows, s, 'average'), 2)}</td><td>${num(mae(rows, s, 'base'), 2)}</td><td>${num(mae(rows, s, 'candidate'), 2)}</td></tr>`).join('') : ''}</tbody></table></div></section>`
    : `<section class="panel" style="margin-top:22px"><h2>Premiers résultats demain matin</h2><p class="soft">Jupiter a commencé à enregistrer ses prévisions le 30 décembre 2026. Les matchs terminés avant cette date sont listés, sans pronostic.</p></section>`}
    ${paperPanel(r.market)}
    ${days.map(([day, , list]) => `<h2 style="margin:28px 2px 12px">${dayName(day)}</h2><section class="panel games">${list.filter(g => g.status === 'FINAL').map(gameRow).join('')}</section>`).join('')}`;
}
function paperPanel(paper) {
  const a = paper?.all;
  return `<section class="panel"><h2>Suivi sur le papier</h2><p class="small soft">Première fois où l'écart atteint ${Math.round(state.index.rule.min_edge * 100)} centimes, au prix réel et frais compris. Aucun pari n'est passé.</p>
    ${a ? `<div class="verdict"><div><b class="num">${a.won} / ${a.positions}</b>positions gagnées</div><div><b class="num">${signed(a.mean_gain * 100)} c</b>gain moyen par part</div><div><b class="num">${signed(a.gain_95[0] * 100)} à ${signed(a.gain_95[1] * 100)} c</b>intervalle à 95 %</div><div><b class="num">${a.games}</b>${a.games > 1 ? 'matchs' : 'match'}, verdict à 200 puis 400</div></div>` : '<p style="margin-top:12px">Aucune position réglée pour l\'instant.</p>'}</section>`;
}
function calibration(points) {
  const at = v => 30 + v * 250, up = v => 270 - v * 250, most = Math.max(...points.map(p => p[2]));
  return `<svg class="plot" viewBox="0 0 300 300" style="max-width:360px" role="img" aria-label="Chances annoncées et résultats observés"><path d="M30 270H280M30 270V20" stroke="#dfe5ee" fill="none"/><path d="M30 270L280 20" stroke="#8590a5" stroke-dasharray="4 5"/>
    ${[0, .5, 1].map(v => `<text x="${at(v)}" y="288" text-anchor="middle">${v * 100} %</text><text x="24" y="${up(v) + 4}" text-anchor="end">${v * 100}</text>`).join('')}
    ${points.map(p => `<circle cx="${at(p[0])}" cy="${up(p[1])}" r="${(4 + 9 * Math.sqrt(p[2] / most)).toFixed(1)}" fill="#d9a14a" stroke="#161d33"><title>Annoncé ${pct(p[0])}, arrivé ${pct(p[1])}, ${p[2]} cas</title></circle>`).join('')}</svg>`;
}
function pageTrust() {
  const x = state.replay, r = state.index.results, d = state.index.data, names = ['points', 'rebounds', 'assists', 'three_pointers_made', 'steals', 'blocks', 'turnovers'];
  const status = r.announced_status || {}, trust = r.confidence || {}, stat = STAT[state.stat] && state.stat !== SUM ? state.stat : 'points';
  const word = {COLLECTING: 'En collecte', NOT_PROVEN: 'Non prouvé', PROVEN: 'Prouvé'};
  const better = i => i[1] < 0 ? 'gain démontré' : i[0] > 0 ? 'moins bon' : 'non démontré';
  return `<h1>Peut-on s'y fier ?</h1><p class="lead">Les prévisions battent la moyenne de saison et les chances annoncées sont justes. En revanche, rien ne prouve qu'elles battent le marché.</p>
    <section class="panel" style="margin-top:22px"><h2>En direct, depuis le 30 décembre 2026</h2><p class="small soft">Seules ces mesures comptent pour le verdict. Les seuils ont été fixés avant la première prévision.</p>${proof()}</section>
    ${x ? `<section class="panel"><h2>Rejeu sur ${x.games} matchs de cette saison</h2><p class="small soft">${esc(x.note)}</p><div class="scroll" style="margin-top:12px"><table><thead><tr><th>Erreur moyenne par joueur</th><th>Moyenne de saison</th><th>Sans LUNA</th><th>Avec LUNA</th><th>Apport de LUNA</th></tr></thead><tbody>
      ${['minutes', ...names].map(n => { const b = x.base.players[n], c = x.candidate.players[n], v = x.comparison[n]; return `<tr><td>${n === 'minutes' ? 'Minutes' : esc(STAT[n][0])}</td><td>${num(b.season_average_mae, 2)}</td><td>${num(b.engine_mae, 2)}</td><td><b>${num(c.engine_mae, 2)}</b></td><td>${better(v.difference_95)}</td></tr>`; }).join('')}</tbody></table></div></section>
    <div class="two" style="margin-top:var(--gap)"><section class="panel"><h2>Les chances sont-elles justes ?</h2><p class="small soft">Un point sur la diagonale : ce qui est annoncé arrive aussi souvent que prévu.</p>
      <div class="tools" style="margin:12px 0 0"><select data-set="stat" aria-label="Statistique">${names.map(n => `<option value="${n}" ${n === stat ? 'selected' : ''}>${esc(STAT[n][0])}, joueurs</option>`).join('')}</select></div>${calibration(x.chances.candidate['player.' + stat].announced_observed_cases.filter(p => p[2] >= 20))}</section>
    <section class="panel"><h2>Vainqueur du match</h2><p class="small soft">Trouvé ${pct(x.winner.right)} du temps sur ${x.winner.games} matchs.</p>${calibration(x.winner.announced_observed_cases)}</section></div>
    <section class="panel"><h2>Contre le marché, points d'équipe</h2><p>Erreur du marché : <b>${num(x.market_teams.market_mae, 2)}</b> points. Erreur de Jupiter : <b>${num(x.market_teams.jupiter_mae, 2)}</b>, sur ${x.market_teams.cases} cas. Le marché fait mieux.</p></section>` : ''}
    <section class="panel"><h2>Note de confiance</h2><p class="small soft">Part de l'écart avec le marché que Jupiter a le droit de croire. Elle quitte 0 % seulement après ${200} matchs et une preuve à 95 %.</p>
      ${Object.keys(trust).length ? `<div class="scroll" style="margin-top:12px"><table><thead><tr><th>Pronostic</th><th>Matchs</th><th>État</th><th>Confiance</th></tr></thead><tbody>${Object.entries(trust).map(([k, v]) => { const [kind, s] = k.split('.'); return `<tr><td>${esc(STAT[s][0])}, ${kind === 'team' ? 'équipes' : 'joueurs'}</td><td>${v.games} / ${v.games_required}</td><td>${word[v.status]}</td><td><b>${pct(v.trust)}</b></td></tr>`; }).join('')}</tbody></table></div>` : '<p style="margin-top:12px">Premiers prix en cours de collecte. Confiance : <b>0 %</b> partout.</p>'}</section>
    <div class="two" style="margin-top:var(--gap)"><section class="panel"><h2>Joueurs annoncés incertains</h2><p class="small soft">Jupiter suppose qu'ils jouent une fois sur deux. Voici la réalité.</p>${Object.keys(status).length ? `<div class="scroll" style="margin-top:12px"><table><thead><tr><th>Annonce</th><th>Joueurs</th><th>Ont joué</th></tr></thead><tbody>${Object.entries(status).map(([k, v]) => `<tr><td>${{'Day-To-Day': 'Incertain', Out: 'Absent', NOT_LISTED: 'Rien annoncé', UNKNOWN: 'Rapport manquant'}[k] || esc(k)}</td><td>${v.forecasts}</td><td>${pct(v.played / v.forecasts)}</td></tr>`).join('')}</tbody></table></div>` : '<p style="margin-top:12px">Les premiers matchs seront comptés demain matin.</p>'}</section>
    <section class="panel"><h2>État des données</h2><div class="scroll"><table><tbody><tr><td>Matchs de la saison</td><td><b>${d.games_complete} / ${d.games_expected}</b></td></tr><tr><td>Lignes de joueurs</td><td>${Number(d.played_rows || 0).toLocaleString('fr-CH')}</td></tr><tr><td>Écarts avec les totaux officiels</td><td>${d.differences} sur ${Number(d.comparisons || 0).toLocaleString('fr-CH')}</td></tr><tr><td>Dernière collecte</td><td>${d.collected_at ? zurich(d.collected_at, {day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit'}) : '–'}</td></tr></tbody></table></div></section></div>`;
}

/* ---------- navigation ---------- */
const PAGES = {'': ['games', pageGames], joueurs: ['players', pagePlayers], luna: ['luna', pageLuna], marche: ['market', pageMarket], resultats: ['results', pageResults], fiabilite: ['trust', pageTrust]};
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
  const field = document.activeElement, focus = field && main.contains(field) ? field.id || ['data-line', 'data-open', 'data-tab', 'data-day', 'data-luna', 'data-market', 'data-set', 'data-flag'].map(k => field.hasAttribute(k) ? `[${k}="${CSS.escape(field.getAttribute(k))}"]${field.getAttribute('aria-label') ? `[aria-label="${CSS.escape(field.getAttribute('aria-label'))}"]` : ''}` : '').find(Boolean) : null;
  const caret = field?.selectionStart, scroll = main.querySelector('.tabs .pick')?.scrollLeft || 0;
  main.innerHTML = html;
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
  const hit = event.target.closest('[data-line],[data-open],[data-tab],[data-day],[data-luna],[data-market],[data-goto]');
  if (!hit) return;
  const d = hit.dataset;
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
  else if (d.market) state.market = d.market;
  render();
});
document.addEventListener('change', event => {
  const d = event.target.dataset;
  if (d.set) state[d.set] = event.target.value;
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
  last = location.hash; state.open.clear(); state.team = ''; render({top: true});
});
async function update() { await loadIndex(); await loadScores(); await render(); }
render(); update();
setInterval(() => { if (!document.hidden) update(); }, 120000);
setInterval(async () => { if (!document.hidden && state.index && Object.values(state.live).some(g => !g.over)) { await loadScores(); render(); } }, 30000);
document.addEventListener('visibilitychange', () => { if (!document.hidden) update(); });
if ('serviceWorker' in navigator && !LOCAL) navigator.serviceWorker.register('sw.js').catch(() => {});
