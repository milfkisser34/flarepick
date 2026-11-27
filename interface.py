
import sqlite3
import sys
from pathlib import Path

from database import Database
from modules.photo_metadata import EXIF_FIELDS, MISSING_VALUE, read_exif
from modules.userdata import Userdata

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QFileDialog,
    QVBoxLayout, QHBoxLayout, QFormLayout, QComboBox, QStyle,

    QPushButton, QLabel,
    QListWidget, QListWidgetItem,

    QListView, QSizePolicy, QInputDialog, QMessageBox, QLineEdit,
    QAbstractItemView, QDialog, QDialogButtonBox
)
from PyQt6.QtCore import Qt, QSize, QEvent, QItemSelectionModel, QSignalBlocker
from PyQt6.QtGui import (
    QPixmap, QIcon, QImageReader, QImageIOHandler, QAction, QKeySequence, QShortcut
)


APP_NAME = "Flarepick"
APP_ID = "org.flarepick"
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}
STATUS_LABELS = {"unmarked": "Unmarked", "picked": "Picked", "rejected": "Rejected"}
PATH_ROLE = Qt.ItemDataRole.UserRole
ID_ROLE = PATH_ROLE + 1
STATUS_ROLE = PATH_ROLE + 2
UNAVAILABLE_ROLE = PATH_ROLE + 3


def supported_image(path):
    path = Path(path)
    try:
        return path.suffix.lower() in IMAGE_EXTENSIONS and path.is_file()
    except OSError:
        return False


def image_reader(path, bounds):
    reader = QImageReader(path)
    reader.setAutoTransform(True)
    size = reader.size()
    if size.isValid() and bounds.isValid() and not bounds.isEmpty():
        if reader.transformation().value & QImageIOHandler.Transformation.TransformationRotate90.value:
            bounds = bounds.transposed()
        if size.width() > bounds.width() or size.height() > bounds.height():
            reader.setScaledSize(size.scaled(bounds, Qt.AspectRatioMode.KeepAspectRatio))
    return reader


class GUI(QMainWindow):
    def __init__(self, userdata: Userdata, database: Database):
        super().__init__()
        self.database = database
        self.active_collection_id = None
        self.folder = None
        self.folder_paths = []
        self.preview_path = None
        self.current_pixmap = None
        self.empty_message = ""

    def initialize(self) -> None:
        self.setWindowTitle(APP_NAME)
        self.resize(1100, 700)
        self.setMinimumSize(850, 550)

        self.create_menu()
        self.create_ui()
        self.load_collections(select_first=True)
        self.select_collection(self.collections.currentItem())

    def create_menu(self) -> None:
        menu = self.menuBar()
        menu.setNativeMenuBar(True)

        file_menu = menu.addMenu("File")
        help_menu = menu.addMenu("Help")

        create_action = QAction("Create Collection", self)
        create_action.setShortcut(QKeySequence.StandardKey.New)
        create_action.triggered.connect(lambda: self.create_collection())
        open_action = QAction("Open Folder", self)
        open_action.setShortcut(QKeySequence.StandardKey.Open)
        open_action.triggered.connect(self.open_folder)
        self.add_photos_action = QAction("Add Photos", self)
        self.add_photos_action.triggered.connect(self.add_photos)
        self.add_collection_action = QAction("Add to Collection", self)
        self.add_collection_action.triggered.connect(self.add_to_collection)

        exit_action = QAction(f"Quit {APP_NAME}", self)
        exit_action.setShortcut(QKeySequence.StandardKey.Quit)
        exit_action.setMenuRole(QAction.MenuRole.QuitRole)
        exit_action.triggered.connect(QApplication.instance().quit)

        file_menu.addAction(create_action)
        file_menu.addAction(open_action)
        file_menu.addAction(self.add_photos_action)
        file_menu.addAction(self.add_collection_action)
        file_menu.addSeparator()
        file_menu.addAction(exit_action)

        quick_start = QAction("Quick Start", self)
        quick_start.setShortcut("F1")
        quick_start.triggered.connect(lambda: QMessageBox.information(
            self, f"{APP_NAME} Quick Start",
            "Open a folder, select photos, and click Add to Collection. "
            "In a collection, mark photos with Pick, Reject, or Unmark and use the status filter."
        ))
        help_menu.addAction(quick_start)
        help_menu.addAction(f"About {APP_NAME}", lambda: QMessageBox.about(
            self, f"About {APP_NAME}", f"{APP_NAME} organizes and culls local JPEG and PNG photos."
        ))

    def create_ui(self) -> None:
        central = QWidget()
        outer = QHBoxLayout(central)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(12)

        sidebar = QWidget()
        sidebar.setFixedWidth(180)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_layout.addWidget(QLabel("Collections"))
        self.collections = QListWidget()
        self.collections.currentItemChanged.connect(self.select_collection)
        sidebar_layout.addWidget(self.collections, 1)

        controls = QHBoxLayout()
        create_button = QPushButton("+")
        create_button.setToolTip("Create Collection")
        create_button.clicked.connect(lambda: self.create_collection())
        self.rename_button = QPushButton("✎")
        self.rename_button.setToolTip("Rename Collection")
        self.rename_button.clicked.connect(self.rename_collection)
        self.delete_button = QPushButton("−")
        self.delete_button.setToolTip("Delete Collection")
        self.delete_button.clicked.connect(self.delete_collection)
        for button in (create_button, self.rename_button, self.delete_button):
            button.setFixedWidth(32)
            controls.addWidget(button)
        controls.addStretch()
        sidebar_layout.addLayout(controls)
        outer.addWidget(sidebar)

        content = QWidget()
        layout = QVBoxLayout(content)
        outer.addWidget(content, 1)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        toolbar = QHBoxLayout()
        layout.addLayout(toolbar)
        self.folder_button = QPushButton("Folder")
        self.folder_button.clicked.connect(self.show_folder)
        toolbar.addWidget(self.folder_button)
        open_folder_button = QPushButton("Open Folder")
        open_folder_button.clicked.connect(self.open_folder)
        toolbar.addWidget(open_folder_button)
        self.add_photos_button = QPushButton("Add Photos")
        self.add_photos_button.clicked.connect(self.add_photos)
        toolbar.addWidget(self.add_photos_button)
        self.add_collection_button = QPushButton("Add to Collection")
        self.add_collection_button.clicked.connect(self.add_to_collection)
        toolbar.addWidget(self.add_collection_button)
        toolbar.addStretch()
        self.status_filter = QComboBox()
        self.status_filter.setAccessibleName("Photo status filter")
        self.status_filter.addItem("All", "all")
        for status, label in STATUS_LABELS.items():
            self.status_filter.addItem(label, status)
        self.status_filter.currentIndexChanged.connect(self.apply_filter)
        toolbar.addWidget(self.status_filter)

        self.preview = QLabel("Select a photo")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumHeight(170)
        self.preview.setSizePolicy(
            QSizePolicy.Policy.Ignored,
            QSizePolicy.Policy.Ignored
        )
        self.preview.setTextFormat(Qt.TextFormat.PlainText)
        self.preview.setWordWrap(True)
        self.preview.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.preview.setStyleSheet("""
            QLabel {
                background-color: #1c1c1e;
                color: #8e8e93;
                border-radius: 10px;
            }
        """)

        self.preview.installEventFilter(self)

        layout.addWidget(self.preview, 1)

        navigation = QHBoxLayout()
        layout.addLayout(navigation)
        self.previous_button = QPushButton("Previous")
        self.previous_button.clicked.connect(lambda: self.step_picture(-1))
        navigation.addWidget(self.previous_button)
        self.next_button = QPushButton("Next")
        self.next_button.clicked.connect(lambda: self.step_picture(1))
        navigation.addWidget(self.next_button)
        self.photo_status = QLabel()
        navigation.addWidget(self.photo_status, 1)

        actions = QHBoxLayout()
        layout.addLayout(actions)
        self.status_buttons = []
        for text, status, key in (
            ("Pick", "picked", "P"), ("Reject", "rejected", "X"), ("Unmark", "unmarked", "U")
        ):
            button = QPushButton(text)
            button.clicked.connect(lambda checked, value=status: self.mark_pictures(value))
            actions.addWidget(button)
            self.status_buttons.append(button)
            shortcut = QShortcut(QKeySequence(key), content)
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            shortcut.activated.connect(button.click)
        self.remove_button = QPushButton("Remove from Collection")
        self.remove_button.clicked.connect(self.remove_pictures)
        actions.addWidget(self.remove_button)
        actions.addStretch()
        for key, button in (("Left", self.previous_button), ("Right", self.next_button)):
            shortcut = QShortcut(QKeySequence(key), self.preview)
            shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
            shortcut.activated.connect(button.click)

        self.thumbnails = QListWidget()
        self.thumbnails.setSelectionMode(
            QAbstractItemView.SelectionMode.ExtendedSelection
        )
        self.thumbnails.itemSelectionChanged.connect(self.update_selection)
        self.thumbnails.setViewMode(QListView.ViewMode.IconMode)
        self.thumbnails.setFlow(QListView.Flow.LeftToRight)
        self.thumbnails.setWrapping(True)
        self.thumbnails.setMovement(QListView.Movement.Static)
        self.thumbnails.setResizeMode(QListView.ResizeMode.Adjust)
        self.thumbnails.setIconSize(QSize(110, 80))
        self.thumbnails.setGridSize(QSize(125, 122))
        self.thumbnails.setFixedHeight(145)
        self.thumbnails.setSpacing(4)
        self.thumbnails.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.thumbnails.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.thumbnails.setStyleSheet("""
            QListWidget {
                background: transparent;
                border: none;
            }

            QListWidget::item {
                border-radius: 6px;
                padding: 4px;
            }

            QListWidget::item:selected {
                background: palette(highlight);
            }
        """)

        self.thumbnails.currentItemChanged.connect(self.update_selection)

        layout.addWidget(self.thumbnails)

        metadata = QWidget()
        metadata.setFixedWidth(200)
        metadata_layout = QVBoxLayout(metadata)
        metadata_layout.setContentsMargins(0, 0, 0, 0)
        metadata_layout.addWidget(QLabel("EXIF"))
        form = QFormLayout()
        metadata_layout.addLayout(form)
        self.exif_values = {}
        for key in EXIF_FIELDS:
            value = QLabel(MISSING_VALUE)
            value.setTextFormat(Qt.TextFormat.PlainText)
            value.setWordWrap(True)
            form.addRow(key, value)
            self.exif_values[key] = value
        self.exif_message = QLabel()
        self.exif_message.setWordWrap(True)
        metadata_layout.addWidget(self.exif_message)
        metadata_layout.addStretch()
        outer.addWidget(metadata)

        self.setCentralWidget(central)

    def load_collections(self, selected_id=None, select_first=False) -> None:
        if selected_id is None:
            selected_id = self.active_collection_id
        try:
            collections = self.database.get_collections()
        except sqlite3.Error as error:
            QMessageBox.critical(self, "Database error", str(error))
            return
        with QSignalBlocker(self.collections):
            self.collections.clear()
            for collection in collections:
                item = QListWidgetItem(collection["name"])
                item.setData(ID_ROLE, collection["id"])
                self.collections.addItem(item)
                if collection["id"] == selected_id:
                    self.collections.setCurrentItem(item)
            if select_first and self.collections.currentItem() is None:
                self.collections.setCurrentRow(0)

    def select_collection(self, current, previous=None) -> None:
        self.active_collection_id = (
            current.data(ID_ROLE) if current else None
        )
        enabled = current is not None
        self.rename_button.setEnabled(enabled)
        self.delete_button.setEnabled(enabled)
        self.add_photos_button.setEnabled(enabled)
        self.add_photos_action.setEnabled(enabled)
        self.status_filter.setEnabled(enabled)
        self.folder_button.setEnabled(self.folder is not None and enabled)
        with QSignalBlocker(self.status_filter):
            self.status_filter.setCurrentIndex(0)
        self.load_pictures()

    def open_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Open Folder")
        if not folder:
            return
        try:
            paths = sorted(
                (str(path) for path in Path(folder).iterdir() if supported_image(path)),
                key=str.casefold
            )
        except OSError as error:
            QMessageBox.warning(self, "Cannot open folder", str(error))
            return
        self.folder = Path(folder)
        self.folder_paths = paths
        self.show_folder()

    def show_folder(self) -> None:
        with QSignalBlocker(self.collections):
            self.collections.setCurrentRow(-1)
            self.collections.clearSelection()
        self.select_collection(None)

    def save_collection_name(self, title, save, name="", parent=None):
        parent = parent or self
        while True:
            name, accepted = QInputDialog.getText(
                parent, title, "Collection name:", QLineEdit.EchoMode.Normal, name
            )
            if not accepted:
                return None
            name = name.strip()
            try:
                return name, save(name)
            except ValueError:
                message = "Enter a name of 1–80 characters on one line."
            except sqlite3.IntegrityError:
                message = "A collection with this name already exists."
            except sqlite3.Error as error:
                QMessageBox.critical(parent, title, str(error))
                return None
            QMessageBox.warning(parent, "Invalid name", message)

    def create_collection(self, parent=None):
        result = self.save_collection_name(
            "Create Collection", self.database.create_collection, parent=parent
        )
        if result is None:
            return None
        _, collection_id = result
        if parent is None:
            self.load_collections(collection_id)
            self.select_collection(self.collections.currentItem())
        else:
            self.load_collections()
        return collection_id

    def rename_collection(self) -> None:
        current = self.collections.currentItem()
        if current is None:
            return
        result = self.save_collection_name(
            "Rename Collection",
            lambda name: self.database.rename_collection(self.active_collection_id, name),
            current.text()
        )
        if result is not None:
            current.setText(result[0])

    def delete_collection(self) -> None:
        current = self.collections.currentItem()
        if current is None:
            return
        answer = QMessageBox.question(
            self, "Delete Collection",
            f'Delete "{current.text()}"? Original image files will be kept.',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.database.delete_collection(self.active_collection_id)
        except sqlite3.Error as error:
            QMessageBox.critical(self, "Cannot delete collection", str(error))
            return
        self.load_collections(select_first=True)
        self.select_collection(self.collections.currentItem())

    def add_photos(self) -> None:
        if self.active_collection_id is None:
            return
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Add Photos", str(self.folder or ""),
            "Photos (*.jpg *.jpeg *.png *.JPG *.JPEG *.PNG)"
        )
        if paths:
            self.import_photos(self.active_collection_id, paths)

    def add_to_collection(self) -> None:
        paths = [item.data(PATH_ROLE) for item in self.thumbnails.selectedItems()]
        if not paths:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Add to Collection")
        layout = QVBoxLayout(dialog)
        destinations = QListWidget()
        layout.addWidget(destinations)
        create_button = QPushButton("Create Collection")
        layout.addWidget(create_button)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        layout.addWidget(buttons)
        ok_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
        ok_button.setEnabled(False)

        def refresh(selected_id=None):
            try:
                collections = self.database.get_collections()
            except sqlite3.Error as error:
                QMessageBox.critical(dialog, "Database error", str(error))
                return
            destinations.clear()
            for collection in collections:
                item = QListWidgetItem(collection["name"])
                item.setData(ID_ROLE, collection["id"])
                destinations.addItem(item)
                if collection["id"] == selected_id:
                    destinations.setCurrentItem(item)
            if destinations.currentItem() is None and destinations.count():
                destinations.setCurrentRow(0)

        def create_destination():
            collection_id = self.create_collection(parent=dialog)
            if collection_id is not None:
                refresh(collection_id)

        destinations.currentItemChanged.connect(
            lambda current, previous: ok_button.setEnabled(current is not None)
        )
        create_button.clicked.connect(create_destination)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        refresh()
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        current = destinations.currentItem()
        if current is not None:
            self.import_photos(current.data(ID_ROLE), paths)

    def import_photos(self, collection_id, paths) -> None:
        valid = [path for path in paths if supported_image(path)]
        try:
            added = self.database.add_photos(collection_id, valid)
        except (sqlite3.Error, OSError, RuntimeError) as error:
            QMessageBox.critical(self, "Cannot add photos", str(error))
            return
        if added and collection_id == self.active_collection_id:
            self.load_pictures(self.preview_path)
        self.statusBar().showMessage(
            f"Added: {added}    Already in collection: {len(valid) - added}    "
            f"Skipped: {len(paths) - len(valid)}", 8000
        )

    def load_pictures(self, preferred_path=None) -> None:
        in_collection = self.active_collection_id is not None
        self.empty_message = (
            "This collection is empty. Click Add Photos to get started." if in_collection else
            "No supported photos in this folder" if self.folder else
            "Open a folder or create a collection to get started"
        )
        self.preview_path = None
        error = None
        with QSignalBlocker(self.thumbnails):
            self.thumbnails.clear()
            try:
                photos = self.database.get_photos(self.active_collection_id) if in_collection else [
                    {"path": path, "id": None, "status": None} for path in self.folder_paths
                ]
            except sqlite3.Error as exc:
                self.empty_message = "Cannot load photos"
                photos = []
                error = str(exc)
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                for photo in photos:
                    item = self.thumbnail_item(photo)
                    self.thumbnails.addItem(item)
                    if preferred_path == photo["path"]:
                        self.thumbnails.setCurrentItem(item)
            finally:
                QApplication.restoreOverrideCursor()
        self.apply_filter()
        if error is not None:
            QMessageBox.critical(self, "Database error", error)

    def thumbnail_item(self, photo):
        path = photo["path"]
        image = image_reader(path, self.thumbnails.iconSize()).read()
        item = QListWidgetItem()
        item.setData(PATH_ROLE, path)
        item.setData(ID_ROLE, photo["id"])
        item.setData(STATUS_ROLE, photo["status"])
        item.setData(UNAVAILABLE_ROLE, image.isNull())
        item.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_FileIcon)
                     if image.isNull() else QIcon(QPixmap.fromImage(image)))
        self.update_thumbnail_label(item)
        return item

    def update_thumbnail_label(self, item) -> None:
        path = item.data(PATH_ROLE)
        name = Path(path).name
        status = item.data(STATUS_ROLE)
        unavailable = item.data(UNAVAILABLE_ROLE)
        label = (f"[{STATUS_LABELS[status]}] " if status else "") + name
        if unavailable:
            label += " (unavailable)"
        item.setText(label)
        item.setToolTip(f"{label}\n{path}")

    def apply_filter(self) -> None:
        status = self.status_filter.currentData()
        current = self.thumbnails.currentItem()
        first = None
        with QSignalBlocker(self.thumbnails):
            for row in range(self.thumbnails.count()):
                item = self.thumbnails.item(row)
                visible = status == "all" or item.data(STATUS_ROLE) == status
                item.setHidden(not visible)
                if not visible:
                    item.setSelected(False)
                elif first is None:
                    first = item
            if current is None or current.isHidden() or not current.isSelected():
                self.thumbnails.setCurrentItem(first, QItemSelectionModel.SelectionFlag.ClearAndSelect)
        self.update_selection()

    def visible_pictures(self):
        return [item for row in range(self.thumbnails.count())
                if not (item := self.thumbnails.item(row)).isHidden()]

    def update_selection(self) -> None:
        selected = self.thumbnails.selectedItems()
        current = self.thumbnails.currentItem()
        if current not in selected:
            current = selected[0] if selected else None
            if current is not None:
                with QSignalBlocker(self.thumbnails):
                    self.thumbnails.setCurrentItem(current, QItemSelectionModel.SelectionFlag.NoUpdate)
        visible = self.visible_pictures()
        position = visible.index(current) if current is not None else -1
        self.previous_button.setEnabled(position > 0)
        self.next_button.setEnabled(position + 1 < len(visible))
        self.add_collection_button.setEnabled(bool(selected))
        self.add_collection_action.setEnabled(bool(selected))
        can_edit = bool(selected) and self.active_collection_id is not None
        for button in [*self.status_buttons, self.remove_button]:
            button.setEnabled(can_edit)
        if current is None:
            self.preview_path = self.current_pixmap = None
            message = self.empty_message
            if visible:
                message = "Select a photo"
            elif self.thumbnails.count():
                message = "No photos match this status"
            self.preview.setText(message)
            self.photo_status.clear()
            self.update_exif({})
            return
        status = current.data(STATUS_ROLE)
        detail = f"{position + 1} / {len(visible)}"
        if status:
            detail += f"  ·  {STATUS_LABELS[status]}"
        if len(selected) > 1:
            detail += f"  ·  {len(selected)} selected"
        self.photo_status.setText(detail)
        self.select_picture(current)

    def step_picture(self, offset) -> None:
        visible = self.visible_pictures()
        current = self.thumbnails.currentItem()
        position = visible.index(current) if current in visible and current.isSelected() else -1
        next_position = position + offset
        if 0 <= next_position < len(visible):
            item = visible[next_position]
            self.thumbnails.setCurrentItem(item, QItemSelectionModel.SelectionFlag.ClearAndSelect)
            self.thumbnails.scrollToItem(item)

    def mark_pictures(self, status) -> None:
        selected = self.thumbnails.selectedItems()
        if self.active_collection_id is None or not selected:
            return
        try:
            self.database.set_statuses(
                [item.data(ID_ROLE) for item in selected], self.active_collection_id, status
            )
        except sqlite3.Error as error:
            QMessageBox.critical(self, "Cannot save photo status", str(error))
            return
        for item in selected:
            item.setData(STATUS_ROLE, status)
            self.update_thumbnail_label(item)
        self.apply_filter()

    def remove_pictures(self) -> None:
        selected = self.thumbnails.selectedItems()
        if self.active_collection_id is None or not selected:
            return
        answer = QMessageBox.question(
            self, "Remove from Collection",
            f"Remove {len(selected)} selected photo(s)? Original image files will be kept.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.database.remove_photos(
                [item.data(ID_ROLE) for item in selected], self.active_collection_id
            )
        except sqlite3.Error as error:
            QMessageBox.critical(self, "Cannot remove photos", str(error))
            return
        self.load_pictures()

    def select_picture(self, current) -> None:
        path = current.data(PATH_ROLE)
        if path == self.preview_path:
            return
        self.preview_path = path
        self.current_pixmap = None
        self.update_exif({})
        bounds = self.preview.size().expandedTo(self.size()) * self.devicePixelRatio()
        reader = image_reader(path, bounds)
        image = reader.read()
        if image.isNull():
            heading = ("File not found" if reader.error() == QImageReader.ImageReaderError.FileNotFoundError
                       else "Cannot open image")
            self.preview.setText(f"{heading}\n{path}\n{reader.errorString()}")
            return
        self.current_pixmap = QPixmap.fromImage(image)
        self.update_preview()
        self.update_exif(*read_exif(path))

    def update_exif(self, values, message="") -> None:
        for key, label in self.exif_values.items():
            label.setText(values.get(key, MISSING_VALUE))
        self.exif_message.setText(message)

    def update_preview(self) -> None:
        if self.current_pixmap is None:
            return

        size = self.preview.contentsRect().size()

        if size.width() <= 0 or size.height() <= 0:
            return

        ratio = self.preview.devicePixelRatio()
        pixmap = self.current_pixmap.scaled(
            size * ratio,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        pixmap.setDevicePixelRatio(ratio)
        self.preview.setPixmap(pixmap)

    def eventFilter(self, obj, event):
        if obj is self.preview and event.type() == QEvent.Type.Resize:
            self.update_preview()

        return super().eventFilter(obj, event)



class Application:
    def __init__(self, argv=sys.argv):
        self.app = QApplication(argv)
        self.app.setApplicationName(APP_NAME)
        self.app.setApplicationDisplayName(APP_NAME)
        self.app.setDesktopFileName(APP_ID)

    def show(self, userdata: Userdata):
        try:
            database = Database(userdata.join("flarepick.sqlite3"))
        except (sqlite3.Error, OSError) as error:
            QMessageBox.critical(None, f"Cannot open {APP_NAME} database", str(error))
            return 1
        try:
            self.gui = GUI(userdata, database)
            self.gui.initialize()
            self.gui.show()
            self.gui.raise_()
            self.gui.activateWindow()
            return self.app.exec()
        finally:
            database.close()
