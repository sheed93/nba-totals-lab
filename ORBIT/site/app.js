'use strict';
/* ORBIT page: shows data/orbit/site/orbit.json, written by ORBIT/run.py. No figure is invented here. */
const LOCAL = ['localhost', '127.0.0.1'].includes(location.hostname);
const DATA = LOCAL ? 'data/' : 'https://raw.githubusercontent.com/sheed93/nba-totals-lab/data/data/orbit/site/';
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const num = (v, d = 1) => Number(v).toFixed(d).replace('.', ',');
const signed = (v, d) => (v > 0 ? '+' : v < 0 ? '−' : '') + num(Math.abs(v), d);
const zurich = (t, o) => new Date(t).toLocaleString('fr-CH', {timeZone: 'Europe/Zurich', ...o});
const PROJECT = {VENUS: ['Vénus', '#d9a14a', 'avec Neptune'], JUPITER: ['Jupiter', '#2c5aa0', 'équipes et joueurs'], LUNA: ['LUNA', '#8590a5', 'les absences']};
const HEALTH = {OK: 'En forme', LATE: 'En retard', BROKEN: 'À réparer'};
const DECISION = {
  DECIDE: ['À décider', 'strong', 'Prouvé en direct : à toi de dire si on l\'adopte.'], CHECK: ['À revérifier', '', 'Bon en direct, mais pas dans le passé : prudence.'], REVIEW: ['À revoir', '', 'Déjà utilisé, mais son utilité n\'est plus claire.'],
  TEST: ['En test', '', 'Bon signe dans le passé. ORBIT attend la preuve en direct.'], KEEP: ['Déjà utilisé', 'strong', 'Dans les prévisions actuelles. ORBIT continue de vérifier.'], DROP: ['Écartée', 'light', 'Le passé ne montre aucun gain sûr.']};
const PAST = {SOLID: 'net sur toutes les saisons rejouées', HINT: 'mieux à chaque saison, pas toujours de façon sûre', NOTHING: 'aucun gain sûr'};
const LEVEL = {SURE: '', HINT: 'à confirmer', EARLY: 'trop tôt pour conclure'};
const ORDER = ['DECIDE', 'CHECK', 'REVIEW', 'TEST', 'KEEP', 'DROP'];
const state = {told: null, error: null, project: 'VENUS'};
const pick = (key, options) => `<div class="pick" role="group">${options.map(([v, t, extra]) => `<button type="button" data-pick="${key}:${v}" aria-pressed="${state[key] === v}">${esc(t)}${extra ? ` <small>${extra}</small>` : ''}</button>`).join('')}</div>`;

function alive(h) {
  return `<div class="alive">${Object.entries(PROJECT).map(([k, [name, , what]]) => { const x = h[k]; return `<section class="panel ${x.status}"><h2>${name}</h2><small class="soft">${what}</small><b>${HEALTH[x.status]}</b>${x.problems.length ? `<small>${x.problems.map(esc).join('<br>')}</small>` : ''}</section>`; }).join('')}</div>`;
}
/* One bar per season: the dot is the gain, the band what remains possible. Left of the middle, the idea is worse. */
function bar(name, r, most, unit) {
  const at = v => Math.max(0, Math.min(100, 50 - v / most * 50)), digits = most < .05 ? 3 : 2, sure = r.high < 0 ? 'yes' : r.low > 0 ? 'no' : '';
  return `<div><div class="ihead small"><span>${esc(name)} <span class="soft">${r.games} matchs</span></span><b class="num side-${r.mean < 0 ? 'good' : 'no'}">${signed(r.mean, digits)}</b></div><div class="scale2" role="img" aria-label="${esc(name)} : ${signed(r.mean, digits)} ${esc(unit)}"><s style="left:${at(r.high).toFixed(1)}%;width:${(at(r.low) - at(r.high)).toFixed(1)}%" class="${sure}"></s><i class="${sure}" style="left:${at(r.mean).toFixed(1)}%"></i></div></div>`;
}
function idea(i) {
  const [word, kind, text] = DECISION[i.decision], seasons = Object.entries(i.seasons), all = [...seasons.map(s => s[1])], most = Math.max(...all.flatMap(r => [Math.abs(r.low), Math.abs(r.high)])) * 1.05, l = i.live;
  return `<section class="panel"><div class="route"><i style="background:${PROJECT[i.source][1]}"></i>${PROJECT[i.source][0]}${i.source === i.target ? '' : ` → <i style="background:${PROJECT[i.target][1]}"></i>${PROJECT[i.target][0]}`}<span class="tag ${kind}">${word}</span></div>
    <h3>${esc(i.title)}</h3><p class="soft">${esc(i.question)}</p><div class="infl">${seasons.map(([n, r]) => bar(n, r, most, i.unit)).join('')}</div><div class="ends"><span>moins bien</span><span>erreur, en ${esc(i.unit)}</span><span>mieux</span></div>
    <p class="small" style="margin-top:12px"><b>Passé :</b> ${PAST[i.past]}.<br><b>En direct :</b> ${l.status === 'PROVEN' ? `prouvé à ${l.at} matchs.` : l.status === 'NOT_PROVEN' ? `pas prouvé à ${l.at} matchs${l.next ? `, prochain point à ${l.next}` : ''}.` : `${l.games} matchs jugés sur ${l.next}.`}</p><p class="small soft">${text}</p></section>`;
}
function render() {
  const t = state.told, main = $('#main');
  freshness();
  if (!t) { main.innerHTML = state.error ? '<h1>Les données ne répondent pas</h1><p class="lead">Touche le bouton en haut à droite pour réessayer.</p>' : '<p class="empty">Chargement…</p>'; return; }
  const sick = Object.values(t.health).filter(h => h.status !== 'OK').length, list = [...t.ideas].sort((a, b) => ORDER.indexOf(a.decision) - ORDER.indexOf(b.decision)), going = list.filter(i => i.decision !== 'DROP'), dropped = list.filter(i => i.decision === 'DROP'), ready = list.filter(i => t.decide.includes(i.id)), notes = t.notes[state.project];
  main.innerHTML = `<h1>${sick ? `${sick} projet${sick > 1 ? 's' : ''} à surveiller` : 'Tout va bien'}</h1><p class="lead">ORBIT veille sur chaque projet séparément, puis cherche ce que l'un peut apprendre à l'autre.</p>${alive(t.health)}
    ${ready.length ? `<section class="panel brief" style="margin-top:var(--gap)"><h2>À toi de décider</h2>${ready.map(i => `<p><b>${esc(i.title)}</b> : ${DECISION[i.decision][2]}</p>`).join('')}</section>` : `<section class="panel brief" style="margin-top:var(--gap)"><h2>Rien à décider aujourd'hui</h2><p>${going.filter(i => i.decision === 'TEST').length} idées sont en test. ORBIT te préviendra quand l'une sera prouvée, au plus tôt à 200 matchs. Il y en a ${t.games} pour l'instant.</p></section>`}
    <h2 style="margin:28px 2px 0">Ce que les projets s'apprennent</h2><div class="ideas">${going.map(idea).join('')}</div>
    <h2 style="margin:28px 2px 10px">Ce qu'ORBIT remarque</h2>${pick('project', Object.entries(PROJECT).map(([k, v]) => [k, v[0]]))}
    <section class="panel" style="margin-top:12px">${notes.length ? `<div class="seen">${notes.map(n => `<div class="${n.tone}"><i></i><div><b>${esc(n.title)}</b>${LEVEL[n.level] ? ` <span class="tag light">${LEVEL[n.level]}</span>` : ''}<p>${esc(n.text)}</p></div></div>`).join('')}</div>` : '<p class="soft">Pas encore assez de matchs.</p>'}</section>
    ${dropped.length ? `<details class="panel"><summary>${dropped.length} idée${dropped.length > 1 ? 's' : ''} écartée${dropped.length > 1 ? 's' : ''}</summary><div class="ideas">${dropped.map(idea).join('')}</div></details>` : ''}
    ${t.memory.length ? `<details class="panel"><summary>Sa mémoire</summary><div class="flows">${[...t.memory].reverse().map(m => `<div><span>${esc(m.title)}</span><b>${zurich(m.at, {day: 'numeric', month: 'short'})}</b></div>`).join('')}</div></details>` : ''}`;
}
function freshness() {
  const t = state.told, dot = $('#freshDot'), text = $('#freshText');
  if (!t) { dot.className = state.error ? 'down' : ''; text.textContent = state.error ? 'Réessayer' : 'Chargement'; return; }
  const hours = Math.max(0, (Date.now() - Date.parse(t.generated_at)) / 36e5);
  dot.className = hours < 30 ? 'ok' : 'old'; text.textContent = hours < 1 ? `Mis à jour il y a ${Math.round(hours * 60)} min` : `Mis à jour il y a ${Math.round(hours)} h`;
}
async function update() {
  try { const answer = await fetch(DATA + 'orbit.json?t=' + Date.now(), {cache: 'no-store'}); if (!answer.ok) throw Error(answer.status); state.told = await answer.json(); state.error = null; } catch (error) { state.error = error; }
  render();
}
document.addEventListener('click', event => { const hit = event.target.closest('[data-pick]'); if (hit) { const [key, value] = hit.dataset.pick.split(':'); state[key] = value; render(); } });
$('#refresh').addEventListener('click', update);
update(); setInterval(() => { if (!document.hidden) update(); }, 3e5);
