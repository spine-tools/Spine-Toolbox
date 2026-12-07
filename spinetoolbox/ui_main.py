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

"""Contains a class for the main window of Spine Toolbox."""
from collections.abc import Callable
import json
import locale
import logging
import os
import pathlib
import sys
import threading
from typing import Optional
from zipfile import ZipFile
import numpy as np
from PySide6.QtCore import (
    QByteArray,
    QEvent,
    QMimeData,
    QModelIndex,
    QPoint,
    QSettings,
    QSize,
    Qt,
    QTimer,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtGui import (
    QAction,
    QColor,
    QCursor,
    QDesktopServices,
    QGuiApplication,
    QIcon,
    QKeySequence,
    QPalette,
    QUndoStack,
    QWindow,
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDockWidget,
    QErrorMessage,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QStyleFactory,
    QToolButton,
    QWidget,
)
from spine_engine.load_project_items import load_item_specification_factories
from spine_engine.project_item.project_item_specification_factory import ProjectItemSpecificationFactory
from spine_engine.spine_engine import _set_resource_limits
from spine_engine.utils.helpers import resolve_julia_executable, resolve_julia_project, resolve_python_interpreter
from spinetoolbox.server.engine_client import ClientSecurityModel, EngineClient, RemoteEngineInitFailed
from .config import (
    DEFAULT_WORK_DIR,
    LATEST_PROJECT_VERSION,
    ONLINE_DOCUMENTATION_URL,
    SPINE_DB_API_DOCUMENTATION_URL,
    SPINE_TOOLBOX_REPO_URL,
)
from .execution_managers import QProcessExecutionManager
from .helpers import (
    ChildCyclingKeyPressFilter,
    ColoredIcon,
    MessageType,
    add_keyboard_shortcuts_to_action_tool_tips,
    basic_console_icon,
    busy_effect,
    clear_qsettings,
    create_dir,
    ensure_window_is_on_screen,
    find_project_setup_script,
    format_log_message,
    is_installable_project,
    make_icons_theme_aware,
    open_url,
    recursive_overwrite,
    remove_path_from_recent_projects,
    same_path,
    set_taskbar_icon,
    solve_connection_file,
    supported_img_formats,
    unique_name,
    update_recent_projects,
)
from .kernel_fetcher import KernelFetcher
from .link import JUMP_COLOR, LINK_COLOR, JumpLink, JumpOrLink, Link
from .load_project import ProjectLoadingFailed, load_project_dict
from .load_project_items import load_project_items
from .load_specification import (
    SpecificationLoadingFailed,
    load_specification_dict,
    load_specification_local_data,
    merge_local_dict_to_specification_dict,
    specification_from_dict,
)
from .mvcmodels.filter_execution_model import FilterExecutionModel
from .mvcmodels.project_item_specification_models import FilteredSpecificationModel, ProjectItemSpecificationModel
from .plugin_manager import PluginManager
from .project import ItemNameStatus, SpineToolboxProject
from .project_commands import (
    AddProjectItemsCommand,
    AddSpecificationCommand,
    GroupProjectItemsCommand,
    HideProjectItemCommand,
    RemoveAllProjectItemsCommand,
    RemoveProjectItemsCommand,
    RemoveSpecificationCommand,
    RenameProjectItemCommand,
    ReplaceSpecificationCommand,
    SaveSpecificationAsCommand,
    SetItemInstructionCommand,
    SetResultDataStoreCommand,
    SpineToolboxCommand,
    UngroupProjectItemsCommand,
)
from .project_item.logging_connection import LoggingConnection, LoggingJump
from .project_item.project_item import ProjectItem
from .project_item.project_item_factory import ProjectItemFactory
from .project_item_icon import ProjectItemIcon
from .project_settings import ProjectSettings
from .project_upgrader import InvalidProjectDict, ProjectUpgradeFailed
from .spine_db_editor.widgets.multi_spine_db_editor import MultiSpineDBEditor
from .spine_db_manager import SpineDBManager
from .spine_engine_manager import make_engine_manager
from .widgets import toolbars
from .widgets.about_widget import AboutWidget
from .widgets.custom_menus import KernelsPopupMenu, RecentProjectsPopupMenu
from .widgets.custom_qwidgets import ToolBarWidgetAction
from .widgets.item_instruction_dialog import ItemInstructionDialog
from .widgets.jump_properties_widget import JumpPropertiesWidget
from .widgets.jupyter_console_widget import JupyterConsoleWidget
from .widgets.link_properties_widget import LinkPropertiesWidget
from .widgets.multi_tab_spec_editor import MultiTabSpecEditor
from .widgets.open_project_dialog import OpenProjectDialog
from .widgets.persistent_console_widget import ConsoleWindow, PersistentConsoleWidget
from .widgets.project_settings_dialog import ProjectSettingsDialog
from .widgets.properties_widget import PropertiesWidgetBase
from .widgets.settings_widget import SettingsWidget
from .widgets.workflow_chains_panel import WorkflowChainsPanel


def _make_dark_palette():
    """Creates a dark QPalette suitable for the Fusion style."""
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(53, 53, 53))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(255, 255, 255))
    palette.setColor(QPalette.ColorRole.Base, QColor(42, 42, 42))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(53, 53, 53))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(25, 25, 25))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(255, 255, 255))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(127, 127, 127))
    palette.setColor(QPalette.ColorRole.Text, QColor(255, 255, 255))
    palette.setColor(QPalette.ColorRole.BrightText, QColor(255, 0, 0))
    palette.setColor(QPalette.ColorRole.Button, QColor(53, 53, 53))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(255, 255, 255))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(42, 130, 218))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(255, 255, 255))
    palette.setColor(QPalette.ColorRole.Link, QColor(42, 130, 218))
    palette.setColor(QPalette.ColorRole.LinkVisited, QColor(150, 100, 200))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, QColor(127, 127, 127))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor(127, 127, 127))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor(127, 127, 127))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.HighlightedText, QColor(127, 127, 127))
    palette.setColor(QPalette.ColorRole.Light, QColor(80, 80, 80))
    palette.setColor(QPalette.ColorRole.Midlight, QColor(65, 65, 65))
    palette.setColor(QPalette.ColorRole.Dark, QColor(35, 35, 35))
    palette.setColor(QPalette.ColorRole.Mid, QColor(48, 48, 48))
    palette.setColor(QPalette.ColorRole.Shadow, QColor(20, 20, 20))
    return palette


def _make_light_palette():
    """Creates a light QPalette suitable for the Fusion style on systems with dark OS theme."""
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(239, 239, 239))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(0, 0, 0))
    palette.setColor(QPalette.ColorRole.Base, QColor(255, 255, 255))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(240, 240, 240))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(255, 255, 220))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(0, 0, 0))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(128, 128, 128))
    palette.setColor(QPalette.ColorRole.Text, QColor(0, 0, 0))
    palette.setColor(QPalette.ColorRole.BrightText, QColor(255, 0, 0))
    palette.setColor(QPalette.ColorRole.Button, QColor(239, 239, 239))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(0, 0, 0))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(48, 140, 198))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(255, 255, 255))
    palette.setColor(QPalette.ColorRole.Link, QColor(0, 0, 255))
    palette.setColor(QPalette.ColorRole.LinkVisited, QColor(255, 0, 255))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, QColor(190, 190, 190))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor(190, 190, 190))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor(190, 190, 190))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.HighlightedText, QColor(190, 190, 190))
    palette.setColor(QPalette.ColorRole.Light, QColor(255, 255, 255))
    palette.setColor(QPalette.ColorRole.Midlight, QColor(227, 227, 227))
    palette.setColor(QPalette.ColorRole.Dark, QColor(130, 130, 130))
    palette.setColor(QPalette.ColorRole.Mid, QColor(160, 160, 160))
    palette.setColor(QPalette.ColorRole.Shadow, QColor(90, 90, 90))
    return palette


class ToolboxUI(QMainWindow):
    """Class for application main GUI functions."""

    # Signals to comply with the spinetoolbox.logger_interface.LoggerInterface interface.
    msg = Signal(str)
    msg_success = Signal(str)
    msg_error = Signal(str)
    msg_warning = Signal(str)
    msg_proc = Signal(str)
    msg_proc_error = Signal(str)
    information_box = Signal(str, str)
    error_box = Signal(str, str)
    # The rest of the msg_* signals should be moved to LoggerInterface in the long run.
    jupyter_console_requested = Signal(object, str, str, str, dict)
    kernel_shutdown = Signal(object, str)
    persistent_console_requested = Signal(object, str, tuple, str)

    def __init__(self):
        from .ui.mainwindow import Ui_MainWindow  # pylint: disable=import-outside-toplevel

        super().__init__(flags=Qt.WindowType.Window)
        self.set_app_style()
        self.set_error_mode()
        self._qsettings = QSettings("SpineProject", "Spine Toolbox", self)
        self._update_qsettings()
        locale.setlocale(locale.LC_NUMERIC, 'C')
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)
        add_keyboard_shortcuts_to_action_tool_tips(self.ui)
        self.label_item_name = QLabel()
        self._button_item_dir = QToolButton()
        self._properties_title = QWidget()
        self._setup_properties_title()
        self.takeCentralWidget().deleteLater()
        self.setWindowIcon(QIcon(":/symbols/app.ico"))
        set_taskbar_icon()
        self.ui.graphicsView.set_ui(self)
        self.key_press_filter = ChildCyclingKeyPressFilter(self)
        self.ui.tabWidget_item_properties.installEventFilter(self.key_press_filter)
        self._add_item_edit_actions()
        self.ui.listView_console_executions.setModel(FilterExecutionModel(self))
        # Class variables
        self.undo_stack = QUndoStack(self)
        self._item_properties_uis: dict[str, PropertiesWidgetBase] = {}
        self.item_factories: dict[str, ProjectItemFactory] = {}
        self._item_specification_factories: dict[str, ProjectItemSpecificationFactory] = {}
        self._project: SpineToolboxProject | None = None
        self.specification_model: ProjectItemSpecificationModel | None = None
        self.filtered_spec_factory_models: dict[str, FilteredSpecificationModel] = {}
        self.show_datetime = self.update_datetime()
        self.active_project_item: ProjectItem | None = None
        self.active_link_item: JumpOrLink | None = None
        self._selected_item_names: set[str] = set()
        self.execution_in_progress = False
        self._anchor_callbacks: dict[str, Callable[[], None]] = {}
        self.ui.textBrowser_eventlog.set_toolbox(self)
        self.shutdown_and_clear_settings = False
        # DB manager
        self.db_mngr = SpineDBManager(self._qsettings, self)
        # Widget and form references
        self.settings_form: SettingsWidget | None = None
        self.add_project_item_form: PropertiesWidgetBase | None = None
        self.recent_projects_menu = RecentProjectsPopupMenu(self)
        self.kernels_menu = KernelsPopupMenu(self)
        # Make and initialize toolbars
        self.items_toolbar = toolbars.ItemsToolBar(self)
        self.spec_toolbar = toolbars.SpecToolBar(self)
        self.execute_toolbar = toolbars.ExecuteToolBar(self)
        self.mode_toolbar = toolbars.ModeToolBar(self)
        self._original_execute_project_action_tooltip = self.ui.actionExecute_project.toolTip()
        self.setStatusBar(None)
        # Additional consoles for item execution
        self._item_consoles: dict[ProjectItem, PersistentConsoleWidget] = {}
        self._filter_item_consoles: dict[ProjectItem, dict[str, JupyterConsoleWidget]] = {}
        self._persistent_consoles: dict[str, PersistentConsoleWidget] = {}
        self._jupyter_consoles: dict[str, JupyterConsoleWidget] = {}
        self._current_execution_keys: dict[ProjectItem, str] = {}
        self._project_setup_manager: QProcessExecutionManager | None = None
        self._user_mode_widget = None
        self._docks_hidden_for_user_mode: list[QDockWidget] = []
        # Setup main window menu
        self.add_zoom_action()
        self.add_menu_actions()
        self.tabifyDockWidget(self.ui.dockWidget_item, self.ui.dockWidget_chains)
        self.ui.dockWidget_item.raise_()
        self._chains_panel = WorkflowChainsPanel(self)
        self.ui.menuFile.setToolTipsVisible(True)
        self.ui.menuEdit.setToolTipsVisible(True)
        self.ui.menuConsoles.setToolTipsVisible(True)
        self._add_execute_actions()
        self.kernel_fetcher: KernelFetcher | None = None
        # Hidden QActions for debugging or testing
        self.show_properties_tabbar = QAction(self)
        self.show_supported_img_formats = QAction(self)
        self.set_debug_qactions()
        # Finalize init
        self.ui.tabWidget_item_properties.tabBar().hide()  # Hide tab bar in properties dock widget
        self.ui.listView_console_executions.hide()
        self.ui.listView_console_executions.installEventFilter(self)
        self.parse_project_item_modules()
        self.init_specification_model()
        self.make_item_properties_uis()
        self.items_toolbar.setup()
        self.spec_toolbar.setup()
        self.execute_toolbar.setup()
        self.mode_toolbar.setup()
        self.link_properties_widgets = {
            LoggingConnection: LinkPropertiesWidget(self, base_color=LINK_COLOR),
            LoggingJump: JumpPropertiesWidget(self, base_color=JUMP_COLOR),
        }
        for widget in self.link_properties_widgets.values():
            make_icons_theme_aware(widget)
        self.ui.tabWidget_item_properties.addTab(self.link_properties_widgets[LoggingConnection], "Link properties")
        self.ui.tabWidget_item_properties.addTab(self.link_properties_widgets[LoggingJump], "Loop properties")
        self._plugin_manager = PluginManager(self)
        self._plugin_manager.load_installed_plugins()
        self.refresh_toolbars()
        self.restore_dock_widgets()
        self.restore_ui()
        self.set_work_directory()
        self._disable_project_actions()
        self.connect_signals()

    def eventFilter(self, obj, ev):
        # Save/restore splitter states when hiding/showing execution lists
        if obj == self.ui.listView_console_executions:
            if ev.type() == QEvent.Type.Hide:
                self._qsettings.setValue("mainWindow/consoleSplitterPosition", self.ui.splitter_console.saveState())
            elif ev.type() == QEvent.Type.Show:
                splitter_state = self._qsettings.value("mainWindow/consoleSplitterPosition", defaultValue="false")
                if splitter_state != "false":
                    self.ui.splitter_console.restoreState(splitter_state)
        return super().eventFilter(obj, ev)

    def _setup_properties_title(self):
        self.label_item_name.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter)
        self.label_item_name.setMinimumHeight(28)
        self._button_item_dir.setIcon(QIcon(":icons/folder-open-regular.svg"))
        layout = QHBoxLayout(self._properties_title)
        layout.addWidget(self.label_item_name)
        layout.addWidget(self._button_item_dir)
        layout.setSpacing(0)
        layout.setContentsMargins(0, 0, 0, 0)

    def connect_signals(self):
        """Connect signals."""
        # Event and process log signals
        self.msg.connect(self.add_message)
        self.msg_success.connect(self.add_success_message)
        self.msg_error.connect(self.add_error_message)
        self.msg_warning.connect(self.add_warning_message)
        self.msg_proc.connect(self.add_process_message)
        self.msg_proc_error.connect(self.add_process_error_message)
        self.ui.textBrowser_eventlog.anchorClicked.connect(self.open_anchor)
        # Message box signals
        self.information_box.connect(self._show_message_box)
        self.error_box.connect(self._show_error_box)
        # Menu commands
        self.ui.actionNew.triggered.connect(self.new_project)
        self.ui.actionOpen.triggered.connect(lambda _: self.open_project())
        self.ui.actionOpen_recent.setMenu(self.recent_projects_menu)
        self.ui.actionOpen_recent.hovered.connect(self.show_recent_projects_menu)
        self.ui.actionStart_jupyter_console.setMenu(self.kernels_menu)
        self.kernels_menu.aboutToShow.connect(self.fetch_kernels)
        self.kernels_menu.aboutToHide.connect(self.stop_fetching_kernels)
        self.ui.actionStart_default_python_in_basic_console.triggered.connect(self.start_detached_python_basic_console)
        self.ui.actionStart_default_julia_in_basic_console.triggered.connect(self.start_detached_julia_basic_console)
        self.ui.actionSave.triggered.connect(self.save_project)
        self.ui.actionSave_As.triggered.connect(self.save_project_as)
        self.ui.actionClose.triggered.connect(lambda _checked: self.close_project())
        self.ui.open_project_settings_action.triggered.connect(self.open_project_settings)
        self.ui.actionNew_DB_editor.triggered.connect(self.new_db_editor)
        self.ui.actionSettings.triggered.connect(self.show_settings)
        self.ui.actionQuit.triggered.connect(self.close)
        self.ui.actionRemove_all.triggered.connect(self.remove_all_items)
        self.ui.actionInstall_plugin.triggered.connect(self._plugin_manager.show_install_plugin_dialog)
        self.ui.actionManage_plugins.triggered.connect(self._plugin_manager.show_manage_plugins_dialog)
        self.ui.actionUser_Guide.triggered.connect(self.show_user_guide)
        self.ui.actionGetting_started.triggered.connect(self.show_getting_started_guide)
        self.ui.open_spinedb_api_reference_action.triggered.connect(self.show_db_api_reference)
        self.ui.actionGitHub.triggered.connect(lambda: open_url(SPINE_TOOLBOX_REPO_URL))
        self.ui.actionAbout.triggered.connect(self.show_about)
        self.ui.actionRetrieve_project.triggered.connect(self.retrieve_project)
        self.ui.menuEdit.aboutToShow.connect(self.refresh_edit_action_states)
        self.ui.menuEdit.aboutToHide.connect(self.enable_edit_actions)
        # noinspection PyArgumentList
        self.ui.actionAbout_Qt.triggered.connect(lambda: QApplication.aboutQt())  # pylint: disable=unnecessary-lambda
        self.ui.actionRestore_Dock_Widgets.triggered.connect(self.restore_dock_widgets)
        self.ui.actionCopy.triggered.connect(self.project_item_to_clipboard)
        self.ui.actionPaste.triggered.connect(lambda: self.project_item_from_clipboard(duplicate_files=False))
        self.ui.actionDuplicate.triggered.connect(lambda: self.duplicate_project_item(duplicate_files=False))
        self.ui.actionPasteAndDuplicateFiles.triggered.connect(
            lambda: self.project_item_from_clipboard(duplicate_files=True)
        )
        self.ui.actionDuplicateAndDuplicateFiles.triggered.connect(
            lambda: self.duplicate_project_item(duplicate_files=True)
        )
        self.ui.actionOpen_project_directory.triggered.connect(self._open_project_directory)
        self.ui.actionOpen_item_directory.triggered.connect(self._open_project_item_directory)
        self.ui.actionRename_item.triggered.connect(self._rename_project_item)
        self.ui.actionRemove.triggered.connect(self._remove_selected_items)
        # Debug actions
        self.show_properties_tabbar.triggered.connect(self.toggle_properties_tabbar_visibility)
        self.show_supported_img_formats.triggered.connect(supported_img_formats)
        # Undo stack
        self.undo_stack.cleanChanged.connect(self.update_window_modified)
        # Views
        self.ui.listView_console_executions.selectionModel().currentChanged.connect(self._select_console_execution)
        self.ui.listView_console_executions.model().layoutChanged.connect(self._refresh_console_execution_list)
        # Execution
        self.ui.actionExecute_project.triggered.connect(self._execute_project)
        self.ui.actionExecute_selection.triggered.connect(self._execute_selection)
        self.ui.actionStop_execution.triggered.connect(self._stop_execution)
        # Open dir
        self._button_item_dir.clicked.connect(self._open_project_item_directory)
        # Consoles
        self.jupyter_console_requested.connect(self._setup_jupyter_console)
        self.kernel_shutdown.connect(self._handle_kernel_shutdown)
        self.persistent_console_requested.connect(
            self._setup_persistent_console, Qt.ConnectionType.BlockingQueuedConnection
        )

    @staticmethod
    def set_app_style():
        """Sets application style appropriate for each platform.

        The user can override the theme via appSettings/theme ("os", "light", or "dark").
        Fusion style is used on all platforms for dark mode since native styles
        (windowsvista, macOS) do not support programmatic dark palettes.
        """
        theme = QSettings("SpineProject", "Spine Toolbox").value("appSettings/theme", defaultValue="os")
        if sys.platform == "win32":
            if "windowsvista" in QStyleFactory.keys():
                QApplication.setStyle("windowsvista")
        elif sys.platform != "darwin":
            QApplication.setStyle("Fusion")
        use_dark = theme == "dark" or (
            theme == "os" and QApplication.instance().styleHints().colorScheme() == Qt.ColorScheme.Dark
        )
        if use_dark:
            QApplication.setStyle("Fusion")
            QApplication.setPalette(_make_dark_palette())
            QApplication.instance().setStyleSheet(
                "QDockWidget {"
                "    titlebar-close-icon: url(:/icons/menu_icons/times-white.svg);"
                "    titlebar-normal-icon: url(:/icons/menu_icons/float-white.svg);"
                "}"
            )
        elif theme == "light":
            QApplication.setStyle("Fusion")
            QApplication.setPalette(_make_light_palette())

    @staticmethod
    def set_error_mode():
        """Sets Windows error mode to show all error dialog boxes from subprocesses.

        See https://docs.microsoft.com/en-us/windows/win32/api/errhandlingapi/nf-errhandlingapi-seterrormode
        for documentation.
        """
        if sys.platform == "win32":
            import ctypes  # pylint: disable=import-outside-toplevel

            ctypes.windll.kernel32.SetErrorMode(0)

    def _update_qsettings(self):
        """Updates obsolete settings."""
        old_new = {
            "appSettings/useEmbeddedJulia": "appSettings/useJuliaKernel",
            "appSettings/useEmbeddedPython": "appSettings/usePythonKernel",
        }
        for old, new in old_new.items():
            if not self._qsettings.contains(new) and self._qsettings.contains(old):
                self._qsettings.setValue(new, self._qsettings.value(old))
                self._qsettings.remove(old)
        if self._qsettings.contains("appSettings/saveAtExit"):
            try:
                old_value = int(self._qsettings.value("appSettings/saveAtExit"))
            except ValueError:
                # Old value is already of correct form
                pass
            else:
                new_value = {0: "prompt", 1: "prompt", 2: "automatic"}[old_value]
                self._qsettings.setValue("appSettings/saveAtExit", new_value)

    def _update_execute_enabled(self):
        enabled_by_project = self._project.settings.enable_execute_all if self._project is not None else False
        self.ui.actionExecute_project.setEnabled(enabled_by_project and not self.execution_in_progress)
        if not enabled_by_project:
            self.ui.actionExecute_project.setToolTip("Executing entire project disabled by project settings.")
        else:
            self.ui.actionExecute_project.setToolTip(self._original_execute_project_action_tooltip)

    def _update_execute_selected_enabled(self):
        """Enables or disables execute selected action based on the number of selected items."""
        has_selection = bool(self._selected_item_names)
        self.ui.actionExecute_selection.setEnabled(has_selection and not self.execution_in_progress)

    @Slot(bool)
    def update_window_modified(self, clean):
        """Updates window modified status and save actions depending on the state of the undo stack."""
        self.setWindowModified(not clean)
        self.ui.actionSave.setDisabled(clean)

    def parse_project_item_modules(self):
        """Collects data from project item factories."""
        self.item_factories = load_project_items("spine_items")
        self._item_specification_factories = load_item_specification_factories("spine_items")

    def set_work_directory(self, new_work_dir=None):
        """Creates a work directory if it does not exist or changes the current work directory to given.

        Args:
            new_work_dir (str, optional): If given, changes the work directory to given
                and creates the directory if it does not exist.
        """
        verbose = new_work_dir is not None
        if not new_work_dir:
            new_work_dir = self._qsettings.value("appSettings/workDir", defaultValue=DEFAULT_WORK_DIR)
            if not new_work_dir:
                # It is possible "appSettings/workDir" is an empty string???
                new_work_dir = DEFAULT_WORK_DIR
        try:
            create_dir(new_work_dir)
            self._qsettings.setValue("appSettings/workDir", new_work_dir)
            if verbose:
                self.msg.emit(f"Work directory is now <b>{new_work_dir}</b>")
        except OSError:
            self.msg_error.emit(f"[OSError] Creating work directory {new_work_dir} failed. Check permissions.")

    def project(self):
        """Returns current project or None if no project open.

        Returns:
            SpineToolboxProject: current project or None
        """
        return self._project

    def qsettings(self):
        """Returns application preferences object."""
        return self._qsettings

    def item_specification_factories(self):
        """Returns project item specification factories.

        Returns:
            list of ProjectItemSpecificationFactory: specification factories
        """
        return self._item_specification_factories

    def update_window_title(self):
        """Updates main window title."""
        if not self._project:
            self.setWindowTitle("Spine Toolbox")
            return
        self.setWindowTitle(f"{self._project.name} [{self._project.project_dir}][*] - Spine Toolbox")

    @Slot(str)
    def init_tasks(self, project_dir_from_args: Optional[str]) -> None:
        """Performs tasks right after the main window is shown.

        Args:
            project_dir_from_args (str, optional): initial project directory from command line arguments
        """
        self._display_welcome_message()
        if sys.version_info < (3, 11):
            self._display_deprecated_python_warning()
        self.init_project(project_dir_from_args)

    def _display_welcome_message(self) -> None:
        """Shows a welcome message in the Event log."""
        p = os.path.join(f"{ONLINE_DOCUMENTATION_URL}", "getting_started.html")
        getting_started_anchor = (
            "<a title='"
            + p
            + f"' href='{ONLINE_DOCUMENTATION_URL}/getting_started.html'>Getting Started</a>"
        )
        welcome_msg = f"Welcome to Spine Toolbox! If you need help, please read the {getting_started_anchor} guide."
        self.msg.emit(welcome_msg)

    def _display_deprecated_python_warning(self) -> None:
        """Shows a warning message in Event log."""
        self.msg_warning.emit("Please upgrade your Python.")
        self.msg_warning.emit(
            f"Your Python version {sys.version_info[0]}.{sys.version_info[1]} is unsupported. Expect trouble."
        )

    def init_project(self, project_dir: Optional[str]) -> None:
        """Initializes project at application start-up.

        Opens the project given on command line
        or, if missing,
        the last project that was open when app was closed (if enabled in Settings).

        Args:
            project_dir (str): project directory
        """
        if not project_dir:
            open_previous_project = int(self._qsettings.value("appSettings/openPreviousProject", defaultValue="0"))
            # 2: Qt.CheckState.Checked, ie. open_previous_project==True
            if (
                open_previous_project != Qt.CheckState.Checked.value
            ):
                return
            project_dir = self._qsettings.value("appSettings/previousProject", defaultValue="")
            if not project_dir:
                return
        if os.path.isfile(project_dir) and project_dir.endswith(".proj"):
            # Before we had project dirs, we opened .proj files.
            # Now we just give up.
            return
        if not os.path.isdir(project_dir):
            self.msg_error.emit(
                f"Cannot open previously opened project. "
                f"Directory <b>{project_dir}</b> may have been moved or deleted."
            )
            remove_path_from_recent_projects(self._qsettings, project_dir)
            return
        project_dict = load_project_dict(project_dir)
        version = project_dict.get("project", {}).get("version")
        if not version:
            self.msg_error.emit(
                f"Cannot open previously opened project <b>'{project_dir}'</b>. "
                f"Project version information is missing."
            )
            return
        if version > LATEST_PROJECT_VERSION:
            self.msg_warning.emit(
                f"Cannot open previously opened project <b>'{project_dir}'</b>. "
                f"Project version {version} requires a newer Spine Toolbox "
                f"(current support: {LATEST_PROJECT_VERSION})."
            )
            return
        self.open_project(project_dir, clear_event_log=False)

    @Slot()
    def new_project(self) -> None:
        """Opens a file dialog where user can select a directory where a project is created.
        Pops up a question box if selected directory is not empty or if it already contains
        a Spine Toolbox project. Initial project name is the directory name.
        """
        recents = self.qsettings().value("appSettings/recentProjectStorages", defaultValue=None)
        home_dir = os.path.abspath(os.path.join(str(pathlib.Path.home())))
        if not recents:
            initial_path = home_dir
        else:
            recents_lst = str(recents).split("\n")
            if not os.path.isdir(recents_lst[0]):
                # Remove obsolete entry from recentProjectStorages
                OpenProjectDialog.remove_directory_from_recents(recents_lst[0], self.qsettings())
                initial_path = home_dir
            else:
                initial_path = recents_lst[0]
        # noinspection PyCallByClass
        project_dir = QFileDialog.getExistingDirectory(self, "Select project directory (New project...)", initial_path)
        if not project_dir:
            return
        if not os.path.isdir(project_dir):  # Just to be sure, probably not needed
            self.msg_error.emit("Selection is not a directory, please try again")
            return
        # Check if directory is empty and/or a project directory
        if not self.overwrite_check(project_dir):
            return
        self.create_project(project_dir)

    def create_project(self, proj_dir):
        """Creates new project and sets it active.

        Args:
            proj_dir (str): Path to project directory
        """
        if self._project is not None:
            if not self.close_project():
                return
        self.ui.textBrowser_eventlog.clear()
        self.undo_stack.clear()
        self._project = SpineToolboxProject(
            self,
            proj_dir,
            self._plugin_manager.plugin_specs,
            app_settings=self._qsettings,
            settings=ProjectSettings(),
            logger=self,
        )
        self.specification_model.connect_to_project(self._project)
        self._enable_project_actions()
        self.ui.actionSave.setDisabled(True)  # Disable in a clean project
        self._connect_project_signals()
        self.update_window_title()
        self.ui.graphicsView.reset_zoom()
        # Update recentProjects
        update_recent_projects(self._qsettings, self._project.name, self._project.project_dir)
        # Update recentProjectStorages
        OpenProjectDialog.update_recents(os.path.abspath(os.path.join(proj_dir, os.path.pardir)), self.qsettings())
        self.save_project()
        self._plugin_manager.reload_plugins_with_local_data()
        self.msg.emit(f"New project <b>{self._project.name}</b> is now open")

    def open_project(self, load_dir: str | None=None, clear_event_log: bool=True) -> bool:
        """Opens project from a selected or given directory.

        Args:
            load_dir: Path to project base directory. If default value is used,
                a file explorer dialog is opened where the user can select the
                project to open.
            clear_event_log: True clears the Event log before opening the project

        Returns:
            True when opening the project succeeded, False otherwise
        """
        if not load_dir:
            custom_open_dialog = self.qsettings().value("appSettings/customOpenProjectDialog", defaultValue="true")
            if custom_open_dialog == "true":
                dialog = OpenProjectDialog(self)
                if not dialog.exec():
                    return False
                load_dir = dialog.selection()
            else:
                recents = self.qsettings().value("appSettings/recentProjectStorages", defaultValue=None)
                if not recents:
                    start_dir = os.path.abspath(os.path.join(str(pathlib.Path.home())))
                else:
                    start_dir = str(recents).split("\n", maxsplit=1)[0]
                load_dir = QFileDialog.getExistingDirectory(self, caption="Open Spine Toolbox Project", dir=start_dir)
                if not load_dir:
                    return False  # Cancelled
        if not self.restore_project(load_dir, clear_event_log=clear_event_log):
            if not self.undo_stack.isClean():  # If current project not saved, don't exit it
                self.msg_warning.emit(f"Cancelled opening project {load_dir}. Current project has unsaved changes.")
                return False
            # If opening project failed, don't clear the event log so that the error message is visible
            self.close_project(ask_confirmation=False, clear_event_log=False)
            return False
        return True

    def restore_project(self, project_dir, ask_confirmation=True, clear_event_log=True):
        """Initializes UI, Creates project, models, connections, etc., when opening a project.

        Args:
            project_dir (str): Project directory
            ask_confirmation (bool): True closes the previous project with a confirmation box if user has enabled this
            clear_event_log (bool): True clears the Event log before loading the project

        Returns:
            bool: True when restoring project succeeded, False otherwise
        """
        if not self.close_project(ask_confirmation):
            return False
        # Create project
        self.undo_stack.clear()
        self._project = SpineToolboxProject(
            self,
            project_dir,
            self._plugin_manager.plugin_specs,
            app_settings=self._qsettings,
            settings=ProjectSettings(),
            logger=self,
        )
        self.specification_model.connect_to_project(self._project)
        self.ui.actionSave.setDisabled(True)  # Save is disabled in a clean project
        self._connect_project_signals()
        self.update_window_title()
        # Populate project model with project items
        if clear_event_log:
            self.ui.textBrowser_eventlog.clear()
        try:
            success = self._project.load(self._item_specification_factories, self.item_factories, self._confirm_project_upgrade)
        except (ProjectLoadingFailed, ProjectUpgradeFailed, InvalidProjectDict) as error:
            self.msg_error.emit(str(error))
            success = False
        if not success:
            remove_path_from_recent_projects(self._qsettings, self._project.project_dir)
            return False
        self._enable_project_actions()
        self._plugin_manager.reload_plugins_with_local_data()
        self._project.settings_updated.connect(self._handle_project_settings_update)
        # Reset zoom on Design View
        self.ui.graphicsView.reset_zoom()
        self._rebuild_group_frames()
        self._chains_panel.refresh()
        update_recent_projects(self._qsettings, self._project.name, self._project.project_dir)
        self.msg.emit(f"Project <b>{self._project.name}</b> is now open")
        self._offer_project_setup(self._project.project_dir)
        return True

    def _offer_project_setup(self, project_dir: str) -> None:
        """Asks the user whether to install/update the current project's own dependencies and run its setup script."""
        script_name = find_project_setup_script(project_dir)
        if script_name is None:
            return
        if self._qsettings.value(f"appSettings/projectSetupDone/{project_dir}", defaultValue=False, type=bool):
            return
        button = QMessageBox.question(
            self,
            "Install project dependencies?",
            f"This project bundles a setup script (<b>{script_name}</b>). <br><br>Install/update its "
            f"dependencies into the current Python environment and run the setup script now?",
        )
        if button != QMessageBox.StandardButton.Yes:
            return
        self._install_project_dependencies(project_dir)

    def _install_project_dependencies(self, project_dir: str) -> None:
        """Editable-installs the project directory if it is installable, then runs its setup script."""
        if not is_installable_project(project_dir):
            self._handle_project_install_finished(0, project_dir)
            return
        python = resolve_python_interpreter(self._qsettings)
        args = ["-m", "pip", "install", "--upgrade", "-e", project_dir]
        self._project_setup_manager = QProcessExecutionManager(self, python, args, semisilent=True)
        self._project_setup_manager.execution_finished.connect(
            lambda exit_code: self._handle_project_install_finished(exit_code, project_dir)
        )
        self.msg.emit(f"Installing dependencies for <b>{project_dir}</b>...")
        self._project_setup_manager.start_execution()

    def _handle_project_install_finished(self, exit_code: int, project_dir: str) -> None:
        """Runs the project's setup script once its dependencies have been installed."""
        self._project_setup_manager = None
        if exit_code != 0:
            self.msg_error.emit("Installing project dependencies failed, setup script was not run")
            return
        python = resolve_python_interpreter(self._qsettings)
        script_name = find_project_setup_script(project_dir)
        script_path = os.path.join(project_dir, script_name)
        self._project_setup_manager = QProcessExecutionManager(
            self, python, [script_path, "--skip-git"], semisilent=True
        )
        self._project_setup_manager.execution_finished.connect(
            lambda exit_code: self._handle_project_setup_finished(exit_code, project_dir)
        )
        self.msg.emit(f"Running <b>{script_name}</b>...")
        self._project_setup_manager.start_execution(workdir=project_dir)

    def _handle_project_setup_finished(self, exit_code: int, project_dir: str) -> None:
        """Reports the outcome of the project setup script."""
        self._project_setup_manager = None
        if exit_code == 0:
            # same QSettings key the QML user-mode UI sets, so switching modes won't offer to install again
            self._qsettings.setValue(f"appSettings/projectSetupDone/{project_dir}", True)
            self.msg_success.emit("Project setup finished successfully")
        else:
            self.msg_error.emit("Project setup script failed")

    def _confirm_project_upgrade(self, project_dir: pathlib.Path | str) -> bool:
        """Asks user whether to upgrade the project to a new version."""
        button = QMessageBox.question(
            self,
            "Upgrade project?",
            f"Project <b>{project_dir}</b> needs an upgrade to work "
            f"with this version of Spine Toolbox. <br><br>Upgrade project?",
        )
        if button == QMessageBox.StandardButton.Yes:
            return True
        return False

    def _toolbars(self):
        """Yields all toolbars in the window."""
        yield self.items_toolbar
        yield self.spec_toolbar
        yield from self._plugin_manager.plugin_toolbars.values()

    def set_toolbar_colored_icons(self, checked):
        for toolbar in self._toolbars():
            toolbar.set_colored_icons(checked)

    def _disable_project_actions(self):
        """Disables all project-related actions, except
        New project, Open project and Open recent. Called
        in the constructor and when closing a project."""
        for toolbar in self._toolbars():
            toolbar.set_project_actions_enabled(False)
        self.ui.actionOpen_project_directory.setDisabled(True)
        self.ui.actionSave.setDisabled(True)
        self.ui.actionSave_As.setDisabled(True)
        self.ui.actionClose.setDisabled(True)
        self.ui.open_project_settings_action.setDisabled(True)
        self.ui.actionExecute_project.setDisabled(True)
        self.ui.actionExecute_selection.setDisabled(True)
        self.ui.actionStop_execution.setDisabled(True)

    def _enable_project_actions(self):
        """Enables all project-related actions. Called when a
        new project is created and when a project is opened."""
        for toolbar in self._toolbars():
            toolbar.set_project_actions_enabled(True)
        self.ui.actionOpen_project_directory.setEnabled(True)
        self.ui.actionSave.setEnabled(True)
        self.ui.actionSave_As.setEnabled(True)
        self.ui.actionClose.setEnabled(True)
        self.ui.open_project_settings_action.setEnabled(True)
        self._unset_execution_in_progress()

    def refresh_toolbars(self) -> None:
        """Set toolbars' color using subtle palette-derived shades."""
        base = QApplication.palette().color(QPalette.ColorRole.Window)
        all_toolbars = list(self._toolbars())
        for k, toolbar in enumerate(all_toolbars):
            factor = 100 + (k - len(all_toolbars) // 2) * 5
            color = base.lighter(factor) if factor >= 100 else base.darker(200 - factor)
            toolbar.set_color(color)
            if self.toolBarArea(toolbar) == Qt.NoToolBarArea:
                self.addToolBar(Qt.TopToolBarArea, toolbar)
        self.execute_toolbar.set_color(base)
        if self.toolBarArea(self.execute_toolbar) == Qt.NoToolBarArea:
            self.addToolBar(Qt.TopToolBarArea, self.execute_toolbar)
        self.mode_toolbar.set_color(QApplication.palette().color(QPalette.ColorRole.Button))
        if self.toolBarArea(self.mode_toolbar) == Qt.NoToolBarArea:
            self.addToolBar(Qt.TopToolBarArea, self.mode_toolbar)

    @Slot()
    def show_recent_projects_menu(self):
        """Updates and sets up the recent projects menu to File-Open recent menu item."""
        if not self.recent_projects_menu.isVisible():
            self.recent_projects_menu = RecentProjectsPopupMenu(self)
            self.ui.actionOpen_recent.setMenu(self.recent_projects_menu)

    @Slot()
    def _handle_project_settings_update(self) -> None:
        self._update_execute_enabled()

    @Slot()
    def fetch_kernels(self):
        """Starts a thread for fetching local kernels."""
        if self.kernel_fetcher is not None and self.kernel_fetcher.isRunning():
            return
        QApplication.setOverrideCursor(Qt.CursorShape.BusyCursor)
        self.kernels_menu.clear()
        conda_path = self.qsettings().value("appSettings/condaPath", defaultValue="")
        self.kernel_fetcher = KernelFetcher(conda_path)
        self.kernel_fetcher.kernel_found.connect(self.kernels_menu.add_kernel)
        self.kernel_fetcher.finished.connect(self.restore_override_cursor)
        self.ui.actionStart_jupyter_console.setMenu(self.kernels_menu)
        self.kernel_fetcher.start()

    @Slot()
    def stop_fetching_kernels(self):
        """Terminates kernel fetcher thread."""
        if self.kernel_fetcher is not None:
            self.kernel_fetcher.stop_fetcher.emit()

    @Slot()
    def restore_override_cursor(self):
        """Restores default mouse cursor."""
        QApplication.restoreOverrideCursor()

    @Slot()
    def save_project(self) -> None:
        """Saves project."""
        if not self._project:
            self.msg.emit("Please open or create a project first")
            return
        self._project.save()
        self.msg.emit(f"Project <b>{self._project.name}</b> saved")
        self.undo_stack.setClean()

    @Slot()
    def save_project_as(self) -> None:
        """Asks user for a new project directory and duplicates the current project there.
        The name of the duplicated project will be the new directory name. The duplicated
        project is activated."""
        if not self._project:
            self.msg.emit("Please open or create a project first")
            return
        # Ask for a new directory
        # noinspection PyCallByClass, PyArgumentList
        answer = QFileDialog.getExistingDirectory(
            self,
            "Select new project directory (Save as...)",
            os.path.abspath(os.path.join(self._project.project_dir, os.path.pardir)),
        )
        if not answer:  # Canceled
            return
        # Just do regular save if selected directory is the same as the current project directory
        if pathlib.Path(answer) == pathlib.Path(self._project.project_dir):
            self.msg_warning.emit("Project directory unchanged")
            self.save_project()
            return
        if not self.overwrite_check(answer):
            return
        if not self.undo_stack.isClean():
            self.save_project()  # Save before copying the project, so the changes are not discarded
        self.msg.emit(f"Saving project to directory {answer}")
        recursive_overwrite(self, self._project.project_dir, answer, silent=False)
        if not self.restore_project(answer, ask_confirmation=False):
            return
        self.save_project()  # Save to update project name in project.json, must be done after restore_project()
        # noinspection PyCallByClass, PyArgumentList
        QMessageBox.information(self, f"Project {self._project.name} saved", f"Project directory is now\n\n{answer}")

    def close_project(self, ask_confirmation=True, clear_event_log=True):
        """Closes the current project.

        Args:
            ask_confirmation (bool): if False, no confirmation whatsoever is asked from user
            clear_event_log (bool): if True, the event log is cleared after closing the project

        Returns:
            bool: True when no project open or when it's closed successfully, False otherwise.
        """
        if not self._project:
            return True
        if ask_confirmation and not self.undo_stack.isClean():
            save_at_exit = self._qsettings.value("appSettings/saveAtExit", defaultValue="prompt")
            if save_at_exit == "prompt" and not self._confirm_project_close():
                return False
            if save_at_exit == "automatic" and not self.save_project():
                return False
        if not self.undo_critical_commands():
            return False
        self.clear_ui()
        self._project.tear_down()
        self._project = None
        self._chains_panel.refresh()
        self._disable_project_actions()
        self.undo_stack.clear()
        self.update_window_title()
        if clear_event_log:
            self.ui.textBrowser_eventlog.clear()
        return True

    @Slot()
    def open_project_settings(self) -> None:
        """Opens a dialog where the user can manage current project's settings."""
        if not self._project:
            return
        dialog = ProjectSettingsDialog(self, self._project)
        dialog.show()

    def init_specification_model(self):
        """Initializes specification model."""
        factory_icons = {
            item_type: ColoredIcon(factory.icon(), None, QSize(16, 16))
            for item_type, factory in self.item_factories.items()
        }
        self.specification_model = ProjectItemSpecificationModel(factory_icons)
        for item_type in self.item_factories:
            model = self.filtered_spec_factory_models[item_type] = FilteredSpecificationModel(item_type)
            model.setSourceModel(self.specification_model)

    def make_item_properties_uis(self):
        for item_type, factory in self.item_factories.items():
            properties_ui = self._item_properties_uis[item_type] = factory.make_properties_widget(self)
            properties_ui.set_color_and_icon(factory.icon_color(), factory.icon())
            make_icons_theme_aware(properties_ui)
            self.ui.tabWidget_item_properties.addTab(properties_ui, item_type)

    def add_project_items(self, items_dict):
        """Pushes an AddProjectItemsCommand to the undo stack.

        Args:
            items_dict (dict): mapping from item name to item dictionary
        """
        if self._project is None or not items_dict:
            return
        self.undo_stack.push(AddProjectItemsCommand(self._project, items_dict, self.item_factories))

    def supports_specifications(self, item_type):
        """Returns True if given project item type supports specifications.

        Returns:
            bool: True if item supports specifications, False otherwise
        """
        return item_type in self._item_specification_factories

    def restore_ui(self):
        """Restore UI state from previous session."""
        window_size = self._qsettings.value("mainWindow/windowSize", defaultValue="false")
        window_pos = self._qsettings.value("mainWindow/windowPosition", defaultValue="false")
        window_state = self._qsettings.value("mainWindow/windowState", defaultValue="false")
        window_maximized = self._qsettings.value("mainWindow/windowMaximized", defaultValue="false")  # returns str
        n_screens = self._qsettings.value("mainWindow/n_screens", defaultValue=1)  # number of screens on last exit
        # noinspection PyArgumentList
        n_screens_now = len(QGuiApplication.screens())  # Number of screens now
        original_size = self.size()
        # Note: cannot use booleans since Windows saves them as strings to registry
        if window_size != "false":
            self.resize(window_size)  # Expects QSize
        else:
            self.resize(1024, 800)
        if window_pos != "false":
            self.move(window_pos)  # Expects QPoint
        if window_state != "false":
            self.restoreState(window_state, version=1)  # Toolbar and dockWidget positions. Expects QByteArray
        if n_screens_now < int(n_screens):
            # There are less screens available now than on previous application startup
            # Move main window to position 0,0 to make sure that it is not lost on another screen that does not exist
            self.move(0, 0)
        ensure_window_is_on_screen(self, original_size)
        if window_maximized == "true":
            self.setWindowState(Qt.WindowState.WindowMaximized)

    def clear_ui(self):
        """Clean UI to make room for a new or opened project."""
        self.activate_no_selection_tab()  # Clear properties widget
        self._restore_original_console()
        self.ui.graphicsView.scene().clear_icons_and_links()  # Clear all items from scene
        self._shutdown_engine_kernels()
        self._close_consoles()

    def undo_critical_commands(self):
        """Undoes critical commands in the undo stack.

        Returns:
            Bool: False if any critical commands aren't successfully undone
        """
        if self.undo_stack.isClean():
            return True
        commands = [self.undo_stack.command(ind) for ind in range(self.undo_stack.index())]

        def is_critical(cmd):
            if isinstance(cmd, SpineToolboxCommand):
                return cmd.is_critical
            return any(is_critical(cmd.child(i)) for i in range(cmd.childCount()))

        def successfully_undone(cmd):
            if isinstance(cmd, SpineToolboxCommand):
                return cmd.successfully_undone
            return all(successfully_undone(cmd.child(i)) for i in range(cmd.childCount()))

        critical_commands = [cmd for cmd in commands if is_critical(cmd)]
        if not critical_commands:
            return True
        for cmd in reversed(critical_commands):
            cmd.undo()
            if not successfully_undone(cmd):
                return False
        return True

    def overwrite_check(self, project_dir):
        """Checks if given directory is a project directory and/or empty
        And asks the user what to do in that case.

        Args:
            project_dir (str): Abs. path to a directory

        Returns:
            bool: True if user wants to overwrite an existing project or
            if the directory is not empty and the user wants to make it
            into a Spine Toolbox project directory anyway. False if user
            cancels the action.
        """
        # Check if directory is empty and/or a project directory
        is_project_dir = os.path.isdir(os.path.join(project_dir, ".spinetoolbox"))
        empty = not bool(os.listdir(project_dir))
        if not empty:
            if is_project_dir:
                msg1 = (
                    f"Directory <b>{project_dir}</b> already contains a Spine Toolbox project.<br/><br/>"
                    f"Would you like to overwrite the existing project?"
                )
                box1 = QMessageBox(
                    QMessageBox.Icon.Question,
                    "Overwrite?",
                    msg1,
                    buttons=QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
                    parent=self,
                )
                box1.button(QMessageBox.StandardButton.Ok).setText("Overwrite")
                answer1 = box1.exec()
                if answer1 != QMessageBox.StandardButton.Ok:
                    return False
            else:
                msg2 = (
                    f"Directory <b>{project_dir}</b> is not empty.<br/><br/>"
                    f"Would you like to make this directory into a Spine Toolbox project?"
                )
                box2 = QMessageBox(
                    QMessageBox.Icon.Question,
                    "Not empty",
                    msg2,
                    buttons=QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
                    parent=self,
                )
                box2.button(QMessageBox.StandardButton.Ok).setText("Go ahead")
                answer2 = box2.exec()
                if answer2 != QMessageBox.StandardButton.Ok:
                    return False
        return True

    def refresh_active_elements(self, active_project_item, active_link_item, selected_item_names):
        self._selected_item_names = selected_item_names
        self._update_execute_selected_enabled()
        self.ui.textBrowser_eventlog.set_item_log_selected(False)
        self._set_active_project_item(active_project_item)
        self._set_active_link_item(active_link_item)
        self._activate_properties_tab()
        self.ui.textBrowser_eventlog.set_item_log_selected(True)

    def _activate_properties_tab(self):
        if self.active_project_item:
            self.activate_item_tab()
            return
        self._restore_original_console()
        if self.active_link_item:
            self.activate_link_tab()
            return
        self.activate_no_selection_tab()

    def _set_active_project_item(self, active_project_item):
        """Activates given project item.

        Args:
            active_project_item (ProjectItemBase or NoneType): Active project item
        """
        if self.active_project_item == active_project_item:
            return
        if self.active_project_item:
            # Deactivate old active project item
            if not self.active_project_item.deactivate():
                self.msg_error.emit(f"Something went wrong in disconnecting {self.active_project_item.name} signals")
            self._item_properties_uis[self.active_project_item.item_type()].unset_item()
        self.active_project_item = active_project_item
        if self.active_project_item:
            self.active_project_item.activate()
            self._item_properties_uis[self.active_project_item.item_type()].set_item(self.active_project_item)

    def _set_active_link_item(self, active_link_item):
        """Activates given link and connects it to the corresponding Properties widget.

        Args:
            active_link_item (LoggingConnection or LoggingJump, optional): Active link
        """
        if self.active_link_item is active_link_item:
            return
        if self.active_link_item:
            self.link_properties_widgets[type(self.active_link_item)].unset_link()
        self.active_link_item = active_link_item
        if self.active_link_item:
            self.link_properties_widgets[type(self.active_link_item)].set_link(self.active_link_item)

    def activate_no_selection_tab(self):
        """Shows 'No Selection' tab."""
        for i in range(self.ui.tabWidget_item_properties.count()):
            if self.ui.tabWidget_item_properties.tabText(i) == "No Selection":
                self.ui.tabWidget_item_properties.setCurrentIndex(i)
                break
        self.ui.dockWidget_item.setWindowTitle("Properties")

    def activate_item_tab(self):
        """Shows active project item properties tab according to item type."""
        # Find tab index according to item type
        for i in range(self.ui.tabWidget_item_properties.count()):
            if self.ui.tabWidget_item_properties.tabText(i) == self.active_project_item.item_type():
                self.ui.tabWidget_item_properties.setCurrentIndex(i)
                break
        self.ui.tabWidget_item_properties.currentWidget().layout().insertWidget(0, self._properties_title)
        # Set QDockWidget title to selected item's type
        self.ui.dockWidget_item.setWindowTitle(self.active_project_item.item_type() + " Properties")
        color = self._item_properties_uis[self.active_project_item.item_type()].fg_color
        ss = f"QWidget{{background: {color.name()}; color: black;}}"
        self._properties_title.setStyleSheet(ss)
        self._button_item_dir.show()
        self._button_item_dir.setToolTip(f"<html>Open <b>{self.active_project_item.name}</b> directory.</html>")

    def activate_link_tab(self):
        """Shows link properties tab."""
        tab_text = {LoggingConnection: "Link properties", LoggingJump: "Loop properties"}[type(self.active_link_item)]
        for i in range(self.ui.tabWidget_item_properties.count()):
            if self.ui.tabWidget_item_properties.tabText(i) == tab_text:
                self.ui.tabWidget_item_properties.setCurrentIndex(i)
                break
        self.ui.tabWidget_item_properties.currentWidget().layout().insertWidget(0, self._properties_title)
        self.ui.dockWidget_item.setWindowTitle(tab_text)
        color = self.link_properties_widgets[type(self.active_link_item)].fg_color
        ss = f"QWidget{{background: {color.name()}; color: black;}}"
        self._properties_title.setStyleSheet(ss)
        self._button_item_dir.hide()

    def update_properties_ui(self):
        widget = self._get_active_properties_widget()
        if widget is not None:
            widget.repaint()

    def _get_active_properties_widget(self):
        """Returns the active item's or link's properties widget or None if no item or link is active."""
        if self.active_project_item is not None:
            return self._item_properties_uis[self.active_project_item.item_type()]
        if self.active_link_item is not None:
            return self.link_properties_widgets[type(self.active_link_item)]
        return None

    def add_specification(self, specification):
        """Pushes an AddSpecificationCommand to undo stack."""
        self.undo_stack.push(AddSpecificationCommand(self._project, specification, save_to_disk=True))

    @Slot()
    def import_specification(self) -> None:
        """Opens a file dialog where the user can select an existing specification
        definition file (.json). If file is valid, pushes AddSpecificationCommand to undo stack.
        """
        if not self._project:
            self.msg.emit("Please create a new project or open an existing one first")
            return
        # noinspection PyCallByClass, PyTypeChecker, PyArgumentList
        answer = QFileDialog.getOpenFileName(
            self, "Select Specification file", self._project.project_dir, "JSON (*.json)"
        )
        if answer[0] == "":  # Cancel button clicked
            return
        def_file = os.path.abspath(answer[0])
        # Load specification
        local_data = load_specification_local_data(self._project.project_dir)
        try:
            specification_dict = load_specification_dict(def_file)
            merge_local_dict_to_specification_dict(
                local_data, specification_dict
            )
            specification = specification_from_dict(specification_dict, self._item_specification_factories, self._qsettings, self)
        except SpecificationLoadingFailed as error:
            self.msg_error.emit(str(error))
            return
        self.undo_stack.push(AddSpecificationCommand(self._project, specification, save_to_disk=False))

    def replace_specification(self, name, specification):
        """Pushes an ReplaceSpecificationCommand to undo stack."""
        if name == specification.name:
            # If the spec name didn't change, we don't need to make a command.
            # This is because the changes don't affect the project.json file.
            self._project.replace_specification(name, specification)
            return
        self.undo_stack.push(ReplaceSpecificationCommand(self._project, name, specification))

    @Slot(str)
    def repair_specification(self, name):
        """Repairs specification if it is broken.

        Args:
            name (str): Specification's name
        """
        specification = self._project.get_specification(name)
        item_factory = self.item_factories.get(specification.item_type)
        if item_factory is not None:
            item_factory.repair_specification(self, specification)

    def prompt_save_location(self, title, proposed_path, file_filter):
        """Shows a dialog for the user to select a path to save a file.

        Args:
            title (str): Dialog window title
            proposed_path (str): Proposed location.
            file_filter (str): File extension filter

        Returns:
            str: Absolute path or None if dialog was cancelled
        """
        answer = QFileDialog.getSaveFileName(self, title, proposed_path, file_filter)
        if not answer[0]:  # Cancel button clicked
            return None
        return os.path.abspath(answer[0])

    @Slot(str, str)
    def _log_specification_saved(self, name, path):
        """Prints a message in the event log, saying that given spec was saved in a certain location,
        together with a clickable link to change the location.

        Args:
            name (str): Specification's name
            path (str): Specification's file path
        """
        self.msg_success.emit(
            f"Specification <b>{name}</b> successfully saved as "
            f"<a href='file:///{path}'>{path}</a> "
            f"<a href='change_spec_file.{name}'><b>[change]</b></a>"
        )

    @Slot()
    def remove_all_items(self):
        """Pushes a RemoveAllProjectItemsCommand to the undo stack."""
        if self._project is None or not self._project.has_items():
            self.msg.emit("No project items to remove.")
            return
        delete_data = int(self._qsettings.value("appSettings/deleteData", defaultValue="0")) != 0
        msg = "Remove all items from project? "
        if not delete_data:
            msg += "Item data directory will still be available in the project directory after this operation."
        else:
            msg += "<br><br><b>Warning: Item data will be permanently lost after this operation.</b>"
        message_box = QMessageBox(
            QMessageBox.Icon.Question,
            "Remove All Items",
            msg,
            buttons=QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
            parent=self,
        )
        message_box.button(QMessageBox.StandardButton.Ok).setText("Remove Items")
        answer = message_box.exec()
        if answer != QMessageBox.StandardButton.Ok:
            return
        self.undo_stack.push(RemoveAllProjectItemsCommand(self._project, self.item_factories, delete_data=delete_data))

    def register_anchor_callback(self, url, callback):
        """Registers a callback for a given anchor in event log, see ``open_anchor()``.
        Used by ``ToolFactory.repair_specification()``.

        Args:
            url (str): Anchor url
            callback (function): Function to call when the anchor is clicked
        """
        self._anchor_callbacks[url] = callback

    @Slot(QUrl)
    def open_anchor(self, qurl):
        """Open file explorer in the directory given in qurl.

        Args:
            qurl (QUrl): The url to open
        """
        url = qurl.url()
        if url == "#":  # This is a Tip so do not try to open the URL
            return
        if url.startswith("change_spec_file."):
            _, spec_name = url.split(".")
            self._change_specification_file_location(spec_name)
            return
        callback = self._anchor_callbacks.get(url, None)
        if callback is not None:
            callback()
            return
        # noinspection PyTypeChecker, PyCallByClass, PyArgumentList
        res = QDesktopServices.openUrl(qurl)
        if not res:
            self.msg_error.emit(f"Unable to open <b>{url}</b>")

    def _change_specification_file_location(self, name):
        """Prompts user for new location for a project item specification.

        Delegates saving to project if one is open by pushing a command to the undo stack,
        otherwise tries to find the specification from the plugin manager.

        Args:
            name (str): Specification's name
        """
        if self._project is not None:
            if not self._project.is_specification_name_reserved(name):
                self.msg_error.emit(f"Unable to find specification '{name}'")
                return
            spec = self._project.get_specification(name)
            path = self.prompt_save_location(
                f"Save {spec.item_type} specification", spec.definition_file_path, "JSON (*.json)"
            )
            if path is None:
                return
            self.undo_stack.push(SaveSpecificationAsCommand(self._project, name, path))
            return
        spec = None
        for plugin_spec in self._plugin_manager.plugin_specs:
            if plugin_spec.name == name:
                spec = plugin_spec
                break
        if spec is None:
            self.msg_error.emit(f"Unable to find specification '{name}'.")
            return
        path = self.prompt_save_location(
            f"Save {spec.item_type} specification", spec.definition_file_path, "JSON (*.json)"
        )
        if path is None:
            return
        spec.definition_file_path = path
        if not spec.save():
            return
        self._log_specification_saved(spec.name, path)

    @Slot(QModelIndex, QPoint)
    def show_specification_context_menu(self, ind, global_pos):
        """Context menu for item specifications.

        Args:
            ind (QModelIndex): In the ProjectItemSpecificationModel
            global_pos (QPoint): Mouse position
        """
        if not self.project():
            return
        spec = self.specification_model.specification(ind.row())
        if not self.supports_specification(spec.item_type):
            return
        item_factory = self.item_factories[spec.item_type]
        menu = item_factory.make_specification_menu(self, ind)
        menu.exec(global_pos)
        menu.deleteLater()
        menu = None

    @Slot(QModelIndex)
    def edit_specification(self, index, item):
        """Opens a specification editor widget.

        Args:
            index (QModelIndex): Index of the item (from double-click or context menu signal)
            item (ProjectItem, optional)
        """
        if not index.isValid():
            return
        specification = self.specification_model.specification(index.row())
        # Open spec in Tool specification edit widget
        if item and item.item_type() == "Importer":
            item.edit_specification()
            return
        self.show_specification_form(specification.item_type, specification, item)

    @Slot(QModelIndex)
    def remove_specification(self, index):
        """Removes specification from project.

        Args:
            index (QModelIndex): Index of the specification item
        """
        if not index.isValid():
            return
        specification = self.specification_model.specification(index.row())
        message = f"Remove Specification <b>{specification.name}</b> from Project?"
        message_box = QMessageBox(
            QMessageBox.Icon.Question,
            "Remove Specification",
            message,
            buttons=QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
            parent=self,
        )
        message_box.button(QMessageBox.StandardButton.Ok).setText("Remove Specification")
        answer = message_box.exec()
        if answer != QMessageBox.StandardButton.Ok:
            return
        self.undo_stack.push(RemoveSpecificationCommand(self._project, specification.name))

    @busy_effect
    @Slot(QModelIndex)
    def open_specification_file(self, index):
        """Open the specification definition file in the default (.json) text-editor.

        Args:
            index (QModelIndex): Index of the item
        """
        if not index.isValid():
            return
        specification = self.specification_model.specification(index.row())
        file_path = specification.definition_file_path
        # Check if file exists first. openUrl may return True if file doesn't exist
        if not os.path.isfile(file_path):
            logging.error("Failed to open editor for %s", file_path)
            self.msg_error.emit(f"Specification file <b>{file_path}</b> not found.")
            return
        tool_specification_url = "file:///" + file_path
        # Open Tool specification file in editor
        # noinspection PyTypeChecker, PyCallByClass, PyArgumentList
        res = open_url(tool_specification_url)
        if not res:
            self.msg_error.emit(
                f"Unable to open specification file {file_path}. Make sure that <b>.json</b> "
                f"files are associated with a text editor. For example on Windows "
                f"10, go to Control Panel -> Default Programs to do this."
            )

    @Slot()
    def new_db_editor(self) -> None:
        editor = MultiSpineDBEditor(self.db_mngr, [])
        editor.show()

    @Slot()
    def _handle_zoom_minus_pressed(self):
        """Slot for handling case when '-' button in menu is pressed."""
        self.ui.graphicsView.zoom_out()

    @Slot()
    def _handle_zoom_plus_pressed(self):
        """Slot for handling case when '+' button in menu is pressed."""
        self.ui.graphicsView.zoom_in()

    @Slot()
    def _handle_zoom_reset_pressed(self):
        """Slot for handling case when 'reset zoom' button in menu is pressed."""
        self.ui.graphicsView.reset_zoom()

    def add_zoom_action(self):
        """Setups zoom widget action in view menu."""
        zoom_action = ToolBarWidgetAction("Zoom", parent=self.ui.menuView, compact=True)
        zoom_action.tool_bar.addAction("-", self._handle_zoom_minus_pressed).setToolTip("Zoom out")
        zoom_action.tool_bar.addAction("Reset", self._handle_zoom_reset_pressed).setToolTip("Reset zoom")
        zoom_action.tool_bar.addAction("+", self._handle_zoom_plus_pressed).setToolTip("Zoom in")
        self.ui.menuView.addSeparator()
        self.ui.menuView.addAction(zoom_action)

    def show_user_mode(self, project_dir: str | None = None) -> None:
        """Swaps this same window's content to the user-mode (QML) UI.

        Args:
            project_dir: project to show; defaults to the currently open classic project, if any
        """
        if self.execution_in_progress:
            self.msg_warning.emit("Wait for the execution to finish or stop it before switching to User Mode.")
            return
        # user mode reads the project from disk, so unsaved changes would not show there
        if self._project is not None and not self.undo_stack.isClean() and not self._confirm_project_close():
            return
        from .frontend.qt_ui.user_mode_widget import UserModeWidget  # imported lazily: pulls in QtQuick

        if project_dir is None:
            project_dir = self._project.project_dir if self._project is not None else ""
        self._user_mode_widget = UserModeWidget(project_dir, self)
        # deferred: devModeRequested fires from inside the QML widget's own event handling, so destroying
        # it synchronously here would be a use-after-free; let that call unwind first
        self._user_mode_widget.project_bridge.devModeRequested.connect(lambda: QTimer.singleShot(0, self._show_dev_mode))
        self.menuBar().setVisible(False)
        for toolbar in (self.items_toolbar, self.spec_toolbar, self.execute_toolbar, self.mode_toolbar):
            toolbar.setVisible(False)
        self._docks_hidden_for_user_mode = [dock for dock in self.findChildren(QDockWidget) if dock.isVisible()]
        for dock in self._docks_hidden_for_user_mode:
            dock.setVisible(False)
        self.setCentralWidget(self._user_mode_widget)

    def _show_dev_mode(self) -> None:
        """Swaps back to the classic UI in this same window, switching project if it changed in user mode."""
        new_project_dir = self._user_mode_widget.project_bridge.project_dir
        self.takeCentralWidget().deleteLater()
        self._user_mode_widget = None
        self.menuBar().setVisible(True)
        for toolbar in (self.items_toolbar, self.spec_toolbar, self.execute_toolbar, self.mode_toolbar):
            toolbar.setVisible(True)
        for dock in self._docks_hidden_for_user_mode:
            dock.setVisible(True)
        self._docks_hidden_for_user_mode = []
        # the central widget swap leaves the design view/event log split skewed, so reapply dock proportions
        vert_docks = (self.ui.dockWidget_design_view, self.ui.dockWidget_eventlog)
        height = sum(d.size().height() for d in vert_docks)
        self.resizeDocks(vert_docks, [0.6 * height, 0.4 * height], Qt.Orientation.Vertical)
        current_project_dir = self._project.project_dir if self._project is not None else ""
        if new_project_dir and new_project_dir != current_project_dir:
            QTimer.singleShot(0, lambda: self.open_project(new_project_dir, clear_event_log=False))
        else:
            # deferred: the Design View dock isn't laid out yet right after resizeDocks, so
            # reset_zoom() would compute against a stale (tiny) viewport size
            QTimer.singleShot(0, lambda: self.ui.graphicsView.reset_zoom())

    @Slot()
    def restore_dock_widgets(self):
        """Dock all floating and or hidden QDockWidgets back to the main window."""
        for dock in self.findChildren(QDockWidget):
            dock.setMinimumSize(0, 0)
            dock.setVisible(True)
            dock.setFloating(False)
        self.addDockWidget(Qt.DockWidgetArea.TopDockWidgetArea, self.ui.dockWidget_design_view)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.ui.dockWidget_eventlog)
        vert_docks = (self.ui.dockWidget_design_view, self.ui.dockWidget_eventlog)
        height = sum(d.size().height() for d in vert_docks)
        self.resizeDocks(vert_docks, [0.6 * height, 0.4 * height], Qt.Orientation.Vertical)
        self.splitDockWidget(self.ui.dockWidget_design_view, self.ui.dockWidget_item, Qt.Orientation.Horizontal)
        self.splitDockWidget(self.ui.dockWidget_eventlog, self.ui.dockWidget_console, Qt.Orientation.Horizontal)
        top_docks = (self.ui.dockWidget_design_view, self.ui.dockWidget_item)
        width = sum(d.size().width() for d in top_docks)
        self.resizeDocks(top_docks, [0.7 * width, 0.3 * width], Qt.Orientation.Horizontal)
        bottom_docks = (self.ui.dockWidget_eventlog, self.ui.dockWidget_console)
        bottom_width = sum(d.size().width() for d in bottom_docks)
        self.resizeDocks(bottom_docks, [0.5 * bottom_width, 0.5 * bottom_width], Qt.Orientation.Horizontal)

    def _add_execute_actions(self):
        """Adds execution handler actions to the main window."""
        self.addAction(self.ui.actionExecute_project)
        self.addAction(self.ui.actionExecute_selection)
        self.addAction(self.ui.actionStop_execution)

    def set_debug_qactions(self):
        """Sets shortcuts for QActions that may be needed in debugging."""
        self.show_properties_tabbar.setShortcut(QKeySequence(Qt.Modifier.CTRL.value | Qt.Key.Key_0.value))
        self.show_supported_img_formats.setShortcut(QKeySequence(Qt.Modifier.CTRL.value | Qt.Key.Key_8.value))
        self.addAction(self.show_properties_tabbar)
        self.addAction(self.show_supported_img_formats)

    def add_menu_actions(self):
        """Adds extra actions to Edit and View menu."""
        self.ui.menuToolbars.addAction(self.items_toolbar.toggleViewAction())
        self.ui.menuToolbars.addAction(self.spec_toolbar.toggleViewAction())
        self.ui.menuToolbars.addAction(self.execute_toolbar.toggleViewAction())
        self.ui.menuToolbars.addAction(self.mode_toolbar.toggleViewAction())
        self.ui.menuDock_Widgets.addAction(self.ui.dockWidget_design_view.toggleViewAction())
        self.ui.menuDock_Widgets.addAction(self.ui.dockWidget_eventlog.toggleViewAction())
        self.ui.menuDock_Widgets.addAction(self.ui.dockWidget_item.toggleViewAction())
        self.ui.menuDock_Widgets.addAction(self.ui.dockWidget_console.toggleViewAction())
        self.ui.menuDock_Widgets.addAction(self.ui.dockWidget_chains.toggleViewAction())
        undo_action = self.undo_stack.createUndoAction(self)
        redo_action = self.undo_stack.createRedoAction(self)
        undo_action.setShortcuts(QKeySequence.Undo)
        redo_action.setShortcuts(QKeySequence.Redo)
        undo_action.setIcon(QIcon(":/icons/menu_icons/undo.svg"))
        redo_action.setIcon(QIcon(":/icons/menu_icons/redo.svg"))
        before = self.ui.menuEdit.actions()[0]
        self.ui.menuEdit.insertAction(before, undo_action)
        self.ui.menuEdit.insertAction(before, redo_action)
        self.ui.menuEdit.insertSeparator(before)
        user_mode_action = QAction("Switch to user mode", self)
        user_mode_action.triggered.connect(lambda: self.show_user_mode())
        self.ui.menuView.addSeparator()
        self.ui.menuView.addAction(user_mode_action)

    @Slot()
    def toggle_properties_tabbar_visibility(self):
        """Shows or hides the tab bar in properties dock widget. For debugging purposes."""
        if self.ui.tabWidget_item_properties.tabBar().isVisible():
            self.ui.tabWidget_item_properties.tabBar().hide()
        else:
            self.ui.tabWidget_item_properties.tabBar().show()

    def update_datetime(self) -> bool:
        """Returns a boolean, which determines whether
        date and time is prepended to every Event Log message."""
        d = int(self._qsettings.value("appSettings/dateTime", defaultValue="2"))
        return d != 0

    @Slot(str)
    def add_message(self, msg):
        """Appends a regular message to the Event Log.

        Args:
            msg (str): String written to QTextBrowser
        """
        message = format_log_message("msg", msg, self.ui.textBrowser_eventlog, self.show_datetime)
        self.ui.textBrowser_eventlog.append(message)

    @Slot(str)
    def add_success_message(self, msg):
        """Appends a message with green text to the Event Log.

        Args:
            msg (str): String written to QTextBrowser
        """
        message = format_log_message("msg_success", msg, self.ui.textBrowser_eventlog, self.show_datetime)
        self.ui.textBrowser_eventlog.append(message)

    @Slot(str)
    def add_error_message(self, msg):
        """Appends a message with red color to the Event Log.

        Args:
            msg (str): String written to QTextBrowser
        """
        message = format_log_message("msg_error", msg, self.ui.textBrowser_eventlog, self.show_datetime)
        self.ui.textBrowser_eventlog.append(message)

    @Slot(str)
    def add_warning_message(self, msg):
        """Appends a message with yellow (golden) color to the Event Log.

        Args:
            msg (str): String written to QTextBrowser
        """
        message = format_log_message("msg_warning", msg, self.ui.textBrowser_eventlog, self.show_datetime)
        self.ui.textBrowser_eventlog.append(message)

    @Slot(str)
    def add_process_message(self, msg):
        """Writes message from stdout to the Event Log.

        Args:
            msg (str): String written to QTextBrowser
        """
        message = format_log_message("msg", msg, self.ui.textBrowser_eventlog)
        self.ui.textBrowser_eventlog.append(message)

    @Slot(str)
    def add_process_error_message(self, msg):
        """Writes message from stderr to the Event Log.

        Args:
            msg (str): String written to QTextBrowser
        """
        message = format_log_message("msg_error", msg, self.ui.textBrowser_eventlog)
        self.ui.textBrowser_eventlog.append(message)

    def override_console_and_execution_list(self):
        self._override_console()
        self._override_execution_list()

    def _override_console(self):
        """Sets the jupyter console of the active project item in Jupyter Console and updates title."""
        if self.active_project_item is not None:
            console = self._item_consoles.get(self.active_project_item)
        elif isinstance(self.active_link_item, LoggingJump):
            console = self._item_consoles.get(self.active_link_item)
        else:
            return
        self._do_override_console(console)

    def _do_override_console(self, console):
        if not isinstance(console, (PersistentConsoleWidget, JupyterConsoleWidget)):
            self._restore_original_console()
            return
        self._set_override_console(console)

    def _override_execution_list(self):
        """Displays executions of the active project item in Executions and updates title."""
        if self.active_project_item is None:
            return
        filter_consoles = self._filter_item_consoles.get(self.active_project_item)
        if filter_consoles is None:
            self.ui.listView_console_executions.hide()
            return
        self.ui.listView_console_executions.show()
        self.ui.listView_console_executions.model().reset_model(filter_consoles)
        current_key = self._current_execution_keys.get(self.active_project_item)
        current = self.ui.listView_console_executions.model().find_index(current_key)
        self.ui.listView_console_executions.setCurrentIndex(current)

    def _restore_original_console(self):
        """Sets the Console back to the original."""
        self.ui.listView_console_executions.hide()
        self._set_override_console(self.ui.label_no_console)

    def _set_override_console(self, console):
        splitter = self.ui.splitter_console
        if console == splitter.widget(1):
            return
        splitter.replaceWidget(1, console)
        console.show()
        try:
            new_title = console.name()
        except AttributeError:
            new_title = "Console"
        self.ui.dockWidget_console.setWindowTitle(new_title)

    @Slot()
    def _refresh_console_execution_list(self):
        """Refreshes console executions as the active project item starts new executions."""
        view = self.ui.listView_console_executions
        view.show()
        model = view.model()
        if model.rowCount() == 0:
            view.setCurrentIndex(QModelIndex())
        elif not view.currentIndex().isValid():
            index = view.model().index(0, 0)
            view.setCurrentIndex(index)
        else:
            current = view.currentIndex()
            self._select_console_execution(current, None)

    @Slot(QModelIndex, QModelIndex)
    def _select_console_execution(self, current, _previous):
        """Sets the console of the selected execution in Console."""
        if not current.data():
            return
        self._current_execution_keys[self.active_project_item] = current.data()
        console = current.model().get_console(current.data())
        self._do_override_console(console)

    def show_add_project_item_form(self, item_type, x=0, y=0, spec=""):
        """Show add project item widget."""
        if not self._project:
            self.msg.emit("Please open or create a project first")
            return
        factory = self.item_factories.get(item_type)
        if factory is None:
            self.msg_error.emit(f"{item_type} not found in factories")
            return
        self.add_project_item_form = factory.make_add_item_widget(self, x, y, spec)
        self.add_project_item_form.show()

    def supports_specification(self, item_type):
        """Returns True if given item type supports specifications.

        Args:
            item_type (str): Item's type

        Returns:
            bool: True if item supports specifications, False otherwise
        """
        return item_type in self._item_specification_factories

    @Slot()
    def show_specification_form(self, item_type, specification=None, item=None, **kwargs):
        """Shows specification widget.

        Args:
            item_type (str): Item's type
            specification (ProjectItemSpecification, optional): Specification
            item (ProjectItem, optional): Project item
            **kwargs: Parameters passed to the specification widget
        """
        if not self._project:
            self.msg.emit("Please open or create a project first")
            return
        if not self.supports_specification(item_type):
            return
        multi_tab_editor = next(self.get_all_multi_tab_spec_editors(item_type), None)
        if multi_tab_editor is None:
            multi_tab_editor = MultiTabSpecEditor(self, item_type)
            multi_tab_editor.add_new_tab(specification, item, **kwargs)
            multi_tab_editor.show()
            return
        existing = self._get_existing_spec_editor(item_type, specification, item)
        if existing is None:
            multi_tab_editor.add_new_tab(specification, item, **kwargs)
        else:
            multi_tab_editor, editor = existing
            multi_tab_editor.set_current_tab(editor)
        if multi_tab_editor.isMinimized():
            multi_tab_editor.showNormal()
        multi_tab_editor.activateWindow()

    @staticmethod
    def get_all_multi_tab_spec_editors(item_type):
        for window in qApp.topLevelWindows():  # pylint: disable=undefined-variable
            if isinstance(window, QWindow):
                widget = QWidget.find(window.winId())
                if isinstance(widget, MultiTabSpecEditor) and widget.item_type == item_type:
                    yield widget

    def _get_existing_spec_editor(self, item_type, specification, item):
        for multi_tab_editor in self.get_all_multi_tab_spec_editors(item_type):
            for k in range(multi_tab_editor.tab_widget.count()):
                editor = multi_tab_editor.tab_widget.widget(k)
                if editor.specification is not None and editor.specification == specification and editor.item == item:
                    return multi_tab_editor, editor
        return None

    @Slot()
    def show_settings(self) -> None:
        """Shows the Settings widget."""
        self.settings_form = SettingsWidget(self)
        self.settings_form.show()

    @Slot()
    def show_about(self) -> None:
        """Shows the About Spine Toolbox widget."""
        form = AboutWidget(self)
        form.show()

    @Slot()
    def show_user_guide(self) -> None:
        """Opens Spine Toolbox documentation index page in browser."""
        index_url = f"{ONLINE_DOCUMENTATION_URL}/index.html"
        # noinspection PyTypeChecker, PyCallByClass, PyArgumentList
        open_url(index_url)

    @Slot()
    def show_getting_started_guide(self) -> None:
        """Opens Spine Toolbox Getting Started HTML page in browser."""
        index_url = f"{ONLINE_DOCUMENTATION_URL}/getting_started.html"
        # noinspection PyTypeChecker, PyCallByClass, PyArgumentList
        open_url(index_url)

    @Slot()
    def show_db_api_reference(self) -> None:
        index_url = f"{SPINE_DB_API_DOCUMENTATION_URL}"
        open_url(index_url)

    @Slot()
    def retrieve_project(self):
        """Retrieves project from server."""
        msg = "Retrieve project by Job Id"
        # noinspection PyCallByClass, PyTypeChecker, PyArgumentList
        answer = QInputDialog.getText(
            self, msg, "Job Id?:", flags=Qt.WindowType.WindowTitleHint | Qt.WindowType.WindowCloseButtonHint
        )
        job_id = answer[0]
        if not job_id:  # Cancel button clicked
            return
        initial_path = os.path.abspath(os.path.join(str(pathlib.Path.home())))  # Home dir
        project_dir = QFileDialog.getExistingDirectory(self, "Select new project directory...)", initial_path)
        if not project_dir:
            return
        self.msg.emit(f"Retrieving project {job_id} from server and extracting to: {project_dir}")
        host, port, sec_model, sec_folder = self.engine_server_settings()
        if not host:
            self.msg_error.emit(
                "Spine Engine Server <b>host address</b> missing. "
                "Please enter host in <b>File->Settings->Engine</b>."
            )
            return
        if not port:
            self.msg_error.emit(
                "Spine Engine Server <b>port</b> missing. "
                "Please select port in <b>File->Settings->Engine</b>."
            )
            return
        self.msg.emit(f"Connecting to Spine Engine Server at <b>{host}:{port}</b>")
        try:
            engine_client = EngineClient(host, port, sec_model, sec_folder)
        except RemoteEngineInitFailed as e:
            self.msg_error.emit(f"Server is not responding. {e}. Check settings in <b>File->Settings->Engine</b>.")
            return
        project_file = engine_client.retrieve_project(job_id)
        # Save the received zip file
        zip_path = os.path.join(project_dir, "project_package.zip")
        try:
            with open(zip_path, "wb") as f:
                f.write(project_file)
        except Exception as e:
            self.msg_error.emit(f"Saving the downloaded file to '{zip_path}' failed. [{type(e).__name__}: {e}")
            engine_client.close()
            return
        # Extract the saved file
        self.msg.emit(f"Extracting project file project_package.zip to: {project_dir}")
        with ZipFile(zip_path, "r") as zip_obj:
            try:
                first_bad_file = zip_obj.testzip()  # debugging
                if not first_bad_file:
                    zip_obj.extractall(project_dir)
                else:
                    self.msg_error.emit(f"Zip-file {zip_path} test failed. First bad file: {first_bad_file}")
            except Exception as e:
                self.msg_error.emit(f"Problem in extracting downloaded project: {e}")
                engine_client.close()
                return
        engine_client.close()
        try:
            os.remove(zip_path)  # Remove downloaded project_package.zip
        except OSError:
            self.msg_error.emit(f"Removing file {zip_path} failed")

    def engine_server_settings(self):
        """Returns the user given Spine Engine Server settings in a tuple."""
        host = self._qsettings.value("engineSettings/remoteHost", defaultValue="")  # Host name
        port = self._qsettings.value("engineSettings/remotePort", defaultValue="49152")  # Host port
        sec_model = self._qsettings.value("engineSettings/remoteSecurityModel", defaultValue="")  # ZQM security model
        security = ClientSecurityModel.NONE if not sec_model else ClientSecurityModel.STONEHOUSE
        sec_folder = (
            ""
            if security == ClientSecurityModel.NONE
            else self._qsettings.value("engineSettings/remoteSecurityFolder", defaultValue="")
        )
        return host, port, sec_model, sec_folder

    def show_project_or_item_context_menu(self, pos, item):
        """Creates and shows the project item context menu.

        Args:
            pos (QPoint): Mouse position
            item (ProjectItem, optional): Project item or None
        """
        if not item:  # Clicked on a blank area in Design view
            menu = QMenu(self)
            menu.addAction(self.ui.actionPaste)
            menu.addAction(self.ui.actionPasteAndDuplicateFiles)
            menu.addSeparator()
            menu.addAction(self.ui.actionOpen_project_directory)
        else:  # Clicked on an item, show the context menu for that item
            menu = self.project_item_context_menu(item.actions())
            if len(self._selected_item_names) >= 2:
                menu.addSeparator()
                menu.addAction("Group selected items...", self._group_selected_items)
            else:
                key = self._project.stack_of(item.name)
                if key is not None:
                    menu.addSeparator()
                    menu.addAction(f"Run group '{self._project.stacks[key]['name']}'", lambda: self._run_group(key))
                    menu.addAction("Ungroup", lambda: self._ungroup(key))
            menu.addSeparator()
            hide_targets = {self._hide_target(name) for name in self._selected_item_names}
            hidden = all(self._project.is_item_hidden(target) for target in hide_targets)
            label = "Show in User Mode" if hidden else "Hide from User Mode"
            menu.addAction(label, lambda: self._toggle_hidden_selected_items(not hidden))
            if len(self._selected_item_names) <= 1:
                target = self._hide_target(item.name)
                label = "Edit instruction..." if self._project.item_instruction(target) else "Add instruction..."
                menu.addAction(label, lambda: self._edit_item_instruction(target))
                if self._project.get_item(item.name).item_type() == "Data Store":
                    is_result = self._project.is_result_data_store(item.name)
                    menu.addAction(
                        "Unmark as result database" if is_result else "Mark as result database",
                        lambda: self.undo_stack.push(SetResultDataStoreCommand(self._project, item.name, not is_result)),
                    )
        menu.setToolTipsVisible(True)
        menu.aboutToShow.connect(self.refresh_edit_action_states)
        menu.aboutToHide.connect(self.enable_edit_actions)
        menu.exec(pos)
        menu.deleteLater()

    def show_link_context_menu(self, pos, link):
        """Shows the Context menu for connection links.

        Args:
            pos (QPoint): Mouse position
            link (Link(QGraphicsPathItem)): The link in question
        """
        menu = QMenu(self)
        menu.addAction(self.ui.actionRemove)
        self.ui.actionRemove.setEnabled(True)
        menu.addAction(self.ui.actionTake_link)
        action = menu.exec(pos)
        if action is self.ui.actionTake_link:
            self.ui.graphicsView.take_link(link)
        self.refresh_edit_action_states()  # Disables actionRemove because take_link clears selections
        self.ui.actionRemove.setEnabled(True)
        menu.deleteLater()

    @Slot()
    def refresh_edit_action_states(self):
        """Sets the enabled/disabled state for copy, paste, duplicate,
        remove and rename actions in File-Edit menu, project tree view
        context menu, and in Design View context menus just before the
        menus are shown to user."""
        if not self.project():
            self.disable_edit_actions()
            return
        clipboard = QApplication.clipboard()
        byte_data = clipboard.mimeData().data("application/vnd.spinetoolbox.ProjectItem")
        can_paste = not byte_data.isNull()
        selected_items = self.ui.graphicsView.scene().selectedItems()
        can_copy = any(isinstance(x, ProjectItemIcon) for x in selected_items)
        has_items = self.project().n_items > 0
        selected_project_items = [x for x in selected_items if isinstance(x, ProjectItemIcon)]
        _methods = [getattr(self.project().get_item(x.name()), "copy_local_data") for x in selected_project_items]
        can_duplicate_files = any(m.__qualname__.partition(".")[0] != "ProjectItem" for m in _methods)
        # Renaming an item should always be allowed except when it's a Data Store that is open in an editor
        for item in (self.project().get_item(x.name()) for x in selected_project_items):
            if item.item_type() == "Data Store" and item.has_listeners():
                self.ui.actionRename_item.setEnabled(False)
                self.ui.actionRename_item.setToolTip(
                    f"<p>The editor for {item.name} needs to be closed before renaming.</p>"
                )
            else:
                self.ui.actionRename_item.setEnabled(True)
                self.ui.actionRename_item.setToolTip("Rename project item")
        self.ui.actionCopy.setEnabled(can_copy)
        self.ui.actionPaste.setEnabled(can_paste)
        self.ui.actionPasteAndDuplicateFiles.setEnabled(can_paste)
        self.ui.actionDuplicate.setEnabled(can_copy)
        self.ui.actionDuplicateAndDuplicateFiles.setEnabled(can_duplicate_files)
        self.ui.actionRemove.setEnabled(bool(selected_items))
        self.ui.actionRemove_all.setEnabled(has_items)

    def disable_edit_actions(self):
        """Disables edit actions."""
        self.ui.actionCopy.setEnabled(False)
        self.ui.actionPaste.setEnabled(False)
        self.ui.actionPasteAndDuplicateFiles.setEnabled(False)
        self.ui.actionDuplicate.setEnabled(False)
        self.ui.actionDuplicateAndDuplicateFiles.setEnabled(False)
        self.ui.actionRemove.setEnabled(False)
        self.ui.actionRemove_all.setEnabled(False)

    @Slot()
    def enable_edit_actions(self):
        """Enables project item edit actions after a QMenu has been shown.
        This is needed to enable keyboard shortcuts (e.g. Ctrl-C & del)
        again."""
        self.ui.actionCopy.setEnabled(True)
        self.ui.actionPaste.setEnabled(True)
        self.ui.actionPasteAndDuplicateFiles.setEnabled(True)
        self.ui.actionDuplicate.setEnabled(True)
        self.ui.actionDuplicateAndDuplicateFiles.setEnabled(True)
        self.ui.actionRemove.setEnabled(True)

    def _tasks_before_exit(self):
        """Returns a list of tasks to perform before exiting the application.

        Possible tasks are:

        - `"prompt exit"`: prompt user if quitting is really desired
        - `"prompt save"`: prompt user if project should be saved before quitting
        - `"save"`: save project before quitting

        Returns:
            list: Zero or more tasks in a list
        """
        save_at_exit = (
            self._qsettings.value("appSettings/saveAtExit", defaultValue="prompt")
            if self._project is not None and not self.undo_stack.isClean()
            else None
        )
        if save_at_exit == "prompt":
            return ["prompt save"]
        show_confirm_exit = int(self._qsettings.value("appSettings/showExitPrompt", defaultValue="2"))
        tasks = []
        if show_confirm_exit == 2:
            tasks.append("prompt exit")
        if save_at_exit == "automatic":
            tasks.append("save")
        return tasks

    def _perform_pre_exit_tasks(self):
        """Prompts user to confirm quitting and saves the project if necessary.

        Returns:
            bool: True if exit should proceed, False if the process was cancelled
        """
        tasks = self._tasks_before_exit()
        for task in tasks:
            if task == "prompt exit":
                if not self._confirm_exit():
                    return False
            elif task == "prompt save":
                if not self._confirm_project_close():
                    return False
            elif task == "save":
                self.save_project()
        return True

    def _confirm_exit(self):
        """Confirms exiting from user.

        Returns:
            bool: True if exit should proceed, False if user cancelled
        """
        msg = QMessageBox(parent=self)
        msg.setIcon(QMessageBox.Icon.Question)
        msg.setWindowTitle("Confirm exit")
        msg.setText("Are you sure you want to exit Spine Toolbox?")
        msg.setStandardButtons(QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel)
        msg.button(QMessageBox.StandardButton.Ok).setText("Exit")
        chkbox = QCheckBox()
        chkbox.setText("Do not ask me again")
        msg.setCheckBox(chkbox)
        answer = msg.exec()  # Show message box
        if answer == QMessageBox.StandardButton.Ok:
            # Update conf file according to checkbox status
            if not chkbox.isChecked():
                show_prompt = "2"  # 2 as in True
            else:
                show_prompt = "0"  # 0 as in False
            self._qsettings.setValue("appSettings/showExitPrompt", show_prompt)
            return True
        return False

    def _confirm_project_close(self):
        """Confirms exit from user and saves the project if requested.

        Returns:
            bool: True if exiting should proceed, False if user cancelled
        """
        msg = QMessageBox(parent=self)
        msg.setIcon(QMessageBox.Icon.Question)
        msg.setWindowTitle("Confirm project close")
        msg.setText("Current project has unsaved changes.")
        msg.setStandardButtons(
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel
        )
        answer = msg.exec()
        if answer == QMessageBox.StandardButton.Cancel:
            return False
        if answer == QMessageBox.StandardButton.Save:
            self.save_project()
        return True

    def closeEvent(self, event):
        """Method for handling application exit.

        Args:
             event (QCloseEvent): PySide6 event
        """
        exit_confirmed = self._perform_pre_exit_tasks()
        if not exit_confirmed:
            event.ignore()
            return
        if not self.undo_critical_commands():
            event.ignore()
            return
        # Save settings
        if self._project is None:
            self._qsettings.setValue("appSettings/previousProject", "")
        else:
            self._qsettings.setValue("appSettings/previousProject", self._project.project_dir)
            update_recent_projects(self._qsettings, self._project.name, self._project.project_dir)
        self._qsettings.setValue("appSettings/toolbarIconOrdering", self.items_toolbar.icon_ordering())
        self._qsettings.setValue("mainWindow/windowSize", self.size())
        self._qsettings.setValue("mainWindow/windowPosition", self.pos())
        if self._user_mode_widget is None:
            # don't persist user mode's dock/toolbar visibility, or the classic UI would start up hidden
            self._qsettings.setValue("mainWindow/windowState", self.saveState(version=1))
        self._qsettings.setValue("mainWindow/windowMaximized", self.windowState() == Qt.WindowState.WindowMaximized)
        # Save number of screens
        # noinspection PyArgumentList
        self._qsettings.setValue("mainWindow/n_screens", len(QGuiApplication.screens()))
        self._shutdown_engine_kernels()
        self._close_consoles()
        if self._project is not None:
            self._project.tear_down()
        for item_type in self.item_factories:
            for editor in self.get_all_multi_tab_spec_editors(item_type):
                editor.close()
        if self.shutdown_and_clear_settings:
            clear_qsettings(self._qsettings)
        event.accept()

    def _serialize_selected_items(self):
        """Serializes selected project items into a dictionary.

        The serialization protocol tries to imitate the format in which projects are saved.

        Returns:
             dict: a dict containing serialized version of selected project items
        """
        selected_project_items = self.ui.graphicsView.scene().selectedItems()
        items_dict = {}
        for item_icon in selected_project_items:
            if not isinstance(item_icon, ProjectItemIcon):
                continue
            name = item_icon.name()
            project_item = self.project().get_item(name)
            item_dict = dict(project_item.item_dict())
            item_dict["original_data_dir"] = project_item.data_dir
            item_dict["original_db_url"] = item_dict.get("url")
            items_dict[name] = item_dict
        return items_dict

    def _deserialized_item_position_shifts(self, item_dicts):
        """Calculates horizontal and vertical shifts for project items being deserialized.

        If the mouse cursor is on the Design view we try to place the items unders the cursor.
        Otherwise, the items will get a small shift, so they don't overlap a possible item below.
        In case the items don't fit the scene rect we clamp their coordinates within it.

        Args:
            item_dicts (dict): Dictionary of serialized items being deserialized

        Returns:
            tuple: a tuple of (horizontal shift, vertical shift) in scene's coordinates
        """
        mouse_position = self.ui.graphicsView.mapFromGlobal(QCursor.pos())
        if self.ui.graphicsView.rect().contains(mouse_position):
            mouse_over_design_view = self.ui.graphicsView.mapToScene(mouse_position)
        else:
            mouse_over_design_view = None
        if mouse_over_design_view is not None:
            first_item = next(iter(item_dicts.values()))
            x = first_item["x"]
            y = first_item["y"]
            shift_x = x - mouse_over_design_view.x()
            shift_y = y - mouse_over_design_view.y()
        else:
            shift_x = -15.0
            shift_y = -15.0
        return shift_x, shift_y

    @staticmethod
    def _set_deserialized_item_position(item_dict, shift_x, shift_y, scene_rect):
        """Moves item's position by shift_x and shift_y while keeping it within the limits of scene_rect."""
        new_x = np.clip(item_dict["x"] - shift_x, scene_rect.left(), scene_rect.right())
        new_y = np.clip(item_dict["y"] - shift_y, scene_rect.top(), scene_rect.bottom())
        item_dict["x"] = new_x
        item_dict["y"] = new_y

    def _deserialize_items(self, items_dict, duplicate_files=False):
        """Deserializes project items from a dictionary and adds them to the current project.

        Args:
            items_dict (dict): Serialized project items
        """
        if self._project is None:
            return
        scene = self.ui.graphicsView.scene()
        scene.clearSelection()
        shift_x, shift_y = self._deserialized_item_position_shifts(items_dict)
        scene_rect = scene.sceneRect()
        final_items_dict = {}
        for name, item_dict in items_dict.items():
            item_dict["duplicate_files"] = duplicate_files
            if name in self.project().all_item_names:
                new_name = unique_name(name, self.project().all_item_names)
                final_items_dict[new_name] = item_dict
            else:
                final_items_dict[name] = item_dict
            self._set_deserialized_item_position(item_dict, shift_x, shift_y, scene_rect)
        self.add_project_items(final_items_dict)

    @Slot()
    def project_item_to_clipboard(self):
        """Copies the selected project items to system's clipboard."""
        serialized_items = self._serialize_selected_items()
        if not serialized_items:
            return
        item_dump = json.dumps(serialized_items)
        clipboard = QApplication.clipboard()
        data = QMimeData()
        data.setData("application/vnd.spinetoolbox.ProjectItem", QByteArray(item_dump.encode("utf-8")))
        clipboard.setMimeData(data)

    @Slot()
    def project_item_from_clipboard(self, duplicate_files=False):
        """Adds project items in system's clipboard to the current project.

        Args:
            duplicate_files (bool): Duplicate files boolean
        """
        clipboard = QApplication.clipboard()
        mime_data = clipboard.mimeData()
        byte_data = mime_data.data("application/vnd.spinetoolbox.ProjectItem")
        if byte_data.isNull():
            return
        item_dump = str(byte_data.data(), "utf-8")
        item_dicts = json.loads(item_dump)
        self._deserialize_items(item_dicts, duplicate_files)

    @Slot()
    def duplicate_project_item(self, duplicate_files=False):
        """Duplicates the selected project items."""
        item_dicts = self._serialize_selected_items()
        if not item_dicts:
            return
        self._deserialize_items(item_dicts, duplicate_files)

    def _add_item_edit_actions(self):
        """Adds generic actions to Design View."""
        actions = [
            self.ui.actionCopy,
            self.ui.actionPaste,
            self.ui.actionPasteAndDuplicateFiles,
            self.ui.actionDuplicate,
            self.ui.actionDuplicateAndDuplicateFiles,
            self.ui.actionRemove,
        ]
        for action in actions:
            action.setShortcutContext(Qt.ShortcutContext.WidgetShortcut)
            self.ui.graphicsView.addAction(action)

    @Slot(str, str)
    def _show_message_box(self, title, message):
        """Shows an information message box."""
        QMessageBox.information(self, title, message)

    @Slot(str, str)
    def _show_error_box(self, title, message):
        """Shows an error message with the given title and message."""
        box = QErrorMessage(self)
        box.setWindowTitle(title)
        box.setWindowModality(Qt.WindowModality.ApplicationModal)
        box.showMessage(message)

    def _connect_project_signals(self):
        """Connects signals emitted by project."""
        self._project.project_execution_about_to_start.connect(self._set_execution_in_progress)
        self._project.project_execution_finished.connect(self._unset_execution_in_progress)
        self._project.item_added.connect(self.set_icon_and_properties_ui)
        self._project.item_added.connect(self.ui.graphicsView.add_icon)
        self._project.item_added.connect(self._apply_item_hidden_appearance)
        self._project.item_hidden_changed.connect(self._update_item_hidden_appearance)
        self._project.chains_changed.connect(self._chains_panel.refresh)
        self._project.item_about_to_be_removed.connect(self.ui.graphicsView.remove_icon)
        self._project.connection_established.connect(self.ui.graphicsView.do_add_link)
        self._project.connection_updated.connect(self.ui.graphicsView.do_update_link)
        self._project.connection_about_to_be_removed.connect(self.ui.graphicsView.do_remove_link)
        self._project.jump_added.connect(self.ui.graphicsView.do_add_jump)
        self._project.jump_about_to_be_removed.connect(self.ui.graphicsView.do_remove_jump)
        self._project.jump_updated.connect(self.ui.graphicsView.do_update_jump)
        self._project.specification_added.connect(self.repair_specification)
        self._project.specification_saved.connect(self._log_specification_saved)

    @Slot(bool)
    def _execute_project(self, _=False):
        """Executes all DAGs in project."""
        if self._project is None:
            self.msg.emit("Please create a new project or open an existing one first")
            return
        self._project.execute_project()

    @Slot(bool)
    def _execute_selection(self, _=False):
        """Executes selected items."""
        if self._project is None:
            self.msg.emit("Please create a new project or open an existing one first")
            return
        self._project.execute_selected(self._selected_item_names)

    def _rebuild_group_frames(self) -> None:
        """Redraws every stack's outline in Design View from the project's current stacks."""
        self.ui.graphicsView.scene().rebuild_group_frames(self._project.stacks)

    def _group_selected_items(self) -> None:
        """Prompts for a name and groups the currently selected items into a new stack."""
        already_grouped = [name for name in self._selected_item_names if self._project.stack_of(name) is not None]
        if already_grouped:
            QMessageBox.warning(
                self, "Cannot group", f"<b>{already_grouped[0]}</b> is already part of a group. Ungroup it first."
            )
            return
        name, ok = QInputDialog.getText(self, "Group items", "Group name:")
        if not ok or not name.strip():
            return
        name = name.strip()
        if self._project.validate_project_item_name(name) != ItemNameStatus.OK or any(
            stack["name"] == name for stack in self._project.stacks.values()
        ):
            QMessageBox.warning(self, "Cannot group", f"Name <b>{name}</b> is already in use.")
            return
        self.undo_stack.push(GroupProjectItemsCommand(self._project, name, sorted(self._selected_item_names)))
        self._rebuild_group_frames()

    def _run_group(self, key: str) -> None:
        """Executes a stack's member items, same as Execute Selected would for them."""
        self._project.execute_selected(self._project.stacks[key]["items"])

    def _ungroup(self, key: str) -> None:
        """Removes a stack, leaving its member items untouched."""
        self.undo_stack.push(UngroupProjectItemsCommand(self._project, key))
        self._rebuild_group_frames()

    def _toggle_hidden_selected_items(self, hidden: bool) -> None:
        """Hides or unhides every selected item (or its stack, see _hide_target()) from User Mode."""
        targets = {self._hide_target(name) for name in self._selected_item_names}
        verb = "hide" if hidden else "unhide"
        self.undo_stack.beginMacro(f"{verb} {len(targets)} item(s) from User Mode")
        for target in targets:
            self.undo_stack.push(HideProjectItemCommand(self._project, target, hidden))
        self.undo_stack.endMacro()

    def _edit_item_instruction(self, target: str) -> None:
        dialog = ItemInstructionDialog(self, target, self._project.item_instruction(target))
        dialog.accepted.connect(
            lambda: self.undo_stack.push(SetItemInstructionCommand(self._project, target, dialog.text))
        )
        dialog.show()

    def _hide_target(self, item_name: str) -> str:
        """Returns the name project.json's hidden_items is keyed by for item_name: its stack's display
        name if it belongs to one (stacks collapse to a single node in User Mode), otherwise itself."""
        key = self._project.stack_of(item_name)
        return self._project.stacks[key]["name"] if key is not None else item_name

    def _items_for_hide_target(self, target: str) -> list[str]:
        """Returns the project item name(s) target covers: a stack's member names if target is a
        stack's display name, otherwise just [target]."""
        for stack in self._project.stacks.values():
            if stack["name"] == target:
                return list(stack["items"])
        return [target]

    def _apply_item_hidden_appearance(self, item_name: str) -> None:
        self._update_item_hidden_appearance(
            self._hide_target(item_name), self._project.is_item_hidden(self._hide_target(item_name))
        )

    def _update_item_hidden_appearance(self, target: str, hidden: bool) -> None:
        """Greys out target's icon(s) in Design View when hidden from the QML User Mode UI."""
        for item_name in self._items_for_hide_target(target):
            item = self._project.get_item(item_name) if item_name in self._project.all_item_names else None
            if item is not None:
                item.get_icon().setOpacity(0.35 if hidden else 1.0)

    @Slot(bool)
    def _stop_execution(self, _=False):
        """Stops execution in progress."""
        if not self._project:
            self.msg.emit("Please create a new project or open an existing one first")
            return
        self._project.stop()

    @Slot()
    def _set_execution_in_progress(self):
        self.execution_in_progress = True
        self.ui.actionExecute_project.setEnabled(False)
        self.ui.actionExecute_selection.setEnabled(False)
        self.ui.actionStop_execution.setEnabled(True)
        self.ui.textBrowser_eventlog.verticalScrollBar().setValue(
            self.ui.textBrowser_eventlog.verticalScrollBar().maximum()
        )

    @Slot()
    def _unset_execution_in_progress(self):
        self.execution_in_progress = False
        self._update_execute_enabled()
        self._update_execute_selected_enabled()
        self.ui.actionStop_execution.setEnabled(False)

    @Slot(str)
    def set_icon_and_properties_ui(self, item_name):
        """Adds properties UI to given project item.

        Args:
            item_name (str): Item's name
        """
        project_item = self._project.get_item(item_name)
        icon = self.project_item_icon(project_item.item_type())
        project_item.set_icon(icon)
        properties_ui = self.project_item_properties_ui(project_item.item_type())
        project_item.set_properties_ui(properties_ui)

    def project_item_properties_ui(self, item_type):
        """Returns the properties tab widget's ui.

        Args:
            item_type (str): Project item's type

        Returns:
            QWidget: Item's properties tab widget
        """
        return self._item_properties_uis[item_type].ui

    def project_item_icon(self, item_type):
        return self.item_factories[item_type].make_icon(self)

    @Slot(bool)
    def _open_project_directory(self, _):
        """Opens project's root directory in system's file browser."""
        if self._project is None:
            self.msg.emit("Please open or create a project first")
            return
        open_url("file:///" + self._project.project_dir + "/")

    @Slot(bool)
    def _open_project_item_directory(self, _):
        """Opens active project item's directory in system's file browser."""
        self.active_project_item.open_directory()

    @Slot(bool)
    def _remove_selected_items(self, _):
        """Pushes commands to remove selected project items and links from project."""
        selected_items = self.ui.graphicsView.scene().selectedItems()
        if not selected_items:
            return
        project_item_names = set()
        has_connections = False
        for item in selected_items:
            if isinstance(item, ProjectItemIcon):
                project_item_names.add(item.name())
            elif isinstance(item, (JumpLink, Link)):
                has_connections = True
        if not project_item_names and not has_connections:
            return
        delete_data = int(self._qsettings.value("appSettings/deleteData", defaultValue="0")) != 0
        if project_item_names:
            msg = f"Remove item(s) <b>{', '.join(project_item_names)}</b> from project? "
            if not delete_data:
                msg += "Item data directory will still be available in the project directory after this operation."
            else:
                msg += "<br><br><b>Warning: Item data will be permanently lost after this operation.</b>"
            # noinspection PyCallByClass, PyTypeChecker
            message_box = QMessageBox(
                QMessageBox.Icon.Question,
                "Remove Item",
                msg,
                buttons=QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
                parent=self,
            )
            message_box.button(QMessageBox.StandardButton.Ok).setText("Remove Item")
            answer = message_box.exec()
            if answer != QMessageBox.StandardButton.Ok:
                return
        self.undo_stack.beginMacro("remove items and links")
        if project_item_names:
            self.undo_stack.push(
                RemoveProjectItemsCommand(self._project, self.item_factories, list(project_item_names), delete_data)
            )
        self.ui.graphicsView.remove_selected_links()
        self.undo_stack.endMacro()

    @Slot(bool)
    def _rename_project_item(self, _):
        """Renames active project item."""
        item = self.active_project_item
        answer = QInputDialog.getText(
            self, "Rename Item", "New name:", text=item.name,
            flags=Qt.WindowType.WindowTitleHint | Qt.WindowType.WindowCloseButtonHint
        )
        if not answer[1]:
            return
        new_name = answer[0]
        self.undo_stack.push(RenameProjectItemCommand(self._project, item.name, new_name))

    def project_item_context_menu(self, additional_actions):
        """Creates a context menu for project items.

        Args:
            additional_actions (list of QAction): Actions to be prepended to the menu

        Returns:
            QMenu: Project item context menu
        """
        menu = QMenu(self)
        menu.setToolTipsVisible(True)
        if additional_actions:
            for action in additional_actions:
                menu.addAction(action)
            menu.addSeparator()
        menu.addAction(self.ui.actionCopy)
        menu.addAction(self.ui.actionPaste)
        menu.addAction(self.ui.actionPasteAndDuplicateFiles)
        menu.addAction(self.ui.actionDuplicate)
        menu.addAction(self.ui.actionDuplicateAndDuplicateFiles)
        menu.addAction(self.ui.actionOpen_item_directory)
        menu.addSeparator()
        menu.addAction(self.ui.actionRemove)
        menu.addSeparator()
        menu.addAction(self.ui.actionRename_item)
        menu.aboutToShow.connect(self.refresh_edit_action_states)
        menu.aboutToHide.connect(self.enable_edit_actions)
        return menu

    @Slot()
    def start_detached_python_basic_console(self) -> None:
        """Starts basic console with the default Python interpreter."""
        python = resolve_python_interpreter(self.qsettings())
        _set_resource_limits(self.qsettings(), threading.Lock())
        self.start_detached_basic_console("python", python)

    @Slot()
    def start_detached_julia_basic_console(self) -> None:
        """Starts basic console with the default Julia executable."""
        julia = resolve_julia_executable(self.qsettings())
        project = resolve_julia_project(self.qsettings())
        if not julia:
            self.msg_warning.emit("No Julia installation found. Add path to a Julia executable in Spine "
                                  "Toolbox Settings [<b>File->Settings->Tools</b>]")
            return
        _set_resource_limits(self.qsettings(), threading.Lock())
        self.start_detached_basic_console("julia", julia, project)

    def start_detached_basic_console(self, language, executable, julia_project=None):
        """Launches a new detached basic console with the given executable
        or activates an existing Console if the kernel is already running.

        Args:
            language (str): Console kernel language
            executable (str): Abs. path to kernel file
            julia_project (str): Path to Julia environment
        """
        for pcw in self._persistent_consoles.values():
            if pcw.detached_console_id is not None:
                if os.path.samefile(pcw.detached_console_id, executable) and None in pcw.owners:
                    # Console running the requested kernel already exists, show and activate it
                    if pcw.parent().isMinimized():
                        pcw.parent().showNormal()
                    pcw.parent().activateWindow()
                    return
        icon = basic_console_icon(language)
        console_window = ConsoleWindow(icon, language)
        c = PersistentConsoleWidget(self, None, language, None, console_window)
        key = c.request_start_kernel(executable, julia_project)
        if not key:
            self.msg_error.emit(f"Starting Basic Console for {executable} failed")
            return
        c.insert_banner(language)
        self._persistent_consoles[key] = c
        console_window.console_closed.connect(self._cleanup_basic_console)
        c.show()

    @Slot(str, QIcon, bool)
    def start_detached_jupyter_console(self, kernel_name, icon, conda):
        """Launches a new detached Console with the given kernel
        name or activates an existing Console if the kernel is
        already running.

        Args:
            kernel_name (str): Requested kernel name
            icon (QIcon): Icon representing the kernel language
            conda (bool): Is this a Conda kernel?
        """
        for cw in self._jupyter_consoles.values():
            if cw.kernel_name == kernel_name and None in cw.owners:
                # Console running the requested kernel already exists, show and activate it
                if cw.isMinimized():
                    cw.showNormal()
                cw.activateWindow()
                return
        self.msg.emit(f"Starting kernel {kernel_name} in a detached Jupyter Console")
        c = JupyterConsoleWidget(self, kernel_name, owner=None)
        connection_file = c.request_start_kernel(conda)
        if not connection_file:
            return
        c.set_connection_file(connection_file)
        c.setWindowIcon(icon)
        c.setWindowTitle(f"{kernel_name} on Jupyter Console [Detached]")
        c.connect_to_kernel()
        self._jupyter_consoles[connection_file] = c
        c.console_closed.connect(self._cleanup_jupyter_console)
        c.show()

    @Slot(object, str, str, str, dict)
    def _setup_jupyter_console(self, item, filter_id, kernel_name, connection_file, connection_file_dict):
        """Sets up jupyter console, eventually for a filter execution.

        Args:
            item (ProjectItem): Item
            filter_id (str): Filter identifier
            kernel_name (str): Jupyter kernel name
            connection_file (str): Path to connection file
            connection_file_dict (dict): Contents of connection file when kernel manager runs on Spine Engine Server
        """
        connection_file = solve_connection_file(connection_file, connection_file_dict)
        if not filter_id:
            self._item_consoles[item] = self._make_jupyter_console(item, kernel_name, connection_file)
        else:
            d = self._filter_item_consoles.setdefault(item, {})
            d[filter_id] = self._make_jupyter_console(item, kernel_name, connection_file)
        self.override_console_and_execution_list()

    @Slot(object, str)
    def _handle_kernel_shutdown(self, item, filter_id):
        """Closes the kernel client when kernel manager has been shutdown due to an
        enabled 'Kill consoles at the end of execution' option.

        Args:
            item (ProjectItem): Item
            filter_id (str): Filter identifier
        """
        console = self._get_console(item, filter_id)
        console.insert_text_to_console(
            "\n\nConsole killed (can be restarted from the right-click menu or by executing the item again)"
        )
        console.shutdown_kernel_client()

    @Slot(object, str, tuple, str)
    def _setup_persistent_console(self, item, filter_id, key, language):
        """Sets up persistent console, eventually for a filter execution.

        Args:
            item (ProjectItem): Item
            filter_id (str): Filter identifier
            key (tuple): Key
            language (str): Language (e.g. 'python' or 'julia')
        """
        if not filter_id:
            self._item_consoles[item] = self._make_persistent_console(item, key, language)
        else:
            d = self._filter_item_consoles.setdefault(item, {})
            d[filter_id] = self._make_persistent_console(item, key, language)
        self.override_console_and_execution_list()

    def persistent_killed(self, item, filter_id):
        self._get_console(item, filter_id).set_killed(True)

    def add_persistent_stdin(self, item, filter_id, data):
        self._get_console(item, filter_id).add_stdin(data)

    def add_persistent_stdout(self, item, filter_id, data):
        self._get_console(item, filter_id).add_stdout(data)

    def add_persistent_stderr(self, item, filter_id, data):
        self._get_console(item, filter_id).add_stderr(data)

    def _get_console(self, item, filter_id):
        if not filter_id:
            return self._item_consoles[item]
        return self._filter_item_consoles[item][filter_id]

    def _make_jupyter_console(self, item, kernel_name, connection_file):
        """Creates a new JupyterConsoleWidget for given connection file if none exists yet, and returns it.

        Args:
            item (ProjectItem): Item that owns the console
            kernel_name (str): Name of the kernel
            connection_file (str): Path of kernel connection file

        Returns:
            JupyterConsoleWidget
        """
        console = self._jupyter_consoles.get(connection_file)
        if console is not None:
            console.owners.add(item)
            return console
        console = self._jupyter_consoles[connection_file] = JupyterConsoleWidget(self, kernel_name, owner=item)
        console.set_connection_file(connection_file)
        console.connect_to_kernel()
        return console

    def _make_persistent_console(self, item, key, language):
        """Creates a new PersistentConsoleWidget for given process key.

        Args:
            item (ProjectItem): Item that owns the console
            key (tuple): persistent process key in spine engine
            language (str): for syntax highlighting and prompting, etc.

        Returns:
            PersistentConsoleWidget
        """
        console = self._persistent_consoles.get(key)
        if console is not None:
            console.owners.add(item)
            return console
        console = self._persistent_consoles[key] = PersistentConsoleWidget(self, key, language, owner=item)
        return console

    @Slot(str)
    def _cleanup_jupyter_console(self, conn_file):
        """Removes reference to a Jupyter Console and closes the kernel manager on Engine."""
        c = self._jupyter_consoles.pop(conn_file, None)
        if not c:
            return
        exec_remotely = self.qsettings().value("engineSettings/remoteExecutionEnabled", "false") == "true"
        engine_mngr = make_engine_manager(exec_remotely)
        engine_mngr.shutdown_kernel(conn_file)

    @Slot(str)
    def _cleanup_basic_console(self, key):
        """Removes reference to the Basic Console and closes the kernel manager on Engine."""
        c = self._persistent_consoles.pop(key, None)
        if not c:
            return
        c.shutdown_executor()
        exec_remotely = self.qsettings().value("engineSettings/remoteExecutionEnabled", "false") == "true"
        engine_mngr = make_engine_manager(exec_remotely)
        engine_mngr.kill_persistent(key)

    def _shutdown_engine_kernels(self):
        """Shuts down all persistent and Jupyter kernels managed by Spine Engine."""
        exec_remotely = self.qsettings().value("engineSettings/remoteExecutionEnabled", "false") == "true"
        engine_mngr = make_engine_manager(exec_remotely)
        for key in self._persistent_consoles:
            engine_mngr.kill_persistent(key)
        for connection_file in self._jupyter_consoles:
            engine_mngr.shutdown_kernel(connection_file)

    def _close_consoles(self):
        """Closes all Persistent and Jupyter Console widgets."""
        while self._persistent_consoles:
            self._persistent_consoles.popitem()[1].close()
        while self._jupyter_consoles:
            self._jupyter_consoles.popitem()[1].close()
        while self._item_consoles:
            self._item_consoles.popitem()[1].close()
        while self._filter_item_consoles:
            fic = self._filter_item_consoles.popitem()
            # fic is a tuple (ProjectItem, {f_id_0: console_0, f_id_1:console_1, ... , f_id_n:console_n})
            for console in fic[1].values():
                console.close()

    def restore_and_activate(self):
        """Brings the app main window into focus."""
        if self.isMinimized():
            self.showNormal()
        self.activateWindow()

    @staticmethod
    def _make_log_entry_title(title):
        return f'<b>{title}</b>'

    def make_execution_timestamp(self, timestamp):
        """Appends a timestamp to Event Log.

        Args:
            timestamp (str): Time stamp
        """
        self.ui.textBrowser_eventlog.make_log_entry_point(timestamp)

    def add_log_message(self, item_name: str, filter_id: str, msg_type: MessageType, message: str) -> None:
        """Adds a message to an item's execution log.

        Args:
            item_name: item name
            filter_id: filter identifier
            msg_type: Type of the message.
            message: Message to log.
        """
        message = format_log_message(msg_type, message, self.ui.textBrowser_eventlog)
        self.ui.textBrowser_eventlog.add_log_message(item_name, filter_id, message)
