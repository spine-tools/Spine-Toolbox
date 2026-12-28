import json
from pathlib import Path
from unittest.mock import MagicMock
from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QMessageBox
import pytest
from spinetoolbox.config import PROJECT_CONFIG_DIR_NAME, PROJECT_FILENAME
from spinetoolbox.frontend.qt_ui.project_bridge import PLOTS_DIR_ENV_VAR, REPORT_PROGRESS_ENV_VAR, ProjectBridge


@pytest.fixture(scope="module")
def application() -> QCoreApplication:
    return QCoreApplication.instance() or QCoreApplication([])


def _item(item_type: str, x: float) -> dict:
    return {"type": item_type, "x": x, "y": 0.0}


@pytest.fixture
def bridge(tmp_path: Path, application: QCoreApplication) -> ProjectBridge:
    project = {
        "project": {
            "stacks": {"group": {"name": "Group", "items": ["B", "D"]}},
            "chains": {
                "default": "first",
                "items": {
                    "first": {
                        "name": "First",
                        "description": "First line\nSecond line",
                        "entries": [{"item": "A"}, {"item": "C"}],
                    },
                    "grouped": {"name": "Grouped", "entries": [{"item": "A"}, {"stack": "group"}]},
                    "member": {"name": "Member", "entries": [{"item": "B"}]},
                },
            },
            "connections": [
                {"from": ["A", "right"], "to": ["B", "left"]},
                {"from": ["B", "right"], "to": ["C", "left"]},
            ],
        },
        "items": {
            "A": _item("Tool", 0.0),
            "B": _item("Tool", 100.0),
            "C": _item("Tool", 200.0),
            "D": _item("Tool", 300.0),
        },
    }
    config_file = tmp_path / PROJECT_CONFIG_DIR_NAME / PROJECT_FILENAME
    config_file.parent.mkdir()
    config_file.write_text(json.dumps(project), encoding="utf-8")
    return ProjectBridge(tmp_path)


def _names(workflow: dict) -> set[str]:
    return {item["name"] for item in workflow["items"]}


def _links(workflow: dict) -> set[tuple[str, str]]:
    return {(connection["from"], connection["to"]) for connection in workflow["connections"]}


def test_chains_are_listed_with_the_default(bridge: ProjectBridge) -> None:
    chains = json.loads(bridge.get_chains())
    assert chains["default"] == "first"
    assert [chain["name"] for chain in chains["chains"]] == ["First", "Grouped", "Member"]
    assert [chain["description"] for chain in chains["chains"]] == ["First line\nSecond line", "", ""]


def test_chain_shows_only_its_items_and_bridges_links_through_the_others(bridge: ProjectBridge) -> None:
    workflow = json.loads(bridge.get_workflow("first"))
    assert _names(workflow) == {"A", "C"}
    assert _links(workflow) == {("A", "C")}


def test_stack_entry_shows_the_collapsed_stack(bridge: ProjectBridge) -> None:
    workflow = json.loads(bridge.get_workflow("grouped"))
    assert _names(workflow) == {"A", "Group"}


def test_item_entry_shows_a_stack_member_on_its_own(bridge: ProjectBridge) -> None:
    workflow = json.loads(bridge.get_workflow("member"))
    assert _names(workflow) == {"B"}


def test_no_chain_shows_the_whole_workflow(bridge: ProjectBridge) -> None:
    assert _names(json.loads(bridge.get_workflow())) == {"A", "Group", "C"}


def test_chain_members_cover_the_selected_chains_on_the_whole_workflow(bridge: ProjectBridge) -> None:
    assert set(json.loads(bridge.get_chain_members("first"))) == {"A", "C"}
    assert set(json.loads(bridge.get_chain_members("first\x1fmember"))) == {"A", "C", "Group"}


def test_hidden_items_stay_hidden_in_a_chain(tmp_path: Path, application: QCoreApplication) -> None:
    project = {
        "project": {
            "hidden_items": ["C"],
            "chains": {"default": None, "items": {"all": {"name": "All", "entries": [{"item": "A"}, {"item": "C"}]}}},
        },
        "items": {"A": _item("Tool", 0.0), "C": _item("Tool", 100.0)},
    }
    config_file = tmp_path / PROJECT_CONFIG_DIR_NAME / PROJECT_FILENAME
    config_file.parent.mkdir()
    config_file.write_text(json.dumps(project), encoding="utf-8")
    assert _names(json.loads(ProjectBridge(tmp_path).get_workflow("all"))) == {"A"}


def test_user_positions_are_saved_per_chain(bridge: ProjectBridge) -> None:
    bridge.set_user_positions("first", json.dumps({"A": {"x": 1, "y": 2}}))
    bridge.set_user_positions("", json.dumps({"A": {"x": 3, "y": 4}}))
    assert json.loads(bridge.get_user_positions("first")) == {"A": {"x": 1, "y": 2}}
    assert json.loads(bridge.get_user_positions("")) == {"A": {"x": 3, "y": 4}}
    bridge.reset_user_positions("first")
    assert json.loads(bridge.get_user_positions("first")) == {}
    assert json.loads(bridge.get_user_positions("")) == {"A": {"x": 3, "y": 4}}


def test_positions_saved_before_chains_belong_to_the_whole_workflow(bridge: ProjectBridge, tmp_path: Path) -> None:
    (tmp_path / PROJECT_CONFIG_DIR_NAME / "user_mode.json").write_text(
        json.dumps({"A": {"x": 5, "y": 6}}), encoding="utf-8"
    )
    assert json.loads(bridge.get_user_positions("")) == {"A": {"x": 5, "y": 6}}


@pytest.fixture
def store_bridge(tmp_path: Path, application: QCoreApplication) -> ProjectBridge:
    both = [{"item": "T"}, {"item": "S"}]
    project = {
        "project": {
            "chains": {
                "default": None,
                "items": {"a": {"name": "A", "entries": both}, "b": {"name": "B", "entries": both}},
            },
            "connections": [{"from": ["T", "right"], "to": ["S", "left"]}],
        },
        "items": {"T": _item("Tool", 0.0), "S": _item("Data Store", 100.0)},
    }
    config_file = tmp_path / PROJECT_CONFIG_DIR_NAME / PROJECT_FILENAME
    config_file.parent.mkdir()
    config_file.write_text(json.dumps(project), encoding="utf-8")
    return ProjectBridge(tmp_path)


def test_database_written_by_another_chain_is_warned_about(store_bridge: ProjectBridge) -> None:
    store_bridge._write_store_chains({"S": "a"})
    assert json.loads(store_bridge.get_store_warnings("b")) == {"S": "A"}
    assert json.loads(store_bridge.get_store_warnings("a")) == {}


def test_written_stores_leave_out_connections_that_purge_themselves(store_bridge: ProjectBridge) -> None:
    data = store_bridge._load()
    assert set(store_bridge._written_stores(data, {"T"})) == {"S"}
    data["project"]["connections"][0]["options"] = {"purge_before_writing": True}
    assert store_bridge._written_stores(data, {"T"}) == {}


def test_purging_writer_is_recorded_for_future_chain_warnings(store_bridge: ProjectBridge) -> None:
    data = store_bridge._load()
    data["project"]["connections"][0]["options"] = {"purge_before_writing": True}
    store_bridge._write_store_chains({"S": "a"})
    assert store_bridge._prepare_databases_for_run(data, {"T"}, "b")
    assert store_bridge._read_store_chains() == {"S": "b"}


def test_running_chain_with_a_purging_writer_starts_without_warning(
    store_bridge: ProjectBridge, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = store_bridge._load()
    data["items"]["U"] = _item("Tool", 50.0)
    data["project"]["chains"]["items"]["b"]["entries"].append({"item": "U"})
    data["project"]["connections"].append(
        {"from": ["U", "right"], "to": ["S", "left"], "options": {"purge_before_writing": True}}
    )
    store_bridge._save(data)
    store_bridge._write_store_chains({"S": "a"})

    class UnexpectedDialog:
        Icon = QMessageBox.Icon

        def __init__(self, *args, **kwargs):
            pytest.fail("A purged database should not trigger a warning")

    manager = MagicMock()
    monkeypatch.setattr("spinetoolbox.frontend.qt_ui.project_bridge.QMessageBox", UnexpectedDialog)
    monkeypatch.setattr("spinetoolbox.frontend.qt_ui.project_bridge.QProcessExecutionManager", manager)
    monkeypatch.setattr(store_bridge, "_write_latest_run", lambda *args: None)
    monkeypatch.setattr(store_bridge, "_start_run_info", lambda *args: {})
    monkeypatch.setenv("PYTHONPATH", "")
    monkeypatch.setenv("PYTHONUNBUFFERED", "")
    monkeypatch.setenv("PYTHONIOENCODING", "")
    monkeypatch.setenv(REPORT_PROGRESS_ENV_VAR, "")
    monkeypatch.setenv(PLOTS_DIR_ENV_VAR, "")
    store_bridge.run_workflow([], "b")
    manager.assert_called_once()
    assert store_bridge._read_store_chains() == {"S": "b"}


@pytest.mark.parametrize("purging_first", [True, False])
def test_selected_purging_writer_suppresses_warning_for_shared_store(
    store_bridge: ProjectBridge, monkeypatch: pytest.MonkeyPatch, purging_first: bool
) -> None:
    data = store_bridge._load()
    data["items"]["U"] = _item("Tool", 50.0)
    purging = {"from": ["U", "right"], "to": ["S", "left"], "options": {"purge_before_writing": True}}
    connections = data["project"]["connections"]
    connections.insert(0 if purging_first else len(connections), purging)
    store_bridge._write_store_chains({"S": "a"})

    class UnexpectedDialog:
        Icon = QMessageBox.Icon

        def __init__(self, *args, **kwargs):
            pytest.fail("A purged database should not trigger a warning")

    monkeypatch.setattr("spinetoolbox.frontend.qt_ui.project_bridge.QMessageBox", UnexpectedDialog)
    assert store_bridge._prepare_databases_for_run(data, {"T", "U", "S"}, "b")
    assert store_bridge._read_store_chains() == {"S": "b"}


def test_only_selected_purging_writers_suppress_warning(
    store_bridge: ProjectBridge, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = store_bridge._load()
    data["items"]["U"] = _item("Tool", 50.0)
    data["project"]["connections"].append(
        {"from": ["U", "right"], "to": ["S", "left"], "options": {"purge_before_writing": True}}
    )
    store_bridge._write_store_chains({"S": "a"})

    class CancelDialog:
        class Icon:
            Warning = 0

        class ButtonRole:
            AcceptRole = 0
            DestructiveRole = 1

        class StandardButton:
            Cancel = 0

        def __init__(self, *args, **kwargs):
            self.cancel = object()

        def addButton(self, *args):
            return self.cancel if len(args) == 1 else object()

        def exec(self):
            pass

        def clickedButton(self):
            return self.cancel

    monkeypatch.setattr("spinetoolbox.frontend.qt_ui.project_bridge.QMessageBox", CancelDialog)
    assert not store_bridge._prepare_databases_for_run(data, {"T", "S"}, "b")
    assert store_bridge._read_store_chains() == {"S": "a"}


def test_store_warning_only_ignores_purging_writers_in_selected_chains(
    store_bridge: ProjectBridge, tmp_path: Path
) -> None:
    data = store_bridge._load()
    data["items"]["U"] = _item("Tool", 50.0)
    data["project"]["chains"]["items"]["a"]["entries"].append({"item": "U"})
    data["project"]["connections"].append(
        {"from": ["U", "right"], "to": ["S", "left"], "options": {"purge_before_writing": True}}
    )
    (tmp_path / PROJECT_CONFIG_DIR_NAME / PROJECT_FILENAME).write_text(json.dumps(data), encoding="utf-8")
    store_bridge._write_store_chains({"S": "a"})
    assert json.loads(store_bridge.get_store_warnings("b")) == {"S": "A"}
    store_bridge._write_store_chains({"S": "b"})
    assert json.loads(store_bridge.get_store_warnings("a")) == {}


def test_selected_stack_purging_writer_suppresses_store_warning(store_bridge: ProjectBridge, tmp_path: Path) -> None:
    data = store_bridge._load()
    data["items"]["U"] = _item("Tool", 50.0)
    data["project"]["stacks"] = {"writers": {"name": "Writers", "items": ["T", "U"]}}
    data["project"]["chains"]["items"]["b"]["entries"] = [{"stack": "writers"}, {"item": "S"}]
    data["project"]["connections"].append(
        {"from": ["U", "right"], "to": ["S", "left"], "options": {"purge_before_writing": True}}
    )
    (tmp_path / PROJECT_CONFIG_DIR_NAME / PROJECT_FILENAME).write_text(json.dumps(data), encoding="utf-8")
    store_bridge._write_store_chains({"S": "a"})
    assert json.loads(store_bridge.get_store_warnings("b")) == {}
