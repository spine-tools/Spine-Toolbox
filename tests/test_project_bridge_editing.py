import json
import os
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import QCoreApplication
import pytest
from spine_engine.utils.serialization import deserialize_path, serialize_path
from spinedb_api import DatabaseMapping
from spinetoolbox.config import LATEST_PROJECT_VERSION
from spinetoolbox.frontend.qt_ui.project_bridge import ProjectBridge


@pytest.fixture(scope="module")
def application() -> QCoreApplication:
    return QCoreApplication.instance() or QCoreApplication([])


@pytest.fixture
def url(tmp_path: Path) -> str:
    url = f"sqlite:///{tmp_path / 'data.sqlite'}"
    with DatabaseMapping(url, create=True) as db_map:
        db_map.add_entity_class(name="Widget")
        db_map.add_entity(entity_class_name="Widget", name="knob")
        db_map.add_entity(entity_class_name="Widget", name="dial")
        db_map.add_parameter_definition(entity_class_name="Widget", name="weight")
        db_map.add_parameter_value(
            entity_class_name="Widget",
            entity_byname=("knob",),
            parameter_definition_name="weight",
            alternative_name="Base",
            parsed_value=2.5,
        )
        db_map.add_alternative(name="Heavy")
        db_map.add_scenario(name="Scenario")
        db_map.add_scenario_alternative(scenario_name="Scenario", alternative_name="Base", rank=1)
        db_map.commit_session("Set up")
    return url


@pytest.fixture
def bridge(tmp_path: Path, application: QCoreApplication):
    bridge = ProjectBridge(tmp_path)
    yield bridge
    bridge._close_sessions()


def _contents(bridge: ProjectBridge, url: str) -> dict:
    return json.loads(bridge.get_database_contents(url))


def _values(bridge: ProjectBridge, url: str) -> dict[tuple[str, str, str], str]:
    rows = json.loads(bridge.get_entity_class_values(url, "Widget"))
    return {(row["entity"], row["parameter"], row["alternative"]): row["value"] for row in rows}


def _committed_names(url: str, item_type: str) -> set[str]:
    with DatabaseMapping(url) as db_map:
        return {item["name"] for item in db_map.get_items(item_type)}


def _save_data_store(bridge: ProjectBridge, url: str) -> None:
    database_path = Path(url.removeprefix("sqlite:///"))
    bridge._save(
        {
            "project": {"version": LATEST_PROJECT_VERSION, "settings": {}},
            "items": {
                "Input data": {
                    "type": "Data Store",
                    "url": {
                        "dialect": "sqlite",
                        "host": "",
                        "port": None,
                        "database": serialize_path(str(database_path), str(bridge._project_dir)),
                        "schema": "",
                    },
                }
            },
        }
    )


def _save_data_connection(bridge: ProjectBridge, paths: list[Path]) -> None:
    bridge._save(
        {
            "project": {"version": LATEST_PROJECT_VERSION, "settings": {}},
            "items": {
                "Input data": {
                    "type": "Data Connection",
                    "file_references": [serialize_path(str(path), str(bridge._project_dir)) for path in paths],
                }
            },
        }
    )


def test_added_alternative_is_listed_and_marks_session_dirty(bridge: ProjectBridge, url: str) -> None:
    state = json.loads(bridge.add_item(url, "alternative", json.dumps({"name": "Light"})))
    assert state == {"dirty": True, "can_undo": True, "can_redo": False}
    assert _contents(bridge, url)["alternatives"] == ["Base", "Heavy", "Light"]
    assert _committed_names(url, "alternative") == {"Base", "Heavy"}


def test_rejected_edit_reports_error_without_dirtying(bridge: ProjectBridge, url: str) -> None:
    state = json.loads(bridge.add_item(url, "alternative", json.dumps({"name": "Heavy"})))
    assert state["error"]
    assert not state["dirty"]


def test_other_item_types_cannot_be_edited(bridge: ProjectBridge, url: str) -> None:
    state = json.loads(bridge.add_item(url, "parameter_value", json.dumps({})))
    assert "cannot be edited" in state["error"]


def test_rename_and_remove_entity_class(bridge: ProjectBridge, url: str) -> None:
    bridge.update_item(url, "entity_class", json.dumps({"name": "Widget"}), json.dumps({"name": "Gadget"}))
    assert [c["name"] for c in _contents(bridge, url)["entity_classes"]] == ["Gadget"]
    bridge.remove_item(url, "entity_class", json.dumps({"name": "Gadget"}))
    assert _contents(bridge, url)["entity_classes"] == []


def test_remove_alternative_can_be_undone_with_its_scenario_membership(bridge: ProjectBridge, url: str) -> None:
    bridge.remove_item(url, "alternative", json.dumps({"name": "Base"}))
    assert _contents(bridge, url)["scenario_tree"][0]["alternatives"] == []
    assert _values(bridge, url) == {}
    bridge.undo_edit(url)
    assert [a["name"] for a in _contents(bridge, url)["scenario_tree"][0]["alternatives"]] == ["Base"]
    assert _values(bridge, url) == {("knob", "weight", "Base"): "2.5"}


def test_set_scenario_alternatives_reorders_in_one_undo_step(bridge: ProjectBridge, url: str) -> None:
    state = json.loads(bridge.set_scenario_alternatives(url, "Scenario", json.dumps(["Heavy", "Base"])))
    assert "error" not in state
    assert [a["name"] for a in _contents(bridge, url)["scenario_tree"][0]["alternatives"]] == ["Heavy", "Base"]
    state = json.loads(bridge.undo_edit(url))
    assert not state["dirty"]
    assert [a["name"] for a in _contents(bridge, url)["scenario_tree"][0]["alternatives"]] == ["Base"]
    bridge.redo_edit(url)
    assert [a["name"] for a in _contents(bridge, url)["scenario_tree"][0]["alternatives"]] == ["Heavy", "Base"]


def test_set_parameter_value_updates_adds_and_clears(bridge: ProjectBridge, url: str) -> None:
    bridge.set_parameter_value(url, "Widget", "knob", "weight", "Base", "4")
    bridge.set_parameter_value(url, "Widget", "dial", "weight", "Heavy", "heavy stuff")
    assert _values(bridge, url) == {
        ("knob", "weight", "Base"): "4.0",
        ("dial", "weight", "Heavy"): "heavy stuff",
    }
    bridge.set_parameter_value(url, "Widget", "knob", "weight", "Base", "")
    assert _values(bridge, url) == {("dial", "weight", "Heavy"): "heavy stuff"}
    bridge.undo_edit(url)
    assert _values(bridge, url)[("knob", "weight", "Base")] == "4.0"


def test_set_parameter_value_for_unknown_entity_fails(bridge: ProjectBridge, url: str) -> None:
    state = json.loads(bridge.set_parameter_value(url, "Widget", "nope", "weight", "Base", "1"))
    assert "No entity" in state["error"]


def test_reload_picks_up_changes_made_elsewhere(bridge: ProjectBridge, url: str) -> None:
    assert _contents(bridge, url)["alternatives"] == ["Base", "Heavy"]
    with DatabaseMapping(url) as db_map:
        db_map.update_alternative(name="Heavy", description="Changed")
        db_map.commit_session("From elsewhere")
    bridge.reload_database(url)
    scenario = bridge.set_scenario_alternatives(url, "Scenario", json.dumps(["Heavy"]))
    assert "error" not in json.loads(scenario)
    (tree,) = _contents(bridge, url)["scenario_tree"]
    assert tree["alternatives"] == [{"name": "Heavy", "description": "Changed"}]


def test_reload_keeps_uncommitted_edits(bridge: ProjectBridge, url: str) -> None:
    bridge.add_item(url, "alternative", json.dumps({"name": "Dark"}))
    bridge.reload_database(url)
    assert "Dark" in _contents(bridge, url)["alternatives"]
    assert json.loads(bridge.get_session_state(url))["dirty"]


def test_pivot_has_entities_as_rows_and_parameters_as_columns(bridge: ProjectBridge, url: str) -> None:
    pivot = json.loads(bridge.get_pivot(url, "Widget", "Base"))
    assert pivot["alternatives"] == ["Base", "Heavy"]
    assert pivot["alternative"] == "Base"
    assert pivot["parameters"] == ["weight"]
    assert pivot["rows"] == [
        {"entity": "knob", "cells": [{"text": "2.5", "editable": True, "empty": False}]},
        {"entity": "dial", "cells": [{"text": "", "editable": True, "empty": True}]},
    ]


def test_pivot_shows_only_values_of_selected_alternative(bridge: ProjectBridge, url: str) -> None:
    pivot = json.loads(bridge.get_pivot(url, "Widget", "Heavy"))
    assert pivot["alternative"] == "Heavy"
    assert all(row["cells"][0]["empty"] for row in pivot["rows"])


def test_pivot_falls_back_to_base_for_unknown_alternative(bridge: ProjectBridge, url: str) -> None:
    assert json.loads(bridge.get_pivot(url, "Widget", ""))["alternative"] == "Base"


def test_pivot_shows_uncommitted_edits(bridge: ProjectBridge, url: str) -> None:
    bridge.set_parameter_value(url, "Widget", "dial", "weight", "Base", "heavy")
    cell = json.loads(bridge.get_pivot(url, "Widget", "Base"))["rows"][1]["cells"][0]
    assert cell == {"text": "heavy", "editable": True, "empty": False}


@pytest.mark.parametrize(
    ("value", "text"), [("abc", "abc"), ("123", '"123"'), ("", '""'), (True, "true"), (None, "null"), (2, "2")]
)
def test_pivot_cell_text_round_trips_through_set_parameter_value(
    bridge: ProjectBridge, url: str, value: object, text: str
) -> None:
    from spinetoolbox.frontend.qt_ui.database_editor_backend import _cell_text

    assert _cell_text(value) == (text, True)
    bridge.set_parameter_value(url, "Widget", "dial", "weight", "Base", text)
    shown = json.loads(bridge.get_pivot(url, "Widget", "Base"))["rows"][1]["cells"][0]
    assert shown["text"] == text


def test_pivot_marks_complex_values_read_only(bridge: ProjectBridge, url: str) -> None:
    from spinedb_api import Map

    with DatabaseMapping(url) as db_map:
        db_map.add_parameter_value(
            entity_class_name="Widget",
            entity_byname=("dial",),
            parameter_definition_name="weight",
            alternative_name="Base",
            parsed_value=Map(["a"], [1.0]),
        )
        db_map.commit_session("Add map")
    cell = json.loads(bridge.get_pivot(url, "Widget", "Base"))["rows"][1]["cells"][0]
    assert cell == {"text": "Map", "editable": False, "empty": False}
    assert "Only plain" in json.loads(bridge.set_parameter_value(url, "Widget", "dial", "weight", "Base", "1"))["error"]


def test_commit_persists_edits_and_discard_drops_them(bridge: ProjectBridge, url: str) -> None:
    bridge.add_item(url, "alternative", json.dumps({"name": "Light"}))
    state = json.loads(bridge.commit_edits(url, "Add Light"))
    assert state == {"dirty": False, "can_undo": False, "can_redo": False}
    assert _committed_names(url, "alternative") == {"Base", "Heavy", "Light"}
    bridge.add_item(url, "alternative", json.dumps({"name": "Dark"}))
    bridge.discard_edits(url)
    assert _contents(bridge, url)["alternatives"] == ["Base", "Heavy", "Light"]


def test_replace_database_file_copies_it_into_project_library(bridge: ProjectBridge, url: str) -> None:
    source = Path(url.removeprefix("sqlite:///"))
    original_contents = source.read_bytes()
    _save_data_store(bridge, url)

    with patch(
        "spinetoolbox.frontend.qt_ui.project_bridge.QFileDialog.getOpenFileName", return_value=(str(source), "")
    ):
        result = json.loads(bridge.replace_database_file("Input data"))

    assert "error" not in result
    data = bridge._load_raw()
    database_path = Path(deserialize_path(data["items"]["Input data"]["url"]["database"], str(bridge._project_dir)))
    assert database_path == bridge._project_dir / ".spinetoolbox" / "databases" / source.name
    assert database_path.read_bytes() == original_contents
    assert source.read_bytes() == original_contents
    assert json.loads(bridge.get_database_contents(result["url"]))["entity_classes"] == [
        {"name": "Widget", "entity_count": 2}
    ]


def test_replace_database_file_does_not_overwrite_a_project_copy(
    bridge: ProjectBridge, url: str, tmp_path: Path
) -> None:
    source = Path(url.removeprefix("sqlite:///"))
    _save_data_store(bridge, url)
    with patch(
        "spinetoolbox.frontend.qt_ui.project_bridge.QFileDialog.getOpenFileName", return_value=(str(source), "")
    ):
        bridge.replace_database_file("Input data")

    other_source = tmp_path / "other" / source.name
    other_source.parent.mkdir()
    with DatabaseMapping(f"sqlite:///{other_source}", create=True) as db_map:
        db_map.add_entity_class(name="Other")
        db_map.commit_session("Set up")
    original_contents = other_source.read_bytes()
    with patch(
        "spinetoolbox.frontend.qt_ui.project_bridge.QFileDialog.getOpenFileName",
        return_value=(str(other_source), ""),
    ):
        result = json.loads(bridge.replace_database_file("Input data"))

    assert "error" not in result
    data = bridge._load_raw()
    database_path = Path(deserialize_path(data["items"]["Input data"]["url"]["database"], str(bridge._project_dir)))
    assert database_path.name == f"{source.stem} (2){source.suffix}"
    assert database_path.read_bytes() == original_contents
    assert other_source.read_bytes() == original_contents


def test_data_store_database_file_is_resolved_for_the_inspector(bridge: ProjectBridge, url: str) -> None:
    _save_data_store(bridge, url)
    assert Path(bridge.get_data_store_database_file("Input data")) == Path(url.removeprefix("sqlite:///"))


def test_save_database_copy_preserves_the_current_database(bridge: ProjectBridge, url: str, tmp_path: Path) -> None:
    source = Path(url.removeprefix("sqlite:///"))
    original_contents = source.read_bytes()
    _save_data_store(bridge, url)
    destination = tmp_path / "saved-copy.sqlite"
    with patch(
        "spinetoolbox.frontend.qt_ui.project_bridge.QFileDialog.getSaveFileName",
        return_value=(str(destination), ""),
    ):
        result = json.loads(bridge.save_database_copy("Input data"))

    assert result == {"path": str(destination)}
    assert destination.read_bytes() == original_contents
    assert source.read_bytes() == original_contents


def test_get_data_connection_file_returns_first_reference(bridge: ProjectBridge, tmp_path: Path) -> None:
    current_file = tmp_path / "input.csv"
    other_file = tmp_path / "other.csv"
    _save_data_connection(bridge, [current_file, other_file])
    assert Path(bridge.get_data_connection_file("Input data")) == current_file


def test_change_data_connection_file_replaces_only_the_first_reference(bridge: ProjectBridge, tmp_path: Path) -> None:
    current_file = tmp_path / "input.csv"
    other_file = tmp_path / "other.csv"
    new_file = tmp_path / "replacement.csv"
    current_file.touch()
    other_file.touch()
    new_file.touch()
    _save_data_connection(bridge, [current_file, other_file])

    with patch(
        "spinetoolbox.frontend.qt_ui.project_bridge.QFileDialog.getOpenFileName",
        return_value=(str(new_file), ""),
    ):
        result = json.loads(bridge.change_data_connection_file("Input data"))

    assert result == {"path": str(new_file)}
    data = bridge._load_raw()
    references = data["items"]["Input data"]["file_references"]
    assert [Path(deserialize_path(reference, str(bridge._project_dir))) for reference in references] == [
        new_file,
        other_file,
    ]


def test_empty_chain_does_not_run_the_whole_project(bridge: ProjectBridge) -> None:
    bridge._save(
        {
            "project": {
                "version": LATEST_PROJECT_VERSION,
                "settings": {},
                "chains": {"items": {"empty": {"name": "Empty", "entries": []}}},
            },
            "items": {"Other": {"type": "Tool"}},
        }
    )
    messages = []
    bridge.runStatusChanged.connect(lambda message, kind: messages.append((message, kind)))

    with patch.object(bridge, "_prepare_databases_for_run") as prepare:
        bridge.run_workflow([], "empty")

    assert messages == [("No items to run in the selected workflow chain", "error")]
    prepare.assert_not_called()


def test_chain_runs_remaining_individual_group_members_only(bridge: ProjectBridge) -> None:
    bridge._save(
        {
            "project": {
                "version": LATEST_PROJECT_VERSION,
                "settings": {},
                "stacks": {"group": {"name": "Group", "items": ["A", "B"]}},
                "chains": {"items": {"partial": {"name": "Partial", "entries": [{"item": "B"}]}}},
            },
            "items": {"A": {"type": "Tool"}, "B": {"type": "Tool"}},
        }
    )
    with patch.object(bridge, "_prepare_databases_for_run", return_value=False) as prepare:
        bridge.run_workflow([], "partial")

    assert prepare.call_args.args[1:] == ({"B"}, "partial")


def test_selected_items_outside_the_chain_do_not_run(bridge: ProjectBridge) -> None:
    bridge._save(
        {
            "project": {
                "version": LATEST_PROJECT_VERSION,
                "settings": {},
                "chains": {"items": {"partial": {"name": "Partial", "entries": [{"item": "B"}]}}},
            },
            "items": {"A": {"type": "Tool"}, "B": {"type": "Tool"}},
        }
    )
    with patch.object(bridge, "_prepare_databases_for_run", return_value=False) as prepare:
        bridge.run_workflow(["A", "B"], "partial")
    assert prepare.call_args.args[1:] == ({"B"}, "partial")

    messages = []
    bridge.runStatusChanged.connect(lambda message, kind: messages.append((message, kind)))
    with patch.object(bridge, "_prepare_databases_for_run") as prepare:
        bridge.run_workflow(["A"], "partial")
    assert messages == [("None of the selected items are in the selected workflow chain", "error")]
    prepare.assert_not_called()


def test_dev_mode_switch_is_blocked_while_a_run_is_in_progress(bridge: ProjectBridge) -> None:
    requests = []
    bridge.devModeRequested.connect(lambda: requests.append(True))
    messages = []
    bridge.runStatusChanged.connect(lambda message, kind: messages.append((message, kind)))

    bridge._run_manager = object()
    bridge.open_dev_mode()
    assert requests == []
    assert messages == [("Wait for the run to finish or stop it before switching modes", "error")]

    bridge._run_manager = None
    bridge.open_dev_mode()
    assert requests == [True]


def test_starting_a_new_run_clears_previous_item_errors(bridge: ProjectBridge) -> None:
    bridge._save({"project": {"version": LATEST_PROJECT_VERSION, "settings": {}}, "items": {"Tool": {"type": "Tool"}}})
    bridge._member_states = {"Tool": "failed"}
    bridge._item_logs = {"Tool": [("", "stderr", "old error")]}
    with (
        patch.dict(os.environ),
        patch.object(bridge, "_prepare_databases_for_run", return_value=True),
        patch.object(bridge, "_write_latest_run"),
        patch.object(bridge, "_start_run_info", return_value={}),
        patch("spinetoolbox.frontend.qt_ui.project_bridge.QProcessExecutionManager"),
    ):
        bridge.run_workflow([], "")
    assert not bridge.has_item_error("Tool")
    assert bridge.get_item_error_log("Tool") == ""
