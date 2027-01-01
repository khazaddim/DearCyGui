import importlib.util
from pathlib import Path
import time
from types import SimpleNamespace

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
    assert item.bend_px == 0 and item.curve_bias == 0.5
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


def test_curve_property_validation_is_atomic():
    item = dcg.DrawPlotLink(dcg.Context(), attach=False, bend_px=-42, curve_bias=0.25)
    for prop, values in (("bend_px", (float("nan"), float("inf"), -float("inf"))),
                         ("curve_bias", (float("nan"), float("inf"), -float("inf"),
                                         -0.01, 1.01))):
        previous = getattr(item, prop)
        for value in values:
            with pytest.raises((TypeError, ValueError)):
                setattr(item, prop, value)
            assert getattr(item, prop) == previous
    for value in (0.0, 0.5, 1.0):
        item.curve_bias = value
        assert item.curve_bias == value
    item.bend_px = 42
    assert item.bend_px == 42


def curve_geometry(a, b, bend, bias):
    chord = b - a
    normal = np.array([-chord[1], chord[0]]) / np.linalg.norm(chord)
    t = np.linspace(0, 1, 10001)
    g = 3 * t * (1 - t) * ((1 - t) * (1 - bias) + t * bias)
    scale = bend / np.max(g)
    c1 = a + chord / 3 + normal * scale * (1 - bias)
    c2 = a + 2 * chord / 3 + normal * scale * bias
    return normal, c1, c2


def assert_curve_geometry(frame, a, b, bend, bias, color=MAGENTA, exclude_ends_px=0):
    normal, c1, c2 = curve_geometry(a, b, bend, bias)
    y, x = np.where(pixels(frame, color))
    assert len(x) > 10
    points = np.column_stack((x, y))
    if exclude_ends_px:
        points = points[(np.linalg.norm(points - a, axis=1) > exclude_ends_px) &
                        (np.linalg.norm(points - b, axis=1) > exclude_ends_px)]
    chord = b - a
    along = (points - a) @ chord / (chord @ chord)
    displacement = (points - a) @ normal
    middle = (along > 0.05) & (along < 0.95)
    assert np.max(displacement[middle] * np.sign(bend)) == pytest.approx(abs(bend), abs=4)
    assert np.min(displacement[middle] * np.sign(bend)) > -3
    for t in (0.2, 0.35, 0.5, 0.65, 0.8):
        expected = ((1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * c1 +
                    3 * (1 - t) * t ** 2 * c2 + t ** 3 * b)
        assert np.min(np.linalg.norm(points - expected, axis=1)) <= 4
    return c1, c2


@pytest.mark.parametrize("bias", [0.0, 0.5, 1.0])
@pytest.mark.parametrize("bend", [-45.0, 45.0])
def test_curve_bend_bias_and_current_axis_transform(ctx, bend, bias):
    target = plot(ctx)
    markers(ctx, target)
    item = link(ctx, overlay(ctx, target), bend_px=bend, curve_bias=bias)
    render(ctx, 5)
    frame = image(ctx)
    assert_link_ends(frame)
    a, b = center(frame, CYAN), center(frame, ORANGE)
    assert_curve_geometry(frame, a, b, bend, bias)

    target.Y2.min, target.Y2.max = 125, 225
    render(ctx, 1)
    moved = image(ctx)
    assert_link_ends(moved)
    moved_a, moved_b = center(moved, CYAN), center(moved, ORANGE)
    assert np.linalg.norm(moved_a - a) <= 2
    assert abs(moved_b[1] - b[1]) > 25
    assert_curve_geometry(moved, moved_a, moved_b, bend, bias)

    item.bend_px = 0
    render(ctx)
    straight = pixels(image(ctx), MAGENTA)
    item.curve_bias = 1 - bias
    render(ctx)
    assert np.array_equal(pixels(image(ctx), MAGENTA), straight)


def test_curved_arrow_tangents_and_coincident_recovery(ctx):
    target = plot(ctx)
    markers(ctx, target)
    item = link(ctx, overlay(ctx, target), bend_px=55, curve_bias=0.2,
                arrow_size_px=18)
    render(ctx, 5)
    plain = image(ctx)
    a, b = center(plain, CYAN), center(plain, ORANGE)
    c1, c2 = curve_geometry(a, b, item.bend_px, item.curve_bias)[1:]
    item.arrow_p1 = item.arrow_p2 = True
    render(ctx)
    frame = image(ctx)
    assert extra_near(frame, plain, a, 25) > 8
    assert extra_near(frame, plain, b, 25) > 8
    assert_arrow_corners(frame, a, c1, size=18)
    assert_arrow_corners(frame, b, c2, size=18)

    target.Y2.min, target.Y2.max = 125, 225
    render(ctx, 1)
    frame = image(ctx)
    a, b = center(frame, CYAN), center(frame, ORANGE)
    c1, c2 = curve_geometry(a, b, item.bend_px, item.curve_bias)[1:]
    assert_arrow_corners(frame, a, c1, size=18)
    assert_arrow_corners(frame, b, c2, size=18)

    item.p2_axes = (dcg.Axis.X1, dcg.Axis.Y1)
    item.p2 = item.p1
    render(ctx)
    coincident = pixels(image(ctx), MAGENTA)
    item.arrow_p1 = item.arrow_p2 = False
    item.bend_px = 0
    render(ctx)
    assert np.array_equal(pixels(image(ctx), MAGENTA), coincident)
    item.bend_px = 55
    item.p2, item.p2_axes = (7, 150), (dcg.Axis.X1, dcg.Axis.Y2)
    render(ctx)
    recovered = image(ctx)
    assert item.curve_bias == pytest.approx(0.2)
    assert_link_ends(recovered)
    assert_curve_geometry(recovered, center(recovered, CYAN), center(recovered, ORANGE),
                          55, 0.2)


def test_short_curved_arrowheads_are_capped_by_chord(ctx):
    target = plot(ctx)
    item = dcg.DrawPlotLink(ctx, parent=overlay(ctx, target), p1=(4, 5), p2=(4.2, 5),
                            color=MAGENTA, thickness_px=2, bend_px=25, curve_bias=0.5,
                            arrow_size_px=30)
    render(ctx, 5)
    plain = image(ctx)
    item.arrow_p1 = item.arrow_p2 = True
    render(ctx)
    headed = image(ctx)
    y, x = np.where(pixels(headed, MAGENTA) & ~pixels(plain, MAGENTA))
    assert len(x) > 0
    assert max(x) - min(x) <= 18 and max(y) - min(y) <= 18
    item.p2 = item.p1
    render(ctx)
    coincident = pixels(image(ctx), MAGENTA)
    item.arrow_p1 = item.arrow_p2 = False
    render(ctx)
    assert np.array_equal(pixels(image(ctx), MAGENTA), coincident)
    assert item.bend_px == 25 and item.curve_bias == 0.5
    item.p2 = (4.2, 5)
    render(ctx)
    assert np.array_equal(pixels(image(ctx), MAGENTA), pixels(plain, MAGENTA))


def test_curve_clips_entering_path_and_warning_takes_precedence(ctx):
    target = plot(ctx)
    item = dcg.DrawPlotLink(ctx, parent=overlay(ctx, target), p1=(2, 11), p2=(8, 11),
                            color=MAGENTA, thickness_px=2, bend_px=100,
                            warn_on_missing_endpoint=True, arrow_p1=True, arrow_p2=True)
    render(ctx, 5)
    frame = image(ctx)
    assert count(frame, MAGENTA) > 10
    assert warning_count(frame) == 0
    y, x = np.where(pixels(frame, MAGENTA))
    pos, size = target.state.content_pos, target.state.content_region_avail
    assert np.all(x >= pos.x - 1) and np.all(x <= pos.x + size.x + 1)
    assert np.all(y >= pos.y - 1) and np.all(y <= pos.y + size.y + 1)
    item.bend_px = 0
    render(ctx)
    assert count(image(ctx), MAGENTA) == 0

    item.bend_px = 100
    item.p1, item.p2 = (2, 3), (float("nan"), 11)
    render(ctx)
    warning = image(ctx)
    assert warning_count(warning) > 0 and count(warning, MAGENTA) == 0
    item.arrow_p1 = item.arrow_p2 = False
    render(ctx)
    assert np.array_equal(warning_mask(image(ctx)), warning_mask(warning))
    assert count(image(ctx), MAGENTA) == 0
    item.p2 = (8, 3)
    render(ctx)
    assert count(image(ctx), MAGENTA) > 10 and warning_count(image(ctx)) == 0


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
    item.p1, item.p2 = (2, 3), (7, 150)
    item.bend_px, item.bend_ratio, item.curve_bias = -80, 0.15, 0.25
    item.curve_references = (((-1000, -1000), (1000, 9000)),
                             ((dcg.Axis.X1, dcg.Axis.Y1), (dcg.Axis.X1, dcg.Axis.Y2)))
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


def test_performance_demo_workload_and_measurement_controls(ctx):
    path = Path(__file__).resolve().parent.parent / "plot_link_demo.py"
    spec = importlib.util.spec_from_file_location("plot_link_performance_demo", path)
    demo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(demo)
    window, scatter_tab, candles_tab, *_ = demo.build_demo(ctx)
    performance = window.user_data
    render(ctx, 5)
    scatter_tab.value = candles_tab.value = False
    performance.tab.value = True
    render(ctx)
    metrics = SimpleNamespace(delta_rendering=0.001, delta_whole_frame=0.002,
                              rendered_vertices=123, rendered_indices=456)
    performance.after_frame(metrics)
    assert performance.count.max_value >= 2000
    assert len(performance.links) == 0

    performance.count.value = 4
    performance.after_frame(metrics)
    assert len(performance.links) == 4
    links = tuple(performance.links)
    endpoints = [(tuple(item.p1), tuple(item.p2), item.p1_axes, item.p2_axes)
                 for item in links]
    assert all(item.bend_px == 0 for item in links)
    performance.mode.value = "Curved"
    performance.after_frame(metrics)
    assert tuple(performance.links) == links
    assert [(tuple(item.p1), tuple(item.p2), item.p1_axes, item.p2_axes)
            for item in links] == endpoints
    assert all(item.bend_px == pytest.approx(performance.bend.value) for item in links)
    performance.bend.value, performance.bias.value = 60, 0.25
    performance.after_frame(metrics)
    assert all(item.bend_px == 60 and item.curve_bias == 0.25 for item in links)
    for adaptive, outward in ((True, False), (True, True), (False, True), (False, False)):
        performance.adaptive.value, performance.outward.value = adaptive, outward
        performance.after_frame(metrics)
        assert tuple(performance.links) == links
        assert all(item.bend_px == 60 and item.curve_bias == 0.25 for item in links)
        assert all(item.bend_ratio == (0.15 if adaptive else None) for item in links)
        expected = reference_snapshot(demo.GROUP_REFERENCES if outward else ((), ()))
        assert all(reference_snapshot(item.curve_references) == expected for item in links)
 
    for _ in range(demo.WARMUP_FRAMES):
        performance.after_frame(metrics)
    assert performance.warmup == demo.WARMUP_FRAMES and not performance.samples
    for i in range(1, demo.SAMPLE_FRAMES + 1):
        metrics.delta_rendering = i / 1000
        metrics.delta_whole_frame = i / 500
        performance.after_frame(metrics)
        if i == demo.SAMPLE_FRAMES - 1:
            assert "waiting" in performance.timings.value.lower()
    assert len(performance.samples) == 120
    assert "60.500/114.000 ms" in performance.timings.value
    assert "121.000/228.000 ms" in performance.timings.value
    assert "8.3 FPS" in performance.timings.value
    assert "123" in performance.geometry.value and "456" in performance.geometry.value
    metrics.delta_rendering, metrics.delta_whole_frame = 0.121, 0.242
    performance.after_frame(metrics)
    assert len(performance.samples) == 120
    assert performance.samples[0] == pytest.approx((0.002, 0.004))

    performance.request_reset(None, None, None)
    performance.after_frame(metrics)
    assert performance.warmup == 0 and not performance.samples
    assert "waiting" in performance.timings.value.lower()
    for control, value in ((performance.mode, "Straight"), (performance.count, 2),
                           (performance.bend, 80), (performance.bias, 0.75),
                           (performance.vsync, not performance.vsync.value)):
        for _ in range(demo.WARMUP_FRAMES + 1):
            performance.after_frame(metrics)
        assert len(performance.samples) == 1
        control.value = value
        performance.after_frame(metrics)
        assert performance.warmup == 0 and not performance.samples
    assert len(performance.links) == 2
    assert tuple(performance.links) == links[:2]
    assert all(item.bend_px == 0 and item.curve_bias == 0.75 for item in performance.links)
    for _ in range(demo.WARMUP_FRAMES + 1):
        performance.after_frame(metrics)
    performance.tab.value = False
    scatter_tab.value = True
    performance.after_frame(metrics)
    assert performance.warmup == 0 and not performance.samples


def test_standalone_demo_tabs_fill_and_controls(ctx):
    path = Path(__file__).resolve().parent.parent / "plot_link_demo.py"
    spec = importlib.util.spec_from_file_location("plot_link_demo", path)
    demo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(demo)
    window, scatter_tab, candles_tab, scatter, candles, primary, secondary, link, candle_link = demo.build_demo(ctx)
    render(ctx, 5)
    assert scatter.state.visible and not candles.state.visible
    assert scatter.state.rect_size.x > 850
    assert scatter.state.pos_to_viewport.y + scatter.state.rect_size.y >= ctx.viewport.height - 15
    assert link.warn_on_missing_endpoint and candle_link.warn_on_missing_endpoint
    assert link.warning_size_px == candle_link.warning_size_px == demo.WARNING_SIZE_PX
    assert not link.arrow_p1 and not link.arrow_p2
    arrow_links = link.parent.children[1:]
    assert [(item.arrow_p1, item.arrow_p2) for item in arrow_links] == [(True, False), (False, True), (True, True)]
    assert all(item.arrow_size_px == demo.ARROW_SIZE_PX for item in arrow_links)
    bend_control, bias_control, adaptive, outward = scatter_tab.children[2].children
    for control, value in ((bend_control, -45), (bias_control, 0.25)):
        control.callback[0](control, None, value)
    for adaptive_value, outward_value in ((True, False), (True, True), (False, True), (False, False)):
        adaptive.callback[0](adaptive, None, adaptive_value)
        outward.callback[0](outward, None, outward_value)
        assert all(item.bend_px == -45 and item.curve_bias == 0.25 for item in arrow_links)
        assert all(item.bend_ratio == (0.15 if adaptive_value else None) for item in arrow_links)
        expected = reference_snapshot(demo.GROUP_REFERENCES if outward_value else ((), ()))
        assert all(reference_snapshot(item.curve_references) == expected for item in arrow_links)
    assert link.bend_px == 0 and link.bend_ratio is None
    assert reference_snapshot(link.curve_references) == ((), ())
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


def reference_snapshot(value):
    points, axes = value
    return tuple(tuple(point) for point in points), tuple(tuple(pair) for pair in axes)


def test_adaptive_routing_api_validation_and_detached_snapshots():
    context = dcg.Context()
    item = dcg.DrawPlotLink(context, attach=False)
    assert item.bend_ratio is None
    assert reference_snapshot(item.curve_references) == ((), ())
    points = [[1, 2], [float("nan"), float("inf")]]
    axes = [["x1", "y1"], ["x3", "y3"]]
    item.configure(bend_px=-42, bend_ratio=0.15, curve_bias=0.25,
                   curve_references=(points, axes))
    saved = reference_snapshot(item.curve_references)
    assert saved[0][0] == (1, 2)
    assert np.isnan(saved[0][1][0]) and np.isposinf(saved[0][1][1])
    assert saved[1] == ((dcg.Axis.X1, dcg.Axis.Y1), (dcg.Axis.X3, dcg.Axis.Y3))
    points[0][0], axes[0][0] = 99, "x2"
    assert reference_snapshot(item.curve_references)[0][0] == (1, 2)
    assert reference_snapshot(item.curve_references)[1][0] == (dcg.Axis.X1, dcg.Axis.Y1)
    snapshot = item.curve_references
    try:
        snapshot[0][0][0] = 123
    except (TypeError, AttributeError):
        pass  # An immutable snapshot is detached too.
    assert reference_snapshot(item.curve_references)[0][0] == (1, 2)
    for bad in (-0.01, float("nan"), float("inf"), -float("inf"), "bad"):
        with pytest.raises((TypeError, ValueError)):
            item.bend_ratio = bad
        assert item.bend_ratio == pytest.approx(0.15)
    for bad in (None, (), ((),), ((), (), ()), ([(1, 2)], ()),
                ([(1, 2), (3,)], [(0, 3), (0, 3)]),
                ([(1, 2), (3, "bad")], [(0, 3), (0, 3)]),
                ([(1, 2)], [(0,)]), ([(1, 2)], [(3, 0)]),
                ([(1, 2)], [(0, 2)]), ([(1, 2)], [(0, "bad")]),
                ([(1, 2)], [(0, 4294967296)])):
        with pytest.raises((TypeError, ValueError)):
            item.curve_references = bad
        current = reference_snapshot(item.curve_references)
        assert current[0][0] == saved[0][0]
        assert np.isnan(current[0][1][0]) and np.isposinf(current[0][1][1])
        assert current[1] == saved[1]
    item.curve_references = ((), ())
    item.bend_ratio = None
    assert reference_snapshot(item.curve_references) == ((), ())
    assert item.bend_px == -42 and item.curve_bias == 0.25
    constructed = dcg.DrawPlotLink(context, attach=False, bend_ratio=0,
                                   curve_references=([(3, 4)], [("x2", "y3")]))
    assert constructed.bend_ratio == 0
    assert reference_snapshot(constructed.curve_references) == (
        ((3, 4),), ((dcg.Axis.X2, dcg.Axis.Y3),))


@pytest.mark.parametrize("bias", [0.0, 0.5, 1.0])
@pytest.mark.parametrize("bend", [-35.0, 35.0])
def test_adaptive_bend_short_long_zero_and_coincident_recovery(ctx, bend, bias):
    target = plot(ctx, secondary=False)
    container = overlay(ctx, target)
    marker(ctx, container, (2, 5), CYAN)
    second = marker(ctx, container, (3, 5), ORANGE)
    item = dcg.DrawPlotLink(ctx, parent=container, p1=(2, 5), p2=(3, 5),
                            color=MAGENTA, thickness_px=2, bend_px=bend,
                            curve_bias=bias, bend_ratio=0.15)
    render(ctx, 5)
    frame = image(ctx)
    a, b = center(frame, CYAN), center(frame, ORANGE)
    assert_curve_geometry(frame, a, b, np.sign(bend) * 0.15 * np.linalg.norm(b - a), bias)
    item.bend_ratio = None
    render(ctx, 1)
    assert_curve_geometry(image(ctx), a, b, bend, bias)
    item.bend_ratio = 1e308
    render(ctx, 1)
    assert_curve_geometry(image(ctx), a, b, bend, bias)
    item.bend_ratio = 0.15
    second.center = item.p2 = (8, 5)
    render(ctx, 1)
    frame = image(ctx)
    a, b = center(frame, CYAN), center(frame, ORANGE)
    assert_curve_geometry(frame, a, b, bend, bias)
    item.bend_ratio = None
    render(ctx, 1)
    assert_curve_geometry(image(ctx), a, b, bend, bias)
    item.bend_ratio = 0
    render(ctx, 1)
    straight = pixels(image(ctx), MAGENTA)
    item.bend_px = 0
    render(ctx, 1)
    assert np.array_equal(pixels(image(ctx), MAGENTA), straight)
    item.bend_px, item.bend_ratio = bend, 0.15
    item.p2 = item.p1
    item.arrow_p1 = item.arrow_p2 = True
    render(ctx, 1)
    coincident = pixels(image(ctx), MAGENTA)
    item.arrow_p1 = item.arrow_p2 = False
    render(ctx, 1)
    assert np.array_equal(pixels(image(ctx), MAGENTA), coincident)
    item.p2 = (8, 5)
    render(ctx, 1)
    assert_curve_geometry(image(ctx), a, b, bend, bias)
    assert tuple(item.p1) == (2, 5) and tuple(item.p2) == (8, 5)
    assert item.bend_px == bend and item.curve_bias == bias


def test_outward_ties_opposite_sides_and_unavailable_recovery(ctx):
    target = plot(ctx)
    container = overlay(ctx, target)
    first = marker(ctx, container, (2, 5), CYAN)
    second = marker(ctx, container, (8, 5), ORANGE)
    item = dcg.DrawPlotLink(ctx, parent=container, p1=(2, 5), p2=(8, 5),
                            color=MAGENTA, thickness_px=2, bend_px=-35,
                            curve_references=([(5, 5)], [(dcg.Axis.X1, dcg.Axis.Y1)]))
    render(ctx, 5)
    frame = image(ctx)
    a, b = center(frame, CYAN), center(frame, ORANGE)
    assert_curve_geometry(frame, a, b, -35, 0.5)  # Horizontal tie goes up.
    item.curve_references = ([(5, 20)], [(dcg.Axis.X1, dcg.Axis.Y1)])
    render(ctx, 1)
    assert_curve_geometry(image(ctx), a, b, 35, 0.5)  # Off-plot references count.
    item.curve_references = ([(5, -10)], [(dcg.Axis.X1, dcg.Axis.Y1)])
    render(ctx, 1)
    assert_curve_geometry(image(ctx), a, b, -35, 0.5)
    first.center = item.p1 = (5, 2)
    second.center = item.p2 = (5, 8)
    item.curve_references = ([(5, 5)], [(dcg.Axis.X1, dcg.Axis.Y1)])
    render(ctx, 1)
    frame = image(ctx)
    a, b = center(frame, CYAN), center(frame, ORANGE)
    assert_curve_geometry(frame, a, b, 35, 0.5)  # Vertical tie goes right.
    first.center = item.p1 = (2, 5)
    second.center = item.p2 = (8, 5)
    item.curve_references = ([(5, 180)], [(dcg.Axis.X1, dcg.Axis.Y2)])
    render(ctx, 1)
    frame = image(ctx)
    a, b = center(frame, CYAN), center(frame, ORANGE)
    assert_curve_geometry(frame, a, b, 35, 0.5)
    target.Y2.enabled = False
    render(ctx, 1)
    frame = image(ctx)
    a, b = center(frame, CYAN), center(frame, ORANGE)
    assert_curve_geometry(frame, a, b, -35, 0.5)
    target.Y2.enabled = True
    render(ctx, 1)
    frame = image(ctx)
    a, b = center(frame, CYAN), center(frame, ORANGE)
    assert_curve_geometry(frame, a, b, 35, 0.5)
    for point in ((float("nan"), 180), (5, float("inf")), (1e300, 180)):
        item.curve_references = ([point], [(dcg.Axis.X1, dcg.Axis.Y2)])
        render(ctx, 1)
        assert_curve_geometry(image(ctx), a, b, -35, 0.5)
    item.curve_references = ([(5, 180)], [(dcg.Axis.X1, dcg.Axis.Y2)])
    render(ctx, 1)
    assert_curve_geometry(image(ctx), a, b, 35, 0.5)


def test_routing_modes_same_frame_mixed_axis_transforms_and_tangents(ctx):
    target = plot(ctx)
    target.X2.enabled = True
    target.X2.min, target.X2.max = 0, 10
    target.X2.no_initial_fit = True
    primary = overlay(ctx, target)
    secondary = overlay(ctx, target, axes=(dcg.Axis.X2, dcg.Axis.Y2))
    marker(ctx, primary, (2, 3), CYAN)
    second = marker(ctx, primary, (8, 7), ORANGE)
    marker(ctx, primary, (5, 5), GREEN)
    blue = (40, 120, 255, 255)
    marker(ctx, secondary, (5, 160), blue)
    refs = ([(5, 5), (5, 160)], [(dcg.Axis.X1, dcg.Axis.Y1),
                                 (dcg.Axis.X2, dcg.Axis.Y2)])
    item = dcg.DrawPlotLink(ctx, parent=primary, p1=(2, 3), p2=(8, 7),
                            color=MAGENTA, thickness_px=2, bend_px=-50, curve_bias=0.25,
                            arrow_size_px=18)
    render(ctx, 5)

    def check(ratio, outward, arrows=False):
        frame = image(ctx)
        a, b = center(frame, CYAN), center(frame, ORANGE)
        normal = np.array([-(b - a)[1], (b - a)[0]]) / np.linalg.norm(b - a)
        magnitude = 50 if ratio is None else min(50, ratio * np.linalg.norm(b - a))
        if outward:
            centroid = (center(frame, GREEN) + center(frame, blue)) / 2
            dot = np.dot(normal, (a + b) / 2 - centroid)
            assert abs(dot) > 2  # Avoid approximating an exact tie with rasterized markers.
            bend = np.copysign(magnitude, dot)
        else:
            bend = -magnitude
        c1, c2 = assert_curve_geometry(frame, a, b, bend, 0.25,
                                        exclude_ends_px=24 if arrows else 0)
        if arrows:
            assert_arrow_corners(frame, a, c1, 18)
            assert_arrow_corners(frame, b, c2, 18)
        assert item.bend_px == -50 and item.curve_bias == 0.25

    check(None, False)
    item.bend_ratio = 0.06
    render(ctx, 1)
    check(0.06, False)
    item.curve_references = refs
    render(ctx, 1)
    check(0.06, True)
    item.bend_ratio = None
    render(ctx, 1)
    check(None, True)
    item.bend_ratio = 0.06
    item.arrow_p1 = item.arrow_p2 = True
    target.Y2.min, target.Y2.max = 130, 230
    render(ctx, 1)
    check(0.06, True, arrows=True)
    target.X2.min, target.X2.max = 1, 11
    render(ctx, 1)
    check(0.06, True, arrows=True)
    target.X1.min, target.X1.max = 1, 11
    render(ctx, 1)
    check(0.06, True, arrows=True)
    target.X1.min, target.X1.max = 1, 9
    render(ctx, 1)
    check(0.06, True, arrows=True)
    target.X1.min, target.X1.max = 0, 10
    target.width, target.height = 720, 500
    render(ctx, 1)
    check(0.06, True, arrows=True)
    assert tuple(item.p1) == (2, 3) and tuple(item.p2) == (8, 7)
    second.show = False
    endpoint_overlay = overlay(ctx, target, axes=(dcg.Axis.X1, dcg.Axis.Y2))
    marker(ctx, endpoint_overlay, (8, 150), ORANGE)
    item.p2, item.p2_axes = (8, 150), (dcg.Axis.X1, dcg.Axis.Y2)
    target.Y2.min, target.Y2.max = 110, 210
    render(ctx, 1)
    check(0.06, True, arrows=True)
    assert tuple(item.p1) == (2, 3) and tuple(item.p2) == (8, 150)
    item.arrow_p1 = item.arrow_p2 = False
    item.curve_references = ((), ())
    render(ctx, 1)
    check(0.06, False)
    item.bend_ratio = None
    render(ctx, 1)
    check(None, False)


def test_links_on_opposite_sides_bow_away_from_shared_group(ctx):
    target = plot(ctx, secondary=False)
    container = overlay(ctx, target)
    blue, gold = (40, 120, 255, 255), (255, 220, 0, 255)
    for point, color in (((2, 7), CYAN), ((8, 7), ORANGE),
                         ((2, 3), GREEN), ((8, 3), blue)):
        marker(ctx, container, point, color)
    refs = ([(5, 5)], [(dcg.Axis.X1, dcg.Axis.Y1)])
    upper = dcg.DrawPlotLink(ctx, parent=container, p1=(2, 7), p2=(8, 7),
                             color=MAGENTA, thickness_px=2, bend_px=35,
                             curve_references=refs)
    lower = dcg.DrawPlotLink(ctx, parent=container, p1=(2, 3), p2=(8, 3),
                             color=gold, thickness_px=2, bend_px=35,
                             curve_references=refs)
    render(ctx, 5)
    frame = image(ctx)
    assert_curve_geometry(frame, center(frame, CYAN), center(frame, ORANGE), -35, 0.5)
    assert_curve_geometry(frame, center(frame, GREEN), center(frame, blue), 35, 0.5, gold)
    assert tuple(upper.p1) == (2, 7) and tuple(lower.p2) == (8, 3)


def test_adaptive_outward_curve_uses_plot_clip_rectangle(ctx):
    target = plot(ctx, secondary=False)
    container = overlay(ctx, target)
    marker(ctx, container, (2, 2), CYAN)
    marker(ctx, container, (8, 8), ORANGE)
    item = dcg.DrawPlotLink(ctx, parent=container, p1=(-3, 5), p2=(13, 5),
                            color=MAGENTA, thickness_px=2, bend_px=-100, bend_ratio=0.15,
                            curve_references=([(5, 20)], [(dcg.Axis.X1, dcg.Axis.Y1)]))
    render(ctx, 5)

    def clipped_frame():
        frame = image(ctx)
        low, high = center(frame, CYAN), center(frame, ORANGE)
        left, right = low[0] - (high[0] - low[0]) / 3, high[0] + (high[0] - low[0]) / 3
        top, bottom = high[1] - (low[1] - high[1]) / 3, low[1] + (low[1] - high[1]) / 3
        y, x = np.where(pixels(frame, MAGENTA))
        assert len(x) > 10
        assert np.all((x >= left - 3) & (x <= right + 3))
        assert np.all((y >= top - 3) & (y <= bottom + 3))
        return x, y, (left, right, top, bottom)

    x, y, bounds = clipped_frame()
    assert abs(min(x) - bounds[0]) <= 4 and abs(max(x) - bounds[1]) <= 4
    item.p1, item.p2 = (2, 11), (8, 11)
    item.bend_ratio = 0.5
    render(ctx, 1)
    x, y, bounds = clipped_frame()
    assert abs(min(y) - bounds[2]) <= 4
    assert max(y) > bounds[2] + 10
