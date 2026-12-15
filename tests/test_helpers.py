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

"""Unit tests for the ``helpers`` module."""

from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest import mock
from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import (
    QAction,
    QColor,
    QFont,
    QFontDatabase,
    QKeySequence,
    QPalette,
    QStandardItem,
    QStandardItemModel,
    QTextCharFormat,
    QTextDocument,
)
from PySide6.QtWidgets import QApplication, QLineEdit, QMessageBox, QWidget
import pytest
from spinetoolbox.helpers import (
    DB_ITEM_SEPARATOR,
    HTMLTagFilter,
    LogMessageHtmlParser,
    add_keyboard_shortcut_to_tool_tip,
    add_keyboard_shortcuts_to_action_tool_tips,
    clear_recent_projects,
    copy_files,
    create_dir,
    description_to_tool_tip,
    dir_is_valid,
    disconnect,
    display_byte_size,
    erase_dir,
    file_is_valid,
    find_section_in_table_model_header,
    first_non_null,
    format_log_message,
    format_string_list,
    get_datetime,
    home_dir,
    interpret_icon_id,
    list_to_rich_text,
    make_icon_id,
    make_icon_toolbar_ss,
    markdown_to_rich,
    merge_dicts,
    normcase_database_url_path,
    order_key,
    order_key_from_names,
    parameter_identifier,
    plain_to_rich,
    plain_to_tool_tip,
    recursive_overwrite,
    remove_path_from_recent_projects,
    rename_dir,
    rows_to_row_count_tuples,
    select_directory_with_dialog,
    select_julia_executable,
    select_julia_project,
    select_python_interpreter,
    signal_waiter,
    try_number_from_string,
    tuple_itemgetter,
    unique_name,
    update_recent_projects,
    wrap_rich_text,
)
from tests.mock_helpers import TestCaseWithQApplication, q_object


class TestHelpers(TestCaseWithQApplication):

    def test_make_icon_id(self):
        icon_id = make_icon_id(3, 7)
        self.assertEqual(icon_id, 3 + (7 << 16))

    def test_interpret_icon_id(self):
        icon_code, color_code = interpret_icon_id(None)
        self.assertEqual(icon_code, 0xF1B2)
        self.assertEqual(color_code, 0xFF000000)
        icon_code, color_code = interpret_icon_id(3 + (7 << 16))
        self.assertEqual(icon_code, 3)
        self.assertEqual(color_code, 7)

    def test_first_non_null(self):
        self.assertEqual(first_non_null([23]), 23)
        self.assertEqual(first_non_null([None, 23]), 23)

    def test_create_dir(self):
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir, "base")
            create_dir(str(base_dir))
            self.assertTrue(base_dir.exists())
            create_dir(str(base_dir), "sub-folder")
            self.assertTrue((base_dir / "sub-folder").exists())

    def test_rename_dir(self):
        with TemporaryDirectory() as temp_dir:
            old_dir = Path(temp_dir, "old directory")
            old_dir.mkdir()
            file_in_dir = Path(old_dir, "file.fff")
            file_in_dir.touch()
            new_dir = Path(temp_dir, "new directory")
            logger = mock.MagicMock()
            self.assertTrue(rename_dir(str(old_dir), str(new_dir), logger, "box_title"))
            self.assertFalse(old_dir.exists())
            self.assertTrue(new_dir.exists())
            files_in_new_dir = list(new_dir.iterdir())
            self.assertEqual(files_in_new_dir, [Path(new_dir, "file.fff")])

    def test_rename_dir_prompts_user_if_target_exists(self):
        with TemporaryDirectory() as temp_dir:
            old_dir = Path(temp_dir, "old directory")
            old_dir.mkdir()
            new_dir = Path(temp_dir, "new directory")
            new_dir.mkdir()
            logger = mock.MagicMock()
            with mock.patch("spinetoolbox.helpers.QMessageBox") as mock_msg_box:
                self.assertFalse(rename_dir(str(old_dir), str(new_dir), logger, "box_title"))
                mock_msg_box.assert_called_once()
            self.assertTrue(old_dir.exists())
            self.assertTrue(new_dir.exists())

    def test_get_datetime(self):
        self.assertEqual(get_datetime(False), "")
        self.assertIsNotNone(re.match(r"\[\d\d-\d\d-\d\d\d\d \d\d:\d\d:\d\d]", get_datetime(True)))
        self.assertIsNotNone(re.match(r"\[\d\d:\d\d:\d\d]", get_datetime(True, False)))

    def test_copy_files(self):
        with TemporaryDirectory() as temp_dir:
            source_dir = Path(temp_dir, "source")
            source_dir.mkdir()
            source_file = Path(source_dir, "file")
            source_file.touch()
            destination_dir = Path(temp_dir, "destination")
            destination_dir.mkdir()
            destination_file = Path(destination_dir, source_file.name)
            copy_count = copy_files(str(source_dir), str(destination_dir))
            self.assertEqual(copy_count, 1)
            self.assertTrue(destination_file.exists())

    def test_copy_files_with_includes(self):
        with TemporaryDirectory() as temp_dir:
            source_dir = Path(temp_dir, "source")
            source_dir.mkdir()
            included = Path(source_dir, "file.1")
            included.touch()
            excluded = Path(source_dir, "file.2")
            excluded.touch()
            destination_dir = Path(temp_dir, "destination")
            destination_dir.mkdir()
            destination_file = Path(destination_dir, included.name)
            copy_count = copy_files(str(source_dir), str(destination_dir), includes=["*.1"])
            self.assertEqual(copy_count, 1)
            self.assertTrue(destination_file.exists())

    def test_copy_files_with_excludes(self):
        with TemporaryDirectory() as temp_dir:
            source_dir = Path(temp_dir, "source")
            source_dir.mkdir()
            included = Path(source_dir, "file.1")
            included.touch()
            excluded = Path(source_dir, "file.2")
            excluded.touch()
            destination_dir = Path(temp_dir, "destination")
            destination_dir.mkdir()
            destination_file = Path(destination_dir, included.name)
            copy_count = copy_files(str(source_dir), str(destination_dir), excludes=["*.2"])
            self.assertEqual(copy_count, 1)
            self.assertTrue(destination_file.exists())

    def test_erase_dir(self):
        with TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir, "dir")
            file = Path(directory, "file")
            directory.mkdir()
            file.touch()
            self.assertTrue(erase_dir(str(directory)))
            self.assertFalse(directory.exists())

    def test_recursive_overwrite(self):
        with TemporaryDirectory() as temp_dir:
            source_dir = Path(temp_dir, "source")
            source_dir.mkdir()
            sub_dir = Path("subdir")
            (source_dir / sub_dir).mkdir()
            file_name = Path("file")
            source_file_path = source_dir / sub_dir / file_name
            with open(source_file_path, "w") as out:
                out.write("source")
            destination_dir = Path(temp_dir, "destination")
            destination_dir.mkdir()
            (destination_dir / sub_dir).mkdir()
            overwritten_file = destination_dir / sub_dir / file_name
            overwritten_file.touch()
            logger = mock.MagicMock()
            recursive_overwrite(logger, str(source_dir), str(destination_dir))
            with open(overwritten_file) as input_:
                self.assertEqual(input_.readline(), "source")

    def test_tuple_itemgetter(self):
        def first(t):
            return t[0]

        item_getter = tuple_itemgetter(first, 1)
        self.assertEqual(item_getter([3]), (3,))
        item_getter = tuple_itemgetter(first, 2)
        self.assertEqual(item_getter([3]), 3)

    def test_format_string_list(self):
        self.assertEqual(format_string_list(["a", "b", "c"]), "<ul><li>a</li><li>b</li><li>c</li></ul>")

    def test_row_to_row_count_tuples(self):
        self.assertEqual(rows_to_row_count_tuples([]), [])
        self.assertEqual(rows_to_row_count_tuples([1, 2, 3, 5, 6, 9]), [(1, 3), (5, 2), (9, 1)])

    def test_try_number_from_string(self):
        self.assertEqual(try_number_from_string("text"), "text")
        self.assertEqual(try_number_from_string("23"), 23)
        self.assertEqual(try_number_from_string("2.3"), 2.3)

    def test_select_julia_executable(self):
        with TemporaryDirectory() as temp_dir:
            executable = Path(temp_dir, "julia.exe")
            executable.touch()
            line_edit = QLineEdit()
            parent_widget = QWidget()
            if sys.platform == "win32":
                with mock.patch("spinetoolbox.helpers.win32gui.GetOpenFileNameW") as mock_native_dialog:
                    mock_native_dialog.return_value = [str(executable)]
                    select_julia_executable(parent_widget, line_edit)
                    mock_native_dialog.assert_called()
            else:
                with mock.patch("spinetoolbox.helpers.QFileDialog.getOpenFileName", lambda *args: [str(executable)]):
                    select_julia_executable(None, line_edit)
            self.assertEqual(line_edit.text(), str(executable))
            line_edit.deleteLater()
            parent_widget.deleteLater()

    def test_select_julia_project(self):
        with TemporaryDirectory() as temp_dir:
            project_dir = Path(temp_dir, "project")
            project_dir.mkdir()
            with mock.patch("spinetoolbox.helpers.QFileDialog.getExistingDirectory", lambda *args: str(project_dir)):
                line_edit = QLineEdit()
                select_julia_project(None, line_edit)
                self.assertEqual(line_edit.text(), str(project_dir))
                line_edit.deleteLater()

    def test_select_python_interpreter(self):
        with TemporaryDirectory() as temp_dir:
            executable = Path(temp_dir, "python.exe")
            executable.touch()
            line_edit = QLineEdit()
            parent_widget = QWidget()
            if sys.platform == "win32":
                with mock.patch("spinetoolbox.helpers.win32gui.GetOpenFileNameW") as mock_native_dialog:
                    mock_native_dialog.return_value = [str(executable)]
                    select_python_interpreter(parent_widget, line_edit)
                    mock_native_dialog.assert_called()
            else:
                with mock.patch("spinetoolbox.helpers.QFileDialog.getOpenFileName", lambda *args: [str(executable)]):
                    select_python_interpreter(None, line_edit)
            self.assertEqual(line_edit.text(), str(executable))
            line_edit.deleteLater()
            parent_widget.deleteLater()

    def test_initial_dir_for_python_open_dialogs(self):
        with TemporaryDirectory() as temp_dir:
            executable = Path(temp_dir, "python.exe")
            executable.touch()
            line_edit = QLineEdit()
            line_edit.setText(str(executable))
            python_in_path = "some/legit/path/python.exe"
            line_edit.setPlaceholderText(python_in_path)
            parent_widget = QWidget()
            if sys.platform == "win32":
                with mock.patch("spinetoolbox.helpers.win32gui.GetOpenFileNameW") as mock_native_dialog:
                    mock_native_dialog.return_value = [str(executable)]
                    select_python_interpreter(parent_widget, line_edit)
                    # initial dir should be according to the text in line edit
                    self.assertEqual(mock_native_dialog.call_args[1]["File"], str(executable))
                    self.assertEqual(mock_native_dialog.call_args[1]["InitialDir"], home_dir())
                    with (
                        mock.patch("spinetoolbox.helpers.os.path.exists") as mock_exists,
                        mock.patch("spinetoolbox.helpers.os.path.abspath") as mock_abspath,
                    ):
                        mock_exists.return_value = True
                        mock_abspath.return_value = python_in_path
                        line_edit.clear()
                        select_python_interpreter(parent_widget, line_edit)
                        mock_exists.assert_called()
                        mock_abspath.assert_called()
                        # initial dir should be according to the placeholder text in line edit
                        self.assertEqual(mock_native_dialog.call_args[1]["File"], python_in_path)
                        self.assertEqual(mock_native_dialog.call_args[1]["InitialDir"], home_dir())
                    line_edit.clear()
                    line_edit.setPlaceholderText("")
                    select_python_interpreter(parent_widget, line_edit)
                    # initial dir should be the home dir
                    self.assertEqual(mock_native_dialog.call_args[1]["File"], "")
                    self.assertEqual(mock_native_dialog.call_args[1]["InitialDir"], home_dir())
            else:  # Linux et al.
                with mock.patch("spinetoolbox.helpers.QFileDialog.getOpenFileName") as mock_open_file_dialog:
                    mock_open_file_dialog.return_value = [str(executable)]
                    select_python_interpreter(None, line_edit)
                    # initial dir should be according to the text in line edit
                    mock_open_file_dialog.assert_called_with(None, "Select Python Interpreter", str(executable))
                    with (
                        mock.patch("spinetoolbox.helpers.os.path.exists") as mock_exists,
                        mock.patch("spinetoolbox.helpers.os.path.abspath") as mock_abspath,
                    ):
                        mock_exists.return_value = True
                        mock_abspath.return_value = python_in_path
                        line_edit.clear()
                        select_python_interpreter(None, line_edit)
                        mock_exists.assert_called()
                        mock_abspath.assert_called()
                        # initial dir should be according to the placeholder text in line edit
                        mock_open_file_dialog.assert_called_with(None, "Select Python Interpreter", python_in_path)
                    line_edit.clear()
                    line_edit.setPlaceholderText("")
                    select_python_interpreter(None, line_edit)
                    # initial dir should be the home dir
                    mock_open_file_dialog.assert_called_with(None, "Select Python Interpreter", home_dir())
            line_edit.deleteLater()
            parent_widget.deleteLater()

    def test_file_is_valid(self):
        with TemporaryDirectory() as temp_dir:
            file_path = Path(temp_dir, "file")
            file_path.touch()
            with mock.patch("spinetoolbox.helpers.QMessageBox"):
                self.assertTrue(file_is_valid(None, str(file_path), "Message title"))

    def test_dir_is_valid(self):
        with TemporaryDirectory() as temp_dir:
            with mock.patch("spinetoolbox.helpers.QMessageBox"):
                self.assertTrue(dir_is_valid(None, temp_dir, "Message title"))

    def test_unique_name(self):
        self.assertEqual(unique_name("Prefix", []), "Prefix (1)")
        self.assertEqual(unique_name("Prefix", ["aaa"]), "Prefix (1)")
        self.assertEqual(unique_name("Prefix", ["Prefix (1)"]), "Prefix (2)")
        self.assertEqual(unique_name("Prefix", ["Prefix (2)"]), "Prefix (1)")
        self.assertEqual(unique_name("Prefix (1)", []), "Prefix (2)")
        self.assertEqual(unique_name("Prefix (1)", ["Prefix"]), "Prefix (2)")
        self.assertEqual(unique_name("Prefix (1)", {"Prefix", "Prefix (1)", "Prefix (2)"}), "Prefix (3)")
        self.assertEqual(
            unique_name(
                "p (9)", {"p", "p (1)", "p (2)", "p (3)", "p (4)", "p (5)", "p (6)", "p (7)", "p (8)", "p (9)"}
            ),
            "p (10)",
        )
        self.assertEqual(
            unique_name(
                "p (9)",
                {"p", "p (1)", "p (2)", "p (3)", "p (4)", "p (5)", "p (6)", "p (7)", "p (8)", "p (9)", "p (10)"},
            ),
            "p (11)",
        )

    def test_merge_dicts_with_empty_source(self):
        target = {}
        merge_dicts({}, target)
        self.assertEqual(target, {})

    def test_merge_dicts(self):
        target = {"a": {"b": 1}}
        merge_dicts({"a": {"c": 2}}, target)
        self.assertEqual(target, {"a": {"b": 1, "c": 2}})

    def test_merge_dicts_when_source_contains_nested_dict_not_present_in_target(self):
        target = {"a": {"b": {"c": 2}}}
        merge_dicts({"a": {"d": 3}}, target)
        self.assertEqual(target, {"a": {"b": {"c": 2}, "d": 3}})

    def test_merge_dicts_when_source_overwrites_data_in_target(self):
        target = {"a": {"b": 1}}
        merge_dicts({"a": {"b": 2}}, target)
        self.assertEqual(target, {"a": {"b": 2}})


class TestFormatLogMessage:
    STAMP_PATTERN = re.compile(r"\[\d\d-\d\d-\d\d\d\d \d\d:\d\d:\d\d]")

    @pytest.mark.parametrize(
        "msg_type,expected_text_color",
        [("msg", None), ("msg_success", "#007a00"), ("msg_error", "#cc0000"), ("msg_warning", "#c38f06")],
    )
    def test_with_black_text(self, msg_type, expected_text_color, parent_widget):
        self._set_text_color(parent_widget, Qt.GlobalColor.black)
        self._assert(msg_type, "test msg", parent_widget, expected_text_color)

    @pytest.mark.parametrize(
        "msg_type,expected_text_color",
        [("msg", None), ("msg_success", "#00ff00"), ("msg_error", "#ff3333"), ("msg_warning", "#ffcc00")],
    )
    def test_with_white_text(self, msg_type, expected_text_color, parent_widget):
        self._set_text_color(parent_widget, Qt.GlobalColor.white)
        self._assert(msg_type, "test msg", parent_widget, expected_text_color)

    @staticmethod
    def _set_text_color(widget, color):
        palette = widget.palette()
        palette.setColor(QPalette.ColorRole.Text, color)
        widget.setPalette(palette)

    @staticmethod
    def _assert(message_type, message, widget, expected_color):
        formatted = format_log_message(message_type, message, widget)
        stamp_start = formatted.find("[")
        stamp_end = formatted.find("]")
        without_stamp = formatted[:stamp_start] + formatted[stamp_end + 1 :]
        stamp = formatted[stamp_start : stamp_end + 1]
        if expected_color is not None:
            color_tag = f"color:{expected_color};"
        else:
            color_tag = ""
        expected = f"<span style='{color_tag}white-space:pre-wrap;'> {message}</span>"
        assert without_stamp == expected
        assert TestFormatLogMessage.STAMP_PATTERN.match(stamp) is not None


@pytest.mark.parametrize("is_dark", [(True,), (False,)])
class TestLogMessageHtmlParser:
    @pytest.fixture
    def color(self, is_dark):
        return "#bb99ff" if is_dark else "#7755bb"

    def test_raw_text(self, is_dark):
        text = "Some text."
        parser = LogMessageHtmlParser(is_dark)
        parser.feed(text)
        assert parser.drain() == text

    def test_text_with_ignored_tag(self, is_dark):
        text = "This word is <b>bold</b>."
        parser = LogMessageHtmlParser(is_dark)
        parser.feed(text)
        assert parser.drain() == text

    def test_text_with_unstyled_a_tag(self, is_dark, color):
        text = "Link to <a href='http://example.com'>somewhere</a>."
        parser = LogMessageHtmlParser(is_dark)
        parser.feed(text)
        expected = f"Link to <a style='color:{color};' href='http://example.com'>somewhere</a>."
        assert parser.drain() == expected

    def test_styled_tag_is_replaced_by_color(self, is_dark, color):
        text = "Link to <a style='color:white;' href='http://example.com'>somewhere</a>."
        parser = LogMessageHtmlParser(is_dark)
        parser.feed(text)
        expected = f"Link to <a style='color:{color};' href='http://example.com'>somewhere</a>."
        assert parser.drain() == expected


class TestOrderKey:
    def test_order_key(self):
        assert ["Humphrey_Bogart"] == order_key("Humphrey_Bogart")
        assert ["Wes_", "000000001969", "_Anderson"] == order_key("Wes_1969_Anderson")
        assert ["\U0010ffff", "000000001899", "_Alfred-", "000000001980", "Hitchcock"] == order_key(
            "1899_Alfred-1980Hitchcock"
        )
        assert [] == order_key("")


class TestOrderKeyFromNames:
    def test_it_works(self):
        assert order_key_from_names([]) == []
        assert order_key_from_names(["c", "b", "a"]) == ["c", "b", "a"]
        assert order_key_from_names(["a", "23b", "c"]) == ["a", "000000000023", "b", "c"]
        assert order_key_from_names(["23a", "b", "c"]) == ["\U0010ffff", "000000000023", "a", "b", "c"]


class TestHTMLTagFilter(unittest.TestCase):
    def test_simple_log_line(self):
        tag_filter = HTMLTagFilter()
        tag_filter.feed("Very <b>important</b> notification!")
        self.assertEqual(tag_filter.drain(), "Very important notification!")

    def test_replaces_br_by_newline(self):
        tag_filter = HTMLTagFilter()
        tag_filter.feed("First line<br>second line")
        self.assertEqual(tag_filter.drain(), "First line\nsecond line")


class TestWrapRichText:
    def test_keeps_markup(self):
        assert wrap_rich_text("") == "<qt></qt>"
        assert wrap_rich_text("Type <b>float</b><br>length: 3") == "<qt>Type <b>float</b><br>length: 3</qt>"


class TestPlainToRich:
    def test_final_string_is_rich_text(self):
        assert plain_to_rich("") == "<qt></qt>"
        assert (
            plain_to_rich("Just a plain string making its way to rich.")
            == "<qt>Just a plain string making its way to rich.</qt>"
        )

    def test_line_breaks_become_br(self):
        assert plain_to_rich("Summary.\n- first\n- second") == "<qt>Summary.<br>- first<br>- second</qt>"
        assert plain_to_rich("Windows\r\nline breaks") == "<qt>Windows<br>line breaks</qt>"
        assert plain_to_rich("Empty line\n\nbetween") == "<qt>Empty line<br><br>between</qt>"

    def test_markup_characters_are_escaped(self):
        assert plain_to_rich("x < 5 & y > 2") == "<qt>x &lt; 5 &amp; y &gt; 2</qt>"
        assert plain_to_rich("<b>not bold</b>") == "<qt>&lt;b&gt;not bold&lt;/b&gt;</qt>"
        assert plain_to_rich('"quoted"') == '<qt>"quoted"</qt>'


class TestListToRichText:
    def test_makes_rich_text(self):
        assert list_to_rich_text([]) == "<qt></qt>"
        assert list_to_rich_text(["single"]) == "<qt>single</qt>"
        assert list_to_rich_text(["first", "second"]) == "<qt>first<br>second</qt>"

    def test_items_are_escaped(self):
        assert list_to_rich_text(["a < b", "c & d"]) == "<qt>a &lt; b<br>c &amp; d</qt>"


class TestPlainToToolTip:
    def test_makes_tool_tips(self):
        assert plain_to_tool_tip(None) is None
        assert plain_to_tool_tip("") is None
        assert plain_to_tool_tip("Is not None.") == plain_to_rich("Is not None.")

    def test_multi_line_description(self):
        assert plain_to_tool_tip("Capacity [MW].\n- must be >= 0") == "<qt>Capacity [MW].<br>- must be &gt;= 0</qt>"


def _rendered_blocks(rich_text: str) -> list[tuple[str, bool, list[tuple[str, QTextCharFormat]]]]:
    """Returns the text, list membership and formatted fragments of each block of rendered rich text."""
    document = QTextDocument()
    try:
        document.setHtml(rich_text)
        blocks = []
        block = document.begin()
        while block.isValid():
            fragments = []
            iterator = block.begin()
            while not iterator.atEnd():
                fragment = iterator.fragment()
                fragments.append((fragment.text(), fragment.charFormat()))
                iterator += 1
            blocks.append((block.text(), block.textList() is not None, fragments))
            block = block.next()
        return blocks
    finally:
        document.deleteLater()


def _block_texts(rich_text: str) -> list[tuple[str, bool]]:
    return [(text, is_list_item) for text, is_list_item, _ in _rendered_blocks(rich_text)]


def _fragment_format(rich_text: str, fragment_text: str) -> QTextCharFormat:
    for _, _, fragments in _rendered_blocks(rich_text):
        for text, char_format in fragments:
            if text == fragment_text:
                return char_format
    raise AssertionError(f"no fragment {fragment_text!r}")


def _is_code(char_format: QTextCharFormat) -> bool:
    # Qt's Markdown importer sets code spans in the system's fixed-pitch font, e.g. Courier New on Windows.
    code_families = {"monospace", QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont).family()}
    return char_format.fontFixedPitch() or not code_families.isdisjoint(char_format.fontFamilies() or [])


def _is_bold(char_format: QTextCharFormat) -> bool:
    return char_format.fontWeight() == QFont.Weight.Bold


class TestMarkdownToRich:
    def test_result_is_rich_text(self, application):
        assert markdown_to_rich("Single line.").startswith("<qt>")
        assert markdown_to_rich("Single line.").endswith("</qt>")

    def test_flextool_style_description(self, application):
        description = (
            "[MW] Flow capacity of one storage unit.\n"
            "- Works only if `number_of_existing_storages` is **constant**.\n"
            "- Constant, period or time."
        )
        rich_text = markdown_to_rich(description)
        assert _block_texts(rich_text) == [
            ("[MW] Flow capacity of one storage unit.", False),
            ("Works only if number_of_existing_storages is constant.", True),
            ("Constant, period or time.", True),
        ]
        assert _is_code(_fragment_format(rich_text, "number_of_existing_storages"))
        assert _is_bold(_fragment_format(rich_text, "constant"))
        assert not _is_bold(_fragment_format(rich_text, "Works only if "))

    def test_underscores_inside_words_are_not_emphasis(self, application):
        rich_text = markdown_to_rich("Multiplied by unit_size_flow.")
        assert _block_texts(rich_text) == [("Multiplied by unit_size_flow.", False)]
        assert not _fragment_format(rich_text, "Multiplied by unit_size_flow.").fontItalic()

    def test_single_line_breaks_are_kept(self, application):
        assert _block_texts(markdown_to_rich("First line\nsecond line")) == [("First line\u2028second line", False)]
        assert _block_texts(markdown_to_rich("Windows\r\nline breaks")) == [("Windows\u2028line breaks", False)]

    def test_line_break_inside_list_item_is_kept(self, application):
        assert _block_texts(markdown_to_rich("- first\ncontinued\n- second")) == [
            ("first\u2028continued", True),
            ("second", True),
        ]

    def test_blank_line_separates_paragraphs(self, application):
        assert _block_texts(markdown_to_rich("First.\n\nSecond.\n  \nThird.")) == [
            ("First.", False),
            ("Second.", False),
            ("Third.", False),
        ]

    def test_markup_characters_are_shown_as_written(self, application):
        text = "x < 5 & <b>y</b> > 2"
        rich_text = markdown_to_rich(text)
        assert _block_texts(rich_text) == [(text, False)]
        assert not _is_bold(_fragment_format(rich_text, text))


class TestDescriptionToToolTip:
    def test_makes_tool_tips(self, application):
        assert description_to_tool_tip(None) is None
        assert description_to_tool_tip("") is None
        assert description_to_tool_tip("Is **bold**.") == markdown_to_rich("Is **bold**.")


class TestAddKeyboardShortcutToToolTip(TestCaseWithQApplication):
    def test_tool_tip_remains_unchanged_without_shortcut(self):
        with q_object(QAction()) as action:
            text = "<html><head /><body><p>A useful action</p></body></html>"
            action.setToolTip(text)
            add_keyboard_shortcut_to_tool_tip(action)
            self.assertEqual(action.toolTip(), text)

    def test_shortcut_get_added_to_html_tool_tip(self):
        with q_object(QAction()) as action:
            text = "<html><head /><body><p>A useful action</p></body></html>"
            action.setToolTip(text)
            action.setShortcut(QKeySequence("g"))
            add_keyboard_shortcut_to_tool_tip(action)
            self.assertEqual(action.toolTip(), "<qt><p>A useful action</p><p><em>G</em></p></qt>")

    def test_shortcut_get_added_to_plain_text_tool_tip(self):
        with q_object(QAction()) as action:
            text = "A useful action"
            action.setToolTip(text)
            action.setShortcut(QKeySequence("g"))
            add_keyboard_shortcut_to_tool_tip(action)
            self.assertEqual(action.toolTip(), "<qt><p>A useful action</p><p><em>G</em></p></qt>")

    def test_html_formatting_within_tool_tip_is_preserved(self):
        with q_object(QAction()) as action:
            text = "<html><head /><body><p>A <b>useful</b> action</p></body></html>"
            action.setToolTip(text)
            action.setShortcut(QKeySequence("g"))
            add_keyboard_shortcut_to_tool_tip(action)
            self.assertEqual(action.toolTip(), "<qt><p>A <b>useful</b> action</p><p><em>G</em></p></qt>")


class TestAddKeyboardShortcutsToActionToolTips(TestCaseWithQApplication):
    def test_ui_without_actions_works(self):
        class Ui:
            no_action = object()

        ui = Ui()
        add_keyboard_shortcuts_to_action_tool_tips(ui)

    def test_ui_with_action_without_shortscuts_leaves_tool_tips_as_is(self):
        class Ui:
            no_action = object()
            action = None

        ui = Ui()
        with q_object(QAction()) as action:
            action.setToolTip("A highly useful thing")
            ui.action = action
            add_keyboard_shortcuts_to_action_tool_tips(ui)
            self.assertEqual(action.toolTip(), "A highly useful thing")

    def test_shortcut_gets_appended_to_tool_tip(self):
        class Ui:
            no_action = object()
            action = None

        ui = Ui()
        with q_object(QAction()) as action:
            action.setToolTip("A highly useful thing")
            action.setShortcut(QKeySequence("w"))
            ui.action = action
            add_keyboard_shortcuts_to_action_tool_tips(ui)
            self.assertEqual(action.toolTip(), "<qt><p>A highly useful thing</p><p><em>W</em></p></qt>")


class TestDisconnect(TestCaseWithQApplication):
    def test_disconnects_signal(self):
        class Signaller(QObject):
            trigger = Signal()

        with q_object(Signaller()) as signaller:
            with signal_waiter(signaller.trigger, timeout=1) as receiver:
                signaller.trigger.emit()
                receiver.wait()
                self.assertTrue(receiver.triggered)

        with q_object(Signaller()) as signaller:
            with signal_waiter(signaller.trigger, timeout=0.1) as receiver:
                with disconnect(signaller.trigger, receiver.trigger):
                    signaller.trigger.emit()
                    with self.assertRaisesRegex(RuntimeError, "timeout exceeded"):
                        receiver.wait()
                self.assertFalse(receiver.triggered)
                signaller.trigger.emit()
                receiver.wait()
                self.assertTrue(receiver.triggered)


class TestDisplayByteSize:
    def test_correctness(self):
        assert display_byte_size(0) == (0, "B")
        assert display_byte_size(23) == (23, "B")
        assert display_byte_size(1000) == (1.0, "kB")
        assert display_byte_size(3444555) == (3.4, "MB")
        assert display_byte_size(999100000000) == (999.1, "GB")


class TestNormcaseDatabaseUrlPath:
    def test_correctness(self):
        assert normcase_database_url_path("mysql://example.com/Path/MY_DB") == "mysql://example.com/Path/MY_DB"
        assert normcase_database_url_path("sqlite://") == "sqlite://"
        if sys.platform == "win32":
            assert (
                normcase_database_url_path("sqlite:///C:/Users/SansSerif/in.sqlite")
                == "sqlite:///c:/users/sansserif/in.sqlite"
            )
        else:
            assert (
                normcase_database_url_path("sqlite:////home/SansSerif/in.sqlite")
                == "sqlite:////home/SansSerif/in.sqlite"
            )


class TestParameterIdentifier:
    def test_correctness(self):
        parts = DB_ITEM_SEPARATOR.join(("a", "b"))
        assert (
            parameter_identifier("db", "my class", ["a", "b"], "par", "alt") == f"db - my class - {parts} - par - alt"
        )
        assert parameter_identifier(None, "my class", ["a", "b"], "par", "alt") == f"my class - {parts} - par - alt"
        assert parameter_identifier("db", None, ["a"], "par", "alt") == f"db - a - par - alt"
        assert parameter_identifier("db", "my class", None, "par", "alt") == f"db - my class - par - alt"
        assert parameter_identifier("db", "my class", ["a", "b"], "par", None) == f"db - my class - {parts} - par"


class TestSelectDirectoryWithDialog:
    def test_uses_default_path_when_line_edit_is_empty(self, application):
        default_path = Path(__file__).parent
        selected_path = Path(sys.executable).parent
        with q_object(QLineEdit()) as line_edit:
            with mock.patch("spinetoolbox.helpers.QFileDialog.getExistingDirectory") as mock_dialog:
                mock_dialog.return_value = selected_path.as_posix()  # The dialog returns a POSIX path even on Windows.
                select_directory_with_dialog(line_edit, "Select test directory", line_edit, str(default_path))
                mock_dialog.assert_called_once_with(line_edit, "Select test directory", str(default_path))
            assert line_edit.text() == str(selected_path)

    def test_uses_path_from_line_edit(self, application, tmp_path):
        default_path = Path(__file__).parent
        selected_path = Path(sys.executable).parent
        with q_object(QLineEdit()) as line_edit:
            line_edit.setText(str(tmp_path))
            with mock.patch("spinetoolbox.helpers.QFileDialog.getExistingDirectory") as mock_dialog:
                mock_dialog.return_value = selected_path.as_posix()  # The dialog returns a POSIX path even on Windows.
                select_directory_with_dialog(line_edit, "Select test directory", line_edit, str(default_path))
                mock_dialog.assert_called_once_with(line_edit, "Select test directory", str(tmp_path))
            assert line_edit.text() == str(selected_path)

    def test_line_edit_is_not_modified_when_dialog_is_cancelled(self, application):
        default_path = Path(__file__).parent
        current_path = Path(sys.executable).parent
        with q_object(QLineEdit()) as line_edit:
            line_edit.setText(str(current_path))
            with mock.patch("spinetoolbox.helpers.QFileDialog.getExistingDirectory") as mock_dialog:
                mock_dialog.return_value = ""
                select_directory_with_dialog(line_edit, "Select test directory", line_edit, str(default_path))
                mock_dialog.assert_called_once_with(line_edit, "Select test directory", str(current_path))
            assert line_edit.text() == str(current_path)


class TestFindSectionInTableModelHeader:
    def test_find_section(self):
        with q_object(QStandardItemModel()) as model:
            model.setHorizontalHeaderLabels(["a", "b", "c"])
            assert find_section_in_table_model_header("b", model) == 1

    def test_find_vertical_section(self):
        with q_object(QStandardItemModel()) as model:
            model.setHorizontalHeaderLabels(["a"])
            for row in range(3):
                model.appendRow(QStandardItem(str(row + 1)))
            model.setVerticalHeaderLabels(["first row", "middle row", "last row"])
            assert find_section_in_table_model_header("middle row", model, Qt.Orientation.Vertical) == 1

    def test_not_finding_section_raises(self):
        with q_object(QStandardItemModel()) as model:
            model.setHorizontalHeaderLabels(["a", "b", "c"])
            with pytest.raises(ValueError, match="^d not found in header$"):
                find_section_in_table_model_header("d", model)


class TestRecentProjects:
    def test_update_recent_projects(self, qsettings_file):
        # Test add first project
        update_recent_projects(qsettings_file, "ProjectA", "C:/Projects/A")
        recents = qsettings_file.value("appSettings/recentProjects")
        assert recents == "ProjectA<>C:/Projects/A"
        # Add second and check that it goes to the front
        update_recent_projects(qsettings_file, "ProjectB", "C:/Projects/B")
        recents = qsettings_file.value("appSettings/recentProjects")
        assert recents.split("\n") == ["ProjectB<>C:/Projects/B", "ProjectA<>C:/Projects/A"]
        # Test duplicate is not created, but it's moved to the front
        update_recent_projects(qsettings_file, "ProjectC", "C:/Projects/C")
        update_recent_projects(qsettings_file, "ProjectA", "C:/Projects/A")
        recents = qsettings_file.value("appSettings/recentProjects")
        assert recents.split("\n") == ["ProjectA<>C:/Projects/A", "ProjectC<>C:/Projects/C", "ProjectB<>C:/Projects/B"]

    def test_recent_projects_limited_to_twenty(self, qsettings_file):
        for i in range(21):
            update_recent_projects(qsettings_file, f"Project{i}", f"C:/Projects/{i}")
        recents = qsettings_file.value("appSettings/recentProjects")
        items = recents.split("\n")
        assert len(items) == 20
        assert items[0] == "Project20<>C:/Projects/20"
        assert "Project0<>C:/Projects/0" not in items

    def test_clear_recent_projects(self, application, parent_widget, qsettings_file):
        update_recent_projects(qsettings_file, "ProjectB", "C:/Projects/B")
        update_recent_projects(qsettings_file, "ProjectA", "C:/Projects/A")
        recents = qsettings_file.value("appSettings/recentProjects")
        assert recents.split("\n") == ["ProjectA<>C:/Projects/A", "ProjectB<>C:/Projects/B"]
        with mock.patch(
            "spinetoolbox.helpers.QMessageBox.exec", return_value=QMessageBox.StandardButton.No
        ) as mock_exec1:
            clear_recent_projects(parent_widget, qsettings_file)
            mock_exec1.assert_called()
            recents = qsettings_file.value("appSettings/recentProjects")
            assert recents.split("\n") == ["ProjectA<>C:/Projects/A", "ProjectB<>C:/Projects/B"]
        with mock.patch(
            "spinetoolbox.helpers.QMessageBox.exec", return_value=QMessageBox.StandardButton.Yes
        ) as mock_exec2:
            clear_recent_projects(parent_widget, qsettings_file)
            mock_exec2.assert_called()
            assert qsettings_file.value("appSettings/recentProjects") is None
            assert qsettings_file.value("appSettings/recentProjectStorages") is None

    def test_remove_path_from_recent_projects(self, qsettings_file):
        update_recent_projects(qsettings_file, "ProjectC", "C:/Projects/C")
        update_recent_projects(qsettings_file, "ProjectB", "C:/Projects/B")
        update_recent_projects(qsettings_file, "ProjectA", "C:/Projects/A")
        remove_path_from_recent_projects(qsettings_file, "C:/Projects/B")
        recents = qsettings_file.value("appSettings/recentProjects")
        assert recents.split("\n") == ["ProjectA<>C:/Projects/A", "ProjectC<>C:/Projects/C"]

    def test_remove_nonexistent_path_from_recent_projects(self, qsettings_file):
        update_recent_projects(qsettings_file, "ProjectB", "C:/Projects/B")
        update_recent_projects(qsettings_file, "ProjectA", "C:/Projects/A")
        remove_path_from_recent_projects(qsettings_file, "C:/Projects/DoesNotExist")
        recents = qsettings_file.value("appSettings/recentProjects")
        assert recents.split("\n") == ["ProjectA<>C:/Projects/A", "ProjectB<>C:/Projects/B"]


def test_make_icon_toolbar_ss_makes_disabled_labels_translucent_window_text(restore_app_palette):
    palette = QApplication.palette()
    palette.setColor(QPalette.ColorRole.WindowText, QColor(10, 20, 30))
    QApplication.setPalette(palette)
    assert "QToolButton:disabled{color: #990a141e;}" in make_icon_toolbar_ss(QColor(240, 240, 240))
