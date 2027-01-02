"""What each project's own results say. One function per project, and none can stop another.

level: SURE the interval leaves no doubt; HINT it leans one way; EARLY not enough games.
tone:  good, bad or plain.
"""
from __future__ import annotations

from math import sqrt
from statistics import NormalDist, mean

from . import lab, sources, stats

ENOUGH = 100                    # games before a result may be more than a hint
USUAL_ERROR, USUAL_SPREAD = 14.3, 10.9  # VENUS, total of a game, 2,508 replayed games
RECENT = 20
STATS = {"minutes": "minutes", "points": "points", "rebounds": "rebonds", "assists": "passes", "three_pointers_made": "tirs à 3 points", "steals": "interceptions",
         "blocks": "contres", "turnovers": "balles perdues"}


def note(name, tone, level, title, text, size):
    return {"id": name, "tone": tone, "level": level, "title": title, "text": text, "size": size}


def number(value, digits=1):
    return f"{value:.{digits}f}".replace(".", ",")


def share(won, size):
    return f"{round(100 * won / size)} %"


def _level(found, games):
    if games < ENOUGH:
        return "EARLY"
    return "SURE" if found["high"] < 0 or found["low"] > 0 else "HINT"


def market_total(game):
    if game["line"] is None or game["over"] is None or not 0.03 < game["over"] < 0.97:
        return None
    return game["line"] + 18.3 * NormalDist().inv_cdf(game["over"])


def venus(data, games, study):
    out, lined = [], [g for g in games if market_total(g) is not None]
    if lined:
        found = stats.gain({g["game"]: [abs(g["venus"]["total"] - sum(g["real"])) - abs(market_total(g) - sum(g["real"]))] for g in lined})
        if found:
            out.append(note("venus_market", "good" if found["mean"] < 0 else "bad", _level(found, found["games"]), "Vénus face au marché",
                            f"Elle se trompe de {number(abs(found['mean']))} point de {'moins' if found['mean'] < 0 else 'plus'} que le marché sur le total.", found["games"]))
    if len(games) >= RECENT:
        last = mean(abs(g["venus"]["total"] - sum(g["real"])) for g in games[-RECENT:])
        strange = last > USUAL_ERROR + 2.6 * USUAL_SPREAD / sqrt(RECENT)
        out.append(note("venus_drift", "bad" if strange else "good", "SURE" if strange else "HINT", "Sa forme du moment",
                        f"Sur les {RECENT} derniers matchs, son erreur est de {number(last)} points, pour {number(USUAL_ERROR)} d'habitude. " + ("C'est anormal : il faut chercher pourquoi." if strange else "Rien d'anormal."), RECENT))
    place = {name: i for i, name in enumerate(study.get("columns", []))}
    bold = [r for r in study.get("rows", []) if r[place["line"]] is not None and max(r[place["chance"]], 1 - r[place["chance"]]) >= 0.57]
    if bold:
        won, told = sum((r[place["chance"]] > 0.5) == (r[place["real"]] > r[place["line"]]) for r in bold), mean(max(r[place["chance"]], 1 - r[place["chance"]]) for r in bold)
        high = stats.wilson(won, len(bold))[1]
        out.append(note("venus_certainty", "bad" if high < told else "plain", "SURE" if high < told else "HINT", "Ses grandes certitudes",
                        f"Quand elle annonce 57 % ou plus, cela arrive {share(won, len(bold))} du temps, au lieu de {round(100 * told)} %.", len(bold)))
    return out


def jupiter(data, games, study):
    told, out = sources.read(data / "jupiter" / "evaluation.json"), []
    model = told["models"].get("jupiter-3.0-absences") or next(iter(told["models"].values()))
    settled, better, worse = model["games_settled"], [], []
    for name, cell in model["players"].items():
        low, high = cell["difference_95"]
        (better if high < 0 else worse if low > 0 else []).append(STATS.get(name, name))
    level = "EARLY" if settled < ENOUGH else "SURE"
    if better:
        out.append(note("jupiter_better", "good", level, "Où Jupiter apporte quelque chose", f"Il fait mieux que la moyenne de saison sur : {', '.join(better)}.", settled))
    if worse:
        out.append(note("jupiter_worse", "bad", level, "Où Jupiter fait moins bien", f"La simple moyenne de saison est plus proche sur : {', '.join(worse)}.", settled))
    daily = sources.read(data / "jupiter" / "site" / "daily.json")["all"]["market"]["groups"]
    for group, name in (("props", "les joueurs"), ("defense", "les interceptions et contres"), ("team", "les points d'équipe")):
        cell = daily.get(group)
        if cell and cell.get("gain_95") and (cell["gain_95"][1] < 0 or cell["gain_95"][0] > 0):
            lost = cell["gain"] < 0
            out.append(note(f"jupiter_bets_{group}", "bad" if lost else "good", "EARLY" if cell["games"] < ENOUGH else "SURE", f"Suivre tout Jupiter sur {name}",
                            f"Cela {'perd' if lost else 'gagne'} {number(abs(cell['gain']) * 100)} centimes par part d'un dollar. {'Le tri de Coach est nécessaire.' if lost else ''}".strip(), cell["games"]))
    coach = sources.read(data / "jupiter" / "site" / "coach.json")
    for cell in coach["experience"]:
        if cell["prior"] >= 0.3 and cell["live"] is not None and cell["lines"] >= 300 and cell["live"] < cell["prior"] / 2:
            out.append(note(f"coach_{cell['group']}_{cell['side']}", "bad", "HINT", "Coach était trop confiant",
                            f"Sur les joueurs, côté « {'plus' if cell['side'] == 'over' else 'moins'} », {max(0, round(cell['live'] * 100))} % de l'écart se confirme en direct, contre {round(cell['prior'] * 100)} % dans l'archive. Il s'est déjà corrigé à {round(cell['weight'] * 100)} %.", cell["lines"]))
    return out


def luna(data, games, study):
    told, out = sources.read(data / "jupiter" / "evaluation.json"), []
    words = told["announced_status"]
    absent, quiet = words.get("Out"), words.get("NOT_LISTED")
    if absent and absent["forecasts"]:
        right = absent["forecasts"] - absent["played"]
        out.append(note("luna_out", "good" if right / absent["forecasts"] > 0.9 else "bad", "SURE" if absent["forecasts"] >= 80 else "HINT", "Les absences annoncées",
                        f"Quand un joueur est annoncé absent, il ne joue pas {share(right, absent['forecasts'])} du temps.", absent["forecasts"]))
    if quiet and quiet["forecasts"]:
        missed = quiet["forecasts"] - quiet["played"]
        low, high = (round(100 * v) for v in stats.wilson(missed, quiet["forecasts"]))
        out.append(note("luna_surprise", "plain", "HINT", "Les absences surprises", f"{share(missed, quiet['forecasts'])} des joueurs sans annonce ne jouent pas (entre {low} et {high} %). Personne ne peut les voir venir, mais on peut en tenir compte.", quiet["forecasts"]))
    cell = told["comparison"]["players"]["minutes"]
    gap = cell["candidate_mae"] - cell["base_mae"]
    low, high = cell["difference_95"]
    out.append(note("luna_minutes", "good" if gap < 0 else "bad", "EARLY" if cell["games"] < ENOUGH else "SURE" if high < 0 or low > 0 else "HINT", "LUNA et le temps de jeu",
                    f"Avec elle, Jupiter se trompe de {number(abs(gap), 2)} minute de {'moins' if gap < 0 else 'plus'} par joueur.", cell["games"]))
    return out


PROJECTS = {"VENUS": venus, "JUPITER": jupiter, "LUNA": luna}


def every(data, games, study):
    """{project: observations}. A project that cannot be read says so, alone."""
    out = {}
    for name, look in PROJECTS.items():
        try:
            out[name] = look(data, games, study)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, ZeroDivisionError, StopIteration) as error:
            out[name] = [note(f"{name.lower()}_unreadable", "bad", "SURE", "Lecture impossible", f"ORBIT n'a pas pu lire ses résultats ({type(error).__name__}).", 0)]
    return out


def ideas(games, evidence):
    out = []
    for idea in lab.IDEAS:
        before = lab.past(evidence["ideas"].get(idea.id, {}))
        live = lab.verdict(idea, games)
        out.append({"id": idea.id, "source": idea.source, "target": idea.target, "title": idea.title, "question": idea.question, "unit": idea.unit, "past": before,
                    "seasons": evidence["ideas"].get(idea.id, {}), "live": live, "now": lab.run(idea, games), "used": idea.id in lab.IN_USE, "decision": lab.decision(before, live, idea.id in lab.IN_USE)})
    return out
