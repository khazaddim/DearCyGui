# Design: Cross-axis plot links

## Context

`DrawInPlot` selects one active axis pair for its drawing children, supplies the
plot draw list and clip rectangle, and can enable fitting for ordinary
drawings. `DrawLine` uses the ordinary coordinate conversion path, which reads
that pair and can submit fit points. The existing
`ImPlot::PlotToPixels(x, y, x_axis, y_axis)` binding takes explicit axes without
changing the active pair or submitting fit points. `PlotColorBars` already
uses this binding for its native drawing.

## Goals and non-goals

- Keep each endpoint on its supplied plot coordinates and axes in the same
  rendered frame as the glyph it marks.
- Reuse plot clipping, parent visibility, and normal drawing-item lifecycle.
  Do not add a legend entry for the link itself or alter plot limits.
- Do not add data-space center, angle, or length properties, line patterns,
  hit testing, or dragging. The ends move with their axes or when the caller
  updates their coordinates.

## Decisions

### Public API

```python
with dcg.DrawInPlot(ctx, parent=plot, no_legend=True, ignore_fit=True):
    link = dcg.DrawPlotLink(
        ctx,
        p1=(option_x, option_mid),
        p1_axes=(dcg.Axis.X1, dcg.Axis.Y1),
        p2=(spy_x, spy_close),
        p2_axes=(dcg.Axis.X1, dcg.Axis.Y2),
        color=(180, 190, 210, 180),
        thickness_px=1.5,
        arrow_p2=True,
        arrow_size_px=10.0,
        warn_on_missing_endpoint=True,
        warning_size_px=20.0,
    )
```

| Property | Contract |
| --- | --- |
| `p1`, `p2` | Writable numeric `(x, y)` coordinates, stored in double precision; each defaults to `(0, 0)`. Non-finite values are allowed to represent a missing endpoint and suppress the segment. |
| `p1_axes`, `p2_axes` | Writable ordered pairs with `X1`/`X2`/`X3` first and `Y1`/`Y2`/`Y3` second, each defaulting to `(X1, Y1)`. Follow the existing axis conversion conventions for enum, name, or integer input and return an `Axis` pair. An endpoint never inherits the container's pair. |
| `color` | Standard DearCyGui drawing color, default opaque white. |
| `thickness_px` | Positive, finite width in ImGui draw-list pixel units, default `1.0`. Neither plot zoom nor the plot theme's line weight scales that width. Normal framebuffer scaling still applies. |
| `arrow_p1`, `arrow_p2` | Writable booleans, default `False`. Draw an open arrowhead pointing outward at `p1` or `p2`, respectively; both may be enabled together. |
| `arrow_size_px` | Positive, finite display-space head length, default `10.0`; total head width is equal to its length. The head strokes use `thickness_px`. The size is independent of plot zoom and theme line weight. |
| `warn_on_missing_endpoint` | Writable boolean, default `False`. When exactly one endpoint can be projected, draw a warning cross at that endpoint instead of the segment. |
| `warning_size_px` | Positive, finite display-space width and height of the amber cross, default `20.0`. It is independent of plot zoom, theme line weight, and `thickness_px`; its two strokes use a fixed 2-pixel width. |
| `show` | Inherited drawing-item visibility. |

Use the existing coordinate, axis, and color conversion helpers with any
additional shape, orientation, and range checks specific to the link. Validate
each point or axis pair before replacing its stored value. A disabled axis is
a valid configuration, not a setter error.

### Draw inside the owning plot, without affecting fit

1. Draw only during the `DrawInPlot` drawing-child pass and only while using
   plot coordinates. Keep the existing `_show` and axis gating of the parent
   container: for example, disabling the container's own axis pair hides all of
   its children, regardless of the link's pairs. Use the default primary axes
   for the overlay container unless it also hosts drawings that need another
   pair.
2. Check both axes of each endpoint before projecting that endpoint. The
   viewport's `enabled_axes` array is populated for all six
   slots during `Plot` setup. A valid but disabled axis is not replaced with
   another axis. Use a scope tied to the native drawing-child pass rather than
   relying on `in_plot` alone: `DrawInPlot` sets that flag before drawing but
   does not clear it when its child pass finishes. If a scope marker is needed,
   save and restore it around drawing traversal, before legend popup UI.
3. Use explicit `PlotToPixels` calls after plot setup for each point with
   enabled axes and finite coordinates. Treat a non-finite projection as an
   unavailable endpoint. If both endpoints project, submit one screen-space
   segment to the draw list passed to the child, respecting its existing clip
   rectangle. Use the native transforms for scale and inversion rather than
   interpolating axis limits manually. Do not discard an otherwise valid
   segment just because its endpoints are outside the plot: it can cross the
   visible area.
4. Do not use the single-pair coordinate conversion helper, call `SetAxes` or
   fit functions from the link, or start a separate ImPlot item. The link never
   changes autofit, even if its `DrawInPlot` also contains regular drawings and
   `ignore_fit=False`. `ignore_fit=True` is still useful for other decorations
   in the same container.

Run projection and drawing in the native render path under the usual item
locking. Store only input coordinates and axes, not transformed pixels. If an
endpoint is unavailable on a frame, submit no segment; the same item resumes
drawing when the endpoints are again usable. A drawing item traversed in a
non-plot drawing context emits nothing and must not call ImPlot.

### Optional endpoint arrowheads

When both endpoints project, draw arrowheads on the same clipped draw list
after the segment, using its color and thickness. Orient each head outward
from the other projected endpoint in screen space. A head consists of two
strokes meeting at its endpoint; its base is `arrow_size_px` pixels behind
the tip and its two corners are `arrow_size_px / 2` pixels to either side.
For short segments, cap a single head at the segment length and, when both
heads are enabled, cap each at half the segment length so heads do not overlap.
If the projected endpoints coincide, draw no heads because there is no
direction. An unavailable endpoint suppresses all heads, even if the optional
warning is drawn at the remaining endpoint. A head at an off-plot endpoint
is clipped normally rather than pinned to the plot edge.

### Show an opt-in warning at the remaining endpoint

When exactly one endpoint is unavailable, `warn_on_missing_endpoint=True`
draws a small amber X centered at the other endpoint's current pixel position.
Use fixed display-space strokes rather than a font glyph or a plot-coordinate
symbol. The cross spans `warning_size_px` in both directions, and its strokes
remain 2 pixels wide. Draw after the source series in the demo so the warning is visible over
the glyph it marks. The warning uses the same clipping and visibility rules
as the segment, never affects fit, and has no separate legend item. A finite
projection outside the plot is not a failure; do not pin the warning to the
plot edge if its anchor is off-screen. If neither endpoint can be projected,
draw nothing rather than choosing an arbitrary location. When the second
endpoint recovers, replace the warning with the normal segment that frame.

### Consumer ownership

The primitive accepts coordinates, not series references. DearCyFi resolves
`(series_id, record_id, anchor)` for the exact glyphs, creates a link per edge,
and owns selection decoration and link visibility. If a selected series is
hidden or the exact glyph or candle revision disappears, the client suppresses
its edges instead of selecting a nearby record. When the client collapses or
restores time or changes a glyph's value, it supplies the new plotted
coordinate without changing the source record. A link indicates association,
not simultaneity or proof that a record was a calculation input. Timing and
quote-matching rules stay with the host.

## Alternatives considered

- Extend `DrawLine` with optional endpoint axes: keeps one class but gives its
  existing center, angle, and length API no consistent data-space meaning for
  cross-axis coordinates.
- Reproject in Python on axis changes: couples correctness to callback timing
  and misses layout changes unless every transform change is tracked. It also
  duplicates what the native render pass already knows.
- Register a new plot series: unnecessary legend and fit behavior for a
  decoration that already has an established host in `DrawInPlot`.

## Risks and verification

- Shared draw state or an axis change by the link could displace adjacent
  drawings. Verify that a normal drawing before or after a link still uses the
  container's axes and that off-plot traversal is harmless.
- A visually correct static segment can still lag on interaction. Check the
  first frame where a new transform is visible: compare the link's ends to
  distinct marker positions, not just to the previous frame. For an isolated
  secondary-axis pan with fixed plot geometry, the secondary endpoint must
  move while the primary remains within two display pixels of its prior
  position. If the plot layout also changes, compare to both same-frame markers
  instead of comparing absolute screen positions across frames.
- Fit exclusion must be verified with actual fitted limits and a link endpoint
  outside the data bounds, with the parent container's `ignore_fit` turned off.
  Include the warning case with a projectable endpoint outside the data bounds.
  Use the current plot backend and its existing frame capture path for targeted
  render checks, supplemented by the standalone demo.

### Standalone verification demo

Add `plot_link_demo.py` in the fork root with a `TabBar` in a single window that starts
maximized. Put one plot per tab: **Scatter** and **Candles and Quotes**. Show
only the selected plot, sized to fill the available width and height below
the tab bar and its compact controls and instructions. Resize the plot with
the window rather than using a fixed plot size.

The **Scatter** tab uses two small synthetic `PlotScatter` series on `(X1, Y1)`
and `(X1, Y2)` with visibly different Y scales, and one link between a known
marker from each series. Draw the link after both series and enable its
missing-endpoint warning. Use built-in axis interactions for panning and
zooming; no Python axis-change callbacks are needed. Add separate links with
an arrow at `p1` only, an arrow at `p2` only, and arrows at both ends; use
distinct colors and on-screen labels to distinguish them from the plain link.
Use 20 display pixels for the demo heads so they remain clearly distinguishable
from the scatter markers without changing the API default.

Include brief on-screen instructions and two separate controls for the scatter
plot so a tester can distinguish clipping, an unavailable axis, and
intentional series hiding:

| Action | Expected result |
| --- | --- |
| Pan or zoom Y2 independently, pan X, or resize the window | The segment stays on the markers without lag. With only the Y2 transform changed, only the Y2 end moves. |
| Pan the Y2 marker out of view | The segment clips at the plot boundary where it crosses it. There is no warning while both points still project. |
| Disable, then re-enable Y2 | With the series otherwise shown, the link becomes an amber cross at the Y1 marker and returns to a segment when Y2 is enabled again. |
| Hide, then show the Y2 series with Y2 enabled | The demo explicitly hides and restores the link alongside the series, with no warning. This is demo code, not automatic series detection by the link. |
| Use the arrowed links | The p1, p2, and bidirectional examples visibly point outward at their selected markers and keep their heads aligned during pan, zoom, and resize. |

In the **Candles and Quotes** tab, draw a few synthetic OHLC candles on `(X1, Y1)` with
`DrawLine` wicks and `DrawRect` bodies in one `DrawInPlot`. Draw individual
quote dots with `DrawCircle` in a separate `DrawInPlot` on `(X1, Y2)`.
Use a third `DrawInPlot` as the link overlay in that same plot. Connect a
specific candle's close at `(candle_x, close)` to the center of a specific
quote dot at `(quote_x, quote_value)`, using different X positions and Y
scales. Pan or zoom Y2 independently to verify that the quote end follows the
dot while the candle end stays on the close. Add an arrow at the quote end
to show that arrowheads also work on custom-drawn glyphs. This example needs no candle or
quote lookup API, real timestamps, or links between the two plots.

Use synthetic data only, with no DearCyFi or external service. After rebuilding
and making the rebuilt package available to the project venv using the
repository build workflow, launch from the repository root on Windows:

```powershell
.\.venv\Scripts\python.exe .\plot_link_demo.py
```

Verify that this launch imports the local rebuild, not an older installed
package. The demo complements rather than replaces the focused render checks.

## Migration

No migration. Use `DrawLine` for a line in one coordinate space and opt into
`DrawPlotLink` for independent endpoint axes in one plot.
