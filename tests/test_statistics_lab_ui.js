'use strict';
const fs = require('node:fs');
const assert = require('node:assert/strict');

const read = path => fs.readFileSync(path, 'utf8');
const html = read('neptune.html');
const app = read('app.js');
const css = read('style.css');
const daily = read('.github/workflows/auto_sync.yml');
const intraday = read('.github/workflows/intraday_markets.yml');
const settlement = read('.github/workflows/settlement_monitor.yml');
const settlementEngine = read('engine/settlement_monitor.py');
const quantPipeline = read('engine/quant_pipeline.py');
const scoreboardApi = read('api/scoreboard.js');

const requiredIds = [
  'tab-statistics',
  'slSourceHealthRows',
  'sourceHealthUpdated',
  'statsUpdated',
  'slMae',
  'slMarketHitRate',
  'slWalkChart',
  'slRecentRows',
  'morningRecapGames',
  'morningRecapPicks',
  'morningRecapRecord',
  'morningRecapMae'
];
for (const id of requiredIds) {
  assert.match(html, new RegExp('id="' + id + '"'), 'Statistics Lab missing #' + id);
}
assert.match(html, /État des données/);
assert.match(css, /\.sx-card/);
assert.ok(quantPipeline.includes('"cache_generated_at":cache.get("generated_at")'), 'Full refresh must publish team-cache freshness metadata');

for (const path of [
  'data/backtest_report.json',
  'data/walk_forward_report.json',
  'data/market_feed.json'
]) {
  assert.ok(app.includes(path), 'Statistics Lab does not load ' + path);
}
assert.ok(app.includes('function renderMorningRecap(audit)'), 'Morning recap renderer missing');
assert.ok(app.includes('function nbaEasternDateParam(now=new Date())'), 'ESPN date must follow the US Eastern NBA calendar');
assert.ok(app.includes("fetchJSON('/api/scoreboard?dates='+nbaEasternDateParam(),8000)"), 'ESPN must request the explicit current NBA date through the same-origin proxy');
assert.ok(app.includes('DATA_BASE+path'), 'Data must be read from the data branch');
assert.ok(scoreboardApi.includes("searchParams.get('dates')"), 'Scoreboard proxy must parse the requested date');
assert.ok(scoreboardApi.includes("if (!/^\\d{8}$/.test(dates))"), 'Scoreboard proxy must validate YYYYMMDD');
assert.match(app, /await refreshStatistics\(\)/);
assert.match(app, /setInterval\(\(\)=>\{if\(!document\.hidden\)refresh\(\)\},30000\)/);
assert.match(app, /visibilitychange/);
assert.match(app, /addEventListener\('online',refresh\)/);

assert.ok(daily.includes('cron: "0 8 * * *"'), 'Daily 09:00 Zurich winter schedule missing');
assert.ok(intraday.includes('cron: "*/10 * * * *"'), "Intraday CLV capture must run every 10 minutes");
assert.match(settlement, /cron: "\*\/5 \* \* \* \*"/);
assert.match(settlementEngine, /record_observations=False/);

const ovSide = new Function('round1', app.match(/const ovSide=.*$/m)[0] + ';return ovSide')(x => Math.round(x * 10) / 10);
assert.deepEqual([null, 0, .44, -.44, .5, -.5, 6, -6.7].map(ovSide), [null, 'NEUTRE', 'NEUTRE', 'NEUTRE', 'OVER', 'UNDER', 'OVER', 'UNDER']);

console.log('Statistics Lab UI structure, data sources, browser refresh and NEPTUNE schedules: PASS');
