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

"""Unit tests for the ``plot_widget`` module."""

import json
import pandas as pd
import pytest
from spinetoolbox.widgets.plot_widget import PlotActions, PlotWidget


@pytest.fixture
def plot_widget(application):
    widget = PlotWidget()
    yield widget
    widget.deleteLater()


@pytest.fixture
def bridge(plot_widget):
    return PlotActions(plot_widget)


def test_dataframe_roundtrip(plot_widget):
    """The dataframe set by plot_data is what export reads back."""
    df = pd.DataFrame({"x": [1, 2], "y": [3.0, 4.0]})
    plot_widget.dataframe = df
    pd.testing.assert_frame_equal(plot_widget.dataframe, df)


def test_dataframe_before_set_raises(plot_widget):
    with pytest.raises(RuntimeError):
        _ = plot_widget.dataframe


def test_refresh_plot_drops_bokeh_selection_keys(plot_widget, bridge, monkeypatch):
    """Bokeh adds a ``columns`` key to the selector payload; it isn't a dataframe column."""
    df = pd.DataFrame({"scenario": ["base"], "x": [1], "y": [2.0]})
    plot_widget.dataframe = df
    calls = []
    monkeypatch.setattr(
        "spinetoolbox.widgets.plot_widget.plot_data",
        lambda dfs, widget, **selections: calls.append((dfs, widget, selections)),
    )

    bridge.refreshPlot(json.dumps({"scenario": "base", "columns": ["scenario"]}))

    ((dfs, widget, selections),) = calls
    assert dfs[0] is df
    assert widget is plot_widget
    assert selections == {"scenario": "base"}


@pytest.mark.parametrize("payload", ["[]", '"scenario"'])
def test_refresh_plot_rejects_non_dict_selection(plot_widget, bridge, payload):
    plot_widget.dataframe = pd.DataFrame({"x": [1], "y": [2.0]})
    with pytest.raises(RuntimeError):
        bridge.refreshPlot(payload)


def test_download_filtered_csv_exports_visible_series_only(plot_widget, bridge, monkeypatch, tmp_path):
    """Legend-hidden series must not end up in the CSV export."""
    plot_widget.dataframe = pd.DataFrame(
        {"scenario": ["base", "base", "alt", "alt"], "x": [1, 2, 1, 2], "y": [1.0, 2.0, 3.0, 4.0]}
    )
    output = tmp_path / "plot_data.csv"
    monkeypatch.setattr(
        "spinetoolbox.widgets.plot_widget.QFileDialog.getSaveFileName",
        lambda *args, **kwargs: (str(output), ""),
    )
    # auto-dismiss the "all legend items hidden" warning instead of blocking on a modal dialog
    monkeypatch.setattr("spinetoolbox.widgets.plot_widget.WarnUser.exec", lambda *args, **kwargs: None)

    bridge.downloadFilteredCsv(json.dumps(["scenario=='base'"]))
    assert pd.read_csv(output).to_dict("list") == {
        "scenario": ["base", "base"],
        "x": [1, 2],
        "y": [1.0, 2.0],
    }

    bridge.downloadFilteredCsv(json.dumps([]))
    pd.testing.assert_frame_equal(pd.read_csv(output), plot_widget.dataframe)

    bridge.downloadFilteredCsv(json.dumps(["ALL"]))
    pd.testing.assert_frame_equal(pd.read_csv(output), plot_widget.dataframe)
