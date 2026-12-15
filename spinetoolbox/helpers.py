######################################################################################################################
# Copyright (C) 2017-2022 Spine project consortium
# Copyright Spine Toolbox contributors
# This file is part of Spine Toolbox.
# Spine Toolbox is free software: you can redistribute it and/or modify it under the terms of the GNU Lesser General
# Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option)
# any later version. This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY;
# without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU Lesser General
# Public License for more details. You should have received a copy of the GNU Lesser General Public License along with
# this program. If not, see <http://www.gnu.org/licenses/>.
######################################################################################################################

"""General helper functions and classes."""

from __future__ import annotations
import bisect
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
import datetime
from enum import Enum, unique
import functools
import gc
import glob
import html
from html.parser import HTMLParser
import itertools
import json
import logging
import math
import os
import pathlib
import re
import shutil
import sys
import tempfile
import time
from typing import TYPE_CHECKING, Any, Literal, Optional, Sequence, TypeAlias, Union
from xml.etree import ElementTree
import matplotlib
from PySide6.QtCore import (
    QAbstractItemModel,
    QEvent,
    QFile,
    QIODevice,
    QModelIndex,
    QObject,
    QPoint,
    QRect,
    QSettings,
    QSize,
    Qt,
    QUrl,
    Slot,
)
from PySide6.QtCore import __version__ as qt_version
from PySide6.QtCore import __version_info__ as qt_version_info
from PySide6.QtGui import (
    QAction,
    QBrush,
    QColor,
    QCursor,
    QDesktopServices,
    QFont,
    QGuiApplication,
    QIcon,
    QIconEngine,
    QImageReader,
    QKeyEvent,
    QKeySequence,
    QPainter,
    QPalette,
    QPixmap,
    QStandardItem,
    QStandardItemModel,
    QSyntaxHighlighter,
    QTextCharFormat,
    QTextCursor,
    QTextDocument,
    QUndoCommand,
)
from PySide6.QtWidgets import (
    QAbstractScrollArea,
    QApplication,
    QFileDialog,
    QFileIconProvider,
    QInputDialog,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QSplitter,
    QStyle,
    QWidget,
    QComboBox,
)
from spine_engine.logger_interface import LoggerInterface
from spine_engine.utils.helpers import resolve_current_python_interpreter, resolve_default_julia_executable
from spinedb_api import DatabaseMapping
from spinedb_api.db_mapping_base import PublicItem
from spinedb_api.helpers import group_consecutive, sqlite_url_string
from spinedb_api.spine_io.gdx_utils import find_gams_directory
from spinetoolbox.widgets.notification import Notification
from .config import (
    DEFAULT_WORK_DIR,
)
from .font import TOOLBOX_FONT

if TYPE_CHECKING:
    from .execution_models import ExecutionModels
    from .ui_main import ToolboxUI

if sys.platform == "win32":
    import ctypes
    import pywintypes
    import win32con
    import win32gui

matplotlib.use("Qt5Agg")
matplotlib.rcParams.update({"font.size": 8})
logging.getLogger("matplotlib").setLevel(logging.WARNING)
_matplotlib_version = [int(x) for x in matplotlib.__version__.split(".") if x.isdigit()]
if _matplotlib_version[0] == 3 and _matplotlib_version[1] == 0:
    from pandas.plotting import register_matplotlib_converters

    register_matplotlib_converters()

DBMapPublicItems = dict[DatabaseMapping, list[PublicItem]]
DBMapDictItems = dict[DatabaseMapping, list[dict]]
DBMapTypedDictItems = dict[DatabaseMapping, dict[str, list[dict]]]

COMBOBOX_VALID_ROLE = Qt.ItemDataRole.UserRole + 10


@unique
class LinkType(Enum):
    """Graphics scene's link types."""

    CONNECTION = "connection"
    JUMP = "jump"


def home_dir() -> str:
    """Returns user's home dir"""
    return str(pathlib.Path.home())


MessageType: TypeAlias = Literal["msg", "msg_success", "msg_error", "msg_warning"]


def format_log_message(msg_type: MessageType, message: str, widget: QWidget, show_datetime: bool = True) -> str:
    """Adds color tags and optional time stamp to message.

    Args:
        msg_type: message's type
        message: message to format
        widget: widget where the message will be shown
        show_datetime: True to add time stamp, False to omit it

    Returns:
        formatted message
    """
    is_dark_theme = widget.palette().color(QPalette.ColorRole.Text).lightnessF() > 0.5
    parser = LogMessageHtmlParser(is_dark_theme)
    parser.feed(message)
    message = parser.drain()
    if msg_type == "msg":
        color = None
    else:
        if is_dark_theme:
            colors = {"msg_success": "#00ff00", "msg_error": "#ff3333", "msg_warning": "#ffcc00"}
        else:
            colors = {"msg_success": "#007a00", "msg_error": "#cc0000", "msg_warning": "#c38f06"}
        color = colors.get(msg_type)
        if color is None:
            raise RuntimeError(f"logic error: no such message type {msg_type}")
    color_tag = f"color:{color};" if color else ""
    open_tag = f"<span style='{color_tag}white-space:pre-wrap;'>"
    date_str = get_datetime(show=show_datetime)
    return open_tag + date_str + message + "</span>"


class LogMessageHtmlParser(HTMLParser):
    """Adds colors to <a> tags in HTML text."""

    def __init__(self, is_dark: bool):
        super().__init__()
        self._is_dark = is_dark
        self._text = ""

    def drain(self) -> str:
        text = self._text
        self._text = ""
        return text

    def handle_data(self, data):
        self._text += data

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            color = "#bb99ff" if self._is_dark else "#7755bb"
            self._text += f"<a style='color:{color};'"
            for key, value in attrs:
                if key == "style":
                    continue
                if not self._text.endswith(" "):
                    self._text += " "
                self._text += f"{key}='{value}'"
            self._text += ">"
        else:
            self._text += self.get_starttag_text()

    def handle_endtag(self, tag):
        self._text += f"</{tag}>"

    def handle_startendtag(self, tag, attrs):
        attributes = " ".join(f"{key}={value}" for key, value in attrs)
        self._text += f"<{tag} {attributes}/>"


def busy_effect(func: Callable) -> Any:
    """Decorator to change the mouse cursor to 'busy' while a function is processed.

    Args:
        func (Callable): Decorated function.
    """

    @functools.wraps(func)
    def new_function(*args, **kwargs):
        # noinspection PyTypeChecker, PyArgumentList, PyCallByClass
        QApplication.setOverrideCursor(QCursor(Qt.CursorShape.BusyCursor))
        try:
            return func(*args, **kwargs)
        finally:
            # noinspection PyArgumentList
            QApplication.restoreOverrideCursor()

    return new_function


def create_dir(base_path: str, folder: str = "", verbosity: bool = False) -> None:
    """Create (input/output) directories recursively.

    Args:
        base_path: Absolute path to wanted dir
        folder: (Optional) Folder name. Usually short name of item.
        verbosity: True prints a message that tells if the directory already existed or if it was created.

    Raises:
        OSError if operation failed.
    """
    directory = os.path.join(base_path, folder)
    if os.path.exists(directory) and verbosity:
        logging.debug("Directory found: %s", directory)
    else:
        os.makedirs(directory, exist_ok=True)
        if verbosity:
            logging.debug("Directory created: %s", directory)


def rename_dir(old_dir: str, new_dir: str, toolbox: ToolboxUI, box_title: str) -> bool:
    """Renames directory.

    Args:
        old_dir: Absolute path to directory that will be renamed
        new_dir: Absolute path to new directory
        toolbox: A toolbox to log messages and ask questions.
        box_title: The title of the message boxes, (e.g. "Undoing 'rename DC1 to DC2'")

    Returns:
        True if operation was successful, False otherwise
    """
    gc.collect()
    if os.path.exists(new_dir):
        msg = f"Directory <b>{new_dir}</b> already exists.<br/><br/>Would you like to overwrite its contents?"
        box = QMessageBox(
            QMessageBox.Icon.Question,
            box_title,
            msg,
            buttons=QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
            parent=toolbox,
        )
        box.button(QMessageBox.StandardButton.Ok).setText("Overwrite")
        answer = box.exec()
        if answer != QMessageBox.StandardButton.Ok:
            return False
        shutil.rmtree(new_dir)
    try:
        shutil.move(old_dir, new_dir)
    except FileExistsError:
        # This is unlikely because of the above `if`, but still possible since another concurrent process
        # might have done things in between
        msg = f"Directory<br/><b>{new_dir}</b><br/>already exists"
        toolbox.information_box.emit(box_title, msg)
        return False
    except PermissionError as pe_e:
        logging.error(pe_e)
        msg = (
            f"Access to directory <br/><b>{old_dir}</b><br/>denied."
            f"<br/><br/>Possible reasons:"
            f"<br/>1. You don't have a permission to edit the directory"
            f"<br/>2. Windows Explorer is open in the directory"
            f"<br/><br/>Check these and try again."
        )
        toolbox.information_box.emit(box_title, msg)
        return False
    except OSError as os_e:
        logging.error(os_e)
        msg = (
            f"Renaming directory "
            f"<br/><b>{old_dir}</b> "
            f"<br/>to "
            f"<br/><b>{new_dir}</b> "
            f"<br/>failed."
            f"<br/><br/>Possibly reasons:"
            f"<br/>1. Windows Explorer is open in the directory."
            f"<br/>2. A file in the directory is open in another program. "
            f"<br/><br/>Check these and try again."
        )
        toolbox.information_box.emit(box_title, msg)
        return False
    return True


def open_url(url: str) -> bool:
    """Opens the given url in the appropriate Web browser for the user's desktop environment,
    and returns true if successful; otherwise returns false.

    If the URL is a reference to a local file (i.e., the URL scheme is "file") then it will
    be opened with a suitable application instead of a Web browser.

    Handle return value on caller side.

    Args:
        url: URL to open

    Returns:
        True if successful, False otherwise
    """
    return QDesktopServices.openUrl(QUrl(url, QUrl.ParsingMode.TolerantMode))


def set_taskbar_icon() -> None:
    """Set application icon to Windows taskbar."""
    if sys.platform == "win32":
        myappid = "{6E794A8A-E508-47C4-9319-1113852224D3}"
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)


@Slot()
def supported_img_formats() -> None:
    """Checks if reading .ico files is supported."""
    img_formats = QImageReader().supportedImageFormats()
    img_formats_str = "\n".join(str(x) for x in img_formats)
    logging.debug("Supported Image formats:\n%s", img_formats_str)


def pyside6_version_check() -> bool:
    """Check that PySide6 version is at least 6.4.

    qt_version (str) is the Qt version used to compile PySide6. E.g. "6.4.1"
    qt_version_info (tuple) contains each version component separately e.g. (6, 4, 1)
    """
    if not (qt_version_info[0] == 6 and qt_version_info[1] >= 4):
        print(f"""Sorry for the inconvenience but,

            Spine Toolbox does not support PySide6 version {qt_version}.
            At the moment, PySide6 version must be 6.4 or greater.

            To upgrade PySide6 to latest supported version, run

                pip install -r requirements.txt --upgrade

            And start the application again.
            """)
        return False
    return True


def get_datetime(show: bool, date: bool = True) -> str:
    """Returns date and time string for appending into Event Log messages.

    Args:
        show: True returns date and time string. False returns empty string.
        date: Whether the date should be included in the result

    Returns:
        : datetime string or empty string if show is False
    """
    if not show:
        return ""
    t = datetime.datetime.now()
    time_str = f"{t.hour:02d}:{t.minute:02d}:{t.second:02d}"
    if not date:
        return f"[{time_str}] "
    date_str = f"{t.day:02d}-{t.month:02d}-{t.year:02d}"
    return f"[{date_str} {time_str}] "


@busy_effect
def copy_files(
    src_dir: str, dst_dir: str, includes: Optional[list[str]] = None, excludes: Optional[list[str]] = None
) -> int:
    """Function for copying files. Does not copy folders.

    Args:
        src_dir: Source directory
        dst_dir: Destination directory
        includes: Included files (wildcards accepted)
        excludes: Excluded files (wildcards accepted)

    Returns:
        Number of files copied
    """
    if includes is None:
        includes = ["*"]
    if excludes is None:
        excludes = []
    src_files = []
    for pattern in includes:
        src_files += glob.glob(os.path.join(src_dir, pattern))
    exclude_files = []
    for pattern in excludes:
        exclude_files += glob.glob(os.path.join(src_dir, pattern))
    count = 0
    for filename in src_files:
        if os.path.isdir(filename):
            continue
        if filename not in exclude_files:
            shutil.copy(filename, dst_dir)
            count += 1
    return count


@busy_effect
def erase_dir(path: str, verbosity: bool = False) -> bool:
    """Deletes a directory and all its contents without prompt.

    Args:
        path: Path to directory
        verbosity: Print logging messages or not

    Returns:
        True if operation was successful, False otherwise
    """
    if not os.path.exists(path):
        if verbosity:
            logging.debug("Path does not exist: %s", path)
        return False
    if verbosity:
        logging.debug("Deleting directory %s", path)
    shutil.rmtree(path)
    return True


@busy_effect
def recursive_overwrite(logger: LoggerInterface, src: str, dst: str, silent: bool = True) -> None:
    """Copies everything from source directory to destination directory recursively.
    Overwrites existing files.

    Args:
        logger (LoggerInterface): Enables e.g. printing to Event Log
        src (str): Source directory
        dst (str): Destination directory
        silent (bool): If False, messages are sent to Event Log, If True, copying is done in silence
    """
    if os.path.isdir(src):
        if not os.path.isdir(dst):
            if not silent:
                logger.msg.emit(f"Creating directory <b>{dst}</b>")
            os.makedirs(dst)
        files = os.listdir(src)
        for file_name in list(files):
            # Avoid ending up in 'dst' as this would result in infinite recursion.
            file_path = os.path.join(src, file_name)
            if os.path.samefile(os.path.commonpath((file_path, dst)), file_path):
                files.remove(file_name)
                break
        for f in files:
            recursive_overwrite(logger, os.path.join(src, f), os.path.join(dst, f), silent)
    else:
        if not silent:
            _, src_filename = os.path.split(src)
            dst_dir, _ = os.path.split(dst)
            logger.msg.emit(f"Copying <b>{src_filename}</b> -> <b>{dst_dir}</b>")
        shutil.copyfile(src, dst)


def tuple_itemgetter(
    itemgetter_func: Callable[[Union[Sequence, Mapping]], Any], num_indexes: int
) -> Callable[[Union[Sequence, Mapping]], tuple]:
    """Change output of itemgetter to always be a tuple even for a single index.

    Args:
        itemgetter_func: item getter function
        num_indexes: number of indexes

    Returns:
        getter function that works with a single index
    """
    return (lambda item: (itemgetter_func(item),)) if num_indexes == 1 else itemgetter_func


def format_string_list(str_list: list[str]) -> str:
    """Returns a html unordered list from the given list of strings.
    Intended to print error logs as returned by spinedb_api.

    Args:
        str_list: list of strings to format

    Returns:
        formatted list
    """
    return "<ul>" + "".join(["<li>" + str(x) + "</li>" for x in str_list]) + "</ul>"


def rows_to_row_count_tuples(rows: Iterable[int]) -> list[tuple[int, int]]:
    """Breaks a list of rows into a list of (row, count) tuples corresponding to chunks of successive rows."""
    return [(first, last - first + 1) for first, last in group_consecutive(rows)]


class IconListManager:
    """A class to manage icons for icon list widgets."""

    def __init__(self, icon_size: QSize):
        self._icon_size = icon_size
        self.searchterms = {}
        self.model = QStandardItemModel()
        self.model.data = self._model_data

    @busy_effect
    def init_model(self) -> None:
        """Init model that can be used to display all icons in a list."""
        if self.searchterms:
            return
        qfile = QFile(":/fonts/fontawesome5-searchterms.json")
        qfile.open(QIODevice.OpenModeFlag.ReadOnly | QIODevice.OpenModeFlag.Text)
        data = str(qfile.readAll().data(), "utf-8")
        qfile.close()
        self.searchterms = json.loads(data)
        items = []
        for codepoint, searchterms in self.searchterms.items():
            item = QStandardItem()
            display_icon = int(codepoint, 16)
            item.setData(display_icon, Qt.ItemDataRole.UserRole)
            item.setData(searchterms, Qt.ItemDataRole.UserRole + 1)
            items.append(item)
        self.model.invisibleRootItem().appendRows(items)

    def _model_data(self, index: QModelIndex, role: Qt.ItemDataRole) -> Optional[Any]:
        """Creates icons as they're requested by the data() method, to reduce loading time.

        Args:
            index: index to the model
            role: data role

        Returns:
            role-dependent model data
        """
        if role == Qt.ItemDataRole.DisplayRole:
            return None
        if role != Qt.ItemDataRole.DecorationRole:
            return QStandardItemModel.data(self.model, index, role)
        display_icon = index.data(Qt.ItemDataRole.UserRole)
        return object_icon(display_icon)


def object_icon(display_icon: int) -> QIcon:
    """Creates and returns a QIcon corresponding to display_icon.

    Args:
        display_icon: icon id

    Returns:
        requested icon
    """
    icon_code, color_code = interpret_icon_id(display_icon)
    engine = CharIconEngine(chr(icon_code), color_code)
    return QIcon(engine)


class TransparentIconEngine(QIconEngine):
    """Specialization of QIconEngine with transparent background."""

    def pixmap(self, size=QSize(512, 512), mode=None, state=None):
        pm = QPixmap(size)
        pm.fill(Qt.GlobalColor.transparent)
        self.paint(QPainter(pm), QRect(QPoint(0, 0), size), mode, state)
        return pm


class CharIconEngine(TransparentIconEngine):
    """Specialization of QIconEngine used to draw font-based icons."""

    def __init__(self, char: str, color: Optional[int] = None):
        """
        Args:
            char: character to use as the icon
            color: icon color
        """
        super().__init__()
        self.char = char
        self.color = QColor(color)
        self.font = QFont(TOOLBOX_FONT.family)

    def paint(self, painter, rect, mode=None, state=None):
        painter.save()
        size = int(0.875 * round(min(rect.width(), rect.height())))
        self.font.setPixelSize(max(1, size))
        painter.setFont(self.font)
        if self.color.isValid():
            color = self.color
        else:
            palette = QPalette(QApplication.palette())
            if mode == QIcon.Mode.Disabled:
                palette.setCurrentColorGroup(QPalette.ColorGroup.Disabled)
            elif mode == QIcon.Mode.Active:
                palette.setCurrentColorGroup(QPalette.ColorGroup.Active)
            color = palette.buttonText().color()
        painter.setPen(color)
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter, self.char)
        painter.restore()


class ColoredIcon(QIcon):
    def __init__(self, icon_or_file_name, icon_color: QColor, icon_size, colored: bool = False):
        self._engine = ColoredIconEngine(icon_or_file_name, icon_color, icon_size, colored=colored)
        super().__init__(self._engine)

    def set_colored(self, colored: bool) -> None:
        self._engine.set_colored(colored)

    def color(self, mode=QIcon.Mode.Normal) -> QColor:
        return self._engine.color(mode=mode)


class ColoredIconEngine(QIconEngine):
    def __init__(self, icon_or_file_name, icon_color: QColor, icon_size: QSize, colored: bool = False):
        super().__init__()
        self._icon = icon_or_file_name if isinstance(icon_or_file_name, QIcon) else QIcon(icon_or_file_name)
        self._icon_color = icon_color
        self._base_pixmap = self._icon.pixmap(icon_size)
        self._colored = False
        self._pixmaps: dict[tuple[QIcon.Mode, QIcon.State], QPixmap] = {}
        self.set_colored(colored)

    def color(self, mode: QIcon.Mode = QIcon.Mode.Normal) -> QColor:
        color = self._icon_color if self._colored else QApplication.palette().color(QPalette.ColorRole.WindowText)
        if mode == QIcon.Mode.Disabled:
            r, g, b, a = color.getRgbF()
            tint = 0.37255
            color = QColor.fromRgbF(r + (1.0 - r) * tint, g + (1.0 - g) * tint, b + (1.0 - b) * tint, a)
        return color

    def set_colored(self, colored: bool) -> None:
        if self._colored == colored:
            return
        self._colored = colored
        self._pixmaps.clear()

    def _make_pixmap(self, mode: QIcon.Mode, state: QIcon.State) -> QPixmap:
        if (mode, state) not in self._pixmaps:
            color = self.color(mode)
            self._pixmaps[mode, state] = color_pixmap(self._base_pixmap, color)
        return self._pixmaps[mode, state]

    def pixmap(self, size: QSize, mode: QIcon.Mode, state: QIcon.State) -> QPixmap:
        return self._make_pixmap(mode, state).scaled(
            self._icon.actualSize(size), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
        )

    def paint(self, painter, rect, mode=None, state=None):
        pass


def color_pixmap(pixmap: QPixmap, color: QColor) -> QPixmap:
    img = pixmap.toImage()
    for y in range(img.height()):
        for x in range(img.width()):
            color.setAlpha(img.pixelColor(x, y).alpha())
            img.setPixelColor(x, y, color)
    return QPixmap.fromImage(img)


def make_icons_theme_aware(widget):
    """Replaces static SVG icons on all child widgets and actions with theme-aware ColoredIcon versions.

    Args:
        widget (QWidget): parent widget whose children will be processed
    """
    from PySide6.QtWidgets import QAbstractButton  # pylint: disable=import-outside-toplevel

    icon_size = QSize(16, 16)
    for button in widget.findChildren(QAbstractButton):
        icon = button.icon()
        if icon.isNull() or isinstance(icon, ColoredIcon):
            continue
        button.setIcon(ColoredIcon(icon, None, button.iconSize()))
    for action in widget.findChildren(QAction):
        icon = action.icon()
        if icon.isNull() or isinstance(icon, ColoredIcon):
            continue
        action.setIcon(ColoredIcon(icon, None, icon_size))


def make_icon_id(icon_code: int, color_code: int) -> int:
    """Takes icon and color codes, and return equivalent integer.

    Args:
        icon_code: icon's code
        color_code: color code

    Returns:
        icon id
    """
    return icon_code + (color_code << 16)


def interpret_icon_id(display_icon: Optional[int]) -> tuple[int, int]:
    """Takes a display icon id and returns an equivalent tuple of icon and color code.

    Args:
        display_icon: icon id

    Returns:
        icon's code, color code
    """
    if not isinstance(display_icon, int) or display_icon < 0:
        return 0xF1B2, 0xFF000000
    icon_code = display_icon & 65535
    try:
        color_code = display_icon >> 16
    except OverflowError:
        color_code = 0
    return icon_code, color_code


def default_icon_id() -> int:
    """Creates a default icon id."""
    return make_icon_id(*interpret_icon_id(None))


class ProjectDirectoryIconProvider(QFileIconProvider):
    """QFileIconProvider that provides a Spine icon to the
    Open Project Dialog when a Spine Toolbox project
    directory is encountered."""

    def __init__(self):
        super().__init__()
        self.spine_icon = QIcon(":/symbols/Spine_symbol.png")

    def icon(self, info):
        """Returns an icon for the file described by info.

        Args:
            info (QFileInfo): File (or directory) info

        Returns:
            QIcon: Icon for a file system resource with the given info
        """
        if isinstance(info, QFileIconProvider.IconType):
            return super().icon(info)  # Because there are two icon() methods
        if not info.isDir():
            return super().icon(info)
        p = info.filePath()
        if is_spine_toolbox_project_dir(p):
            return self.spine_icon
        return super().icon(info)


def is_spine_toolbox_project_dir(p):
    """Returns True when given path looks like it contains a valid Spine Toolbox project."""
    return os.path.isfile(os.path.join(p, ".spinetoolbox", "project.json"))


def basic_console_icon(language: str) -> QIcon:
    """Returns an SVG icon for the given language or an empty QIcon if not available."""
    if language == "python":
        return QIcon(":/symbols/python-logo.svg")
    elif language == "julia":
        return QIcon(":/symbols/julia-logo.svg")
    else:
        return QIcon()


def ensure_window_is_on_screen(window: QWidget, size: QSize) -> None:
    """
    Checks if window is on screen and if not, moves and resizes it to make it visible on the primary screen.

    Args:
        window: a window to check
        size: desired window size if the window is moved
    """
    window_geometry = window.frameGeometry()
    widget_center = window_geometry.center()
    screens = QApplication.screens()
    widget_inside_screen = False
    for screen in screens:
        screen_geometry = screen.geometry()
        if screen_geometry.contains(widget_center):
            widget_inside_screen = True
            break
    if not widget_inside_screen:
        primary_screen = QApplication.primaryScreen()
        screen_geometry = primary_screen.availableGeometry()
        window.setGeometry(
            QStyle.alignedRect(Qt.LayoutDirection.LeftToRight, Qt.AlignmentFlag.AlignCenter, size, screen_geometry)
        )


def first_non_null(s: Iterable) -> Optional[Any]:
    """Returns the first element in Iterable s that is not None."""
    try:
        return next(itertools.dropwhile(lambda x: x is None, s))
    except StopIteration:
        return None


def get_save_file_name_in_last_dir(
    qsettings: QSettings, key: str, parent: QWidget, caption: str, given_dir: str, filter_: str = ""
) -> tuple[str, str]:
    """Calls QFileDialog.getSaveFileName in the directory that was selected last time the dialog was accepted.

    Args:
        qsettings: A QSettings object where the last directory is stored
        key: The name of the entry in the above QSettings
        parent: parent widget
        parent, caption, given_dir, filter_: Args passed to QFileDialog.getSaveFileName

    Returns:
        filename and selected filter
    """
    dir_ = qsettings.value(key, defaultValue=given_dir)
    filename, selected_filter = QFileDialog.getSaveFileName(parent, caption, dir_, filter_)
    if filename:
        qsettings.setValue(key, os.path.dirname(filename))
    return filename, selected_filter


def get_open_file_name_in_last_dir(
    qsettings: QSettings, key: str, parent: QWidget, caption: str, given_dir: str, filter_: str = ""
) -> tuple[str, str]:
    dir_ = qsettings.value(key, defaultValue=given_dir)
    filename, selected_filter = QFileDialog.getOpenFileName(parent, caption, dir_, filter_)
    if filename:
        qsettings.setValue(key, os.path.dirname(filename))
    return filename, selected_filter


def try_number_from_string(text: str) -> Union[float, int, str]:
    """Tries to convert a string to integer or float.

    Args:
        text: string to convert

    Returns:
        converted value or text if conversion failed
    """
    try:
        return int(text)
    except ValueError:
        try:
            return float(text)
        except ValueError:
            return text
    except TypeError:
        return text


def focused_widget_has_callable(parent: QWidget, callable_name: str) -> bool:
    """Returns True if the currently focused widget or one of its ancestors has the given callable."""
    focus_widget = parent.focusWidget()
    while focus_widget is not None and focus_widget is not parent:
        if hasattr(focus_widget, callable_name):
            method = getattr(focus_widget, callable_name)
            if callable(method):
                return True
        focus_widget = focus_widget.parentWidget()
    return False


def call_on_focused_widget(parent: QWidget, callable_name: str) -> Any:
    """Calls the given callable on the currently focused widget or one of its ancestors."""
    focus_widget = parent.focusWidget()
    while focus_widget is not None and focus_widget is not parent:
        if hasattr(focus_widget, callable_name):
            method = getattr(focus_widget, callable_name)
            if callable(method):
                return method()
        focus_widget = focus_widget.parentWidget()


class ChildCyclingKeyPressFilter(QObject):
    """Event filter class for catching next and previous child key presses.
    Used in filtering the Ctrl+Tab and Ctrl+Shift+Tab key presses in the
    Item Properties tab widget."""

    def eventFilter(self, obj: QObject, event: QKeyEvent) -> bool:
        if event.type() == QEvent.Type.KeyPress:
            if event.matches(QKeySequence.StandardKey.NextChild) or event.matches(
                QKeySequence.StandardKey.PreviousChild
            ):
                return True
        return QObject.eventFilter(self, obj, event)


def select_work_directory(parent: Optional[QWidget], line_edit: QLineEdit) -> None:
    """Shows file browser and inserts selected directory path to given line_edit.

    Args:
        parent: Parent widget for the file dialog and message boxes
        line_edit: Line edit where the selected path will be inserted
    """
    current_path = get_current_path(line_edit)
    initial_path = current_path if current_path else home_dir()
    # noinspection PyCallByClass, PyTypeChecker, PyArgumentList
    answer = QFileDialog.getExistingDirectory(parent, "Select Work Directory", initial_path)
    if answer == "":  # Cancel button clicked
        return
    selected_path = os.path.abspath(answer)
    line_edit.setText(selected_path)


def select_gams_executable(parent: QWidget | None, line_edit: QLineEdit) -> None:
    """Opens file browser where user can select a Gams executable (i.e. gams.exe on Windows).
    File browser initial dir priority:
        1. current path in line edit (first text, then placeholder text)
        2. Gams path from registry
        3. home_dir()

    Args:
        parent: Parent widget for the file dialog and message boxes
        line_edit: Line edit where the selected path will be inserted
    """
    title = "Select GAMS Program"
    gams_path_from_registry = find_gams_directory()
    current_path = get_current_path(line_edit)
    if sys.platform == "win32":
        answer = get_path_from_native_open_file_dialog(
            parent, current_path, title + " (e.g. gams.exe on Windows)", gams_path_from_registry
        )
    else:
        initial_dir = current_path
        if not initial_dir:
            initial_dir = gams_path_from_registry
            if not initial_dir:
                initial_dir = home_dir()
        # noinspection PyCallByClass, PyTypeChecker, PyArgumentList
        answer = QFileDialog.getOpenFileName(parent, title, initial_dir)
    if answer[0] == "":  # Canceled (american-english), cancelled (british-english)
        return
    # Check that selected file at least starts with string 'gams'
    _, selected_file = os.path.split(answer[0])
    if not selected_file.lower().startswith("gams"):
        msg = f"Selected file <b>{selected_file}</b> may not be a valid GAMS program"
        # noinspection PyCallByClass, PyArgumentList
        QMessageBox.warning(parent, "Invalid GAMS Program", msg)
        return
    line_edit.setText(answer[0])


def select_julia_executable(parent: QWidget | None, line_edit: QLineEdit) -> None:
    """Opens file browser where user can select a Julia executable (i.e. julia.exe on Windows).

    Args:
        parent: Parent widget for the file dialog and message boxes
        line_edit: Line edit where the selected path will be inserted
    """
    title = "Select Julia Executable"
    current_path = get_current_path(line_edit)
    if sys.platform == "win32":
        answer = get_path_from_native_open_file_dialog(parent, current_path, title + " (e.g. julia.exe on Windows)")
    else:
        initial_path = current_path if current_path else home_dir()
        # noinspection PyCallByClass, PyTypeChecker, PyArgumentList
        answer = QFileDialog.getOpenFileName(parent, title, initial_path)
    if answer[0] == "":  # Canceled (american-english), cancelled (british-english)
        return
    # Check that the selected file starts with "julia"
    _, selected_file = os.path.split(answer[0])
    if not selected_file.lower().startswith("julia"):
        msg = f"Selected file <b>{selected_file}</b> is not a valid Julia Executable"
        # noinspection PyCallByClass, PyArgumentList
        QMessageBox.warning(parent, "Invalid Julia Executable", msg)
        return
    line_edit.setText(answer[0])


def select_julia_project(parent: QWidget | None, line_edit: QLineEdit) -> None:
    """Shows directory browser and inserts selected julia project dir to given line_edit.

    Args:
        parent: Parent of QFileDialog
        line_edit: Line edit where the selected path will be inserted
    """
    current_path = get_current_path(line_edit)
    initial_path = current_path if current_path else home_dir()
    answer = QFileDialog.getExistingDirectory(parent, "Select Julia project directory", initial_path)
    if not answer:  # Canceled (american-english), cancelled (british-english)
        return
    line_edit.setText(answer)


def select_python_interpreter(parent: QWidget | None, line_edit: QLineEdit) -> None:
    """Opens file browser where user can select a python interpreter (i.e. python.exe on Windows).

    Args:
        parent: Parent widget for the file dialog and message boxes
        line_edit: Line edit where the selected path will be inserted
    """
    title = "Select Python Interpreter"
    current_path = get_current_path(line_edit)
    if sys.platform == "win32":
        answer = get_path_from_native_open_file_dialog(parent, current_path, title + " (e.g. python.exe on Windows)")
    else:
        initial_path = current_path if current_path else home_dir()
        # noinspection PyCallByClass, PyTypeChecker, PyArgumentList
        answer = QFileDialog.getOpenFileName(parent, title, initial_path)
    if answer[0] == "":  # Canceled
        return
    # Check that selected file at least starts with string 'python'
    _, selected_file = os.path.split(answer[0])
    if not selected_file.lower().startswith("python"):
        msg = f"Selected file <b>{selected_file}</b> is not a valid Python interpreter"
        # noinspection PyCallByClass, PyArgumentList
        QMessageBox.warning(parent, "Invalid Python Interpreter", msg)
        return
    line_edit.setText(answer[0])
    return


def select_file_path(
    parent: QWidget,
    title: str,
    initial_path: str | None = None,
    check_file: str | None = None,
    follow_symlinks: bool = True,
) -> str | None:
    """Opens file browser where user can select a file path.

    Args:
        parent: Parent widget for the file dialog and message boxes
        title: File dialog title
        initial_path: Initial directory for the file dialog
        check_file: If given, selected file must begin with the given string
        follow_symlinks: Wether file dialog will follow symlinks.

    Returns:
         Full path to the selected file or None if the operation was cancelled or does not match check_file thing.
    """
    init_path = initial_path if initial_path is not None else home_dir()
    if sys.platform == "win32":
        answer = get_path_from_native_open_file_dialog(parent, init_path, title)
    else:
        # noinspection PyCallByClass, PyTypeChecker, PyArgumentList
        options = QFileDialog.Option(0)
        if not follow_symlinks:
            options |= QFileDialog.Option.DontResolveSymlinks
        answer = QFileDialog.getOpenFileName(parent, title, init_path, options=options)
    if answer[0] == "":  # Canceled (american-english), cancelled (british-english)
        return None
    # Check that the selected file name starts with given check_file argument if given
    if check_file is not None:
        _, selected_file = os.path.split(answer[0])
        if not selected_file.lower().startswith(check_file):
            msg = f"Selected file <b>{selected_file}</b> is not a valid {check_file.capitalize()} Executable"
            # noinspection PyCallByClass, PyArgumentList
            QMessageBox.warning(parent, f"Invalid {check_file.capitalize()} Executable", msg)
            return None
    return answer[0]


def select_dir(parent, title, initial_path=None):
    """Shows directory browser and returns the new directory.

    Args:
        parent (QWidget): Parent of QFileDialog
        title (str): Directory browser title
        initial_path (str, optional): Initial directory for the directory browser
    """
    init_path = initial_path if initial_path is not None else home_dir()
    answer = QFileDialog.getExistingDirectory(parent, title, init_path)
    if not answer:  # Canceled (american-english), cancelled (british-english)
        return None
    return answer


def select_conda_executable(parent: QWidget | None, line_edit: QLineEdit) -> None:
    """Opens file browser where user can select a conda executable.

    Args:
        parent: Parent widget for the file dialog and message boxes
        line_edit: Line edit where the selected path will be inserted
    """
    title = "Select Conda Executable"
    current_path = get_current_path(line_edit)
    if sys.platform == "win32":
        answer = get_path_from_native_open_file_dialog(
            parent, current_path, title + " (e.g. conda.exe or conda.bat on Windows)"
        )
    else:
        initial_path = current_path if current_path else home_dir()
        # noinspection PyCallByClass, PyTypeChecker, PyArgumentList
        answer = QFileDialog.getOpenFileName(parent, title, initial_path)
    if answer[0] == "":  # Canceled
        return
    # Check that selected file at least starts with string 'conda'
    if not is_valid_conda_executable(answer[0]):
        _, selected_file = os.path.split(answer[0])
        msg = f"Selected file <b>{selected_file}</b> is not a valid Conda executable"
        # noinspection PyCallByClass, PyArgumentList
        QMessageBox.warning(parent, "Invalid Conda selected", msg)
        return
    line_edit.setText(answer[0])


def select_certificate_directory(parent: QWidget | None, line_edit: QLineEdit) -> None:
    """Shows file browser and inserts selected certificate directory to given line edit.

    Args:
        parent: Parent of QFileDialog
        line_edit: Line edit where the selected dir path will be inserted
    """
    current_path = get_current_path(line_edit)
    initial_path = current_path if current_path else home_dir()
    answer = QFileDialog.getExistingDirectory(parent, "Select certificates directory", initial_path)
    if not answer:
        return
    line_edit.setText(answer)


def select_directory_with_dialog(parent: QWidget | None, title: str, line_edit: QLineEdit, default_path: str) -> None:
    """Shows file browser and inserts selected root directory to given line edit.
    Used in Tool Properties.

    Args:
        parent: Parent of QFileDialog
        title: Dialog's title.
        line_edit: Line edit where the selected path will be inserted
        default_path: Path to use if line_edit is empty
    """
    current_path = get_current_path(line_edit)
    initial_path = current_path if current_path else default_path
    answer = QFileDialog.getExistingDirectory(parent, title, initial_path)
    if not answer:
        return
    line_edit.setText(str(pathlib.Path(answer)))


def get_current_path(line_edit: QLineEdit) -> str:
    """Returns the text in the given line edit. If no text, returns the
    placeholder text if it is a valid path. If it's not a valid path,
    returns an empty string.
    """
    current_path = line_edit.text().strip()
    if not current_path:
        current_path = line_edit.placeholderText().strip()
        if not os.path.exists(current_path):
            return ""
    return os.path.abspath(current_path)


def get_path_from_native_open_file_dialog(
    parent: QWidget | None, current_path: str, title: str, initial_path: str | None = None
) -> tuple[str, str, int]:
    """Opens the native open file dialog on Windows.

    Args:
        parent: Parent widget for the file dialog
        current_path: If not None, the open file dialog initial dir is set according to the 'File' keyword.
            If None, initial dir set according to the 'InitialDir' keyword.
        title: Dialog title
        initial_path: Initial dir if something else than home_dir()

    Returns:
        [0] is the selected path, [1] is user selected filter, [2] user input flags (OFN_")
    """
    init_path = initial_path if initial_path is not None else home_dir()
    # pylint: disable= possibly-used-before-assignment
    hwnd = int(parent.winId())
    pyhandle = pywintypes.HANDLE(hwnd)
    try:
        # NOTE: Paths must use Windows path separators (\) !
        # pylint: disable= possibly-used-before-assignment
        r = win32gui.GetOpenFileNameW(
            hwndOwner=pyhandle,
            File=current_path,
            InitialDir=init_path,
            Flags=win32con.OFN_EXPLORER
            | win32con.OFN_NOCHANGEDIR
            | win32con.OFN_PATHMUSTEXIST
            | win32con.OFN_FILEMUSTEXIST
            | win32con.OFN_NOVALIDATE
            | win32con.OFN_DONTADDTORECENT
            | win32con.OFN_HIDEREADONLY,
            Title=title,
        )
    except BaseException:  # GetOpenFileNameW throws pywinerror.error or similar when the user cancels the operation
        r = ("", "", 0)
    return r


def is_valid_conda_executable(p):
    """Checks that given path points to an existing file and the file name starts with 'conda'.

    Args:
        p (str): Absolute path to a file
    """
    if not os.path.isfile(p):
        return False
    _, filename = os.path.split(p)
    if not filename.lower().startswith("conda"):
        return False
    return True


def file_is_valid(parent, file_path, msgbox_title, extra_check=None):
    """Checks that given path is not a directory and that it's a file and it exists.
    In addition, can be used to check if the file name in given file path starts with
    the given extra_check string. Needed in SettingsWidget and KernelEditor because
    the QLineEdits are editable. Returns True when file_path is an empty string so that
    we can use default values (e.g. from line edit placeholder text). Returns also True
    when file_path is just 'python' or 'julia' so that user's can use the python or julia
    in PATH.

    Args:
        parent (QWidget): Parent widget for the message boxes
        file_path (str): Path to check
        msgbox_title (str): Title for message boxes
        extra_check (str, optional): String that must match the file name of the given file_path (without extension)

    Returns:
        bool: True if given path is an empty string or if path is valid, False otherwise
    """
    if file_path == "":
        return True
    if file_path.lower() in ("python", "python3", "julia"):
        return True
    if os.path.isdir(file_path):
        msg = "Please select a file and not a directory"
        # noinspection PyCallByClass, PyArgumentList
        QMessageBox.warning(parent, msgbox_title, msg)
        return False
    if not os.path.exists(file_path):
        msg = f"File {file_path} does not exist"
        # noinspection PyCallByClass, PyArgumentList
        QMessageBox.warning(parent, msgbox_title, msg)
        return False
    if extra_check is not None:
        # Check that file name in given file path starts with the extra_check string (e.g. 'python' or 'julia')
        _, file_name = os.path.split(file_path)
        if not file_name.lower().startswith(extra_check):
            msg = f"Selected file <b>{file_name}</b> is not a valid {extra_check} file"
            # noinspection PyCallByClass, PyArgumentList
            QMessageBox.warning(parent, msgbox_title, msg)
            return False
    return True


def dir_is_valid(parent, dir_path, msgbox_title, msg=None):
    """Checks that given path is a directory. Needed in
    SettingsWidget and KernelEditor because the QLineEdits
    are editable. Returns True when dir_path is an empty string so that
    we can use default values (e.g. from line edit placeholder text)

    Args:
        parent (QWidget): Parent widget for the message box
        dir_path (str): Directory path to check
        msgbox_title (str): Message box title
        msg (str): Warning message

    Returns:
        bool: True if given path is an empty string or if path is an existing directory, False otherwise
    """
    if not msg:
        msg = "Please select a valid directory"
    if dir_path == "":
        return True
    if not os.path.isdir(dir_path):
        # noinspection PyCallByClass, PyArgumentList
        QMessageBox.warning(parent, msgbox_title, msg)
        return False
    return True


class QuietLogger:
    def __getattr__(self, _):
        return self

    def __call__(self, *args, **kwargs):
        pass


def make_settings_dict_for_engine(app_settings):
    """Converts Toolbox settings to a dictionary acceptable by Engine.

    Args:
        app_settings (QSettings): Toolbox settings

    Returns:
        dict: Engine-compatible settings
    """

    def dump_group(group):
        app_settings.beginGroup(group)
        for key in app_settings.childKeys():
            value = app_settings.value(key)
            try:
                json.dumps(value)
            except (TypeError, json.decoder.JSONDecodeError):
                continue
            settings[f"{group}/{key}"] = value
        app_settings.endGroup()

    settings = {}
    dump_group("appSettings")
    dump_group("engineSettings")
    if "appSettings/workDir" not in settings:
        # Headless mode may execute on a system where we don't have any Toolbox settings available.
        # Make sure we set a sane work directory for Tools, at least.
        settings["appSettings/workDir"] = DEFAULT_WORK_DIR
    return settings


def make_icon_background(color):
    color0 = color.name()
    color1 = color.lighter(140).name()
    return f"qlineargradient(x1: 1, y1: 1, x2: 0, y2: 0, stop: 0 {color0}, stop: 1 {color1});"


def make_icon_toolbar_ss(color: QColor) -> str:
    icon_background = make_icon_background(color)
    disabled_text = QColor(QApplication.palette().color(QPalette.ColorRole.WindowText))
    disabled_text.setAlphaF(0.6)
    # NOTE: border-style property needs to be set for QToolBar so the lineargradient works on GNOME desktop environment
    return (
        f"QToolBar{{spacing: 0px; background: {icon_background}; padding: 3px; border-style: solid;}}"
        f"QToolButton:disabled{{color: {disabled_text.name(QColor.NameFormat.HexArgb)};}}"
    )


def color_from_index(i, count, base_hue=0.0, saturation=1.0, value=1.0):
    golden_ratio = 0.618033988749895
    h = golden_ratio * (360 / count) * i
    h = ((base_hue + h) % 360) / 360
    return QColor.fromHsvF(h, saturation, value, 1.0)


def unique_name(prefix, existing):
    """
    Creates a unique name in the form `prefix (xx)` where xx is a counter value.
    When `prefix` already contains a counter `(xx)`, the value `xx` is updated.

    Args:
        prefix (str): name prefix
        existing (Iterable of str): existing names

    Returns:
        str: unique name
    """
    reserved = set()

    # check if `prefix` is already a duplicate and adjust if needed
    match = re.fullmatch(r"^(.*) \(([0-9]+)\)$", prefix)
    if match:
        prefix = match[1]
        reserved.add(int(match[2]))

    pattern = re.compile(rf"^{prefix} \(([0-9]+)\)$")
    for name in existing:
        match = pattern.fullmatch(name)
        if match:
            reserved.add(int(match[1]))

    free = len(reserved) + 1
    for i in range(1, len(reserved) + 1):
        if i not in reserved:
            free = i
            break
    return f"{prefix} ({free})"


DB_ITEM_SEPARATOR = " \u01c0 "
"""Display string to separate items such as entity names."""


def parameter_identifier(
    database: str | None,
    entity_class_name: str | None,
    entity_byname: list[str] | None,
    parameter: str,
    alternative: str | None,
) -> str:
    """Concatenates given information into parameter value identifier string.

    Args:
        database: database's code name
        entity_class_name: entity class' name
        entity_byname: entity's byname
        parameter: parameter's name
        alternative: name of the value's alternative

    Returns:
        identifier string
    """
    parts = [database] if database is not None else []
    if entity_class_name is not None:
        parts.append(entity_class_name)
    if entity_byname is not None:
        parts += [DB_ITEM_SEPARATOR.join(entity_byname)]
    parts.append(parameter)
    if alternative is not None:
        parts += [alternative]
    return " - ".join(parts)


@contextmanager
def disconnect(signal, *slots):
    """Disconnects signal for the duration of a 'with' block.

    Args:
        signal (Signal): signal to disconnect
        *slots: slots to disconnect from
    """
    for slot in slots:
        signal.disconnect(slot)
    try:
        yield
    finally:
        # PyCharm thinks this code is unreachable; however, unit tests show that it works just fine.
        for slot in slots:
            signal.connect(slot)


class SignalWaiter:
    """A 'traffic light' that allows waiting for a signal to be emitted in another thread."""

    def __init__(self, condition: Callable[[...], bool] | None = None, timeout: float | None = None):
        """
        Args:
            condition: receiving the self.args and returning whether to stop waiting.
            timeout: timeout in seconds; wait will raise after timeout
        """
        super().__init__()
        self._triggered = False
        self.args = ()
        self._condition = condition
        self._timeout = timeout
        self._start = time.monotonic() if self._timeout is not None else None

    @property
    def triggered(self) -> bool:
        return self._triggered

    def trigger(self, *args) -> None:
        """Signal receiving slot."""
        if self._triggered:
            return
        self._triggered = True if self._condition is None else self._condition(*args)
        self.args = args

    def wait(self) -> None:
        """Wait for signal to be received."""
        while not self._triggered:
            QApplication.processEvents()
            if self._timeout is not None and time.monotonic() - self._start > self._timeout:
                raise RuntimeError("timeout exceeded")


@contextmanager
def signal_waiter(
    signal: Any, condition: Callable[[...], bool] | None = None, timeout: float | None = None
) -> Iterator[SignalWaiter]:
    """Gives a context manager that waits for the emission of given Qt signal.

    Args:
        signal: signal to wait
        condition: a callable that takes the signal's parameters and returns True to stop waiting
        timeout: timeout in seconds; if None, wait indefinitely

    Yields:
        waiter instance
    """
    waiter = SignalWaiter(condition=condition, timeout=timeout)
    signal.connect(waiter.trigger)
    try:
        yield waiter
    finally:
        signal.disconnect(waiter.trigger)


class CustomSyntaxHighlighter(QSyntaxHighlighter):
    def __init__(self, *arg, **kwargs):
        super().__init__(*arg, **kwargs)
        self.lexer = None
        self._formats = {}

    @property
    def formats(self):
        return self._formats

    def set_style(self, style):
        self._formats.clear()
        for ttype, tstyle in style:
            text_format = self._formats[ttype] = QTextCharFormat()
            if tstyle["color"]:
                brush = QBrush(QColor("#" + tstyle["color"]))
                text_format.setForeground(brush)
            if tstyle["bgcolor"]:
                brush = QBrush(QColor("#" + tstyle["bgcolor"]))
                text_format.setBackground(brush)
            if tstyle["bold"]:
                text_format.setFontWeight(QFont.Bold)
            if tstyle["italic"]:
                text_format.setFontItalic(True)
            if tstyle["underline"]:
                text_format.setFontUnderline(True)

    def yield_formats(self, text):
        if self.lexer is None:
            return
        for start, ttype, subtext in self.lexer.get_tokens_unprocessed(text):
            while True:
                text_format = self._formats.get(ttype)
                if text_format is not None:
                    break
                ttype = ttype.parent
            yield start, len(subtext), text_format

    def highlightBlock(self, text):
        for start, count, text_format in self.yield_formats(text):
            self.setFormat(start, count, text_format)


def inquire_index_name(model, column, title, parent_widget):
    """Asks for indexed parameter's index name and updates model accordingly.

    Args:
        model (IndexedValueTableModel or ArrayModel): a model with header that contains index names
        column (int): column index
        title (str): input dialog's title
        parent_widget (QWidget): dialog's parent widget
    """
    index_name = model.headerData(column, Qt.Orientation.Horizontal)
    dialog_flags = Qt.Dialog | Qt.CustomizeWindowHint | Qt.WindowTitleHint | Qt.WindowCloseButtonHint
    new_name, ok = QInputDialog.getText(parent_widget, title, "Index name:", text=index_name, flags=dialog_flags)
    if not ok:
        return
    model.setHeaderData(column, Qt.Orientation.Horizontal, new_name)


def preferred_row_height(widget: QWidget, factor: float = 1.5) -> int:
    return int(factor * widget.fontMetrics().lineSpacing())


def restore_ui(window: QMainWindow, app_settings: QSettings, settings_group: str) -> None:
    """Restores UI state from previous session."""
    app_settings.beginGroup(settings_group)
    window_size = app_settings.value("windowSize")
    window_pos = app_settings.value("windowPosition")
    window_state = app_settings.value("windowState")
    window_maximized = app_settings.value("windowMaximized", defaultValue="false")
    n_screens = app_settings.value("n_screens", defaultValue=1)
    splitter_states = {
        splitter: app_settings.value(splitter.objectName() + "State") for splitter in window.findChildren(QSplitter)
    }
    app_settings.endGroup()
    original_size = window.size()
    if window_size:
        window.resize(window_size)
    if window_pos:
        window.move(window_pos)
    if window_state:
        window.restoreState(window_state, version=1)  # Toolbar and dockWidget positions
    # noinspection PyArgumentList
    if len(QGuiApplication.screens()) < int(n_screens):
        # There are fewer screens available now than on previous application startup
        window.move(0, 0)  # Move this widget to primary screen position (0,0)
    for splitter, state in splitter_states.items():
        splitter.restoreState(state)
    ensure_window_is_on_screen(window, original_size)
    if window_maximized == "true":
        window.setWindowState(Qt.WindowState.WindowMaximized)


def save_ui(window: QMainWindow, app_settings: QSettings, settings_group: str) -> None:
    """Saves UI state for next session."""
    app_settings.beginGroup(settings_group)
    app_settings.setValue("windowSize", window.size())
    app_settings.setValue("windowPosition", window.pos())
    app_settings.setValue("windowState", window.saveState(version=1))
    app_settings.setValue("windowMaximized", window.windowState() == Qt.WindowState.WindowMaximized)
    app_settings.setValue("n_screens", len(QGuiApplication.screens()))
    for splitter in window.findChildren(QSplitter):
        app_settings.setValue(splitter.objectName() + "State", splitter.saveState())
    app_settings.endGroup()


def bisect_chunks(
    current_data: list, new_data: list, key: Callable[[Any], Any] | None = None
) -> Iterator[tuple[list, int]]:
    """Finds insertion points for chunks of data using binary search.

    Args:
        current_data: sorted list where to insert new data
        new_data: data to insert
        key: sort key

    Yields:
        sorted chunk of new data, insertion position
    """
    if key is not None:
        current_data = [key(x) for x in current_data]
    else:

        def key(x):
            # pylint: disable=function-redefined
            return x

    new_data = sorted(new_data, key=key)
    if not new_data:
        return
    item = new_data[0]
    chunk = [item]
    lo = bisect.bisect_left(current_data, key(item))
    for item in new_data[1:]:
        row = bisect.bisect_left(current_data, key(item), lo=lo)
        if row == lo:
            chunk.append(item)
            continue
        yield chunk, lo
        count = len(chunk)
        chunk = [item]
        lo = row + count
    yield chunk, lo


def merge_dicts(source: dict, target: dict) -> None:
    """Merges two dictionaries that may contain nested dictionaries recursively.

    Args:
        source: dictionary that will be merged to ``target``
        target: target dictionary
    """
    for key, value in source.items():
        target_entry = target.get(key)
        if isinstance(value, dict) and target_entry is not None:
            merge_dicts(value, target_entry)
        else:
            target[key] = value


def fix_lightness_color(color: QColor, lightness: int = 240) -> QColor:
    h, s, _, a = color.getHsl()
    return QColor.fromHsl(h, s, lightness, a)


@contextmanager
def scrolling_to_bottom(widget: QAbstractScrollArea, tolerance: int = 1) -> Iterator[None]:
    scrollbar = widget.verticalScrollBar()
    at_bottom = scrollbar.value() >= scrollbar.maximum() - tolerance
    try:
        yield None
    finally:
        if at_bottom:
            scrollbar.setValue(scrollbar.maximum())


def _is_metadata_item(item: dict) -> bool:
    """Identifies a database metadata record.

    Args:
        item: database item

    Returns:
        True if item is metadata item, False otherwise
    """
    return "name" in item and "value" in item


class HTMLTagFilter(HTMLParser):
    """HTML tag filter."""

    def __init__(self):
        super().__init__()
        self._text = ""

    def drain(self) -> str:
        text = self._text
        self._text = ""
        return text

    def handle_data(self, data):
        self._text += data

    def handle_starttag(self, tag, attrs):
        if tag == "br":
            self._text += "\n"

    def error(self, message: str) -> None:
        """To stop pylint whining"""


def same_path(path1: str | pathlib.Path, path2: str | pathlib.Path) -> bool:
    """Checks if two paths are equal.

    This is a lightweight version of os.path.samefile(): it doesn't check if the paths
    point to the same file system object but rather takes into account file system
    case-sensitivity and such.

    Args:
        path1: a path
        path2: a path

    Returns:
        True if paths point to the same
    """
    return os.path.normcase(path1) == os.path.normcase(path2)


def solve_connection_file(connection_file: str, connection_file_dict: dict) -> str:
    """Returns the connection_file path, if it exists on this computer. If the path
    doesn't exist, assume that it points to a path on another computer, in which
    case store the contents of connection_file_dict into a tempfile.

    Args:
        connection_file: Path to a connection file
        connection_file_dict (dict) Contents of a connection file

    Returns:
        Path to a connection file on this computer.
    """
    if not os.path.exists(connection_file):
        fp = tempfile.TemporaryFile(mode="w+", suffix=".json", delete=False)
        json.dump(connection_file_dict, fp)
        connection_file = fp.name
        fp.close()
        return connection_file
    return connection_file


def remove_first(lst: list, items: Iterable) -> None:
    for x in items:
        try:
            lst.remove(x)
            break
        except ValueError:
            pass


class SealCommand(QUndoCommand):
    """A 'meta' command that does not store undo data but can be used in mergeWith methods of other commands."""

    def __init__(self, command_id: int = 1):
        """
        Args:
            command_id: command id
        """
        super().__init__("")
        self._id = command_id

    def redo(self):
        self.setObsolete(True)

    def id(self):
        return self._id


def wrap_rich_text(text: str) -> str:
    """Marks a string that already contains HTML markup as Qt rich text."""
    return "<qt>" + text + "</qt>"


def plain_to_rich(text: str) -> str:
    """Turns plain text into rich text, escaping markup characters and keeping line breaks."""
    return list_to_rich_text(text.splitlines())


def list_to_rich_text(data: Iterable[str]) -> str:
    """Turns a sequence of plain strings into rich text with one string per line."""
    return wrap_rich_text("<br>".join(html.escape(line, quote=False) for line in data))


def plain_to_tool_tip(text: str | None) -> str | None:
    """Turns plain strings into rich text and empty strings/Nones to None."""
    return plain_to_rich(text) if text else None


_LINE_BREAK = re.compile(r"(?<=\S)\n(?=.)")
_HTML_BODY = re.compile(r"<body[^>]*>\n?(.*)</body>", re.DOTALL)


def markdown_to_rich(text: str) -> str:
    """Turns Markdown into rich text, keeping single line breaks and showing raw HTML as written."""
    # Markdown joins consecutive lines into one paragraph; a line separator keeps the break.
    markdown = _LINE_BREAK.sub("\u2028\n", "\n".join(text.splitlines()))
    document = QTextDocument()
    try:
        document.setMarkdown(markdown, QTextDocument.MarkdownFeature.MarkdownNoHTML)
        block = document.begin()
        while block.isValid():
            # A separator at the end of a paragraph or list item would show as an extra empty line.
            if block.text().endswith("\u2028"):
                cursor = QTextCursor(block)
                cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock)
                cursor.deletePreviousChar()
            block = block.next()
        return wrap_rich_text(_HTML_BODY.search(document.toHtml()).group(1))
    finally:
        document.deleteLater()


def description_to_tool_tip(description: str | None) -> str | None:
    """Turns a description into a rich text tool tip and empty strings/Nones to None."""
    return markdown_to_rich(description) if description else None


_SPLIT_PATTERN = re.compile(r"(\d+)")


def order_key(name: str) -> list[str]:
    """Splits the given string into a list of its substrings and fills digits with '0'
    to ensure that e.g. 1 and 11 get sorted correctly.

    Example: "David_1946_Gilmour" -> ["David_", "000000001946", "_Gilmour"]
    """
    key_list = [f"{int(text):#012}" if text.isdigit() else text for text in _SPLIT_PATTERN.split(name) if text]
    if key_list and key_list[0].isdigit():
        key_list.insert(0, "\U0010ffff")
    return key_list


def order_key_from_names(names: Iterable[str]) -> list[str]:
    """Same as order_key() but optimized for entity bynames and such."""
    key_list = []
    for name in names:
        key_list += [f"{int(text):#012}" if text.isdigit() else text for text in _SPLIT_PATTERN.split(name) if text]
    if key_list and key_list[0].isdigit():
        key_list.insert(0, "\U0010ffff")
    return key_list


def add_keyboard_shortcut_to_tool_tip(action: QAction) -> None:
    """Adds keyboard shortcut to action's tool tip.

    Args:
        action: action to modify
    """
    shortcut = action.shortcut()
    if shortcut.isEmpty():
        return
    tool_tip = action.toolTip()
    if "<html>" not in tool_tip or "<p>" not in tool_tip:
        tool_tip = "<p>" + tool_tip + "</p>"
    root = ElementTree.fromstring(tool_tip)
    paragraphs = [paragraph for paragraph in root.iter("p")]
    new_root = ElementTree.Element("qt")
    for paragraph in paragraphs:
        new_root.append(paragraph)
    tool_tip_element = ElementTree.SubElement(new_root, "p")
    ElementTree.SubElement(tool_tip_element, "em").text = shortcut.toString()
    action.setToolTip(ElementTree.tostring(new_root, encoding="utf-8", method="html").decode())


def add_keyboard_shortcuts_to_action_tool_tips(ui: Any) -> None:
    """Appends keyboard shortcuts to the tool tip texts of given UI's actions.

    Args:
        ui: UI to modify
    """
    for attribute in dir(ui):
        action = getattr(ui, attribute)
        if not isinstance(action, QAction):
            continue
        add_keyboard_shortcut_to_tool_tip(action)


def clear_qsettings(settings: QSettings) -> None:
    """Clears Application Settings.

    Args:
        settings: Settings instance that refers to
        'Spine Toolbox' application in a 'SpineProject' organization.
    """
    settings.clear()
    s1 = QSettings("SpineProject", "AddUpSpineOptWizard")
    s1.clear()


def load_list_of_paths_from_qsettings(qsettings, key):
    """Returns a list of items that are stored in given QSettings
    key as a string, where each item is separated by '<>'.

    Args:
        qsettings (QSettings): Settings object
        key (str): Key in QSettings object

    Returns:
        list: List of strings or an empty list
    """
    interpreters = qsettings.value(key, defaultValue=None)
    if not interpreters:
        return list()
    return split_string_to_list(interpreters)


def split_string_to_list(stri):
    """Splits a string where each item is separated by a '<>' into a list."""
    item_list = list()
    if not stri:
        return list()
    s = str(stri)
    s_list = s.split("<>")
    for item in s_list:
        item_list.append(item)
    return item_list


def save_path_to_qsettings(qsettings, key, new_entry):
    """Adds a new entry to the QSettings key that contains a string
    which represents a list of strings, where each string is separated
    by '<>'.

    Args:
        qsettings (QSettings): Settings object
        key (str): Key in QSettings object
        new_entry (str): Item to append to the string

    Returns:
        list: Updated paths list
    """
    paths = qsettings.value(key, defaultValue=None)
    if not new_entry:
        return split_string_to_list(paths)
    if not paths:
        paths_list = [new_entry]
        updated_paths = new_entry
    else:
        paths = str(paths)
        paths_list = paths.split("<>")
        normalized_paths = list(map(os.path.normcase, paths_list))
        try:
            index = normalized_paths.index(os.path.normcase(new_entry))
        except ValueError:
            # Add new path only if it's not in the list already
            paths_list.insert(0, new_entry)
            if len(paths_list) > 20:
                paths_list.pop()
        updated_paths = "<>".join(paths_list)
    qsettings.setValue(key, updated_paths)  # Save updated paths
    qsettings.sync()  # Commit change immediately
    return paths_list


def remove_path_from_qsettings(qsettings, key, path_to_remove):
    """Removes a given path from a list of items that are stored in
    given QSettings key as a string where each path is separated by '<>'.

    Args:
        qsettings (QSettings): Settings object
        key (str): Key in QSettings object
        path (str): Path to remove

    Returns:
        list: Updated paths list
    """
    print(f"Removing {path_to_remove} from key {key}")
    paths = qsettings.value(key, defaultValue=None)
    if not paths:
        return list()
    paths = str(paths)
    paths_list = paths.split("<>")
    for entry in paths_list:
        if same_path(entry, path_to_remove):
            paths_list.pop(paths_list.index(entry))
            break
    updated_paths = "<>".join(paths_list)
    qsettings.setValue(key, updated_paths)  # Save updated paths
    qsettings.sync()  # Commit change immediately
    return paths_list


@Slot()
def restore_override_cursor():
    """Restores default mouse cursor."""
    while QApplication.overrideCursor() is not None:
        QApplication.restoreOverrideCursor()


def get_current_item(combobox: QComboBox, model: QStandardItemModel):
    """Returns the current item from the given comboBox which uses the given model."""
    index = model.index(combobox.currentIndex(), 0)
    if not index.isValid():
        return None
    item = model.itemFromIndex(index)
    return item


def get_current_item_data(combobox: QComboBox, model: QStandardItemModel):
    """Returns the data of the current item in the given comboBox."""
    item = get_current_item(combobox, model)
    return item.data() if item is not None else None


def set_combobox_item_invalid_property(combo: QComboBox, item: QStandardItem):
    """Sets the 'invalid' property of item in the given ComboBox and polishes the style to reflect that.
    This requires that the combobox has a stylesheet with an 'invalid' property."""
    item_invalid = item.data(COMBOBOX_VALID_ROLE) is False
    combo.setProperty("invalid", item_invalid)
    combo.style().unpolish(combo)
    combo.style().polish(combo)


def configure_long_text_comboboxes(combos: list[QComboBox]) -> None:
    """Configures combobox popup lists for displaying long text entries."""
    min_contents_length = 30
    for combo in combos:
        combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        combo.setMinimumContentsLength(min_contents_length)
        combo.view().setTextElideMode(Qt.TextElideMode.ElideMiddle)


def path_in_list(p, p_list):
    """Returns True if given path p is in the list of paths. Returns False otherwise."""
    for pp in p_list:
        if issamefile(p, pp):
            return True
    return False


def issamefile(a, b):
    try:
        return os.path.samefile(os.path.realpath(a), os.path.realpath(b))
    except FileNotFoundError:
        return False


def display_byte_size(size_bytes: int) -> tuple[float | int, str]:
    size_names = ("B", "kB", "MB", "GB", "TB", "PB", "EB", "ZB", "YB")
    if size_bytes == 0:
        return 0, size_names[0]
    unit_index = int(math.floor(math.log(size_bytes, 1000)))
    if unit_index == 0:
        return size_bytes, size_names[0]
    unit_count = math.pow(1000, unit_index)
    rounded = round(size_bytes / unit_count, 1)
    return rounded, size_names[unit_index]


def normcase_database_url_path(url: str) -> str:
    if not url.startswith("sqlite:///"):
        return url
    path = url[len("sqlite:///") :]
    return sqlite_url_string(os.path.normcase(path))


def find_section_in_table_model_header(
    data: Any, model: QAbstractItemModel, orientation: Qt.Orientation = Qt.Orientation.Horizontal
) -> int:
    count = model.columnCount() if orientation == Qt.Orientation.Horizontal else model.rowCount()
    for section in range(count):
        if model.headerData(section, orientation) == data:
            return section
    raise ValueError(f"{data} not found in header")


def remove_path_from_recent_projects(settings: QSettings, p: str) -> None:
    """Removes entry that contains given path from the recent project files list in QSettings.

    Args:
        settings (QSettings): Application settings object
        p (str): Full path to a project directory
    """
    recents = settings.value("appSettings/recentProjects", defaultValue=None)
    if not recents:
        return
    recents = str(recents)
    recents_list = recents.split("\n")
    for entry in recents_list:
        _, path = entry.split("<>")
        if same_path(path, p):
            recents_list.pop(recents_list.index(entry))
            break
    updated_recents = "\n".join(recents_list)
    # Save updated recent paths
    settings.setValue("appSettings/recentProjects", updated_recents)
    settings.sync()  # Commit change immediately


def clear_recent_projects(parent: QWidget, settings: QSettings) -> None:
    """Clears recent projects list in File->Open recent menu."""
    msg = "Are you sure?"
    title = "Clear recent projects?"
    message_box = QMessageBox(
        QMessageBox.Icon.Question,
        title,
        msg,
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        parent=parent,
    )
    answer = message_box.exec()
    if answer == QMessageBox.StandardButton.No:
        return
    settings.remove("appSettings/recentProjects")
    settings.remove("appSettings/recentProjectStorages")
    settings.sync()


def update_recent_projects(settings: QSettings, project_name: str, project_dir: str) -> None:
    """Adds a recent project entry to QSettings if not already present. Max amount of recent projects is 20."""
    recents = settings.value("appSettings/recentProjects", defaultValue=None)
    entry = project_name + "<>" + project_dir
    if not recents:
        updated_recents = entry
    else:
        recents = str(recents)
        recents_list = recents.split("\n")
        normalized_recents = list(map(os.path.normcase, recents_list))
        try:
            index = normalized_recents.index(os.path.normcase(entry))
        except ValueError:
            # Add path only if it's not in the list already
            recents_list.insert(0, entry)
            if len(recents_list) > 20:
                recents_list.pop()
        else:
            # If entry was on the list, move it as the first item
            recents_list.insert(0, recents_list.pop(index))
        updated_recents = "\n".join(recents_list)
    # Save updated recent paths
    settings.setValue("appSettings/recentProjects", updated_recents)
    settings.sync()  # Commit change immediately


def restore_saved_python_kernel(
    parent: QWidget, models: ExecutionModels, combobox: QComboBox, saved_python_kernel: str
) -> None:
    """Restores previously selected Python kernel."""
    if models.python_kernel_fetcher is not None and not models.python_kernel_fetcher.keep_going:
        return
    index = models.find_python_kernel_index(saved_python_kernel)
    if not index.isValid():
        Notification(
            parent,
            f"Could not activate Python kernel {saved_python_kernel}.\nIt may have been removed.",
        ).show()
        index = models.python_kernel_model.index(0, 0)
    combobox.setCurrentIndex(index.row())


def restore_saved_julia_kernel(
    parent: QWidget, models: ExecutionModels, combobox: QComboBox, saved_julia_kernel: str
) -> None:
    """Restores previously selected Python kernel."""
    if models.julia_kernel_fetcher is not None and not models.julia_kernel_fetcher.keep_going:
        return
    index = models.find_julia_kernel_index(saved_julia_kernel)
    if not index.isValid():
        Notification(parent, f"Could not activate Julia kernel {saved_julia_kernel}.\nIt may have been removed.").show()
        index = models.julia_kernel_model.index(0, 0)
    combobox.setCurrentIndex(index.row())


def select_and_add_python_interpreter(
    combobox: QComboBox, models: ExecutionModels, file_dialog_parent: QWidget
) -> None:
    current_path = combobox.currentText()
    if not current_path:
        current_path = resolve_current_python_interpreter()
    init_dir, _ = os.path.split(current_path)
    new_python = select_file_path(
        file_dialog_parent, "Add Python Interpreter...", init_dir, "python", follow_symlinks=False
    )
    if not new_python:
        return
    ind = models.add_python_interpreter(new_python)
    if not ind.isValid():
        Notification(file_dialog_parent, f"Adding Python {new_python} failed!").show()
        ind = models.python_interpreters_model.index(0, 0)
    combobox.setCurrentIndex(ind.row())


def select_and_add_julia_executable(combobox: QComboBox, models: ExecutionModels, file_dialog_parent: QWidget) -> None:
    current_path = combobox.currentText()
    if not current_path:
        current_path = resolve_default_julia_executable()
    init_dir, _ = os.path.split(current_path)
    fpath = select_file_path(file_dialog_parent, "Select Julia Executable...", init_dir, "julia")
    if not fpath:
        return
    ind = models.add_julia_executable(fpath)
    if not ind.isValid():
        Notification(file_dialog_parent, f"Adding Julia {fpath} failed!").show()
        ind = models.julia_executables_model.index(0, 0)
    combobox.setCurrentIndex(ind.row())


def select_and_add_julia_project(combobox: QComboBox, models: ExecutionModels, file_dialog_parent: QWidget) -> None:
    dpath = select_dir(file_dialog_parent, "Select Julia project directory...")
    if not dpath:
        return
    ind = models.add_julia_project(dpath)
    if not ind.isValid():
        Notification(
            file_dialog_parent, f"Could not find Julia project {dpath}.\nActivating the default project."
        ).show()
        ind = models.julia_projects_model.index(0, 0)
    combobox.setCurrentIndex(ind.row())
