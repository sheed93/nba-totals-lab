#!/usr/bin/env python3
"""Write JUPITER's morning e-mail. Usage: morning_mail.py DATA_DIR OUTPUT.html (prints the subject)."""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from jupiter import mail  # noqa: E402

if __name__ == "__main__":
    subject, page = mail.build(Path(sys.argv[1]) / "jupiter", datetime.now(timezone.utc))
    Path(sys.argv[2]).write_text(page, encoding="utf-8")
    print(subject)
