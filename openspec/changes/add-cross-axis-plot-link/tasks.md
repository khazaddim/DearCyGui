## 1. Native drawing and public API

- [ ] 1.1 Add `DrawPlotLink` and its Cython declaration with writable points, validated axis pairs, color, and display-space thickness. Expose the item and its properties in the public Python stubs.
- [ ] 1.2 Bind rendering to the active `DrawInPlot` drawing pass. Check endpoint axis availability and coordinate finiteness, project both endpoints on their explicit axes, and submit one clipped segment without mutating active axes or fit state.
- [ ] 1.3 Add and expose `warn_on_missing_endpoint=False`. When opted in, draw one fixed-size warning cross at the projectable endpoint if the other is unavailable. Inherit clipping and visibility without changing legend or fit behavior.

## 2. Verification and documentation

- [ ] 2.1 Add focused API tests for endpoint updates, axis-pair shape and orientation, valid but disabled axes, and invalid thickness. Verify malformed assignments do not replace a previously valid value.
- [ ] 2.2 Verify same-frame alignment with distinct markers on Y1 and Y2 under isolated Y2 axis input, repeat for Y3, and cover independently scaled X axes. Check fixed-layout stationary endpoint behavior, axis disable/re-enable, a non-projectable endpoint and recovery, clipping of a segment crossing the plot, and fit limits with `ignore_fit=False`.
- [ ] 2.3 Verify that a link draws nothing outside the active plot pass and that ordinary `DrawLine` drawings still use their original transforms in a plot and outside one.
- [ ] 2.4 Verify that warnings are off by default; enabling them marks either valid endpoint when its partner is disabled or non-projectable. Verify same-frame alignment and recovery, clipping of the cross, and no warning when both endpoints are unavailable, both project, or the item or container is hidden. Compare fit limits with and without the warning.
- [ ] 2.5 Add `Demos/plot_link_demo.py` with one plot per tab in a maximized window. In **Scatter**, connect two synthetic `PlotScatter` markers on Y1 and Y2 and provide separate controls for disabling Y2 (show the warning) and hiding its series (explicitly hide the link). In **Candles and Quotes**, draw candles and quote dots using separate axis-bound `DrawInPlot` containers and link one candle close to one quote center. Size each plot to fill the tab area below its controls and brief instructions.
- [ ] 2.6 Rebuild DearCyGui with the project build workflow. Run the focused tests and the standalone demo against the rebuilt extension in the project venv. Switch tabs and resize the window to confirm each selected plot fills the available tab area. Verify clipping, warning recovery, and hide/show in the scatter plot and same-frame alignment with the custom candle and quote glyphs in the other tab.

## Downstream follow-up (not part of this change)

In DearCyFi, connect an already-selected set of option, underlying, and
candle/Greek observations amid neighboring records. Pan the secondary axis,
then collapse and restore time. Verify that the links still use the exact
selected records, source times are unchanged, and hiding a series or removing
the selected candle revision removes its edges without substituting a record.
