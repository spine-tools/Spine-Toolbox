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

"""Unit tests for :class:`AlternativeModel`."""

import pickle
from unittest.mock import MagicMock, patch
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from spinetoolbox.helpers import markdown_to_rich
from spinetoolbox.spine_db_editor.mvcmodels import mime_types
from spinetoolbox.spine_db_editor.mvcmodels.alternative_model import AlternativeModel
from spinetoolbox.spine_db_editor.widgets.spine_db_editor import SpineDBEditor
from tests.mock_helpers import MockSpineDBManager, TestCaseWithQApplication, model_data_to_dict


class TestAlternativeModel(TestCaseWithQApplication):
    db_codename = "alternative_model_test_db"

    def setUp(self):
        app_settings = MagicMock()
        logger = MagicMock()
        self._db_mngr = MockSpineDBManager(app_settings, None)
        self._db_map = self._db_mngr.get_db_map("sqlite://", logger, create=True)
        self._db_mngr.name_registry.register(self._db_map.sa_url, self.db_codename)
        with patch("spinetoolbox.spine_db_editor.widgets.spine_db_editor.SpineDBEditor.restore_ui"):
            self._db_editor = SpineDBEditor(self._db_mngr)

    def tearDown(self):
        with (
            patch("spinetoolbox.spine_db_editor.widgets.spine_db_editor.SpineDBEditor.save_window_state"),
            patch("spinetoolbox.spine_db_editor.widgets.spine_db_editor.QMessageBox"),
        ):
            self._db_editor.close()
        self._db_mngr.close_all_sessions()
        while not self._db_map.closed:
            QApplication.processEvents()
        self._db_mngr.clean_up()
        self._db_editor.deleteLater()

    def test_initial_state(self):
        model = AlternativeModel(self._db_editor, self._db_mngr, self._db_map)
        model.build_tree()
        data = model_data_to_dict(model)
        expected = [[{self.db_codename: [["Type new alternative name here...", ""]]}, None]]
        self.assertEqual(data, expected)

    def test_add_alternatives(self):
        model = AlternativeModel(self._db_editor, self._db_mngr, self._db_map)
        model.build_tree()
        _fetch_all_recursively(model)
        self._db_mngr.add_items("alternative", {self._db_map: [{"name": "alternative_1"}]})
        data = model_data_to_dict(model)
        expected = [
            [
                {
                    self.db_codename: [
                        ["Base", "Base alternative"],
                        ["alternative_1", ""],
                        ["Type new alternative name here...", ""],
                    ]
                },
                None,
            ]
        ]
        self.assertEqual(data, expected)

    def test_update_alternatives(self):
        model = AlternativeModel(self._db_editor, self._db_mngr, self._db_map)
        model.build_tree()
        _fetch_all_recursively(model)
        self._db_mngr.add_items("alternative", {self._db_map: [{"name": "alternative_1"}]})
        alternative_id = self._db_map.alternative(name="alternative_1")["id"]
        self._db_mngr.update_items("alternative", {self._db_map: [{"id": alternative_id, "name": "renamed"}]})
        data = model_data_to_dict(model)
        expected = [
            [
                {
                    self.db_codename: [
                        ["Base", "Base alternative"],
                        ["renamed", ""],
                        ["Type new alternative name here...", ""],
                    ]
                },
                None,
            ]
        ]
        self.assertEqual(data, expected)

    def test_remove_alternatives(self):
        model = AlternativeModel(self._db_editor, self._db_mngr, self._db_map)
        model.build_tree()
        _fetch_all_recursively(model)
        self._db_mngr.add_items("alternative", {self._db_map: [{"name": "alternative_1"}]})
        alternative_id = self._db_map.alternative(name="alternative_1")["id"]
        self._db_mngr.remove_items({self._db_map: {"alternative": {alternative_id}}})
        data = model_data_to_dict(model)
        expected = [
            [{self.db_codename: [["Base", "Base alternative"], ["Type new alternative name here...", ""]]}, None]
        ]
        self.assertEqual(data, expected)

    def test_description_column_tool_tip_renders_markdown(self):
        description = "Prices from `2030`.\n- **high** demand\n- low wind"
        self._db_mngr.add_items("alternative", {self._db_map: [{"name": "future", "description": description}]})
        model = AlternativeModel(self._db_editor, self._db_mngr, self._db_map)
        model.build_tree()
        _fetch_all_recursively(model)
        root_index = model.index(0, 0)
        self.assertEqual(model.index(1, 0, root_index).data(), "future")
        tool_tip = model.index(1, 1, root_index).data(Qt.ItemDataRole.ToolTipRole)
        self.assertEqual(tool_tip, markdown_to_rich(description))
        self.assertIn("<li", tool_tip)
        self.assertEqual(
            model.index(1, 0, root_index).data(Qt.ItemDataRole.ToolTipRole),
            "<p>Drag this item on a <b>scenario</b> item in Scenario tree to add it to that scenario.</p>",
        )
        placeholder_row = model.rowCount(root_index) - 1
        self.assertEqual(model.index(placeholder_row, 0, root_index).data(), "Type new alternative name here...")
        self.assertIsNone(model.index(placeholder_row, 1, root_index).data(Qt.ItemDataRole.ToolTipRole))

    def test_mimeData(self):
        model = AlternativeModel(self._db_editor, self._db_mngr, self._db_map)
        model.build_tree()
        _fetch_all_recursively(model)
        root_index = model.index(0, 0)
        alternative_index = model.index(0, 0, root_index)
        description_index = model.index(0, 1, root_index)
        mime_data = model.mimeData([alternative_index, description_index])
        self.assertTrue(mime_data.hasText())
        self.assertEqual(mime_data.text(), "Base\tBase alternative\r\n")
        self.assertTrue(mime_data.hasFormat(mime_types.ALTERNATIVE_DATA))
        alternative_data = pickle.loads(mime_data.data(mime_types.ALTERNATIVE_DATA).data())
        self.assertEqual(alternative_data, {self._db_mngr.db_map_key(self._db_map): ["Base"]})


class TestAlternativeModelWithTwoDatabases:
    def test_paste_alternative_mime_data(self, db_map_generator, db_mngr, db_editor):
        db_map1 = db_map_generator()
        db_map2 = db_map_generator()
        db_mngr.add_items("alternative", {db_map1: [{"name": "my_alternative", "description": "My test alternative"}]})
        model = AlternativeModel(db_editor, db_mngr, db_map1, db_map2)
        model.build_tree()
        _fetch_all_recursively(model)
        root_index = model.index(0, 0)
        source_index = model.index(1, 0, root_index)
        assert source_index.data() == "my_alternative"
        mime_data = model.mimeData([source_index])
        target_index = model.index(1, 0)
        assert target_index.data() == "TestAlternativeModelWithTwoDatabases_db_2"
        target_item = model.item_from_index(target_index)
        model.paste_alternative_mime_data(mime_data, target_item)
        _fetch_all_recursively(model)
        data = model_data_to_dict(model)
        expected = [
            [
                {
                    "TestAlternativeModelWithTwoDatabases_db_1": [
                        ["Base", "Base alternative"],
                        ["my_alternative", "My test alternative"],
                        ["Type new alternative name here...", ""],
                    ]
                },
                None,
            ],
            [
                {
                    "TestAlternativeModelWithTwoDatabases_db_2": [
                        ["Base", "Base alternative"],
                        ["my_alternative", "My test alternative"],
                        ["Type new alternative name here...", ""],
                    ]
                },
                None,
            ],
        ]
        assert data == expected


def _fetch_all_recursively(model):
    for item in model.visit_all():
        while item.can_fetch_more():
            item.fetch_more()
            QApplication.processEvents()
