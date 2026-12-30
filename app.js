'use strict';
const ESPN='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard';
const TRACK_KEY='ntl_apex_positions_v1', BANK_KEY='ntl_apex_bankroll_v1', BRIDGE_KEY='ntl_neptune_live_overrides_v1';
let feed={games:[],sources:{}},games=[],positions=loadPositions(),deferredInstall=null,refreshBusy=false;
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt=n=>Number.isFinite(Number(n))?Number(n).toFixed(1):'—';
function toast(s){const el=$('#toast');el.textContent=s;el.classList.remove('hidden');clearTimeout(toast.t);toast.t=setTimeout(()=>el.classList.add('hidden'),2400)}
function loadPositions(){try{return JSON.parse(localStorage.getItem(TRACK_KEY)||'[]')}catch{return []}}
function persistPositions(){localStorage.setItem(TRACK_KEY,JSON.stringify(positions))}
function status(g){return g.completed||g.state==='post'?'final':g.inProgress||g.state==='in'?'live':'upcoming'}
function periodDuration(p){return p<=4?12:5}
function clockSeconds(s){if(!s)return null;const m=String(s).match(/(\d+):(\d{2})/);return m?Number(m[1])*60+Number(m[2]):null}
function liveCalc(g){
 const total=Number(g.homeScore||0)+Number(g.awayScore||0),p=Number(g.period||0),remain=clockSeconds(g.displayClock);
 if(!p||remain===null||status(g)!=='live')return null;
 let elapsed=0;for(let i=1;i<p;i++)elapsed+=periodDuration(i)*60;
 elapsed+=Math.max(0,periodDuration(p)*60-remain);
 const regulation=48*60, overtime=p>4;
 const totalDuration=regulation+(overtime?(p-4)*5*60:0);
 if(elapsed<90)return {total,elapsed,projected:null,pace:null,signal:'Échantillon trop court'};
 const projected=total/elapsed*totalDuration;
 return {total,elapsed,projected,pace:total/elapsed*60,signal:overtime?'Overtime':'Rythme brut'};
}
function normalizeESPN(data){
 return (data.events||[]).map(ev=>{
  const c=ev.competitions?.[0],cs=c?.competitors||[],h=cs.find(x=>x.homeAway==='home'),a=cs.find(x=>x.homeAway==='away');
  if(!h||!a)return null;const st=ev.status||{},typ=st.type||{};
  return{id:String(ev.id),date:ev.date,homeCode:h.team?.abbreviation||'?',awayCode:a.team?.abbreviation||'?',homeName:h.team?.displayName||h.team?.name||'Home',awayName:a.team?.displayName||a.team?.name||'Away',homeScore:Number(h.score)||0,awayScore:Number(a.score)||0,state:typ.state||'pre',status:typ.shortDetail||typ.description||'À venir',period:st.period||st.periods?.current||0,displayClock:st.displayClock||null,completed:typ.state==='post',inProgress:typ.state==='in',marketLine:null,overProbability:null,marketName:null,marketUrl:null,volume:null,marketMatched:false};
 }).filter(Boolean);
}
const ALIASES={ATL:['atlanta hawks','hawks'],BOS:['boston celtics','celtics'],BKN:['brooklyn nets','nets'],CHA:['charlotte hornets','hornets'],CHI:['chicago bulls','bulls'],CLE:['cleveland cavaliers','cavaliers'],DAL:['dallas mavericks','mavericks'],DEN:['denver nuggets','nuggets'],DET:['detroit pistons','pistons'],GSW:['golden state warriors','warriors'],HOU:['houston rockets','rockets'],IND:['indiana pacers','pacers'],LAC:['la clippers','los angeles clippers','clippers'],LAL:['los angeles lakers','lakers'],MEM:['memphis grizzlies','grizzlies'],MIA:['miami heat'],MIL:['milwaukee bucks','bucks'],MIN:['minnesota timberwolves','timberwolves'],NOP:['new orleans pelicans','pelicans'],NYK:['new york knicks','knicks'],OKC:['oklahoma city thunder','thunder'],ORL:['orlando magic'],PHI:['philadelphia 76ers','76ers'],PHX:['phoenix suns','suns'],POR:['portland trail blazers','trail blazers'],SAC:['sacramento kings','kings'],SAS:['san antonio spurs','spurs'],TOR:['toronto raptors','raptors'],UTA:['utah jazz'],WAS:['washington wizards','wizards']};
function hasTeam(text,code){return (ALIASES[code]||[]).some(a=>text.toLowerCase().includes(a))}
function parseArray(v){if(Array.isArray(v))return v;try{return JSON.parse(v||'[]')}catch{return []}}
async function fetchJSON(url,timeout=8000){const c=new AbortController(),t=setTimeout(()=>c.abort(),timeout);try{const r=await fetch(url,{cache:'no-store',signal:c.signal});if(!r.ok)throw Error('HTTP '+r.status);return await r.json()}finally{clearTimeout(t)}}

async function refreshAudit(){
 try{
  const r=await fetchJSON('data/backtest_report.json?t='+Date.now(),8000);
  const ready=r.readiness||{};
  const set=(id,value)=>{const el=document.getElementById(id);if(el)el.textContent=value};
  set('btSample',r.sample_size??0);
  set('btNote',r.note||'Rapport de calibration disponible.');
  set('ledgerProgress',`${ready.settled_matches??r.settled_matches??0} / ${ready.required_matches??20} matchs réglés`);
  set('ledgerStatus',ready.ready?'VALIDATION STATISTIQUE':'MODE CALIBRATION');
  const bar=document.getElementById('ledgerProgressBar');if(bar)bar.style.width=`${Math.max(0,Math.min(100,Number(ready.progress_pct)||0))}%`;
  set('ledgerMae',r.model_mae==null?'—':fmt(r.model_mae));set('ledgerBias',r.mean_bias==null?'—':fmt(r.mean_bias));set('ledgerClv',r.clv_mean==null?'—':fmt(r.clv_mean));
  set('ledgerBrier',r.brier_score==null?'—':fmt(r.brier_score));set('ledgerSigma',r.sigma_shrunk==null?'—':fmt(r.sigma_shrunk));
  const body=document.getElementById('ledgerRows');
  if(body){const rows=Array.isArray(r.recent_ledger)?r.recent_ledger:[];body.innerHTML=rows.length?rows.map(x=>`<tr><td>${esc((x.home||'')+' – '+(x.away||''))}</td><td>${fmt(x.projected_total)}</td><td>${fmt(x.market_line)}</td><td>${fmt(x.actual_total)}</td><td>${fmt(x.absolute_error)}</td><td>${x.clv_points==null?'—':fmt(x.clv_points)}</td><td>${esc(x.result||'—')}</td></tr>`).join(''):'<tr><td colspan="7">Aucun règlement archivé.</td></tr>'}
  set('ledgerNote',r.note||'Ledger append-only synchronisé depuis le dépôt.');
 }catch(err){console.warn('Audit report unavailable',err)}
}

let statisticsDiagnostics={};
function renderDiagnostics(){
 const select=document.getElementById('slDiagFilter'),body=document.getElementById('slDiagRows');
 if(!select||!body)return;
 const rows=statisticsDiagnostics[select.value]||[];
 body.innerHTML=rows.length?rows.map(x=>'<tr><td>'+esc(x.segment)+'</td><td>'+x.sample_size+'</td><td>'+fmt(x.mae)+'</td><td>'+fmt(x.rmse)+'</td><td>'+fmt(x.mean_bias)+'</td><td>'+(x.reliable_sample?'Échantillon ≥ 5':'Fragile')+'</td></tr>').join(''):'<tr><td colspan="6">Pas encore assez de données pour cette dimension.</td></tr>';
 const note=document.getElementById('slDiagNote');
 if(note)note.textContent='Lecture descriptive uniquement. '+(statisticsDiagnostics.warning||'Aucune correction automatique; vérifier les segments sur une période indépendante.');
}
document.addEventListener('change',event=>{if(event.target?.id==='slDiagFilter')renderDiagnostics()});
function renderStatsBars(targetId,items,emptyText){
 const target=document.getElementById(targetId);if(!target)return;
 if(!items.length){target.innerHTML='<div class="stats-chart-empty">'+(emptyText||'Aucune donnée disponible.')+'</div>';return}
 const max=Math.max(1,...items.map(x=>Number(x.value)||0));
 target.innerHTML='<div class="stats-bars">'+items.map(x=>'<div class="stats-bar-row"><div class="stats-bar-label" title="'+esc(x.label)+'">'+esc(x.label)+'</div><div class="stats-bar-track"><span style="width:'+Math.max(2,Math.min(100,(Number(x.value)||0)/max*100))+'%"></span></div><div class="stats-bar-value">'+fmt(x.value)+'</div></div>').join('')+'</div>';
}
function renderWalkChart(comparisons){
 const items=Object.entries(comparisons||{}).map(([name,x])=>({label:name.replaceAll('_',' ').replace('last ','fenêtre ').replace(' blend',' · blend').replace(' additive',' · additive').replace(' multiplicative',' · multiplicatif'),value:x.mae})).filter(x=>Number.isFinite(Number(x.value))).sort((a,b)=>a.value-b.value);
 renderStatsBars('slWalkChart',items,'Aucune comparaison walk-forward disponible.');
 const note=document.getElementById('slWalkChartNote');if(note)note.textContent=items.length?'Comparaison historique · '+(Object.values(comparisons)[0]?.sample_size??'—')+' matchs dans le groupe commun. Barres basées sur la MAE du rapport.':'Les comparaisons apparaîtront avec le rapport historique.';
}
function renderSlateChart(records){
 const latest=new Map();
 for(const x of records){if(x.event_type!=='prediction'||!x.match_id||!Number.isFinite(Number(x.projected_total)))continue;const old=latest.get(String(x.match_id));if(!old||String(x.captured_at||'')>String(old.captured_at||''))latest.set(String(x.match_id),x)}
 const items=[...latest.values()].filter(x=>x.market_line!=null&&Number.isFinite(Number(x.market_line))).sort((a,b)=>String(a.game_date||'').localeCompare(String(b.game_date||'')));
 const target=document.getElementById('slSlateChart');if(!target)return;
 if(!items.length){target.innerHTML='<div class="stats-chart-empty">Pas encore de match avec projection et ligne de marché disponibles. Le graphique se remplira à la prochaine capture.</div>';return}
 const min=Math.min(...items.flatMap(x=>[Number(x.projected_total),Number(x.market_line)]))-3,max=Math.max(...items.flatMap(x=>[Number(x.projected_total),Number(x.market_line)]))+3;
 target.innerHTML='<div class="stats-legend"><span><i class="legend-model"></i>Projection NEPTUNE</span><span><i class="legend-market"></i>Ligne de marché</span></div><div class="stats-slate-rows">'+items.map(x=>{const a=(Number(x.projected_total)-min)/(max-min)*100,b=(Number(x.market_line)-min)/(max-min)*100;return '<div class="stats-slate-row"><div class="stats-slate-match">'+esc((x.away||'')+' @ '+(x.home||''))+'</div><div class="stats-slate-track"><i class="stats-slate-link" style="left:'+Math.min(a,b)+'%;width:'+Math.abs(a-b)+'%"></i><i class="stats-slate-dot model" style="left:'+a+'%"></i><i class="stats-slate-dot market" style="left:'+b+'%"></i></div><div class="stats-slate-values"><b>'+fmt(x.projected_total)+'</b><span>'+fmt(x.market_line)+'</span></div></div>'}).join('')+'</div>';
 const note=document.getElementById('slSlateChartNote');if(note)note.textContent=items.length+' matchs · dernière capture pré-match par rencontre · échelle '+fmt(min)+'–'+fmt(max)+' points.';
}
function renderMatchComparisonChart(recent){
 const items=(recent||[]).filter(x=>Number.isFinite(Number(x.projected_total))&&Number.isFinite(Number(x.actual_total))).slice(0,12).reverse();
 const target=document.getElementById('slActualChart');if(!target)return;
 if(!items.length){target.innerHTML='<div class="stats-chart-empty">En attente des premiers matchs réglés.</div>';return}
 const max=Math.max(1,...items.flatMap(x=>[Number(x.projected_total),Number(x.actual_total)]))*1.05;
 const bar=(value,maxValue,kind,label)=>'<div class="stats-compare-bar '+kind+'" style="width:'+Number(value)/maxValue*100+'%" tabindex="0" role="img" aria-label="'+label+' : '+fmt(value)+' points" data-tip="'+label+' · '+fmt(value)+' pts"><span class="bar-value-pop">'+fmt(value)+'</span></div>';
 target.innerHTML='<div class="stats-legend"><span><i class="legend-model"></i>Projection NEPTUNE</span><span><i class="legend-market"></i>Total réel</span><span class="stats-hover-hint">Survole une barre pour voir sa valeur</span></div><div class="stats-compare-rows">'+items.map(x=>'<div class="stats-compare-row"><div class="stats-compare-match">'+esc((x.away||'?')+' @ '+(x.home||'?'))+'</div><div class="stats-compare-bars">'+bar(x.projected_total,max,'model','Projection NEPTUNE')+bar(x.actual_total,max,'actual','Total réel')+'</div><div class="stats-compare-values"><b>'+fmt(x.projected_total)+'</b><span>'+fmt(x.actual_total)+'</span></div></div>').join('')+'</div>';
 const note=document.getElementById('slActualChartNote');if(note)note.textContent=items.length+' matchs réglés · projection pré-match comparée au total final. Les valeurs exactes apparaissent au survol ou au focus clavier.';
}
function renderErrorChart(recent){
 const items=(recent||[]).filter(x=>x.absolute_error!=null&&Number.isFinite(Number(x.absolute_error))).slice(0,12).reverse().map(x=>({label:(x.away||'?')+' @ '+(x.home||'?'),value:Number(x.absolute_error)}));
 renderStatsBars('slErrorChart',items,'En attente des premiers matchs réglés. Les premières barres apparaîtront automatiquement après les résultats.');
 const note=document.getElementById('slErrorChartNote');if(note){const avg=items.length?items.reduce((s,x)=>s+x.value,0)/items.length:null;note.textContent=items.length?items.length+' matchs réglés · erreur moyenne de la sélection : '+fmt(avg)+' pts. La MAE générale est affichée dans le résumé.':'Aucun règlement prospectif disponible : aucune erreur calculée artificiellement.';}
}
async function loadPredictionEvents(){
 try{const r=await fetch('data/predictions_ledger.jsonl?t='+Date.now(),{cache:'no-store'});if(!r.ok)throw Error('HTTP '+r.status);const raw=await r.text();return raw.split(/\r?\n/).filter(Boolean).map(line=>{try{return JSON.parse(line)}catch{return null}}).filter(Boolean)}catch(err){console.warn('Prediction ledger chart unavailable',err);return []}
}
async function refreshStatistics(){
 const set=(id,value)=>{const el=document.getElementById(id);if(el)el.textContent=value};
 const cell=n=>n==null?'—':fmt(n);
 try{
  const [audit,walk,history,ledgerEvents]=await Promise.all([
   fetchJSON('data/backtest_report.json?t='+Date.now(),8000),
   fetchJSON('data/walk_forward_report.json?t='+Date.now(),8000),
   fetchJSON('data/market_feed.json?t='+Date.now(),8000),
   loadPredictionEvents()
  ]);
  set('slArchived',walk.games_archived??history.games?.length??'—');
  set('slPredictions',audit.prediction_count??'—');
  set('slSettled',audit.settled_matches??0);
  const settled=Number(audit.readiness?.settled_matches??audit.settled_matches??0);
  const required=Number(audit.readiness?.required_matches??20);
  const progress=required>0?Math.max(0,Math.min(100,settled/required*100)):0;
  set('slProgressText',settled+' / '+required+' matchs');
  set('slVerdictTitle',audit.readiness?.ready?'Seuil de calibration atteint':'NEPTUNE est en calibration');
  set('slVerdictNote',audit.readiness?.ready?'Le seuil minimal est atteint. Les autres critères restent à examiner.':'Échantillon encore trop réduit : les indicateurs sont descriptifs, pas une validation.');
  const progressBar=document.getElementById('slProgressBar');
  if(progressBar){progressBar.setAttribute('aria-valuemax',String(required));progressBar.setAttribute('aria-valuenow',String(settled));}
  const progressFill=document.getElementById('slProgressFill');
  if(progressFill)progressFill.style.width=progress+'%';
  set('slSnapshots',audit.snapshot_count??'—');
  set('slMae',cell(audit.model_mae));
  set('slRmse',cell(audit.model_rmse));
  set('slBias',cell(audit.mean_bias));
  set('slBrier',cell(audit.brier_score));
  const gates=audit.readiness?.gating||{};
  const gateLabels={min_forecast_matches:'Minimum de matchs prévus réglés',min_clv_observations:'Minimum d\'observations CLV',positive_clv:'CLV moyen positif',mae_below_15:'MAE inférieur à 15 points',min_probability_observations:'Minimum d\'observations probabilistes',brier_below_0_25:'Brier inférieur à 0,25'};
  const gateGrid=document.getElementById('slGateGrid');
  if(gateGrid){gateGrid.querySelectorAll('[data-gate]').forEach(item=>{const key=item.dataset.gate,passed=gates[key]===true;item.classList.toggle('is-pass',passed);const state=item.querySelector('strong');if(state)state.textContent=passed?'SATISFAIT': 'NON SATISFAIT';item.setAttribute('aria-label',gateLabels[key]+': '+(passed?'satisfait':'non satisfait'));});}
  const gateStatus=document.getElementById('slGateStatus');if(gateStatus)gateStatus.textContent=audit.readiness?.ready?'VALIDATION':'CALIBRATION';
  const gateFoot=document.getElementById('slGateFootnote');if(gateFoot)gateFoot.textContent=Object.keys(gateLabels).filter(k=>gates[k]!==true).length+' conditions sur 6 restent fermées. Aucune valeur manquante n’est interprétée comme une réussite.';
  const brierEl=document.getElementById('slBrier');if(brierEl)brierEl.classList.toggle('is-fail',audit.brier_score==null||audit.brier_score>=0.25);
  statisticsDiagnostics=audit.diagnostics||{};renderDiagnostics();
  set('statsUpdated',audit.generated_at?'RAPPORT '+new Date(audit.generated_at).toLocaleString('fr-CH',{timeZone:'Europe/Zurich'}):'RAPPORT DISPONIBLE');
  const comparisons=walk.common_cohort?.comparisons||walk.comparisons||{};
  renderWalkChart(walk.common_cohort?.comparisons||walk.comparisons||{});
  renderSlateChart(ledgerEvents);
  const rows=Object.entries(comparisons).map(([name,x])=>({name,sample:x.sample_size,mae:x.mae,rmse:x.rmse,bias:x.mean_bias})).sort((x,y)=>(x.mae??Infinity)-(y.mae??Infinity));
  const wb=document.getElementById('slWalkRows');
  if(wb)wb.innerHTML=rows.length?rows.map(x=>'<tr><td>'+esc(x.name.replaceAll('_',' '))+'</td><td>'+cell(x.sample)+'</td><td>'+cell(x.mae)+'</td><td>'+cell(x.rmse)+'</td><td>'+cell(x.bias)+'</td></tr>').join(''):'<tr><td colspan="5">Aucune comparaison historique disponible.</td></tr>';
  const rb=document.getElementById('slRecentRows'),recent=Array.isArray(audit.recent_ledger)?audit.recent_ledger:[];
  const settledEvents=[...new Map(ledgerEvents.filter(x=>x.event_type==='settlement'&&x.match_id).map(x=>[String(x.match_id),x])).values()];
  const wins=settledEvents.filter(x=>String(x.result||'').toUpperCase()==='WIN').length;
  const losses=settledEvents.filter(x=>String(x.result||'').toUpperCase()==='LOSS').length;
  const pushes=settledEvents.filter(x=>['PUSH','VOID','TIE'].includes(String(x.result||'').toUpperCase())).length;
  const graded=wins+losses,rate=graded?wins/graded*100:null,total=graded+pushes;
  set('slWinRate',rate==null?'—':rate.toFixed(1).replace('.',',')+'%');
  set('slWinRateSample',graded?wins+' gagnés / '+graded+' décisions':'Aucun pronostic réglé');
  set('slWins',wins);set('slLosses',losses);set('slPushes',pushes);
  set('slAverageMae',cell(audit.model_mae));set('slAverageRmse',cell(audit.model_rmse));set('slAverageBias',cell(audit.mean_bias));set('slAverageBrier',cell(audit.brier_score));
  const chronological=settledEvents.slice().sort((a,b)=>String(a.game_date||a.settled_at||'').localeCompare(String(b.game_date||b.settled_at||'')));
  let cumulativeWins=0;const trendValues=chronological.filter(x=>['WIN','LOSS'].includes(String(x.result||'').toUpperCase())).map((x,i)=>{if(String(x.result).toUpperCase()==='WIN')cumulativeWins++;return {label:(x.away||'?')+' @ '+(x.home||'?'),rate:cumulativeWins/(i+1)*100};});
  const trendTarget=document.getElementById('slWinTrend');
  if(trendTarget&&trendValues.length){const W=520,H=116,pad=12,lo=0,hi=100,pts=trendValues.map((x,i)=>({x:pad+(trendValues.length===1?(W-2*pad)/2:i*(W-2*pad)/(trendValues.length-1)),y:H-pad-(x.rate-lo)/(hi-lo)*(H-2*pad)}));const path=pts.map((p,i)=>(i?'L':'M')+p.x.toFixed(1)+' '+p.y.toFixed(1)).join(' ');const area=path+' L '+pts[pts.length-1].x.toFixed(1)+' '+(H-pad)+' L '+pts[0].x.toFixed(1)+' '+(H-pad)+' Z';trendTarget.innerHTML='<div class="trend-axis"><span>100%</span><span>50%</span><span>0%</span></div><svg viewBox="0 0 '+W+' '+H+'" role="img" aria-label="Évolution cumulée du taux de réussite : '+trendValues.map(x=>Math.round(x.rate)+' pour cent').join(', ')+'"><defs><linearGradient id="trendFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ff6547" stop-opacity=".22"/><stop offset="1" stop-color="#ff6547" stop-opacity="0"/></linearGradient></defs><line x1="'+pad+'" y1="'+(H-pad)+'" x2="'+(W-pad)+'" y2="'+(H-pad)+'" class="trend-gridline"/><line x1="'+pad+'" y1="'+(H/2)+'" x2="'+(W-pad)+'" y2="'+(H/2)+'" class="trend-gridline"/><path d="'+area+'" fill="url(#trendFill)"/><path d="'+path+'" class="trend-line"/>'+pts.map((p,i)=>'<circle cx="'+p.x+'" cy="'+p.y+'" r="9" class="trend-hit"><title>'+esc(trendValues[i].label)+' · '+fmt(trendValues[i].rate)+'%</title></circle><circle cx="'+p.x+'" cy="'+p.y+'" r="3.5" class="trend-point"><title>'+esc(trendValues[i].label)+' : '+fmt(trendValues[i].rate)+'%</title></circle>').join('')+'</svg><div class="trend-end-label"><span>PREMIER RÈGLEMENT</span><b>'+fmt(trendValues[trendValues.length-1].rate)+'%</b><span>DERNIER RÈGLEMENT</span></div>';}
  else if(trendTarget)trendTarget.innerHTML='<div class="stats-chart-empty">Pas assez de règlements avec issue WIN / LOSS pour tracer une tendance.</div>';
  set('slWinTrendLatest',rate==null?'—':rate.toFixed(1).replace('.',',')+'%');
  set('slWinTrendNote',trendValues.length?trendValues.length+' matchs · taux cumulé après chaque règlement, sans projection de tendance future.':'Aucune série chronologique exploitable.');

  const winSeg=document.getElementById('slWinSegment'),lossSeg=document.getElementById('slLossSegment'),pushSeg=document.getElementById('slPushSegment');
  if(total){if(winSeg)winSeg.style.width=(wins/total*100)+'%';if(lossSeg)lossSeg.style.width=(losses/total*100)+'%';if(pushSeg)pushSeg.style.width=(pushes/total*100)+'%';}
  set('slWinRateNote',graded<20?'Lecture provisoire : '+graded+' décisions évaluées seulement. Le taux décrit le passé observé, mais ne valide pas NEPTUNE. Les push sont exclus du dénominateur.':'Taux calculé sur '+graded+' décisions réglées. Les push sont exclus du dénominateur.');
  renderErrorChart(recent);
  renderMatchComparisonChart(recent);
  // Performance/ROI figures remain intentionally suppressed at overview levels; tiny samples are not decision-grade.
  if(rb)rb.innerHTML=recent.length?recent.map(x=>'<tr><td>'+esc((x.away||'')+' @ '+(x.home||''))+'</td><td>'+cell(x.projected_total)+'</td><td>'+cell(x.actual_total)+'</td><td>'+cell(x.absolute_error)+'</td><td>'+cell(x.market_line)+'</td><td>'+esc(x.result||'Sans marché')+'</td></tr>').join(''):'<tr><td colspan="6">Les premiers résultats prospectifs apparaîtront après les captures pré-match et le règlement des matchs.</td></tr>';
  set('slWalkNote','Échantillon walk-forward : '+(walk.common_cohort?.sample_size??walk.best_by_mae?.sample_size??0)+' matchs comparables. Les résultats historiques sont distincts du registre prospectif.');
  set('slDataNote',(audit.prediction_count??0)+' prédictions · '+(audit.snapshot_count??0)+' observations de marché · '+(audit.settled_matches??0)+' règlements. Les projections sans marché sont conservées, mais ne produisent ni CLV ni résultat de pari.');
 }catch(err){console.warn('Statistics Lab unavailable',err);set('statsUpdated','DONNÉES INDISPONIBLES')}
}

async function refresh(){
 if(refreshBusy)return;refreshBusy=true;let eOK=false,pOK=false;
 try{
  const snapshot=await fetchJSON('data/market_feed.json?t='+Date.now(),10000);
  if(Array.isArray(snapshot.games)){
   feed=snapshot;
   games=snapshot.games.map(g=>({...g}));
   eOK=snapshot.sources?.espn?.status==='connected';
   pOK=snapshot.sources?.polymarket?.status==='connected';
  }
 }catch(err){console.warn('Verified market snapshot unavailable',err)}
 // ESPN may refresh scores/status, but the generated snapshot remains the sole
 // authority for model outputs and Polymarket matching.
 try{
  const board=await fetchJSON(ESPN,8000);
  const fresh=normalizeESPN(board);
  if(fresh.length){
   const byId=new Map(games.map(g=>[String(g.id),g]));
   for(const update of fresh){
    const id=String(update.id),prior=byId.get(id);
    if(prior){
     byId.set(id,{...prior,...update,
      marketLine:prior.marketLine??null,overProbability:prior.overProbability??null,
      marketName:prior.marketName??null,marketUrl:prior.marketUrl??null,
      volume:prior.volume??null,market_id:prior.market_id??null,
      marketMatched:prior.marketMatched===true,model:prior.model??{available:false,reason:'Projection absente du snapshot.'}});
    }else{
     byId.set(id,{...update,marketLine:null,overProbability:null,marketName:null,
      marketUrl:null,volume:null,market_id:null,marketMatched:false,
      model:{available:false,reason:'Match absent du dernier snapshot quantitatif.'}});
    }
   }
   games=[...byId.values()].sort((a,b)=>new Date(a.date)-new Date(b.date));
   eOK=true;
  }
 }catch(err){console.warn('ESPN direct refresh failed; verified snapshot retained',err)}
 await refreshAudit();
 await refreshStatistics();
 settlePositions();render();
 const dot=$('#connectionDot'),label=$('#connectionLabel');
 dot.className=eOK?'live':(pOK?'':'down');
 label.textContent=eOK?(pOK?'ESPN + POLYMARKET SNAPSHOT':'ESPN LIVE · MARKET SNAPSHOT'):(pOK?'POLYMARKET SNAPSHOT · ESPN FALLBACK':'OFFLINE / SNAPSHOT');
 $('#lastUpdate').textContent='LAST SYNC '+new Date().toLocaleTimeString('fr-CH',{timeZone:'Europe/Zurich'});
 $('#espnStatus').textContent=eOK?'Connected / fallback':'Unavailable';
 $('#polyStatus').textContent=pOK?'Verified snapshot':'Unavailable';
 $('#feedTimestamp').textContent=feed.generated_at?new Date(feed.generated_at).toLocaleString('fr-CH',{timeZone:'Europe/Zurich'}):'Client refresh '+new Date().toLocaleTimeString('fr-CH',{timeZone:'Europe/Zurich'});
 refreshBusy=false;
}
// LIVE_INTEL_BRIDGE: external context is local-only and never treated as verified source data.
function loadBridge(){try{const v=JSON.parse(localStorage.getItem(BRIDGE_KEY)||'{}');return v&&typeof v==='object'?v:{}}catch{return {}}}
let bridgeOverrides=loadBridge();
function finiteOrNull(v){if(v===null||v===undefined||v==='')return null;const n=Number(v);return Number.isFinite(n)?n:null}
function parseBridgePayload(raw){
 if(String(raw).length>8000)throw Error('Le contexte dépasse 8 Ko.');
 if(!window.NTLBridgeCore)throw Error('Module Live Bridge indisponible.');
 const checked=window.NTLBridgeCore.validate(raw,games.map(g=>g.id),Date.now());
 return {...checked.payload,stale:checked.stale,age_minutes:checked.age_minutes,
  timestamp_utc:checked.payload.timestamp_utc||new Date().toISOString(),
  source_note:checked.payload.source_note||'Source externe non précisée',
  origin:'EXTERNAL_AI_UNVERIFIED'};
}
function normalCdf(z){const x=Math.abs(z),t=1/(1+0.2316419*x),d=0.3989422804014327*Math.exp(-x*x/2),p=1-d*t*(0.319381530+t*(-0.356563782+t*(1.781477937+t*(-1.821255978+t*1.330274429))));return z>=0?p:1-p}
function effectiveGame(g){
 const o=bridgeOverrides[g.id];if(!o)return g;
 const out={...g,marketLine:o.live_market_line??g.marketLine,liveOverAsk:o.live_over_ask??null,bridgeOverride:o};
 if(g.model?.available&&Number.isFinite(Number(g.model.projected_total))){
  const projected=Number(g.model.projected_total)+(o.injury_impact_pts||0);
  const line=out.marketLine;
  const sigma=Number(g.model.predictive_std)||18.5;
  out.baseModel={...g.model};
  const pOt=Number.isFinite(Number(g.model.p_ot))?Number(g.model.p_ot):0.06;
  out.model={...g.model,projected_total:projected,edge_points:line===null?null:projected-line,
   over_probability_normal_pct:line===null?null:window.NTLBridgeCore.mixtureOverProbability(projected,line,sigma,pOt)*100,
   probability_status:'EXTERNAL_OVERRIDE_OT_MIXTURE_PRIOR_NOT_EMPIRICALLY_CALIBRATED'};
 }
 return out;
}
function renderBridgeOverrides(){
 const root=$('#bridgeOverrides');if(!root)return;
 const vals=Object.values(bridgeOverrides);
 root.innerHTML=vals.length?vals.map(o=>`<article class="bridge-item"><b>${esc(o.game_id)} · ${esc(o.source_note)}</b><small>${esc(o.timestamp_utc)} · Impact ${o.injury_impact_pts??'—'} pts · Ligne ${o.live_market_line??'—'} · OVER ask ${o.live_over_ask??'—'}</small><span class="bridge-tag">EXTERNAL / UNVERIFIED</span></article>`).join(''):'<div class="empty">Aucun override actif.</div>';
}
function applyBridge(){
 try{
  const o=parseBridgePayload($('#bridgeInput').value);
  const game=games.find(g=>g.id===o.game_id);
  if(!game)throw Error('game_id inconnu dans le flux actuel. Vérifie le scoreboard et réessaie.');
  bridgeOverrides[o.game_id]=o;localStorage.setItem(BRIDGE_KEY,JSON.stringify(bridgeOverrides));
  $('#bridgeStatus').textContent=`Contexte appliqué à ${game.awayName} @ ${game.homeName}. ${o.stale?'ATTENTION : horodatage ancien ou futur. ':''}Ajustements locaux, non vérifiés et non calibrés.`;
  renderBridgeOverrides();render();toast('Contexte externe appliqué localement.');
 }catch(e){$('#bridgeStatus').textContent='Erreur : '+e.message;toast('Contexte non appliqué.')}
}
async function copyLiveState(){
 const payload={schema:'ntl.live-bridge.export.v1',exported_at_utc:new Date().toISOString(),timezone:'Europe/Zurich',data_status:'OBSERVED_FEED_PLUS_UNVERIFIED_EXTERNAL_OVERRIDES',games:games.map(g=>{const x=effectiveGame(g);return{game_id:x.id,away:x.awayName,home:x.homeName,start_utc:x.date,state:status(x),score:{away:x.awayScore,home:x.homeScore},market:{line:x.marketLine,over_price:x.overProbability===null?null:x.overProbability/100,matched:x.marketMatched===true},model:{projected_total:x.model?.projected_total??null,over_probability_pct:x.model?.over_probability_normal_pct??null,edge_points:x.model?.edge_points??null,status:x.model?.probability_status??'unavailable'},external_override:x.bridgeOverride??null}}),open_positions:positions.filter(p=>p.result==='open').map(p=>({game_id:p.id,selection:p.selection,stake:p.stake??null,entry_price:p.entryPrice??null}))};
 const text=JSON.stringify(payload,null,2);
 try{if(navigator.clipboard?.writeText){await navigator.clipboard.writeText(text)}else{const ta=document.createElement('textarea');ta.value=text;document.body.appendChild(ta);ta.select();document.execCommand('copy');ta.remove()}toast('État copié pour Live Cockpit AI.')}catch{download('nba-totals-live-bridge.json',text,'application/json');toast('Clipboard indisponible : export JSON téléchargé.')}
}
const applyBridgeBtn=$('#bridgeApply');if(applyBridgeBtn)applyBridgeBtn.addEventListener('click',applyBridge);
const clearBridgeBtn=$('#bridgeClear');if(clearBridgeBtn)clearBridgeBtn.addEventListener('click',()=>{if(!confirm('Effacer tous les contextes externes locaux ?'))return;bridgeOverrides={};localStorage.removeItem(BRIDGE_KEY);renderBridgeOverrides();render();$('#bridgeStatus').textContent='Overrides effacés.'});
const copyStateBtn=$('#copyLiveState');if(copyStateBtn)copyStateBtn.addEventListener('click',copyLiveState);
function pickSignal(g){
 const m=g.model||{}, modelOver=m.over_probability_normal_pct==null?NaN:Number(m.over_probability_normal_pct), marketOver=g.overProbability==null?NaN:Number(g.overProbability);
 if(!m.available||!Number.isFinite(modelOver)||!Number.isFinite(marketOver)||g.marketLine===null||g.marketLine===undefined||g.marketMatched!==true)
  return {side:'WAIT',label:'PAS DE PARI',prob:null,marketProb:null,edge:null,price:null,reason:!g.marketMatched?'Marché total non reconnu':!m.available?'Projection indisponible':'Probabilité ou prix manquant'};
 const overEdge=modelOver-marketOver,underEdge=-overEdge;
 const side=overEdge>=5?'OVER':underEdge>=5?'UNDER':'WAIT';
 const leanSide=overEdge>=0?'OVER':'UNDER';
 const prob=leanSide==='OVER'?modelOver:100-modelOver;
 const marketProb=leanSide==='OVER'?marketOver:100-marketOver;
 const edge=Math.abs(overEdge);
 const price=marketProb/100,payout=price>0?10/price:null,profit=payout===null?null:payout-10;
 const strength=edge>=8?'SIGNAL FORT':edge>=5?'VALEUR À ÉTUDIER':'PAS DE VALEUR SUFFISANTE';
 return {side,leanSide,label:side==='OVER'?'JOUER OVER':side==='UNDER'?'JOUER UNDER':'PAS DE PARI',prob,marketProb,edge,price,payout,profit,strength,reason:side==='WAIT'?'Tendance '+leanSide+' : le prix du marché absorbe presque tout l’avantage estimé.':'Avantage estimé de '+edge.toFixed(1)+' points face au prix indicatif du marché.'};
}
function liveInsight(g,model){
 if(status(g)!=='live')return '<div class="live-insight-idle"><span class="live-insight-pulse"></span><span>NEPTUNE LIVE TRACK</span><small>En attente des données de match en direct</small></div>';
 const l=liveCalc(g);
 const projected=l?.projected;
 const baseline=model?.available?Number(model.projected_total):null;
 const delta=projected!==null&&projected!==undefined&&Number.isFinite(Number(projected))&&Number.isFinite(baseline)?Number(projected)-baseline:null;
 const tone=delta===null?'neutral':Math.abs(delta)<4?'steady':delta>0?'up':'down';
 const label=delta===null?'Comparaison indisponible':Math.abs(delta)<4?'Rythme proche de la projection':delta>0?'Rythme au-dessus de la projection':'Rythme sous la projection';
 return '<div class="live-insight-live"><div class="live-insight-top"><span><i></i> NEPTUNE LIVE TRACK</span><b>'+esc(g.period?'Q'+g.period+' · '+(g.displayClock||''):'EN DIRECT')+'</b></div><div class="live-insight-main"><div><small>RYTHME FINAL BRUT</small><strong>'+(projected==null?'—':fmt(projected))+'</strong><em>points extrapolés</em></div><div class="live-insight-delta '+tone+'"><small>ÉCART VS PROJECTION INITIALE</small><strong>'+(delta===null?'—':(delta>0?'+':'')+fmt(delta))+'</strong><em>'+esc(label)+'</em></div></div><div class="live-insight-foot">Indicateur descriptif basé sur le score et le temps écoulé · non calibré</div></div>';
}
function marketCard(g){
 g=effectiveGame(g);
 const state=status(g),tracked=positions.some(x=>x.id===g.id);
 const sig=pickSignal(g),model=g.model||{};
 const probability=sig.prob==null?'—':Math.round(sig.prob)+'%';
 const marketPrice=sig.marketProb==null?'—':fmt(sig.marketProb)+'%';
 const totalGap=model.available&&g.marketLine!=null?Number(model.projected_total)-Number(g.marketLine):null;
 const gapText=totalGap==null?'—':(totalGap>0?'+':'')+fmt(totalGap)+' pts';
 const side=sig.leanSide||'OVER';
 const decision=sig.side==='WAIT'&&sig.leanSide?'SURVEILLER':sig.side==='OVER'?'OVER':sig.side==='UNDER'?'UNDER':'PAS DE PARI';
 const decisionClass=sig.side==='OVER'?'pick-over':sig.side==='UNDER'?'pick-under':'pick-wait';
 const edgeClass=sig.edge==null?'neutral':sig.edge>=5?'good':'caution';
 const gapSupports=sig.side==='OVER'?totalGap>0:sig.side==='UNDER'?totalGap<0:false;
 const gapClass=totalGap==null?'neutral':sig.side==='WAIT'?'caution':gapSupports?'good':'bad';
 const signalText=sig.edge==null?'DONNÉES INSUFFISANTES':sig.edge>=8?'EDGE ÉLEVÉ':sig.edge>=5?'EDGE INTÉRESSANT':'EDGE INSUFFISANT';
 return `<article class="market-card decision-card clean-card">
  <div class="clean-head"><div><div class="decision-teams"><span>${esc(g.awayCode)}</span><span class="decision-at">@</span><span>${esc(g.homeCode)}</span></div><div class="decision-fullnames">${esc(g.awayName)} <span>contre</span> ${esc(g.homeName)}</div></div><div class="clean-date"><span class="status ${state}">${state==='live'?'LIVE':state==='final'?'TERMINÉ':'À VENIR'}</span><small>${esc(new Date(g.date).toLocaleString('fr-CH',{timeZone:'Europe/Zurich',day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'}))}</small></div></div>
  <div class="totals-compare">
   <div class="total-cell forecast"><span>TOTAL PRÉVU · NEPTUNE</span><strong>${model.available?fmt(model.projected_total):'—'}</strong><small>points estimés</small></div>
   <div class="total-divider">VS</div>
   <div class="total-cell market"><span>LIGNE DU MARCHÉ</span><strong>${g.marketLine==null?'—':fmt(g.marketLine)}</strong><small>points proposés</small></div>
  </div>
  <div class="gap-row"><span>ÉCART DE TOTAL</span><b class="tone-${gapClass}">${gapText}</b></div>
  <div class="clean-decision ${decisionClass}">
   <div><span class="decision-label">LECTURE NEPTUNE</span><strong>${decision==='SURVEILLER'?'SURVEILLER · '+side:decision}</strong></div>
   <div class="decision-prob"><strong>${probability}</strong><span>chance Neptune</span></div>
  </div>
  <div class="clean-metrics">
   <div><span>PRIX DU MARCHÉ · ${side}</span><b>${marketPrice}</b></div>
   <div><span>AVANTAGE (EDGE)</span><b class="tone-${edgeClass}">${sig.edge==null?'—':'+'+fmt(sig.edge)+' pp'}</b></div>
   <div><span>QUALIFICATION</span><b class="tone-${edgeClass}">${signalText}</b></div>
  </div>
  <details class="decision-details clean-details"><summary>Détails du modèle</summary>
   <div class="model-note">${model.available?`Total projeté ${fmt(model.projected_total)} pts · Probabilité OVER modèle ${fmt(model.over_probability_normal_pct)}% · rythme attendu ${fmt(model.expected_pace)} · probabilité OT ${model.p_ot!=null?fmt(model.p_ot*100)+'%':'prior 6%'}`:'Projection indisponible : '+esc(model.reason||'données insuffisantes')}</div>
   <p class="compact-reason">${esc(sig.reason||'Données insuffisantes pour établir un avantage.')}</p>
   <small class="clean-legend">Edge : différence entre la probabilité Neptune et le prix implicite du marché, en points de pourcentage. Les seuils actuels restent expérimentaux.</small>
   ${g.bridgeOverride?'<span class="bridge-tag">CONTEXTE EXTERNE NON VÉRIFIÉ</span>':''}
  </details>
  <div class="neptune-live-insight">${liveInsight(g,model)}</div>
  <div class="market-actions"><button class="track-btn ${tracked?'on':''}" data-track="${esc(g.id)}">${tracked?'✓ Suivi actif':'＋ Ajouter au suivi'}</button>${g.marketUrl?`<a class="market-link" href="${esc(g.marketUrl)}" target="_blank" rel="noopener">Voir le marché ↗</a>`:'<span class="market-link">Marché indisponible</span>'}</div>
 </article>`;
}

function liveCard(g){
 const l=liveCalc(g),diff=l?.projected!==null&&g.marketLine!==null?l.projected-g.marketLine:null,alert=diff===null?'Rythme disponible, marché total non identifié':Math.abs(diff)>8?(diff>0?'Rythme nettement au-dessus de la ligne':'Rythme nettement sous la ligne'):'Rythme proche de la ligne';
 return `<article class="live-card"><div class="live-head"><span>${esc(g.awayCode)} @ ${esc(g.homeCode)}</span><span class="live-badge">● LIVE ${esc(g.status||'IN PLAY')}</span></div><div class="live-main"><div class="live-team">${esc(g.awayName)}<b>${g.awayScore}</b></div><div class="live-score">${g.awayScore} : ${g.homeScore}</div><div class="live-team right">${esc(g.homeName)}<b>${g.homeScore}</b></div></div><div class="live-metrics"><div class="live-metric"><span>PERIOD / CLOCK</span><b>${g.period?`Q${g.period} ${esc(g.displayClock||'')}`:'—'}</b></div><div class="live-metric"><span>RAW FINAL PACE</span><b>${l?.projected?fmt(l.projected):'Calcul indisponible'}</b></div><div class="live-metric"><span>MARKET LINE</span><b>${g.marketLine??'—'}</b></div></div><div class="pace-alert ${diff!==null&&Math.abs(diff)>8?'hot':''}">${esc(alert)}${diff!==null?' · '+(diff>0?'+':'')+fmt(diff)+' pts':''}</div></article>`;
}
function render(){
 const live=games.filter(g=>status(g)==='live'),matched=games.filter(g=>g.marketMatched);
 $('#liveCount').textContent=live.length;$('#marketCount').textContent=matched.length;$('#trackCount').textContent=positions.length;
 $('#statLive').textContent=live.length;$('#statMarkets').textContent=matched.length;$('#statTracked').textContent=positions.length;
 const settled=positions.filter(p=>p.result==='won'||p.result==='lost'),wins=settled.filter(p=>p.result==='won').length;
 const roi=settled.reduce((s,p)=>s+(Number(p.pnl)||0),0);$('#statRoi').textContent=settled.length?fmt(roi)+' CHF':'—';
 // NBA slate dates follow the US Eastern calendar, not the user's Swiss calendar.
 const nbaDateKey=d=>new Intl.DateTimeFormat('en-CA',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit'}).format(d);
 const todayKey=nbaDateKey(new Date());
 const todayGames=games.filter(g=>nbaDateKey(new Date(g.date))===todayKey&&status(g)!=='final').sort((a,b)=>new Date(a.date)-new Date(b.date));
 const session=$('#sessionDate');if(session)session.textContent=new Date().toLocaleDateString('fr-CH',{timeZone:'Europe/Zurich',weekday:'long',day:'numeric',month:'long'});
 const count=$('#todayGameCount');if(count)count.textContent=todayGames.length+' '+(todayGames.length>1?'matchs aujourd’hui':'match aujourd’hui');
 $('#topMarkets').innerHTML=todayGames.length?todayGames.map(marketCard).join(''):'<div class="empty">Aucun match NBA programmé aujourd’hui. La liste se remplira automatiquement dès la prochaine actualisation des données.</div>';
 $('#overviewLive').innerHTML=live.length?live.map(liveCard).join(''):'<div class="empty">Aucun match en cours à cet instant.</div>';
 if($('#liveGames'))$('#liveGames').innerHTML=live.length?live.map(liveCard).join(''):'<div class="empty">Aucun match en cours. Les scores se mettent à jour automatiquement.</div>';
 const bt=feed.backtest||{};if($('#btSample')){$('#btSample').textContent=bt.sample_size??0;$('#btWin').textContent=bt.market_win_rate==null?'—':fmt(bt.market_win_rate)+'%';$('#btRoi').textContent=bt.theoretical_roi==null?'—':fmt(bt.theoretical_roi)+'%';$('#btNote').textContent=bt.note||'Rapport de backtest indisponible.';}
 renderBoard();renderPortfolio();renderOmegaAudit(bt);renderBridgeOverrides();
}

function renderOmegaAudit(bt){
 const r=bt.readiness||{},n=Number(bt.settled_matches??bt.sample_size??0),pct=Math.min(100,n/20*100);
 const put=(id,v)=>{const el=$(id);if(el)el.textContent=v};
 put('#ledgerProgress',`${n} / 20 matchs réglés`);put('#ledgerStatus',r.ready?'VALIDATION ACTIVE':'MODE CALIBRATION');
 const bar=$('#ledgerProgressBar');if(bar)bar.style.width=pct+'%';
 put('#ledgerMae',bt.model_mae==null?'—':fmt(bt.model_mae));put('#ledgerBias',bt.mean_bias==null?'—':fmt(bt.mean_bias));
 put('#ledgerClv',bt.clv_mean==null?'—':fmt(bt.clv_mean));put('#ledgerBrier',bt.brier_score==null?'—':fmt(bt.brier_score));
 put('#ledgerRoi',bt.flat_roi_pct==null?'—':fmt(bt.flat_roi_pct)+'%');put('#ledgerQuarterRoi',bt.quarter_kelly_roi_pct==null?'—':fmt(bt.quarter_kelly_roi_pct)+'%');put('#ledgerSigma',bt.sigma_shrunk==null?'18.5':fmt(bt.sigma_shrunk));
 put('#ledgerNote',bt.note||'Les captures sont archivées dans GitHub.');
 const rows=bt.recent_ledger||[],body=$('#ledgerRows');
 if(body)body.innerHTML=rows.length?rows.map(x=>`<tr><td>${esc(x.away||'—')} @ ${esc(x.home||'—')}</td><td>${fmt(x.projected_total)}</td><td>${fmt(x.market_line)}</td><td>${fmt(x.actual_total)}</td><td>${fmt(x.absolute_error)}</td><td>${x.clv_points==null?'—':fmt(x.clv_points)}</td><td>${esc(x.result||'—')}</td></tr>`).join(''):'<tr><td colspan="7">Aucun match réglé dans le ledger.</td></tr>';
}

function renderBoard(){
 let list=games.filter(g=>status(g)==='upcoming'),q=$('#search').value.toLowerCase(),f=$('#marketFilter').value,sort=$('#marketSort').value;
 if(q)list=list.filter(g=>(g.homeName+' '+g.awayName+' '+g.homeCode+' '+g.awayCode).toLowerCase().includes(q));
 if(f==='market')list=list.filter(g=>g.marketMatched);
 list.sort((a,b)=>sort==='edge'?Math.abs(Number(b.model?.edge_points)||0)-Math.abs(Number(a.model?.edge_points)||0):sort==='volume'?(b.volume||0)-(a.volume||0):new Date(a.date)-new Date(b.date));
 $('#boardCount').textContent=list.length+' matchs';$('#marketBoard').innerHTML=list.length?list.map(marketCard).join(''):'<div class="empty">Aucun match pour ces filtres.</div>';bindTrack($('#marketBoard'));bindTrack($('#topMarkets'));
}
function bindTrack(root){
 root.querySelectorAll('[data-track]').forEach(b=>b.addEventListener('click',()=>{const g=games.find(x=>x.id===b.dataset.track);if(g)prefillKelly(g);toggleTrack(b.dataset.track)}));
 root.querySelectorAll('[data-bridge-kelly]').forEach(b=>b.addEventListener('click',()=>{const raw=games.find(x=>x.id===b.dataset.bridgeKelly);if(!raw)return;const g=effectiveGame(raw);$('#userProbability').value=Number(g.model.over_probability_normal_pct).toFixed(1);const ask=g.bridgeOverride.live_over_ask;$('#marketPrice').value=ask!==null?Number(ask).toFixed(3):'';kelly();switchTab('portfolio');toast('Simulation indicative uniquement — contexte externe non vérifié.');}));
}
function prefillKelly(g){
 if(g?.model?.probability_status!=='empirically_calibrated'||g?.model?.over_probability_normal_pct==null||g?.overProbability==null){toast('Kelly auto-prérempli indisponible : calibration empirique non validée.');return;}
 $('#userProbability').value=Number(g.model.over_probability_normal_pct).toFixed(1);
 $('#marketPrice').value=Number(g.overProbability/100).toFixed(3);
 kelly();switchTab('portfolio');toast('Simulateur prérempli avec probabilité calibrée.');
}
function toggleTrack(id){
 const g=games.find(x=>x.id===String(id));if(!g)return;
 const ix=positions.findIndex(x=>x.id===g.id);
 if(ix>=0){positions.splice(ix,1);toast('Suivi retiré.')}
 else{positions.unshift({id:g.id,home:g.homeName,away:g.awayName,selection:null,marketLine:g.marketLine,price:g.overProbability===null?null:g.overProbability/100,createdAt:new Date().toISOString(),result:'open',pnl:0});toast('Match ajouté au portfolio.')}
 persistPositions();render();
}
function settlePositions(){
 for(const p of positions){const g=games.find(x=>x.id===p.id);if(!g||status(g)!=='final'||p.result!=='open'||!p.selection||!Number.isFinite(Number(p.marketLine)))continue;
  const final=Number(g.homeScore)+Number(g.awayScore),won=p.selection==='OVER'?final>p.marketLine:final<p.marketLine;
  p.result=final===p.marketLine?'push':won?'won':'lost';
  if(p.stake&&p.entryPrice){p.pnl=p.result==='won'?p.stake*(1/p.entryPrice-1):p.result==='lost'?-p.stake:0;}
 }persistPositions();
}
function renderPortfolio(){
 const open=positions.filter(p=>p.result==='open'),won=positions.filter(p=>p.result==='won'),lost=positions.filter(p=>p.result==='lost'),closed=won.length+lost.length;
 $('#portOpen').textContent=open.length;$('#portRecord').textContent=won.length+' / '+lost.length;$('#portWinRate').textContent=closed?Math.round(won.length/closed*100)+'%':'—';
 $('#portfolioList').innerHTML=positions.length?[...positions].map(p=>`<article class="position"><div class="position-head"><b>${esc(p.away)} @ ${esc(p.home)}</b><small>${new Date(p.createdAt).toLocaleDateString('fr-CH')}</small></div><div class="position-meta"><span>STATUS <b>${p.result.toUpperCase()}</b></span><span>LINE <b>${p.marketLine??'—'}</b></span><span>P&L <b>${fmt(p.pnl||0)} CHF</b></span></div><div class="position-actions"><button data-select="${esc(p.id)}">Settle / pick side</button><button data-remove="${esc(p.id)}">Remove</button></div></article>`).join(''):'<div class="empty">Aucun match suivi pour le moment.</div>';
 $('#portfolioList').querySelectorAll('[data-select]').forEach(b=>b.onclick=()=>pickPosition(b.dataset.select));$('#portfolioList').querySelectorAll('[data-remove]').forEach(b=>b.onclick=()=>{positions=positions.filter(p=>p.id!==b.dataset.remove);persistPositions();render()});
}
function pickPosition(id){const p=positions.find(x=>x.id===id);if(!p)return;const side=prompt('Choisis OVER ou UNDER pour ce suivi :','OVER');if(!side)return;const s=side.toUpperCase();if(!['OVER','UNDER'].includes(s)){toast('Choix invalide.');return}p.selection=s;const stake=Number(prompt('Mise simulée en CHF (facultatif) :','0'));p.stake=Number.isFinite(stake)&&stake>0?stake:0;const price=p.price;if(price&&price>0&&price<1)p.entryPrice=s==='OVER'?price:1-price;persistPositions();settlePositions();render();toast('Position mise à jour.')}
function kelly(){
 const bankroll=Math.max(0,Number($('#bankroll').value)||0),p=(Number($('#userProbability').value)||0)/100,price=Number($('#marketPrice').value);
 if(!(price>0&&price<1)||!Number.isFinite(p)||p<0||p>1){['#kellyFull','#kellyQuarter','#kellyEv'].forEach(s=>$(s).textContent='—');return}
 const k=window.NTLBridgeCore.binaryKelly(p,price,bankroll);
 $('#kellyFull').textContent=k.full_kelly_fraction==null?'—':fmt(k.full_kelly_fraction*100)+'%';
 $('#kellyQuarter').textContent=fmt(k.stake_amount)+' CHF';
 $('#kellyEv').textContent=(k.expected_value_per_staked>=0?'+':'')+fmt(k.expected_value_per_staked*100)+'% · '+k.status;
}
['#bankroll','#userProbability','#marketPrice'].forEach(s=>$(s).addEventListener('input',kelly));
$('#saveBankroll').onclick=()=>{localStorage.setItem(BANK_KEY,JSON.stringify({bankroll:Number($('#bankroll').value)||0}));toast('Bankroll sauvegardée localement.')};
$('#exportPortfolio').onclick=()=>download('nba-totals-apex-portfolio.json',JSON.stringify({exportedAt:new Date().toISOString(),positions},null,2),'application/json');
$('#clearPortfolio').onclick=()=>{if(confirm('Effacer tous les suivis ?')){positions=[];persistPositions();render()}};
function download(name,content,type){const a=document.createElement('a'),url=URL.createObjectURL(new Blob([content],{type}));a.href=url;a.download=name;a.click();URL.revokeObjectURL(url)}
$$('.nav-btn').forEach(b=>b.addEventListener('click',()=>switchTab(b.dataset.tab)));$$('[data-goto]').forEach(b=>b.addEventListener('click',()=>switchTab(b.dataset.goto)));
function switchTab(t){$$('.nav-btn').forEach(b=>b.classList.toggle('active',b.dataset.tab===t));$$('.tab-panel').forEach(p=>p.classList.toggle('active',p.id==='tab-'+t));window.scrollTo({top:0,behavior:'smooth'})}
['#search','#marketFilter','#marketSort'].forEach(s=>$(s).addEventListener(s==='#search'?'input':'change',renderBoard));
const syncBtn=$('#syncNow');if(syncBtn)syncBtn.addEventListener('click',async()=>{syncBtn.disabled=true;syncBtn.textContent='Synchronisation…';try{await refresh();toast('Synchronisation terminée.')}finally{syncBtn.disabled=false;syncBtn.textContent='Synchroniser maintenant'}});
window.addEventListener('online',refresh);document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh()});
window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();deferredInstall=e;$('#installBtn').classList.remove('hidden')});
$('#installBtn').onclick=async()=>{if(!deferredInstall){toast('Sur iPhone : Partager → Sur l’écran d’accueil.');return}deferredInstall.prompt();await deferredInstall.userChoice;deferredInstall=null;$('#installBtn').classList.add('hidden')};
if('serviceWorker'in navigator&&location.protocol.startsWith('http'))navigator.serviceWorker.register('sw.js').catch(console.warn);
try{const b=JSON.parse(localStorage.getItem(BANK_KEY)||'{}');if(b.bankroll)$('#bankroll').value=b.bankroll}catch{}
kelly();refresh();setInterval(()=>{if(!document.hidden)refresh()},30000);
