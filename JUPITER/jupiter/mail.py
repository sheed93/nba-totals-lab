"""JUPITER's morning e-mail, short on purpose: last night, can we trust it, tonight. The detail is on the site.

Every figure comes from forecasts and choices recorded before the games, and from the settled
box scores. E-mail clients drop flexbox and SVG: tables, bgcolor and short inline styles only.
"""
from __future__ import annotations

import html
import json
from collections import defaultdict
from datetime import timedelta
from zoneinfo import ZoneInfo

from . import coach, intuition, odds, store
from . import teams as team_engine
from . import projection
from .facts import parse_time, season_of

SITE = "https://sheed93.github.io/nba-totals-lab/JUPITER/site/"
SWISS, SOFT, RED, GREEN, INK = ZoneInfo("Europe/Zurich"), "#66748a", "#c0392b", "#127a46", "#161d33"
MONTHS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")
STATS = {"points": "points", "rebounds": "rebonds", "assists": "passes", "three_pointers_made": "tirs à 3 points", "steals": "interceptions", "blocks": "contres",
         "turnovers": "balles perdues", "total": "points au total"}
MOODS = {"calm": "La tranquille", "steady": "La régulière", "balanced": "L'équilibrée", "attack": "L'offensive", "bold": "L'audacieuse"}
TEAMS = coach.NICKNAMES
STALE = timedelta(hours=6)


# ---------- writing ----------

def num(value, digits=1, sign=False):
    return "–" if value is None else f"{value:{'+' if sign else ''}.{digits}f}".replace(".", ",").replace("-", "−")


def share(part, whole):
    return f"{100 * part / whole:.0f} %" if whole else "–"


def many(count, one, plural=None):
    return f"{count} {one if count < 2 else plural or one + 's'}"


def tint(value):
    return GREEN if value >= 0 else RED


def what(pick):
    """The bet in plain words; the side that is backed is always the one named."""
    name, line, over, group = pick["name"], float(pick["line"]), pick["side"] == "over", pick["group"]
    if group in ("winner", "spread") and not over:
        name, line = pick["opponent"], -line
    if group == "winner":
        text = "gagne le match"
    elif group == "spread":
        text = f"écart de {num(line, 1, True)} points"
    else:
        text = f'{"plus" if over else "moins"} de {num(line)} {STATS.get(pick["stat"], "")}'
    return f"<b>{html.escape(name)}</b>", text


# ---------- figures ----------

def choices(settled):
    """COACH's judged choices, one line each: night, chance announced, price paid, result."""
    out = []
    for line, won, value in settled:
        if line["list"] == "CHOICE" and won is not None:
            over = line["side"] == "over"
            out.append(dict(line, night=coach._day(line["tipoff"]), won=won, real=value, price=float(line["cost"]),
                            chance=float(line["coach"]) if over else 1 - float(line["coach"])))
    return sorted(out, key=lambda c: (c["tipoff"], -float(c["edge"]), c["name"]))


def sums(picks):
    count = len(picks)
    return {"count": count, "won": sum(p["won"] for p in picks), "told": sum(p["chance"] for p in picks),
            "gain": 100 * sum(p["won"] / p["price"] - 1 for p in picks) / count if count else None}


def forecasts(lab, team_rows):
    """{night: {"players": {stat: [own error, average error, lines, closer]}, "winners": [right, games], "totals": [own error, games]}}: live forecasts only."""
    nights = defaultdict(lambda: {"players": defaultdict(lambda: [0.0, 0.0, 0, 0]), "winners": [0, 0], "totals": [0.0, 0]})
    if not lab:
        return nights
    names, home, sides = lab["stats"], {}, defaultdict(dict)
    for line in store.latest("teams", team_rows).values():
        home[line["game_id"], line["team"]] = line["is_home"]
    for line in lab["players"]:
        if not line[4]:
            continue
        own, night = line[11] or line[5], nights[lab["games"][line[0]][1]]
        for i, stat in enumerate(names):
            if line[6][i] is None or line[7][i] is None:
                continue
            mine, usual, cell = abs(own[i] - line[7][i]), abs(line[6][i] - line[7][i]), night["players"][stat]
            cell[0] += mine
            cell[1] += usual
            cell[2] += 1
            cell[3] += (mine < usual) + 0.5 * (mine == usual)
    for line in lab["teams"]:
        if line[4]:
            game = lab["games"][line[0]]
            sides[game[0], game[1]][bool(home[game[0], line[1]])] = ((line[8] or line[5])[0], line[7][0], team_engine.MODEL_VERSION if line[8] else projection.MODEL_VERSION)
    for (_, day), both in sides.items():
        if len(both) == 2:
            (h, real_h, model), (a, real_a, _) = both[True], both[False]
            night = nights[day]
            night["winners"][0] += (odds.home_wins(h, a, model) >= 0.5) == (real_h > real_a)
            night["winners"][1] += 1
            night["totals"][0] += abs(h + a - real_h - real_a)
            night["totals"][1] += 1
    return nights


def added(nights):
    """Several nights in one."""
    out = {"players": defaultdict(lambda: [0.0, 0.0, 0, 0]), "winners": [0, 0], "totals": [0.0, 0]}
    for night in nights:
        for stat, cell in night["players"].items():
            out["players"][stat] = [a + b for a, b in zip(out["players"][stat], cell)]
        for key in ("winners", "totals"):
            out[key] = [a + b for a, b in zip(out[key], night[key])]
    return out


def gain_on_average(night, stat="points"):
    """How much smaller JUPITER's error is than the season average's, in percent. Positive is better."""
    own, usual, *_ = night["players"][stat] if stat in night["players"] else (0, 0)
    return 100 * (1 - own / usual) if usual else None


# ---------- page ----------

def block(name, text):
    return f'<h2 style="font-size:17px;margin:26px 0 6px">{name}</h2>{text}'


def line(text):
    return f'<p style="font-size:15px;margin:6px 0">{text}</p>'


def big(items):
    cells = "".join(f'<td align="center" width="{100 // len(items)}%" bgcolor="#f3f6fb" style="padding:12px 2px;border:2px solid #fff"><b style="font-size:24px;color:{color}">{value}</b><br><span style="font-size:12px;color:{SOFT}">{label}</span></td>' for value, label, color in items)
    return f'<table width="100%" cellpadding="0" cellspacing="0"><tr>{cells}</tr></table>'


def named(picks):
    """"Trae Young (9 passes)": who, and what really happened."""
    out = []
    for pick in picks:
        name = what(pick)[0].replace("<b>", "").replace("</b>", "")
        out.append(name if pick["group"] in ("winner", "spread") else f'{name} ({num(pick["real"], 0)}&nbsp;{STATS.get(pick["stat"], "")})')
    return ", ".join(out)


def last_night(picks, night, told, day):
    if not picks and not night["winners"][1]:
        return block("Hier soir", line("Aucun résultat cette nuit."))
    r, tiles = sums(picks), []
    if picks:
        tiles.append((f'{r["won"]}/{r["count"]}', "choix de Coach", tint(r["won"] - r["told"] + 0.5)))
    if night["winners"][1]:
        tiles.append((f'{night["winners"][0]}/{night["winners"][1]}', "vainqueurs trouvés", tint(2 * night["winners"][0] - night["winners"][1])))
    moods = next((n["moods"] for n in told["nights"] if n["day"] == day), {})
    plan = moods.get("balanced")
    if plan and plan["gain"] is not None:
        tiles.append((f'{num(plan["gain"], 0, True)}&nbsp;%', "intuition équilibrée", tint(plan["gain"])))
    text = big(tiles)
    for good, sign, color in ((True, "✓", GREEN), (False, "✗", RED)):
        some = [p for p in picks if p["won"] == good]
        if some:
            text += line(f'<b style="color:{color}">{sign}</b> {named(some)}')
    judged = {k: m["gain"] for k, m in moods.items() if m["gain"] is not None}
    if len(judged) > 1:
        first, final = max(judged, key=judged.get), min(judged, key=judged.get)
        text += line(f"Intuitions : la meilleure est <b>{MOODS[first]}</b> ({num(judged[first], 0, True)}&nbsp;%), la pire <b>{MOODS[final]}</b> ({num(judged[final], 0, True)}&nbsp;%).")
    return block("Hier soir", text)


def trust(picks, nights):
    whole, r, text = sums(picks), added(nights.values()), ""
    if whole["count"]:
        gap = whole["won"] - whole["told"]
        margin = 2 * sum(p["chance"] * (1 - p["chance"]) for p in picks) ** 0.5  # what luck alone can explain
        words = "comme prévu" if abs(gap) <= margin else "mieux que prévu" if gap > 0 else "moins bien que prévu"
        text += line(f'<b>Coach : {share(whole["won"], whole["count"])} de réussite</b> ({whole["won"]} sur {whole["count"]}). Il en annonçait {share(whole["told"], whole["count"])} : {words}.')
    better = gain_on_average(r)
    if better is not None:
        text += line(f'<b>Jupiter : {num(abs(better), 0)}&nbsp;% d\'erreur en {"moins" if better >= 0 else "plus"}</b> que la moyenne de saison, sur les points des joueurs.')
    days = sorted({p["night"] for p in picks})[-7:]
    if len(days) > 1:
        text += line("Coach, nuit par nuit : " + " &nbsp; ".join(f'{d[8:]}.{d[5:7]}&nbsp;<b>{sum(p["won"] for p in picks if p["night"] == d)}/{sum(p["night"] == d for p in picks)}</b>' for d in days))
    goal = next((c for c in coach.CHECKPOINTS if whole["count"] < c), None)
    if goal:
        text += line(f'<span style="color:{SOFT}">Encore {goal - whole["count"]} choix avant un vrai verdict.</span>')
    return block("Peut-on s'y fier ?", text)


def tonight(index, spoken, today, now):
    day = next((d for d in index["days"] if d["day"] == today), None)
    games = [g for g in (day or {}).get("games", []) if g["status"] != "FINAL" and g.get("game") and parse_time(g["tipoff"]) > now]
    if not games:
        return block("Ce soir", line("Aucun match."))
    sure = max(games, key=lambda g: abs(g["game"]["home_wins"] - 0.5))
    h = sure["game"]["home_wins"]
    text = line(f'<b>{many(len(games), "match", "matchs")}</b> à partir de {parse_time(min(g["tipoff"] for g in games)).astimezone(SWISS):%H:%M}. Plus gros favori : <b>{TEAMS[sure["home"] if h >= 0.5 else sure["away"]]}</b>, {100 * max(h, 1 - h):.0f}&nbsp;% contre {TEAMS[sure["away"] if h >= 0.5 else sure["home"]]}.')
    live = next((n for n in (spoken.get("intuitions") or {}).get("live", []) if n["day"] == today), None)
    plan = next((m for m in live["moods"] if m["mood"] == "balanced"), None) if live else None
    if plan and all(parse_time(p["tipoff"]) > now for p in plan["picks"]):
        text += line("L'intuition équilibrée de Coach, et la part à mettre sur chaque pari :") + "".join(line(f'<b>{p["share"]}&nbsp;%</b> {what(p)[0]}, {what(p)[1]}') for p in plan["picks"])
    else:
        text += line("Les paris de Coach arrivent dans la journée, dès que les prix ouvrent.")
    return block("Ce soir", text)


def build(folder, now):
    """(subject, page) for the night that ended this morning."""
    index = json.loads((folder / "site" / "index.json").read_text(encoding="utf-8"))
    spoken, lab = (json.loads(file.read_text(encoding="utf-8")) if file.exists() else {} for file in (folder / "site" / "coach.json", folder / "site" / "lab.json"))
    season = season_of(now)
    players, team_rows = store.load(folder, "players", season), store.load(folder, "teams", season)
    today = coach._day(now.isoformat())
    night = (parse_time(today + "T12:00:00Z") - timedelta(days=1)).date().isoformat()
    picks, nights = choices(coach.settle(coach.load(folder), players, team_rows)), forecasts(lab, team_rows)
    told = intuition.report(folder, players, team_rows, now)
    last, own, local = [p for p in picks if p["night"] == night], nights.get(night) or added([]), now.astimezone(SWISS)
    waiting = [f'{g["away"]} @ {g["home"]}' for d in index["days"] if d["day"] == night for g in d["games"] if g["status"] != "FINAL"]
    r = sums(last)
    headline = f'Coach : {r["won"]} sur {r["count"]}' if last else "Pas de résultat cette nuit"
    subject = f'JUPITER {local:%d.%m} : Coach {r["won"]} sur {r["count"]}, vainqueurs {own["winners"][0]} sur {own["winners"][1]}' if last else f"JUPITER {local:%d.%m} : pas de résultat de Coach cette nuit"
    old = now - parse_time(index["generated_at"]) > STALE
    page = (f'<div style="max-width:520px;margin:auto;font-family:Arial,sans-serif;color:{INK};line-height:1.45"><div style="background:{INK};color:#fff;padding:16px 18px"><span style="font-size:13px;color:#e8c07a">JUPITER, {local.day} {MONTHS[local.month - 1]}</span><br>'
            f'<b style="font-size:26px">{headline}</b></div><div style="padding:0 6px">'
            + (line(f'<b style="color:{RED}">Attention : données anciennes, des résultats peuvent manquer.</b>') if old else "")
            + (line(f'<b>Score pas encore reçu :</b> {", ".join(waiting)}.') if waiting else "")
            + last_night(last, own, told, night) + trust(picks, nights) + tonight(index, spoken, today, now)
            + f'<p style="margin:24px 0 8px"><a href="{SITE}" style="background:{INK};color:#fff;padding:12px 20px;text-decoration:none;font-weight:bold;font-size:15px">Ouvrir Jupiter</a></p>'
            f'<p style="font-size:12px;color:{SOFT};margin-top:20px">Exemple fictif, pas un conseil de pari.</p></div></div>')
    return subject, page
