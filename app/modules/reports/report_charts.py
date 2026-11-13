"""SVG charts for the pdf report, styled like the frontend Chart.js charts (DischargeLineChart.vue).

Uses the matplotlib object API (Figure, no pyplot) so rendering keeps no global state and is safe in a worker thread.

Quick glossary for this file:
- matplotlib: the Python library that draws the charts.
    - Figure: the whole picture (the "canvas").
    - axes: one plot area inside the figure, with its x and y axis. A figure can hold several axes (panels).
- numpy (np): fast arrays of numbers. Math on an array works on every element at once,
  e.g. `values * 2` doubles every value without writing a loop.
- nan ("not a number"): numpy's marker for a missing value. matplotlib leaves a gap in the line where a value is nan.
- SVG: a picture format made of shapes instead of pixels, so it stays sharp when the pdf is zoomed in.
"""
import io
from datetime import datetime

import matplotlib
# "Agg" draws to files only, without opening a window: a server has no screen.
# It must be set before anything else from matplotlib is imported.
matplotlib.use("Agg")
import numpy as np
from matplotlib.colors import to_rgb
from matplotlib.dates import AutoDateLocator, ConciseDateFormatter, DateFormatter, MonthLocator, date2num
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.path import Path

# ---------------------------------------------------------------------------
# Settings (constants). Names in UPPER_CASE are values that never change while the program runs.
# ---------------------------------------------------------------------------

# Same colours as the frontend (METHOD_COLORS, OBSERVED_COLOR)
OBSERVED_COLOR = "#0f172a" # Tailwind slate-900

# A dict: looks up a colour by method name
METHOD_COLORS = {
    "fj-mock": "#009689", # teal, Tailwind amber-600
    "nreca": "#d97706" # custom "#d97706"
}

# Used for a method that has no colour above
FALLBACK_COLORS = ["#6d597a", "#e76f51", "#264653", "#e9c46a"]
TICK_COLOR = "#64748b" # slate-500
GRID_COLOR = "#f1f5f9" # slate-100
AXIS_COLOR = "#e2e8f0" # slate-200

# The chart is drawn at about its printed size (11 in figure on a ~10.6 in wide pdf column), so 1 css px = 0.75 pt.
# markersize is a diameter in points : Chart.js pointRadius r px -> 2 * r * 0.75 pt
_PX = 0.75

# Chart.js series options of the frontend : observed dashed [5, 4] px at 2 px, methods solid at 2.5 px;
# points with a 2 px white border
# (matplotlib dash lengths are in multiples of the line width)
# Each style is a dict of keyword arguments, later passed to matplotlib's plot() function.
OBSERVED_STYLE = {"linewidth": 2 * _PX, "linestyle": (0, (5 / 2, 4 / 2)), "markersize": 2 * 3 * _PX}
METHOD_STYLE = {"linewidth": 2.5 * _PX, "linestyle": "solid", "markersize": 2 * 3.5 * _PX}
POINT_BORDER = {"markeredgecolor": "white", "markeredgewidth": 1.5 * _PX}
TENSION = 0.35 # Chart.js line tension: how much the line curves between points (0 = straight lines)
FIGURE_SIZE = (11, 3.6) # (width, height) in inches
YEAR_FIGURE_SIZE = (11, 1.75) # one chart per year: about 3 years per landscape page

# Above this many points in one chart the points merge: plain lines instead
DENSE_POINTS = 60


# ---------------------------------------------------------------------------
# Small helpers. A leading underscore (_name) means "only used inside this file".
# ---------------------------------------------------------------------------

def _to_svg(figure: Figure) -> str:
    """Turn a finished figure into SVG text, which the pdf template embeds as an image."""
    # StringIO is a "file" kept in memory: savefig writes into it instead of onto the disk
    buffer = io.StringIO()
    # Transparent: the chart sits on the panel background of the template
    # bbox_inches = "tight" trims the empty margin around the chart
    figure.savefig(buffer, format = "svg", bbox_inches = "tight", transparent = True)
    # Read back everything that was written
    return buffer.getvalue()


def _style(axes, y_label: str | None = None, x_grid: bool = False) -> None:
    """Shared look for every chart: grid lines, tick label colours, light axis lines."""
    # Only add an axis title when one was given
    if y_label:
        axes.set_ylabel(y_label, color = TICK_COLOR, fontsize = 8, fontweight = "bold")
    # Horizontal grid lines (and vertical ones too when x_grid is True)
    axes.grid(True, axis = "both" if x_grid else "y", color = GRID_COLOR, linewidth = 0.8)
    # Draw the grid behind the lines and bars, not on top of them
    axes.set_axisbelow(True)
    # Tick labels: the numbers / dates along the axes. length = 0 hides the small tick marks
    axes.tick_params(colors = TICK_COLOR, labelsize = 7.5, length = 0, pad = 4)
    # "spines" are the 4 border lines of the plot area: hide top and right, soften left and bottom
    for side in ("top", "right"):
        axes.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        axes.spines[side].set_color(AXIS_COLOR)


def _spline(x: np.ndarray, y: np.ndarray, scale: tuple[float, float], steps: int = 8) -> tuple[np.ndarray, np.ndarray]:
    """Bezier curve through the points like Chart.js `tension` (helpers.curve splineCurve); nan breaks the line.

    scale converts data units to drawing units: Chart.js computes the control points in pixels.

    In short: matplotlib only draws straight lines between points. To get the smooth frontend look, this function
    computes many extra points along a curve between each pair of real points; drawn close together they look curved.
    Returns the (x, y) of all those extra points.
    """
    out_x, out_y = [], []

    # True where a value exists, False where it is missing (nan). "~" means "not".
    finite = ~np.isnan(y)

    # Runs of consecutive values, each drawn as its own curve
    # (finds where the True/False pattern changes, so a gap of missing values splits the line into pieces)
    edges = np.flatnonzero(np.diff(np.concatenate(([0], finite.astype(int), [0]))))

    # edges is [start1, end1, start2, end2, ...]: edges[::2] takes every 2nd item from 0, edges[1::2] every 2nd from 1
    for start, end in zip(edges[::2], edges[1::2]):
        # One piece of the line, converted to drawing units (px, py)
        px, py = x[start:end] * scale[0], y[start:end] * scale[1]

        # 1 or 2 points: nothing to curve, keep them as they are
        if len(px) < 3:
            out_x += [*(px / scale[0]), np.nan]
            out_y += [*(py / scale[1]), np.nan]
            continue

        # For every point, its previous and next neighbour (the first and last point use themselves).
        # np.r_[a, b] glues values into one array; px[:-1] is "all but the last", px[1:] is "all but the first".
        prev_x, prev_y = np.r_[px[0], px[:-1]], np.r_[py[0], py[:-1]]
        next_x, next_y = np.r_[px[1:], px[-1]], np.r_[py[1:], py[-1]]

        # Distance to the previous (d01) and to the next (d12) point
        d01 = np.hypot(px - prev_x, py - prev_y)
        d12 = np.hypot(next_x - px, next_y - py)
        total = d01 + d12

        # How far the curve's "handles" reach out from each point. errstate silences the
        # divide-by-zero warning (two points at the same place); nan_to_num turns the result into 0
        with np.errstate(invalid = "ignore", divide = "ignore"):
            fa = np.nan_to_num(TENSION * d01 / total)
            fb = np.nan_to_num(TENSION * d12 / total)

        # Control points before / after each point
        # (they pull the curve; like the handles of a curve in a drawing program)
        before_x, before_y = px - fa * (next_x - prev_x), py - fa * (next_y - prev_y)
        after_x, after_y = px + fb * (next_x - prev_x), py + fb * (next_y - prev_y)

        # Chart.js keeps control points inside the chart area: no dip below the zero line
        before_y, after_y = np.maximum(before_y, 0), np.maximum(after_y, 0)

        # t goes 0, 1/8, 2/8 ... 7/8: the positions along each segment where extra points are computed.
        # [:, None] turns it into a column, so the formulas below compute every segment at every t at once.
        t = np.linspace(0, 1, steps, endpoint = False)[:, None]

        # Each segment goes from point p0 to p3, pulled by control points p1 and p2
        p0x, p0y, p3x, p3y = px[:-1], py[:-1], px[1:], py[1:]
        p1x, p1y, p2x, p2y = after_x[:-1], after_y[:-1], before_x[1:], before_y[1:]

        # The cubic Bezier formula: a point on the curve at position t
        bx = (1 - t) ** 3 * p0x + 3 * (1 - t) ** 2 * t * p1x + 3 * (1 - t) * t ** 2 * p2x + t ** 3 * p3x
        by = (1 - t) ** 3 * p0y + 3 * (1 - t) ** 2 * t * p1y + 3 * (1 - t) * t ** 2 * p2y + t ** 3 * p3y

        # Flatten to one list in segment order, convert back to data units, add the last point,
        # then a nan so the next piece starts as a separate line
        out_x += [*(bx.T.ravel() / scale[0]), px[-1] / scale[0], np.nan]
        out_y += [*(by.T.ravel() / scale[1]), py[-1] / scale[1], np.nan]

    return np.array(out_x), np.array(out_y)


def _gradient_fill(axes, x: np.ndarray, y: np.ndarray, color: str) -> None:
    """Fill under the line fading from the line colour at the top of the chart to transparent at the bottom (frontend: 0.22 -> 0.01)."""
    # Build the shape of the area between the line and zero, without painting it (color "none")
    fill = axes.fill_between(x, y, 0, where = ~np.isnan(y), color = "none", linewidth = 0)
    paths = fill.get_paths()

    # No area (e.g. all values missing): nothing to fill
    if not paths:
        return

    # Remember the current axis ranges, imshow below would change them
    x_min, x_max = axes.get_xlim()
    y_min, y_max = axes.get_ylim()

    # A 100 x 1 pixel image; each pixel is (red, green, blue, opacity), all from 0 to 1
    gradient = np.zeros((100, 1, 4))

    # Every pixel gets the line colour...
    gradient[:, :, :3] = to_rgb(color)

    # ...with opacity going from 0.22 (top row) down to 0.01 (bottom row)
    gradient[:, :, 3] = np.linspace(0.22, 0.01, 100)[:, None]

    # matplotlib has no vector gradient: a small image clipped to the area under the line
    # (the image is stretched over the whole plot, then cut to the shape built above)
    image = axes.imshow(gradient, aspect = "auto", extent = (x_min, x_max, y_min, y_max), origin = "upper", zorder = 1)
    image.set_clip_path(Path.make_compound_path(*paths), transform = axes.transData)

    # imshow resets the limits to its extent
    axes.set_xlim(x_min, x_max)
    axes.set_ylim(y_min, y_max)


# ---------------------------------------------------------------------------
# Discharge and Q80 line charts (called from report_content.py)
# ---------------------------------------------------------------------------

def time_series_charts(dates: list[datetime], series: list[tuple[str, str | None, list[float | None]]], y_label: str) -> list[str]:
    """One line per series over dates, as one chart, or one chart per calendar year when the record spans several years.

    series: (label, method or None for observed, values).
    Yearly panels share the y range so dry and wet years compare at a glance, and run Jan to Dec so months line up.

    Returns a list of SVG texts, one per chart.
    """
    # Turn each series' values into a numpy array; a missing value (None) becomes nan.
    # "for _, _, data in series" unpacks each (label, method, values) tuple; "_" means "not needed here".
    values = [np.array([np.nan if value is None else float(value) for value in data]) for _, _, data in series]

    # The highest value of all series (nanmax skips missing values). Series with no values at all are skipped.
    # "or 1.0": if everything is 0 or missing, use 1 so the chart still has a height
    y_max = max((np.nanmax(y) for y in values if not np.all(np.isnan(y))), default = 0.0) or 1.0

    # Leave 8% room above the highest point
    y_top = y_max * 1.08

    # matplotlib places dates on the axis as numbers (days since 1970); date2num converts them
    x = date2num(dates)

    # The distinct years in the data, in order. {...} is a set: each year only once
    years = sorted({date.year for date in dates})

    # Within one year: a single chart over the data's own date range
    if len(years) <= 1:
        x_range = (x.min(), x.max()) if len(x) > 1 else None
        return [_time_series_chart(x, values, series, y_label, y_top, x_range, FIGURE_SIZE, legend = True)]

    # Several years: one chart per year
    year_of = np.array([date.year for date in dates])
    charts = []

    # enumerate gives the position (0, 1, 2, ...) together with each year
    for index, year in enumerate(years):
        # mask is True for the dates in this year; x[mask] keeps only those values
        mask = year_of == year

        # Every yearly chart spans 1 Jan to 1 Jan of the next year, so the months line up between charts
        x_range = (date2num(datetime(year, 1, 1)), date2num(datetime(year + 1, 1, 1)))
        charts.append(_time_series_chart(
            x[mask], [y[mask] for y in values], series, y_label, y_top, x_range, YEAR_FIGURE_SIZE,

            # Legend only on the first year; the year as the chart title
            legend = index == 0, title = str(year),
        ))
    return charts


def _time_series_chart(
    x: np.ndarray, values: list[np.ndarray], series: list[tuple[str, str | None, list]], y_label: str,
    y_top: float, x_range: tuple[float, float] | None, size: tuple[float, float], legend: bool, title: str | None = None,
) -> str:
    """Observed: dashed. Methods: solid with a gradient fill under the line.

    Up to DENSE_POINTS points: the frontend look, curved lines with points. Above: plain straight lines, no points and no
    fill, since the points would merge and the curve would swing between close neighbours.
    """
    # 1. Create an empty figure with one plot area (axes)
    figure = Figure(figsize = size)
    axes = figure.subplots()

    # 2. Fix the axis ranges
    if x_range:
        # "*x_range" spreads the tuple (start, end) into two separate arguments
        axes.set_xlim(*x_range)
    axes.set_ylim(0, y_top) # beginAtZero
    dense = len(x) > DENSE_POINTS

    # Drawing units of the figure, so the curve bends like Chart.js does in pixels
    x_span = (x_range[1] - x_range[0]) if x_range else 1
    scale = (size[0] / max(x_span, 1), size[1] / y_top)

    # 3. Draw one line per series (observed, then each method)
    handles, fills = [], [] # legend entries, and the areas to fill once all lines are drawn

    # zip pairs each series with its values array; enumerate adds the position (index)
    for index, ((label, method, _), y) in enumerate(zip(series, values)):
        # Observed has no method (None). A method without its own colour takes one from FALLBACK_COLORS
        # ("%" is the remainder, so the list starts over when there are more methods than colours)
        color = OBSERVED_COLOR if method is None else METHOD_COLORS.get(method, FALLBACK_COLORS[index % len(FALLBACK_COLORS)])
        style = OBSERVED_STYLE if method is None else METHOD_STYLE

        # Chart.js draws the first dataset on top: observed above the methods
        # (zorder: a higher number is drawn on top)
        zorder = 5 if method is None else 3
        if dense:
            # Many points: a thinner straight line through the values, no dots
            axes.plot(x, y, color = color, linewidth = style["linewidth"] * 0.6, linestyle = style["linestyle"], zorder = zorder)
        else:
            # Few points: the smooth curve, then a dot on each real value.
            # "**POINT_BORDER" passes the dict's entries as keyword arguments (markeredgecolor = "white", ...)
            curve_x, curve_y = _spline(x, y, scale)
            axes.plot(curve_x, curve_y, color = color, linewidth = style["linewidth"], linestyle = style["linestyle"], zorder = zorder)
            axes.plot(x, y, linestyle = "none", marker = "o", markersize = style["markersize"], color = color, zorder = zorder + 0.5, **POINT_BORDER)

            # Methods get a fill under the line, drawn after the loop
            if method is not None:
                fills.append((curve_x, curve_y, color))

        # usePointStyle legend: a dot per series
        # (an invisible line with only a dot marker, used just for the legend entry)
        handles.append(Line2D([], [], linestyle = "none", marker = "o", markersize = 6, color = color, label = label))

    # "*fill" spreads the (curve_x, curve_y, color) tuple into the 3 arguments
    for fill in fills:
        _gradient_fill(axes, *fill)

    # 4. X axis labels: tell matplotlib the x numbers are dates
    axes.xaxis_date()
    if title:
        # Yearly panel: one tick per month, the year in the title
        # (locator picks where the ticks go, formatter picks how they are written; "%b" = short month name, e.g. "Jan")
        axes.xaxis.set_major_locator(MonthLocator())
        axes.xaxis.set_major_formatter(DateFormatter("%b"))
        axes.set_title(title, loc = "left", fontsize = 9, fontweight = "bold", color = "#1f2937", pad = 4)
    else:
        # Single chart: let matplotlib choose 4 to 14 sensible date ticks and short labels
        locator = AutoDateLocator(minticks = 4, maxticks = 14)
        axes.xaxis.set_major_locator(locator)
        axes.xaxis.set_major_formatter(ConciseDateFormatter(locator, show_offset = False))

    # 5. Shared styling, the legend, then convert to SVG
    _style(axes, y_label)
    if legend:
        # Top right above the plot area, like the frontend legend (position top, align end): never covers a line
        # (bbox_anchor (1, 1.01) = right edge, just above the top; ncol = all entries on one row; frameon = no box)
        axes.legend(
            handles = handles, loc = "lower right", bbox_to_anchor = (1, 1.01), ncol = len(handles), frameon = False,
            fontsize = 7.5, labelcolor = "#4b5563", handletextpad = 0.3, columnspacing = 1.4, borderaxespad = 0,
        )
    return _to_svg(figure)


# ---------------------------------------------------------------------------
# Regression metrics bar chart (called from report_content.py)
# ---------------------------------------------------------------------------

def metrics_chart(labels: list[str], metrics: list[tuple[str, list[float | None]]]) -> str:
    """One horizontal bar panel per metric, one bar per simulation.

    labels: one name per simulation (one bar each).
    metrics: (metric title, one value per simulation), e.g. ("NSE", [0.71, 0.65]).
    """
    # Taller figure when there are more simulations (0.35 in per bar), at least 2.2 in
    figure = Figure(figsize = (11, max(2.2, 0.35 * len(labels) + 1)))

    # One row of panels, one panel per metric, side by side. sharey: all panels use the same bar positions
    panels = figure.subplots(1, len(metrics), sharey = True)

    # Bar positions 0, 1, 2, ... one per simulation
    positions = list(range(len(labels)))

    # Fill each panel with its metric
    for axes, (title, values) in zip(panels, metrics):
        # barh = horizontal bars; a missing value is drawn as 0 (no bar)
        axes.barh(positions, [0 if value is None else value for value in values], color = METHOD_COLORS["fj-mock"], height = 0.6)

        # Vertical line at 0, so negative values (e.g. NSE, PBIAS) are easy to see
        axes.axvline(0, color = AXIS_COLOR, linewidth = 0.8)
        axes.set_title(title, fontsize = 9, fontweight = "bold", color = "#1f2937")

        # Vertical grid lines only: the bars are horizontal
        _style(axes)
        axes.grid(False)
        axes.grid(True, axis = "x", color = GRID_COLOR, linewidth = 0.8)

    # Simulation names on the left of the first panel (the others share it)
    panels[0].set_yticks(positions, labels)

    # Show the first simulation at the top instead of the bottom
    panels[0].invert_yaxis()

    return _to_svg(figure)
