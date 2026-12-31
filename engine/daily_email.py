#!/usr/bin/env python3
"""Build the NEPTUNE morning e-mail: last night, the record since the start, then tonight.

Every finished game is judged: NEPTUNE's last total before tip-off, on the right side of the
last market line known before tip-off, or not. E-mail clients drop flexbox, SVG and CSS
backgrounds: tables, bgcolor and short inline styles only, so the page stays small.
Usage: daily_email.py DATA_DIR OUTPUT.html
"""
from __future__ import annotations

import html
import json
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

NY, CH = ZoneInfo("America/New_York"), ZoneInfo("Europe/Zurich")
MUTED, RED, GREEN, GREY = "#66748a", "#c0392b", "#127a46", "#aab4c3"
MONTHS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")
FORMULAS = {"venus-baseline": "Vénus 1", "venus-1.2-form5": "Vénus 1.2", "venus-2.0-memory": "Vénus 2.0"}
DETAILED = 14               # nights shown game by game; older ones are grouped by month
NEPTUNE, JUPITER = "https://sheed93.github.io/nba-totals-lab/", "https://sheed93.github.io/nba-totals-lab/JUPITER/site/"


def stamp(value):
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def night_of(value):
    return stamp(value).astimezone(NY).date()


def num(value, digits=1, sign=False):
    return "–" if value is None else f"{value:{'+' if sign else ''}.{digits}f}".replace(".", ",").replace("-", "−")


def share(part, whole):
    return f"{100 * part / whole:.0f} %" if whole else "–"


# ---------- figures ----------

def settled(ledger, feed):
    """Every finished game with a forecast, oldest first."""
    lines, finals = {}, {}
    for row in ledger:
        game = str(row.get("match_id"))
        if row.get("event_type") == "prediction" and row.get("market_line") is not None and stamp(row["captured_at"]) < stamp(row["game_date"]):
            if game not in lines or stamp(row["captured_at"]) > lines[game][0]:
                lines[game] = stamp(row["captured_at"]), row["market_line"]
        elif row.get("event_type") == "settlement" and row.get("actual_total") is not None:
            finals[game] = row
    scores = {str(g["id"]): (g.get("awayScore"), g.get("homeScore")) for g in feed.get("games", []) if g.get("completed")}
    out = []
    for game, row in finals.items():
        # The closing observation may have lost the line: the last one known before tip-off still counts.
        line = row["market_line"] if row.get("market_line") is not None else lines.get(game, (None, None))[1]
        said, real = row["projected_total"], row["actual_total"]
        won = None if line is None or real == line or said == line else (said > line) == (real > line)
        out.append({"id": game, "date": row["game_date"], "night": night_of(row["game_date"]), "away": row["away"], "home": row["home"], "said": said, "line": line,
                    "real": real, "gap": real - said, "won": won, "score": scores.get(game), "formula": row.get("model_version") or ""})
    return sorted(out, key=lambda g: (g["date"], g["id"]))


def record(games):
    judged = [g for g in games if g["won"] is not None]
    lined = [g for g in games if g["line"] is not None]
    average = lambda values: sum(values) / len(values) if values else None  # noqa: E731
    return {"games": len(games), "judged": len(judged), "won": sum(g["won"] for g in judged), "lost": sum(not g["won"] for g in judged),
            "error": average([abs(g["gap"]) for g in games]), "same": average([abs(g["gap"]) for g in lined]),
            "market": average([abs(g["real"] - g["line"]) for g in lined]), "close": sum(abs(g["gap"]) <= 10 for g in games)}


def tonight(feed, today):
    games = [g for g in feed.get("games", []) if g.get("state") == "pre" and night_of(g["date"]) == today and (g.get("model") or {}).get("available")]
    return sorted(games, key=lambda g: g["date"])


# ---------- page ----------

def row(cells, tag="td"):
    """Right-aligned by default, to keep the page small."""
    return '<tr align="right" style="border-bottom:1px solid #e4e9f1">' + "".join(f"<{tag}{'' if side == 'right' else ' align=' + side}>{text}</{tag}>" for text, side in cells) + "</tr>"


def table(rows):
    return f'<table width="100%" cellpadding="6" style="border-collapse:collapse;font-size:13px">{"".join(rows)}</table>'


def small(text, color=MUTED):
    return f'<span style="font-size:11px;color:{color}">{text}</span>'


def title(text, note=""):
    return f'<h2 style="font-size:18px;margin:28px 0 4px">{text}</h2>' + (f'<p style="font-size:12px;color:{MUTED};margin:0 0 8px">{note}</p>' if note else "")


def tiles(items):
    cells = "".join(f'<td width="{100 // len(items)}%" align="center" bgcolor="#f3f6fb" style="padding:12px 2px;border:2px solid #fff">'
                    f'<b style="font-size:21px;color:{color}">{value}</b><br>{small(label)}</td>' for value, label, color in items)
    return f'<table width="100%" cellpadding="0" cellspacing="0" style="margin:8px 0"><tr>{cells}</tr></table>'


def split_bar(won, lost):
    """Green part won, red part lost."""
    whole = won + lost
    if not whole:
        return ""
    parts = "".join(f'<td width="{100 * n / whole:.0f}%" bgcolor="{color}" height="10" style="font-size:0">&nbsp;</td>' for n, color in ((won, GREEN), (lost, RED)) if n)
    return f'<table width="100%" cellpadding="0" cellspacing="0"><tr>{parts}</tr></table>'


def verdict(game):
    if game["won"] is None:
        return small("Pas de ligne" if game["line"] is None else "Égalité")
    return f'<b style="color:{GREEN}">✓&nbsp;Réussi</b>' if game["won"] else f'<b style="color:{RED}">✗&nbsp;Faux</b>'


def tally(r):
    return tiles([(f'{r["won"]} sur {r["judged"]}', "réussis", GREEN), (share(r["won"], r["judged"]), "de réussite", "#182538"),
                  (share(r["lost"], r["judged"]), "de faux", RED), (num(r["error"]), "points d'erreur", "#182538")]) + split_bar(r["won"], r["lost"])


def night_section(games, waiting):
    if not games and not waiting:
        return title("La nuit dernière") + "<p>Aucun match cette nuit.</p>"
    out = title("La nuit dernière", "Réussi : le total réel est du même côté de la ligne du marché que Neptune. Écart : réel moins prévu.")
    if games:
        rows = [row([("Match", "left"), ("Prévu", "right"), ("Réel", "right"), ("Écart", "right"), ("Résultat", "right")], "th")]
        for g in games:
            said = "" if g["line"] is None else f'ligne {num(g["line"])}, Neptune disait {"plus" if g["said"] > g["line"] else "moins"}'
            score = f'{g["score"][0]}–{g["score"][1]}, ' if g["score"] else ""
            rows.append(row([(f'<b>{html.escape(g["away"])} @ {html.escape(g["home"])}</b><br>{small(score + said)}', "left"), (num(g["said"]), "right"), (f'<b>{g["real"]}</b>', "right"),
                             (num(g["gap"], sign=True), "right"), (verdict(g), "right")]))
        r = record(games)
        best, worst = min(games, key=lambda g: abs(g["gap"])), max(games, key=lambda g: abs(g["gap"]))
        name = lambda g: f'{g["away"]} @ {g["home"]} ({num(abs(g["gap"]))} points)'  # noqa: E731
        high = sum(g["gap"] < 0 for g in games)
        facts = [f'Neptune avait vu trop haut {high} fois et trop bas {len(games) - high} fois.', f'À moins de 10 points du réel : {r["close"]} sur {r["games"]}.']
        if len(games) > 1:
            facts.append(f"Le plus juste&nbsp;: {name(best)}. Le plus loin&nbsp;: {name(worst)}.")
        if r["market"] is not None:
            facts.append(f'Sur ces matchs, le marché s\'est trompé de {num(r["market"])} points, Neptune de {num(r["same"])}.')
        out += table(rows) + '<h3 style="font-size:15px;margin:20px 0 0">Récapitulatif de la nuit</h3>' + tally(r) + f'<p style="font-size:13px">{" ".join(facts)}</p>'
    if waiting:
        out += f'<p style="font-size:13px"><b>Score pas encore reçu :</b> {", ".join(waiting)}. Compté dans le prochain mail.</p>'
    return out


def record_section(games):
    if not games:
        return ""
    r, nights = record(games), defaultdict(list)
    for g in games:
        nights[g["night"]].append(g)
    out = title("Bilan général", f'Tous les matchs calculés depuis le {games[0]["night"].day} {MONTHS[games[0]["night"].month - 1]}, additionnés.') + tally(r)
    if r["market"] is not None:
        out += f'<p style="font-size:13px">Erreur moyenne : Neptune {num(r["same"])} points, marché {num(r["market"])}. À moins de 10 points du réel : {r["close"]} sur {r["games"]}.</p>'
    ordered, recent, done, lines, months = sorted(nights), set(sorted(nights)[-DETAILED:]), [], [], defaultdict(list)
    for night in ordered:
        done += nights[night]
        so_far, own = record(done), record(nights[night])
        if night not in recent:
            months[night.year, night.month].append((own, so_far))
            continue
        marks = "".join(f'<font color="{GREY if g["won"] is None else GREEN if g["won"] else RED}">■</font>' for g in nights[night])
        lines.append(row([(f"{night.day:02d}.{night.month:02d}", "left"), (marks, "left"), (f'<b>{own["won"]} sur {own["judged"]}</b>', "right"), (num(own["error"]), "right"),
                          (f'<b>{share(so_far["won"], so_far["judged"])}</b>', "right")]))
    old = [row([(MONTHS[month - 1].capitalize(), "left"), ("", "left"), (f'<b>{sum(o["won"] for o, _ in items)} sur {sum(o["judged"] for o, _ in items)}</b>', "right"),
                (num(sum(o["error"] * o["games"] for o, _ in items) / sum(o["games"] for o, _ in items)), "right"), (f'<b>{share(items[-1][1]["won"], items[-1][1]["judged"])}</b>', "right")])
           for (_, month), items in sorted(months.items())]
    head = row([("Nuit", "left"), ("Chaque match", "left"), ("Réussis", "right"), ("Erreur", "right"), ("Total cumulé", "right")], "th")
    out += '<h3 style="font-size:15px;margin:20px 0 0">Évolution, nuit après nuit</h3>' + table([head] + old + lines)
    formulas = defaultdict(list)
    for g in games:
        formulas[g["formula"]].append(g)
    if len(formulas) > 1:
        parts = [f'{html.escape(FORMULAS.get(k, k))} : {record(v)["won"]} sur {record(v)["judged"]}, erreur {num(record(v)["error"])}' for k, v in formulas.items()]
        out += f'<p style="font-size:13px"><b>Par formule.</b> {". ".join(parts)}.</p>'
    if r["judged"] < 100:
        out += f'<p style="font-size:12px;color:{MUTED}">Le hasard donne 50 %. Avec {r["judged"]} matchs, il est trop tôt pour juger : il en faut plusieurs centaines.</p>'
    return out


def tonight_section(games):
    if not games:
        return title("Ce soir") + "<p>Aucun match programmé.</p>"
    rows = [row([("Match", "left"), ("Prévu", "right"), ("Ligne", "right"), ("Neptune dit", "right")], "th")]
    for g in games:
        said, line = g["model"]["projected_total"], g.get("marketLine")
        gap = None if line is None else said - line
        side = small("ligne à venir") if gap is None else "neutre" if abs(gap) < 0.5 else f'<b>{"plus" if gap > 0 else "moins"}</b> ({num(gap, sign=True)})'
        rows.append(row([(f'<b>{html.escape(g["awayCode"])} @ {html.escape(g["homeCode"])}</b> {small(format(stamp(g["date"]).astimezone(CH), "%H:%M"))}', "left"), (num(said), "right"), (num(line), "right"), (side, "right")]))
    return title("Ce soir", "Les chiffres bougent jusqu'au début des matchs. Le dernier avant le match fait foi demain.") + table(rows)


def build(feed, ledger, now):
    today = now.astimezone(NY).date()
    last, games = today - timedelta(days=1), settled(ledger, feed)
    night = [g for g in games if g["night"] == last]
    known = {g["id"] for g in games}
    waiting = [f'{g["awayCode"]} @ {g["homeCode"]}' for g in feed.get("games", []) if night_of(g["date"]) == last and str(g["id"]) not in known]
    own, whole, local = record(night), record(games), now.astimezone(CH)
    headline = f'Cette nuit : {own["won"]} réussi{"s" if own["won"] > 1 else ""} sur {own["judged"]}' if own["judged"] else "Aucun résultat cette nuit"
    subject = f'NEPTUNE {local:%d.%m} : nuit {own["won"]} sur {own["judged"]}, total {whole["won"]} sur {whole["judged"]} ({share(whole["won"], whole["judged"])})' if own["judged"] \
        else f'NEPTUNE {local:%d.%m} : pas de résultat cette nuit, total {whole["won"]} sur {whole["judged"]}'
    stale = (now - stamp(feed["generated_at"])).total_seconds() > 6 * 3600
    page = (f'<table align="center" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;margin:auto;font-family:Arial,sans-serif;color:#182538;line-height:1.4">'
            f'<tr><td bgcolor="#123450" style="padding:18px;color:#fff"><span style="font-size:12px;color:#9fe3cf">NEPTUNE, {local.day} {MONTHS[local.month - 1]} {local.year}</span><br>'
            f'<b style="font-size:23px">{headline}</b><br><span style="font-size:14px;color:#cfe0ec">Depuis le début : {whole["won"]} sur {whole["judged"]}, soit {share(whole["won"], whole["judged"])}</span></td></tr>'
            f'<tr><td style="padding:0 4px">'
            + (f'<p style="color:{RED}"><b>Attention : données anciennes, des résultats peuvent manquer.</b></p>' if stale else "")
            + night_section(night, waiting) + record_section(games) + tonight_section(tonight(feed, today))
            + f'<p style="font-size:13px;margin:24px 0 6px"><a href="{NEPTUNE}">Ouvrir Neptune</a> &nbsp; <a href="{JUPITER}">Ouvrir Jupiter</a></p>'
            f'<p style="font-size:11px;color:{MUTED}">Données du {stamp(feed["generated_at"]).astimezone(CH):%d.%m à %H:%M}. Information, pas un conseil de pari.</p></td></tr></table>')
    return subject, page


def main(data_dir, output):
    data = Path(data_dir)
    feed = json.loads((data / "market_feed.json").read_text(encoding="utf-8"))
    ledger = [json.loads(line) for line in (data / "predictions_ledger.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    subject, page = build(feed, ledger, datetime.now(timezone.utc))
    Path(output).write_text(page, encoding="utf-8")
    print(subject)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
