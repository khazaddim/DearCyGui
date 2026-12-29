"""Standalone cross-axis plot link demo; run with the project's venv Python."""

import sys
from pathlib import Path


repo_root = Path(__file__).resolve().parent
sys.path = [entry for entry in sys.path if Path(entry).resolve() != repo_root]
site_packages = Path(sys.executable).resolve().parent.parent / "Lib" / "site-packages"
if site_packages.exists():
    sys.path.insert(0, str(site_packages))

import dearcygui as dcg


LINK_COLOR = (180, 190, 210, 220)
PRIMARY = (70, 210, 255, 255)
SECONDARY = (255, 130, 75, 255)
ARROW_P1 = (80, 235, 170, 255)
ARROW_P2 = (210, 140, 255, 255)
ARROW_BOTH = (255, 210, 80, 255)
ARROW_SIZE_PX = 20.0
WARNING_SIZE_PX = 20.0
CANDLES = [
    (1, 7, 11, 6, 9),
    (2, 9, 14, 8, 13),
    (3, 13, 15, 10, 11),
    (4, 11, 13, 8, 9),
]
QUOTES = [(1.3, 1030), (2.7, 1110), (3.8, 1080), (4.7, 1150)]


def set_axes(plot):
    plot.X1.min = 0
    plot.X1.max = 6
    plot.X1.no_initial_fit = True
    plot.Y1.min = 0
    plot.Y1.max = 20
    plot.Y1.no_initial_fit = True
    plot.Y2.enabled = True
    plot.Y2.opposite = True
    plot.Y2.min = 1000
    plot.Y2.max = 1200
    plot.Y2.no_initial_fit = True
    plot.Y1.label = "Primary Y1"
    plot.Y2.label = "Secondary Y2"


def scatter_style(ctx, color):
    theme = dcg.ThemeList(ctx)
    dcg.ThemeColorImPlot(ctx, parent=theme, marker_fill=color, marker_outline=color)
    dcg.ThemeStyleImPlot(ctx, parent=theme, marker=dcg.PlotMarker.CIRCLE,
                         marker_size=9, marker_weight=2)
    return theme


def build_demo(ctx):
    with dcg.Window(ctx, label="Cross-axis plot links", primary=True,
                    no_title_bar=True, no_scrollbar=True) as window:
        with dcg.TabBar(ctx, label="Plots"):
            with dcg.Tab(ctx, label="Scatter") as scatter_tab:
                dcg.Text(ctx, value="Drag inside the plot to pan X and all enabled Y axes; "
                         "drag Y2's right-hand axis for Y2 only, or the bottom X axis for X only. "
                         "Wheel zoom follows the hovered axis. Pan Y2's marker outside for clipping. "
                         "Disable Y2 for a warning; hide the series separately to suppress the link.")
                with dcg.HorizontalLayout(ctx):
                    axis_control = dcg.Checkbox(ctx, label="Y2 enabled", value=True)
                    series_control = dcg.Checkbox(ctx, label="Y2 series shown", value=True)
                    dcg.Text(ctx, value="Gray: plain", color=LINK_COLOR)
                    dcg.Text(ctx, value="Green: p1 arrow", color=ARROW_P1)
                    dcg.Text(ctx, value="Purple: p2 arrow", color=ARROW_P2)
                    dcg.Text(ctx, value="Yellow: both arrows", color=ARROW_BOTH)
                with dcg.Plot(ctx, label="Scatter", width=-1, height=-1,
                              no_title=True) as scatter:
                    set_axes(scatter)
                    primary = dcg.PlotScatter(ctx, X=[1, 2, 3, 4], Y=[6, 10, 14, 17],
                                              label="Primary", theme=scatter_style(ctx, PRIMARY))
                    secondary = dcg.PlotScatter(ctx, X=[3, 4, 5, 5.5], Y=[1040, 1100, 1160, 1180],
                                                axes=(dcg.Axis.X1, dcg.Axis.Y2),
                                                label="Secondary", theme=scatter_style(ctx, SECONDARY))
                    with dcg.DrawInPlot(ctx, no_legend=True, ignore_fit=True):
                        link = dcg.DrawPlotLink(ctx, p1=(2, 10), p2=(4, 1100),
                                                p2_axes=(dcg.Axis.X1, dcg.Axis.Y2),
                                                color=LINK_COLOR, thickness_px=2,
                                                warn_on_missing_endpoint=True,
                                                warning_size_px=WARNING_SIZE_PX)
                        p1_arrow = dcg.DrawPlotLink(ctx, p1=(1, 6), p2=(3, 1040),
                                                    p2_axes=(dcg.Axis.X1, dcg.Axis.Y2),
                                                    color=ARROW_P1, thickness_px=2,
                                                    arrow_p1=True, arrow_size_px=ARROW_SIZE_PX)
                        p2_arrow = dcg.DrawPlotLink(ctx, p1=(3, 14), p2=(5, 1160),
                                                    p2_axes=(dcg.Axis.X1, dcg.Axis.Y2),
                                                    color=ARROW_P2, thickness_px=2,
                                                    arrow_p2=True, arrow_size_px=ARROW_SIZE_PX)
                        both_arrows = dcg.DrawPlotLink(ctx, p1=(4, 17), p2=(5.5, 1180),
                                                       p2_axes=(dcg.Axis.X1, dcg.Axis.Y2),
                                                       color=ARROW_BOTH, thickness_px=2,
                                                       arrow_p1=True, arrow_p2=True,
                                                       arrow_size_px=ARROW_SIZE_PX)
                        scatter_links = [link, p1_arrow, p2_arrow, both_arrows]
                def axis_changed(sender, target, value):
                    scatter.Y2.enabled = value
                def series_changed(sender, target, value):
                    secondary.show = value
                    for scatter_link in scatter_links:
                        scatter_link.show = value
                axis_control.callback = axis_changed
                series_control.callback = series_changed

            with dcg.Tab(ctx, label="Candles and Quotes") as candles_tab:
                dcg.Text(ctx, value="The link joins candle 2's close to quote 2's center. "
                         "Drag Y2's right-hand axis (or zoom there) to move only the quote end. "
                         "Dragging inside pans X and all enabled Y axes. Both glyph types are custom drawings.")
                with dcg.Plot(ctx, label="Candles and Quotes", width=-1, height=-1,
                              no_title=True) as candles:
                    set_axes(candles)
                    with dcg.DrawInPlot(ctx, no_legend=True):
                        for x, opening, high, low, close in CANDLES:
                            color = (65, 210, 140, 255) if close >= opening else (240, 85, 105, 255)
                            dcg.DrawLine(ctx, p1=(x, low), p2=(x, high), color=color, thickness=-1.5)
                            dcg.DrawRect(ctx, pmin=(x - .22, min(opening, close)),
                                         pmax=(x + .22, max(opening, close)),
                                         color=color, fill=color, thickness=-1)
                    with dcg.DrawInPlot(ctx, axes=(dcg.Axis.X1, dcg.Axis.Y2), no_legend=True):
                        for x, value in QUOTES:
                            dcg.DrawCircle(ctx, center=(x, value), radius=-5,
                                           color=SECONDARY, fill=SECONDARY, thickness=-1)
                    with dcg.DrawInPlot(ctx, no_legend=True, ignore_fit=True):
                        candle_link = dcg.DrawPlotLink(ctx, p1=(2, 13), p2=QUOTES[1],
                                                       p2_axes=(dcg.Axis.X1, dcg.Axis.Y2),
                                                       color=LINK_COLOR, thickness_px=2,
                                                       arrow_p2=True, arrow_size_px=ARROW_SIZE_PX,
                                                       warn_on_missing_endpoint=True,
                                                       warning_size_px=WARNING_SIZE_PX)
    return window, scatter_tab, candles_tab, scatter, candles, primary, secondary, link, candle_link


def main():
    ctx = dcg.Context()
    ctx.viewport.initialize(visible=True, width=1100, height=750, maximized=True,
                            title="Cross-axis plot links")
    build_demo(ctx)
    try:
        while ctx.running:
            ctx.viewport.render_frame()
    finally:
        ctx.queue.shutdown(wait=True)
        ctx.viewport.destroy()


if __name__ == "__main__":
    main()
