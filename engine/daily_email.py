#!/usr/bin/env python3
"""Build the NEPTUNE daily e-mail from the published reports.

E-mail clients drop flexbox, SVG and most CSS: the layout uses tables,
inline styles and bgcolor only. Usage: daily_email.py DATA_DIR OUTPUT.html
"""
from __future__ import annotations
import html, json, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

NY, CH = ZoneInfo("America/New_York"), ZoneInfo("Europe/Zurich")
INK, MUTED, LINE, BLUE, RED, GREEN, SOFT = "#182538", "#66748a", "#e4e9f1", "#2a78d6", "#d03b3b", "#127a46", "#f3f6fb"
DAYS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")


def stamp(value):
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def num(value, digits=1, sign=False):
    if value is None:
        return "–"
    return f"{value:{'+' if sign else ''}.{digits}f}".replace(".", ",")


def night_results(report, today):
    night = today - timedelta(days=1)
    rows = [r for r in report.get("recent_ledger", [])
            if r.get("actual_total") is not None and r.get("game_date") and stamp(r["game_date"]).astimezone(NY).date() == night]
    return sorted(rows, key=lambda r: r["game_date"])


def tonight_games(feed, trust, today):
    weight = max(0.0, min(1.0, float(trust.get("trust") or 0)))
    games = []
    for game in feed.get("games", []):
        if game.get("state") != "pre" or stamp(game["date"]).astimezone(NY).date() != today:
            continue
        model = game.get("model") or {}
        line, price = game.get("marketLine"), game.get("overProbability")
        projected = model.get("projected_total") if model.get("available") else None
        raw = model.get("over_probability_normal_pct")
        adjusted = None if raw is None or price is None else price + weight * (raw - price)
        games.append({"away": game["awayCode"], "home": game["homeCode"], "date": game["date"], "line": line,
                      "projected": projected, "gap": None if projected is None or line is None else projected - line,
                      "over": adjusted, "edge": None if adjusted is None else abs(adjusted - price)})
    return sorted(games, key=lambda g: g["date"])


def cell(content, style="", extra=""):
    return f'<td {extra} style="padding:9px 6px;border-bottom:1px solid {LINE};{style}">{content}</td>'


def table(rows, style=""):
    return f'<table width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;{style}">{rows}</table>'


def tiles(items):
    cells = "".join(f'<td width="{100 // len(items)}%" align="center" bgcolor="{SOFT}" style="padding:12px 4px;border:3px solid #ffffff">'
                    f'<div style="font-size:22px;font-weight:bold;color:{color}">{value}</div>'
                    f'<div style="font-size:11px;color:{MUTED}">{label}</div></td>' for value, label, color in items)
    return table(f"<tr>{cells}</tr>")


def heading(text, note=""):
    extra = f'<div style="font-size:12px;color:{MUTED};padding-top:2px">{note}</div>' if note else ""
    return f'<div style="padding:22px 0 8px"><div style="font-size:17px;font-weight:bold">{text}</div>{extra}</div>'


def gap_bar(gap, scale):
    """Two half-width cells around zero: red to the left, blue to the right."""
    width = 0 if gap is None else round(min(1, abs(gap) / scale) * 100)
    def half(active, color, align):
        bar = (f'<table align="{align}" width="{max(width, 3)}%" cellpadding="0" cellspacing="0">'
               f'<tr><td height="8" bgcolor="{color}" style="font-size:0;line-height:0">&nbsp;</td></tr></table>') if active else "&nbsp;"
        return f'<td width="50%" style="padding:0;font-size:0">{bar}</td>'
    left, right = half(gap is not None and gap < 0, RED, "right"), half(gap is not None and gap >= 0, BLUE, "left")
    return table(f'<tr>{left}<td width="2" bgcolor="{INK}" style="font-size:0">&nbsp;</td>{right}</tr>')


def night_section(rows):
    if not rows:
        return heading("La nuit dernière") + f'<div style="font-size:13px;color:{MUTED}">Aucun match réglé.</div>'
    decided = [r for r in rows if r.get("result") in ("WIN", "LOSS")]
    wins = sum(r["result"] == "WIN" for r in decided)
    errors = [abs(r["actual_total"] - r["projected_total"]) for r in rows]
    body = ""
    for r in rows:
        line, total = r.get("market_line"), r["actual_total"]
        side = "–" if line is None else "Over" if r["projected_total"] > line else "Under"
        mark, color = {"WIN": ("✓ gagné", GREEN), "LOSS": ("✗ perdu", RED)}.get(r.get("result"), ("sans ligne" if line is None else "nul", MUTED))
        body += ("<tr>" + cell(f'<b>{html.escape(r["away"])} @ {html.escape(r["home"])}</b><br><span style="font-size:11px;color:{MUTED}">{side} {"" if line is None else num(line)}</span>')
                 + cell(f'<b style="font-size:16px">{total}</b><br><span style="font-size:11px;color:{MUTED}">prévu {num(r["projected_total"])}</span>', extra='align="center"')
                 + cell(f'<b style="color:{color}">{mark}</b>', extra='align="right"') + "</tr>")
    return (heading("La nuit dernière", "Total réel des points, comparé au pronostic.")
            + tiles([(f"{wins} / {len(decided)}", "pronostics gagnés", INK), (num(sum(errors) / len(errors)), "points d’erreur moyenne", INK)])
            + table(body, "font-size:13px"))


def tonight_section(games):
    if not games:
        return heading("Ce soir") + f'<div style="font-size:13px;color:{MUTED}">Aucun match programmé.</div>'
    scale = max([6] + [abs(g["gap"]) for g in games if g["gap"] is not None])
    body = ""
    for g in games:
        color = MUTED if g["gap"] is None else BLUE if g["gap"] >= 0 else RED
        over = "–" if g["over"] is None else f'{"Over" if g["over"] >= 50 else "Under"} {round(max(g["over"], 100 - g["over"]))} %'
        body += ("<tr>" + cell(f'<b>{html.escape(g["away"])} @ {html.escape(g["home"])}</b><br><span style="font-size:11px;color:{MUTED}">{stamp(g["date"]).astimezone(CH):%H:%M} · marché {num(g["line"])}</span>', "width:38%")
                 + cell(f'<div style="text-align:center;font-size:12px"><b style="color:{color}">{num(g["gap"], sign=True)} pts</b></div>{gap_bar(g["gap"], scale)}', "width:36%")
                 + cell(f'<b>{over}</b><br><span style="font-size:11px;color:{MUTED}">prob. corrigée</span>', extra='align="right"') + "</tr>")
    return (heading("Ce soir", "Barre : projection Neptune moins ligne du marché. Bleu au-dessus, rouge en dessous. Heure suisse.")
            + table(body, "font-size:13px"))


def trust_section(trust):
    if not trust.get("buckets"):
        return ""
    body = ""
    for bucket in trust["buckets"]:
        if not bucket["games"]:
            continue
        share = round(bucket["won"] / bucket["games"] * 100)
        bar = table(f'<tr><td width="{share}%" height="10" bgcolor="{BLUE}" style="font-size:0">&nbsp;</td><td bgcolor="{SOFT}" style="font-size:0">&nbsp;</td></tr>')
        body += "<tr>" + cell(f'Écart {bucket["label"]}', "width:36%") + cell(bar, "width:46%") + cell(f"<b>{share} %</b>", extra='align="right"') + "</tr>"
    return (heading("Que vaut un écart ?", f'Fois où Neptune a eu raison contre la ligne, sur {trust["games"]} matchs. 50 % = le hasard.')
            + table(body, "font-size:13px")
            + f'<div style="font-size:12px;color:{MUTED};padding-top:8px">Erreur moyenne : marché {num(trust["line_mae"])} pts, Neptune {num(trust["model_mae"])} pts.</div>')


def jupiter_section(data_dir, now):
    """JUPITER writes its own part; NEPTUNE's e-mail never depends on it."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "JUPITER"))
        from jupiter import mail
        return mail.section(Path(data_dir) / "jupiter" / "site", now)
    except Exception as error:
        print("JUPITER section skipped:", type(error).__name__, file=sys.stderr)
        return ""


def build(feed, report, trust, now, extra=""):
    today = now.astimezone(NY).date()
    stale = (now - stamp(feed["generated_at"])).total_seconds() > 6 * 3600
    night, games = night_results(report, today), tonight_games(feed, trust, today)
    justified = [g for g in games if (g["edge"] or 0) >= 5]
    local = now.astimezone(CH)
    verdict = (f'{len(justified)} pari(s) à étudier' if justified else "Aucun pari justifié ce soir")
    reason = ("Avantage vérifié d’au moins 5 points de probabilité." if justified
              else "Les écarts de Neptune n’ont pas encore prouvé qu’ils battent le marché.")
    validation = (report.get("readiness") or {}).get("forecast_matches", 0)
    subject = f'NEPTUNE {local:%d.%m} · {len(games)} match(s) ce soir · {verdict.lower()}'
    page = f'''<div style="margin:0;padding:0;background:#ffffff">
<table align="center" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;margin:auto;font-family:Arial,Helvetica,sans-serif;color:{INK};line-height:1.4">
<tr><td bgcolor="#123450" style="padding:20px 18px;border-radius:14px">
<div style="font-size:11px;letter-spacing:1.5px;color:#9fe3cf">NEPTUNE · {DAYS[local.weekday()].upper()} {local:%d.%m.%Y}</div>
<div style="font-size:23px;font-weight:bold;color:#ffffff;padding:6px 0 4px">{verdict}</div>
<div style="font-size:13px;color:#cfe0ec">{reason}</div></td></tr>
<tr><td style="padding:0 4px">
{f'<div style="padding-top:12px;font-size:13px;color:{RED}"><b>Attention : données anciennes, les matchs et les lignes ont pu changer.</b></div>' if stale else ""}
{tonight_section(games)}
{night_section(night)}
{trust_section(trust)}
{extra}
<div style="font-size:12px;color:{MUTED};padding:18px 0 4px">Modèle en validation : {validation} résultat(s) sur 20.</div>
<table cellpadding="0" cellspacing="0" style="margin:8px 0 20px"><tr><td bgcolor="{INK}" style="padding:12px 18px;border-radius:10px"><a href="https://nba-totals-lab-preview.vercel.app" style="color:#ffffff;text-decoration:none;font-size:14px;font-weight:bold">Ouvrir le tableau de bord</a></td></tr></table>
<div style="font-size:11px;color:{MUTED};padding-bottom:20px">Données calculées le {stamp(feed["generated_at"]).astimezone(CH):%d.%m à %H:%M}. Information, pas un conseil de pari.</div>
</td></tr></table></div>'''
    return subject, page


def main(data_dir, output):
    def load(name):
        return json.loads((Path(data_dir) / name).read_text())
    now = datetime.now(timezone.utc)
    subject, page = build(load("market_feed.json"), load("backtest_report.json"), load("model_trust.json"), now, jupiter_section(data_dir, now))
    Path(output).write_text("".join(line.strip() + ("\n" if line.strip().endswith(">") else " ") for line in page.splitlines()))
    print(subject)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
