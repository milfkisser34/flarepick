import sys
from pathlib import Path

from PyQt6.QtCore import QStandardPaths

from modules.userdata import Userdata
from interface import Application


def data_directory():
    frozen = getattr(sys, "frozen", False)
    program = Path(sys.executable if frozen else __file__).resolve()
    project = program.parent
    if frozen:
        project = next(
            (directory for directory in program.parents if (directory / "main.py").is_file()),
            None
        )
    if project is not None:
        userdata = project / "userdata"
        if (userdata / "flarepick.sqlite3").is_file():
            return userdata
    app_data = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))
    previous_data = app_data.with_name("FlarePick")
    if not (app_data / "flarepick.sqlite3").is_file() and (previous_data / "flarepick.sqlite3").is_file():
        return previous_data
    return app_data


if __name__ == "__main__":
    app = Application()
    sys.exit(app.show(Userdata(data_directory())))
