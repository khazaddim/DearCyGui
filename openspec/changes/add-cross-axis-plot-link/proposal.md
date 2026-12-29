# Change: Add cross-axis plot links

## Why

`DrawLine` inside `DrawInPlot` interprets both endpoints in the same X/Y
coordinate system. An application can place related scatter points or custom
series glyphs on independently scaled axes of one plot, but it cannot connect
them with a native line that stays attached when either axis is panned, zoomed,
or moved. DearCyFi needs these links to highlight records selected together
without changing their values or suggesting that they are simultaneous.

## What Changes

- Add `DrawPlotLink`, a plot-only drawing item with a plot-coordinate point and
  an independent `(X axis, Y axis)` pair per endpoint.
- Project both endpoints during native rendering and draw a single solid
  segment on the clipped plot draw list. Omit the segment if either endpoint
  is unavailable. An opt-in warning draws a small cross at the remaining
  projectable endpoint; its display-space size is writable and defaults to 20
  pixels. Neither the line nor the warning affects axis fitting.
- Optionally draw open arrowheads at either or both endpoints, with a shared
  display-space size. The arrowheads follow the same projections and clipping
  as the segment and do not change the warning or fit behavior.
- Let applications update either stored point or axis pair as displayed data
  changes. Ordinary plot interaction does not require application callbacks or
  updates to those properties.
- Publish the Python API and add focused tests and a small standalone demo
  (`plot_link_demo.py` in the fork root) to run against the rebuilt DearCyGui package.
  Give the scatter plot and the candle-and-quote plot their own full-window
  tabs to show that links don't depend on a specific series type, and illustrate
  plain, p1-only, p2-only, and bidirectional links in the scatter plot.
  Keep `DrawLine` and existing `DrawInPlot` behavior unchanged.

## Impact

- Affected spec: new `plot-link` capability. The existing `plot-color-bars`
  spec and pending bar normalization and context menu changes are unaffected.
- Affected code: drawing implementation and declarations (`dearcygui/draw.pyx`
  and `dearcygui/draw.pxd`), native plot drawing scope as needed
  (`dearcygui/plot.pyx` and viewport draw state), public stubs
  (`dearcygui/core.pyi`), tests, and the standalone demo.
- Compatibility: additive. No dependency or vendored ImPlot change is expected.
- Out of scope: links between different plots or subplots, draggable link
  handles, polylines, series/record lookup, time conversion, and DearCyFi
  integration.

See the [source handoff](../../../dearcygui-cross-axis-plot-link-handoff.md)
for the motivating consumer use case.
