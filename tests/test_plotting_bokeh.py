from collections import Counter
from collections.abc import Iterator
from typing import NotRequired, TypedDict, TypeVar
from bokeh.models import Column, DataTable, GlyphRenderer, Line, Model, Plot, Row, TableColumn, Toolbar, UIElement
import pandas as pd
import pytest
from spinetoolbox.plotting import bokeh_plot_layout


def _series(n: int, base: float, step: float = 1.0) -> list[float]:
    return [round(base + step * i, 2) for i in range(n)]


class example_t(TypedDict):
    sdf: pd.DataFrame
    selections: NotRequired[dict]


def example_data(name: str) -> example_t:
    match name:
        # True, False -> plot_overlayed; sdf.shape == (_, 2)
        case "seq_only":
            return {"sdf": pd.DataFrame({"time": range(4), "cost": _series(4, 10.0)})}
        # True, False -> plot_overlayed; sdf.shape == (_, 3) -> one line per group
        case "seq_only_grouped":
            cols = {
                "scenario": ["base"] * 4 + ["alt"] * 4,
                "time": [0, 1, 2, 3] * 2,
                "cost": _series(4, 10.0) + _series(4, 13.0),
            }
            return {"sdf": pd.DataFrame(cols)}
        # False, False, seq_len > 5 -> plot_overlayed (many series)
        case "long_series":
            cols = {
                "region": ["north"] * 6 + ["south"] * 6,
                "time": [0, 1, 2, 3, 4, 5] * 2,
                "cost": _series(6, 10.0) + _series(6, 7.0),
            }
            return {"sdf": pd.DataFrame(cols)}
        # False, False, seq_len <= 5 -> plot_barchart (grouped factors)
        case "short_series":
            cols = {
                "region": ["north"] * 4 + ["south"] * 4,
                "time": [0, 1, 2, 3] * 2,
                "cost": _series(4, 10.0) + _series(4, 7.0),
            }
            return {"sdf": pd.DataFrame(cols)}
        # False, True -> plot_barchart; sdf.shape == (_, 2)
        case "categorical":
            return {"sdf": pd.DataFrame({"technology": ["wind", "solar", "gas"], "cost": [5.0, 9.0, 12.0]})}
        # False, True -> plot_barchart; sdf.shape == (_, 3) -> FactorRange of tuples
        case "categorical_2dim":
            cols = {
                "scenario": ["base"] * 3 + ["alt"] * 3,
                "technology": ["wind", "solar", "gas"] * 2,
                "cost": [5.0, 9.0, 12.0, 4.0, 8.0, 11.0],
            }
            return {"sdf": pd.DataFrame(cols)}
        # False, True, ncols > 3 -> plot_barchart returns row(fig, dim selector)
        case "categorical_nested":
            cols = {
                "scenario": ["base"] * 6 + ["alt"] * 6,
                "technology": ["wind", "solar", "gas"] * 4,
                "region": ["north"] * 3 + ["south"] * 3 + ["north"] * 3 + ["south"] * 3,
                "cost": [5.0, 9.0, 12.0, 6.0, 10.0, 13.0, 4.0, 8.0, 11.0, 5.0, 9.0, 12.0],
            }
            return {"sdf": pd.DataFrame(cols)}
        # ncols > 3 -> plot_overlayed returns row(column(fig), dim selector).
        # NOTE: only `columns[:-3]` (here: scenario) may be in selections.
        case "multi_dim":
            cols = {
                "scenario": ["base"] * 12 + ["alt"] * 12,
                "region": ["north"] * 6 + ["south"] * 6 + ["north"] * 6 + ["south"] * 6,
                "time": [0, 1, 2, 3, 4, 5] * 4,
                "cost": _series(6, 10.0) + _series(6, 7.0) + _series(6, 13.0) + _series(6, 9.0),
            }
            return {"sdf": pd.DataFrame(cols), "selections": {"scenario": "base"}}
        # True, True -> `case _` (raises ValueError) but get_variants trips on it first
        case "unhandled":
            return {"sdf": pd.DataFrame({"cost": [1.0]})}
        case _:  # should never reach here
            return {"sdf": pd.DataFrame()}


def build(name: str):
    """Return the bokeh layout for example `name`."""
    data = example_data(name)
    return bokeh_plot_layout(data["sdf"], plot_title=name, **data.get("selections", {}))


def _iter_models(value):
    if isinstance(value, Model):
        yield value
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _iter_models(item)
    elif isinstance(value, dict):
        for item in value.values():
            yield from _iter_models(item)


def _iter_descendants(model: Model, seen: set | None = None) -> Iterator[Model]:
    """Yield `model` and every model reachable from it, once."""
    seen = seen if seen is not None else set()
    if id(model) in seen:
        return
    seen.add(id(model))
    yield model
    for value in model.properties_with_values().values():
        for child in _iter_models(value):
            yield from _iter_descendants(child, seen)


def _describe(model: Model) -> Counter:
    """Reachable model type names; glyphs and tools include their concrete type."""
    counts = Counter()
    for descendant in _iter_descendants(model):
        if isinstance(descendant, GlyphRenderer):
            counts[f"GlyphRenderer:{type(descendant.glyph).__name__}"] += 1
        elif isinstance(descendant, Toolbar):
            counts.update(f"Toolbar:{type(tool).__name__}" for tool in descendant.tools)
        elif isinstance(descendant, TableColumn):
            counts[f"{descendant.field}"] += 1
        else:
            counts[type(descendant).__name__] += 1
    return counts


T = TypeVar("T", bound=Plot | DataTable)


# DataTable | Row | Column | contents(Row|Column) => UIELEment
def extract_model(layout: UIElement, model_t: type[T]) -> Iterator[T]:
    if isinstance(layout, model_t):
        yield layout
    elif isinstance(layout, (Row, Column)):
        for item in layout.children:
            yield from extract_model(item, model_t)


@pytest.mark.parametrize(
    "example, expected",
    [
        (
            "seq_only",
            (
                {
                    "GlyphRenderer:Line": 1,
                    "GlyphRenderer:Scatter": 1,
                    "Toolbar:SaveTool": 1,
                    "Toolbar:NamedCustomAction": 1,
                },
                {"DataRange1d": 1, "GlyphRenderer:Line": 1, "Toolbar:RangeTool": 1},
            ),
        ),
        (
            "short_series",
            ({"GlyphRenderer:VBar": 1, "CategoricalAxis": 1, "Toolbar:SaveTool": 1, "Toolbar:NamedCustomAction": 1},),
        ),
        (
            "long_series",
            (
                {
                    "GlyphRenderer:Line": 2,
                    "GlyphRenderer:Scatter": 2,
                    "Toolbar:SaveTool": 1,
                    "Toolbar:NamedCustomAction": 1,
                },
                {"DataRange1d": 1, "GlyphRenderer:Line": 1, "Toolbar:RangeTool": 1},
            ),
        ),
        (
            "categorical",
            ({"GlyphRenderer:VBar": 1, "CategoricalAxis": 1, "Toolbar:SaveTool": 1, "Toolbar:NamedCustomAction": 1},),
        ),
        (
            "categorical_nested",
            ({"GlyphRenderer:VBar": 1, "CategoricalAxis": 1, "Toolbar:SaveTool": 1, "Toolbar:NamedCustomAction": 1},),
        ),
    ],
)
def test_layout_figures(example: str, expected: tuple[dict[str, int], ...]):
    layout = build(example)
    figures = list(extract_model(layout, Plot))

    assert len(figures) == len(expected), "developer error: plot count mismatch; did you forget parenthesis?"

    errs: list[str] = []
    for i, (figure, counts) in enumerate(zip(figures, expected)):
        actual = _describe(figure)
        for key in counts:
            if (_expected := counts[key]) == (_actual := actual[key]):
                continue
            errs.append(f"({example}, figure {i}): expected {_expected}, found {_actual}")
    msg = "\n".join(errs)
    assert len(errs) == 0, f"mismatch:\n{msg}"


def test_two_time_series_plots():
    times = list(pd.date_range("2022-11-18T10:00", periods=6, freq="h"))
    sdf = pd.DataFrame(
        {
            "index name": ["index_1"] * 6 + ["index_2"] * 6,
            "time": times * 2,
            "y": [1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8],
        }
    )
    layout = bokeh_plot_layout(sdf, plot_title="")
    main, _selector = extract_model(layout, Plot)
    assert main.title.text == ""
    assert main.xaxis[0].axis_label == "time"
    assert main.yaxis[0].axis_label == "y"
    lines = [
        renderer
        for renderer in main.renderers
        if isinstance(renderer, GlyphRenderer) and isinstance(renderer.glyph, Line)
    ]
    assert [list(renderer.data_source.data["y"]) for renderer in lines] == [
        [1.1, 1.2, 1.3, 1.4, 1.5, 1.6],
        [3.3, 3.4, 3.5, 3.6, 3.7, 3.8],
    ]
    (legend,) = main.legend
    assert [item.label.value for item in legend.items] == ["index name=='index_1'", "index name=='index_2'"]


@pytest.mark.parametrize(
    "example, expected",
    [
        ("categorical_nested", {"scenario", "technology"}),
        ("multi_dim", {"scenario"}),
    ],
)
def test_table_selector(example: str, expected: set[str]):
    layout = build(example)
    assert isinstance(layout, Row), f"developer error: {example!r}: plot doesn't have a selector"
    _items = list(extract_model(layout, DataTable))
    assert len(_items) == 1, f"developer error: {example!r}: row without a selector"
    (sel_tbl,) = _items

    errs: list[str] = []
    actual = _describe(sel_tbl)
    for col in expected:
        if col not in actual:
            errs.append(col)
    assert len(errs) == 0, f"{example}: missing TableColumns: {', '.join(errs)}"
