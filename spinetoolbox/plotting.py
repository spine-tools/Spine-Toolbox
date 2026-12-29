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

"""Functions for plotting on PlotWidget."""

from collections import Counter
from contextlib import contextmanager
import datetime
import functools
from importlib import resources
from itertools import starmap
import json
from operator import attrgetter, methodcaller
import re
from typing import TYPE_CHECKING, Iterable, Literal, NamedTuple, Sequence, TypeVar
from bokeh.core.properties import String
from bokeh.embed import file_html
from bokeh.layouts import column, row
from bokeh.models import (
    Column,
    ColumnDataSource,
    CustomAction,
    CustomJS,
    DataTable,
    FactorRange,
    HoverTool,
    Legend,
    RangeTool,
    Row,
    SaveTool,
    TableColumn,
)
from bokeh.palettes import TolRainbow
from bokeh.plotting import figure
from bokeh.resources import INLINE
from bokeh.util.compiler import AttrDict, CustomModel, TypeScript, get_cache_hook, set_cache_hook
import numpy as np
import pandas as pd
from PySide6.QtCore import QSize
from spinedb_api import Array, DateTime, IndexedValue, Map, ParameterValueFormatError
from spinedb_api.dataframes import to_dataframe
from .mvcmodels.shared import PARAMETER_VALUE_ROLE, PARSED_ROLE

if TYPE_CHECKING:
    from .widgets.plot_widget import PlotWidget


class PlottingError(Exception):
    """An exception signalling failure in plotting."""


PLOT_WIDTH = 800
PLOT_HEIGHT = 400

# NOTE: POD types like int, float, & str covers extension
# ExtensionDtypes like Int64Dtype, Float64Dtype, or StringDtype,
# since: Int64Dtype().type == int
compat_types = {
    int: "integer",
    np.int32: "integer",
    np.int64: "integer",
    float: "number",
    np.float32: "number",
    np.float64: "number",
    datetime.datetime: "timestamp",
    datetime.date: "timestamp",
    datetime.time: "timestamp",
    np.datetime64: "timestamp",
    pd.Timestamp: "timestamp",
    str: "string",
    object: "string",
    np.object_: "string",
}

# Regex pattern to indentify numerical sequences encoded as string
SEQ_PAT = re.compile(r"^([tTpP])([0-9]+)$")
STR_TYPES = (
    object,
    pd.StringDtype(na_value=pd.NA),
    pd.StringDtype(na_value=np.nan),
)


def parse_time(df: pd.DataFrame) -> pd.DataFrame:
    """Parse 'time' or 'period' columns to integers for plotting."""
    for col, _type in df.dtypes.items():
        if _type in STR_TYPES and (groups := df[col].str.extract(SEQ_PAT)).notna().all(axis=None):
            df[col] = groups[1].astype(int)
    return df


def squeeze_df(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Remove dataframe columns that have a single value, and return name, value as dict."""
    # last 2 columns are required for all plots, and may have duplicates
    if len(df) < 2:
        return df, {}
    counts = df.iloc[:, :-1].nunique(axis=0, dropna=True)
    if counts.empty:
        return df, {}
    common_idxs = {c: df[c].iloc[0] for c, v in counts.items() if v == 1}
    cols = [c for c in df.columns if c not in common_idxs]
    return df.loc[:, cols], common_idxs


def _missing_column(dfs: Iterable[pd.DataFrame]) -> str:
    """Returns a single column name that is missing in any of the give dataframes."""
    name_counts = Counter()
    for df in dfs:
        name_counts.update(df.columns)
    sorted_counts = name_counts.most_common()
    return sorted_counts[-1][0]


def check_columns(dfs: Iterable[pd.DataFrame], _raise: bool = False) -> bool:
    """Checks if list of dataframes have matching x-label and compatible column types.

    If `_raise` is `True`, `ValueError` is raised on failure.

    """
    column_count = next(iter(dfs)).shape[1]
    if not all(df.shape[1] == column_count for df in dfs):
        if _raise:
            raise PlottingError(f"some data is missing the {_missing_column(dfs)} column: ")
        return False
    # check if column types match
    def _get_type(i) -> str:
        if isinstance(i, pd.CategoricalDtype):
            return compat_types[i.categories.dtype.type]
        else:
            return compat_types[i.type]

    col_types = pd.concat(map(attrgetter("dtypes"), dfs), axis=1).map(_get_type, na_action="ignore")
    type_count = col_types.nunique(axis=1, dropna=True)

    # check if all column names match
    cols = np.array([df.columns.values for df in dfs])
    cols_neq = cols[:-1] != cols[1:]
    mismatched_cols = cols[:, cols_neq.any(axis=0)].T
    # NOTE: when column names mismatch, in the resulting concatenated
    # DF, any differing column from the 2nd DF onwards are appended
    # after the set of columns from the 1st DF.

    if not _raise:
        return (type_count == 1).all() and (mismatched_cols.size == 0)

    if (type_count != 1).any():
        # TODO: fallback, try dropping DFs to find a working set
        stringified = col_types.loc[type_count != 1].astype(str)
        # type_counts = stringified.agg(Counter, axis=1).apply(pd.Series).astype("Int64").fillna(0)
        msgs = stringified.apply(lambda r: f"{r.name}: " + ", ".join([i for i in r if i != "nan"]), axis=1)
        raise PlottingError("\n".join(["incompatible column types:", *msgs]))
    elif mismatched_cols.any():
        msgs = [", ".join(col) for col in mismatched_cols]
        raise PlottingError("\n".join(["mismatched column names:", *msgs]))
    return True


def check_shapes(dfs: Iterable[pd.DataFrame], _raise: bool = False) -> bool:
    # checks if shapes match
    shapes = [d.shape for d in dfs]
    if functools.reduce(lambda i, j: i if i == j else False, shapes):
        return True
    elif _raise:
        raise PlottingError(f"incompatible shapes: {shapes}")
    else:
        return False


seq_t = TypeVar("seq_t", int, pd.Timestamp, datetime.datetime)


def is_sequence(col_dtype: np.dtype) -> bool:
    # FIXME: for some mad reason `True` for string `object` type!
    # if col_dtype.kind == "O":
    #     return col_dtype == datetime.datetime

    # sequence, timestamp; to include raw timestamp, add "f" below
    return col_dtype.kind in ("i", "M")


def get_variants(sdf: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Determine all possible plots that are possible.

    The different plot variants are determined by looking at the
    intersection of the columns present in the squeezed dataframe and
    the complete list of index columns.  This comparison identifies
    the number of index columns that have more than one unique values.

    TODO: do more fine grained plot types based on data types

    """
    if sdf.shape[1] < 2:
        raise PlottingError(f"{sdf.shape[1]} columns: require minimum 2 to plot")
    # last column has values (y axis)
    idx_cols = sdf.columns[:-1]
    idx_cols_df = sdf.loc[:, idx_cols].drop_duplicates()
    # TODO: check for implicit sequence: no explicit sequential
    # x-axis; in this case len(sdf) != len(idx_cols_df)
    seq_col_indexer = idx_cols_df.dtypes.apply(is_sequence)
    if seq_col_indexer.sum() > 1:
        raise PlottingError(f"multiple sequence columns (x axis): {', '.join(seq_col_indexer.index)}")
    nplots = idx_cols_df.loc[:, idx_cols_df.columns[~seq_col_indexer]].drop_duplicates().reset_index(drop=True)
    # NOTE: seq_cols will be as long as the longest seq for any non-seq index value
    seq_cols = idx_cols_df.loc[:, seq_col_indexer].drop_duplicates().reset_index(drop=True)
    return nplots, seq_cols


def plot_data(dfs: list[pd.DataFrame], plot_widget: "PlotWidget | None" = None, **selections):
    """
    Returns a plot widget with plots of the given data.

    Args:
        dfs (list[pd.DataFrame()]): data to plot
        plot_widget (PlotWidget, optional): an existing plot widget to draw into or None to create a new widget

    Returns:
        a PlotWidget object

    Raises:
        PlottingError: when an unsupported data shape is provided

    """
    if plot_widget is None:
        from .widgets.plot_widget import PlotWidget

        plot_widget = PlotWidget()

    if len(dfs) == 0:
        return plot_widget

    dfs = [parse_time(df) for df in dfs]
    check_columns(dfs, _raise=True)

    # combine all dfs to determine type of plot we need
    df_combined = pd.concat(dfs, axis=0)
    sdf, common = squeeze_df(df_combined)

    if sdf.empty:
        return plot_widget

    plot_title = "|".join(starmap(lambda k, v: f"{k}={v}", common.items()))
    plot = bokeh_plot_layout(sdf, plot_title=plot_title, **selections)

    size = plot_widget.size()
    # Resize to an absolute target, never relative to the current size, so
    # re-plotting (e.g. from the selector table) can't grow the widget without
    # bound and blow past QtWebEngine's max surface size (~16384px).
    match plot:
        case Row():
            target = QSize(1200 + 50, 600)
        case _:
            target = QSize(800 + 50, 600)
    plot_widget.resize_plot(max(size.width(), target.width()), max(size.height(), target.height()))

    plot_widget.dataframe = sdf
    plot_widget.write(file_html(plot, INLINE, plot_title))

    return plot_widget


def bokeh_plot_layout(sdf: pd.DataFrame, plot_title: str, **selections):
    """Inspect the squeezed df, and layout the plot as per its shape.

    Args:
        sdf (pandas.DataFrame): single valued columns removed from df.
        plot_title (str): plot title
        **selections: additional selections used to subset the df.

    Returns:
        plot (Row | Column): bokeh layout with the plot

    Raises:
        PlottingError: when an unsupported data shape is provided

    """
    nplots, seq_cols = get_variants(sdf)

    match nplots.empty, seq_cols.empty, seq_cols.shape:
        case True, False, (seq_len, _):
            # seq-only line plot; array, ts, etc
            plot = plot_overlayed(sdf, nplots, plot_title, **selections)
        case False, False, (seq_len, _) if seq_len > 5:
            # categorical & seq, overlayed line plot: map w/ series (5+)
            plot = plot_overlayed(sdf, nplots, plot_title, **selections)
        case False, False, (seq_len, _):
            # categorical & seq, bar chart: map w/ short series
            plot = plot_barchart(sdf, nplots, plot_title, **selections)
        case False, True, _:
            # categorical-only, bar charts: map w/ single values
            plot = plot_barchart(sdf, nplots, plot_title, **selections)
        case _:
            raise ValueError(f"unhandled case:\n{nplots=}\n{seq_cols=}")

    return plot


class Palette:
    """A palette that cycles through colours."""

    def __init__(self, nplots: int):
        self._palette: tuple[str, ...]
        if nplots < 3:
            self._palette = TolRainbow[3]
        elif nplots <= 23:
            self._palette = TolRainbow[nplots]
        else:
            self._palette = TolRainbow[23]
        self._len = len(self._palette)

    def __getitem__(self, num: int) -> str:
        return self._palette[num % self._len]


def pad_num(num: float | int, frac: float = 0.05) -> float:
    return num * ((1 + frac) if num > 0 else (1 - frac))


def get_ranges(
    sdf: pd.DataFrame, idxcols: list, max_points: int = 1_000
) -> tuple[tuple[seq_t, seq_t], tuple[float, float]]:
    """Calculate a common range that includes all ranges.

    Parameters
    ----------
    sdf: pd.DataFrame
       DataFrame with the data.

    idxcols: list[str]
        List of column names that are treated as categorical indices.

    max_points: int
        Maximum number of points visible at a time on the default plot.

    """
    x_label: str
    col: str
    x_label, col = sdf.columns[-2:]
    agg_fns = {x_label: ["min", "max", "count"], col: ["min", "max"]}
    if len(idxcols) > 0:
        range_df = sdf.groupby(idxcols).agg(agg_fns)
    else:
        range_df = pd.DataFrame([sdf.agg(agg_fns).unstack(level=0)])
    # tolerance = 0.01% of min
    empty = np.less(np.abs((range_df[col]["max"] - range_df[col]["min"])), 1e-4 * range_df[col]["min"])

    def _y_range() -> tuple[float, float]:
        y_ranges = range_df[~empty][col]
        lo = pad_num(np.min(y_ranges["min"]), -0.05)
        if (_hi := np.max(y_ranges["max"])) <= 1:
            hi = 1
        else:
            hi = pad_num(_hi, 0.05) + 1
        return np.floor_divide(lo, 1), np.floor_divide(hi, 1)

    def _x_range() -> tuple[seq_t, seq_t]:
        x_ranges = range_df[~empty][x_label]
        lo = np.min(x_ranges["min"])
        hi = np.max(x_ranges["max"])
        if (points := np.max(x_ranges["count"])) > max_points:
            return lo, lo + (hi - lo) * (max_points / points)
        else:
            return lo, hi

    return _x_range(), _y_range()


def get_dim_selector(nplots: pd.DataFrame):
    """Create a Bokeh table with row selection and column reordering.

    Parameters
    ----------
    nplots: pandas.DataFrame
        Dataframe with number of plots metadata; output by
        `get_variants(squeezed_df)`

    Returns
    -------
    bokeh.layouts.column
        A layout containing a widget to select column-order, and a
        DataTable and a

    """

    df = nplots.drop(nplots.columns[-1:], axis=1).drop_duplicates()
    columns = list(df.columns)
    source = ColumnDataSource(data=df)
    table_columns = [TableColumn(field=col, title=str(col)) for col in columns]
    data_table = DataTable(
        source=source,
        columns=table_columns,
        sizing_mode="scale_width",
        min_height=PLOT_HEIGHT,
        selectable=True,
    )

    # NOTE: to add more selection widgets, pass to CustomJS via `args`.
    # You'll also have to adapt the JS code, and the webchannel bridge.
    cb = CustomJS(args={"source": source}, code=get_resource("selector_cb.js"))
    source.selected.js_on_change("indices", cb)

    return column(data_table, sizing_mode="scale_width")


def get_window_selector(
    fig: figure,
    x_label: str,
    y_label: str,
    x_axis_type: Literal["linear", "datetime"],
    sources: Iterable[ColumnDataSource],
) -> figure:
    longest: ColumnDataSource = functools.reduce(lambda i, j: max(i, j, key=lambda d: len(d.data["index"])), sources)
    # TODO: get width from `fig`
    select = figure(
        title="Select time range",
        y_axis_type=None,
        height=100,
        width=PLOT_WIDTH,
        tools="",
        toolbar_location=None,
        y_range=(0, 100),
        x_axis_type=x_axis_type,
    )
    range_tool = RangeTool(x_range=fig.x_range, start_gesture="pan")
    range_tool.overlay.fill_color = "navy"
    range_tool.overlay.fill_alpha = 0.2
    select.line(x_label, y_label, source=longest)
    select.ygrid.grid_line_color = None
    select.add_tools(range_tool)
    return select


def get_resource(name: str) -> str:
    _resources = resources.files("spinetoolbox.plotting_resources")
    path, *_ = (f for f in _resources.iterdir() if f.name == name)
    return path.read_text()


class NamedCustomAction(CustomAction):
    """A CustomAction tool with a configurable label for the context
    menu.

    The `tool_label` property allows you to customize the text that appears
    in the right-click context menu, instead of the default "Custom Action".

    """

    __implementation__ = TypeScript(get_resource("named_custom_action.ts"))

    tool_label = String(
        default="Custom Action",
        help="Label shown in the right-click context menu for this tool",
    )


#: Custom models whose implementations are precompiled into ``compiled_models.json``.
CUSTOM_MODELS = (NamedCustomAction,)


def _load_compiled_models() -> dict:
    """Return the precompiled custom model implementations, or an empty dict when none are shipped."""
    try:
        return json.loads(get_resource("compiled_models.json"))
    except (FileNotFoundError, ValueError):
        return {}


_compiled_models = _load_compiled_models()
_previous_cache_hook = get_cache_hook()


def _load_compiled_model(model: CustomModel, implementation) -> AttrDict | None:
    """Hand Bokeh the precompiled implementation, so nodejs is not needed to serve the extension."""
    if (compiled := _compiled_models.get(model.full_name)) is not None:
        return AttrDict(compiled)
    return _previous_cache_hook(model, implementation)


set_cache_hook(_load_compiled_model)


def add_download_buttons(fig, legend=None):
    save_tool: SaveTool = fig.select_one(SaveTool)
    save_tool.filename = "plot.jpg"
    save_tool.description = "Save as image"
    # Opacity is currently hard-coded to match the other icons.  TODO:
    # Find a way to match icon colors automatically; same for below
    save_tool.icon = "data:image/svg+xml;utf8," + get_resource("icon-image.svg")

    # Download data as file via QWebChannel bridge (CSV is generated on demand in Python).
    # The callback inspects legend item visibility so that only data series currently
    # shown in the plot (not toggled off via legend click) are included in the export.
    # If no legend is provided (e.g. bar chart), we assume all data is to be downloaded.
    download_action: CustomAction = NamedCustomAction(
        icon="data:image/svg+xml;utf8," + get_resource("icon-csv.svg"),
        tool_label="Export data",
        description="Export data as CSV",  # tooltip on hover
        callback=CustomJS(args={"legend": legend} if legend else {}, code=get_resource("download_action_cb.js")),
    )

    # Add the data download button _under_ the graph save button.
    tools = fig.toolbar.tools
    tools.insert(tools.index(save_tool) + 1, download_action)


def _get_default_selections(sdf: pd.DataFrame) -> dict:
    # NOTE: ignore type hints b/c of 2 upstream bugs: 1) itertuples
    # type hints Iterable, but that doesn't seem to match with
    # SupportsNext (protocol for __next__), and 2) the items are typed
    # as tuple, not NamedTuple
    row: NamedTuple = next(sdf.itertuples(index=False))  # type: ignore
    ncols = len(row)
    return {col: val for i, (col, val) in enumerate(row._asdict().items()) if i < (ncols - 3)}


def plot_overlayed(
    sdf: pd.DataFrame, nplots: pd.DataFrame, title: str, *, max_points: int = 1_000, **selections
) -> Row | Column:
    match sdf.shape:
        case _, 2:
            # FIXME: support single column data
            sources = {"value": ColumnDataSource(data=sdf)}
        case _, 3:
            col = sdf.columns[0]
            grouped = sdf.groupby(col)
            sources = {
                f"{col}=={v!r}": ColumnDataSource(data=sdf.loc[idx, sdf.columns[1:]])
                for v, idx in grouped.groups.items()
            }
        case _, ncols if ncols > 3:
            selections = selections if len(selections) else _get_default_selections(sdf)
            _cols = list(selections)
            if (factors := set(sdf.columns[:-3])) != (query_cols := set(_cols)):
                # FIXME: warn & fallback, instead of raising an error
                raise PlottingError(f"{query_cols=} != {factors=}: query doesn't match data")

            selector = get_dim_selector(nplots)
            title = "|".join([title, *(f"{k}={v}" for k, v in selections.items())])
            idx = tuple(selections.values())
            # NOTE: Pandas (<4) keys are scalar for single-column
            # groupby, tuples otherwise; normalized to tuples; from
            # Pandas>=4, it'll be normalized by defafult.
            grouped = sdf.groupby(_cols[0] if len(_cols) == 1 else _cols)
            groups = {k if isinstance(k, tuple) else (k,): v for k, v in grouped.groups.items()}
            sdf = sdf.loc[groups[idx]].drop(_cols, axis=1)
            nplots = nplots.drop(_cols, axis=1).drop_duplicates()
            plot = plot_overlayed(sdf, nplots, title, max_points=max_points)
            return row(plot, selector, sizing_mode="scale_width")
        case _, ncols:
            raise PlottingError(f"{ncols=}: too few columns to plot")

    x_label, y_label = sdf.columns[-2:]
    x_axis_type = "datetime" if sdf[x_label].dtype.kind == "M" else "linear"
    x_range, y_range = get_ranges(sdf, nplots.columns.to_list(), max_points)
    fig = figure(
        title=title,
        width=PLOT_WIDTH,
        height=PLOT_HEIGHT,
        x_axis_label=x_label,
        y_axis_label=y_label,
        x_range=x_range,
        y_range=y_range,
        x_axis_type=x_axis_type,
        tools="pan,box_zoom,wheel_zoom,save,reset",
        tooltips=[(x_label, f"@{x_label}"), (y_label, f"@{y_label}")],
    )

    palette = Palette(len(nplots))

    def _draw(cds: ColumnDataSource, idx: int):
        line = fig.line(x_label, y_label, source=cds, color=palette[idx])
        point = fig.scatter(x_label, y_label, source=cds, color=palette[idx], size=3)
        return [line, point]

    legend_items = [(key, _draw(cds, idx)) for idx, (key, cds) in enumerate(sources.items())]
    legend = Legend(items=legend_items)
    fig.add_layout(legend, place="right")
    fig.legend.click_policy = "hide"

    add_download_buttons(fig, legend=legend)

    select = get_window_selector(fig, x_label, y_label, x_axis_type, sources.values())
    return column(fig, select, sizing_mode="stretch_both")


def plot_barchart(sdf: pd.DataFrame, nplots: pd.DataFrame, title: str, **selections) -> Row | Column:
    # NOTE: {x,y}_label is also used to refer to the data in the
    # source (df, grouped df, cds)
    y_label = sdf.columns[-1]
    fig_opts = {
        "y_axis_label": y_label,
        "title": title,
        "height": 600,
        "width": 800,
    }
    match sdf.shape:
        case _, 2:
            x_label = sdf.columns[0]
            source = sdf
            fig = figure(
                x_axis_label=x_label,
                x_range=sdf.iloc[:, 0].to_list(),
                tooltips=[(x_label, f"@{x_label}"), (y_label, f"@{y_label}")],
                **fig_opts,
            )
            # major_label_orientation: "vertical" or angle in radians
            fig.xaxis.major_label_orientation = np.pi / 3
        case _, 3:
            x_label = "_".join(sdf.columns[:-1])
            _data = {
                x_label: [tuple(map(str, row)) for row in sdf.iloc[:, :-1].values],
                str(y_label): sdf[y_label].to_list(),
            }
            source = ColumnDataSource(data=_data)
            x_range = FactorRange(*sorted(_data[x_label], key=lambda i: i[0]))
            fig = figure(
                x_range=x_range,
                tooltips=[(x_label, f"@{x_label}"), (str(y_label), f"@{y_label}")],
                **fig_opts,
            )
            fig.xaxis.group_label_orientation = np.pi / 2
        case _, ncols if ncols > 3:
            selections = selections if len(selections) else _get_default_selections(sdf)
            cols = list(selections)
            mask = sdf[cols].eq(pd.Series(selections)).all(axis=1)
            selector = get_dim_selector(nplots)
            title = "|".join(
                [
                    title,
                    *(f"{k}={v}" for k, v in selections.items()),
                ]
            )
            plot = plot_barchart(sdf.loc[mask].drop(cols, axis=1), nplots.drop(cols, axis=1).drop_duplicates(), title)
            return row(plot, selector, sizing_mode="scale_width")
        case shape:
            raise RuntimeError(f"plot_barchart: unsupported {shape=}")

    fig.vbar(x=str(x_label), top=str(y_label), source=source)
    fig.y_range.start = -10
    add_download_buttons(fig)
    return column(fig)


def _to_dataframe(item):
    """Converts a parameter value or definition item to a dataframe for plotting.

    Parameter definitions hold a class-wide default value and have no entity or
    alternative, so unlike parameter values they contribute no entity columns.
    """
    mapped_item = item.mapped_item
    if mapped_item.item_type != "parameter_definition":
        return to_dataframe(item)
    value = mapped_item["arrow_value"]
    value_frame = value.to_pandas() if hasattr(value, "to_pandas") else pd.DataFrame({"value": [value]})
    metadata = pd.DataFrame(
        {
            "entity_class_name": pd.Categorical([mapped_item["entity_class_name"]] * len(value_frame)),
            "parameter_definition_name": pd.Categorical([mapped_item["name"]] * len(value_frame)),
        }
    )
    return pd.concat([metadata, value_frame.reset_index(drop=True)], axis="columns")


def plot_parameter_table_selection(model, model_indexes, value_section_label, plot_widget=None):
    """
    Returns a plot widget with plots of the selected indexes.

    Args:
        model (QAbstractTableModel): a model
        model_indexes (Iterable of QModelIndex): a list of QModelIndex objects for plotting
        value_section_label (str): value column's header label
        plot_widget (PlotWidget, optional): an existing plot widget to draw into or None to create a new widget

    Returns:
        PlotWidget: a PlotWidget object
    """
    header_columns = {model.headerData(column): column for column in range(model.columnCount())}
    data_column = header_columns[value_section_label]
    model_indexes = [i for i in model_indexes if i.column() == data_column]
    if not model_indexes:
        raise PlottingError("Nothing to plot.")
    dfs = [
        _to_dataframe(model.index(i.row(), i.column()).data(PARAMETER_VALUE_ROLE))
        for i in sorted(model_indexes, key=methodcaller("row"))
    ]
    return plot_data(dfs, plot_widget)


def plot_value_editor_table_selection(model, model_indexes, plot_widget=None):
    """
    Returns a plot widget with plots of the selected indexes.

    Args:
        model (QAbstractTableModel): a model
        model_indexes (Iterable of QModelIndex): a list of QModelIndex objects for plotting
        plot_widget (PlotWidget, optional): an existing plot widget to draw into or None to create a new widget

    Returns:
        PlotWidget: a PlotWidget object
    """
    model_indexes = [i for i in model_indexes if model.is_leaf_value(i)]
    if not model_indexes:
        raise PlottingError("Nothing to plot.")
    dfs = [
        to_dataframe(model.index(i.row(), i.column()).data(PARAMETER_VALUE_ROLE))
        for i in sorted(model_indexes, key=methodcaller("row"))
    ]
    return plot_data(dfs, plot_widget)


def plot_pivot_table_selection(model, model_indexes, plot_widget=None):
    """
    Returns a plot widget with plots of the selected indexes.

    Args:
        model (QAbstractTableModel): a model
        model_indexes (Iterable of QModelIndex): a list of QModelIndex objects for plotting
        plot_widget (PlotWidget, optional): an existing plot widget to draw into or None to create a new widget

    Returns:
        PlotWidget: a PlotWidget object
    """
    if not model_indexes:
        raise PlottingError("Nothing to plot.")
    source_model = model.sourceModel()

    def display_row(row):
        return row + 1 - source_model.headerRowCount()

    cols: list[tuple[str, ...]] = []
    rows: list[tuple] = []
    for model_index in sorted(map(model.mapToSource, model_indexes), key=methodcaller("row")):
        row = display_row(model_index.row())
        value = _get_parsed_value(model_index, row)

        if value is None:
            continue

        with annotate_exception_w_row(row):
            hdrs, batch = _row_batch(value)
        object_names, parameter_name, alternative_name, db_name = source_model.all_header_names(model_index)
        indexes = (db_name, parameter_name, *object_names, alternative_name)

        cols.append(_pivot_index_names(len(indexes)) + tuple(hdrs))
        rows.extend([indexes + tuple(row_values) for row_values in batch])

    _match = list(map(lambda i: i == cols[0], cols[1:]))
    if not all(_match):
        row = _match.index(False)
        raise PlottingError(f"mismatching columns at row {row + 2}: {cols[0]} != {cols[row+1]}")

    # deduplicate column names
    _cols: list[str] = []
    dupe_count = Counter(cols[0])
    dupe_count2 = Counter(cols[0])
    for val in cols[0]:
        if dupe_count[val] == 1:
            _cols.append(val)
        else:
            _cols.append(f"{val}_{dupe_count[val]-dupe_count2[val]}")
            dupe_count2[val] -= 1

    df = pd.DataFrame(rows, columns=_cols)
    return plot_data([df], plot_widget)


def _get_parsed_value(model_index, row):
    """Gets parsed value from model.

    Args:
        model_index (QModelIndex): model index
        row (int): display row

    Returns:
        Any: parsed value

    Raises:
        PlottingError: raised if parsing of value failed
    """
    match model_index.data(PARSED_ROLE):
        case ParameterValueFormatError() as err:
            raise PlottingError(f"Failed to plot row {row}:\n{err}")
        case value:
            return value


def _pivot_index_names(n_idx_cols) -> tuple[str, ...]:
    """Gathers index names from pivot table.

    Args:
        n_idx_cols (int): number of index columns

    Returns:
        tuple of str: names corresponding to given indexes
    """
    if n_idx_cols == 4:
        return "database", "parameter_name", "object_name", "alternative_name"

    object_cols = tuple(f"object_{d}_name" for d in range(1, n_idx_cols - 2))
    return ("database", "parameter_name", *object_cols, "alternative_name")


def as_float(val):
    """Coerce to float for plotting.

    Args:
        val (int|float): any numerical value

    Raises:
        PlottingError: when coercion fails, typically when None

    """
    try:
        return float(val)
    except PlottingError as error:
        raise ValueError("cannot plot null values") from error


def _flatten(value, top, drop_array_index) -> tuple[list[str], Sequence[Sequence[float | str]]]:
    if isinstance(value, Map):
        columns, rows = None, []
        for index, child in zip(value.indexes, value.values):
            child_columns, child_rows = _flatten(child, False, drop_array_index)
            columns = child_columns if columns is None else columns
            if isinstance(index, DateTime):
                index: datetime.datetime = index.value
            rows.extend([[index, *row] for row in child_rows])
        return [value.index_name, *(columns or ["value"])], rows
    if isinstance(value, IndexedValue):
        if top and drop_array_index and isinstance(value, Array):
            return ["value"], [[as_float(v)] for v in value.values]
        return [value.index_name, "value"], [[i, as_float(v)] for i, v in zip(value.indexes, value.values)]
    return ["value"], [[as_float(value)]]


def _row_batch(y) -> tuple[list[str], Sequence[Sequence[float | datetime.datetime | str]]]:
    """Expands parameter value to a batch of rows.

    Args:
        y (Any): parameter value

    Returns:
        [<column-names>], [[]]
    """
    try:
        if isinstance(y, IndexedValue):
            return _flatten(y, top=True, drop_array_index=True)
        return ["value"], [[float(y)]]
    except ValueError as error:
        raise PlottingError(str(error)) from error
    except TypeError as error:
        if isinstance(y, DateTime):
            return ["value"], [[y.value]]
        raise PlottingError(f"couldn't convert {type(y).__name__} to float.") from error


@contextmanager
def annotate_exception_w_row(row):
    """Adds row information to PlottingError if it is raised in the with block.

    Args:
        row (int): row
    """
    try:
        yield None
    except PlottingError as error:
        raise PlottingError(f"Failed to plot row {row}:\n{error}") from error


def plot_db_mngr_items(items, _db_maps, _db_name_registry, plot_widget=None):
    """Returns a plot widget with plots of database manager parameter value items.

    Args:
        items (list of dict): parameter value items
        plot_widget (PlotWidget, optional): widget to add plots to
    """
    if not items:
        raise PlottingError("Nothing to plot.")
    dfs = [to_dataframe(item) for item in items if item["value"] is not None]
    if not dfs:
        raise PlottingError("Nothing to plot.")
    return plot_data(dfs, plot_widget)
