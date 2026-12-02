"""Tests for switching the main window to User Mode."""

from unittest import mock
from spinetoolbox.ui_main import ToolboxUI


def test_switching_to_user_mode_with_unsaved_changes_can_be_cancelled(
    spine_toolbox_with_project: ToolboxUI,
) -> None:
    toolbox = spine_toolbox_with_project
    toolbox.undo_stack.resetClean()
    with mock.patch.object(toolbox, "_confirm_project_close", return_value=False) as confirm:
        toolbox.show_user_mode()
    confirm.assert_called_once()
    assert toolbox._user_mode_widget is None
