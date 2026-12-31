/* Same chances as jupiter/odds.py, for any line the visitor picks. Checked against Python in the tests. */
(function (root) {
  'use strict';
  function normal(z) {
    const t = 1 / (1 + 0.2316419 * Math.abs(z));
    const tail = Math.exp(-z * z / 2) / Math.sqrt(2 * Math.PI) *
      t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))));
    return z >= 0 ? 1 - tail : tail;
  }
  /* Chance of each value 0, 1, 2… for a count of this mean. */
  function counts(mean, spread, last) {
    const size = 1 / spread, out = [];
    let chance = Math.exp(size * Math.log(size / (size + mean)));
    for (let k = 0; k <= last; k++) {
      out.push(chance);
      chance *= (k + size) / (k + 1) * mean / (size + mean);
    }
    return out;
  }
  function spreadOf(odds, kind, stat, model) {
    return kind === 'player' ? odds.player[model][stat] : (model === 'candidate' ? odds.team_count_4 : odds.team_count)[stat];
  }
  const bell = (odds, model) => model === 'candidate' ? odds.team_normal_4 : odds.team_normal;
  function over(odds, kind, stat, mean, line, model) {
    if (!Number.isFinite(mean) || line < 0 || line % 1 !== 0.5) return null;
    const spread = spreadOf(odds, kind, stat, model);
    if (spread) {
      const below = counts(Math.max(mean, odds.min_mean), spread, Math.floor(line)).reduce((a, b) => a + b, 0);
      return Math.min(1, Math.max(0, 1 - below));
    }
    if (kind !== 'team' || !bell(odds, model)[stat]) return null;
    const [shift, deviation] = bell(odds, model)[stat];
    return 1 - normal((line - mean - shift) / deviation);
  }
  /* Values left behind with chances 10, 25, 75 and 90 %. */
  function range(odds, kind, stat, mean, model) {
    const spread = spreadOf(odds, kind, stat, model);
    if (!spread) {
      const [shift, deviation] = bell(odds, model)[stat];
      return [-1.2816, -0.6745, 0.6745, 1.2816].map(z => mean + shift + z * deviation);
    }
    const chance = counts(Math.max(mean, odds.min_mean), spread, 160);
    return [0.1, 0.25, 0.75, 0.9].map(target => {
      let sum = 0;
      for (let k = 0; k < chance.length; k++) { sum += chance[k]; if (sum >= target) return k; }
      return chance.length;
    });
  }
  function total(odds, mean, line, model) { return 1 - normal((line - mean) / (model === 'candidate' ? odds.game_4[3] : odds.total_deviation)); }
  function cost(rule, price) { return price + rule.fee * price * (1 - price); }
  /* The better side at the price really paid. */
  function best(rule, chance, bid, ask) {
    const overCost = cost(rule, ask), underCost = cost(rule, 1 - bid);
    return chance - overCost >= 1 - chance - underCost
      ? { side: 'over', cost: overCost, edge: chance - overCost }
      : { side: 'under', cost: underCost, edge: 1 - chance - underCost };
  }
  /* Shares a budget between picks {chance, cost}: each weighs (chance − price) / (1 − price), the Kelly share, which
     balances gain and risk. Nothing on a pick without a margin. Stakes are whole steps and add up to the budget. */
  function split(picks, budget, step = 0.1) {
    const kelly = picks.map(p => Math.max(0, (p.chance - p.cost) / (1 - p.cost))), sum = kelly.reduce((a, b) => a + b, 0);
    if (!sum) return { stakes: picks.map(() => 0), kelly };
    const exact = kelly.map(k => k / sum * budget / step), units = exact.map(v => Math.floor(v + 1e-9));
    let left = Math.round(budget / step) - units.reduce((a, b) => a + b, 0);
    for (const i of exact.map((_, i) => i).sort((a, b) => exact[b] - units[b] - exact[a] + units[a] || a - b)) if (left > 0 && kelly[i]) { units[i]++; left--; }
    return { stakes: units.map(u => Math.round(u * step * 100) / 100), kelly };
  }
  /* Every possible evening, won or lost pick by pick, as if the picks were independent. */
  function evenings(picks, stakes) {
    let all = [[0, 1]];
    picks.forEach((p, i) => { if (stakes[i]) all = all.flatMap(([back, chance]) => [[back + stakes[i] / p.cost, chance * p.chance], [back, chance * (1 - p.chance)]]); });
    all.sort((a, b) => a[0] - b[0]);
    const paid = stakes.reduce((a, b) => a + b, 0);
    let seen = 0;
    const bad = all.find(([, chance]) => (seen += chance) >= 0.1 - 1e-12);
    return { mean: all.reduce((a, [back, chance]) => a + back * chance, 0), ahead: all.reduce((a, [back, chance]) => a + (back > paid + 1e-9 ? chance : 0), 0), bad: bad[0] };
  }
  /* Plays the game n times. Every margin and total follows the chances shown elsewhere; a player's points, rebounds
     and assists share part of their luck, as measured on two seasons. Same seed, same result. */
  const SHARED = 0.045;
  function simulate(odds, input, n = 4000, seed = 1) {
    let state = seed >>> 0, spare = null;
    const random = () => { state = state + 0x6D2B79F5 | 0; let t = Math.imul(state ^ state >>> 15, 1 | state); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
    const gauss = () => { if (spare !== null) { const z = spare; spare = null; return z; } const r = Math.sqrt(-2 * Math.log(1 - random())), a = 2 * Math.PI * random(); spare = r * Math.sin(a); return r * Math.cos(a); };
    const gamma = k => { if (k < 1) return gamma(k + 1) * Math.pow(1 - random(), 1 / k); const d = k - 1 / 3, c = 1 / Math.sqrt(9 * d); for (;;) { const x = gauss(), v = (1 + c * x) ** 3; if (v > 0 && Math.log(1 - random()) < .5 * x * x + d - d * v + d * Math.log(v)) return d * v; } };
    const poisson = m => { if (m > 30) return Math.max(0, Math.round(m + Math.sqrt(m) * gauss())); const stop = Math.exp(-m); let k = 0, p = random(); while (p > stop) { k++; p *= random(); } return k; };
    const luck = spread => { const k = 1 / spread; return gamma(k) / k; };
    const [edge, slope, marginSd, totalSd] = input.model === 'candidate' ? odds.game_4 : [...odds.margin, odds.total_deviation];
    const home = new Int16Array(n), away = new Int16Array(n), names = ['points', 'rebounds', 'assists'], lines = input.players.map(() => names.map(() => new Uint8Array(n)));
    const own = input.players.map(p => names.map(s => Math.max(.004, (odds.player[p.model][s] - SHARED) * 4)));
    for (let i = 0; i < n; i++) {
      const margin = edge + slope * (input.home - input.away) + marginSd * gauss(), sum = input.home + input.away + totalSd * gauss();
      let h = Math.round((sum + margin) / 2), a = Math.round((sum - margin) / 2);
      if (h === a) margin > 0 ? h++ : a++;  // no tie in basketball
      home[i] = h; away[i] = a;
      input.players.forEach((p, k) => { const common = luck(SHARED * 4); names.forEach((s, j) => { lines[k][j][i] = Math.min(255, poisson(Math.max(.05, p.means[j]) * (common + luck(own[k][j])) / 2)); }); });
    }
    return { n, home, away, lines };
  }
  const api = { over, range, total, cost, best, split, evenings, simulate };
  if (typeof module !== 'undefined') module.exports = api; else root.JupiterOdds = api;
})(typeof self !== 'undefined' ? self : this);
