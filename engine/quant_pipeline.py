#!/usr/bin/env python3
"""NBA Totals Lab VÉNUS — ESPN-backed pipeline with regulation/OT mixture probabilities.
Only observed ESPN box-score fields are used. Missing metrics stay null.
"""
from __future__ import annotations
import json, re, time, math, urllib.request, urllib.parse, concurrent.futures
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
from calibration_engine import append_once, build_report, drop_postgame_snapshots, read_jsonl
from model_factory import MODEL_VERSION, probabilities as mixture_probabilities, overtime_probability

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data"; OUT=DATA/"market_feed.json"; CACHE=DATA/"team_ratings_cache.json"; BACKTEST=DATA/"backtest_report.json"; LEDGER=DATA/"predictions_ledger.jsonl"; SNAPSHOTS=DATA/"market_snapshots.jsonl"
ESPN="https://site.api.espn.com/apis/site/v2/sports/basketball/nba"
# NBA tag (745) limits the scan to basketball markets instead of global volume leaders.
GAMMA="https://gamma-api.polymarket.com/markets?tag_id=745&active=true&closed=false&limit=500&order=volume24hr&ascending=false"
SEASON_START="20261001"; CACHE_HOURS=12; SIGMA=18.5
STATS_VERSION=7; PREVIOUS_VERSION="venus-1.1-reg48"; FORM_VERSION="venus-1.2-form5"; OT_POINTS=10.5
VENUS=None  # VENUS 2.0, set by open_venus() at the start of a run; None keeps VENUS 1.2.
ALIASES={"ATL":["atlanta hawks","hawks"],"BOS":["boston celtics","celtics"],"BKN":["brooklyn nets","nets"],"CHA":["charlotte hornets","hornets"],"CHI":["chicago bulls","bulls"],"CLE":["cleveland cavaliers","cavaliers"],"DAL":["dallas mavericks","mavericks"],"DEN":["denver nuggets","nuggets"],"DET":["detroit pistons","pistons"],"GSW":["golden state warriors","warriors"],"HOU":["houston rockets","rockets"],"IND":["indiana pacers","pacers"],"LAC":["la clippers","los angeles clippers","clippers"],"LAL":["los angeles lakers","lakers"],"MEM":["memphis grizzlies","grizzlies"],"MIA":["miami heat"],"MIL":["milwaukee bucks","bucks"],"MIN":["minnesota timberwolves","timberwolves"],"NOP":["new orleans pelicans","pelicans"],"NYK":["new york knicks","knicks"],"OKC":["oklahoma city thunder","thunder"],"ORL":["orlando magic"],"PHI":["philadelphia 76ers","76ers"],"PHX":["phoenix suns","suns"],"POR":["portland trail blazers","trail blazers"],"SAC":["sacramento kings","kings"],"SAS":["san antonio spurs","spurs"],"TOR":["toronto raptors","raptors"],"UTA":["utah jazz"],"WAS":["washington wizards","wizards"]}
def get_json(url,timeout=18):
    req=urllib.request.Request(url,headers={"Accept":"application/json","User-Agent":"Mozilla/5.0 NBA-Totals-Lab/1.0"})
    with urllib.request.urlopen(req,timeout=timeout) as r:return json.loads(r.read().decode())

def fetch_polymarket_markets(page_size=100, max_pages=20):
    """Fetch the tagged NBA market set using Gamma keyset cursors.

    A bounded walk fails closed if the provider still advertises another page;
    it never publishes a silently truncated market universe.
    """
    page_size=max(1,min(int(page_size),100))
    max_pages=max(1,int(max_pages))
    cursor=None
    markets_by_id={}
    for page in range(max_pages):
        params=f"tag_id=745&sports_market_types=totals&closed=false&limit={page_size}"
        if cursor:
            params += "&after_cursor=" + urllib.parse.quote(cursor, safe="")
        url="https://gamma-api.polymarket.com/markets/keyset?" + params
        raw=get_json(url)
        if not isinstance(raw,dict) or not isinstance(raw.get("markets"),list):
            raise RuntimeError("Polymarket Gamma keyset returned an invalid page.")
        items=raw["markets"]
        for item in items:
            market_id=str(item.get("id") or "").strip()
            if market_id:
                markets_by_id[market_id]=item
        next_cursor=raw.get("next_cursor")
        if not next_cursor or str(next_cursor).strip() in {"LTE=", "null"}:
            return list(markets_by_id.values())
        if next_cursor == cursor:
            raise RuntimeError("Polymarket Gamma keyset cursor did not advance.")
        cursor=next_cursor
    raise RuntimeError(
        f"Polymarket Gamma scan exceeded the safe {max_pages}-page limit; "
        "market universe is incomplete and has been withheld."
    )

def parse_array(v):
    if isinstance(v,list):return v
    try:return json.loads(v or "[]")
    except Exception:return []
def scoreboard(date_range=None):
    return get_json(ESPN+"/scoreboard"+("?dates="+date_range if date_range else ""))

def scoreboard_season(start, end, chunk_days=1):
    """Fetch the season calendar one ESPN date at a time; ESPN rejects date ranges."""
    first = datetime.strptime(start, "%Y%m%d").date()
    last = datetime.strptime(end, "%Y%m%d").date()
    days = []
    cursor = first
    while cursor <= last:
        days.append(cursor)
        cursor += timedelta(days=1)

    def fetch_day(day):
        label = f"{day:%Y%m%d}"
        try:
            board = scoreboard(label)
            return label, board.get("events", []) or [], None
        except Exception as exc:
            return label, [], str(exc)[:200]

    events_by_id = {}
    failures = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for label, events, error in pool.map(fetch_day, days):
            if error:
                failures.append({"date": label, "error": error})
                continue
            for event in events:
                event_id = str(event.get("id") or "")
                if event_id:
                    events_by_id[event_id] = event
    events = sorted(events_by_id.values(), key=lambda event: event.get("date") or "")
    if not events:
        detail = "; ".join(f"{item['date']}: {item['error']}" for item in failures[:3])
        raise RuntimeError("ESPN scoreboard returned no events across daily requests. " + detail)
    return events, failures

ESPN_TO_NBA={"GS":"GSW","NO":"NOP","NY":"NYK","UTAH":"UTA","SA":"SAS","WSH":"WAS"}
def canonical_code(code):
    """Normalize ESPN abbreviations to the 30-franchise NBA reference codes."""
    return ESPN_TO_NBA.get(str(code or "").upper(),str(code or "").upper())

def _market_team_match(text, code, slug=""):
    canonical = canonical_code(code)
    aliases = ALIASES.get(canonical, [])
    padded = " " + re.sub(r"[^a-z0-9]+", " ", str(text or "").lower()) + " "
    if any((" " + re.sub(r"[^a-z0-9]+", " ", alias).strip() + " ") in padded for alias in aliases):
        return True
    # Polymarket NBA slugs commonly use compact franchise codes (e.g. chi-atl).
    slug_tokens = set(re.split(r"[^a-z0-9]+", str(slug or "").lower()))
    slug_codes = {canonical.lower()}
    slug_codes.update({"gsw": "gs", "nop": "no", "nyk": "ny", "sas": "sa", "uta": "utah", "was": "wsh"}.get(canonical, canonical).split())
    return bool(slug_tokens.intersection(slug_codes))


def _expected_market_date(game_date):
    if not game_date:
        return None
    try:
        parsed = datetime.fromisoformat(str(game_date).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            return None
        return parsed.astimezone(ZoneInfo("America/New_York")).date().isoformat()
    except (TypeError, ValueError):
        return None


NOT_FULL_GAME = re.compile(r"\b(1st|2nd|3rd|4th|first|second|third|fourth|[12]h|[1-4]q|q[1-4]|quarter|half|player|points by|team[ -]total)\b")
PERIOD_ONLY = re.compile(r"\b(1st|2nd|3rd|4th|first|second|third|fourth)[ -](quarter|half)\b|\bteam total\b")


def flag_unmatched(status, markets, games):
    """Never lose every line silently: say so when listed fixtures all fail to match."""
    slugs = [str(market.get("slug") or "") for market in markets]
    listed = [game for game in games if game.get("state") == "pre" and any(
        (_expected_market_date(game.get("date")) or "no date") in slug and _market_team_match("", game["homeCode"], slug)
        and _market_team_match("", game["awayCode"], slug) for slug in slugs)]
    if listed and not any(game.get("marketMatched") for game in listed):
        status["status"] = "unmatched"
        print(f"::warning title=Lignes du marché::{len(listed)} matchs cotés sur Polymarket, aucun reconnu")


MAX_IMBALANCE = 25  # points away from even money: beyond that, a pregame line is not the main one


def market_for(markets, home, away, game_date=None, live=False):
    """Return only a uniquely identified full-game total for the exact NBA fixture/date.

    When game_date is supplied (production intraday path), the Polymarket slug must
    contain the same US/Eastern calendar date. Ambiguous multiple market IDs fail closed.
    Once the game is live every price drifts away from even money, so the balance rule stops.
    """
    expected_date = _expected_market_date(game_date) if game_date else None
    if game_date and not expected_date:
        return None
    found = []
    for market in markets:
        question = str(market.get("question") or "")
        slug = str(market.get("slug") or "")
        description = str(market.get("description") or "")
        text = " ".join((question, slug, description)).lower()
        if not _market_team_match(text, home, slug) or not _market_team_match(text, away, slug):
            continue
        if market.get("closed") is True or market.get("active") is False:
            continue
        sports = market.get("sports") or {}
        market_type = str(sports.get("sportsMarketType") or sports.get("sports_market_type")
                          or market.get("sportsMarketType") or "").lower()
        is_total = any(term in market_type for term in ("total", "over_under", "over-under"))
        is_total = is_total or bool(re.search(r"\b(total|over|under|points|o/u)\b", text))
        # Every description ends with legal boilerplate ("a team's or player's name"), so only
        # the title and slug say which market this is; period words still count anywhere.
        if not is_total or NOT_FULL_GAME.search(f"{question} {slug}".lower()) or PERIOD_ONLY.search(description.lower()):
            continue
        if expected_date:
            slug_date = re.search(r"(20\d{2}-\d{2}-\d{2})", slug)
            if not slug_date or slug_date.group(1) != expected_date:
                continue
        line_match = re.search(r"(?<!\d)(1\d{2}(?:\.5)?|2\d{2}(?:\.5)?|3\d{2}(?:\.5)?)(?!\d)", question)
        if not line_match:
            line_match = re.search(r"(?<!\d)(1\d{2}(?:\.5)?|2\d{2}(?:\.5)?|3\d{2}(?:\.5)?)(?!\d)", slug)
        if not line_match:
            continue
        market_id = str(market.get("id") or "").strip()
        if not market_id:
            continue
        try:
            line = float(line_match.group(1))
            volume = float(market.get("volume24hr") or market.get("volume") or 0)
        except (TypeError, ValueError):
            continue
        if not (100 <= line <= 350) or not math.isfinite(volume) or volume < 0:
            continue
        outcomes, prices = parse_array(market.get("outcomes")), parse_array(market.get("outcomePrices"))
        over_price = None
        if len(outcomes) == len(prices):
            index = next((i for i, value in enumerate(outcomes)
                          if str(value).strip().lower() == "over"), None)
            if index is not None:
                try:
                    candidate_price = float(prices[index])
                    if math.isfinite(candidate_price) and 0 < candidate_price < 1:
                        over_price = round(candidate_price * 100, 2)
                except (TypeError, ValueError):
                    pass
        found.append({
            "line": line, "question": question or None,
            "market_description": description or None,
            "sports_market_type": market_type or None,
            "outcomes": outcomes,
            "outcome_prices": prices,
            "url": "https://polymarket.com/event/" + slug if slug else None,
            "over_probability": over_price, "volume": volume, "market_id": market_id,
            "market_date": expected_date,
            "market_updated_at": market.get("updatedAt") or market.get("updated_at"),
            "price_source": "gamma_outcomePrices" if over_price is not None else None,
            "price_source_timestamp_utc": None,
        })
    # A fixture can have several alternative total lines. Select the main line by
    # highest 24h volume. Before the first trades every volume is equal: the line priced
    # closest to even money is then the main one, and only a remaining tie is rejected.
    unique = {item["market_id"]: item for item in found}
    if not unique:
        return None
    def balance(item):
        return abs(item["over_probability"] - 50) if item["over_probability"] is not None else math.inf
    # A few early trades on a far-off line must not make it the main one (owner's decision, 02.01.2027).
    balanced = {key: item for key, item in unique.items()
                if live or item["over_probability"] is None or balance(item) <= MAX_IMBALANCE}
    if not balanced:
        return None
    ranked = sorted(balanced.values(), key=lambda item: (-item["volume"], balance(item)))
    tied = len(ranked) > 1 and ranked[0]["volume"] == ranked[1]["volume"]
    if tied and (balance(ranked[0]) == balance(ranked[1]) or balance(ranked[0]) > 15):
        return None
    selected = dict(ranked[0])
    selected["candidate_count"] = len(unique)
    selected["alternative_market_ids"] = [key for key in unique if key != selected["market_id"]]
    # Kept so a price move can still be measured once another line becomes the main one.
    selected["other_prices"] = {item["market_id"]: round(item["over_probability"] / 100, 4)
                                for item in unique.values()
                                if item["market_id"] != selected["market_id"] and item["over_probability"] is not None}
    selected["selection_method"] = "closest_to_even_before_first_trades" if tied else "unique_highest_24h_volume_full_game_total"
    return selected


def extract_events(board):
    out=[]
    for ev in board.get("events",[]):
        try:
            comp=(ev.get("competitions") or [{}])[0]; cs=comp.get("competitors",[])
            h=next((x for x in cs if x.get("homeAway")=="home"),None); a=next((x for x in cs if x.get("homeAway")=="away"),None)
            if not h or not a:continue
            typ=(ev.get("status") or {}).get("type") or {}; ht,at=h.get("team",{}),a.get("team",{})
            out.append({"id":str(ev.get("id")),"date":ev.get("date"),"homeCode":canonical_code(ht.get("abbreviation","?")),"awayCode":canonical_code(at.get("abbreviation","?")),"homeName":ht.get("displayName") or ht.get("name","Home"),"awayName":at.get("displayName") or at.get("name","Away"),"homeScore":int(float(h.get("score") or 0)),"awayScore":int(float(a.get("score") or 0)),"state":typ.get("state","pre"),"status":typ.get("shortDetail") or typ.get("description") or "Scheduled","period":(ev.get("status") or {}).get("period") or 0,"displayClock":(ev.get("status") or {}).get("displayClock"),"completed":typ.get("state")=="post","inProgress":typ.get("state")=="in"})
        except Exception as ex:
            print("Skipping malformed ESPN event:",str(ex)[:160])
    return out
def stat_map(summary,team_id):
    """Find a team's ESPN box-score stats; return only explicitly supplied values."""
    candidates=[]
    box=summary.get("boxscore") or {}
    for team in box.get("teams",[]) or []:
        tid=str((team.get("team") or {}).get("id") or team.get("teamId") or "")
        if tid and tid!=str(team_id):continue
        vals={}
        for s in team.get("statistics",[]) or []:
            name=str(s.get("name") or s.get("abbreviation") or "").lower().replace(" ","")
            try: vals[name]=float(s.get("displayValue",s.get("value")))
            except (TypeError,ValueError):pass
        if vals:candidates.append(vals)
    return candidates[0] if candidates else {}
def pick(d,*keys):
    for k in keys:
        if k in d:return d[k]
    return None
def _split_made_attempted(stats,combined_key,attempt_key):
    if stats.get(attempt_key) is not None:return
    raw=stats.get(combined_key)
    if raw is None:return
    match=re.search(r"(\d+)\s*[-/]\s*(\d+)",str(raw))
    if match:stats[attempt_key]=float(match.group(2))

def normalize_team_stats(stats):
    # ESPN team summaries encode FGM-FGA and FTM-FTA as combined display values.
    stats=dict(stats or {})
    _split_made_attempted(stats,"fieldgoalsmade-fieldgoalsattempted","fieldgoalsattempted")
    _split_made_attempted(stats,"freethrowsmade-freethrowsattempted","freethrowsattempted")
    if stats.get("turnovers") is None and stats.get("totalturnovers") is not None:
        stats["turnovers"]=stats["totalturnovers"]
    return stats

def possessions(stats):
    stats=normalize_team_stats(stats)
    fga=pick(stats,"fieldgoalsattempted","fieldgoalattempts","fga")
    oreb=pick(stats,"offensiverebounds","offensiverebound","oreb")
    tov=pick(stats,"turnovers","totalturnovers","to","teamturnovers")
    fta=pick(stats,"freethrowsattempted","freethrowattempts","fta")
    if None in (fga,oreb,tov,fta):return None
    return max(1.0,fga-oreb+tov+0.44*fta)
def fetch_game(ev):
    try:
        s=get_json(ESPN+"/summary?event="+str(ev["id"]))
        box=s.get("boxscore") or {}; teams=box.get("teams") or []
        result={}
        for t in teams:
            team=t.get("team") or {}; code=team.get("abbreviation")
            if code:
                stats={}
                for x in t.get("statistics",[]) or []:
                    k=str(x.get("name") or x.get("abbreviation") or "").lower().replace(" ","")
                    value=x.get("displayValue",x.get("value"))
                    try:stats[k]=float(value)
                    except (TypeError,ValueError):
                        if value is not None:stats[k]=str(value)
                result[canonical_code(code)]=normalize_team_stats(stats)
        return ev,result
    except Exception:return ev,{}
def shrink_split(split_value, overall_value, split_games, prior_games=5.0):
    """Shrink small venue splits toward the team's overall rate."""
    if overall_value is None:
        return split_value
    if split_value is None or not isinstance(split_games,(int,float)) or split_games<=0:
        return overall_value
    weight=float(split_games)/(float(split_games)+float(prior_games))
    return weight*float(split_value)+(1.0-weight)*float(overall_value)

def regulation_factor(period):
    overtimes=max(0,int(period or 4)-4)
    return 48/(48+5*overtimes)

def league_average(completed,last=150):
    """Mean final total of the latest NBA games (newest first), or None."""
    totals=[e["homeScore"]+e["awayScore"] for e in completed
            if canonical_code(e["homeCode"]) in ALIASES and canonical_code(e["awayCode"]) in ALIASES][:last]
    return sum(totals)/len(totals) if len(totals)>=50 else None

FORM_WINDOW=5; FORM_DECAY=0.92; FORM_WEIGHT=0.75
def recent_form(team,window=FORM_WINDOW,decay=FORM_DECAY):
    """Pace, ORtg and DRtg over the latest complete box scores, newest weighted most."""
    keys=("possessions","ortg","drtg")
    rows=[r for r in team.get("recent_games",[]) if all(r.get(k) is not None for k in keys)][:window]
    if len(rows)<window: return None
    weights=[decay**i for i in range(len(rows))]
    return tuple(sum(r[k]*w for r,w in zip(rows,weights))/sum(weights) for k in keys)

def form_total(home,away,league,weight=FORM_WEIGHT):
    """VENUS 1.2: recent form shrunk toward the league mean. None without enough history."""
    h,a=recent_form(home),recent_form(away)
    if league is None or h is None or a is None: return None
    (hp,ho,hd),(ap,ao,ad)=h,a
    base=(hp+ap)/2*((ho+ad)/2+(ao+hd)/2)/100+0.06*OT_POINTS
    return round(league+weight*(base-league),2)

def build_team_cache(events,old):
    # Pull latest 10 completed games per team; deduplicate summaries across teams.
    completed=[e for e in events if e["completed"] and e.get("date")]
    completed.sort(key=lambda e:e["date"],reverse=True)
    per={}
    for e in completed:
        for code in (e["homeCode"],e["awayCode"]):
            code=canonical_code(code)
            if code not in ALIASES: continue  # Exclude preseason/exhibition opponents (e.g. London Lions).
            per.setdefault(code,[])
            if len(per[code])<15:per[code].append(e)
    chosen={e["id"]:e for arr in per.values() for e in arr}
    results={}
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        for ev,stats in pool.map(fetch_game,chosen.values()):results[ev["id"]]=(ev,stats)
    teams={}
    for code,arr in per.items():
        rows=[]
        for ev in arr:
            got=results.get(ev["id"])
            if not got:continue
            _,st=got; home=code==ev["homeCode"]; own=st.get(canonical_code(code),{})
            opp=st.get(canonical_code(ev["awayCode"] if home else ev["homeCode"]),{})
            pts=ev["homeScore"] if home else ev["awayScore"]; opppts=ev["awayScore"] if home else ev["homeScore"]
            poss=possessions(own); oppposs=possessions(opp)
            # Pace is per 48 minutes: overtime is modelled separately, never counted twice.
            per48=regulation_factor(ev.get("period"))
            rows.append({"date":ev["date"],"home":home,"points":pts,"opp_points":opppts,"possessions":poss*per48 if poss else None,"opp_possessions":oppposs*per48 if oppposs else None,
              "ortg":pts/poss*100 if poss else None,"drtg":opppts/oppposs*100 if oppposs else None})
        # Keep the production rating fixed at last 10; retain 15 raw rows for research.
        model_rows=rows[:10]
        def avg(key,subset=None):
            vals=[r[key] for r in (subset if subset is not None else model_rows) if r.get(key) is not None]
            return sum(vals)/len(vals) if vals else None
        home=[r for r in model_rows if r["home"]]; away=[r for r in model_rows if not r["home"]]
        valid=[r for r in model_rows if r.get("possessions") is not None and r.get("opp_possessions") is not None and r.get("ortg") is not None and r.get("drtg") is not None]
        valid_home=[r for r in valid if r["home"]]; valid_away=[r for r in valid if not r["home"]]
        teams[code]={"games_sampled":len(model_rows),"boxscore_games_sampled":len(valid),"sample_window":"last_10_completed","recent_games":rows[:15],"points_for":avg("points"),"points_against":avg("opp_points"),"pace":avg("possessions"),"ortg":avg("ortg"),"drtg":avg("drtg"),"home":{"ortg":avg("ortg",valid_home),"drtg":avg("drtg",valid_home),"pace":avg("possessions",valid_home),"games":len(home),"boxscore_games":len(valid_home)},"away":{"ortg":avg("ortg",valid_away),"drtg":avg("drtg",valid_away),"pace":avg("possessions",valid_away),"games":len(away),"boxscore_games":len(valid_away)},"last_game_date":rows[0]["date"] if rows else None,"data_quality":"boxscore_derived" if valid else "points_only"}
    return {"generated_at":datetime.now(timezone.utc).isoformat(),"source":"ESPN game summaries/boxscores","stats_parser_version":STATS_VERSION,"season_start":SEASON_START,"teams":teams,"league_avg_total":league_average(completed)}
def rest_days(team,date,completed,ratings=None):
    """US calendar days since the team's last game, from events and the team cache.

    The intraday run only loads yesterday's events, so older games come from the cache.
    """
    dates=[e["date"] for e in completed if team in (e["homeCode"],e["awayCode"])]
    dates+=[r["date"] for r in (ratings or {}).get("recent_games",[]) if r.get("date")]
    dates=[d for d in dates if d<date]
    if not dates:return None
    # NBA game days follow US Eastern time: a UTC date would shift late games by one day.
    eastern=ZoneInfo("America/New_York")
    d1=datetime.fromisoformat(max(dates).replace("Z","+00:00")).astimezone(eastern).date()
    d2=datetime.fromisoformat(date.replace("Z","+00:00")).astimezone(eastern).date()
    return (d2-d1).days
def project_venue_split(g,ratings,events):
    """VENUS 1.1: last-10 ratings with venue splits, kept as the shadow model."""
    h=ratings.get(g["homeCode"]); a=ratings.get(g["awayCode"])
    if not h or not a or min(h.get("boxscore_games_sampled",0),a.get("boxscore_games_sampled",0))<5:return {"available":False,"reason":"Échantillon ESPN insuffisant : moins de 5 box-scores complets par équipe."}
    # Use measured pace; fallback to average points only if possession data absent.
    hh=h.get("home",{}); aa=a.get("away",{})
    pace_h=shrink_split(hh.get("pace"),h.get("pace"),hh.get("boxscore_games",0))
    pace_a=shrink_split(aa.get("pace"),a.get("pace"),aa.get("boxscore_games",0))
    if not pace_h or not pace_a:return {"available":False,"reason":"Possessions indisponibles dans les box-scores ESPN."}
    pace=(pace_h+pace_a)/2
    hor=h.get("home",{}); aaw=a.get("away",{})
    league_ortg=114.0 # fallback reference is not treated as observed team data; do not enable model without both team ratings.
    if h.get("ortg") is None or a.get("ortg") is None or h.get("drtg") is None or a.get("drtg") is None:return {"available":False,"reason":"ORtg/DRtg incomplets dans les données ESPN."}
    ho=shrink_split(hor.get("ortg"),h["ortg"],hor.get("boxscore_games",0))
    hd=shrink_split(hor.get("drtg"),h["drtg"],hor.get("boxscore_games",0))
    ao=shrink_split(aaw.get("ortg"),a["ortg"],aaw.get("boxscore_games",0))
    ad=shrink_split(aaw.get("drtg"),a["drtg"],aaw.get("boxscore_games",0))
    # Opponent-adjusted efficiencies are blended with team offence and opponent defence.
    home_eff=(ho+ad)/2; away_eff=(ao+hd)/2
    base_total=pace*(home_eff+away_eff)/100
    expected_margin=pace*(home_eff-away_eff)/100
    p_ot=overtime_probability(expected_margin)
    return {"available":True,"expected_pace":round(pace,2),"home_adjusted_ortg":round(home_eff,2),"away_adjusted_ortg":round(away_eff,2),"projected_total":round(base_total+p_ot*OT_POINTS,2),"predictive_mean":round(base_total,2),"model_version":PREVIOUS_VERSION,"predictive_std":SIGMA,"expected_margin":round(expected_margin,2),"p_ot":round(p_ot,6),"ot_points_mean":OT_POINTS,"ot_points_std":5.5,"home_rest_days":rest_days(g["homeCode"],g["date"],[e for e in events if e["completed"]],h),"away_rest_days":rest_days(g["awayCode"],g["date"],[e for e in events if e["completed"]],a),"rest_adjustment_points":0.0,"rest_note":"Repos mesuré; effet points non appliqué sans estimation historique validée."}
def project_form(g,ratings,events,league=None):
    """VENUS 1.2, the last five games; falls back to VENUS 1.1 without enough history."""
    model=project_venue_split(g,ratings,events)
    if not model.get("available"):return model
    home,away=ratings[g["homeCode"]],ratings[g["awayCode"]]
    total=form_total(home,away,league)
    if total is None:return model
    (hp,ho,hd),(ap,ao,ad)=recent_form(home),recent_form(away)
    pace,home_eff,away_eff=(hp+ap)/2,(ho+ad)/2,(ao+hd)/2
    margin=pace*(home_eff-away_eff)/100
    p_ot=overtime_probability(margin)
    # challenger_total keeps the previous version recorded for prospective comparison.
    model.update({"challenger_total":model["projected_total"],"projected_total":total,
                  "predictive_mean":round(total-p_ot*OT_POINTS,2),"model_version":FORM_VERSION,
                  "expected_pace":round(pace,2),"home_adjusted_ortg":round(home_eff,2),
                  "away_adjusted_ortg":round(away_eff,2),"expected_margin":round(margin,2),"p_ot":round(p_ot,6)})
    return model

def with_memory(model,found):
    """VENUS 2.0: `found` (venus.Memory.forecast) blended with a VENUS 1.2 projection."""
    import venus
    if not found or model.get("model_version")!=FORM_VERSION:return model
    form=model["projected_total"]; total=venus.blend(found["memory_total"],form); share=1-venus.FORM_SHARE
    luna=found["luna"]; home_eff,away_eff=found["efficiency"]
    teams={code:{**view,"people":[{**p,"effect":round(share*p["effect"],1)} for p in view["people"]]} for code,view in luna["teams"].items()}
    scaled={k:round(share*luna[k],2) for k in ("effect","margin","attack","protection")}
    beside={"luna_1_1_total":round(total+share*(found["luna_1_1"]-luna["effect"]),2)} if found.get("luna_1_1") is not None else {}
    return {**model,**beside,"challenger_total":form,"projected_total":round(total,2),"predictive_mean":round(total-found["overtime"]*venus.OT_POINTS,2),
            "model_version":MODEL_VERSION,"expected_pace":round(found["pace"],2),"home_adjusted_ortg":round(home_eff,2),"away_adjusted_ortg":round(away_eff,2),
            "expected_margin":round(found["margin"],2),"p_ot":round(found["overtime"],6),"ot_points_mean":venus.OT_POINTS,
            "memory_total":round(found["memory_total"],2),"form_total":form,"league_level":round(found["level"],2),
            "luna":{**scaled,"version":luna["version"],"points":luna["points"],"blocks":luna["blocks"],"teams":teams},"luna_effect":scaled["effect"]}

def project(g,ratings,events,league=None):
    """Production projection: VENUS 2.0 when its memory is available, VENUS 1.2 otherwise."""
    model=project_form(g,ratings,events,league)
    if VENUS is None or not model.get("available"):return model
    try:return with_memory(model,VENUS.forecast(canonical_code(g["homeCode"]),canonical_code(g["awayCode"]),g["date"]))
    except (KeyError,ValueError,ZeroDivisionError) as ex:
        print("VENUS 2.0 skipped for",g.get("id"),type(ex).__name__,str(ex)[:120]); return model

def venus_season(archive):
    """Season (its last year) of the newest archived game."""
    import venus
    return venus.season_of(venus.moment(max(g["event"]["date"] for g in archive["games"].values())))

def open_venus(events,now):
    """Load VENUS 2.0 for this run. A missing or late memory is reported and leaves VENUS 1.2 in charge."""
    global VENUS
    VENUS=None
    try:
        import venus
        memory=venus.Venus(DATA,now)
        late=memory.missing([dict(e,regular=canonical_code(e["homeCode"]) in ALIASES and canonical_code(e["awayCode"]) in ALIASES) for e in events],now)
        if late:return {"status":"late","missing_games":late[:10],"model":FORM_VERSION}
        VENUS=memory
        return {"status":"connected","model":MODEL_VERSION,"games_known":len(memory.known),"last_game_day":memory.lines[-1]["day"].isoformat()}
    except Exception as ex:
        return {"status":"error","error":(type(ex).__name__+": "+str(ex))[:200],"model":FORM_VERSION}

def backtest_report():
    # No historical Polymarket closing-line archive is included in the source project.
    # Therefore ROI and market-side win rate are deliberately null.
    return {"generated_at":datetime.now(timezone.utc).isoformat(),"status":"insufficient_historical_market_archive","sample_size":0,"model_mae":None,"model_rmse":None,"market_win_rate":None,"theoretical_roi":None,"calibration_curve":[],"note":"Aucune archive historique des lignes/prix Polymarket ni ledger de prédictions pré-match horodatées. ROI et win rate de paris non calculables sans inventer des lignes ou prix. À partir de cette version, les snapshots futurs permettront de constituer un ledger prospectif."}

def calculate_clv_price(entry, close):
    """Closing minus entry probability of the side the model picked at entry."""
    try:
        start=float(entry["over_price"]); end=float(close["over_price"])
        gap=float(entry["projected_total"])-float(entry["market_line"])
    except (KeyError,TypeError,ValueError):
        return None
    if not gap: return None
    return round((end-start) if gap>0 else (start-end),4)

def clv_window(snapshots, match_id, game_date):
    """Return (entry, close) for the market quoted at entry, or (None, None).

    Entry is the first pregame observation with a price and a projection in the
    T-24h..T-1h window. Close is that same market's last price before tipoff,
    even when another line has become the main one since.
    """
    def parse(value):
        return datetime.fromisoformat(str(value or "").replace("Z","+00:00"))
    try: tipoff=parse(game_date)
    except ValueError: return None,None
    rows=[]
    for x in snapshots:
        if x.get("match_id")!=match_id or x.get("market_line") is None: continue
        try: at=parse(x.get("captured_at"))
        except ValueError: continue
        if at<tipoff: rows.append((at,x))
    rows.sort(key=lambda item:item[0])
    entry=next(((at,x) for at,x in rows if timedelta(hours=1)<=tipoff-at<=timedelta(hours=24)
                and x.get("market_id") and x.get("over_price") is not None and x.get("projected_total") is not None),None)
    if entry is None: return None,None
    market_id=entry[1]["market_id"]
    for at,x in reversed(rows):
        if at<=entry[0]: break
        price=x.get("over_price") if x.get("market_id")==market_id else (x.get("other_prices") or {}).get(market_id)
        if price is not None:
            return entry[1],{"market_line":entry[1]["market_line"],"over_price":price,"captured_at":x["captured_at"]}
    return None,None

def capture_ledger(games, now, record_observations=True):
    """Append-only event store: periodic market/model observations plus immutable settlements."""
    hour=now.hour
    window="opening" if 13<=hour<=16 else ("closing" if 20<=hour<=23 else ("settlement" if 4<=hour<=8 else "manual"))
    day=now.strftime("%Y-%m-%d")
    # A 15-minute UTC slot makes retries idempotent while preserving intraday line/price movement.
    slot=now.replace(minute=(now.minute//15)*15,second=0,microsecond=0).isoformat()
    if record_observations:
        for g in games:
            game_date=g.get("date")
            try: pregame=bool(game_date and datetime.fromisoformat(game_date.replace("Z","+00:00"))>now and str(g.get("state") or "").lower()=="pre" and not g.get("completed"))
            except (TypeError,ValueError): pregame=False
            model=g.get("model") or {}
            snap={"event_type":"market_snapshot","schema_version":2,"match_id":g["id"],
                  "capture_slot":slot,"window":window,"capture_date":day,"captured_at":now.isoformat(),
                  "game_date":game_date,"home":g.get("homeCode"),"away":g.get("awayCode"),
                  "market_available":g.get("marketLine") is not None,"market_line":g.get("marketLine"),
                  "over_price":(g.get("overProbability")/100 if g.get("overProbability") is not None else None),
                  "market_id":g.get("market_id"),"other_prices":g.get("marketOtherPrices"),"market_url":g.get("marketUrl"),"market_volume":g.get("volume"),
                  "model_available":bool(model.get("available")),"projected_total":model.get("projected_total"),
                  "edge_points":model.get("edge_points"),"probability_over":(model.get("over_probability_normal_pct")/100 if model.get("over_probability_normal_pct") is not None else None),
                  "probability_under":(model.get("under_probability_normal_pct")/100 if model.get("under_probability_normal_pct") is not None else None),
                  "model_version":model.get("model_version") or "venus-baseline","probability_status":model.get("probability_status"),
                  "expected_pace":model.get("expected_pace"),"expected_margin":model.get("expected_margin"),
                  "home_rest_days":model.get("home_rest_days"),"away_rest_days":model.get("away_rest_days"),
                  "home_back_to_back":g.get("homeBackToBack"),"away_back_to_back":g.get("awayBackToBack"),
                  "data_freshness_utc":model.get("data_freshness_utc")}
            # Post-tipoff rows are never used for evaluation and bloat the repository.
            if pregame: append_once(SNAPSHOTS,snap,["match_id","capture_slot"])
            # Store every scheduled pregame observation, even when no market is matched.
            if pregame and window!="settlement" and model.get("available"):
                row={"event_type":"prediction","schema_version":2,"match_id":g["id"],
                     "capture_slot":slot,"window":window,"capture_date":day,"captured_at":now.isoformat(),
                     "game_date":game_date,"home":g.get("homeCode"),"away":g.get("awayCode"),
                     "projected_total":model.get("projected_total"),"predictive_mean":model.get("predictive_mean"),
                     "predictive_std":model.get("predictive_std"),"market_line":g.get("marketLine"),
                     "market_available":g.get("marketLine") is not None,"edge_points":model.get("edge_points"),
                     "probability_over":(model.get("over_probability_normal_pct")/100 if model.get("over_probability_normal_pct") is not None else None),
                     "probability_under":(model.get("under_probability_normal_pct")/100 if model.get("under_probability_normal_pct") is not None else None),
                     "entry_price_over":(g.get("overProbability")/100 if g.get("overProbability") is not None else None),
                     "market_id":g.get("market_id"),"market_volume":g.get("volume"),
                     "model_version":model.get("model_version") or "venus-baseline",
                     "challenger_total":model.get("challenger_total"),"luna_effect":model.get("luna_effect"),"luna_1_1_total":model.get("luna_1_1_total"),"memory_total":model.get("memory_total"),
                     "expected_pace":model.get("expected_pace"),"expected_margin":model.get("expected_margin"),
                     "home_adjusted_ortg":model.get("home_adjusted_ortg"),"away_adjusted_ortg":model.get("away_adjusted_ortg"),
                     "home_rest_days":model.get("home_rest_days"),"away_rest_days":model.get("away_rest_days"),
                     "home_back_to_back":g.get("homeBackToBack"),"away_back_to_back":g.get("awayBackToBack"),
                     "probability_status":model.get("probability_status"),"data_freshness_utc":model.get("data_freshness_utc")}
                append_once(LEDGER,row,["match_id","capture_slot","event_type"])

    # Reconcile completed games on every run, not only the 05:00 UTC window.
    # append_once keeps this safe and idempotent when the same final is seen again.
    ledger=read_jsonl(LEDGER); predictions={}
    for r in ledger:
        if r.get("event_type")!="prediction": continue
        mid=r.get("match_id")
        if not mid: continue
        old=predictions.get(mid)
        # Strictly exclude malformed, live, or post-tipoff forecasts from evaluation.
        try:
            tipoff=datetime.fromisoformat(str(r.get("game_date") or "").replace("Z","+00:00"))
            captured=datetime.fromisoformat(str(r.get("captured_at") or "").replace("Z","+00:00"))
            if captured>=tipoff: continue
        except (TypeError,ValueError): continue
        if old is None or str(r.get("captured_at") or "")>str(old.get("captured_at") or ""):
            predictions[mid]=r
    completed={g["id"]:g for g in games if g.get("completed")}
    snaps=read_jsonl(SNAPSHOTS)
    for mid,pred in predictions.items():
        g=completed.get(mid)
        if not g: continue
        try:
            if datetime.fromisoformat(str(pred["game_date"]).replace("Z","+00:00"))>now: continue
            actual=int(g.get("homeScore",0))+int(g.get("awayScore",0))
            projected=float(pred["projected_total"])
        except (KeyError,TypeError,ValueError): continue
        line=float(pred["market_line"]) if pred.get("market_line") is not None else None
        result=None; outcome=None; closing_line=None; clv_entry_line=None; clv_price=None
        if line is not None:
            result="PUSH" if actual==line else ("WIN" if (actual>line)==(projected>line) else "LOSS")
            outcome=1 if actual>line else 0 if actual<line else None
        entry,close=clv_window(snaps,mid,pred.get("game_date"))
        if entry is not None:
            # A Polymarket total market has a fixed line; only its price moves.
            clv_entry_line=float(entry["market_line"]); closing_line=close["market_line"]
            clv_price=calculate_clv_price(entry,close)
        row={"event_type":"settlement","schema_version":2,"match_id":mid,"window":"settlement",
             "capture_date":day,"settled_at":now.isoformat(),"game_date":pred.get("game_date"),
             "projected_total":projected,"market_line":line,"edge_points":pred.get("edge_points"),
             "home":pred.get("home"),"away":pred.get("away"),"closing_line":closing_line,"clv_entry_line":clv_entry_line,"clv_price":clv_price,
             "actual_total":actual,"absolute_error":abs(actual-projected),"signed_error":actual-projected,
             "result":result,"probability_over":pred.get("probability_over"),"outcome_over":outcome,
             "entry_price_over":pred.get("entry_price_over"),
             "model_version":pred.get("model_version"),"challenger_total":pred.get("challenger_total"),"luna_effect":pred.get("luna_effect"),"luna_1_1_total":pred.get("luna_1_1_total"),"predictive_std":pred.get("predictive_std"),
             "expected_pace":pred.get("expected_pace"),"expected_margin":pred.get("expected_margin"),
             "home_rest_days":pred.get("home_rest_days"),"away_rest_days":pred.get("away_rest_days"),
             "home_back_to_back":pred.get("home_back_to_back"),"away_back_to_back":pred.get("away_back_to_back")}
        append_once(LEDGER,row,["match_id","window","event_type"])
    return build_report()

def build():
    global SIGMA
    # Use only previously settled observations; shrinkage is computed by calibration_engine.
    try:
        prior=json.loads(BACKTEST.read_text()) if BACKTEST.exists() else {}
        SIGMA=float(prior.get("sigma_shrunk") or 18.5)
        bias=float(prior.get("mean_bias") or 0.0)
        b2b_adjustment=float(prior.get("b2b_residual_difference") or 0.0) if prior.get("b2b_sample_size",0)>=10 and prior.get("rested_sample_size",0)>=10 else 0.0
        readiness=bool((prior.get("readiness") or {}).get("ready"))
        calibration_curve=prior.get("calibration_curve") or []
    except Exception:
        SIGMA=18.5; bias=0.0; b2b_adjustment=0.0; readiness=False; calibration_curve=[]
    now=datetime.now(timezone.utc); start=SEASON_START; end=(now+timedelta(days=1)).strftime("%Y%m%d")  # Tomorrow too, like the intraday refresh.
    src={"espn":{"status":"unavailable"},"polymarket":{"status":"unavailable"}}
    try:
        raw_events, failed_ranges = scoreboard_season(start, end)
        events=extract_events({"events":raw_events})
        src["espn"]={"status":"connected" if not failed_ranges else "partial","events":len(events),
                     "days_requested":(datetime.strptime(end,"%Y%m%d").date()-datetime.strptime(start,"%Y%m%d").date()).days+1,
                     "failed_ranges":failed_ranges,"endpoint":ESPN+"/scoreboard"}
    except Exception as ex:
        events=[];src["espn"]={"status":"error","error":str(ex)[:200]}
    # Build an append-only historical ESPN archive and leakage-safe research report.
    try:
        from walk_forward import run as run_walk_forward
        walk_forward_report = run_walk_forward(events)
        src["walk_forward"] = {"status": walk_forward_report.get("status"), "games_archived": walk_forward_report.get("games_archived")}
    except Exception as ex:
        src["walk_forward"] = {"status": "error", "error": str(ex)[:240]}
    cache={}
    try:
        if CACHE.exists():cache=json.loads(CACHE.read_text())
    except Exception:cache={}
    fresh=False
    try:
        age=(now-datetime.fromisoformat(cache.get("generated_at","1970-01-01T00:00:00+00:00"))).total_seconds()/3600
    except Exception:age=999
    if not cache.get("teams") or cache.get("stats_parser_version")!=STATS_VERSION or age>CACHE_HOURS:
        try:cache=build_team_cache(events,cache);CACHE.write_text(json.dumps(cache,indent=2)+"\n");fresh=True
        except Exception as ex:src["team_stats"]={"status":"error","error":str(ex)[:200]}
    src["team_stats"]={"status":"connected" if cache.get("teams") else "unavailable","teams":len(cache.get("teams",{})),"cache_generated_at":cache.get("generated_at"),"cache_refreshed":fresh}
    markets=[]
    try:
        markets=fetch_polymarket_markets();src["polymarket"]={"status":"connected","markets_scanned":len(markets)}
    except Exception as ex:src["polymarket"]={"status":"error","error":str(ex)[:200]}
    src["venus"]=open_venus(events,now); print("VENUS:",src["venus"])
    games=[]
    for raw_game in events:
        # A malformed or postponed event must not abort the rest of the daily run.
        try:
            g=dict(raw_game)
            g.setdefault("marketLine",None); g.setdefault("overProbability",None)
            g.setdefault("marketName",None); g.setdefault("marketUrl",None)
            g.setdefault("volume",None); g.setdefault("market_id",None); g.setdefault("marketMatched",False)
            # Enforce the exact America/New_York fixture date in the production path.
            m=market_for(markets,g["homeCode"],g["awayCode"],g.get("date"),live=g.get("state")=="in") if markets else None
            if m:g.update({"marketLine":m.get("line"),"overProbability":m.get("over_probability"),"marketName":m.get("question"),"marketUrl":m.get("url"),"volume":m.get("volume"),"market_id":m.get("market_id"),"marketOtherPrices":m.get("other_prices"),"marketMatched":True})
            model=project(g,cache.get("teams",{}),events,cache.get("league_avg_total")) if not g.get("completed") else {"available":False,"reason":"Match déjà terminé."}
            if model.get("available") and g.get("marketLine") is not None:
                probs=mixture_probabilities(model, g["marketLine"])
                raw_probability=(probs["over_prob"]*100 if probs.get("over_prob") is not None else None)
                model["over_probability_normal_pct"]=raw_probability
                model["under_probability_pct"]=(probs["under_prob"]*100 if probs.get("under_prob") is not None else None)
                model["probability_status"]=probs.get("probability_status","UNAVAILABLE")
                if readiness and raw_probability is not None:
                    band=next((b for b in calibration_curve if b.get("observed_rate") is not None and b.get("count",0)>=5 and int(b["range"].split("-")[0])<=raw_probability<int(b["range"].split("-")[1].replace("%",""))),None)
                    if band:
                        model["over_probability_normal_pct"]=round(float(band["observed_rate"])*100,2)
                        model["probability_status"]="empirically_calibrated"
                model["under_probability_normal_pct"]=round(100-model["over_probability_normal_pct"],2)
                model["edge_points"]=round(model["projected_total"]-g["marketLine"],2)
            else:model["probability_status"]="unavailable"
            g["model"]=model
            g["homeBackToBack"]=model.get("home_rest_days")==1 if model.get("home_rest_days") is not None else None
            g["awayBackToBack"]=model.get("away_rest_days")==1 if model.get("away_rest_days") is not None else None
            games.append(g)
        except Exception as ex:
            print("Skipping malformed game",raw_game.get("id","unknown"),str(ex)[:160])
            continue
    drop_postgame_snapshots(SNAPSHOTS)
    report=capture_ledger(games,now)
    thresholds=report.get("edge_thresholds") or {}
    for g in games:
        model=g.get("model",{})
        edge=model.get("edge_points")
        if report.get("readiness",{}).get("ready") and isinstance(edge,(int,float)):
            ae=abs(edge)
            model["tier"]="S-TIER" if ae>=(thresholds.get("s") or 1e9) else ("A-TIER" if ae>=(thresholds.get("a") or 1e9) else ("B-TIER" if ae>=(thresholds.get("b") or 1e9) else None))
        else:model["tier"]="MODE CALIBRATION"
    snapshot={"schema_version":3,"generated_at":now.isoformat(),"timezone":"UTC","sources":src,"games":games,"team_ratings":cache.get("teams",{}),"backtest":report,"model":{"pregame_projection":"venus_2_memory_form_luna","probability":"regulation_overtime_mixture_prior_not_empirically_calibrated","live_pace":"score_extrapolation_only","tier_status":"disabled_until_walk_forward_validation","note":"Probabilité issue du mélange réglementation/OT, prior non calibré empiriquement. Rest days mesurés; effet de fatigue nul tant qu'il n'est pas estimé hors échantillon. Aucun ROI historique sans archive de prix Polymarket."}}
    DATA.mkdir(exist_ok=True);OUT.write_text(json.dumps(snapshot,ensure_ascii=False,indent=2)+"\n")
    print("Feed:",len(games),"games; team cache:",len(cache.get("teams",{})),"teams; model projections:",sum(bool(g.get("model",{}).get("available")) for g in games))
if __name__=="__main__":build()
