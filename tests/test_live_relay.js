'use strict';
const assert = require('assert');
const handler = require('../api/live.js');
const L = require('../JUPITER/site/live.js');

function ask(url, answer) {
  const asked = [], res = { headers: {}, setHeader(k, v) { this.headers[k] = v; }, status(c) { this.code = c; return this; }, json(b) { this.body = b; } };
  global.fetch = async u => { asked.push(u); if (answer instanceof Error) throw answer; return { ok: !!answer, status: answer ? 200 : 503, json: async () => answer }; };
  return handler({ url }, res).then(() => ({ ...res, asked }));
}
(async () => {
  for (const url of ['/api/live', '/api/live?date=2026', '/api/live?game=../x', '/api/live?game=12%26a=1']) {
    const r = await ask(url, {});
    assert.deepStrictEqual([r.code, r.asked.length], [400, 0]);
  }
  const board = { leagues: ['heavy'], events: [{ id: '1', extra: 1, status: { period: 2, displayClock: '10:45', type: { state: 'in', completed: false, x: 1 } }, competitions: [{ competitors: [{ homeAway: 'home', score: '33', team: {} }, { homeAway: 'away', score: '27' }] }] }] };
  const s = await ask('/api/live?date=20261231', board);
  assert.strictEqual(s.headers['Access-Control-Allow-Origin'], '*');
  assert.deepStrictEqual(s.body, { events: [{ id: '1', status: { period: 2, displayClock: '10:45', type: { state: 'in', completed: false } }, competitions: [{ competitors: [{ homeAway: 'home', score: '33' }, { homeAway: 'away', score: '27' }] }] }] });
  const side = (id, homeAway, score) => ({ id, homeAway, score, team: { id, logo: 'x' } }), play = (n, clock, a, h) => ({ period: { number: n }, clock: { displayValue: clock }, awayScore: a, homeScore: h, text: 'x' });
  const summary = { header: { competitions: [{ competitors: [side('30', 'home', '5'), side('24', 'away', '2')] }] },
    boxscore: { teams: [{ team: { id: '30' }, statistics: [{ name: 'totalRebounds', displayValue: '4', label: 'x' }] }],
      players: [{ team: { id: '30' }, statistics: [{ names: ['MIN', 'PTS', '3PT'], athletes: [{ athlete: { id: '7', headshot: 'x' }, stats: ['3', '5', '1-2'] }, { athlete: { id: '8' }, didNotPlay: true, stats: [] }] }] }] },
    plays: [play(1, '11:00', 2, 0), play(1, '10:30', 2, 0), play(1, '10:00', 2, 5)] };
  const b = await ask('/api/live?game=401910226', summary);
  assert.ok(b.asked[0].endsWith('summary?event=401910226'));
  assert.deepStrictEqual(L.box(b.body), L.box(summary));  // Lighter, but the page reads the same thing.
  assert.strictEqual(b.body.plays.length, 2);
  assert.deepStrictEqual([(await ask('/api/live?game=401910226', null)).code, (await ask('/api/live?game=401910226', new Error('x'))).code], [502, 502]);
  console.log('live relay ok');
})();
