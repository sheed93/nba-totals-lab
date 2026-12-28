/* Strict, dependency-free helpers shared by the PWA and Node tests. */
(function (root) {
  'use strict';
  const ALLOWED = new Set(['timestamp_utc','game_id','injury_impact_pts','live_market_line','live_over_ask','source_note']);
  function finite(v, min, max) { return typeof v === 'number' && Number.isFinite(v) && v >= min && v <= max; }
  function parseText(text) {
    const source = String(text || '').trim();
    if (!source) throw new Error('Aucune donnée à importer.');
    try { return JSON.parse(source); } catch (_) {}
    const out = {};
    for (const line of source.split(/\r?\n/)) {
      const m = line.match(/^\s*([a-z_]+)\s*[:=]\s*(.*?)\s*$/i);
      if (!m) continue;
      let value = m[2];
      if (['injury_impact_pts','live_market_line','live_over_ask'].includes(m[1])) value = Number(value);
      out[m[1]] = value;
    }
    if (!Object.keys(out).length) throw new Error('Format invalide.');
    return out;
  }
  function validate(text, knownGameIds, nowMs) {
    const raw = parseText(text);
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) throw new Error('Le contenu doit être un objet JSON.');
    for (const k of Object.keys(raw)) if (!ALLOWED.has(k)) throw new Error('Champ non reconnu : ' + k);
    if (typeof raw.game_id !== 'string' || !knownGameIds.includes(raw.game_id)) throw new Error('game_id absent du calendrier chargé.');
    if (typeof raw.timestamp_utc !== 'string' || !/^\d{4}-\d\d-\d\dT.*Z$/.test(raw.timestamp_utc) || !Number.isFinite(Date.parse(raw.timestamp_utc))) throw new Error('timestamp_utc ISO-8601 UTC obligatoire.');
    if (raw.injury_impact_pts !== undefined && !finite(raw.injury_impact_pts, -25, 25)) throw new Error('injury_impact_pts doit être compris entre -25 et +25.');
    if (raw.live_market_line !== undefined && !finite(raw.live_market_line, 100, 350)) throw new Error('live_market_line hors limites plausibles.');
    if (raw.live_over_ask !== undefined && !finite(raw.live_over_ask, 0.01, 0.99)) throw new Error('live_over_ask doit être compris entre 0.01 et 0.99.');
    if (raw.source_note !== undefined && (typeof raw.source_note !== 'string' || raw.source_note.length > 240)) throw new Error('source_note doit être un texte de 240 caractères maximum.');
    if (!['injury_impact_pts','live_market_line','live_over_ask'].some(k => raw[k] !== undefined)) throw new Error('Aucun override exploitable.');
    const age = nowMs - Date.parse(raw.timestamp_utc);
    return {payload: raw, stale: age < -300000 || age > 7200000, age_minutes: Math.round(age / 60000)};
  }
  function erf(x) {
    const sign=x<0?-1:1; x=Math.abs(x);
    const t=1/(1+0.3275911*x);
    const y=1-(((((1.061405429*t-1.453152027)*t)+1.421413741)*t-0.284496736)*t+0.254829592)*t*Math.exp(-x*x);
    return sign*y;
  }
  function normalCdf(z) { return 0.5*(1+erf(z/Math.SQRT2)); }
  function mixtureOverProbability(mean, line, sigma, pOt, otMean=10.5, otStd=5.5) {
    if (![mean,line,sigma,pOt,otMean,otStd].every(Number.isFinite) || sigma<=0 || otStd<0 || pOt<0 || pOt>1) return null;
    const reg=normalCdf((line-mean)/sigma);
    const ot=normalCdf((line-(mean+otMean))/Math.sqrt(sigma*sigma+otStd*otStd));
    return Math.max(0,Math.min(1,1-((1-pOt)*reg+pOt*ot)));
  }
  function calculate(baseProjection, marketLine, sigma, injuryImpact, pOt=0.06) {
    if (![baseProjection,marketLine].every(Number.isFinite)) return {projected_total:null,over_probability:null,edge_points:null};
    const projected=baseProjection+(Number.isFinite(injuryImpact)?injuryImpact:0);
    const sd=Number.isFinite(sigma)&&sigma>0?sigma:18.5;
    const p=mixtureOverProbability(projected,marketLine,sd,pOt);
    return {projected_total:Math.round(projected*100)/100,over_probability:p,
      edge_points:Math.round((projected-marketLine)*100)/100,
      probability_status:'OT_MIXTURE_PRIOR_NOT_EMPIRICALLY_CALIBRATED'};
  }
  function binaryKelly(probability, ask, bankroll=1, minEdge=0.015, cap=0.05) {
    if (![probability,ask,bankroll].every(Number.isFinite) || probability<0 || probability>1 || ask<=0 || ask>=1 || bankroll<0)
      return {full_kelly_fraction:null,stake_pct:0,stake_amount:0,edge:null,eligible:false,status:'INVALID_INPUT'};
    const edge=probability-ask, fStar=edge/(1-ask), eligible=edge>minEdge&&fStar>0;
    const stakePct=eligible?Math.min(cap,Math.max(0,0.25*fStar)):0;
    return {full_kelly_fraction:Math.max(0,fStar),stake_pct:stakePct,stake_amount:bankroll*stakePct,edge,expected_value_per_staked:probability*(1/ask-1)-(1-probability),eligible,status:eligible?'ELIGIBLE':'EDGE_BELOW_THRESHOLD'};
  }
  root.NTLBridgeCore={validate,calculate,parseText,mixtureOverProbability,binaryKelly};
  if(typeof module!=='undefined'&&module.exports)module.exports=root.NTLBridgeCore;
})(typeof globalThis!=='undefined'?globalThis:this);
