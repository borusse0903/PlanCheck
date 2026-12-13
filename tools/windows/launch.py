"""Startet die mitgelieferte GUI mit sichtbarer Fehlermeldung beim Start."""

import ctypes
import os
from pathlib import Path
import sys
import traceback


def main():
    try:
        from plancheck.gui.app import main as run
        return run()
    except Exception:
        directory = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "PlanCheck"
        log = directory / "startup.log"
        message = "PlanCheck konnte nicht gestartet werden."
        try:
            directory.mkdir(parents=True, exist_ok=True)
            log.write_text(traceback.format_exc(), encoding="utf-8")
            message += f"\n\nDetails: {log}"
        except OSError:
            message += "\nBitte prüfe, ob das ZIP vollständig entpackt wurde."
        ctypes.windll.user32.MessageBoxW(None, message, "PlanCheck 0.14.1", 0x10)
        return 1


if __name__ == "__main__":
    sys.exit(main())
