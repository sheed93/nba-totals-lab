"""JUPITER's part of the daily e-mail, built from the site files. Tables and inline styles only."""
from __future__ import annotations

import html
import json
from datetime import timedelta
from zoneinfo import ZoneInfo

from .facts import parse_time

SITE = "https://sheed93.github.io/nba-totals-lab/JUPITER/site/"
SWISS = ZoneInfo("Europe/Zurich")
INK, SOFT, LINE = "#161d33", "#56627a", "#dfe5ee"
NAMES = {"points": "points", "rebounds": "rebonds", "assists": "passes", "three_pointers_made": "tirs à 3 points",
         "steals": "interceptions", "blocks": "contres"}


def _number(value, digits=1):
    return f"{value:.{digits}f}".replace(".", ",")


def _row(*cells):
    inner = "".join(f'<td align="{side}" style="padding:9px 6px;border-bottom:1px solid {LINE}">{text}</td>' for text, side in cells)
    return f"<tr>{inner}</tr>"


def _table(rows):
    return f'<table width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;font-size:13px">{"".join(rows)}</table>'


def _note(text):
    return f'<div style="font-size:12px;color:{SOFT};padding:3px 0 8px">{text}</div>'


def _last_night(day, folder):
    """Error on the total of both teams, side of the market line, and players' points, on the games JUPITER had really forecast."""
    done = [g for g in day["games"] if g["status"] == "FINAL" and g.get("game") and g.get("score") and not g.get("recomputed")] if day else []
    if not done:
        return _note("Nuit dernière : aucun match avec une prévision Jupiter réglée.")
    gap = sum(abs(g["game"]["total"] - sum(g["score"])) for g in done) / len(done)
    lined = [g for g in done if (g.get("neptune") or {}).get("line") is not None]
    right = sum((g["game"]["total"] > g["neptune"]["line"]) == (sum(g["score"]) > g["neptune"]["line"]) for g in lined)
    details = json.loads((folder / day["file"]).read_text(encoding="utf-8"))["games"]
    errors = [[abs(p[key][0] - p["actual"][1]) for key in ("average", "candidate")] for g in done for p in details[g["id"]]["players"]
              if isinstance(p["actual"], list) and p["candidate"] and p["average_minutes"] >= 20]
    text = f"Nuit dernière, total du match : erreur moyenne de {_number(gap)} points" + (f", bon côté de la ligne {right} fois sur {len(lined)}." if lined else ".")
    if errors:
        average, own = (sum(e[i] for e in errors) / len(errors) for i in (0, 1))
        text += f" Points des joueurs : erreur {_number(own, 2)}, contre {_number(average, 2)} pour la moyenne de saison."
    return _note(text)


def _coach(folder, now):
    """COACH's best coming choices."""
    file = folder / "coach.json"
    lines = json.loads(file.read_text(encoding="utf-8"))["lines"] if file.exists() else []
    coming = [i for i in lines if i["list"] == "CHOICE" and not i["result"] and parse_time(i["tipoff"]) > now]
    return sorted(coming, key=lambda i: -i["edge"])[:5]


def section(folder, now):
    file = folder / "index.json"
    if not file.exists():
        return ""
    index = json.loads(file.read_text(encoding="utf-8"))
    days = {d["day"]: d for d in index["days"]}
    today = index["today"]
    yesterday = (parse_time(today + "T12:00:00Z") - timedelta(days=1)).date().isoformat()
    games = [g for g in days.get(today, {}).get("games", []) if g["status"] != "FINAL" and g.get("game")]
    rows = []
    for game in games:
        neptune = (game.get("neptune") or {}).get("total")
        rows.append(_row((f'<b>{html.escape(game["away"])} @ {html.escape(game["home"])}</b><br>'
                          f'<span style="font-size:11px;color:{SOFT}">{parse_time(game["tipoff"]).astimezone(SWISS):%H:%M}</span>', "left"),
                         (f'<b>{round(game["points"][1])}–{round(game["points"][0])}</b><br><span style="font-size:11px;color:{SOFT}">score prévu</span>', "center"),
                         (f'<b>{_number(game["game"]["total"])}</b><br><span style="font-size:11px;color:{SOFT}">total prévu{"" if neptune is None else ", Neptune " + _number(neptune)}</span>', "right")))
    lines = [_row((f'<b>{html.escape(item["name"])}</b>, {"plus" if item["side"] == "over" else "moins"} de {_number(item["line"])} {NAMES.get(item["stat"], "")}', "left"),
                  (f'<b>+{_number(100 * item["edge"])} c</b>', "right")) for item in _coach(folder, now)]
    old = now - parse_time(index["generated_at"]) > timedelta(hours=6)
    paper = ((index.get("results") or {}).get("market") or {}).get("all") or {}
    return "".join((
        '<div style="padding:26px 0 4px"><div style="font-size:17px;font-weight:bold">Jupiter : équipes et joueurs</div></div>',
        _note("Attention : données Jupiter anciennes.") if old else "", _last_night(days.get(yesterday), folder),
        _table(rows) if rows else _note("Aucun match prévu ce soir."),
        ('<div style="padding:14px 0 0;font-size:13px;font-weight:bold">Les choix de Coach</div>' + _note("Marge espérée par part de 1 dollar, frais compris. Suivi sur le papier.") + _table(lines)) if lines else "",
        _note(f'Avantage non démontré : {paper.get("games", 0)} match(s) sur 200 avant le premier verdict. Aucun pari conseillé.'),
        f'<div style="font-size:13px;padding:4px 0 0"><a href="{SITE}" style="color:{INK}"><b>Ouvrir le site Jupiter</b></a></div>'))
