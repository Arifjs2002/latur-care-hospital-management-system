"""
charts.py
---------
Matplotlib chart builders shared by the dashboard, the reports screen and
PDF exports. We use matplotlib.figure.Figure directly (not pyplot) so no
global figures are kept in memory when screens are switched.
"""

import io

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

import config
from utils.formatters import indian_number_format

PALETTE = [config.TEAL, config.BLUE, "#F59E0B", "#8B5CF6", "#EC4899", "#14B8A6", "#64748B", "#EF4444"]
STATUS_COLORS = {
    "Pending": "#F59E0B", "Confirmed": config.BLUE, "Completed": config.TEAL, "Cancelled": "#EF4444",
    "In Stock": config.TEAL, "Low Stock": "#F59E0B", "Out of Stock": "#64748B",
    "Expiring Soon": "#8B5CF6", "Expired": "#EF4444",
}


def theme_colors(dark=False):
    if dark:
        return {"bg": config.NAVY_LIGHT, "fg": "#E2E8F0", "muted": "#94A3B8", "grid": "#334155"}
    return {"bg": config.WHITE, "fg": config.NAVY, "muted": config.SLATE_500, "grid": config.SLATE_200}


def new_figure(width=5.0, height=2.6, dark=False):
    colors = theme_colors(dark)
    figure = Figure(figsize=(width, height), dpi=100, facecolor=colors["bg"])
    return figure, colors


def _style_axes(ax, colors):
    ax.set_facecolor(colors["bg"])
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(colors["grid"])
    ax.tick_params(colors=colors["muted"], labelsize=8, length=0)
    ax.yaxis.grid(True, color=colors["grid"], linewidth=0.8)
    ax.set_axisbelow(True)


def draw_bar(figure, colors, labels, values, title=None, currency=False, color=None, rotate=False):
    ax = figure.add_subplot(111)
    _style_axes(ax, colors)
    bar_colors = [STATUS_COLORS.get(label, color or config.TEAL) for label in labels]
    bars = ax.bar(range(len(values)), values, color=bar_colors, width=0.55, zorder=2)
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=30 if rotate else 0, ha="right" if rotate else "center")
    if currency:
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: "₹" + indian_number_format(v, 0)))
    top = max(values) if values and max(values) > 0 else 1
    ax.set_ylim(0, top * 1.18)
    for bar, value in zip(bars, values):
        if value:
            text = ("₹" + indian_number_format(value, 0)) if currency else f"{value:g}"
            ax.annotate(text, (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                        ha="center", va="bottom", fontsize=7, color=colors["fg"],
                        xytext=(0, 2), textcoords="offset points")
    if title:
        ax.set_title(title, fontsize=10, color=colors["fg"], loc="left", fontweight="bold")
    figure.tight_layout()
    return ax


def draw_donut(figure, colors, labels, values, title=None):
    ax = figure.add_subplot(111)
    ax.set_facecolor(colors["bg"])
    total = sum(values)
    if not total:
        ax.text(0.5, 0.5, "No data", ha="center", va="center", color=colors["muted"])
        ax.axis("off")
        return ax
    slice_colors = [STATUS_COLORS.get(label, PALETTE[i % len(PALETTE)]) for i, label in enumerate(labels)]
    wedges, _ = ax.pie(values, colors=slice_colors, startangle=90, counterclock=False,
                       wedgeprops={"width": 0.38, "edgecolor": colors["bg"], "linewidth": 2})
    ax.text(0, 0.06, f"{total:,}", ha="center", va="center", fontsize=15, fontweight="bold",
            color=colors["fg"])
    ax.text(0, -0.2, "total", ha="center", va="center", fontsize=8, color=colors["muted"])
    ax.legend(wedges, [f"{label}  ({value})" for label, value in zip(labels, values)],
              loc="center left", bbox_to_anchor=(1.0, 0.5), frameon=False, fontsize=8,
              labelcolor=colors["fg"])
    ax.set_aspect("equal")
    if title:
        ax.set_title(title, fontsize=10, color=colors["fg"], loc="left", fontweight="bold")
    # Keep the doughnut on the left and leave room for the legend on the right
    figure.subplots_adjust(left=0.02, right=0.58, top=0.9 if title else 0.97, bottom=0.03)
    return ax


def draw_chart_spec(figure, colors, spec):
    """Draw a chart described by a report's chart dictionary."""
    if spec["type"] == "pie":
        return draw_donut(figure, colors, spec["labels"], spec["values"], spec.get("title"))
    currency = "₹" in spec.get("title", "")
    return draw_bar(figure, colors, spec["labels"], spec["values"], spec.get("title"),
                    currency=currency, rotate=len(spec["labels"]) > 6)


def chart_png_bytes(spec, width=9.0, height=3.2):
    """Render a chart spec to PNG bytes (used for PDF exports)."""
    figure, colors = new_figure(width, height)
    FigureCanvasAgg(figure)
    draw_chart_spec(figure, colors, spec)
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png", dpi=150, facecolor=figure.get_facecolor())
    buffer.seek(0)
    return buffer
