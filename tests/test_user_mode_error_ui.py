from collections.abc import Iterator
import json
from pathlib import Path
from PySide6.QtCore import QMetaObject, QObject, QPointF, Qt
from PySide6.QtTest import QTest
import pytest
from spinetoolbox.config import LATEST_PROJECT_VERSION, PROJECT_CONFIG_DIR_NAME, PROJECT_FILENAME
from spinetoolbox.frontend.qt_ui.user_mode_widget import UserModeWidget


@pytest.fixture
def user_mode(tmp_path: Path, application) -> Iterator[UserModeWidget]:
    config = tmp_path / PROJECT_CONFIG_DIR_NAME / PROJECT_FILENAME
    config.parent.mkdir()
    config.write_text(
        json.dumps(
            {
                "project": {"version": LATEST_PROJECT_VERSION, "settings": {}},
                "items": {
                    "Store": {
                        "type": "Data Store",
                        "x": 0,
                        "y": 0,
                        "url": {
                            "dialect": "sqlite",
                            "database": {"type": "path", "relative": True, "path": "data.sqlite"},
                        },
                    },
                    "Connection": {"type": "Data Connection", "x": 200, "y": 0, "file_references": []},
                    "Tool": {"type": "Tool", "x": 400, "y": 0},
                },
            }
        ),
        encoding="utf-8",
    )
    widget = UserModeWidget(str(tmp_path))
    widget.resize(1400, 850)
    widget.show()
    QTest.qWait(50)
    yield widget
    widget.close()
    widget.deleteLater()


def _fail_items(widget: UserModeWidget, *names: str) -> None:
    bridge = widget.project_bridge
    bridge._display_members = {name: [name] for name in names}
    bridge.executionStateChanged.emit(True)
    for name in names:
        bridge._member_states[name] = "failed"
        bridge._item_logs[name] = [("", "stderr", f"{name} failed")]
        bridge.itemRunStateChanged.emit(name, "failed")
    bridge.itemLogsChanged.emit()
    bridge.executionStateChanged.emit(False)
    bridge.runStatusChanged.emit("Execution failed", "error")
    QTest.qWait(20)


@pytest.mark.parametrize(
    ("name", "inspector_name", "existing_button"),
    [("Store", "dataStoreInspector", "Purge database..."), ("Connection", "dataConnectionInspector", "Change file...")],
)
def test_error_button_is_inside_existing_item_inspector(
    user_mode: UserModeWidget, name: str, inspector_name: str, existing_button: str
) -> None:
    _fail_items(user_mode, name)
    root = user_mode.rootObject()
    root.setProperty("selectedNames", {name: True})
    QTest.qWait(20)

    inspector = root.findChild(QObject, inspector_name)
    assert inspector is not None and inspector.property("visible")
    buttons = inspector.findChildren(QObject, "itemErrorButton")
    assert len(buttons) == 1 and buttons[0].property("visible")
    assert any(child.property("text") == existing_button for child in inspector.findChildren(QObject))
    assert QMetaObject.invokeMethod(buttons[0], "clicked")
    dialog = root.findChild(QObject, "itemErrorDialog")
    assert dialog.property("visible") and dialog.property("itemName") == name
    QMetaObject.invokeMethod(dialog, "close")
    user_mode.project_bridge._member_states[name] = "done"
    user_mode.project_bridge._item_logs[name] = []
    user_mode.project_bridge.itemRunStateChanged.emit(name, "done")
    user_mode.project_bridge.itemLogsChanged.emit()
    QTest.qWait(20)
    assert inspector.property("visible") and not buttons[0].property("visible")


def test_failure_hint_and_clicking_badge_opens_error_log(user_mode: UserModeWidget) -> None:
    _fail_items(user_mode, "Tool")
    root = user_mode.rootObject()
    label = root.findChild(QObject, "runStatusText")
    assert "Click a failed item" in label.property("text")
    root.setProperty("runStatusMessage", "")
    assert "Click a failed item" in label.property("text")
    user_mode.resize(580, 850)
    QTest.qWait(20)
    assert label.property("height") >= label.property("contentHeight")
    user_mode.resize(1400, 850)
    QTest.qWait(20)

    card = root.property("nodeItems").property("Tool").toQObject()
    badge = card.findChild(QObject, "executionBadge_Tool")
    assert badge is not None and badge.property("visible")
    position = badge.mapToItem(None, QPointF(badge.width() / 2, badge.height() / 2)).toPoint()
    QTest.mouseClick(user_mode, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, position)
    QTest.qWait(20)
    dialog = root.findChild(QObject, "itemErrorDialog")
    assert dialog.property("visible")
    assert dialog.property("itemName") == "Tool"

    user_mode.project_bridge.executionStateChanged.emit(True)
    assert root.property("runFailureHint") == ""


def test_success_badge_keeps_normal_card_selection(user_mode: UserModeWidget) -> None:
    bridge = user_mode.project_bridge
    bridge.itemRunStateChanged.emit("Tool", "done")
    root = user_mode.rootObject()
    card = root.property("nodeItems").property("Tool").toQObject()
    badge = card.findChild(QObject, "executionBadge_Tool")
    position = badge.mapToItem(None, QPointF(badge.width() / 2, badge.height() / 2)).toPoint()
    QTest.mouseClick(user_mode, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, position)
    QTest.qWait(20)
    assert root.property("selectedNames").property("Tool").toBool()
    assert not root.findChild(QObject, "itemErrorDialog").property("visible")


def test_running_highlight_uses_a_subtle_ripple_and_clears_after_completion(user_mode: UserModeWidget) -> None:
    root = user_mode.rootObject()
    card = root.property("nodeItems").property("Tool").toQObject()
    ripple = card.findChild(QObject, "runRipple")
    user_mode.project_bridge.itemRunStateChanged.emit("Tool", "running")
    QTest.qWait(600)

    scale = card.property("sizeFactor")
    margin = ripple.property("x")
    assert ripple.property("visible")
    assert 0 < ripple.property("opacity") <= 0.5
    assert -13 * scale <= margin < -3 * scale

    user_mode.project_bridge.itemRunStateChanged.emit("Tool", "done")
    assert ripple.property("visible")
    QTest.qWait(1600)
    assert not ripple.property("visible")

    user_mode.project_bridge.itemRunStateChanged.emit("Tool", "running")
    QTest.qWait(2100)
    assert 0.4 < ripple.property("opacity") <= 0.5
    assert -13 * scale <= ripple.property("x") < -9 * scale
    user_mode.project_bridge.itemRunStateChanged.emit("Tool", "done")
    assert not ripple.property("visible")
