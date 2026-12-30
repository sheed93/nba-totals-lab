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
    return kind === 'player' ? odds.player[model][stat] : odds.team_count[stat];
  }
  function over(odds, kind, stat, mean, line, model) {
    if (!Number.isFinite(mean) || line < 0 || line % 1 !== 0.5) return null;
    const spread = spreadOf(odds, kind, stat, model);
    if (spread) {
      const below = counts(Math.max(mean, odds.min_mean), spread, Math.floor(line)).reduce((a, b) => a + b, 0);
      return Math.min(1, Math.max(0, 1 - below));
    }
    if (kind !== 'team' || !odds.team_normal[stat]) return null;
    const [shift, deviation] = odds.team_normal[stat];
    return 1 - normal((line - mean - shift) / deviation);
  }
  /* Values left behind with chances 10, 25, 75 and 90 %. */
  function range(odds, kind, stat, mean, model) {
    const spread = spreadOf(odds, kind, stat, model);
    if (!spread) {
      const [shift, deviation] = odds.team_normal[stat];
      return [-1.2816, -0.6745, 0.6745, 1.2816].map(z => mean + shift + z * deviation);
    }
    const chance = counts(Math.max(mean, odds.min_mean), spread, 160);
    return [0.1, 0.25, 0.75, 0.9].map(target => {
      let sum = 0;
      for (let k = 0; k < chance.length; k++) { sum += chance[k]; if (sum >= target) return k; }
      return chance.length;
    });
  }
  function total(odds, mean, line) { return 1 - normal((line - mean) / odds.total_deviation); }
  function cost(rule, price) { return price + rule.fee * price * (1 - price); }
  /* The better side at the price really paid. */
  function best(rule, chance, bid, ask) {
    const overCost = cost(rule, ask), underCost = cost(rule, 1 - bid);
    return chance - overCost >= 1 - chance - underCost
      ? { side: 'over', cost: overCost, edge: chance - overCost }
      : { side: 'under', cost: underCost, edge: 1 - chance - underCost };
  }
  const api = { over, range, total, cost, best };
  if (typeof module !== 'undefined') module.exports = api; else root.JupiterOdds = api;
})(typeof self !== 'undefined' ? self : this);
