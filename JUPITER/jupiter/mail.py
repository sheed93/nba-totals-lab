"""JUPITER's morning e-mail: was COACH right last night, how did JUPITER do, how the project evolves, then tonight.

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
NIGHTS = 14                 # nights shown one by one in the evolution
STALE = timedelta(hours=6)


# ---------- writing ----------

def num(value, digits=1, sign=False):
    return "–" if value is None else f"{value:{'+' if sign else ''}.{digits}f}".replace(".", ",").replace("-", "−")


def share(part, whole):
    return f"{100 * part / whole:.0f} %" if whole else "–"


def many(count, one, plural=None):
    return f"{count} {one if count < 2 else plural or one + 's'}"


def row(cells, tag="td"):
    first, *others = cells
    return f'<tr align="right" style="border-bottom:1px solid #e4e9f1"><{tag} align="left">{first}</{tag}>' + "".join(f"<{tag}>{c}</{tag}>" for c in others) + "</tr>"


def table(rows):
    return f'<table width="100%" cellpadding="6" style="border-collapse:collapse;font-size:13px">{"".join(rows)}</table>'


def small(text):
    return f'<span style="font-size:11px;color:{SOFT}">{text}</span>'


def title(text, note=""):
    return f'<h2 style="font-size:18px;margin:28px 0 4px">{text}</h2>' + (f'<p style="font-size:12px;color:{SOFT};margin:0 0 8px">{note}</p>' if note else "")


def said(text):
    return f'<p style="font-size:13px">{text}</p>'


def tiles(items):
    cells = "".join(f'<td width="{100 // len(items)}%" align="center" bgcolor="#f3f6fb" style="padding:12px 2px;border:2px solid #fff"><b style="font-size:20px;color:{color}">{value}</b><br>{small(label)}</td>'
                    for value, label, color in items)
    return f'<table width="100%" cellpadding="0" cellspacing="0" style="margin:8px 0"><tr>{cells}</tr></table>'


def tint(value):
    return GREEN if value >= 0 else RED


def colored(value, digits=0, unit=" %"):
    if value is None:
        return "–"
    if abs(value) < 0.5 / 10 ** digits:
        return "égal" if unit == " %" else "0"
    return f'<b style="color:{tint(value)}">{num(value, digits, True)}{unit.replace(" ", "&nbsp;")}</b>'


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


# ---------- sections ----------

def coach_section(tonight, whole):
    if not tonight:
        return title("Coach a-t-il eu raison ?") + said("Aucun choix de Coach jugé cette nuit.")
    r = sums(tonight)
    lines = [row(["Choix", "Réel", "Chance annoncée", "Résultat"], "th")]
    for pick in tonight:
        name, text = what(pick)
        real = num(pick["real"], 0, pick["group"] in ("winner", "spread"))
        lines.append(row([f"{name}<br>{small(text)}", f"<b>{real}</b>", f'{100 * pick["chance"]:.0f} %', f'<b style="color:{GREEN}">✓&nbsp;Réussi</b>' if pick["won"] else f'<b style="color:{RED}">✗&nbsp;Faux</b>']))
    gap = r["won"] - r["told"]
    words = "comme prévu" if abs(gap) < 1 else "mieux que prévu" if gap > 0 else "moins bien que prévu"
    return (title("Coach a-t-il eu raison ?", "Ses choix enregistrés avant les matchs, face au résultat. Le gain est fictif : la même mise sur chaque choix, frais compris.")
            + tiles([(f'{r["won"]}&nbsp;sur&nbsp;{r["count"]}', "réussis", GREEN), (share(r["won"], r["count"]), "de réussite", INK), (num(r["told"]), "réussites attendues", INK), (f'{num(r["gain"], 0, True)} %', "gain par mise égale", tint(r["gain"]))])
            + said(f'Avec ses propres chances, Coach attendait {num(r["told"])} réussites sur {r["count"]} : c\'est <b>{words}</b>.') + table(lines))


def mood_section(told, night):
    today, rows = next((n for n in told["nights"] if n["day"] == night), None), []
    for mood, name in MOODS.items():
        score, last = told["score"].get(mood), (today or {"moods": {}})["moods"].get(mood)
        if not score and not last:
            continue
        done = last and last["gain"] is not None
        rows.append(row([name, f'{last["won"]}&nbsp;sur&nbsp;{last["bets"]}' if done else "–", colored(last["gain"]) if done else small("en attente" if last else "–"),
                         f'{score["ahead"]}&nbsp;sur&nbsp;{score["nights"]}' if score else "–", colored(score["total"]) if score else "–"]))
    if not rows:
        return title("Les cinq intuitions") + said("Pas encore de soirée jugée : elles sont enregistrées depuis le 31 décembre.")
    return title("Les cinq intuitions", "En pourcentage de la somme, fictive, jouée chaque soir. Total : tous les soirs additionnés.") + table([row(["", "Paris réussis", "Cette nuit", "Soirs gagnants", "Total"], "th")] + rows)


def jupiter_section(night, whole):
    if not night["winners"][1] and not night["players"]:
        return title("Les prévisions de Jupiter") + said("Aucune prévision jugée cette nuit.")
    rows = [row(["Joueurs", "Erreur Jupiter", "Moyenne de saison", "Jupiter fait", "Depuis le début"], "th")]
    for stat, name in STATS.items():
        if stat not in night["players"]:
            continue
        own, usual, count, _ = night["players"][stat]
        better, ever = gain_on_average(night, stat), gain_on_average(whole, stat)
        rows.append(row([name.capitalize(), num(own / count, 2), num(usual / count, 2), colored(better), colored(ever)]))
    right, games = night["winners"]
    own, usual, count, closer = night["players"]["points"] if "points" in night["players"] else (0, 0, 0, 0)
    return (title("Les prévisions de Jupiter", "Toutes les statistiques des joueurs, face à une méthode simple : prendre leur moyenne de saison. En vert, Jupiter se trompe moins.")
            + tiles([(f"{right} sur {games}", "vainqueurs trouvés", GREEN if right * 2 >= games else RED), (num(own / count if count else None), "points d'erreur par joueur", INK),
                     (share(closer, count), "joueurs mieux vus que leur moyenne", INK), (num(night["totals"][0] / night["totals"][1] if night["totals"][1] else None), "points d'erreur sur le total", INK)])
            + table(rows))


def evolution_section(picks, nights, told, evaluation, now):
    whole = sums(picks)
    out = title("L'évolution du projet", "Depuis la première prévision enregistrée. Le total cumulé dit si Jupiter devient fiable.")
    r = added(nights.values())
    out += tiles([(f'{whole["won"]}&nbsp;sur&nbsp;{whole["count"]}', "choix de Coach réussis", INK), (f'{num(whole["gain"], 0, True)} %' if whole["count"] else "–", "gain par mise égale", tint(whole["gain"] or 0)),
                  (f'{r["winners"][0]}&nbsp;sur&nbsp;{r["winners"][1]}', "vainqueurs trouvés", INK), (f'{num(gain_on_average(r), 1, True)} %' if gain_on_average(r) is not None else "–", "sur les points, face à la moyenne", tint(gain_on_average(r) or 0))])
    days, done, rows = sorted({p["night"] for p in picks} | set(nights)), [], []
    for day in days:
        own = [p for p in picks if p["night"] == day]
        done += own
        so_far, night = sums(done), nights.get(day)
        better = gain_on_average(night) if night else None
        rows.append(row([f"{day[8:]}.{day[5:7]}", f'{sum(p["won"] for p in own)}&nbsp;sur&nbsp;{len(own)}' if own else "–", f'<b>{share(so_far["won"], so_far["count"])}</b>',
                         f'{night["winners"][0]}&nbsp;sur&nbsp;{night["winners"][1]}' if night and night["winners"][1] else "–", colored(better) if better is not None else "–"]))
    out += table([row(["Nuit", "Coach", "Coach, cumul", "Vainqueurs", "Points, face à la moyenne"], "th")] + rows[-NIGHTS:])
    judged = max([0] + [s["nights"] for s in told["score"].values() if s])
    goals = [("Choix de Coach", whole["count"], coach.CHECKPOINTS), ("Matchs, Jupiter avec LUNA", (evaluation.get("comparison") or {}).get("games", 0), (400, 700)), ("Soirées d'intuitions", judged, intuition.CHECKPOINTS)]
    bars = []
    for name, count, (first, second) in goals:
        goal = first if count < first else second
        full = min(100, round(100 * count / goal))
        bar = f'<table width="100%" cellpadding="0" cellspacing="0"><tr>' + (f'<td width="{max(1, full)}%" bgcolor="#d9a14a" height="8" style="font-size:0">&nbsp;</td>' if count else "") + (f'<td bgcolor="#e4e9f1" height="8" style="font-size:0">&nbsp;</td>' if full < 100 else "") + "</tr></table>"
        bars.append(f'<tr><td width="45%">{name}</td><td>{bar}</td><td align="right" width="80"><b>{count}</b> / {goal}</td></tr>')
    said_ = ""
    if whole["count"]:
        said_ = f'Coach a réussi {whole["won"]} choix, il en attendait {num(whole["told"])}. '
    said_ += "Trop tôt pour conclure : on ne juge qu'aux paliers ci-dessus, fixés à l'avance." if whole["count"] < coach.CHECKPOINTS[0] else "Le premier palier est passé : le verdict est sur la page Coach."
    return out + '<h3 style="font-size:15px;margin:20px 0 4px">Peut-on s\'y fier ?</h3>' + f'<table width="100%" cellpadding="6" style="font-size:13px">{"".join(bars)}</table>' + said(said_)


def tonight_section(index, spoken, today, now):
    day = next((d for d in index["days"] if d["day"] == today), None)
    games = [g for g in (day or {}).get("games", []) if g["status"] != "FINAL" and g.get("game") and parse_time(g["tipoff"]) > now]
    if not games:
        return title("Ce soir") + said("Aucun match programmé.")
    rows = [row(["Match", "Score prévu", "Favori"], "th")]
    for g in games:
        h = g["game"]["home_wins"]
        rows.append(row([f'<b>{g["away"]} @ {g["home"]}</b> {small(format(parse_time(g["tipoff"]).astimezone(SWISS), "%H:%M"))}', f'{g["points"][1]:.0f}–{g["points"][0]:.0f}',
                         f'<b>{g["home"] if h >= 0.5 else g["away"]}</b> {100 * max(h, 1 - h):.0f} %']))
    live = next((n for n in (spoken.get("intuitions") or {}).get("live", []) if n["day"] == today), None)
    plan = next((m for m in live["moods"] if m["mood"] == "balanced"), None) if live else None
    out = title("Ce soir") + table(rows)
    if plan and all(parse_time(p["tipoff"]) > now for p in plan["picks"]):
        lines = [row([" ".join((what(p)[0], small(what(p)[1]))), f'{100 * p["chance"]:.0f} %', f'<b>{p["share"]} %</b>']) for p in plan["picks"]]
        out += '<h3 style="font-size:15px;margin:20px 0 0">L\'intuition équilibrée du moment</h3>' + table([row(["Pari", "Chance", "Part de la somme"], "th")] + lines)
    return out + said("Les prix ouvrent pendant la journée : la page Coach évolue jusqu'au premier match.")


def build(folder, now):
    """(subject, page) for the night that ended this morning."""
    index = json.loads((folder / "site" / "index.json").read_text(encoding="utf-8"))
    spoken, lab, evaluation = (json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
                               for file in (folder / "site" / "coach.json", folder / "site" / "lab.json", folder / "evaluation.json"))
    season = season_of(now)
    players, team_rows = store.load(folder, "players", season), store.load(folder, "teams", season)
    today = coach._day(now.isoformat())
    night = (parse_time(today + "T12:00:00Z") - timedelta(days=1)).date().isoformat()
    picks, nights = choices(coach.settle(coach.load(folder), players, team_rows)), forecasts(lab, team_rows)
    told = intuition.report(folder, players, team_rows, now)
    last, own, whole, local = [p for p in picks if p["night"] == night], nights.get(night) or added([]), sums(picks), now.astimezone(SWISS)
    waiting = [f'{g["away"]} @ {g["home"]}' for d in index["days"] if d["day"] == night for g in d["games"] if g["status"] != "FINAL"]
    r = sums(last)
    headline = f'Coach : {many(r["won"], "réussi")} sur {r["count"]} cette nuit' if last else "Aucun choix de Coach jugé cette nuit"
    subject = f'JUPITER {local:%d.%m} : Coach {r["won"]} sur {r["count"]}, vainqueurs {own["winners"][0]} sur {own["winners"][1]}, total Coach {share(whole["won"], whole["count"])}' if last \
        else f'JUPITER {local:%d.%m} : pas de résultat de Coach cette nuit, total {whole["won"]} sur {whole["count"]}'
    old = now - parse_time(index["generated_at"]) > STALE
    page = (f'<table align="center" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;margin:auto;font-family:Arial,sans-serif;color:{INK};line-height:1.4">'
            f'<tr><td bgcolor="{INK}" style="padding:18px;color:#fff"><span style="font-size:12px;color:#e8c07a">JUPITER, {local.day} {MONTHS[local.month - 1]} {local.year}</span><br><b style="font-size:23px">{headline}</b><br>'
            f'<span style="font-size:14px;color:#cfd6e6">{"Jupiter a trouvé " + many(own["winners"][0], "vainqueur") + " sur " + str(own["winners"][1]) + ". " if own["winners"][1] else ""}Coach depuis le début : {whole["won"]} sur {whole["count"]}, soit {share(whole["won"], whole["count"])}.</span></td></tr><tr><td style="padding:0 4px">'
            + (f'<p style="color:{RED}"><b>Attention : données anciennes, des résultats peuvent manquer.</b></p>' if old else "")
            + (said(f'<b>Score pas encore reçu :</b> {", ".join(waiting)}. Compté dans le prochain mail.') if waiting else "")
            + coach_section(last, whole) + mood_section(told, night) + jupiter_section(own, added(nights.values())) + evolution_section(picks, nights, told, evaluation, now)
            + tonight_section(index, spoken, today, now)
            + f'<p style="font-size:13px;margin:24px 0 6px"><a href="{SITE}">Ouvrir Jupiter</a> &nbsp; <a href="{SITE}#/direct">Le direct</a> &nbsp; <a href="{SITE}#/coach">Coach</a></p>'
            f'<p style="font-size:11px;color:{SOFT}">Données du {parse_time(index["generated_at"]).astimezone(SWISS):%d.%m à %H:%M}. Aucun avantage sur le marché n\'est démontré : information, pas un conseil de pari.</p></td></tr></table>')
    return subject, page
