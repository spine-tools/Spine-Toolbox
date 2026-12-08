from collections.abc import Iterator
import copy
import json
from pathlib import Path
from types import SimpleNamespace
from PySide6.QtCore import Q_ARG, QMetaObject, QObject, Qt, Signal
from PySide6.QtGui import QUndoStack
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QGraphicsItem,
    QGraphicsScene,
    QGraphicsView,
    QInputDialog,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
)
import pytest
from spinetoolbox.config import PROJECT_CONFIG_DIR_NAME, PROJECT_FILENAME
from spinetoolbox.frontend.qt_ui.project_bridge import ProjectBridge
from spinetoolbox.frontend.qt_ui.user_mode_widget import UserModeWidget
from spinetoolbox.project import SpineToolboxProject
from spinetoolbox.project_settings import ProjectSettings
from spinetoolbox.ui.mainwindow import Ui_MainWindow
from spinetoolbox.widgets.workflow_chains_panel import WorkflowChainsPanel


class Project(QObject):
    chains_changed = Signal()

    def __init__(self, scene: QGraphicsScene) -> None:
        super().__init__()
        self.chains = {
            "first": {"name": "First", "entries": [{"stack": "group"}, {"item": "C"}]},
            "second": {"name": "Second", "entries": [{"item": "C"}]},
        }
        self.default_chain = "first"
        self.stacks = {"group": {"name": "Group", "items": ["A", "B"]}}
        self.connections = [
            SimpleNamespace(source="A", destination="B"),
            SimpleNamespace(source="B", destination="C"),
        ]
        self.icons = {}
        for name in ("A", "B", "C"):
            icon = scene.addRect(0, 0, 10, 10)
            icon.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
            self.icons[name] = icon

    @property
    def all_item_names(self) -> list[str]:
        return list(self.icons)

    def get_item(self, name: str) -> SimpleNamespace:
        return SimpleNamespace(get_icon=lambda: self.icons[name])

    def set_chains(self, chains: dict, default_chain: str | None) -> None:
        self.chains = copy.deepcopy(chains)
        self.default_chain = default_chain
        self.chains_changed.emit()


@pytest.fixture(scope="module")
def application() -> QApplication:
    return QApplication.instance() or QApplication([])


@pytest.fixture
def toolbox(application: QApplication) -> Iterator[QObject]:
    window = QObject()
    scene = QGraphicsScene(window)
    project = Project(scene)
    window.undo_stack = QUndoStack(window)
    window.project = lambda: project
    window.ui = SimpleNamespace(
        listWidget_chains=QListWidget(),
        listWidget_chain_items=QListWidget(),
        plainTextEdit_chain_description=QPlainTextEdit(),
        graphicsView=QGraphicsView(scene),
        **{
            f"pushButton_chain_{name}": QPushButton()
            for name in ("new", "rename", "default", "delete", "add_items", "remove_items")
        },
    )
    window.ui.listWidget_chain_items.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
    window.ui.plainTextEdit_chain_description.setUndoRedoEnabled(False)
    window.panel = WorkflowChainsPanel(window)
    project.chains_changed.connect(window.panel.refresh)
    yield window
    window.undo_stack.clear()


def _listed_items(toolbox: QObject) -> list[str]:
    widget = toolbox.ui.listWidget_chain_items
    return [widget.item(i).text() for i in range(widget.count())]


def _selected_icons(toolbox: QObject) -> set[str]:
    return {name for name, icon in toolbox.project().icons.items() if icon.isSelected()}


def test_new_chain_saves_optional_description_and_supports_undo(
    toolbox: QObject, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(toolbox.panel, "_selected_entries", lambda: [{"item": "A"}])
    monkeypatch.setattr(toolbox.panel, "_ask_name", lambda title: "New")
    monkeypatch.setattr(QInputDialog, "getMultiLineText", lambda *args: ("First line\nSecond line", True))
    toolbox.ui.pushButton_chain_new.click()
    assert toolbox.project().chains["chain_3"]["description"] == "First line\nSecond line"
    toolbox.undo_stack.undo()
    assert "chain_3" not in toolbox.project().chains
    toolbox.undo_stack.redo()
    assert toolbox.project().chains["chain_3"]["description"] == "First line\nSecond line"


def test_cancelling_new_chain_description_does_not_create_chain(
    toolbox: QObject, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(toolbox.panel, "_selected_entries", lambda: [{"item": "A"}])
    monkeypatch.setattr(toolbox.panel, "_ask_name", lambda title: "New")
    monkeypatch.setattr(QInputDialog, "getMultiLineText", lambda *args: ("Ignored", False))
    toolbox.ui.pushButton_chain_new.click()
    assert "chain_3" not in toolbox.project().chains


def test_edit_description_for_legacy_chain_and_undo(toolbox: QObject) -> None:
    toolbox.ui.listWidget_chains.setCurrentRow(0)
    description = toolbox.ui.plainTextEdit_chain_description
    QTest.keyClicks(description, "Details")
    assert toolbox.project().chains["first"]["description"] == "Details"
    assert description.toPlainText() == "Details"
    assert description.textCursor().position() == len("Details")
    assert toolbox.undo_stack.count() == 1
    QTest.keyClick(description, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert "description" not in toolbox.project().chains["first"]
    assert description.toPlainText() == ""
    QTest.keyClick(description, Qt.Key.Key_Y, Qt.KeyboardModifier.ControlModifier)
    assert toolbox.project().chains["first"]["description"] == "Details"
    assert description.toPlainText() == "Details"


def test_selected_chain_description_updates_and_clears(toolbox: QObject) -> None:
    toolbox.project().chains["first"]["description"] = "First\n<details>"
    toolbox.project().chains["second"]["description"] = "Second"
    chains = toolbox.ui.listWidget_chains
    description = toolbox.ui.plainTextEdit_chain_description
    assert description.toPlainText() == ""
    assert not description.isEnabled()
    chains.setCurrentRow(0)
    assert description.isEnabled()
    assert description.toPlainText() == "First\n<details>"
    chains.setCurrentRow(1)
    assert description.toPlainText() == "Second"
    chains.clearSelection()
    assert description.toPlainText() == ""
    assert not description.isEnabled()


def test_edits_to_different_chains_are_separately_undoable(toolbox: QObject) -> None:
    chains = toolbox.ui.listWidget_chains
    description = toolbox.ui.plainTextEdit_chain_description
    chains.setCurrentRow(0)
    QTest.keyClicks(description, "First")
    chains.setCurrentRow(1)
    QTest.keyClicks(description, "Second")
    assert toolbox.undo_stack.count() == 2
    toolbox.undo_stack.undo()
    assert "description" not in toolbox.project().chains["second"]
    assert toolbox.project().chains["first"]["description"] == "First"


def test_description_edit_respects_saved_undo_boundary(toolbox: QObject) -> None:
    toolbox.ui.listWidget_chains.setCurrentRow(0)
    description = toolbox.ui.plainTextEdit_chain_description
    QTest.keyClicks(description, "Saved")
    toolbox.undo_stack.setClean()
    QTest.keyClicks(description, " later")
    toolbox.undo_stack.undo()
    assert toolbox.undo_stack.isClean()
    assert description.toPlainText() == "Saved"


def test_reverting_description_to_original_leaves_project_clean(toolbox: QObject) -> None:
    toolbox.ui.listWidget_chains.setCurrentRow(0)
    description = toolbox.ui.plainTextEdit_chain_description
    QTest.keyClicks(description, "x")
    QTest.keyClick(description, Qt.Key.Key_Backspace)
    assert toolbox.undo_stack.isClean()
    assert description.toPlainText() == ""


def test_chain_description_is_saved_for_user_mode(toolbox: QObject, tmp_path: Path, app_settings, logger) -> None:
    project = SpineToolboxProject(toolbox, str(tmp_path), [], app_settings, ProjectSettings(), logger)
    project.set_chains({"first": {"name": "First", "description": "Saved description", "entries": []}}, "first")
    project.save()
    toolbox.project = lambda: project
    project.chains_changed.connect(toolbox.panel.refresh)
    toolbox.panel.refresh()
    toolbox.ui.listWidget_chains.setCurrentRow(0)
    toolbox.ui.plainTextEdit_chain_description.setPlainText("Edited description")
    assert not toolbox.undo_stack.isClean()
    assert json.loads(ProjectBridge(tmp_path).get_chains())["chains"][0]["description"] == "Saved description"
    project.save()
    chains = json.loads(ProjectBridge(tmp_path).get_chains())
    assert chains["chains"][0]["description"] == "Edited description"


def test_selecting_a_chain_displays_and_selects_its_items(toolbox: QObject) -> None:
    chains = toolbox.ui.listWidget_chains
    chains.setCurrentRow(0)
    assert _listed_items(toolbox) == ["A", "B", "C"]
    assert _selected_icons(toolbox) == {"A", "B", "C"}

    chains.setCurrentRow(1)
    assert _listed_items(toolbox) == ["C"]
    assert _selected_icons(toolbox) == {"C"}

    toolbox.project().icons["A"].setSelected(True)
    chains.itemClicked.emit(chains.currentItem())
    assert _selected_icons(toolbox) == {"C"}


def test_removing_group_member_preserves_other_members_and_supports_undo(toolbox: QObject) -> None:
    toolbox.ui.listWidget_chains.setCurrentRow(0)
    toolbox.ui.listWidget_chain_items.item(0).setSelected(True)
    assert toolbox.ui.pushButton_chain_remove_items.isEnabled()
    toolbox.ui.pushButton_chain_remove_items.click()

    assert toolbox.project().chains["first"]["entries"] == [{"item": "B"}, {"item": "C"}]
    assert toolbox.project().stacks["group"]["items"] == ["A", "B"]
    assert _listed_items(toolbox) == ["B", "C"]
    assert _selected_icons(toolbox) == {"B", "C"}

    toolbox.undo_stack.undo()
    assert toolbox.project().chains["first"]["entries"] == [{"stack": "group"}, {"item": "C"}]
    assert _listed_items(toolbox) == ["A", "B", "C"]
    assert _selected_icons(toolbox) == {"A", "B", "C"}
    toolbox.undo_stack.redo()
    assert _listed_items(toolbox) == ["B", "C"]


def test_removing_all_occurrences_of_an_item_from_overlapping_entries(toolbox: QObject) -> None:
    project = toolbox.project()
    project.chains["first"]["entries"].append({"item": "A"})
    toolbox.panel.refresh()
    toolbox.ui.listWidget_chains.setCurrentRow(0)
    assert _listed_items(toolbox) == ["A", "B", "C"]
    toolbox.ui.listWidget_chain_items.item(0).setSelected(True)
    toolbox.ui.pushButton_chain_remove_items.click()
    assert project.chains["first"]["entries"] == [{"item": "B"}, {"item": "C"}]


def test_adding_connected_items_appends_them_and_supports_undo(
    toolbox: QObject, monkeypatch: pytest.MonkeyPatch
) -> None:
    toolbox.ui.listWidget_chains.setCurrentRow(1)
    assert _listed_items(toolbox) == ["C"]
    assert toolbox.ui.pushButton_chain_add_items.isEnabled()
    # the Design View selection includes the in-chain item C, which must be ignored;
    # A connects to the chain through B, which connects to the existing item C
    monkeypatch.setattr(toolbox.panel, "_design_view_item_names", lambda: {"A", "B", "C"})
    toolbox.ui.pushButton_chain_add_items.click()

    assert toolbox.project().chains["second"]["entries"] == [{"item": "C"}, {"item": "A"}, {"item": "B"}]
    assert _listed_items(toolbox) == ["C", "A", "B"]
    assert _selected_icons(toolbox) == {"A", "B", "C"}
    toolbox.undo_stack.undo()
    assert _listed_items(toolbox) == ["C"]


def test_adding_an_unconnected_item_shows_an_error_and_changes_nothing(
    toolbox: QObject, monkeypatch: pytest.MonkeyPatch
) -> None:
    toolbox.ui.listWidget_chains.setCurrentRow(1)
    # A only connects to B, which is neither in the chain nor being added
    monkeypatch.setattr(toolbox.panel, "_design_view_item_names", lambda: {"A"})
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args[2]))
    toolbox.ui.pushButton_chain_add_items.click()

    assert warnings == ["<b>A</b> would not be connected to any other item in the chain."]
    assert toolbox.project().chains["second"]["entries"] == [{"item": "C"}]
    assert _listed_items(toolbox) == ["C"]


def test_adding_items_to_an_empty_chain_requires_them_to_be_connected_to_each_other(
    toolbox: QObject, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = toolbox.project()
    project.chains["second"]["entries"] = []
    toolbox.panel.refresh()
    toolbox.ui.listWidget_chains.setCurrentRow(1)
    monkeypatch.setattr(toolbox.panel, "_design_view_item_names", lambda: {"A", "C"})
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args[2]))
    toolbox.ui.pushButton_chain_add_items.click()
    assert warnings == ["<b>C</b> would not be connected to any other item in the chain."]
    assert project.chains["second"]["entries"] == []

    monkeypatch.setattr(toolbox.panel, "_design_view_item_names", lambda: {"A", "B"})
    toolbox.ui.pushButton_chain_add_items.click()
    assert project.chains["second"]["entries"] == [{"item": "A"}, {"item": "B"}]


def test_add_items_button_is_disabled_when_the_chain_has_every_project_item(toolbox: QObject) -> None:
    toolbox.ui.listWidget_chains.setCurrentRow(0)
    assert _listed_items(toolbox) == ["A", "B", "C"]
    assert not toolbox.ui.pushButton_chain_add_items.isEnabled()


def test_removing_multiple_items_can_leave_an_empty_chain(toolbox: QObject) -> None:
    toolbox.ui.listWidget_chains.setCurrentRow(0)
    items = toolbox.ui.listWidget_chain_items
    for row in range(items.count()):
        items.item(row).setSelected(True)
    toolbox.ui.pushButton_chain_remove_items.click()

    assert toolbox.project().chains["first"]["entries"] == []
    assert _listed_items(toolbox) == []
    assert _selected_icons(toolbox) == set()
    assert not toolbox.ui.pushButton_chain_remove_items.isEnabled()
    toolbox.undo_stack.undo()
    assert _listed_items(toolbox) == ["A", "B", "C"]


def test_designer_chain_panel_selects_and_removes_items(application: QApplication) -> None:
    window = QMainWindow()
    ui = Ui_MainWindow()
    ui.setupUi(window)
    window.ui = ui
    window.undo_stack = QUndoStack(window)
    scene = QGraphicsScene(window)
    QGraphicsView.setScene(ui.graphicsView, scene)
    project = Project(scene)
    project.chains["first"]["description"] = "Chain details"
    window.project = lambda: project
    panel = WorkflowChainsPanel(window)
    project.chains_changed.connect(panel.refresh)
    assert ui.listWidget_chain_items.selectionMode() == QAbstractItemView.SelectionMode.ExtendedSelection
    ui.listWidget_chains.setCurrentRow(0)
    assert not ui.plainTextEdit_chain_description.isReadOnly()
    assert not ui.plainTextEdit_chain_description.isUndoRedoEnabled()
    assert ui.plainTextEdit_chain_description.toPlainText() == "Chain details"
    assert _listed_items(window) == ["A", "B", "C"]
    ui.listWidget_chain_items.item(0).setSelected(True)
    ui.pushButton_chain_remove_items.click()
    assert _listed_items(window) == ["B", "C"]
    assert _selected_icons(window) == {"B", "C"}
    window.undo_stack.clear()
    window.close()


def test_user_mode_banner_tracks_selected_chain_descriptions(application: QApplication, tmp_path: Path) -> None:
    long_description = "Description line\n" * 50
    config = tmp_path / PROJECT_CONFIG_DIR_NAME / PROJECT_FILENAME
    config.parent.mkdir()
    config.write_text(
        json.dumps(
            {
                "project": {
                    "chains": {
                        "default": "first",
                        "items": {
                            "first": {"name": "First", "description": "First description", "entries": []},
                            "second": {"name": "Second", "description": "Second description", "entries": []},
                            "long": {"name": "Long", "description": long_description, "entries": []},
                            "legacy": {"name": "Legacy", "entries": []},
                        },
                    }
                },
                "items": {},
            }
        ),
        encoding="utf-8",
    )
    widget = UserModeWidget(str(tmp_path))
    widget.resize(1000, 700)
    widget.show()
    application.processEvents()
    root = widget.rootObject()
    assert root is not None, widget.errors()
    banner = root.findChild(QObject, "chainBanner")
    canvas = root.findChild(QObject, "workflowCanvas")

    def descriptions() -> list[str]:
        def children(item: QQuickItem) -> list[QQuickItem]:
            return [item] + [descendant for child in item.childItems() for descendant in children(child)]

        return [item.property("text") for item in children(banner) if item.objectName() == "chainDescriptionText"]

    assert banner.property("visible")
    assert descriptions() == ["First description"]
    assert canvas.property("y") >= banner.property("y") + banner.property("height") + 24
    QMetaObject.invokeMethod(root, "toggleChain", Q_ARG("QVariant", "second"))
    application.processEvents()
    assert descriptions() == ["First description", "Second description"]
    QMetaObject.invokeMethod(root, "selectChain", Q_ARG("QVariant", "legacy"))
    application.processEvents()
    assert not banner.property("visible")
    QMetaObject.invokeMethod(root, "selectChain", Q_ARG("QVariant", "long"))
    QTest.qWait(50)
    scroll = root.findChild(QObject, "chainDescriptionScroll")
    assert descriptions() == [long_description]
    assert banner.property("height") <= 160
    assert scroll.property("contentHeight") > scroll.property("height")
    widget.close()
