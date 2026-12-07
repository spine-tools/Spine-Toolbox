import argparse
import json
from pathlib import Path
from PySide6.QtCore import QCoreApplication
import pytest
from spinetoolbox.config import ITEM_LOG_MARKER, PROGRESS_MARKER, REPORT_PROGRESS_ENV_VAR
from spinetoolbox.frontend.qt_ui.project_bridge import ProjectBridge
from spinetoolbox.headless import ActionsWithProject


@pytest.fixture(scope="module")
def application() -> QCoreApplication:
    return QCoreApplication.instance() or QCoreApplication([])


def test_item_output_is_attributed_to_failed_stack_members_and_filters(
    tmp_path: Path, application: QCoreApplication, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    monkeypatch.setenv(REPORT_PROGRESS_ENV_VAR, "1")
    task = ActionsWithProject(argparse.Namespace(), 0, None)
    task._node_messages = {"Importer": {}, "Tool": {}}
    task._handle_event_msg({"item_name": "Importer", "filter_id": "Base", "msg_type": "msg", "msg_text": "Starting"})
    task._handle_persistent_execution_msg(
        {"item_name": "Importer", "filter_id": "Base", "type": "stderr", "data": "failed\nwith details"}
    )
    task._handle_kernel_execution_msg(
        {"item_name": "Tool", "filter_id": "High", "type": "stderr", "data": "\x1b[31mValueError: bad\x1b[0m"}
    )
    task._handle_standard_execution_msg(
        {
            "item_name": "Importer",
            "filter_id": "High",
            "type": "execution_failed_to_start",
            "program": "x",
            "error": "missing",
        }
    )
    output = capsys.readouterr().out
    bridge = ProjectBridge(tmp_path)
    bridge._display_members = {"Group": ["Importer", "Tool"]}
    bridge._handle_run_output(output, "stdout")
    bridge._handle_run_output(f"{PROGRESS_MARKER} failed Importer\n{PROGRESS_MARKER} failed Tool", "stdout")

    assert bridge.has_item_error("Group")
    assert bridge.get_item_error_log("Group") == (
        "--- Importer ---\n[Base] Starting\n[Base] failed\nwith details\n"
        "[High] Program x failed to start: missing\n\n--- Tool ---\n[High] ValueError: bad"
    )


def test_item_log_markers_are_only_emitted_for_user_mode(
    application: QCoreApplication, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    monkeypatch.delenv(REPORT_PROGRESS_ENV_VAR, raising=False)
    task = ActionsWithProject(argparse.Namespace(), 0, None)
    task._handle_kernel_execution_msg({"item_name": "Tool", "filter_id": "", "type": "stderr", "data": "error"})
    assert capsys.readouterr().out == ""


def test_item_log_messages_do_not_leak_into_runs_log_and_bad_records_are_reported(
    tmp_path: Path, application: QCoreApplication
) -> None:
    bridge = ProjectBridge(tmp_path)
    messages = []
    bridge.executionLogAppended.connect(lambda text, kind: messages.append((text, kind)))
    record = {"item": "Tool", "filter": "", "kind": "msg_error", "text": "<b>Error</b>"}
    bridge._handle_run_output(f"before\n{ITEM_LOG_MARKER}{json.dumps(record)}\nafter", "stdout")
    assert messages == [("before\nafter", "stdout")]
    assert bridge.has_item_error("Tool")
    assert bridge.get_item_error_log("Tool") == "--- Tool ---\nError"
    bridge._handle_run_output(f"{ITEM_LOG_MARKER}not json", "stdout")
    assert messages[-1][1] == "stderr"
    assert messages[-1][0].startswith("Invalid item log message:")


def test_failed_item_without_output_explains_where_to_find_more_information(
    tmp_path: Path, application: QCoreApplication
) -> None:
    bridge = ProjectBridge(tmp_path)
    bridge._member_states = {"Tool": "failed"}
    assert bridge.has_item_error("Tool")
    assert "No item-specific output was captured" in bridge.get_item_error_log("Tool")


def test_missing_jupyter_traceback_is_reported(tmp_path: Path, application: QCoreApplication) -> None:
    bridge = ProjectBridge(tmp_path)
    bridge._member_states = {"Tool": "failed"}
    bridge._item_logs = {"Tool": [("", "kernel", "Jupyter console started"), ("", "stdout", "some output")]}
    assert "No Jupyter traceback was captured" in bridge.get_item_error_log("Tool")
    bridge._item_logs["Tool"].append(("", "traceback", "ValueError: problem"))
    assert "No Jupyter traceback was captured" not in bridge.get_item_error_log("Tool")
