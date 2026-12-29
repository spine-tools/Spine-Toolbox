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

"""Unit tests for the plotting module."""

from collections.abc import Iterator
from contextlib import contextmanager
import hashlib
from itertools import chain
import json
from typing import cast
from unittest.mock import patch
import numpy
import pandas as pd
from PySide6.QtCore import QItemSelectionModel, QModelIndex, QObject
from PySide6.QtWidgets import QApplication
import pytest
from spinedb_api import (
    Array,
    DateTime,
    Map,
    TimePattern,
    TimeSeriesFixedResolution,
    TimeSeriesVariableResolution,
    to_database,
)
from spinetoolbox.plotting import (
    CUSTOM_MODELS,
    PlottingError,
    _flatten,
    check_columns,
    check_shapes,
    get_ranges,
    get_resource,
    get_variants,
    is_sequence,
    pad_num,
    parse_time,
    plot_data,
    plot_pivot_table_selection,
    squeeze_df,
)
from spinetoolbox.widgets.plot_widget import PlotWidget
from tests.mock_helpers import TestCaseWithQApplication


@pytest.mark.parametrize(
    "data,seq",
    [
        (["P1", "P01", "P314", "P001"], [1, 1, 314, 1]),
        (["T1", "T01", "t314", "t001"], [1, 1, 314, 1]),
    ],
)
@pytest.mark.parametrize("col_t", [object, pd.StringDtype(na_value=pd.NA)])
def test_parse_sequence_patterns(col_t: type, data: list[str], seq: list[str]):
    df = pd.DataFrame(data, columns=["col"], dtype=col_t)
    res = parse_time(df)
    assert res.col.tolist() == seq


@pytest.mark.parametrize(
    "col1,col2,col3,col4,scols,expected_common",
    [
        (["a"], ["aa"], ["foo", "bar"], [1, 2], 2, {"a": "a", "b": "aa"}),
        (["a"], ["aa"], ["foo", "bar", "baz"], [1, pd.NA, 3], 2, {"a": "a", "b": "aa"}),
        (["a"], ["aa"], ["foo", "bar", "baz"], [1, 2, 2], 2, {"a": "a", "b": "aa"}),
        (["a"], ["aa"], ["foo", "bar", "bar"], [1, 2, 2], 2, {"a": "a", "b": "aa"}),
        (["a"], ["aa"], ["foo"], [2.3], 0, {}),
    ],
)
def test_squeeze_df(col1: list, col2: list, col3: list, col4: list, scols: int, expected_common: dict[str, str]):
    rows = len(col4)
    df = pd.DataFrame({"a": col1 * rows, "b": col2 * rows, "label": col3, "value": col4})
    expect = df.loc[:, df.columns[scols:]]
    res, common = squeeze_df(df)
    assert pd.testing.assert_frame_equal(res, expect) is None
    assert common == expected_common


@pytest.mark.parametrize(
    "data,match_",
    [
        (
            [
                {"a": ["foo", "bar"], "value": [1, 2]},
                {"a": ["foo", "bar"], "value": [1, 2]},
            ],
            True,
        ),
        (
            [
                {"a": [1, 2], "value": [2.71, 3.14]},
                {"a": [1, 2], "value": [3, 4]},
            ],
            False,  # type mismatch
        ),
        (
            [
                {"a": [1, 2], "value": [2.71, 3.14]},
                {"a": [1, 2], "value": [1.11, 0.0]},
            ],
            True,
        ),
        (
            [
                {"a": [1, 2], "value": [2.71, 3.14]},
                {"b": [1, 2], "value": [1.11, 0.0]},
            ],
            False,  # column name mismatch
        ),
        (
            [
                {"col_1": ["A", "A"], "col_2": ["foo", "bar"], "value": [2.3, .32]},
                {"col_1": ["foo",  "bar"], "value": [-2.3, -3.2]},
            ],
            False,
        )
    ],
)
def test_check_columns(data: dict[str, list], match_: bool):
    dfs = [pd.DataFrame(d) for d in data]
    assert match_ == check_columns(dfs)
    if not match_:
        with pytest.raises(PlottingError):
            check_columns(dfs, _raise=True)


@pytest.mark.parametrize(
    "data,match_",
    [
        (
            [
                {"a": ["foo", "bar"], "value": [1, 2]},
                {"a": ["foo", "bar"], "value": [1, 2]},
            ],
            True,
        ),
        (
            [
                {"a": [1, 2, 3], "value": [2.71, 3.14, 1.11]},
                {"a": [1, 2], "value": [3, 4]},
            ],
            False,
        ),
    ],
)
def test_check_shapes(data: dict[str, list], match_: bool):
    dfs = [pd.DataFrame(d) for d in data]
    assert match_ == check_shapes(dfs)
    if not match_:
        with pytest.raises(PlottingError):
            check_shapes(dfs, _raise=True)


@pytest.mark.parametrize(
    "data,seq",
    [
        ([1, 2], True),  # integers
        (pd.date_range("2020-01-01", "2020-01-02", freq="1D"), True),  # dt
        (["foo", "bar"], False),  # string
        ([2.71, 3.14], False),  # float
    ],
)
def test_is_sequence(data, seq: bool):
    assert seq == is_sequence(pd.Series(data).dtype)


def test_variants():
    sdf = pd.DataFrame(
        {
            "a": ["foo", "foo", "bar", "bar"],
            "b": [1, 2, 1, 2],
            "value": [2.71, 3.14, 1.2, 3.2],
        }
    )
    nplots, seq_cols = get_variants(sdf)
    pd.testing.assert_frame_equal(nplots, pd.DataFrame({"a": ["foo", "bar"]}))
    pd.testing.assert_frame_equal(seq_cols, pd.DataFrame({"b": [1, 2]}))


@pytest.fixture
def values():
    ts = TimeSeriesVariableResolution(
        ["2020-01-01", "2020-01-02"], [1.0, 2.0], ignore_year=False, repeat=False, index_name="t"
    )
    m1 = Map(["x", "y"], [1.0, 2.0], index_name="index_2")
    m2 = Map(["z"], [3.0], index_name="index_2")
    return {
        "array": Array([1.0, 2.0, 3.0], index_name="value"),
        "time_pattern": TimePattern(["D1", "D2"], [1.0, 2.0], index_name="t"),
        "time_series": ts,
        "nested_map": Map(["a", "b"], [m1, m2], index_name="index_1"),
        "nested_map_of_ts": Map(["p"], [Map(["a", "b"], [ts, ts], index_name="index_1")], index_name="index_0"),
        "flat_map": Map(["a", "b"], [1.0, 2.0], index_name="index_1"),
        "map_of_ts": Map(["a"], [ts], index_name="index_1"),
        "map_of_array": Map(["a"], [Array([1.0, 2.0], index_name="i")], index_name="index_1"),
    }


@pytest.mark.parametrize(
    "key, expected_columns",
    [
        ("array", ["value"]),
        ("time_pattern", ["t", "value"]),
        ("time_series", ["t", "value"]),
        ("nested_map", ["index_1", "index_2", "value"]),
        ("nested_map_of_ts", ["index_0", "index_1", "t", "value"]),
        ("flat_map", ["index_1", "value"]),
        ("map_of_ts", ["index_1", "t", "value"]),
    ],
)
def test_columns(values, key, expected_columns):
    columns, _ = _flatten(values[key], top=True, drop_array_index=True)
    assert columns == expected_columns


@pytest.mark.parametrize(
    "key, expected_shape",
    [
        ("array", (3, 1)),
        ("time_pattern", (2, 2)),
        ("time_series", (2, 2)),
        ("nested_map", (3, 3)),
        ("nested_map_of_ts", (4, 4)),
        ("flat_map", (2, 2)),
        ("map_of_ts", (2, 3)),
    ],
)
def test_shape(values, key, expected_shape):
    _, rows = _flatten(values[key], top=True, drop_array_index=True)
    assert numpy.shape(rows) == expected_shape


@pytest.mark.parametrize(
    "key, expected",
    [
        ("nested_map", [["a", "x", 1.0], ["a", "y", 2.0], ["b", "z", 3.0]]),
        (
            "nested_map_of_ts",
            [
                ["p", "a", numpy.datetime64("2020-01-01"), 1.0],
                ["p", "a", numpy.datetime64("2020-01-02"), 2.0],
                ["p", "b", numpy.datetime64("2020-01-01"), 1.0],
                ["p", "b", numpy.datetime64("2020-01-02"), 2.0],
            ],
        ),
    ],
)
def test_nested_map_rows(values, key, expected):
    _, rows = _flatten(values[key], top=True, drop_array_index=True)
    assert rows == expected


def test_nested_array_keeps_index(values):
    """A nested array keeps its index so multi-element rows don't collapse."""
    cols, rows = _flatten(values["map_of_array"], top=True, drop_array_index=True)
    assert cols == ["index_1", "i", "value"]
    assert numpy.shape(rows) == (2, 3)


def test_drop_array_index_false():
    array = Array([1.0, 2.0, 3.0])  # default index name "i"
    cols, _ = _flatten(array, top=True, drop_array_index=False)
    assert cols == ["i", "value"]


def test_variants_multiple_sequence_columns():
    sdf = pd.DataFrame({"b": [1, 2], "c": [3, 4], "value": [2.71, 3.14]})
    with pytest.raises(PlottingError, match="multiple sequence columns"):
        get_variants(sdf)


def test_pad_num():
    assert pad_num(100) == 105.0
    assert pad_num(-100) == -95.0
    assert pad_num(0) == 0.0


def test_get_ranges():
    sdf = pd.DataFrame({"x": [0, 1, 2, 3], "value": [0.1, 0.5, 0.9, 1.5]})
    assert get_ranges(sdf, []) == ((0, 3), (0, 2))


def test_get_ranges_categorical():
    sdf = pd.DataFrame({"cat": [0, 0, 1, 1], "x": [0, 1, 2, 3], "value": [0.1, 0.5, 0.9, 1.5]})
    assert get_ranges(sdf, ["cat"]) == ((0, 3), (0, 2))


def test_get_resource():
    content = get_resource("download_action_cb.js")
    expected = open("spinetoolbox/plotting_resources/download_action_cb.js").read()
    assert content == expected


def test_precompiled_models_are_up_to_date():
    """The shipped precompiled models must match their source, or end users get stale code."""
    from bokeh.util.compiler import CustomModel

    compiled = json.loads(get_resource("compiled_models.json"))
    for model_cls in CUSTOM_MODELS:
        model = CustomModel(model_cls)
        source_hash = hashlib.sha256(model.implementation.code.encode("utf-8")).hexdigest()
        assert (
            compiled[model.full_name]["source_hash"] == source_hash
        ), f"{model.full_name} is stale; run bin/build_bokeh_resources.py"


def test_precompiled_models_do_not_need_nodejs(monkeypatch):
    from bokeh.util import compiler

    def _no_nodejs():
        raise RuntimeError("bokeh unexpectedly tried to use nodejs")

    monkeypatch.setattr(compiler, "_detect_nodejs", _no_nodejs)
    monkeypatch.setattr(compiler, "_nodejs", None)
    compiler._bundle_cache.clear()
    bundle = compiler.bundle_models(list(CUSTOM_MODELS))
    assert "register_models" in bundle


def plot_data_passthrough(dfs: list[pd.DataFrame], _ignored_widget) -> pd.DataFrame:
    return pd.concat(dfs, axis=0)


@contextmanager
def patched_pivot_table_selection(model, selection) -> Iterator[pd.DataFrame]:
    from spinetoolbox import plotting

    with patch.object(plotting, "plot_data", plot_data_passthrough):
        yield cast(pd.DataFrame, plot_pivot_table_selection(model, selection))


# TODO: still relevant, but needs refactoring. `plot_pivot_table_selection`
# still exists, but it now returns a Bokeh-based PlotWidget (`plot_data`
# writes `file_html(...)` and sets `plot_widget.dataframe`). These tests
# assert the old matplotlib API (`canvas.axes`, `canvas.legend_axes`,
# `lines[i].get_xdata(orig=True)`), which no longer exists. Rewrite assertions
# against the new Bokeh output (e.g. `plot_widget.dataframe` / rendered HTML),
# and re-check the `_fill_pivot`/`set_filter`/`set_plot_x_column` model helpers.
class TestPlotPivotTableSelection:
    @staticmethod
    def _add_object_parameter_values(values, db_map, db_mngr):
        db_mngr.add_items("entity_class", {db_map: [{"name": "class", "id": 1}]})
        db_mngr.add_items(
            "parameter_definition",
            {db_map: [{"entity_class_id": 1, "name": name, "id": i + 1} for i, name in enumerate(values)]},
        )
        object_count = max(len(x) for x in values.values())
        db_mngr.add_items(
            "entity", {db_map: [{"class_id": 1, "name": f"o{i + 1}", "id": i + 1} for i in range(object_count)]}
        )
        db_values = {name: list(map(to_database, value_list)) for name, value_list in values.items()}
        value_items = [
            {
                "entity_class_id": 1,
                "entity_id": (i + 1),
                "parameter_definition_id": param_i + 1,
                "alternative_id": 1,
                "type": type_,
                "value": db_value,
            }
            for param_i, values_and_types in enumerate(db_values.values())
            for i, (db_value, type_) in enumerate(values_and_types)
        ]
        db_mngr.add_items("parameter_value", {db_map: value_items})

    @staticmethod
    def _select_object_class_in_tree_view(db_editor):
        object_tree_model = db_editor.ui.treeView_entity.model()
        root_index = object_tree_model.index(0, 0)
        if object_tree_model.canFetchMore(root_index):
            object_tree_model.fetchMore(root_index)
        assert object_tree_model.rowCount(root_index) == 1
        class_index = object_tree_model.index(0, 0, root_index)
        refreshing_models = [db_editor.parameter_value_model, db_editor.parameter_definition_model]
        with multi_signal_waiter([model.layoutChanged for model in refreshing_models]) as at_filter_refresh:
            db_editor.ui.treeView_entity.selectionModel().setCurrentIndex(
                class_index, QItemSelectionModel.SelectionFlag.ClearAndSelect
            )
            at_filter_refresh.wait()

    def _fill_pivot(self, values, db_map, db_mngr, db_editor):
        self._add_object_parameter_values(values, db_map, db_mngr)
        assert db_editor.current_input_type == db_editor._PARAMETER_VALUE
        self._select_object_class_in_tree_view(db_editor)
        with patch.object(db_editor.ui.dockWidget_pivot_table, "isVisible") as mock_is_visible:
            mock_is_visible.return_value = True
            db_editor.do_reload_pivot_table()
        if db_editor.pivot_table_model.canFetchMore(QModelIndex()):
            db_editor.pivot_table_model.fetchMore(QModelIndex())
        model = db_editor.pivot_table_proxy
        object_count = max(len(x) for x in values.values())
        while model.rowCount() != 2 + object_count + 1:
            QApplication.processEvents()

    @staticmethod
    def _select_column(column, model):
        first_data_row = model.sourceModel().headerRowCount()
        data_rows_end = model.sourceModel().rowCount()
        return [model.index(row, column) for row in range(first_data_row, data_rows_end)]

    def test_common(self, db_map, db_mngr, db_editor):
        self._fill_pivot({"floats": [1.1, 1.2, 1.3]}, db_map, db_mngr, db_editor)
        model = db_editor.pivot_table_proxy
        selection = self._select_column(1, model)
        with patched_pivot_table_selection(model, selection) as df:
            schema_cols = ["database", "parameter_name", "object_name", "alternative_name"]
            numpy.testing.assert_array_equal(df.columns[:-1], schema_cols)

            single_val_cols = ["database", "alternative_name"]
            db_alt = df[single_val_cols].drop_duplicates().to_numpy()
            assert len(db_alt) == 1
            expected = ["TestPlotPivotTableSelection_db", "Base"]
            numpy.testing.assert_array_equal(db_alt[0], expected)
            numpy.testing.assert_array_equal(df["object_name"], ["o1", "o2", "o3"])

        plot_widget = plot_pivot_table_selection(model, selection)
        assert isinstance(plot_widget, PlotWidget)
        numpy.testing.assert_array_almost_equal(plot_widget.dataframe["value"], [1.1, 1.2, 1.3])

    @pytest.mark.parametrize(
        "typename, data",
        [
            ("floats", [1.1, 1.2, 1.3]),
            ("ints", [-3, -1, 2]),
            (
                "series",
                [
                    TimeSeriesVariableResolution(["2019-07-10T13:00", "2019-07-10T13:20"], [2.3, 5.0], False, False),
                    TimeSeriesFixedResolution("2019-07-10T13:00", "20m", [3.3, 4.0], False, False),
                    TimeSeriesVariableResolution(["2019-07-10T13:00", "2019-07-10T13:20"], [4.3, 3.0], False, False),
                ],
            ),
        ],
    )
    def test_arrays(self, typename: str, data: list, db_map, db_mngr, db_editor):
        self._fill_pivot({typename: data}, db_map, db_mngr, db_editor)
        model = db_editor.pivot_table_proxy
        selection = self._select_column(1, model)
        with patched_pivot_table_selection(model, selection) as df:
            param_name = df["parameter_name"].unique()
            assert len(param_name) == 1
            assert param_name == typename

        plot_widget = plot_pivot_table_selection(model, selection)
        df = plot_widget.dataframe
        if typename == "series":
            numpy.testing.assert_array_equal(df["t"], list(chain.from_iterable(i.indexes for i in data)))
            numpy.testing.assert_array_almost_equal(df["value"], list(chain.from_iterable(i.values for i in data)))
        else:
            numpy.testing.assert_array_almost_equal(df["value"], data)

    def test_row_filtering(self, db_map, db_mngr, db_editor):
        self._fill_pivot({"floats": [1.1, 1.2, 1.3]}, db_map, db_mngr, db_editor)
        model = db_editor.pivot_table_proxy
        id1 = db_map.get_entity_item(id=1)["id"]
        id3 = db_map.get_entity_item(id=3)["id"]
        model.set_filter("class", {(db_map, id1), (db_map, id3)})
        selection = self._select_column(1, model)
        with patched_pivot_table_selection(model, selection) as df:
            param_name = df["parameter_name"].unique()
            assert len(param_name) == 1
            assert param_name == ["floats"]
            assert list(df["alternative_name"]) == ["Base", "Base"]
            numpy.testing.assert_array_equal(df["object_name"], ["o1", "o3"])

        df = plot_pivot_table_selection(model, selection).dataframe
        numpy.testing.assert_array_almost_equal(df["value"], [1.1, 1.3])

    def test_column_filtering(self, db_map, db_mngr, db_editor):
        self._fill_pivot({"floats": [1.1, 1.2, 1.3], "ints": [-3, -1, 2]}, db_map, db_mngr, db_editor)
        model = db_editor.pivot_table_proxy
        p_id = db_map.get_parameter_definition_item(id=2)["id"]
        model.set_filter("parameter", {(db_map, p_id)})
        selection = self._select_column(1, model)
        with patched_pivot_table_selection(model, selection) as df:
            param_name = df["parameter_name"].unique()
            assert len(param_name) == 1
            assert param_name == ["ints"]
            assert list(df["alternative_name"]) == ["Base", "Base", "Base"]
            numpy.testing.assert_array_equal(df["object_name"], ["o1", "o2", "o3"])

        df = plot_pivot_table_selection(model, selection).dataframe
        numpy.testing.assert_array_almost_equal(df["value"], [-3, -1, 2])

    def test_multiple_columns_selected_plots_on_two_y_axes(self, db_map, db_mngr, db_editor):
        self._fill_pivot({"ints": [-3, -1, 2], "floats": [1.1, 1.2, 1.3]}, db_map, db_mngr, db_editor)
        model = db_editor.pivot_table_proxy
        selected_indexes = [model.index(row, column) for column in range(1, 3) for row in range(2, 5)]
        with patched_pivot_table_selection(model, selected_indexes) as df:
            param_names = df["parameter_name"].unique()
            assert len(param_names) == 2

        df = plot_pivot_table_selection(model, selected_indexes).dataframe
        for param_name, values in [("floats", [1.1, 1.2, 1.3]), ("ints", [-3, -1, 2])]:
            subset = df[df["parameter_name"] == param_name]
            numpy.testing.assert_array_almost_equal(subset["value"], values)

    def test_x_column(self, db_map, db_mngr, db_editor):
        self._fill_pivot({"a-ints": [-3, -1, 2], "b-floats": [1.1, 1.2, 1.3]}, db_map, db_mngr, db_editor)
        model = db_editor.pivot_table_proxy
        model.sourceModel().set_plot_x_column(2, True)
        selection = self._select_column(1, model)
        with patched_pivot_table_selection(model, selection) as df:
            param_name = df["parameter_name"].unique()
            assert len(param_name) == 1
            assert param_name == ["a-ints"]

        df = plot_pivot_table_selection(model, selection).dataframe
        numpy.testing.assert_array_almost_equal(df["value"], [-3, -1, 2])

    def test_hidden_x_column_should_disable_it(self, db_map, db_mngr, db_editor):
        self._fill_pivot({"a-ints": [-3, -1, 2], "b-floats": [1.1, 1.2, 1.3]}, db_map, db_mngr, db_editor)
        model = db_editor.pivot_table_proxy
        model.sourceModel().set_plot_x_column(2, True)
        p_id = db_map.get_parameter_definition_item(id=1)["id"]
        model.set_filter("parameter", {(db_map, p_id)})
        selection = self._select_column(1, model)
        with patched_pivot_table_selection(model, selection) as df:
            param_name = df["parameter_name"].unique()
            assert len(param_name) == 1
            assert param_name == ["a-ints"]

        df = plot_pivot_table_selection(model, selection).dataframe
        numpy.testing.assert_array_almost_equal(df["value"], [-3, -1, 2])

    @pytest.mark.parametrize(
        "typename, ncols, data",
        [
            ("maps", 2, [Map(["a", "b"], [-1.1, -2.2])]),
            (
                "nested_maps",
                3,
                [
                    Map(
                        ["a", "b"],
                        [
                            Map(
                                [DateTime("2020-11-13T11:00"), DateTime("2020-11-13T12:00")],
                                [-1.1, -2.2],
                                index_name="t",
                            ),
                            Map(
                                [DateTime("2020-11-13T11:00"), DateTime("2020-11-13T12:00")],
                                [-3.3, -4.4],
                                index_name="t",
                            ),
                        ],
                        index_name="x",
                    )
                ],
            ),
            (
                "nested_maps_w_ts",
                4,
                [
                    Map(
                        ["a", "b"],
                        [
                            Map(
                                ["p", "q"],
                                [
                                    TimeSeriesVariableResolution(
                                        ["2020-11-13T11:00", "2020-11-13T12:00"], [-1.1, -2.2], False, False
                                    ),
                                    TimeSeriesVariableResolution(
                                        ["2020-11-13T12:00", "2020-11-13T13:00"], [-3.3, -4.4], False, False
                                    ),
                                ],
                                index_name="j",
                            ),
                            Map(
                                ["p", "q"],
                                [
                                    TimeSeriesVariableResolution(
                                        ["2020-11-13T11:00", "2020-11-13T12:00"], [-5.5, -6.6], False, False
                                    ),
                                    TimeSeriesVariableResolution(
                                        ["2020-11-13T12:00", "2020-11-13T13:00"], [-7.7, -8.8], False, False
                                    ),
                                ],
                                index_name="j",
                            ),
                        ],
                        index_name="i",
                    )
                ],
            ),
        ],
    )
    def test_maps(self, typename: str, ncols: int, data: list, db_map, db_mngr, db_editor):
        """Test that a selection containing a single plain number gets plotted."""
        self._fill_pivot({typename: data}, db_map, db_mngr, db_editor)
        model = db_editor.pivot_table_proxy
        selection = [model.index(2, 1)]
        df = plot_pivot_table_selection(model, selection).dataframe
        _, rows = _flatten(data[0], top=True, drop_array_index=True)
        columns = [col for col in zip(*rows)]
        for n in range(ncols, 1, -1):
            numpy.testing.assert_array_equal(df.iloc[:, -n], columns[-n])
        numpy.testing.assert_array_almost_equal(df["value"], columns[-1])

    @pytest.mark.parametrize(
        "typename, data",
        [
            (
                "nested_maps_w_ts",
                [
                    Map(
                        ["a", "b"],
                        [
                            Map(
                                [DateTime("2020-11-13T11:00"), DateTime("2020-11-13T12:00")],
                                [
                                    TimeSeriesVariableResolution(
                                        ["2020-11-13T11:00", "2020-11-13T12:00"], [-1.1, -2.2], False, False
                                    ),
                                    TimeSeriesVariableResolution(
                                        ["2020-11-13T12:00", "2020-11-13T13:00"], [-3.3, -4.4], False, False
                                    ),
                                ],
                            ),
                            Map(
                                [DateTime("2020-11-13T11:00"), DateTime("2020-11-13T12:00")],
                                [
                                    TimeSeriesVariableResolution(
                                        ["2020-11-13T11:00", "2020-11-13T12:00"], [-5.5, -6.6], False, False
                                    ),
                                    TimeSeriesVariableResolution(
                                        ["2020-11-13T12:00", "2020-11-13T13:00"], [-7.7, -8.8], False, False
                                    ),
                                ],
                            ),
                        ],
                    )
                ],
            )
        ],
    )
    def test_deduplicate_columns(self, typename: str, data: list, db_map, db_mngr, db_editor):
        self._fill_pivot({typename: data}, db_map, db_mngr, db_editor)
        model = db_editor.pivot_table_proxy
        selection = [model.index(2, 1)]
        with patched_pivot_table_selection(model, selection) as df:
            numpy.testing.assert_array_equal(df.columns[-4:], ["x_0", "x_1", "t", "value"])


class TestPlotData(TestCaseWithQApplication):
    @staticmethod
    def _html(plot_widget) -> str:
        return plot_widget.html_path.read_text(encoding="utf8")

    def test_nothing_to_plot(self):
        plot_widget = plot_data([])
        assert plot_widget

    def test_single_plot(self):
        df = pd.DataFrame(
            {
                "index name": ["index_1", "index_1"],
                "x_index": [-11, -22],
                "y": [1.1, 2.2],
            }
        )
        plot_widget = plot_data([df])
        expected = pd.DataFrame({"x_index": [-11, -22], "y": [1.1, 2.2]})
        pd.testing.assert_frame_equal(plot_widget.dataframe, expected)
        html = self._html(plot_widget)
        self.assertIn("index name=index_1", html)
        self.assertIn("x_index", html)
        self.assertIn("y", html)

    def test_two_plots_with_shared_and_individual_indexes(self):
        df1 = pd.DataFrame(
            {
                "index name": ["index_1", "index_1"],
                "x_index": [-11, -22],
                "y": [1.1, 2.2],
            }
        )
        df2 = pd.DataFrame(
            {
                "index name": ["index_2", "index_2"],
                "x_index": [-11, -22],
                "y": [3.3, 4.4],
            }
        )
        plot_widget = plot_data([df1, df2])
        pd.testing.assert_frame_equal(plot_widget.dataframe, pd.concat([df1, df2], axis=0))

    def test_two_time_series_plots(self):
        t0 = numpy.datetime64("2022-11-18T16:00:00")
        t1 = numpy.datetime64("2022-11-18T17:00:00")
        df1 = pd.DataFrame({"index name": ["index_1", "index_1"], "time": [t0, t1], "y": [1.1, 2.2]})
        df2 = pd.DataFrame({"index name": ["index_2", "index_2"], "time": [t0, t1], "y": [3.3, 4.4]})
        plot_widget = plot_data([df1, df2])
        pd.testing.assert_frame_equal(plot_widget.dataframe, pd.concat([df1, df2], axis=0))


class MultiSignalWaiter(QObject):
    """A 'traffic light' that allows waiting for a set number of signals to be emitted in another thread."""

    def __init__(self, count):
        super().__init__()
        self._expected = count
        self._trigger_count = 0
        self.args = ()

    def trigger(self, *args):
        """Signal receiving slot."""
        self._trigger_count += 1
        self.args = args

    def wait(self):
        """Wait for signal to be received."""
        while self._trigger_count < self._expected:
            QApplication.processEvents()


@contextmanager
def multi_signal_waiter(signals):
    waiter = MultiSignalWaiter(len(signals))
    for signal in signals:
        signal.connect(waiter.trigger)
    try:
        yield waiter
    finally:
        for signal in signals:
            signal.disconnect(waiter.trigger)
        waiter.deleteLater()
