## 1. Native drawing and public API

- [x] 1.1 Add `DrawPlotLink` and its Cython declaration with writable points, validated axis pairs, color, and display-space thickness. Expose the item and its properties in the public Python stubs.
- [x] 1.2 Bind rendering to the active `DrawInPlot` drawing pass. Check endpoint axis availability and coordinate finiteness, project both endpoints on their explicit axes, and submit one clipped segment without mutating active axes or fit state.
- [x] 1.3 Add and expose `warn_on_missing_endpoint=False`. When opted in, draw one fixed-size warning cross at the projectable endpoint if the other is unavailable. Inherit clipping and visibility without changing legend or fit behavior.
- [x] 1.4 Add writable `arrow_p1`, `arrow_p2`, and `arrow_size_px` to the native item and stubs. Draw open, fixed-size heads in screen space at either or both endpoints; cap short segments, suppress heads for coincident or unavailable endpoints, and preserve clipping and warning precedence.
- [x] 1.5 Add writable `warning_size_px` with a 20-pixel default and 2-pixel fixed strokes; expose it in the public stubs and preserve clipping and warning precedence.

## 2. Verification and documentation

- [x] 2.1 Add focused API tests for endpoint updates, axis-pair shape and orientation, valid but disabled axes, and invalid thickness. Verify malformed assignments do not replace a previously valid value.
- [x] 2.2 Verify same-frame alignment with distinct markers on Y1 and Y2 under isolated Y2 axis input, repeat for Y3, and cover independently scaled X axes. Check fixed-layout stationary endpoint behavior, axis disable/re-enable, a non-projectable endpoint and recovery, clipping of a segment crossing the plot, and fit limits with `ignore_fit=False`.
- [x] 2.3 Verify that a link draws nothing outside the active plot pass and that ordinary `DrawLine` drawings still use their original transforms in a plot and outside one.
- [x] 2.4 Verify that warnings are off by default; enabling them marks either valid endpoint when its partner is disabled or non-projectable. Verify same-frame alignment and recovery, clipping of the cross, and no warning when both endpoints are unavailable, both project, or the item or container is hidden. Compare fit limits with and without the warning.
- [x] 2.5 Add `plot_link_demo.py` in the fork root with one plot per tab in a maximized window. In **Scatter**, connect two synthetic `PlotScatter` markers on Y1 and Y2 and provide separate controls for disabling Y2 (show the warning) and hiding its series (explicitly hide the link). In **Candles and Quotes**, draw candles and quote dots using separate axis-bound `DrawInPlot` containers and link one candle close to one quote center. Size each plot to fill the tab area below its controls and brief instructions.
- [x] 2.6 Rebuild DearCyGui with the project build workflow. Run the focused tests and the standalone demo against the rebuilt extension in the project venv. Switch tabs and resize the window to confirm each selected plot fills the available tab area. Verify clipping, warning recovery, and hide/show in the scatter plot and same-frame alignment with the custom candle and quote glyphs in the other tab.
- [x] 2.7 Add focused API and framebuffer tests for arrow selection, sizing and validation, same-frame alignment, short/coincident segments, clipping, and warning precedence.
- [x] 2.8 Extend the scatter demo with distinct p1-only, p2-only, and bidirectional links alongside the plain link; add an arrow at the quote end in the candle tab. Rebuild and rerun the focused tests and standalone demo.
- [x] 2.9 Verify warning size defaults, atomic validation, visible size changes, fixed-size behavior under zoom, and clipping; show the larger warning in the demo and rebuild.

## 3. Screen-space curves

- [x] 3.1 Add writable `bend_px` and `curve_bias` to the native item and public stubs, with straight and symmetric defaults, finite/range validation, and atomic property updates.
- [x] 3.2 Generate the normalized cubic control points from the independently projected endpoints each frame; retain the existing straight path for zero bend and coincident endpoints, clipping, fit exclusion, and missing-endpoint behavior.
- [x] 3.3 Orient curved arrowheads using the outward endpoint tangents while preserving the existing chord-length cap, straight-link behavior, and suppression rules.
- [x] 3.4 Add focused API and framebuffer tests for both bend signs, exact peak magnitude, symmetric and endpoint-biased shapes, bias endpoints and invalid values, zero bend, coincident endpoints and recovery, clipping of an entering curve, same-frame independent-axis motion, warning precedence, and tangent-aligned arrowheads including short links.
- [x] 3.5 Extend the standalone demo with interactive bend and bias controls, a curved candle-to-quote link, and a performance tab comparing deterministic straight and curved workloads at configurable link counts. Show rolling viewport CPU and whole-frame timings, FPS, vertex/index counts, and vsync state with warmup and measurement resets.
- [x] 3.6 Rebuild with the project workflow and run the focused tests. Exercise the demo controls, clipping, axis motion, warning recovery, and arrow tangents; verify the zero-link baseline and comparable straight/curved workloads, warmup/reset behavior, and vsync control in the performance tab.

## 4. Adaptive and outward curves

- [ ] 4.1 Add and expose writable `bend_ratio` (`None` by default), with finite nonnegative validation and atomic updates. Apply the screen-space distance cap each frame without changing the stored manual bend or bias.
- [ ] 4.2 Add and expose atomic writable `curve_references=(points, axes)` for ordered, equal-length reference sequences, including constructor and `configure` support. Validate all points and axis pairs before replacement; accept disabled axes and non-finite numeric points for frame-time filtering.
- [ ] 4.3 Project eligible references on their independently assigned axes in the current native draw pass and accumulate the screen-space centroid without per-frame projected-array allocation. Choose the outward sign with the specified right/up tie-break and manual-sign fallback; use the effective bend consistently for ordinary/extreme curve paths and arrow tangents, clipping and fit behavior.
- [ ] 4.4 Add focused API and framebuffer tests for short/long/coincident endpoints, positive/negative bends, bias 0/0.5/1, ratio zero and `None`, malformed and atomic reference updates, links on opposite sides and center ties, empty/non-finite/disabled references, all four feature combinations and transitions, unchanged points, and fit exclusion. Exercise first-frame reference and endpoint shaping during independent Y-axis motion, X pan/zoom, and resize, with tangent-aligned arrows and clipping.
- [ ] 4.5 Extend the standalone demo with independent adaptive and outward toggles, an example using 0.15 and a 60-pixel cap, mixed-axis group references, and links on opposite sides of the centroid. Preserve manual shape controls and the existing performance comparison.
- [ ] 4.6 Rebuild with the project Cython workflow, run focused tests, and exercise the demo's toggle combinations, axis interactions, clipping, and warning behavior against the rebuilt extension.

## Downstream follow-up (not part of this change)

In DearCyFi, connect an already-selected set of option, underlying, and
candle/Greek observations amid neighboring records. Pan the secondary axis,
then collapse and restore time. Verify that the links still use the exact
selected records, source times are unchanged, and hiding a series or removing
the selected candle revision removes its edges without substituting a record.
