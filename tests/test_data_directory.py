import main


def test_uses_existing_checkout_database(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "__file__", str(tmp_path / "main.py"))
    (tmp_path / "main.py").touch()
    userdata = tmp_path / "userdata"
    userdata.mkdir()
    (userdata / "flarepick.sqlite3").touch()

    assert main.data_directory() == userdata


def test_keeps_database_from_previous_application_name(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "__file__", str(tmp_path / "main.py"))
    app_data = tmp_path / "current-data"
    monkeypatch.setattr(main.QStandardPaths, "writableLocation", lambda location: str(app_data))
    previous_data = tmp_path / "FlarePick"
    previous_data.mkdir()
    (previous_data / "flarepick.sqlite3").touch()

    assert main.data_directory() == previous_data

    app_data.mkdir()
    (app_data / "flarepick.sqlite3").touch()
    assert main.data_directory() == app_data
