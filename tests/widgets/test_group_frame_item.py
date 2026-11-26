from types import SimpleNamespace
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QPainterPath
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QGraphicsItem, QGraphicsPathItem, QGraphicsScene, QGraphicsView
import pytest
from spinetoolbox.project_item_icon import ProjectItemIcon
from spinetoolbox.widgets.custom_qgraphicsviews import DesignQGraphicsView
from spinetoolbox.widgets.group_frame_item import GroupFrameItem


class _Icon(ProjectItemIcon):
    def __init__(self, name: str, x: float) -> None:
        QGraphicsPathItem.__init__(self)
        self._name = name
        path = QPainterPath()
        path.addRect(-10, -10, 20, 20)
        self.setPath(path)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        self.setPos(x, 60)

    def itemChange(self, change, value):
        return QGraphicsPathItem.itemChange(self, change, value)

    def paint(self, painter, option, widget=None) -> None:
        QGraphicsPathItem.paint(self, painter, option, widget)


@pytest.fixture(scope="module")
def application() -> QApplication:
    return QApplication.instance() or QApplication([])


@pytest.fixture
def grouped_scene(application: QApplication):
    scene = QGraphicsScene()
    project = SimpleNamespace(stacks={"first": {"items": ["A"]}, "second": {"items": ["B"]}})
    scene._toolbox = SimpleNamespace(project=lambda: project)
    icons = [_Icon("A", 40), _Icon("B", 140), _Icon("C", 240)]
    for icon in icons:
        scene.addItem(icon)
    for key, x in [("first", 20), ("second", 120)]:
        frame = GroupFrameItem(key)
        frame.stack_key = key
        frame.setRect(x, 10, 60, 80)
        scene.addItem(frame)
    view = DesignQGraphicsView(None)
    QGraphicsView.setScene(view, scene)
    view.setSceneRect(0, 0, 300, 120)
    view.resize(400, 200)
    view.show()
    application.processEvents()
    yield view, icons
    view.close()


def test_control_click_group_preserves_existing_selection(grouped_scene) -> None:
    view, icons = grouped_scene
    icons[2].setSelected(True)
    QTest.mouseClick(
        view.viewport(),
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.ControlModifier,
        view.mapFromScene(QPointF(30, 20)),
    )
    QTest.mouseClick(
        view.viewport(),
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.ControlModifier,
        view.mapFromScene(QPointF(130, 20)),
    )
    assert {icon.name() for icon in icons if icon.isSelected()} == {"A", "B", "C"}


def test_plain_click_group_replaces_existing_selection(grouped_scene) -> None:
    view, icons = grouped_scene
    icons[2].setSelected(True)
    QTest.mouseClick(
        view.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, view.mapFromScene(QPointF(30, 20))
    )
    assert {icon.name() for icon in icons if icon.isSelected()} == {"A"}
