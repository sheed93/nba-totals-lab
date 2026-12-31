'use strict';
// Generated files live on the `data` branch so that data updates never redeploy the site.
const DATA_BASE='https://raw.githubusercontent.com/sheed93/nba-totals-lab/data/';
// Live scoreboard is fetched through the same-origin Vercel API proxy.
const TRACK_KEY='ntl_apex_positions_v1', BANK_KEY='ntl_apex_bankroll_v1', BRIDGE_KEY='ntl_neptune_live_overrides_v1';
let feed={games:[],sources:{}},games=[],positions=loadPositions(),deferredInstall=null,refreshBusy=false;
const $=s=>document.querySelector(s);
const $$=s=>[...document.querySelectorAll(s)];
function switchTab(t){
 const target=document.getElementById('tab-'+t);
 if(!target)return;
 $$('.nav-btn').forEach(b=>b.classList.toggle('active',b.dataset.tab===t));
 $$('.tab-panel').forEach(p=>p.classList.toggle('active',p===target));
 window.scrollTo({top:0,behavior:'smooth'});
}
document.addEventListener('click',e=>{
 const b=e.target.closest('.nav-btn[data-tab], [data-goto]');
 if(!b)return;
 const tab=b.dataset.tab||b.dataset.goto;
 if(tab){e.preventDefault();switchTab(tab);}
});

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
function nbaEasternDateParam(now=new Date()){
 const parts=new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(now);
 const part=type=>parts.find(x=>x.type===type)?.value||'';
 return part('year')+part('month')+part('day');
}
const ESPN_TO_NBA={GS:'GSW',NO:'NOP',NY:'NYK',UTAH:'UTA',SA:'SAS',WSH:'WAS'};
const nbaCode=c=>ESPN_TO_NBA[c]||c||'?';
function normalizeESPN(data){
 return (data.events||[]).map(ev=>{
  const c=ev.competitions?.[0],cs=c?.competitors||[],h=cs.find(x=>x.homeAway==='home'),a=cs.find(x=>x.homeAway==='away');
  if(!h||!a)return null;const st=ev.status||{},typ=st.type||{};
  return{id:String(ev.id),date:ev.date,homeCode:nbaCode(h.team?.abbreviation),awayCode:nbaCode(a.team?.abbreviation),homeName:h.team?.displayName||h.team?.name||'Home',awayName:a.team?.displayName||a.team?.name||'Away',homeScore:Number(h.score)||0,awayScore:Number(a.score)||0,state:typ.state||'pre',status:typ.shortDetail||typ.description||'À venir',period:st.period||st.periods?.current||0,displayClock:st.displayClock||null,completed:typ.state==='post',inProgress:typ.state==='in',marketLine:null,overProbability:null,marketName:null,marketUrl:null,volume:null,marketMatched:false};
 }).filter(Boolean);
}
const ALIASES={ATL:['atlanta hawks','hawks'],BOS:['boston celtics','celtics'],BKN:['brooklyn nets','nets'],CHA:['charlotte hornets','hornets'],CHI:['chicago bulls','bulls'],CLE:['cleveland cavaliers','cavaliers'],DAL:['dallas mavericks','mavericks'],DEN:['denver nuggets','nuggets'],DET:['detroit pistons','pistons'],GSW:['golden state warriors','warriors'],HOU:['houston rockets','rockets'],IND:['indiana pacers','pacers'],LAC:['la clippers','los angeles clippers','clippers'],LAL:['los angeles lakers','lakers'],MEM:['memphis grizzlies','grizzlies'],MIA:['miami heat'],MIL:['milwaukee bucks','bucks'],MIN:['minnesota timberwolves','timberwolves'],NOP:['new orleans pelicans','pelicans'],NYK:['new york knicks','knicks'],OKC:['oklahoma city thunder','thunder'],ORL:['orlando magic'],PHI:['philadelphia 76ers','76ers'],PHX:['phoenix suns','suns'],POR:['portland trail blazers','trail blazers'],SAC:['sacramento kings','kings'],SAS:['san antonio spurs','spurs'],TOR:['toronto raptors','raptors'],UTA:['utah jazz'],WAS:['washington wizards','wizards']};
function hasTeam(text,code){return (ALIASES[code]||[]).some(a=>text.toLowerCase().includes(a))}
function parseArray(v){if(Array.isArray(v))return v;try{return JSON.parse(v||'[]')}catch{return []}}
async function fetchJSON(url,timeout=8000){const c=new AbortController(),t=setTimeout(()=>c.abort(),timeout);try{const r=await fetch(url,{cache:'no-store',signal:c.signal});if(!r.ok)throw Error('HTTP '+r.status);return await r.json()}finally{clearTimeout(t)}}

function sourceAge(timestamp){if(!timestamp)return null;const ms=Date.parse(timestamp);return Number.isFinite(ms)?Math.max(0,(Date.now()-ms)/60000):null}
function sourceState(ok,age,maxAge){if(!ok)return 'INDISPONIBLE';if(age===null)return 'HORODATAGE ABSENT';return age>maxAge?'PÉRIMÉ':'À JOUR'}
function renderMorningRecap(audit){
 const set=(id,value)=>{const el=document.getElementById(id);if(el)el.textContent=value};
 const all=Array.isArray(audit?.recent_ledger)?audit.recent_ledger:[];
 const settled=all.filter(x=>x.event_type==='settlement'&&Number.isFinite(Number(x.actual_total)));
 const evaluated=settled.filter(x=>['WIN','LOSS'].includes(x.result));
 const wins=evaluated.filter(x=>x.result==='WIN').length;
 const losses=evaluated.filter(x=>x.result==='LOSS').length;
 const errors=settled.map(x=>Number(x.absolute_error)).filter(Number.isFinite);
 const mae=errors.length?errors.reduce((a,b)=>a+b,0)/errors.length:null;
 const latest=settled.reduce((v,x)=>{const t=Date.parse(x.settled_at||'');return Number.isFinite(t)?Math.max(v,t):v},0);
 set('morningRecapGames',settled.length||'—');
 set('morningRecapPicks',evaluated.length||'—');
 set('morningRecapRecord',evaluated.length?wins+' / '+losses:'—');
 set('morningRecapMae',mae===null?'—':fmt(mae)+' pts');
 set('morningRecapStamp',latest?'Dernier règlement · '+new Date(latest).toLocaleString('fr-CH',{timeZone:'Europe/Zurich'}):'Aucun règlement confirmé dans le rapport.');
 set('morningRecapNote',evaluated.length
  ?'Bilan calculé sur '+evaluated.length+' pronostics disposant d’une ligne de marché et d’un résultat. '+(settled.length-evaluated.length)+' match(s) réglé(s) sans pronostic évaluable sont exclus du bilan de justesse.'
  :'Aucun pronostic évaluable pour le moment. Les résultats manquants ne sont pas estimés.');
}
// Statistics Lab: a few visual answers, built from the published reports only.
const sxText=(id,value)=>{const el=document.getElementById(id);if(el)el.textContent=value};
const sxHtml=(id,value)=>{const el=document.getElementById(id);if(el)el.innerHTML=value};
const sxNum=(v,d=1)=>Number.isFinite(v)?v.toFixed(d).replace('.',','):'—';
function sxArc(value,min,max,mark,label){
 const at=v=>Math.PI*(1-Math.max(0,Math.min(1,(v-min)/(max-min))));
 const point=(v,r)=>[60+r*Math.cos(at(v)),58-r*Math.sin(at(v))].map(n=>n.toFixed(1)).join(' ');
 const arc=v=>'M '+point(min,48)+' A 48 48 0 0 1 '+point(v,48);
 return '<svg viewBox="0 0 120 70" role="img" aria-label="'+esc(label)+'"><path class="sx-track" d="'+arc(max)+'"/>'+
  (Number.isFinite(value)?'<path class="sx-fill" d="'+arc(value)+'"/>':'')+'<path class="sx-mark" d="M '+point(mark,39)+' L '+point(mark,57)+'"/></svg>';
}
function sxRing(done,target,label,info){
 const share=Math.min(1,done/target),c=2*Math.PI*24;
 return '<div tabindex="0" data-info="'+esc(label+' : '+done+' sur '+target+'. '+info)+'"><svg viewBox="0 0 60 60"><circle class="sx-track" cx="30" cy="30" r="24"/>'+(share?'<circle class="sx-fill" cx="30" cy="30" r="24" stroke-dasharray="'+(share*c).toFixed(1)+' '+c.toFixed(1)+'" transform="rotate(-90 30 30)"/>':'')+
  '<text x="30" y="34">'+done+'/'+target+'</text></svg><span>'+esc(label)+'</span></div>';
}
function sxBars(items,empty){
 const usable=items.filter(x=>Number.isFinite(x.value));
 if(!usable.length)return '<div class="sx-empty">'+esc(empty)+'</div>';
 const max=Math.max(...usable.map(x=>x.value))*1.12,best=Math.min(...usable.map(x=>x.value));
 return usable.map(x=>'<div tabindex="0" data-info="'+esc(x.info||x.label+' : '+sxNum(x.value,2)+' points')+'" class="sx-bar'+(x.value===best?' best':'')+'"><span>'+esc(x.label)+'</span><b>'+sxNum(x.value,2)+'</b><i style="width:'+(x.value/max*100).toFixed(1)+'%"></i></div>').join('');
}
let sxFilter='all',sxRows=[],sxStamp='';
function sxDetail(w,x){return x?w+' derniers matchs : erreur '+sxNum(x.mae,2)+' pts sur '+x.sample_size+' matchs, biais '+sxNum(x.mean_bias,1)+' pts.':''}
function sxMatches(source){
 let rows=source;
 if(sxFilter==='WIN'||sxFilter==='LOSS')rows=source.filter(x=>x.result===sxFilter);
 if(sxFilter==='gap')rows=[...source].sort((a,b)=>Math.abs(b.actual_total-b.projected_total)-Math.abs(a.actual_total-a.projected_total));
 if(!rows.length)return '<div class="sx-empty">'+(source.length?'Aucun match dans ce filtre.':'Les matchs apparaîtront après les premiers résultats.')+'</div>';
 const all=source.flatMap(x=>[x.projected_total,x.market_line,x.actual_total]).filter(Number.isFinite);
 const lo=Math.floor((Math.min(...all)-4)/10)*10,hi=Math.ceil((Math.max(...all)+4)/10)*10,pos=v=>((v-lo)/(hi-lo)*100).toFixed(1)+'%';
 return rows.map(x=>{const line=Number.isFinite(x.market_line);
  return '<details class="sx-match"><summary><span>'+esc((x.away||'?')+' @ '+(x.home||'?'))+'</span><div class="sx-lane"><em style="left:'+pos(Math.min(x.projected_total,x.actual_total))+';right:calc(100% - '+pos(Math.max(x.projected_total,x.actual_total))+')"></em>'+
   (line?'<i class="sx-tick" style="left:'+pos(x.market_line)+'"></i>':'')+'<i class="sx-dot model" style="left:'+pos(x.projected_total)+'"></i><i class="sx-dot actual" style="left:'+pos(x.actual_total)+'"></i></div></summary>'+
   '<p>Projection '+sxNum(x.projected_total)+' · Ligne '+sxNum(x.market_line)+' · Réel '+x.actual_total+' · Écart '+sxNum(Math.abs(x.actual_total-x.projected_total))+' pts'+(x.result?' · '+({WIN:'Gagné',LOSS:'Perdu',PUSH:'Nul'}[x.result]||''):'')+'</p></details>'}).join('')+
  '<div class="sx-axis"><span></span><div><small>'+lo+'</small><small>'+(lo+hi)/2+'</small><small>'+hi+'</small></div></div>';
}
function sxTrend(rows){
 const games=[...rows].reverse();
 if(games.length<2)return '<div class="sx-empty">La courbe apparaîtra après deux résultats.</div>';
 const errors=games.map(x=>Math.abs(x.actual_total-x.projected_total)),max=Math.max(30,...errors)*1.08;
 const px=i=>8+i*304/(games.length-1),py=v=>112-v/max*104;
 const path=errors.map((v,i)=>(i?'L':'M')+px(i).toFixed(1)+' '+py(v).toFixed(1)).join(' ');
 return '<svg class="sx-trend" viewBox="0 0 320 120" role="img" aria-label="Erreur par match"><path class="sx-base" d="M 8 112 H 312"/><path class="sx-goal" d="M 8 '+py(15).toFixed(1)+' H 312"/><path class="sx-line" d="'+path+'"/>'+
  errors.map((v,i)=>{const x=games[i],info=(x.away||'?')+' @ '+(x.home||'?')+' : erreur '+sxNum(v)+' pts (projeté '+sxNum(x.projected_total)+', réel '+x.actual_total+').';
   return '<g tabindex="0" data-info="'+esc(info)+'"><rect x="'+(px(i)-152/(games.length-1)).toFixed(1)+'" y="0" width="'+(304/(games.length-1)).toFixed(1)+'" height="120"/><circle cx="'+px(i).toFixed(1)+'" cy="'+py(v).toFixed(1)+'" r="4.5"/></g>'}).join('')+'</svg>';
}
// One handler for mouse, finger and keyboard: show the element's detail in its card.
function sxShow(target){
 const item=target?.closest?.('#tab-statistics [data-info],#tab-overview [data-info]');if(!item)return;
 const card=item.closest('article.sx-card:not(.sx-gauge)');if(!card)return;
 card.querySelectorAll('.picked').forEach(e=>e.classList.remove('picked'));item.classList.add('picked');
 const out=card.querySelector('.sx-info');if(out)out.textContent=item.getAttribute('data-info');
}
for(const type of ['pointerover','click','focusin'])document.addEventListener(type,e=>sxShow(e.target));
document.addEventListener('pointermove',e=>{if(e.target.closest?.('.sx-trend'))sxShow(document.elementFromPoint(e.clientX,e.clientY))});
document.addEventListener('click',e=>{
 const chip=e.target.closest?.('#sxFilters button');if(!chip)return;
 sxFilter=chip.dataset.filter;
 document.querySelectorAll('#sxFilters button').forEach(b=>b.classList.toggle('on',b===chip));
 sxHtml('slRecentRows',sxMatches(sxRows));
});
function sxRender(audit,walk){
 const ready=audit.readiness||{},n=audit.settled_matches??0;
 sxText('statsUpdated','MIS À JOUR '+new Date(audit.generated_at).toLocaleString('fr-CH',{timeZone:'Europe/Zurich',day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}));
 sxText('sxVerdict',ready.ready?'Critères de validation atteints':'Pas encore prouvé');
 sxText('sxVerdictNote',ready.ready?'Cela ne garantit aucun gain futur.':'Il faut plus de matchs avant de juger. Voici où tu en es.');
 sxHtml('sxRings',sxRing(ready.forecast_matches??n,20,'Résultats','Matchs terminés comparés à une projection faite avant le match.')+sxRing(ready.probability_observations??0,20,'Probabilités','Matchs dont la probabilité Over peut être vérifiée.')+sxRing(ready.clv_observations??0,20,'CLV (prix)','Matchs où le prix a été suivi jusqu’au coup d’envoi.'));
 sxHtml('sxMaeGauge',sxArc(audit.model_mae,0,30,15,'Erreur moyenne en points'));
 sxText('slMae',sxNum(audit.model_mae));
 const won=audit.market_wins??0,decided=won+(audit.market_losses??0);
 sxHtml('sxHitGauge',sxArc(audit.market_win_rate,0,100,50,'Part des pronostics gagnés'));
 sxText('slMarketHitRate',audit.market_win_rate==null?'—':sxNum(audit.market_win_rate,0)+' %');
 sxText('slHitCount',decided?won+' sur '+decided+(decided<30?' · trop peu pour conclure':''):'aucun pronostic réglé');
 sxRows=(audit.recent_ledger||[]).filter(x=>Number.isFinite(x.projected_total)&&Number.isFinite(x.actual_total));
 sxHtml('slRecentRows',sxMatches(sxRows));sxHtml('sxTrend',sxTrend(sxRows));
 const duel=audit.model_comparison||{};
 sxHtml('sxDuel',sxBars([{label:'Ta projection',value:duel.production_mae},{label:'Modèle parallèle',value:duel.challenger_mae},{label:'Ligne du marché',value:duel.market_line_mae}],'En attente des premiers matchs comparables.')+'<p class="sx-sub">'+(duel.sample_size??0)+' match(s) comparé(s) · premier avis vers 20 à 30.</p>');
 const cohort=walk?.common_cohort?.comparisons||{};
 sxHtml('slWalkChart',sxBars([5,10,15].map(w=>({label:w+' derniers matchs',value:cohort['last_'+w+'_blend']?.mae,info:sxDetail(w,cohort['last_'+w+'_blend'])})),'Historique indisponible.'));
 sxText('slWalkNote',walk?(walk.common_cohort?.sample_size??0)+' matchs passés · erreur en points selon la forme prise en compte.':'—');
}
async function refreshStatistics(){
 const load=path=>fetchJSON(DATA_BASE+path+'?t='+Date.now(),8000).catch(()=>null);
 // The market feed is already loaded by refresh(); raw ledgers are never downloaded by the browser.
 const [audit,walk]=await Promise.all([load('data/backtest_report.json'),load('data/walk_forward_report.json')]);
 if(audit){feed.backtest=audit;renderMorningRecap(audit);const stamp=audit.generated_at+'|'+walk?.generated_at;if(stamp!==sxStamp){sxStamp=stamp;sxRender(audit,walk)}}
 else sxText('statsUpdated','RAPPORT INDISPONIBLE');
 const items=[['Scores et marchés',feed.generated_at,180],['Résultats et calibration',audit?.generated_at,1440],['Test historique',walk?.generated_at,2880]]
  .map(([name,stamp,max])=>({name,age:sourceAge(stamp),state:sourceState(!!stamp,sourceAge(stamp),max)}));
 const fresh=items.every(x=>x.state==='À JOUR');
 sxHtml('slSourceHealthRows',items.map(x=>'<div class="source-status"><span>'+esc(x.name)+'</span><b>'+esc(x.state)+(x.age===null?'':' · '+Math.round(x.age)+' min')+'</b></div>').join(''));
 sxText('statsLoadState',fresh?'● À jour':'▲ À contrôler');sxText('engineStatsLoadState',fresh?'DONNÉES À JOUR':'FRAÎCHEUR À CONTRÔLER');
 sxText('sourceHealthUpdated','Contrôlé à '+new Date().toLocaleTimeString('fr-CH',{timeZone:'Europe/Zurich'}));
}
async function refresh(){
 if(refreshBusy)return;refreshBusy=true;let eOK=false,pOK=false;
 try{
  const snapshot=await fetchJSON(DATA_BASE+'data/market_feed.json?t='+Date.now(),10000);
  if(Array.isArray(snapshot.games)){
   feed=snapshot;
   games=snapshot.games.map(g=>({...g}));
   pOK=snapshot.sources?.polymarket?.status==='connected';
  }
 }catch(err){console.warn('Verified market snapshot unavailable',err)}
 // ESPN may refresh scores/status, but the generated snapshot remains the sole
 // authority for model outputs and Polymarket matching.
 try{
  const board=await fetchJSON('/api/scoreboard?dates='+nbaEasternDateParam(),8000)
   .catch(()=>fetchJSON('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates='+nbaEasternDateParam(),8000));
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
      marketMatched:prior.marketMatched===true,marketMatchStatus:prior.marketMatchStatus??'unverified',marketDate:prior.marketDate??null,marketUpdatedAt:prior.marketUpdatedAt??null,priceSource:prior.priceSource??null,priceSourceTimestampUtc:prior.priceSourceTimestampUtc??null,model:prior.model??{available:false,reason:'Projection absente du snapshot.'}});
    }else{
     byId.set(id,{...update,marketLine:null,overProbability:null,marketName:null,
      marketUrl:null,volume:null,market_id:null,marketMatched:false,marketMatchStatus:'unmatched',marketDate:null,marketUpdatedAt:null,priceSource:null,priceSourceTimestampUtc:null,
      model:{available:false,reason:'Match absent du dernier snapshot quantitatif.'}});
    }
   }
   games=[...byId.values()].sort((a,b)=>new Date(a.date)-new Date(b.date));
   eOK=true;
  }
 }catch(err){console.warn('Live scoreboard refresh failed; verified snapshot retained',err)}
 await refreshStatistics();
 trust=await fetchJSON(DATA_BASE+'data/model_trust.json?t='+Date.now(),8000).catch(()=>trust);
 teamCache=await fetchJSON(DATA_BASE+'data/team_ratings_cache.json?t='+Date.now(),8000).catch(()=>teamCache);
 luna=await fetchJSON(DATA_BASE+'data/luna_index.json?t='+Date.now(),8000).catch(()=>luna);
 settlePositions();render();
 const dot=$('#connectionDot'),label=$('#connectionLabel');
 dot.className=eOK&&pOK?'live':eOK?'':'down';
 const feedAgeMinutes=sourceAge(feed.generated_at);const marketFresh=pOK&&feedAgeMinutes!==null&&feedAgeMinutes<=180;
 label.textContent=eOK?(marketFresh?'ESPN LIVE + MARCHÉ À JOUR':pOK?'ESPN LIVE · MARCHÉ PÉRIMÉ':'ESPN LIVE · MARCHÉ INDISPONIBLE'):(marketFresh?'SNAPSHOT MARCHÉ · ESPN INDISPONIBLE':'SOURCES PARTIELLES / HORS LIGNE');
 $('#lastUpdate').textContent='LAST SYNC '+new Date().toLocaleTimeString('fr-CH',{timeZone:'Europe/Zurich'});
 $('#espnStatus').textContent=eOK?'Connected / fallback':'Unavailable';
 $('#polyStatus').textContent=marketFresh?'Snapshot récent ('+Math.round(feedAgeMinutes)+' min)':pOK?'Snapshot périmé ('+(feedAgeMinutes===null?'horodatage absent':Math.round(feedAgeMinutes)+' min')+')':'Indisponible';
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
   over_probability_normal_pct:line===null?null:window.NTLBridgeCore.mixtureOverProbability(Number(g.model.predictive_mean??g.model.projected_total)+(o.injury_impact_pts||0),line,sigma,pOt)*100,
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
 const payload={schema:'ntl.live-bridge.export.v1',exported_at_utc:new Date().toISOString(),timezone:'Europe/Zurich',data_status:'OBSERVED_FEED_PLUS_UNVERIFIED_EXTERNAL_OVERRIDES',games:games.map(g=>{const x=effectiveGame(g);return{game_id:x.id,away:x.awayName,home:x.homeName,start_utc:x.date,state:status(x),score:{away:x.awayScore,home:x.homeScore},market:{line:x.marketLine,over_price:x.overProbability===null?null:x.overProbability/100,matched:x.marketMatched===true,match_status:x.marketMatchStatus??'unverified',market_date:x.marketDate??null,market_id:x.market_id??null,source_updated_at:x.marketUpdatedAt??null,price_source:x.priceSource??null,price_source_timestamp_utc:x.priceSourceTimestampUtc??null},model:{projected_total:x.model?.projected_total??null,over_probability_pct:x.model?.over_probability_normal_pct??null,edge_points:x.model?.edge_points??null,status:x.model?.probability_status??'unavailable'},external_override:x.bridgeOverride??null}}),open_positions:positions.filter(p=>p.result==='open').map(p=>({game_id:p.id,selection:p.selection,stake:p.stake??null,entry_price:p.entryPrice??null}))};
 const text=JSON.stringify(payload,null,2);
 try{if(navigator.clipboard?.writeText){await navigator.clipboard.writeText(text)}else{const ta=document.createElement('textarea');ta.value=text;document.body.appendChild(ta);ta.select();document.execCommand('copy');ta.remove()}toast('État copié pour Live Cockpit AI.')}catch{download('nba-totals-live-bridge.json',text,'application/json');toast('Clipboard indisponible : export JSON téléchargé.')}
}
const applyBridgeBtn=$('#bridgeApply');if(applyBridgeBtn)applyBridgeBtn.addEventListener('click',applyBridge);
const clearBridgeBtn=$('#bridgeClear');if(clearBridgeBtn)clearBridgeBtn.addEventListener('click',()=>{if(!confirm('Effacer tous les contextes externes locaux ?'))return;bridgeOverrides={};localStorage.removeItem(BRIDGE_KEY);renderBridgeOverrides();render();$('#bridgeStatus').textContent='Overrides effacés.'});
const copyStateBtn=$('#copyLiveState');if(copyStateBtn)copyStateBtn.addEventListener('click',copyLiveState);
function pickSignal(g){
 if(status(g)!=='upcoming')return {side:'WAIT',label:'PAS DE PARI',prob:null,marketProb:null,edge:null,price:null,reason:'Match commencé : la lecture d’avant-match ne s’applique plus.'};
 const m=g.model||{}, modelOver=m.over_probability_normal_pct==null?NaN:Number(m.over_probability_normal_pct), marketOver=g.overProbability==null?NaN:Number(g.overProbability);
 if(!m.available||!Number.isFinite(modelOver)||!Number.isFinite(marketOver)||g.marketLine===null||g.marketLine===undefined||g.marketMatched!==true)
  return {side:'WAIT',label:'PAS DE PARI',prob:null,marketProb:null,edge:null,price:null,reason:!g.marketMatched?'Marché total non reconnu':!m.available?'Projection indisponible':'Probabilité ou prix manquant'};
 const overEdge=trustWeight()*(modelOver-marketOver),underEdge=-overEdge;
 const side=overEdge>=5?'OVER':underEdge>=5?'UNDER':'WAIT';
 const leanSide=modelOver>=marketOver?'OVER':'UNDER';
 const adjusted=marketOver+overEdge,prob=leanSide==='OVER'?adjusted:100-adjusted;
 const marketProb=leanSide==='OVER'?marketOver:100-marketOver;
 const edge=Math.abs(overEdge);
 const price=marketProb/100,payout=price>0?10/price:null,profit=payout===null?null:payout-10;
 const strength=edge>=8?'SIGNAL FORT':edge>=5?'VALEUR À ÉTUDIER':'PAS DE VALEUR SUFFISANTE';
 return {side,leanSide,adjusted,raw:modelOver,label:side==='OVER'?'JOUER OVER':side==='UNDER'?'JOUER UNDER':'PAS DE PARI',prob,marketProb,edge,price,payout,profit,strength,reason:side==='WAIT'?'Tendance '+leanSide+' : le prix du marché absorbe presque tout l’avantage estimé.':'Avantage estimé de '+edge.toFixed(1)+' points face au prix indicatif du marché.'};
}
// Programme & marchés: same visual language as the Statistics Lab.
let ovMode='time',trust=null,teamCache=null,luna=null;
// Share of Neptune's disagreement with the market that past games have borne out (0 until proven).
const trustWeight=()=>Math.max(0,Math.min(1,Number(trust?.trust)||0));
const ovSigned=v=>Number.isFinite(v)?(v>0?'+':'')+sxNum(v):'—';
// Since VENUS 2.0 the projection already includes LUNA: the switch then shows it without her.
// With VENUS 1.2 (fallback) the switch adds her. The stored projection is never changed.
const lunaOn=new Set();
const lunaFor=g=>status(g)==='upcoming'&&g.model?.available?luna?.games?.[g.id]||null:null;
const round1=v=>Math.round(v*10)/10;
const ovProjected=g=>!g.model?.available?null:lunaOn.has(g.id)&&lunaFor(g)?round1(round1(Number(g.model.projected_total))+(lunaFor(g).included?-1:1)*lunaFor(g).effect):Number(g.model.projected_total);
const ovGap=g=>g.model?.available&&g.marketLine!=null?ovProjected(g)-Number(g.marketLine):null;
const ovTime=g=>new Date(g.date).toLocaleTimeString('fr-CH',{timeZone:'Europe/Zurich',hour:'2-digit',minute:'2-digit'});
function setHtml(el,html){
 if(!el||el.dataset.html===html)return;
 const open=[...el.querySelectorAll('details[open][data-key]')].map(d=>d.dataset.key);
 el.innerHTML=html;el.dataset.html=html;
 open.forEach(k=>{const d=el.querySelector('details[data-key="'+k+'"]');if(d)d.open=true});
}
// Totals of each team's latest finished games. Read from the ratings cache: the
// market feed only carries the current slate after an intraday refresh.
function ovForm(code){
 return (teamCache?.teams?.[code]?.recent_games||[]).filter(x=>Number.isFinite(x.points)&&Number.isFinite(x.opp_points)).slice(0,5).reverse()
  .map(x=>({total:x.points+x.opp_points,where:x.home?'à domicile':'à l’extérieur',date:new Date(x.date).toLocaleDateString('fr-CH',{timeZone:'America/New_York',day:'2-digit',month:'2-digit'})}));
}
// Calendar days since a team's previous game, on NBA (US Eastern) dates.
function ovRest(code,date){
 const day=d=>Date.parse(new Date(d).toLocaleDateString('en-CA',{timeZone:'America/New_York'}));
 const last=(teamCache?.teams?.[code]?.recent_games||[]).find(x=>Date.parse(x.date)<Date.parse(date));
 return last?Math.round((day(date)-day(last.date))/864e5):null;
}
function ovTrend(code,line){
 const last=ovForm(code);
 if(!last.length)return '<div class="ov-form"><b>'+esc(code)+'</b><small>Pas de match récent.</small></div>';
 const average=last.reduce((s,x)=>s+x.total,0)/last.length,ref=line==null?average:Number(line);
 const over=last.filter(x=>x.total>ref).length;
 return '<div class="ov-form"><b>'+esc(code)+'</b><div class="ov-cols">'+last.map(x=>'<i tabindex="0" class="'+(x.total>ref?'up':'down')+'" style="height:'+Math.max(18,Math.min(100,50+(x.total-ref)*1.6)).toFixed(0)+'%" data-info="'+esc(code+' '+x.where+' ('+x.date+') : '+x.total+' points au total.')+'"></i>').join('')+
  '</div><small>Moy. '+sxNum(average)+(line==null?'':' · '+over+'/'+last.length+' au-dessus')+'</small></div>';
}
function ovScale(line,projected){
 const span=Math.max(8,Math.abs(projected-line)*1.35),x=v=>(50+(v-line)/span*46).toFixed(1);
 return '<div class="ov-scale" tabindex="0" data-info="'+esc('Ligne du marché '+sxNum(line)+' points, projection Neptune '+sxNum(projected)+' points : écart de '+ovSigned(projected-line)+'.')+'"><i class="ov-axis"></i><i class="ov-join '+(projected>line?'over':'under')+'" style="left:'+Math.min(50,x(projected))+'%;width:'+Math.abs(x(projected)-50).toFixed(1)+'%"></i><i class="ov-line"></i><i class="ov-dot '+(projected>line?'over':'under')+'" style="left:'+x(projected)+'%"></i></div>';
}
function ovProbability(model,market){
 const raw=Number(model),priced=Number.isFinite(market),over=priced?market+trustWeight()*(raw-market):raw;
 return '<div class="ov-prob" tabindex="0" data-info="'+esc(priced?'Probabilité corrigée : '+sxNum(over)+' % Over. Prix du marché : '+sxNum(market)+' % (trait noir). Avis brut de Neptune, non prouvé : '+sxNum(raw)+' %.':'Avis brut de Neptune, non prouvé : '+sxNum(raw)+' % Over. Prix du marché indisponible.')+'"><div><span>Under '+(100-Math.round(over))+' %</span><span>Over '+Math.round(over)+' %</span></div><div class="ov-split"><i class="under" style="width:'+(100-over).toFixed(1)+'%"></i><i class="over"></i>'+(priced?'<u style="left:'+(100-market).toFixed(1)+'%"></u>':'')+'</div></div>';
}
// LUNA: announced absences of recent regulars, shown as an optional filter on top of Neptune.
const LUNA_WORDS={'Aucune':'Aucun joueur majeur absent','Faible':'Peu d’absents','Modérée':'Plusieurs absents','Forte':'Beaucoup d’absents'};
function lunaTone(level){return {'Forte':'high','Modérée':'mid'}[level]||'low'}
const lunaNeutral=x=>Math.abs(x.effect)<.5;
function lunaStrip(g){
 const x=lunaFor(g);if(!x)return '';
 const on=lunaOn.has(g.id),inside=x.included,total=round1(Number(g.model.projected_total)),alone=inside?round1(total-x.effect):total,both=round1(alone+x.effect),sign=x.effect<0?'−':'+';
 const who=x.points?'Les absents marquent d’habitude '+sxNum(x.points,0)+' pts par match':'Les habituels marqueurs sont disponibles';
 const effect=(lunaNeutral(x)?'presque rien':ovSigned(x.effect)+' pts')+(x.proven||inside?(inside&&!lunaNeutral(x)?' (± '+sxNum(x.margin)+')':''):' (pas encore prouvé'+(lunaNeutral(x)?'':', marge ±'+sxNum(x.margin))+')');
 const why=inside&&(Math.abs(x.attack)>=.3||Math.abs(x.protection)>=.3)?'<span>Marqueurs : <strong>'+ovSigned(x.attack)+'</strong> · Protection du cercle : <strong>'+ovSigned(x.protection)+'</strong></span>':'';
 const label=inside?(on?'↩ Remettre LUNA':'Voir sans LUNA'):on?'✓ LUNA ajouté · revenir à Neptune seul':'＋ Ajouter LUNA à Neptune';
 return '<div class="lu-strip '+lunaTone(x.level)+'"><b>'+esc(LUNA_WORDS[x.level]||x.level)+'</b><span>'+esc(who)+'</span><span>Effet sur le total du match : <strong>'+esc(effect)+'</strong></span>'+why+
  (inside||on?'<p class="lu-sum">Sans LUNA '+sxNum(alone)+' '+sign+' LUNA '+sxNum(Math.abs(x.effect))+' = <strong>'+sxNum(both)+'</strong></p>':'')+
  '<button type="button" data-luna="'+esc(g.id)+'" aria-pressed="'+on+'">'+label+'</button></div>';
}
function lunaPlayers(g){
 const x=lunaFor(g);if(!x)return '';
 const names=(list,note)=>list.map(p=>'<li>'+esc(p.name)+'<span>'+note+' · d’habitude '+sxNum(p.points)+' pts en '+p.minutes+' min</span></li>').join('');
 const moves=Object.values(x.people||{}).flat().filter(p=>Math.abs(p.effect)>=.3).sort((a,b)=>Math.abs(b.effect)-Math.abs(a.effect)).slice(0,5);
 return (moves.length?'<p class="sx-sub">Qui déplace le total ? Un absent compte d’un côté, un joueur de retour compte de l’autre.</p><div class="lu-teams"><div><ul>'+moves.map(p=>'<li>'+esc(p.name)+'<span>'+ovSigned(p.effect)+' pt</span></li>').join('')+'</ul></div></div>':'')+'<p class="sx-sub">Qui manque ?</p><div class="lu-teams">'+x.teams.map(t=>'<div><b>'+esc(t.code)+'</b><ul>'+(names(t.out,'Absent')+names(t.uncertain,'Incertain')||'<li>Aucun joueur majeur annoncé absent</li>')+'</ul>'+(t.other_listed?'<small>+ '+t.other_listed+' autre'+(t.other_listed>1?'s':'')+' sur la liste, sans effet compté (peu utilisés ou absents depuis longtemps)</small>':'')+'</div>').join('')+'</div>';
}
let todayIds=[];
function renderLuna(list){
 todayIds=list.filter(lunaFor).map(g=>g.id);
 const card=$('#luCard');if(!card)return;
 const rows=list.filter(lunaFor).map(g=>[g,lunaFor(g)]).sort((a,b)=>b[1].points-a[1].points);
 card.hidden=!rows.length;if(!rows.length)return;
 const top=Math.max(40,...rows.map(r=>r[1].points)),all=rows.every(([g])=>lunaOn.has(g.id));
 setHtml($('#luList'),'<div class="lu-head"><span>Match</span><span>Points habituels des absents</span><span>Effet total</span></div>'+rows.map(([g,x])=>'<button class="lu-row" data-goto-game="'+esc(g.id)+'"><span>'+esc(g.awayCode+' @ '+g.homeCode)+'</span><span class="lu-bar"><i class="'+lunaTone(x.level)+'" style="width:'+(x.points/top*100).toFixed(0)+'%"></i></span><em>'+sxNum(x.points,0)+' pts</em><b>'+(lunaNeutral(x)?'≈ 0':esc(ovSigned(x.effect)))+'</b></button>').join('')+
  '<button type="button" class="lu-all" data-luna-all aria-pressed="'+all+'">'+(rows.every(r=>r[1].included)?(all?'↩ Remettre LUNA partout':'Voir tous les matchs sans LUNA'):all?'✓ LUNA ajouté partout · revenir à Neptune seul':'＋ Ajouter LUNA à tous les matchs')+'</button>');
 sxText('luNote',rows.some(r=>r[1].included)?'LUNA est comprise dans le total de Neptune. Un marqueur absent fait baisser le total, un joueur qui protège le cercle le fait monter quand il manque. Gain vérifié sur '+luna.study.games+' matchs rejoués.':'Quand des joueurs qui marquent beaucoup sont absents, le total du match a un peu tendance à baisser, et inversement. Mesuré sur '+luna.study.games+' matchs'+(rows.some(r=>r[1].proven)?'.':', pas encore prouvé.'));
}
// Under half a point from the line, Neptune and the market agree: no side is announced.
const ovSide=gap=>gap==null?null:Math.abs(round1(gap))<.5?'NEUTRE':gap>0?'OVER':'UNDER';
function marketCard(g){
 g=effectiveGame(g);
 const state=status(g),tracked=positions.some(x=>x.id===g.id),sig=pickSignal(g),model=g.model||{};
 const validated=feed.backtest?.readiness?.ready===true,gap=ovGap(g),projected=ovProjected(g),withLuna=lunaOn.has(g.id)&&!!lunaFor(g),lens=withLuna&&lunaFor(g).included?'Sans LUNA':'Avec LUNA';
 const lean=sig.leanSide,tilt=ovSide(gap),side=!lean?null:sig.side!=='WAIT'?sig.side:tilt||lean,neutral=side==='NEUTRE';
 const badge=withLuna&&gap!=null?lens+' : '+tilt:state!=='upcoming'?(state==='live'?'EN DIRECT':'TERMINÉ'):!side?'PAS DE LECTURE':neutral?'Neutre':!validated?'Tendance '+side:sig.side==='WAIT'?'Surveiller '+side:'Jouer '+side;
 const hasProbability=model.available&&model.over_probability_normal_pct!=null&&g.marketLine!=null;
 return '<article class="sx-card ov-game" data-game="'+esc(g.id)+'">'+
  '<header><div><h4>'+esc(g.awayCode)+' <span>@</span> '+esc(g.homeCode)+'</h4><small>'+esc(g.awayName+' contre '+g.homeName)+'</small></div><div class="ov-when"><b>'+esc(ovTime(g))+'</b><span class="ov-badge '+(withLuna&&gap!=null?tilt.toLowerCase():side&&state==='upcoming'?side.toLowerCase():'')+'">'+esc(badge)+'</span></div></header>'+
  '<div class="ov-figures"><div><span>'+(withLuna?(lens==='Sans LUNA'?'Neptune sans LUNA':'Neptune + LUNA'):'Neptune')+'</span><b>'+sxNum(projected)+'</b></div><div class="ov-diff '+(gap==null?'':tilt.toLowerCase())+'"><span>Écart</span><b>'+ovSigned(gap)+'</b></div><div><span>Marché</span><b>'+(g.marketLine==null?'—':sxNum(Number(g.marketLine)))+'</b></div></div>'+
  (gap==null?'':ovScale(Number(g.marketLine),projected))+
  lunaStrip(g)+
  (withLuna?'<p class="sx-sub lu-only">La probabilité et le conseil ci-dessous restent ceux de Neptune, tel qu’enregistré.</p>':'')+
  (hasProbability?ovProbability(model.over_probability_normal_pct,g.overProbability==null?NaN:Number(g.overProbability)):'<div class="sx-empty">'+esc(sig.reason||'Données insuffisantes.')+'</div>')+
  '<p class="sx-info" aria-live="polite">'+esc(sig.edge==null?sig.reason||'Données insuffisantes.':sig.edge>=5?'Avantage vérifié : '+sxNum(sig.edge)+' pp côté '+side+'.'+(validated?' À étudier.':' Modèle pas encore validé.'):neutral?'Pas de pari justifié. Neptune et le marché attendent presque le même total : moins d’un demi-point d’écart.':'Pas de pari justifié. Neptune penche '+side+' ('+sxNum(side==='OVER'?sig.raw:100-sig.raw,0)+' % selon lui), mais ses écarts n’ont pas encore fait mieux que le marché.')+'</p>'+
  '<details data-key="'+esc(g.id)+'"><summary>Tendances et détails</summary>'+
   '<p class="sx-sub">Total des points lors des 5 derniers matchs de chaque équipe, comparé à la ligne du jour.</p><div class="ov-forms">'+ovTrend(g.awayCode,g.marketLine)+ovTrend(g.homeCode,g.marketLine)+'</div>'+
   (model.available?'<div class="ov-facts"><div><span>Rythme attendu</span><b>'+sxNum(Number(model.expected_pace))+'</b></div><div><span>Prolongation</span><b>'+(model.p_ot!=null?sxNum(model.p_ot*100,0):'6')+' %</b></div><div><span>Repos (ext. / dom.)</span><b>'+esc((model.away_rest_days??ovRest(g.awayCode,g.date)??'—')+' j / '+(model.home_rest_days??ovRest(g.homeCode,g.date)??'—')+' j')+'</b></div><div><span>Prix '+esc(lean||'Over')+'</span><b>'+(sig.marketProb==null?'—':sxNum(sig.marketProb)+' %')+'</b></div></div>':'<p class="sx-sub">Projection indisponible : '+esc(model.reason||'données insuffisantes')+'</p>')+
   lunaPlayers(g)+
   (g.bridgeOverride?'<span class="bridge-tag">CONTEXTE EXTERNE NON VÉRIFIÉ</span>':'')+
  '</details>'+
  '<div class="market-actions"><button class="track-btn '+(tracked?'on':'')+'" data-track="'+esc(g.id)+'">'+(tracked?'✓ Suivi actif':'＋ Ajouter au suivi')+'</button>'+(g.marketUrl?'<a class="market-link" href="'+esc(g.marketUrl)+'" target="_blank" rel="noopener">Voir le marché ↗</a>':'<span class="market-link">Marché indisponible</span>')+'</div></article>';
}
function renderOverview(today){
 const list=today.map(effectiveGame),withGap=list.filter(g=>status(g)==='upcoming'&&ovGap(g)!=null);
 const count=side=>withGap.filter(g=>ovSide(ovGap(g))===side).length,edges=withGap.filter(g=>(pickSignal(g).edge??0)>=5).length;
 sxText('todayGameCount',today.length?today.length+(today.length>1?' matchs ce soir':' match ce soir'):'Aucun match ce soir');
 const top=[...withGap].sort((a,b)=>Math.abs(ovGap(b))-Math.abs(ovGap(a)))[0];
 sxText('ovHeadline',top?'Plus gros écart : '+top.awayCode+' @ '+top.homeCode+', '+ovSigned(ovGap(top))+' pts.'+(edges?'':' Aucun pari justifié par les résultats passés.'):'Aucun écart à comparer pour le moment.');
 setHtml($('#ovKpis'),[[count('OVER'),'penchent Over'],[count('UNDER'),'penchent Under'],[count('NEUTRE'),'neutres'],[edges,'paris justifiés']].map(x=>'<div><b>'+x[0]+'</b><span>'+x[1]+'</span></div>').join(''));
 const scale=Math.max(6,...withGap.map(g=>Math.abs(ovGap(g))));
 setHtml($('#ovGapMap'),withGap.length?[...withGap].sort((a,b)=>ovGap(b)-ovGap(a)).map(g=>{const d=ovGap(g),w=(Math.abs(d)/scale*34).toFixed(1);
  return '<button class="ov-row" data-goto-game="'+esc(g.id)+'"><span>'+esc(g.awayCode+' @ '+g.homeCode)+'</span><span class="ov-track"><i class="'+ovSide(d).toLowerCase()+'" style="width:'+w+'%"></i><em style="'+(d>0?'left:'+(51+Number(w)):'right:'+(51+Number(w)))+'%">'+ovSigned(d)+'</em></span></button>'}).join(''):'<div class="sx-empty">Les écarts apparaîtront avec les prochaines lignes.</div>');
 renderLuna(list);
 let shown=list;
 if(ovMode==='gap')shown=[...list].sort((a,b)=>Math.abs(ovGap(b)??0)-Math.abs(ovGap(a)??0));
 if(ovMode==='over'||ovMode==='under')shown=list.filter(g=>ovSide(ovGap(g))===ovMode.toUpperCase());
 setHtml($('#topMarkets'),shown.length?shown.map(marketCard).join(''):'<div class="sx-empty">'+(today.length?'Aucun match dans ce filtre.':'La liste se remplira à la prochaine actualisation.')+'</div>');
}
// Past record of Neptune's disagreements with the pregame market line.
function renderTrust(){
 const box=$('#ovTrust');if(!box)return;
 const usable=(trust?.buckets||[]).filter(b=>b.games);
 $('#ovTrustCard').hidden=!usable.length;
 if(!usable.length)return;
 sxText('ovTrustNote','Quand Neptune s’écarte de la ligne, à quelle fréquence a-t-il eu raison ? '+trust.games+' matchs passés. Le trait marque 50 %, le hasard.');
 setHtml(box,usable.map(b=>{const share=b.won/b.games*100;
  return '<div class="ov-hit" tabindex="0" data-info="'+esc('Écart de '+b.label+' : '+b.won+' fois juste sur '+b.games+' matchs.')+'"><span>'+esc(b.label)+'</span><span class="ov-meter"><i style="width:'+share.toFixed(1)+'%"></i><u></u></span><b>'+Math.round(share)+' %</b></div>'}).join(''));
 sxText('ovTrustError','Erreur moyenne : marché '+sxNum(trust.line_mae,1)+' pts, Neptune '+sxNum(trust.model_mae,1)+' pts.');
}
document.addEventListener('click',e=>{
 const chip=e.target.closest?.('#ovFilters button');
 if(chip){ovMode=chip.dataset.ov;$$('#ovFilters button').forEach(b=>b.classList.toggle('on',b===chip));render();return}
 const row=e.target.closest?.('[data-goto-game]');
 if(row){
  const card=()=>document.querySelector('#topMarkets [data-game="'+row.dataset.gotoGame+'"]');
  if(!card())$('#ovFilters button').click();
  card()?.scrollIntoView({behavior:'smooth',block:'start'});return;
 }
 const one=e.target.closest?.('[data-luna]');
 if(one){const id=one.dataset.luna;if(!lunaOn.delete(id))lunaOn.add(id);render();return}
 if(e.target.closest?.('[data-luna-all]')){
  const ids=todayIds.filter(id=>luna?.games?.[id]),all=ids.every(id=>lunaOn.has(id));
  ids.forEach(id=>all?lunaOn.delete(id):lunaOn.add(id));render();return;
 }
 const track=e.target.closest?.('[data-track]');
 if(track){const g=games.find(x=>x.id===track.dataset.track);if(g)prefillKelly(g);toggleTrack(track.dataset.track)}
});

function liveCard(g){
 const l=liveCalc(g),diff=l&&l.projected!==null&&g.marketLine!==null?l.projected-g.marketLine:null;
 const pct=diff===null||!Number(g.marketLine)?null:diff/Number(g.marketLine)*100;
 const alert=diff===null?'Ligne de marché indisponible':Math.abs(diff)>8?(diff>0?'Rythme au-dessus de la ligne':'Rythme sous la ligne'):'Rythme proche de la ligne';
 const total=Number(g.awayScore||0)+Number(g.homeScore||0),paceText=l?.projected?fmt(l.projected):'—';
 const diffText=diff===null?'—':(diff>0?'+':'')+fmt(diff)+' pts';
 const pctText=pct===null?'—':(pct>0?'+':'')+pct.toFixed(1)+'%';
 const paceClass=diff===null?'neutral':Math.abs(diff)>8?(diff>0?'hot':'cool'):'steady';
 const pctWidth=pct===null?0:Math.min(100,Math.abs(pct)*10);
 return `<article class="live-card live-card-enhanced">
  <div class="live-head"><span class="live-match-title">${esc(g.awayName)} <i>@</i> ${esc(g.homeName)}</span><span class="live-badge">● LIVE</span></div>
  <div class="live-scoreline"><div class="live-side"><small>${esc(g.awayCode)}</small><strong>${g.awayScore}</strong></div><div class="live-center"><strong>${g.awayScore} – ${g.homeScore}</strong><span>TOTAL ACTUEL <b>${total}</b></span></div><div class="live-side right"><small>${esc(g.homeCode)}</small><strong>${g.homeScore}</strong></div></div>
  <div class="live-context-row"><span>Q${g.period||'—'} · ${esc(g.displayClock||'—')}</span><span>PROJECTION DE RYTHME <b>${paceText}</b></span></div>
  <div class="live-line-readout ${paceClass}"><div><small>RYTHME VS LIGNE DU MARCHÉ</small><strong>${pctText}</strong></div><span>${esc(alert)}</span></div>
  <div class="live-percent-track"><i class="${paceClass}" style="width:${pctWidth}%"></i></div>
  <div class="live-compare"><div><small>LIGNE DU MARCHÉ</small><strong>${g.marketLine??'—'}</strong></div><div><small>RYTHME PROJETÉ</small><strong>${paceText}</strong></div><div class="live-delta ${paceClass}"><small>ÉCART À LA LIGNE</small><strong>${diffText}</strong></div></div>
 </article>`;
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
 sxText('sessionDate',new Date().toLocaleDateString('fr-CH',{timeZone:'Europe/Zurich',weekday:'long',day:'numeric',month:'long'}).toUpperCase());
 renderOverview(todayGames);renderTrust();
 $('#ovLiveBlock').hidden=!live.length;
 $('#overviewLive').innerHTML=live.map(liveCard).join('');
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
 put('#ledgerClv',bt.clv_mean==null?'—':fmt(bt.clv_mean*100)+' pp');put('#ledgerBrier',bt.brier_score==null?'—':fmt(bt.brier_score));
 put('#ledgerRoi',bt.flat_roi_pct==null?'—':fmt(bt.flat_roi_pct)+'%');put('#ledgerQuarterRoi',bt.quarter_kelly_roi_pct==null?'—':fmt(bt.quarter_kelly_roi_pct)+'%');put('#ledgerSigma',bt.sigma_shrunk==null?'18.5':fmt(bt.sigma_shrunk));
 put('#ledgerNote',bt.note||'Les captures sont archivées dans GitHub.');
 const rows=bt.recent_ledger||[],body=$('#ledgerRows');
 if(body)body.innerHTML=rows.length?rows.map(x=>`<tr><td>${esc(x.away||'—')} @ ${esc(x.home||'—')}</td><td>${fmt(x.projected_total)}</td><td>${fmt(x.market_line)}</td><td>${fmt(x.actual_total)}</td><td>${fmt(x.absolute_error)}</td><td>${x.clv_price==null?'—':fmt(x.clv_price*100)+' pp'}</td><td>${esc(x.result||'—')}</td></tr>`).join(''):'<tr><td colspan="7">Aucun match réglé dans le ledger.</td></tr>';
}

function renderBoard(){
 let list=games.filter(g=>status(g)==='upcoming'),q=$('#search').value.toLowerCase(),f=$('#marketFilter').value,sort=$('#marketSort').value;
 if(q)list=list.filter(g=>(g.homeName+' '+g.awayName+' '+g.homeCode+' '+g.awayCode).toLowerCase().includes(q));
 if(f==='market')list=list.filter(g=>g.marketMatched);
 list.sort((a,b)=>sort==='edge'?Math.abs(Number(b.model?.edge_points)||0)-Math.abs(Number(a.model?.edge_points)||0):sort==='volume'?(b.volume||0)-(a.volume||0):new Date(a.date)-new Date(b.date));
 $('#boardCount').textContent=list.length+' matchs';$('#marketBoard').innerHTML=list.length?list.map(marketCard).join(''):'<div class="empty">Aucun match pour ces filtres.</div>';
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
['#search','#marketFilter','#marketSort'].forEach(s=>$(s).addEventListener(s==='#search'?'input':'change',renderBoard));
const syncBtn=$('#syncNow');if(syncBtn)syncBtn.addEventListener('click',async()=>{syncBtn.disabled=true;syncBtn.textContent='Synchronisation…';try{await refresh();toast('Synchronisation terminée.')}finally{syncBtn.disabled=false;syncBtn.textContent='Synchroniser maintenant'}});
window.addEventListener('online',refresh);document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh()});
window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();deferredInstall=e;$('#installBtn').classList.remove('hidden')});
$('#installBtn').onclick=async()=>{if(!deferredInstall){toast('Sur iPhone : Partager → Sur l’écran d’accueil.');return}deferredInstall.prompt();await deferredInstall.userChoice;deferredInstall=null;$('#installBtn').classList.add('hidden')};
if('serviceWorker'in navigator&&location.protocol.startsWith('http'))navigator.serviceWorker.register('sw.js').catch(console.warn);
try{const b=JSON.parse(localStorage.getItem(BANK_KEY)||'{}');if(b.bankroll)$('#bankroll').value=b.bankroll}catch{}
kelly();refresh();setInterval(()=>{if(!document.hidden)refresh()},30000);
