import importlib.util
from pathlib import Path
import time

import dearcygui as dcg
import numpy as np
import pytest


MAGENTA = (255, 0, 255, 255)
CYAN = (0, 255, 255, 255)
ORANGE = (255, 120, 0, 255)
GREEN = (13, 241, 67, 255)
AMBER = (255, 180, 45, 255)


@pytest.fixture
def ctx():
    context = dcg.Context()
    context.viewport.initialize(visible=False, width=900, height=700,
                                retrieve_framebuffer=True, always_submit_to_gpu=True)
    yield context
    context.queue.shutdown(wait=True)
    context.viewport.destroy()


def render(ctx, count=3):
    for _ in range(count):
        ctx.viewport.render_frame()


def image(ctx):
    return np.asarray(ctx.viewport.framebuffer.read())[::-1].copy()


def pixels(frame, color):
    r, g, b = color[:3]
    return ((frame[:, :, 0] == r) & (frame[:, :, 1] == g) &
            (frame[:, :, 2] == b))


def center(frame, color):
    y, x = np.where(pixels(frame, color))
    assert len(x) > 0
    return np.array([np.mean(x), np.mean(y)])


def count(frame, color):
    return int(pixels(frame, color).sum())


def warning_mask(frame):
    r, g, b = frame[:, :, 0], frame[:, :, 1], frame[:, :, 2]
    return ((r > AMBER[0] - 35) & (g > AMBER[1] - 40) & (g < AMBER[1] + 35) &
            (b > AMBER[2] - 25) & (b < AMBER[2] + 35))


def warning_count(frame):
    return int(warning_mask(frame).sum())


def warning_center(frame):
    y, x = np.where(warning_mask(frame))
    assert len(x) > 0
    return np.array([np.mean(x), np.mean(y)])


def warning_span(frame):
    y, x = np.where(warning_mask(frame))
    assert len(x) > 0
    return max(x) - min(x), max(y) - min(y)


def plot(ctx, secondary=True):
    window = dcg.Window(ctx, label="Link", primary=True)
    target = dcg.Plot(ctx, parent=window, width=650, height=450, no_legend=True,
                      no_mouse_pos=True)
    target.X1.min, target.X1.max = 0, 10
    target.Y1.min, target.Y1.max = 0, 10
    target.X1.no_initial_fit = target.Y1.no_initial_fit = True
    if secondary:
        target.Y2.enabled = True
        target.Y2.opposite = True
        target.Y2.min, target.Y2.max = 100, 200
        target.Y2.no_initial_fit = True
    return target


def marker(ctx, parent, point, color):
    return dcg.DrawCircle(ctx, parent=parent, center=point, radius=-7,
                          color=color, thickness=-2, segments=24)


def overlay(ctx, target, **kwargs):
    return dcg.DrawInPlot(ctx, parent=target, no_legend=True, **kwargs)


def markers(ctx, target):
    primary = overlay(ctx, target)
    secondary = overlay(ctx, target, axes=(dcg.Axis.X1, dcg.Axis.Y2))
    marker(ctx, primary, (2, 3), CYAN)
    marker(ctx, secondary, (7, 150), ORANGE)
    return primary, secondary


def link(ctx, parent, **kwargs):
    return dcg.DrawPlotLink(ctx, parent=parent, p1=(2, 3), p2=(7, 150),
                            p2_axes=(dcg.Axis.X1, dcg.Axis.Y2),
                            color=MAGENTA, thickness_px=2, **kwargs)


def assert_link_ends(frame, link_color=MAGENTA):
    y, x = np.where(pixels(frame, link_color))
    assert len(x) > 10
    for color in (CYAN, ORANGE):
        point = center(frame, color)
        assert min((x - point[0]) ** 2 + (y - point[1]) ** 2) < 5


def extra_near(frame, baseline, point, radius=15):
    y, x = np.where(pixels(frame, MAGENTA) & ~pixels(baseline, MAGENTA))
    return int(((x - point[0]) ** 2 + (y - point[1]) ** 2 < radius ** 2).sum())


def assert_arrow_corners(frame, tip, other, size=10):
    y, x = np.where(pixels(frame, MAGENTA))
    direction = (other - tip) / np.linalg.norm(other - tip)
    perpendicular = np.array([-direction[1], direction[0]])
    base = tip + direction * size
    for corner in (base + perpendicular * size / 2, base - perpendicular * size / 2):
        assert min((x - corner[0]) ** 2 + (y - corner[1]) ** 2) <= 4


def test_api_atomic_updates_and_axis_conversion():
    ctx = dcg.Context()
    item = dcg.DrawPlotLink(ctx, attach=False)
    assert item.p1 == (0, 0) and item.p2 == (0, 0)
    assert item.p1_axes == item.p2_axes == (dcg.Axis.X1, dcg.Axis.Y1)
    assert item.color == [1, 1, 1, 1]
    assert item.thickness_px == 1 and item.warn_on_missing_endpoint is False
    assert item.warning_size_px == 20
    assert item.arrow_p1 is False and item.arrow_p2 is False and item.arrow_size_px == 10
    item.configure(p1=(1, 2), p2=dcg.Coord(3, 4), p1_axes=("x3", 5),
                   p2_axes=(1, "y2"), color=(15, 20, 25, 30),
                   thickness_px=2.5, warn_on_missing_endpoint=True, warning_size_px=28,
                   arrow_p1=True, arrow_p2=True, arrow_size_px=14)
    assert item.p1 == (1, 2) and item.p2 == (3, 4)
    assert item.p1_axes == (dcg.Axis.X3, dcg.Axis.Y3)
    assert item.p2_axes == (dcg.Axis.X2, dcg.Axis.Y2)
    assert item.color == pytest.approx([15 / 255, 20 / 255, 25 / 255, 30 / 255])
    assert item.thickness_px == 2.5 and item.warn_on_missing_endpoint is True
    assert item.warning_size_px == 28
    assert item.arrow_p1 is True and item.arrow_p2 is True and item.arrow_size_px == 14
    for prop, bad in (
        ("p1", (9,)), ("p1", (9, 8, 7)), ("p2", (9, "bad")),
        ("p2", "12"), ("p1_axes", (1,)), ("p2_axes", (1, 3, 4)),
        ("p1_axes", (3, 4)), ("p2_axes", (1, 2)),
        ("p1_axes", (0, "bad")), ("p2_axes", (0, 4294967296)),
        ("thickness_px", 0), ("thickness_px", -1),
        ("thickness_px", float("nan")), ("thickness_px", float("inf")),
        ("arrow_size_px", 0), ("arrow_size_px", -1),
        ("arrow_size_px", float("nan")), ("arrow_size_px", float("inf")),
        ("warning_size_px", 0), ("warning_size_px", -1),
        ("warning_size_px", float("nan")), ("warning_size_px", float("inf")),
    ):
        previous = getattr(item, prop)
        with pytest.raises((TypeError, ValueError)):
            setattr(item, prop, bad)
        assert getattr(item, prop) == previous
    item.p1 = (float("nan"), 2)
    assert np.isnan(item.p1.x)
    assert item.p1.y == 2


def test_arrowheads_select_endpoints_and_follow_current_transforms(ctx):
    target = plot(ctx)
    markers(ctx, target)
    item = link(ctx, overlay(ctx, target))
    render(ctx, 5)
    plain = image(ctx)
    p1, p2 = center(plain, CYAN), center(plain, ORANGE)
    item.arrow_p1 = True
    render(ctx)
    first = image(ctx)
    assert extra_near(first, plain, p1) > 8
    assert extra_near(first, plain, p2) == 0
    assert_arrow_corners(first, p1, p2)
    item.arrow_p1, item.arrow_p2 = False, True
    render(ctx)
    second = image(ctx)
    assert extra_near(second, plain, p1) == 0
    assert extra_near(second, plain, p2) > 8
    assert_arrow_corners(second, p2, p1)
    item.arrow_p1 = True
    render(ctx)
    both = image(ctx)
    assert extra_near(both, plain, p1) > 8
    assert extra_near(both, plain, p2) > 8

    item.arrow_p1 = item.arrow_p2 = False
    target.Y2.min, target.Y2.max = 125, 225
    render(ctx)
    plain = image(ctx)
    p1, p2 = center(plain, CYAN), center(plain, ORANGE)
    item.arrow_p1 = item.arrow_p2 = True
    render(ctx)
    moved = image(ctx)
    assert extra_near(moved, plain, p1) > 8
    assert extra_near(moved, plain, p2) > 8
    assert np.linalg.norm(center(moved, CYAN) - center(first, CYAN)) <= 2
    assert abs(center(moved, ORANGE)[1] - center(first, ORANGE)[1]) > 25
    assert_arrow_corners(moved, p1, p2)
    assert_arrow_corners(moved, p2, p1)
    target.Y2.min, target.Y2.max = 140, 160
    render(ctx)
    zoomed = image(ctx)
    p1, p2 = center(zoomed, CYAN), center(zoomed, ORANGE)
    assert_arrow_corners(zoomed, p1, p2)
    assert_arrow_corners(zoomed, p2, p1)
    target.Y2.min, target.Y2.max = 125, 225
    render(ctx)
    p1, p2 = center(moved, CYAN), center(moved, ORANGE)
    item.arrow_size_px = 18
    render(ctx)
    larger = image(ctx)
    assert extra_near(larger, plain, p1, 22) > extra_near(moved, plain, p1, 22)
    assert extra_near(larger, plain, p2, 22) > extra_near(moved, plain, p2, 22)

    item.arrow_p1 = item.arrow_p2 = False
    render(ctx)
    assert np.array_equal(pixels(image(ctx), MAGENTA), pixels(plain, MAGENTA))


def test_arrowheads_short_coincident_missing_and_clipped(ctx):
    target = plot(ctx)
    item = link(ctx, overlay(ctx, target), arrow_p1=True, arrow_p2=True, arrow_size_px=20)
    item.p1, item.p2 = (4, 5), (4.05, 5)
    item.p2_axes = (dcg.Axis.X1, dcg.Axis.Y1)
    render(ctx, 5)
    short = image(ctx)
    y, x = np.where(pixels(short, MAGENTA))
    assert len(x) > 0
    assert max(x) - min(x) <= 6 and max(y) - min(y) <= 6
    item.p2 = item.p1
    render(ctx)
    coincident = image(ctx)
    item.arrow_p1 = item.arrow_p2 = False
    render(ctx)
    assert np.array_equal(pixels(image(ctx), MAGENTA), pixels(coincident, MAGENTA))

    item.p1, item.p2 = (2, 3), (7, 150)
    item.p2_axes = (dcg.Axis.X1, dcg.Axis.Y2)
    item.warn_on_missing_endpoint = True
    item.p2 = (float("nan"), 150)
    render(ctx)
    warning = image(ctx)
    assert warning_count(warning) > 0 and count(warning, MAGENTA) == 0
    item.arrow_p1 = item.arrow_p2 = True
    render(ctx)
    assert np.array_equal(warning_mask(image(ctx)), warning_mask(warning))
    assert count(image(ctx), MAGENTA) == 0

    item.p2 = (7, 300)
    item.arrow_p1 = item.arrow_p2 = False
    render(ctx)
    clipped = image(ctx)
    item.arrow_p2 = True
    render(ctx)
    frame = image(ctx)
    assert np.array_equal(pixels(frame, MAGENTA), pixels(clipped, MAGENTA))
    y, x = np.where(pixels(frame, MAGENTA))
    pos, size = target.state.content_pos, target.state.content_region_avail
    assert np.all(x >= pos.x - 1) and np.all(x <= pos.x + size.x + 1)
    assert np.all(y >= pos.y - 1) and np.all(y <= pos.y + size.y + 1)
    item.p2 = (7, 200.5)
    item.arrow_p2 = False
    render(ctx)
    clipped = image(ctx)
    item.arrow_p2 = True
    render(ctx)
    frame = image(ctx)
    assert count(frame, MAGENTA) > count(clipped, MAGENTA)
    y, x = np.where(pixels(frame, MAGENTA))
    assert np.all(x >= pos.x - 1) and np.all(x <= pos.x + size.x + 1)
    assert np.all(y >= pos.y - 1) and np.all(y <= pos.y + size.y + 1)


def test_render_alignment_axis_changes_and_recovery(ctx):
    target = plot(ctx)
    target.Y3.enabled = True
    target.Y3.opposite = True
    target.Y3.min, target.Y3.max = 1000, 2000
    target.Y3.no_initial_fit = True
    target.X2.enabled = True
    target.X2.min, target.X2.max = 0, 10
    target.X2.no_initial_fit = True
    primary, secondary = markers(ctx, target)
    item = link(ctx, overlay(ctx, target))
    render(ctx)
    initial = image(ctx)
    assert_link_ends(initial)
    p1 = center(initial, CYAN)
    p2 = center(initial, ORANGE)

    # The isolated Y2 change is observed in the first frame that reflects it.
    target.Y2.min, target.Y2.max = 125, 225
    render(ctx, 1)
    moved = image(ctx)
    assert np.linalg.norm(center(moved, CYAN) - p1) <= 2
    assert abs(center(moved, ORANGE)[1] - p2[1]) > 25
    assert_link_ends(moved)

    secondary.axes = (dcg.Axis.X1, dcg.Axis.Y3)
    secondary.children[0].center = (7, 1500)
    item.p2, item.p2_axes = (7, 1500), (dcg.Axis.X1, dcg.Axis.Y3)
    render(ctx)
    before = image(ctx)
    assert_link_ends(before)
    target.Y3.min, target.Y3.max = 1250, 2250
    render(ctx, 1)
    after = image(ctx)
    assert np.linalg.norm(center(after, CYAN) - center(before, CYAN)) <= 2
    assert abs(center(after, ORANGE)[1] - center(before, ORANGE)[1]) > 25
    assert_link_ends(after)

    secondary.axes = (dcg.Axis.X2, dcg.Axis.Y3)
    item.p2_axes = (dcg.Axis.X2, dcg.Axis.Y3)
    render(ctx)
    before = image(ctx)
    assert_link_ends(before)
    target.X2.min, target.X2.max = 2, 12
    render(ctx, 1)
    after = image(ctx)
    assert np.linalg.norm(center(after, CYAN) - center(before, CYAN)) <= 2
    assert abs(center(after, ORANGE)[0] - center(before, ORANGE)[0]) > 25
    assert_link_ends(after)

    target.Y3.enabled = False
    render(ctx)
    assert count(image(ctx), MAGENTA) == 0
    target.Y3.enabled = True
    render(ctx)
    assert_link_ends(image(ctx))
    target.width = 700
    render(ctx)
    assert_link_ends(image(ctx))
    item.p2 = (float("inf"), 1500)
    render(ctx)
    assert count(image(ctx), MAGENTA) == 0
    item.p2 = (7, 1500)
    render(ctx)
    assert_link_ends(image(ctx))


def test_secondary_axis_mouse_drag_moves_only_its_endpoint(ctx):
    target = plot(ctx)
    markers(ctx, target)
    link(ctx, overlay(ctx, target))
    render(ctx, 5)
    before = image(ctx)
    pos, size = target.state.content_pos, target.state.content_region_avail
    y = pos.y + size.y * .5
    axis_x = None
    for x in list(range(int(pos.x + size.x + 2), int(pos.x + size.x + 40), 4)) + \
             list(range(int(pos.x - 2), int(pos.x - 40), -4)):
        ctx.inject_mouse_pos(x, y)
        render(ctx, 2)
        if target.Y2.state.hovered:
            axis_x = x
            break
    assert axis_x is not None
    previous_limits = (target.Y2.min, target.Y2.max)
    ctx.inject_mouse_down(dcg.MouseButton.LEFT)
    render(ctx)
    assert ctx.is_mouse_down(dcg.MouseButton.LEFT), (axis_x, y, ctx.get_mouse_position())
    assert target.Y2.state.hovered
    render(ctx)
    ctx.inject_mouse_pos(axis_x, y + 45)
    render(ctx, 3)
    assert (target.Y2.min, target.Y2.max) != previous_limits, (
        pos, size, axis_x, y, ctx.get_mouse_position(), ctx.get_mouse_drag_delta(dcg.MouseButton.LEFT),
        target.Y2.state.hovered, target.state.hovered, target.Y1.state.hovered,
        target.Y2.auto_fit, target.Y2.lock_min, target.Y2.lock_max)
    after = image(ctx)
    assert np.linalg.norm(center(after, CYAN) - center(before, CYAN)) <= 2
    assert abs(center(after, ORANGE)[1] - center(before, ORANGE)[1]) > 20
    assert_link_ends(after)
    ctx.inject_mouse_up(dcg.MouseButton.LEFT)
    render(ctx)
    x, y = pos.x + size.x * .5, pos.y + size.y * .5
    ctx.inject_mouse_pos(x, y)
    render(ctx, 2)
    assert target.state.hovered
    previous_limits = [(axis.min, axis.max) for axis in (target.X1, target.Y1, target.Y2)]
    ctx.inject_mouse_down(dcg.MouseButton.LEFT)
    render(ctx, 2)
    ctx.inject_mouse_pos(x + 35, y + 30)
    render(ctx, 3)
    assert all((axis.min, axis.max) != old for axis, old in
               zip((target.X1, target.Y1, target.Y2), previous_limits))
    ctx.inject_mouse_up(dcg.MouseButton.LEFT)
    render(ctx)


def test_clipping_warning_visibility_and_recovery(ctx):
    target = plot(ctx)
    primary, secondary = markers(ctx, target)
    container = overlay(ctx, target)
    item = link(ctx, container)
    render(ctx)
    assert warning_count(image(ctx)) == 0
    target.Y2.enabled = False
    render(ctx)
    assert count(image(ctx), MAGENTA) == warning_count(image(ctx)) == 0
    item.warn_on_missing_endpoint = True
    render(ctx)
    assert count(image(ctx), MAGENTA) == 0
    assert np.linalg.norm(warning_center(image(ctx)) - center(image(ctx), CYAN)) <= 2
    warning_size = warning_count(image(ctx))
    old_anchor = center(image(ctx), CYAN)
    target.Y1.min, target.Y1.max = -2, 8
    render(ctx, 1)
    assert abs(center(image(ctx), CYAN)[1] - old_anchor[1]) > 25
    assert np.linalg.norm(warning_center(image(ctx)) - center(image(ctx), CYAN)) <= 2
    assert abs(warning_count(image(ctx)) - warning_size) <= 12
    target.Y1.min, target.Y1.max = 0, 10

    target.Y2.enabled = True
    item.p1 = (float("nan"), 3)
    render(ctx)
    assert count(image(ctx), MAGENTA) == 0
    assert np.linalg.norm(warning_center(image(ctx)) - center(image(ctx), ORANGE)) <= 2
    item.p1 = (2, 3)
    render(ctx)
    assert_link_ends(image(ctx))
    assert warning_count(image(ctx)) == 0
    item.p2 = (1e300, 150)
    render(ctx)
    assert count(image(ctx), MAGENTA) == 0
    assert np.linalg.norm(warning_center(image(ctx)) - center(image(ctx), CYAN)) <= 2

    item.p2 = (7, 300)
    render(ctx)
    frame = image(ctx)
    assert count(frame, MAGENTA) > 0
    assert warning_count(frame) == 0
    y, x = np.where(pixels(frame, MAGENTA))
    pos, size = target.state.content_pos, target.state.content_region_avail
    assert np.all(x >= pos.x - 1) and np.all(x <= pos.x + size.x + 1)
    assert np.all(y >= pos.y - 1) and np.all(y <= pos.y + size.y + 1)
    assert max(y) - min(y) > 20

    item.p1 = (float("nan"), 3)
    render(ctx)
    assert warning_count(image(ctx)) == 0  # Remaining endpoint is off-plot, not pinned.
    item.p2 = (7, 200.5)
    render(ctx)
    assert 0 < warning_count(image(ctx)) < warning_size
    item.p2 = (float("nan"), 150)
    render(ctx)
    assert warning_count(image(ctx)) == 0
    item.p1, item.p2 = (2, 3), (7, float("nan"))
    render(ctx)
    assert warning_count(image(ctx)) > 0
    item.show = False
    render(ctx)
    assert warning_count(image(ctx)) == 0
    item.show = True
    container.show = False
    render(ctx)
    assert warning_count(image(ctx)) == 0
    container.show = True
    render(ctx)
    assert warning_count(image(ctx)) > 0


def test_warning_size_is_writable_and_fixed_under_zoom(ctx):
    target = plot(ctx)
    markers(ctx, target)
    item = link(ctx, overlay(ctx, target), warn_on_missing_endpoint=True)
    target.Y2.enabled = False
    render(ctx, 5)
    default = image(ctx)
    assert all(19 <= span <= 23 for span in warning_span(default))
    item.warning_size_px = 32
    render(ctx)
    larger = image(ctx)
    assert all(31 <= span <= 35 for span in warning_span(larger))
    assert warning_count(larger) > warning_count(default) + 20
    assert np.linalg.norm(warning_center(larger) - center(larger, CYAN)) <= 2
    target.Y1.min, target.Y1.max = 2, 4
    render(ctx)
    zoomed = image(ctx)
    assert all(abs(a - b) <= 2 for a, b in zip(warning_span(zoomed), warning_span(larger)))
    assert np.linalg.norm(warning_center(zoomed) - center(zoomed, CYAN)) <= 2
    item.warning_size_px = 10
    render(ctx)
    smaller = image(ctx)
    assert all(9 <= span <= 13 for span in warning_span(smaller))
    assert warning_count(smaller) < warning_count(zoomed)


def test_link_never_fits_and_ordinary_draws_keep_their_axes(ctx):
    target = plot(ctx)
    primary = overlay(ctx, target, ignore_fit=False)
    secondary = overlay(ctx, target, axes=(dcg.Axis.X1, dcg.Axis.Y2), ignore_fit=False)
    dcg.DrawLine(ctx, parent=primary, p1=(2, 3), p2=(3, 4), color=GREEN, thickness=-2)
    dcg.DrawLine(ctx, parent=secondary, p1=(6, 140), p2=(7, 160), color=GREEN, thickness=-2)
    item = link(ctx, primary)
    item.show = False
    render(ctx, 5)

    def fit():
        target.X1.fit()
        target.Y1.fit()
        target.Y2.fit()
        render(ctx)
        return [(a.min, a.max) for a in (target.X1, target.Y1, target.Y2)]

    baseline = fit()
    assert baseline[0][0] <= 2 and baseline[0][1] >= 7
    assert baseline[1][0] <= 3 and baseline[1][1] >= 4
    assert baseline[2][0] <= 140 and baseline[2][1] >= 160
    item.show = True
    item.arrow_p1 = item.arrow_p2 = True
    item.p1, item.p2 = (-100, -100), (100, 900)
    assert fit() == baseline
    item.warn_on_missing_endpoint = True
    item.p1 = (1, 2)
    item.p2 = (float("nan"), 900)
    assert fit() == baseline


def test_outside_plot_and_ordinary_lines_before_and_after_link(ctx):
    target = plot(ctx)
    primary = overlay(ctx, target)
    before = dcg.DrawLine(ctx, parent=primary, p1=(2, 4), p2=(3, 5), color=GREEN, thickness=-2)
    item = link(ctx, primary)
    after = dcg.DrawLine(ctx, parent=primary, p1=(6, 7), p2=(7, 8), color=GREEN, thickness=-2)
    window = target.parent
    outside = dcg.DrawInWindow(ctx, parent=window, width=300, height=100)
    stray = dcg.DrawPlotLink(ctx, parent=outside, p1=(10, 10), p2=(200, 70),
                             color=MAGENTA, thickness_px=4, warn_on_missing_endpoint=True)
    ordinary = dcg.DrawLine(ctx, parent=outside, p1=(10, 10), p2=(200, 70), color=GREEN, thickness=-2)
    render(ctx)
    baseline = image(ctx)
    assert count(baseline, GREEN) > 20
    assert count(baseline, MAGENTA) > 0
    item.show = False
    render(ctx)
    assert count(image(ctx), MAGENTA) == 0
    assert count(image(ctx), GREEN) == count(baseline, GREEN)
    stray.p2 = (float("nan"), 70)
    render(ctx)
    assert warning_count(image(ctx)) == 0
    assert count(image(ctx), GREEN) == count(baseline, GREEN)
    assert before.parent is primary and after.parent is primary and ordinary.parent is outside


def test_standalone_demo_tabs_fill_and_controls(ctx):
    path = Path(__file__).resolve().parent.parent / "Demos" / "plot_link_demo.py"
    spec = importlib.util.spec_from_file_location("plot_link_demo", path)
    demo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(demo)
    window, scatter_tab, candles_tab, scatter, candles, primary, secondary, link, candle_link = demo.build_demo(ctx)
    render(ctx, 5)
    assert scatter.state.visible and not candles.state.visible
    assert scatter.state.rect_size.x > 850
    assert scatter.state.rect_size.y > 550
    assert link.warn_on_missing_endpoint and candle_link.warn_on_missing_endpoint
    assert link.warning_size_px == candle_link.warning_size_px == demo.WARNING_SIZE_PX
    assert not link.arrow_p1 and not link.arrow_p2
    arrow_links = link.parent.children[1:]
    assert [(item.arrow_p1, item.arrow_p2) for item in arrow_links] == [(True, False), (False, True), (True, True)]
    assert all(item.arrow_size_px == demo.ARROW_SIZE_PX for item in arrow_links)
    assert candle_link.arrow_p2 and not candle_link.arrow_p1
    assert candle_link.arrow_size_px == demo.ARROW_SIZE_PX
    assert primary.axes == (dcg.Axis.X1, dcg.Axis.Y1)
    assert secondary.axes == (dcg.Axis.X1, dcg.Axis.Y2)
    assert link.p2 == (4, 1100) and candle_link.p2 == demo.QUOTES[1]
    controls = scatter_tab.children[1].children[:2]
    assert len(controls) == 2
    for control in controls:
        pos, size = control.state.pos_to_viewport, control.state.rect_size
        ctx.inject_mouse_pos(pos.x + 8, pos.y + size.y / 2)
        render(ctx, 2)
        ctx.inject_mouse_down(dcg.MouseButton.LEFT)
        render(ctx)
        ctx.inject_mouse_up(dcg.MouseButton.LEFT)
        for _ in range(20):
            render(ctx)
            time.sleep(.01)
        if control is controls[0]:
            assert scatter.Y2.enabled is False
            assert secondary.show and link.show
        else:
            assert not secondary.show and not link.show
            assert all(not item.show for item in arrow_links)
    for control in controls:
        pos, size = control.state.pos_to_viewport, control.state.rect_size
        ctx.inject_mouse_pos(pos.x + 8, pos.y + size.y / 2)
        render(ctx, 2)
        ctx.inject_mouse_down(dcg.MouseButton.LEFT)
        render(ctx)
        ctx.inject_mouse_up(dcg.MouseButton.LEFT)
        for _ in range(20):
            render(ctx)
            time.sleep(.01)
    assert scatter.Y2.enabled and secondary.show and link.show
    assert all(item.show for item in arrow_links)
    scatter_tab.value = False
    candles_tab.value = True
    render(ctx, 5)
    assert candles.state.visible and not scatter.state.visible
    assert candles.state.rect_size.x > 850 and candles.state.rect_size.y > 550
    previous_size = candles.state.rect_size
    ctx.viewport.width, ctx.viewport.height = 1100, 800
    render(ctx, 5)
    assert candles.state.rect_size.x > previous_size.x + 150
    assert candles.state.rect_size.y > previous_size.y + 75
