import os

import pytest
from PIL import ExifTags, Image
from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QFileDialog, QInputDialog, QMessageBox
)

from database import Database
from interface import GUI, PATH_ROLE
from modules.userdata import Userdata


@pytest.fixture(scope="module")
def app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(app, tmp_path):
    database = Database(tmp_path / "flarepick.sqlite3")
    window = GUI(Userdata(tmp_path), database)
    window.initialize()
    window.show()
    app.processEvents()
    yield window
    window.close()
    database.close()


def click_photo(window, row, modifier=Qt.KeyboardModifier.NoModifier):
    item = window.thumbnails.item(row)
    window.thumbnails.scrollToItem(item)
    QTest.mouseClick(
        window.thumbnails.viewport(), Qt.MouseButton.LeftButton, modifier,
        window.thumbnails.visualItemRect(item).center()
    )


def test_folder_and_collection_workflow(window, tmp_path, monkeypatch):
    first = tmp_path / "01 Камера.jpg"
    second = tmp_path / "02.png"
    broken = tmp_path / "03.jpg"
    unsupported = tmp_path / "04.txt"
    exif = Image.Exif()
    exif[ExifTags.Base.Model] = "Test camera"
    exif[ExifTags.Base.Orientation] = 6
    Image.new("RGB", (140, 80), "#2b817d").save(first, exif=exif)
    Image.new("RGB", (60, 130), "#b15d4d").save(second)
    broken.write_bytes(b"broken")
    unsupported.touch()
    original = first.read_bytes()

    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *args: str(tmp_path))
    window.open_folder()
    assert window.thumbnails.count() == 3
    assert window.preview_path == str(first)
    assert window.current_pixmap.height() > window.current_pixmap.width()
    assert window.exif_values["Camera"].text() == "Test camera"
    assert not window.previous_button.isEnabled()
    window.next_button.click()
    assert window.preview_path == str(second)
    assert window.exif_values["Camera"].text() == "—"
    window.next_button.click()
    assert window.preview_path == str(broken)
    assert "Cannot open image" in window.preview.text()
    assert not window.next_button.isEnabled()
    window.previous_button.click()
    assert window.preview_path == str(second)
    click_photo(window, 0)
    assert window.preview_path == str(first)
    click_photo(window, 1, Qt.KeyboardModifier.ShiftModifier)
    assert len(window.thumbnails.selectedItems()) == 2
    assert window.add_collection_button.isEnabled()

    monkeypatch.setattr(QInputDialog, "getText", lambda *args: ("Selection", True))
    collection = window.create_collection()
    assert window.active_collection_id == collection
    assert "empty" in window.preview.text()
    monkeypatch.setattr(QFileDialog, "getOpenFileNames", lambda *args: (
        [str(first), str(second), str(broken), str(unsupported)], ""
    ))
    window.add_photos_button.click()
    assert window.thumbnails.count() == 3
    assert "Skipped: 1" in window.statusBar().currentMessage()

    click_photo(window, 0)
    click_photo(window, 1, Qt.KeyboardModifier.ShiftModifier)
    window.status_buttons[0].click()
    assert len(window.database.get_photos(collection, "picked")) == 2
    window.status_filter.setCurrentIndex(window.status_filter.findData("picked"))
    assert len(window.visible_pictures()) == 2
    click_photo(window, 0)
    window.status_buttons[1].click()
    assert window.preview_path == str(second)
    assert len(window.visible_pictures()) == 1
    window.status_buttons[2].click()
    assert window.preview.text() == "No photos match this status"
    assert not window.remove_button.isEnabled()
    window.status_filter.setCurrentIndex(window.status_filter.findData("rejected"))
    assert window.preview_path == str(first)

    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.No)
    window.remove_button.click()
    assert len(window.database.get_photos(collection)) == 3
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes)
    window.remove_button.click()
    assert len(window.database.get_photos(collection)) == 2
    assert first.read_bytes() == original

    monkeypatch.setattr(QInputDialog, "getText", lambda *args: ("Renamed", True))
    window.rename_button.click()
    assert window.collections.currentItem().text() == "Renamed"
    window.delete_button.click()
    assert window.database.get_collections() == []
    assert window.active_collection_id is None
    assert window.thumbnails.count() == 3
    assert first.read_bytes() == original


def test_unavailable_photo_keeps_saved_record(window, tmp_path, monkeypatch):
    photo = tmp_path / "missing.jpg"
    collection = window.database.create_collection("Missing originals")
    window.database.add_photo(collection, photo)
    window.load_collections(collection)
    window.select_collection(window.collections.currentItem())

    assert window.thumbnails.currentItem().data(PATH_ROLE) == str(photo)
    assert "File not found" in window.preview.text()
    window.status_buttons[0].click()
    assert len(window.database.get_photos(collection, "picked")) == 1
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes)
    window.remove_button.click()
    assert window.database.get_photos(collection) == []
    assert "empty" in window.preview.text()


def test_add_to_collection_dialog_uses_all_selected_photos(window, tmp_path, monkeypatch):
    paths = [tmp_path / "01.jpg", tmp_path / "02.png"]
    for path in paths:
        Image.new("RGB", (80, 60)).save(path)
    collection = window.database.create_collection("Destination")
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *args: str(tmp_path))
    window.open_folder()
    click_photo(window, 1, Qt.KeyboardModifier.ShiftModifier)
    assert len(window.thumbnails.selectedItems()) == 2

    def press_dialog_button(button):
        dialog = window.findChildren(QDialog)[-1]
        dialog.findChild(QDialogButtonBox).button(button).click()

    QTimer.singleShot(0, lambda: press_dialog_button(QDialogButtonBox.StandardButton.Cancel))
    window.add_collection_button.click()
    assert window.database.get_photos(collection) == []
    QTimer.singleShot(0, lambda: press_dialog_button(QDialogButtonBox.StandardButton.Ok))
    window.add_collection_button.click()
    assert [row["path"] for row in window.database.get_photos(collection)] == [
        str(path.resolve()) for path in paths
    ]
    assert window.active_collection_id is None
