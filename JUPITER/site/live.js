/* Reads ESPN's live game summary, and compares what has happened with what was expected at that minute. */
(function (root) {
  'use strict';
  const STATS = ['points', 'rebounds', 'assists', 'three_pointers_made', 'steals', 'blocks', 'turnovers'];
  const PLAYER = { PTS: 'points', REB: 'rebounds', AST: 'assists', STL: 'steals', BLK: 'blocks', TO: 'turnovers' };
  const TEAM = { totalRebounds: 'rebounds', assists: 'assists', steals: 'steals', blocks: 'blocks', turnovers: 'turnovers' };
  /* Part of the game already played, from 0 to 1. Overtime counts as finished. */
  function elapsed(period, clock) {
    if (!period) return 0;
    if (period > 4) return 1;
    const parts = String(clock ?? '').split(':').map(Number), left = parts.some(Number.isNaN) || clock === '' ? 0 : parts.length > 1 ? parts[0] + parts[1] / 60 : parts[0] / 60;
    return Math.min(1, Math.max(0, (period * 12 - Math.min(12, left)) / 48));
  }
  const made = text => { const n = parseInt(String(text ?? '').split('-')[0], 10); return Number.isFinite(n) ? n : 0; };
  /* {players: {id: {minutes, values}}, teams: {home, away}, track: [[part, away, home]]}; values follow STATS. */
  function box(summary) {
    const game = summary?.header?.competitions?.[0], sides = {}, out = { players: {}, teams: {}, track: [] };
    for (const s of game?.competitors || []) sides[String(s.team?.id ?? s.id)] = { where: s.homeAway, score: Number(s.score) || 0 };
    for (const block of summary?.boxscore?.teams || []) {
      const side = sides[String(block.team?.id)];
      if (!side) continue;
      const found = Object.fromEntries((block.statistics || []).map(i => [i.name, i.displayValue])), values = { points: side.score, three_pointers_made: made(found['threePointFieldGoalsMade-threePointFieldGoalsAttempted']) };
      for (const [name, stat] of Object.entries(TEAM)) values[stat] = Number(found[name]) || 0;
      out.teams[side.where] = STATS.map(s => values[s]);
    }
    for (const block of summary?.boxscore?.players || []) for (const group of block.statistics || []) {
      const labels = (group.names || group.labels || []).map(l => String(l).toUpperCase());
      for (const row of group.athletes || []) {
        const cells = row.stats || [];
        if (row.didNotPlay || cells.length !== labels.length || !cells.length) continue;
        const at = Object.fromEntries(labels.map((l, i) => [l, cells[i]])), values = { three_pointers_made: made(at['3PT']) };
        for (const [label, stat] of Object.entries(PLAYER)) values[stat] = Number(at[label]) || 0;
        out.players[String(row.athlete?.id)] = { minutes: parseInt(at.MIN, 10) || 0, values: STATS.map(s => values[s]) };
      }
    }
    let last = -1;
    for (const p of summary?.plays || []) {
      const part = elapsed(p.period?.number, p.clock?.displayValue), a = Number(p.awayScore), h = Number(p.homeScore);
      if (!Number.isFinite(a) || !Number.isFinite(h) || a + h < last) continue;
      if (a + h !== last) out.track.push([part, a, h]);
      last = a + h;
    }
    return out;
  }
  /* Where it should end: what is done, plus the share of the forecast that is left. */
  const finish = (now, mean, part) => now + mean * (1 - part);
  const api = { STATS, elapsed, box, finish };
  if (typeof module !== 'undefined') module.exports = api; else root.JupiterLive = api;
})(typeof self !== 'undefined' ? self : this);
