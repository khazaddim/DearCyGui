# Handoff: Cross-axis connectors in DearCyGui

**Target:** `khazaddim/DearCyGui`, branch `Game_Controller_Build`, checked out in `C:\Chris\DearCyGui-upstream` (verified at `27ca845`). Do not start from the archived `DearCyGui-custom` checkout or the integration branch in `C:\Chris\DearCyGui`.

**Status:** Design handoff only. Suggested OpenSpec change ID: `add-cross-axis-plot-link`. The API name and shape below are proposed, not implemented.

## Why

DearCyFi needs to highlight related observations in one plot without moving them. The initial validation view overlays option premium, SPY price, and one selected Greek or IV on separate Y axes. A selected group might contain an option quote, a SPY quote, the exact revision of a one-minute price candle, and a Greek-valued candle or midpoint marker. The link means "selected together," not "simultaneous" or necessarily "used in the same calculation."

The first example is a tastytrade match already selected by the host: the option quote was received within two seconds **before** the boundary, and the SPY quote was received at or before that option quote, within two seconds of it. The price candle retains its labeled interval and its exact selected revision. A late revision is not evidence that it was available at the boundary. None of this matching belongs in DearCyGui.

## Proposed primitive

Add a dedicated, plot-only drawing item, tentatively `DrawPlotLink`. Leave `DrawLine` unchanged. The ordinary line treats both endpoints as coordinates in one space and exposes a center, angle, and length. Those data-space properties are not meaningful for a segment between option premium and SPY price.

```python
with dcg.DrawInPlot(ctx, parent=plot, no_legend=True, ignore_fit=True):
    dcg.DrawPlotLink(
        ctx,
        p1=(option_quote_plot_x, option_mid),
        p1_axes=(dcg.Axis.X1, dcg.Axis.Y1),
        p2=(spy_candle_plot_x, spy_close),
        p2_axes=(dcg.Axis.X1, dcg.Axis.Y2),
        color=(180, 190, 210, 180),
        thickness_px=1.5,
    )
```

In the native render pass, project each endpoint using `ImPlot::PlotToPixels(x, y, x_axis, y_axis)` with its **own** axes, then draw one straight segment on the plot draw list. Use the existing plot clipping; don't contribute endpoints to axis fitting. Skip drawing if a referenced axis is disabled or a point cannot be projected to finite pixels. Restrict the item to an active plot drawing context. The first version uses a solid line and does not connect across plots.

Because the projection runs during drawing, dragging or scaling Y2 moves only the endpoint assigned to Y2. Panning, zooming, and resizing use the current transform on the same frame. No Python axis-change callback, cached pixel position, or manually maintained offset is needed.

## Ownership

| Layer | Responsibility |
| --- | --- |
| DearCyGui | Draw one segment from two supplied plot-coordinate endpoints and their axis pairs. No series lookup, matching, or time handling. |
| DearCyFi | Resolve stable `(series_id, record_id, anchor)` references to displayed glyphs, make one connector per edge, and draw the rings or candle outlines using axis-bound drawing items. When a series hides or the exact glyph is absent, suppress its edges rather than substitute a neighbor. |
| Validation host | Supply association groups and optional edges, preserve the selected record IDs and timing provenance, and distinguish comparison matches from actual calculation inputs. |

For time collapse and restore, DearCyFi refreshes each endpoint from the series' **current plotted X** for that exact glyph. The connector does not repeat the collapse calculation or change any native timestamp. The same applies if a host changes a glyph's data value; ordinary axis pans and zooms do not require a change to the supplied coordinates.

## Verified starting points in the target worktree

Paths are relative to the DearCyGui repository root.

- [`dearcygui/draw.pyx`](dearcygui/draw.pyx): `DrawLine` is the existing single-coordinate-space drawing primitive.
- [`dearcygui/plot.pyx`](dearcygui/plot.pyx): `DrawInPlot` sets one axis pair for its children and provides a clipped plot draw list in no-legend mode. `PlotColorBars` is a precedent for native axis-aware projection and drawing.
- [`dearcygui/wrapper/implot.pxd`](dearcygui/wrapper/implot.pxd): the axis-specific `PlotToPixels` binding already exists. No ImPlot source change is expected.

## Acceptance scenarios to carry into OpenSpec

1. **Independent axes:** Render known anchors on Y1 and Y2, connect them, then pan or zoom only Y2. Both connector endpoints still coincide with their markers in the same rendered frame. The Y1 endpoint stays fixed while only Y2 changes. Repeat with Y3 and with an X pan or resize.
2. **Overlay behavior:** The segment clips to the plot and does not change fit limits. Disabling an endpoint's axis suppresses the segment; re-enabling it restores the segment without rebinding. A non-projectable endpoint cannot leave a stale line on screen.
3. **Compatibility:** Existing `DrawLine` behavior remains unchanged in a plot and outside one.
4. **Consumer smoke test (DearCyFi follow-up):** Show the tastytrade trio amid other records. Pan a secondary Y axis, then collapse and restore time. Verify that only the exact selected records are linked, the connector stays attached, and the original times are unchanged. Hide one member or remove the selected candle revision; its edges disappear instead of attaching to a different revision.

## Next step in DearCyGui

Open the target repository's `AGENTS.md` and `openspec/AGENTS.md`, check active changes and existing specs, then expand this handoff into a proposal, design, tasks, and spec delta. Validate with `openspec validate add-cross-axis-plot-link --strict` if that ID is used, and get approval before implementation. After implementation, use the target repository's DearCyGui build workflow to validate the rebuilt custom package before wiring the DearCyFi overlay.
