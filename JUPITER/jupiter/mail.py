"""JUPITER's morning e-mail, short on purpose: last night, can we trust it, tonight. The detail is on the site.

Every figure comes from forecasts and choices recorded before the games, and from the settled
box scores. Gmail removes background colours: morning_mail.py draws the page and sends the picture.
"""
from __future__ import annotations

import html
import json
import math
from collections import defaultdict
from datetime import timedelta
from zoneinfo import ZoneInfo

from . import coach, daily, intuition, odds, store
from . import teams as team_engine
from . import projection
from .facts import parse_time, season_of

SITE = "https://sheed93.github.io/nba-totals-lab/JUPITER/site/"
SWISS = ZoneInfo("Europe/Zurich")
# The colours of the site (site/style.css, site/app.js).
INK, SOFT, LINE, GREEN, RED, OCHRE, PAGE, NIGHT = "#161d33", "#56627a", "#dfe5ee", "#1f7a55", "#a8512f", "#d9a14a", "#f1f4fa", "#2a3047"
COLORS = {"ATL": "#c8102e", "BOS": "#007a33", "BKN": "#2b2b2b", "CHA": "#1d1160", "CHI": "#b3112e", "CLE": "#6f263d", "DAL": "#00538c",
          "DEN": "#0e2240", "DET": "#1d42ba", "GSW": "#1d428a", "HOU": "#ba0c2f", "IND": "#002d62", "LAC": "#12173f", "LAL": "#552583",
          "MEM": "#42588f", "MIA": "#98002e", "MIL": "#00471b", "MIN": "#0c2340", "NOP": "#0c2340", "NYK": "#0061a8", "OKC": "#0072b5",
          "ORL": "#0067a8", "PHI": "#00559b", "PHX": "#3d2280", "POR": "#b81d24", "SAC": "#5a2d81", "SAS": "#4a5358", "TOR": "#b3123a",
          "UTA": "#3b2a6e", "WAS": "#002b5c"}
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


# ---------- page: the look of the site, with tables only ----------

T = '<table width="100%" cellpadding="0" cellspacing="0" style="font-size:14px">'


def card(name, body, dark=False):
    return (f'<div style="background:{INK if dark else "#fff"};color:{"#fff" if dark else INK};border-radius:14px;padding:16px;margin-top:12px">'
            f'<b style="font-size:18px">{name}</b><div style="margin-top:10px">{body}</div></div>')


def bar(part, color, back=LINE, height=8):
    """A bar filled from 0 to 1."""
    width = max(2, min(100, round(100 * part)))
    return f'<div style="background:{back};border-radius:5px;margin:4px 0"><div style="background:{color};border-radius:5px;width:{width}%;height:{height}px"></div></div>'


def tile(code, dark=False):
    return f'<span style="background:{COLORS[code]};color:#fff;border-radius:5px;padding:3px 5px;font-size:11px;font-weight:bold{";border:1px solid #6b7391" if dark else ""}">{code}</span>'


def pairs(cells):
    """Two columns."""
    rows = [cells[i:i + 2] + [""] * (2 - len(cells[i:i + 2])) for i in range(0, len(cells), 2)]
    return T + "".join("<tr>" + "".join(f'<td width="50%" valign="top" style="padding:6px {8 if side == 0 else 0}px 6px {8 if side else 0}px">{c}</td>' for side, c in enumerate(r)) + "</tr>" for r in rows) + "</table>"


def small(text, color=SOFT):
    return f'<span style="font-size:12px;color:{color}">{text}</span>'


def sign(good):
    return f'<b style="color:{GREEN if good else RED}">{"✓" if good else "✗"}</b>'


def summary(picks, winners, plan):
    cells = [(f'{sum(p["won"] for p in picks)}/{len(picks)}', "choix de Coach")] if picks else []
    if winners:
        cells.append((f'{sum(w["found"] for w in winners)}/{len(winners)}', "vainqueurs"))
    if plan and plan["gain"] is not None:
        cells.append((f'{num(plan["gain"], 0, True)}&nbsp;%', "intuition équilibrée"))
    if not cells:
        return card("Hier soir", "Aucun résultat cette nuit.", True)
    body = "<table width=\"100%\" cellpadding=\"0\" cellspacing=\"6\"><tr>" + "".join(
        f'<td width="{100 // len(cells)}%" style="background:{NIGHT};border-radius:10px;padding:12px"><b style="font-size:26px;color:#fff">{value}</b><br>{small(label, "#c6cee0")}</td>' for value, label in cells) + "</tr></table>"
    if picks:  # one square per choice, the good ones first
        body += '<table width="100%" cellpadding="0" cellspacing="3" style="margin-top:6px"><tr>' + "".join(
            f'<td height="12" style="background:{"#3fae7d" if p["won"] else "#c96a45"};border-radius:3px;font-size:0"></td>' for p in sorted(picks, key=lambda p: not p["won"])) + "</tr></table>"
    return card("Hier soir", body, True)


def coach_card(picks):
    """Every choice: what happened against what was needed."""
    if not picks:
        return ""
    cells = []
    for p in sorted(picks, key=lambda p: (not p["won"], -p["chance"])):
        name, text = what(p)
        if p["group"] in ("winner", "spread"):
            cells.append(f'{sign(p["won"])} {name}<br>{small(text)}{bar(1 if p["won"] else 0.5, GREEN if p["won"] else RED)}')
            continue
        line, over = float(p["line"]), p["side"] == "over"
        need = math.ceil(line) if over else math.floor(line)
        goal = f"/ {need} {STATS.get(p['stat'], '')}" if over else f"{STATS.get(p['stat'], '')}, {need} au plus"
        real = f'<b style="color:{INK}">{num(p["real"], 0)}</b>'
        cells.append(f'{sign(p["won"])} {name}<br>{small(f"{real} {goal}")}{bar(p["real"] / max(1, need if over else 2 * need), GREEN if p["won"] else RED)}')
    return card("Les choix de Coach", pairs(cells))


def winners_card(winners):
    if not winners:
        return ""
    cells = []
    for w in winners:
        home, away = (round(v) for v in w["score"])
        cells.append(f'<div style="white-space:nowrap;padding:3px 0">{sign(w["found"])} {tile(w["away"])} {f"<b>{away}</b>" if away > home else away}–{f"<b>{home}</b>" if home > away else home} {tile(w["home"])}</div>')
    return card("Les vainqueurs", pairs(cells))


def mood_card(moods):
    """The five intuitions of the night: bars to the right for a gain, to the left for a loss."""
    judged = [(MOODS[k], m["gain"]) for k, m in moods.items() if m["gain"] is not None]
    if not judged:
        return ""
    most, rows = max(1, *(abs(g) for _, g in judged)), []
    for name, gain in judged:
        wide = max(2, round(100 * abs(gain) / most))
        fill = f'<div style="background:{tint(gain)};width:{wide}%;height:10px;border-radius:5px{"" if gain >= 0 else ";margin-left:auto"}"></div>'
        rows.append(f'<tr><td width="100" height="28">{name}</td><td width="28%" style="border-right:2px solid {LINE}">{fill if gain < 0 else ""}</td><td>{fill if gain >= 0 else ""}</td><td width="62" align="right"><b style="color:{tint(gain)}">{num(gain, 0, True)}&nbsp;%</b></td></tr>')
    return card("Les cinq intuitions", T + "".join(rows) + "</table>")


BETS = {"props": "Joueurs", "defense": "Interceptions, contres", "team": "Points d'équipe", "total": "Total du match", "winner": "Vainqueur", "spread": "Écart"}


def figures(night):
    """(forecast figures checked, closer than the season average) for players and teams together."""
    kinds = night["forecasts"].values()
    return sum(k["figures"] for k in kinds), sum(k["closer"] for k in kinds)


def whole_card(night, title, detail=True):
    """Everything JUPITER said (jupiter/daily.py), not only what COACH picked."""
    if not night or not figures(night)[0]:
        return ""
    count, closer = figures(night)
    bets = night["market"]["all"]

    def rows(lines):
        return T + "".join(f'<tr><td width="150" height="26">{name}</td><td>{bar(good / total, OCHRE)}</td><td width="78" align="right"><b>{good}</b> / {total}</td></tr>' for name, good, total in lines) + "</table>"
    body = f'<b style="font-size:20px">{count} chiffres prévus</b><br>{closer} plus justes que la moyenne ({share(closer, count).replace(" ", "&nbsp;")})'
    if detail:
        body += rows([(STATS[k].capitalize(), s["closer"], s["figures"]) for k, s in night["forecasts"]["player"]["stats"].items()] + [("Équipes, tout", night["forecasts"]["team"]["closer"], night["forecasts"]["team"]["figures"])])
    if bets:
        body += (f'<div style="margin-top:14px"><b style="font-size:20px">{many(bets["lines"], "pari possible", "paris possibles")}</b><br>{many(bets["won"], "gagné")} ({share(bets["won"], bets["lines"])}). '
                 f'Il en fallait {100 * bets["price"]:.0f} % pour ne rien perdre.</div>')
        if detail:
            body += rows([(BETS[k], b["won"], b["lines"]) for k, b in night["market"]["groups"].items()])
    return card(title, body)


def whole_words(night):
    if not night or not figures(night)[0]:
        return ""
    count, closer = figures(night)
    bets = night["market"]["all"]
    return f"Tout Jupiter : {closer} chiffres sur {count} plus justes que la moyenne" + (f', {bets["won"]} paris gagnés sur {bets["lines"]}.' if bets else ".")


def trust(picks, nights):
    whole, r, body = sums(picks), added(nights.values()), ""

    def versus(name, first, second):
        """Two bars, the second one is the reference."""
        most = max(first[1], second[1]) or 1
        return f'<div style="margin-bottom:12px"><b>{name}</b>' + T + "".join(
            f'<tr><td width="92">{small(label)}</td><td>{bar(value / most, color)}</td><td width="48" align="right"><b>{text}</b></td></tr>' for (label, value, text), color in ((first, OCHRE), (second, "#aeb8cf"))) + "</table></div>"

    if whole["count"]:
        body += versus("Coach, choix réussis", ("Réalité", whole["won"], share(whole["won"], whole["count"])), ("Annoncé", whole["told"], share(whole["told"], whole["count"])))
    if "points" in r["players"]:
        own, usual, count, _ = r["players"]["points"]
        body += versus("Erreur par joueur, en points", ("Jupiter", own, num(own / count)), ("Sa moyenne", usual, num(usual / count)))
    days = sorted({p["night"] for p in picks})[-10:]
    if len(days) > 1:
        columns = []
        for d in days:
            own = [p for p in picks if p["night"] == d]
            rate = sum(p["won"] for p in own) / len(own)
            columns.append(f'<td align="center" valign="bottom" height="86" style="padding:0 3px">{small(f"{100 * rate:.0f}")}<div style="background:{OCHRE};border-radius:4px 4px 0 0;height:{max(3, round(60 * rate))}px;max-width:34px"></div>{small(d[8:] + "." + d[5:7])}</td>')
        body += f"<b>Coach, nuit par nuit</b> {small('% réussis')}{T}<tr>{''.join(columns)}</tr></table><br>"
    goal = next((c for c in coach.CHECKPOINTS if whole["count"] < c), None)
    if goal:
        body += f'<b>Avant un vrai verdict</b>{T}<tr><td>{bar(whole["count"] / goal, INK)}</td><td width="72" align="right"><b>{whole["count"]}</b> / {goal}</td></tr></table>'
    return card("Peut-on s'y fier ?", body) if body else ""


def favourites(games):
    """One row per game: the bar shows who should win."""
    rows = []
    for g in games:
        h = round(100 * g["game"]["home_wins"])
        rows.append(f'<tr><td width="92" height="30">{tile(g["away"], True)} {100 - h}&nbsp;%</td><td><table width="100%" cellpadding="0" cellspacing="0"><tr><td width="{100 - h}%" height="8" style="background:{OCHRE if h < 50 else "#4a5270"};border-radius:5px 0 0 5px;font-size:0"></td>'
                    f'<td style="background:{OCHRE if h >= 50 else "#4a5270"};border-radius:0 5px 5px 0;font-size:0"></td></tr></table></td><td width="92" align="right">{h}&nbsp;% {tile(g["home"], True)}</td></tr>')
    return rows


def coming(index, today, now):
    day = next((d for d in index["days"] if d["day"] == today), None)
    return [g for g in (day or {}).get("games", []) if g["status"] != "FINAL" and g.get("game") and parse_time(g["tipoff"]) > now]


def open_moods(spoken, today, now):
    """The intuitions of tonight whose games have not started."""
    live = next((n for n in (spoken.get("intuitions") or {}).get("live", []) if n["day"] == today), None)
    return [m for m in (live or {"moods": []})["moods"] if all(parse_time(p["tipoff"]) > now for p in m["picks"])]


def tonight(index, spoken, today, now):
    games = coming(index, today, now)
    if not games:
        return card("Ce soir", "Aucun match.", True)
    rows = favourites(sorted(games, key=lambda g: -abs(g["game"]["home_wins"] - 0.5))[:4])
    first = min(parse_time(g["tipoff"]) for g in games).astimezone(SWISS)
    body = small(f'{many(len(games), "match", "matchs")}, dès {first:%H:%M}. {"Les plus gros favoris :" if len(games) > 4 else "Chances de gagner :"}', "#c6cee0") + T.replace("font-size:14px", "font-size:14px;color:#fff;margin-top:6px") + "".join(rows) + "</table>"
    moods = open_moods(spoken, today, now)
    return card("Ce soir", body, True) + (compare(moods) + "".join(plan_card(m) for m in moods) if moods else card("Les intuitions du Coach", "Les prix de ce soir ne sont pas encore ouverts : les intuitions arrivent dans le mail de 19h."))


WARN = '<div style="background:#f6e7c8;border-left:4px solid #d9a14a;padding:10px 14px;margin-top:12px;font-size:14px">{}</div>'


def frame(local, cards):
    """The header of the site, the cards, the button."""
    logo = "".join(f'<div style="background:{color};height:{height}px"></div>' for color, height in (("#2c5aa0", 5), ("#ecd9b4", 5), ("#d9a14a", 6), ("#f6ecd6", 4), ("#a8512f", 5), ("#ecd9b4", 4), ("#2c5aa0", 5)))
    return (f'<div style="background:{PAGE};padding:14px 10px;font-family:Archivo,Inter,system-ui,sans-serif;color:{INK};line-height:1.4"><div style="max-width:520px;margin:auto">'
            f'<table width="100%" cellpadding="0" cellspacing="0"><tr><td width="44"><div style="width:34px;height:34px;border-radius:17px;overflow:hidden">{logo}</div></td><td><b style="font-size:22px">Jupiter</b></td>'
            f'<td align="right">{small(f"{local.day} {MONTHS[local.month - 1]}")}</td></tr></table>{cards}'
            f'<div style="text-align:center;margin:18px 0 10px"><a style="background:{INK};color:#fff;border-radius:10px;padding:13px 26px;font-weight:bold;font-size:15px;display:inline-block">Ouvrir Jupiter</a></div>'
            f'<div style="text-align:center">{small("Exemple fictif, pas un conseil de pari.")}</div></div></div>')


# ---------- the evening: the five intuitions before the games ----------

TINTS = {"calm": "#2c5aa0", "steady": "#1f7a55", "balanced": "#d9a14a", "attack": "#a8512f", "bold": "#7a4a9c"}
GOALS = {"calm": "Perd le moins un mauvais soir", "steady": "Finit gagnante le plus souvent", "balanced": "Le meilleur compromis gain et risque", "attack": "Vise un gros gain moyen", "bold": "Gros gain possible, peut tout perdre"}


def compare(moods):
    """The five side by side, the best of each column in green."""
    best = {key: max(m[key] for m in moods) for key in ("mean", "ahead", "good", "bad")}
    head = "".join(f'<td align="right" valign="bottom" width="17%" style="line-height:1.2;padding:0 0 4px 6px">{small(name)}</td>' for name in ("Gain moyen", "Finit gagnante", "Bon soir", "Mauvais soir"))
    rows = []
    for m in moods:
        cells = "".join(f'<td align="right"><b style="color:{GREEN if m[key] == best[key] else INK}">{text}</b></td>' for key, text in (
            ("mean", f'{num(m["mean"], 0, True)}&nbsp;%'), ("ahead", f'{100 * m["ahead"]:.0f}&nbsp;%'), ("good", f'{num(m["good"], 0, True)}&nbsp;%'), ("bad", f'{num(m["bad"], 0, True)}&nbsp;%')))
        rows.append(f'<tr><td height="30" style="border-top:1px solid {LINE}"><span style="display:inline-block;width:10px;height:10px;border-radius:5px;background:{TINTS[m["mood"]]};margin-right:7px"></span>{MOODS[m["mood"]]}</td>{cells.replace("<td ", f"<td style={chr(34)}border-top:1px solid {LINE}{chr(34)} ")}</tr>')
    return card("Laquelle choisir ?", f'{T}<tr><td></td>{head}</tr>{"".join(rows)}</table>')


def plan_card(mood):
    most = max(p["share"] for p in mood["picks"])
    cells = [f'<b style="font-size:17px">{p["share"]}&nbsp;%</b> {what(p)[0]}<br>{small(f"{what(p)[1]}<br>{100 * p["chance"]:.0f}&nbsp;% de chance")}{bar(p["share"] / most, TINTS[mood["mood"]])}' for p in mood["picks"]]
    return (f'<div style="background:#fff;border-radius:14px;border-top:5px solid {TINTS[mood["mood"]]};padding:13px 16px;margin-top:12px"><b style="font-size:18px">{MOODS[mood["mood"]]}</b> {small(many(len(cells), "pari"))}'
            f'<br>{small(GOALS[mood["mood"]])}<div style="margin-top:6px">{pairs(cells)}</div></div>')


def evening(folder, now):
    """(subject, page to draw, news in words) before tonight's games."""
    index, spoken = (json.loads((folder / "site" / name).read_text(encoding="utf-8")) for name in ("index.json", "coach.json"))
    local, today = now.astimezone(SWISS), coach._day(now.isoformat())
    games = coming(index, today, now)
    if not games:
        return f"JUPITER SOIR {local:%d.%m} : aucun match", frame(local, card("Ce soir", "Aucun match à venir.", True)), "Aucun match à venir ce soir."
    first = min(parse_time(g["tipoff"]) for g in games).astimezone(SWISS)
    moods = open_moods(spoken, today, now)
    old = now - parse_time(index["generated_at"]) > timedelta(hours=2)
    cells = [(len(games), "match" if len(games) == 1 else "matchs"), (f"{first:%H:%M}", "premier match"), (len(moods), "intuition" if len(moods) < 2 else "intuitions")]
    top = '<table width="100%" cellpadding="0" cellspacing="6"><tr>' + "".join(
        f'<td width="33%" style="background:{NIGHT};border-radius:10px;padding:12px"><b style="font-size:26px;color:#fff">{value}</b><br>{small(label, "#c6cee0")}</td>' for value, label in cells) + "</tr></table>"
    file = folder / "site" / "daily.json"
    full = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {"nights": [], "all": None}
    absent = [(g, g["luna"]["out"]) for g in games if (g.get("luna") or {}).get("out")]
    rows = "".join(f'<tr><td height="32" width="104" valign="top" style="padding-top:7px">{tile(g["away"])} {tile(g["home"])}</td><td style="padding-top:7px">{html.escape(", ".join(out))}</td></tr>' for g, out in absent)
    page = frame(local, (WARN.format("<b>Attention, données anciennes</b> : les prix ont pu bouger.") if old else "") + card("Ce soir", top, True)
                 + (compare(moods) + "".join(plan_card(m) for m in moods) if moods else card("Les intuitions du Coach", "Pas encore de pari soutenu par l'expérience : les prix de ce soir ne sont pas tous ouverts. La page Coach se met à jour jusqu'aux matchs."))
                 + card("Qui devrait gagner ?", T.replace("font-size:14px", "font-size:14px;color:#fff") + "".join(favourites(sorted(games, key=lambda g: g["tipoff"]))) + "</table>", True)
                 + (card("Absents qui comptent", f"{T}{rows}</table>") if rows else "")
                 + whole_card(full["all"], f'Tout Jupiter jusqu\'ici, {many(len(full["nights"]), "soirée")}', False))
    words = f'{many(len(games), "match", "matchs")} ce soir, dès {first:%H:%M}. ' + (f'{many(len(moods), "intuition")} du Coach.' if moods else "Les intuitions du Coach ne sont pas encore prêtes.") + (" Attention, données anciennes." if old else "")
    return f'JUPITER SOIR {local:%d.%m} : {many(len(games), "match", "matchs")}, {many(len(moods), "intuition")} du Coach', page, words


def next_ultimate(folder, now):
    """The night whose ultimate intuition is due: the first one with no game started yet."""
    file = folder / "site" / "ultimate.json"
    told = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {"live": []}
    return next((n for n in told["live"] if parse_time(n["first"]) > now), None)


def ultimate_time(folder, now):
    """When its e-mail leaves: 45 minutes before the first game."""
    night = next_ultimate(folder, now)
    return parse_time(night["first"]) - timedelta(minutes=45) if night else None


def ultimate(folder, now):
    """(subject, page to draw, news in words): the ultimate intuition, once it is locked."""
    subject, local, night = "JUPITER - L'ultime", now.astimezone(SWISS), next_ultimate(folder, now)
    if not night:
        return subject, frame(local, card("L'ultime", "Aucun match à venir.", True)), "Aucun match à venir."
    first, shut = parse_time(night["first"]).astimezone(SWISS), parse_time(night["lock"]).astimezone(SWISS)
    locked, picks, passes = now >= shut, night["picks"], night["slots"]
    late = locked and passes and parse_time(night["last_pass"]) < shut - timedelta(minutes=20)
    cells = [(f"{first:%H:%M}", "premier match"), (passes, "calcul" if passes < 2 else "calculs"), (len(picks), "pari" if len(picks) < 2 else "paris")]
    top = '<table width="100%" cellpadding="0" cellspacing="6"><tr>' + "".join(
        f'<td width="33%" style="background:{NIGHT};border-radius:10px;padding:12px"><b style="font-size:26px;color:#fff">{value}</b><br>{small(label, "#c6cee0")}</td>' for value, label in cells) + "</tr></table>"
    body = "" if locked else WARN.format(f"<b>Pas encore bloquée</b> : elle peut changer jusqu'à {shut:%H:%M}.")
    if late:
        body += WARN.format(f'<b>Derniers calculs à {parse_time(night["last_pass"]).astimezone(SWISS):%H:%M}</b> : les prix ont pu bouger depuis.')
    body += card("L'ultime", top, True)
    if picks:
        rows = "".join(f'<tr><td style="padding:10px 0;border-top:1px solid {LINE}">{what(p)[0]}<br>{small(f"{what(p)[1]}<br>{100 * p['chance']:.0f}&nbsp;% de chance, vu dans {100 * p['seen'] / p['slots']:.0f}&nbsp;% des calculs<br>match à {parse_time(p['tipoff']).astimezone(SWISS):%H:%M}")}</td>'
                       f'<td width="120" align="right" style="border-top:1px solid {LINE}"><b style="font-size:22px">{p["share"]}&nbsp;%</b>{bar(p["share"] / max(q["share"] for q in picks), OCHRE)}</td></tr>' for p in picks)
        body += card("Les meilleurs des meilleurs", f"{T}{rows}</table>")
        body += card("Ce que ça peut donner", T + "".join(f'<tr><td height="28">{name}</td><td align="right"><b>{text}</b></td></tr>' for name, text in (
            ("Gain moyen annoncé", f'{num(night["mean"], 0, True)}&nbsp;%'), ("Finit gagnante", f'{100 * night["ahead"]:.0f}&nbsp;%'), ("Bon soir", f'{num(night["good"], 0, True)}&nbsp;%'), ("Mauvais soir", f'{num(night["bad"], 0, True)}&nbsp;%'))) + "</table>" + small("À l'essai : rien ne prouve encore qu'elle fait mieux que les cinq autres."))
        words = "L'ultime " + ("est bloquée" if locked else "n'est pas encore bloquée") + f' : {many(len(picks), "pari")}, choisis sur {many(passes, "calcul")}. Premier match à {first:%H:%M}.'
    else:
        text = f"Aucun pronostic n'est revenu assez souvent sur {many(passes, 'calcul')}." if passes else "Aucun calcul n'a pu être fait pour cette soirée."
        body += card("Pas d'ultime ce soir" if locked else "Rien d'assez régulier pour l'instant", text + " Mieux vaut rien qu'un mauvais choix.")
        words = ("Pas d'ultime ce soir. " if locked else "L'ultime n'est pas encore bloquée. ") + text
    return subject, frame(local, body), words + (" Attention, les derniers calculs datent un peu." if late else "")


def build(folder, now):
    """(subject, page to draw, news in words) for the night that ended this morning."""
    index = json.loads((folder / "site" / "index.json").read_text(encoding="utf-8"))
    spoken, lab = (json.loads(file.read_text(encoding="utf-8")) if file.exists() else {} for file in (folder / "site" / "coach.json", folder / "site" / "lab.json"))
    season = season_of(now)
    players, team_rows = store.load(folder, "players", season), store.load(folder, "teams", season)
    today = coach._day(now.isoformat())
    night = (parse_time(today + "T12:00:00Z") - timedelta(days=1)).date().isoformat()
    picks, nights = choices(coach.settle(coach.load(folder), players, team_rows)), forecasts(lab, team_rows)
    told, full = intuition.report(folder, players, team_rows, now), daily.report(folder, players, team_rows, now)
    whole = next((n for n in full["nights"] if n["day"] == night), None)
    last, own, local = [p for p in picks if p["night"] == night], nights.get(night) or added([]), now.astimezone(SWISS)
    waiting = [f'{g["away"]} @ {g["home"]}' for d in index["days"] if d["day"] == night for g in d["games"] if g["status"] != "FINAL"]
    r, moods = sums(last), next((n["moods"] for n in told["nights"] if n["day"] == night), {})
    winners = [{"home": g["home"], "away": g["away"], "score": g["score"], "found": (g["game"]["home_wins"] >= 0.5) == (g["score"][0] > g["score"][1])}
               for d in index["days"] if d["day"] == night for g in d["games"] if g["status"] == "FINAL" and g.get("game") and g.get("score") and not g.get("recomputed")]
    subject = f'JUPITER {local:%d.%m} : Coach {r["won"]} sur {r["count"]}' if last else f"JUPITER {local:%d.%m} : pas de résultat de Coach cette nuit"
    if last and winners:
        subject += f', vainqueurs {sum(w["found"] for w in winners)} sur {len(winners)}'
    old = now - parse_time(index["generated_at"]) > STALE
    page = frame(local, (WARN.format("<b>Attention, données anciennes</b> : des résultats peuvent manquer.") if old else "") + (WARN.format(f'<b>Score pas encore reçu</b> : {", ".join(waiting)}.') if waiting else "")
                 + summary(last, winners, moods.get("balanced")) + coach_card(last) + winners_card(winners) + whole_card(whole, "Tout Jupiter, hier soir") + (whole_card(full["all"], f'Tout Jupiter, {len(full["nights"])} soirées', False) if len(full["nights"]) > 1 else "") + mood_card(moods) + trust(picks, nights) + tonight(index, spoken, today, now))
    words = [headline_of(last, winners)] + ([whole_words(whole)] if whole_words(whole) else [])
    if old:
        words.append("Attention, données anciennes : des résultats peuvent manquer.")
    if waiting:
        words.append(f'Score pas encore reçu : {", ".join(waiting)}.')
    return subject, page, " ".join(words)


def headline_of(picks, winners):
    if not picks and not winners:
        return "Aucun résultat cette nuit."
    said = [f'Coach : {sum(p["won"] for p in picks)} choix réussis sur {len(picks)}.'] if picks else []
    return " ".join(said + ([f'Jupiter : {sum(w["found"] for w in winners)} vainqueurs trouvés sur {len(winners)}.'] if winners else []))


def body(words):
    """The picture (first inline attachment) links to the site; the words stay readable without it."""
    return (f'<a href="{SITE}"><img src="cid:att0" alt="{html.escape(words)}" width="100%" style="display:block;max-width:560px;margin:auto"></a>'
            f'<p style="text-align:center;font-family:Arial,sans-serif;font-size:15px"><a href="{SITE}">Ouvrir Jupiter</a></p>')
