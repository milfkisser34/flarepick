import sqlite3

import pytest

from database import Database


@pytest.fixture
def database(tmp_path):
    database = Database(tmp_path / "flarepick.sqlite3")
    yield database
    database.close()


def test_collections_create_rename_and_delete(database):
    first = database.create_collection("  First  ")
    second = database.create_collection("Second")
    with pytest.raises(sqlite3.IntegrityError):
        database.create_collection("First")
    with pytest.raises(sqlite3.IntegrityError):
        database.rename_collection(second, "First")
    database.rename_collection(second, "Renamed")
    assert [(row["id"], row["name"]) for row in database.get_collections()] == [
        (first, "First"), (second, "Renamed")
    ]
    database.delete_collection(first)
    assert [row["name"] for row in database.get_collections()] == ["Renamed"]


@pytest.mark.parametrize("invalid_name", [" ", "with\nnewline", "a" * 81])
def test_invalid_collection_name(database, invalid_name):
    collection = database.create_collection("Original")
    with pytest.raises(ValueError):
        database.create_collection(invalid_name)
    with pytest.raises(ValueError):
        database.rename_collection(collection, invalid_name)
    assert database.get_collections()[0]["name"] == "Original"


def test_normalized_paths_and_statuses_persist(tmp_path):
    path = tmp_path / "flarepick.sqlite3"
    image = tmp_path / "photo.jpg"
    image.touch()
    alias = tmp_path / "alias.jpg"
    alias.symlink_to(image)
    database = Database(path)
    try:
        first = database.create_collection("First")
        second = database.create_collection("Second")
        assert database.add_photos(first, [image, alias]) == 1
        assert database.add_photo(second, image)
        photo = database.get_photos(first, "unmarked")[0]
        database.set_status(photo["id"], first, "rejected")
        assert len(database.get_photos(first, "rejected")) == 1
        database.set_status(photo["id"], first, "picked")
        assert database.get_photos(first, "rejected") == []
        assert not database.add_photo(first, alias)
        database.rename_collection(first, "Renamed")
    finally:
        database.close()

    reopened = Database(path)
    try:
        assert reopened.get_collections()[0]["name"] == "Renamed"
        assert reopened.get_photos(first, "picked")[0]["path"] == str(image.resolve())
        assert reopened.get_photos(second, "unmarked")[0]["path"] == str(image.resolve())
    finally:
        reopened.close()


def test_batch_import_and_marking_rollback(database, tmp_path):
    collection = database.create_collection("Demo")
    paths = [tmp_path / "allowed.jpg", tmp_path / "blocked.jpg"]
    database.conn.executescript("""
        CREATE TRIGGER reject_import BEFORE INSERT ON photos
        WHEN NEW.path LIKE '%/blocked.jpg'
        BEGIN
            SELECT RAISE(ABORT, 'Test import failure');
        END;
    """)
    with pytest.raises(sqlite3.IntegrityError):
        database.add_photos(collection, paths)
    assert database.get_photos(collection) == []
    with pytest.raises(sqlite3.IntegrityError):
        database.add_photo(collection + 1, paths[0])
    assert database.add_photo(collection, paths[0])
    photo = database.get_photos(collection)[0]
    with pytest.raises(sqlite3.IntegrityError):
        database.set_status(photo["id"], collection, "invalid")
    assert database.get_photos(collection)[0]["status"] == "unmarked"


def test_remove_and_cascade_leave_originals(database, tmp_path):
    image = tmp_path / "photo.jpg"
    image.write_bytes(b"original")
    first = database.create_collection("First")
    second = database.create_collection("Second")
    database.add_photo(first, image)
    database.add_photo(second, image)
    photo = database.get_photos(first)[0]
    database.remove_photo(photo["id"], second)
    assert len(database.get_photos(first)) == 1
    database.remove_photo(photo["id"], first)
    assert database.get_photos(first) == []
    assert len(database.get_photos(second)) == 1
    database.delete_collection(second)
    assert database.get_photos(second) == []
    assert image.read_bytes() == b"original"


def test_locked_database_leaves_status_unchanged(tmp_path):
    path = tmp_path / "locked.sqlite3"
    database = Database(path)
    blocker = sqlite3.connect(path)
    try:
        collection = database.create_collection("Demo")
        database.add_photo(collection, tmp_path / "photo.jpg")
        photo_id = database.get_photos(collection)[0]["id"]
        blocker.execute("BEGIN IMMEDIATE")
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            database.set_status(photo_id, collection, "picked")
        assert database.get_photos(collection)[0]["status"] == "unmarked"
    finally:
        blocker.close()
        database.close()
