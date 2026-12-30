'use strict';

module.exports = async function handler(req, res) {
  const requestUrl = new URL(req.url || '/', 'https://neptune.local');
  const dates = String(requestUrl.searchParams.get('dates') || req.query?.dates || '');
  if (!/^\\d{8}$/.test(dates)) {
    res.status(400).json({ error: 'dates must use YYYYMMDD format' });
    return;
  }

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 7000);
  try {
    const upstream = await fetch(
      'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=' + dates,
      { signal: controller.signal, headers: { accept: 'application/json' } }
    );
    if (!upstream.ok) {
      res.status(502).json({ error: 'Scoreboard provider returned HTTP ' + upstream.status });
      return;
    }
    const payload = await upstream.json();
    res.setHeader('Cache-Control', 's-maxage=20, stale-while-revalidate=20');
    res.status(200).json(payload);
  } catch (error) {
    res.status(502).json({
      error: error?.name === 'AbortError' ? 'Scoreboard provider timeout' : 'Scoreboard provider unavailable'
    });
  } finally {
    clearTimeout(timeout);
  }
};
