'use strict';
/* Relay for Jupiter's live page: ?date=YYYYMMDD gives the scores, ?game=ID the box score.
   Only the fields the page reads are sent, so a phone can ask every 5 seconds. Public data, read only. */
const ESPN = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/';

function scores(board) {
  return { events: (board.events || []).map(e => ({ id: e.id,
    status: { period: e.status?.period, displayClock: e.status?.displayClock, type: { state: e.status?.type?.state, completed: !!e.status?.type?.completed } },
    competitions: [{ competitors: (e.competitions?.[0]?.competitors || []).map(s => ({ homeAway: s.homeAway, score: s.score })) }] })) };
}
function box(summary) {
  let last = null;
  const plays = [];
  for (const p of summary.plays || []) {
    const total = `${p.awayScore}-${p.homeScore}`;
    if (total !== last) plays.push({ period: { number: p.period?.number }, clock: { displayValue: p.clock?.displayValue }, awayScore: p.awayScore, homeScore: p.homeScore });
    last = total;
  }
  return { header: { competitions: [{ competitors: (summary.header?.competitions?.[0]?.competitors || []).map(s => ({ homeAway: s.homeAway, score: s.score, team: { id: s.team?.id ?? s.id } })) }] },
    boxscore: {
      teams: (summary.boxscore?.teams || []).map(t => ({ team: { id: t.team?.id }, statistics: (t.statistics || []).map(i => ({ name: i.name, displayValue: i.displayValue })) })),
      players: (summary.boxscore?.players || []).map(t => ({ team: { id: t.team?.id }, statistics: (t.statistics || []).map(g => ({ names: g.names || g.labels,
        athletes: (g.athletes || []).map(a => ({ athlete: { id: a.athlete?.id }, stats: a.stats, didNotPlay: !!a.didNotPlay })) })) })) },
    plays };
}

module.exports = async function handler(req, res) {
  res.setHeader('Access-Control-Allow-Origin', '*');
  const query = new URL(req.url || '/', 'https://neptune.local').searchParams, date = query.get('date') || '', game = query.get('game') || '';
  if (!/^\d{8}$/.test(date) && !/^\d{6,12}$/.test(game)) {
    res.status(400).json({ error: 'date must use YYYYMMDD, or game must be an ESPN id' });
    return;
  }
  const controller = new AbortController(), timeout = setTimeout(() => controller.abort(), 6000);
  try {
    const upstream = await fetch(ESPN + (game ? 'summary?event=' + game : 'scoreboard?dates=' + date), { signal: controller.signal, headers: { accept: 'application/json' } });
    if (!upstream.ok) {
      res.status(502).json({ error: 'ESPN returned HTTP ' + upstream.status });
      return;
    }
    const answer = await upstream.json();
    res.setHeader('Cache-Control', 'public, max-age=0, s-maxage=4, stale-while-revalidate=4');
    res.status(200).json(game ? box(answer) : scores(answer));
  } catch (error) {
    res.status(502).json({ error: error?.name === 'AbortError' ? 'ESPN timeout' : 'ESPN unavailable' });
  } finally {
    clearTimeout(timeout);
  }
};
