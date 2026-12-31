#!/usr/bin/env python3
"""Write JUPITER's e-mails. Usage: morning_mail.py DATA_DIR OUTPUT_FOLDER [evening | ultimate | when] (prints the subject).

Morning: last night judged. With "evening": the five intuitions before tonight's games.
With "ultimate": the ultimate intuition, locked one hour before the first game. With "when":
nothing is drawn, it prints the time (UTC) at which that e-mail must leave, or "aucun match".

Gmail removes background colours, so the page is sent as one picture:
  mail.png   the picture, to attach inline
  mail.html  the short body that shows it and links to the site
  mail.txt   the same news in words, for a client without pictures
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from jupiter import mail  # noqa: E402


def picture(page, output):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as tool:
        browser = tool.chromium.launch()
        tab = browser.new_page(viewport={"width": 400, "height": 800}, device_scale_factor=2)
        tab.set_content(f'<meta charset="utf-8"><body style="margin:0">{page}</body>')
        tab.locator("body > div").screenshot(path=str(output))
        browser.close()


if __name__ == "__main__":
    data, now, kind = Path(sys.argv[1]) / "jupiter", datetime.now(timezone.utc), "".join(sys.argv[3:])
    if kind == "when":
        time = mail.ultimate_time(data, now)
        print(time.isoformat() if time else "aucun match")
        sys.exit()
    subject, page, words = {"evening": mail.evening, "ultimate": mail.ultimate, "": mail.build}[kind](data, now)
    folder = Path(sys.argv[2])
    folder.mkdir(parents=True, exist_ok=True)
    picture(page, folder / "mail.png")
    (folder / "mail.html").write_text(mail.body(words), encoding="utf-8")
    (folder / "mail.txt").write_text(words, encoding="utf-8")
    print(subject)
