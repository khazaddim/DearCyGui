"""Standalone cross-axis plot link demo; run with the project's venv Python."""

import math
import sys
from collections import deque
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
WARMUP_FRAMES = 30
SAMPLE_FRAMES = 120
MAX_PERFORMANCE_LINKS = 4000
CANDLES = [
    (1, 7, 11, 6, 9),
    (2, 9, 14, 8, 13),
    (3, 13, 15, 10, 11),
    (4, 11, 13, 8, 9),
]
QUOTES = [(1.3, 1030), (2.7, 1110), (3.8, 1080), (4.7, 1150)]
GROUP_REFERENCES = (
    ((2, 10), (4, 1100)),
    ((dcg.Axis.X1, dcg.Axis.Y1), (dcg.Axis.X1, dcg.Axis.Y2)),
)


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


class PerformanceComparison:
    """Keep the workload stable between control changes and sample rendered frames."""

    def __init__(self, ctx, other_tabs):
        self.ctx = ctx
        self.links = []
        self.samples = deque(maxlen=SAMPLE_FRAMES)
        self.warmup = 0
        self.sample_frames = 0
        self.selected_tab = None
        self.reset_requested = False
        self.settings = (0, "Straight", 40.0, 0.5, ctx.viewport.vsync, False, False)
        with dcg.Tab(ctx, label="Performance") as self.tab:
            dcg.Text(ctx, value="Viewport timings include demo overhead, not isolated link or GPU time. "
                     "Keep settings fixed; disable vsync.")
            dcg.Text(ctx, value="0 links is an approximate baseline. Compare after 120 samples; "
                     "pan or zoom to observe interaction.")
            with dcg.HorizontalLayout(ctx):
                self.count = dcg.Slider(ctx, label="Links", min_value=0,
                                        max_value=MAX_PERFORMANCE_LINKS, value=0,
                                        print_format="%.0f", keyboard_clamped=True, width=160)
                for count in (0, 100, 1000, 2000):
                    dcg.Button(ctx, label=str(count),
                               callback=lambda s, t, d, n=count: setattr(self.count, "value", n))
                self.mode = dcg.RadioButton(ctx, label="Mode", items=("Straight", "Curved"),
                                            value="Straight", horizontal=True)
                self.vsync = dcg.Checkbox(ctx, label="VSync", value=ctx.viewport.vsync)
                dcg.Button(ctx, label="Reset measurement", callback=self.request_reset)
            with dcg.HorizontalLayout(ctx):
                self.bend = dcg.Slider(ctx, label="Curve bend (px)", min_value=1, max_value=200,
                                       value=40, print_format="%.0f", keyboard_clamped=True, width=160)
                self.bias = dcg.Slider(ctx, label="Curve bias", min_value=0, max_value=1,
                                       value=0.5, print_format="%.2f", keyboard_clamped=True, width=160)
                self.adaptive = dcg.Checkbox(ctx, label="Adaptive bend", value=False)
                self.outward = dcg.Checkbox(ctx, label="Bow away from group", value=False)
            self.status = dcg.Text(ctx, value="Warmup: 0/30; samples: 0/120")
            self.timings = dcg.Text(ctx, value="Viewport timings: waiting for 120 samples")
            self.geometry = dcg.Text(ctx, value="Rendered vertices: 0; indices: 0")
            with dcg.Plot(ctx, label="Performance", width=-1, height=-1, no_title=True) as plot:
                set_axes(plot)
                with dcg.DrawInPlot(ctx, no_legend=True, ignore_fit=True) as self.overlay:
                    pass
        self.tabs = (*other_tabs, self.tab)

    def request_reset(self, sender, target, value):
        self.reset_requested = True

    def reset(self):
        self.samples.clear()
        self.warmup = 0
        self.sample_frames = 0

    def update_workload(self, settings):
        count, mode, bend, bias, vsync, adaptive, outward = settings
        _, old_mode, old_bend, old_bias, old_vsync, old_adaptive, old_outward = self.settings
        if vsync != old_vsync:
            self.ctx.viewport.vsync = vsync
        while len(self.links) > count:
            self.links.pop().delete_item()
        effective_bend = bend if mode == "Curved" else 0.0
        old_effective_bend = old_bend if old_mode == "Curved" else 0.0
        if (effective_bend != old_effective_bend or bias != old_bias or
                adaptive != old_adaptive or outward != old_outward):
            for link in self.links:
                if effective_bend != old_effective_bend:
                    link.bend_px = effective_bend
                if bias != old_bias:
                    link.curve_bias = bias
                if adaptive != old_adaptive:
                    link.bend_ratio = 0.15 if adaptive else None
                if outward != old_outward:
                    link.curve_references = GROUP_REFERENCES if outward else ((), ())
        for i in range(len(self.links), count):
            # Integer modular sequences make every prefix repeatable in both modes.
            p1 = (0.25 + 2.5 * ((i * 37) % 997) / 996,
                  2.0 + 16.0 * ((i * 83) % 991) / 990)
            p2 = (3.25 + 2.5 * ((i * 71) % 983) / 982,
                  1020.0 + 160.0 * ((i * 109) % 977) / 976)
            self.links.append(dcg.DrawPlotLink(
                self.ctx, parent=self.overlay, p1=p1, p2=p2,
                p2_axes=(dcg.Axis.X1, dcg.Axis.Y2), color=LINK_COLOR,
                thickness_px=1.5, bend_px=effective_bend, curve_bias=bias,
                bend_ratio=0.15 if adaptive else None,
                curve_references=GROUP_REFERENCES if outward else ((), ())))
        self.settings = settings

    def display(self, metrics):
        count = len(self.samples)
        self.status.value = (f"Warmup: {self.warmup}/{WARMUP_FRAMES}; "
                             f"samples: {count}/{SAMPLE_FRAMES}; "
                             f"VSync requested: {'on' if self.settings[4] else 'off'}")
        self.geometry.value = (f"Viewport rendered vertices: {metrics.rendered_vertices}; "
                               f"indices: {metrics.rendered_indices}")
        if count < SAMPLE_FRAMES:
            self.timings.value = "Viewport timings: waiting for 120 samples"
            return
        rendering = [sample[0] for sample in self.samples]
        whole_frame = [sample[1] for sample in self.samples]
        rank = math.ceil(0.95 * count) - 1
        render_mean = sum(rendering) / count
        frame_mean = sum(whole_frame) / count
        fps = 1.0 / frame_mean if frame_mean > 0 else 0.0
        self.timings.value = (
            f"Viewport CPU rendering mean/p95: {render_mean * 1000:.3f}/"
            f"{sorted(rendering)[rank] * 1000:.3f} ms; "
            f"whole frame mean/p95: {frame_mean * 1000:.3f}/"
            f"{sorted(whole_frame)[rank] * 1000:.3f} ms; {fps:.1f} FPS")

    def after_frame(self, metrics):
        selected_tab = next((tab for tab in self.tabs if tab.value), None)
        settings = (int(self.count.value), self.mode.value, self.bend.value,
                    self.bias.value, self.vsync.value, self.adaptive.value, self.outward.value)
        changed = settings != self.settings or selected_tab is not self.selected_tab
        if settings != self.settings:
            self.update_workload(settings)
        if changed or self.reset_requested:
            self.selected_tab = selected_tab
            self.reset_requested = False
            self.reset()
            self.display(metrics)
            return
        if selected_tab is not self.tab:
            return
        if self.warmup < WARMUP_FRAMES:
            self.warmup += 1
            if self.warmup % 10 == 0:
                self.display(metrics)
            return
        self.samples.append((metrics.delta_rendering, metrics.delta_whole_frame))
        self.sample_frames += 1
        # Update the display periodically rather than churning properties every frame.
        if self.sample_frames % 10 == 0:
            self.display(metrics)


def build_demo(ctx):
    with dcg.Window(ctx, label="Cross-axis plot links", primary=True,
                    no_title_bar=True, no_scrollbar=True) as window:
        with dcg.TabBar(ctx, label="Plots"):
            with dcg.Tab(ctx, label="Scatter") as scatter_tab:
                dcg.Text(ctx, value="Drag the plot or an axis to pan; wheel to zoom. "
                         "Disable Y2 for a warning; hide the series to hide links.")
                with dcg.HorizontalLayout(ctx):
                    axis_control = dcg.Checkbox(ctx, label="Y2 enabled", value=True)
                    series_control = dcg.Checkbox(ctx, label="Y2 series shown", value=True)
                    dcg.Text(ctx, value="Gray: plain", color=LINK_COLOR)
                    dcg.Text(ctx, value="Green: p1 arrow", color=ARROW_P1)
                    dcg.Text(ctx, value="Purple: p2 arrow", color=ARROW_P2)
                    dcg.Text(ctx, value="Yellow: both arrows", color=ARROW_BOTH)
                with dcg.HorizontalLayout(ctx):
                    scatter_bend = dcg.Slider(ctx, label="Arrow bend (px)", min_value=-150,
                                              max_value=150, value=60, print_format="%.0f",
                                              keyboard_clamped=True, width=200)
                    scatter_bias = dcg.Slider(ctx, label="Arrow bias", min_value=0, max_value=1,
                                              value=0.5, print_format="%.2f",
                                              keyboard_clamped=True, width=200)
                    scatter_adaptive = dcg.Checkbox(ctx, label="Adaptive bend", value=False)
                    scatter_outward = dcg.Checkbox(ctx, label="Bow away from group", value=False)
                dcg.Text(ctx, value="Gray stays straight. Adaptive: 0.15, max 60 px. "
                         "Green and purple bow away from the group.")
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
                                                    color=ARROW_P1, thickness_px=2, bend_px=60,
                                                    arrow_p1=True, arrow_size_px=ARROW_SIZE_PX)
                        p2_arrow = dcg.DrawPlotLink(ctx, p1=(3, 14), p2=(5, 1160),
                                                    p2_axes=(dcg.Axis.X1, dcg.Axis.Y2),
                                                    color=ARROW_P2, thickness_px=2, bend_px=60,
                                                    arrow_p2=True, arrow_size_px=ARROW_SIZE_PX)
                        both_arrows = dcg.DrawPlotLink(ctx, p1=(4, 17), p2=(5.5, 1180),
                                                       p2_axes=(dcg.Axis.X1, dcg.Axis.Y2),
                                                       color=ARROW_BOTH, thickness_px=2, bend_px=60,
                                                       arrow_p1=True, arrow_p2=True,
                                                       arrow_size_px=ARROW_SIZE_PX)
                        scatter_links = [link, p1_arrow, p2_arrow, both_arrows]
                def axis_changed(sender, target, value):
                    scatter.Y2.enabled = value
                def series_changed(sender, target, value):
                    secondary.show = value
                    for scatter_link in scatter_links:
                        scatter_link.show = value
                def bend_changed(sender, target, value):
                    for arrow_link in (p1_arrow, p2_arrow, both_arrows):
                        arrow_link.bend_px = value
                def bias_changed(sender, target, value):
                    for arrow_link in (p1_arrow, p2_arrow, both_arrows):
                        arrow_link.curve_bias = value
                def adaptive_changed(sender, target, value):
                    for arrow_link in (p1_arrow, p2_arrow, both_arrows):
                        arrow_link.bend_ratio = 0.15 if value else None
                def outward_changed(sender, target, value):
                    for arrow_link in (p1_arrow, p2_arrow, both_arrows):
                        arrow_link.curve_references = GROUP_REFERENCES if value else ((), ())
                axis_control.callback = axis_changed
                series_control.callback = series_changed
                scatter_bend.callback = bend_changed
                scatter_bias.callback = bias_changed
                scatter_adaptive.callback = adaptive_changed
                scatter_outward.callback = outward_changed

            with dcg.Tab(ctx, label="Candles and Quotes") as candles_tab:
                dcg.Text(ctx, value="Candle 2 close to quote 2 center. "
                         "Drag or zoom Y2 on the right to move only the quote end.")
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
                                                       bend_px=45, curve_bias=0.35,
                                                       arrow_p2=True, arrow_size_px=ARROW_SIZE_PX,
                                                       warn_on_missing_endpoint=True,
                                                       warning_size_px=WARNING_SIZE_PX)
            performance = PerformanceComparison(ctx, (scatter_tab, candles_tab))
        window.user_data = performance
    return window, scatter_tab, candles_tab, scatter, candles, primary, secondary, link, candle_link


def main():
    ctx = dcg.Context()
    ctx.viewport.initialize(visible=True, width=1100, height=750, maximized=True,
                            wait_for_input=False, title="Cross-axis plot links")
    window, *_ = build_demo(ctx)
    performance = window.user_data
    try:
        while ctx.running:
            ctx.viewport.render_frame()
            performance.after_frame(ctx.viewport.metrics)
    finally:
        ctx.queue.shutdown(wait=True)
        ctx.viewport.destroy()


if __name__ == "__main__":
    main()
