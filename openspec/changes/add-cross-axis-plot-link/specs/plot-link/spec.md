## ADDED Requirements

### Requirement: Independent endpoint coordinates

DearCyGui SHALL expose `DrawPlotLink`, a drawing item for one solid straight or
curved link within one `DrawInPlot`. It SHALL expose two writable numeric `(x, y)` points
(`p1`, `p2`) and two writable `(X axis, Y axis)` pairs (`p1_axes`, `p2_axes`).
Each endpoint SHALL default to `(0, 0)` on `(Axis.X1, Axis.Y1)` and use its own
pair independently of the container's pair. The item SHALL accept a standard
drawing `color` and a positive, finite `thickness_px` in display-space units.

#### Scenario: Connect glyphs that use different axes
- **WHEN** an application supplies the coordinates of a Y1 scatter marker and a Y2 custom series glyph, with the corresponding axis pair for each
- **THEN** the segment SHALL connect those glyph positions, including when its parent is bound to the primary axes

#### Scenario: Update a displayed glyph
- **WHEN** the caller changes one point or its axis pair on an existing link
- **THEN** the next rendered frame SHALL use the updated endpoint without recreating the link or changing the other endpoint's stored configuration

#### Scenario: Reject invalid endpoint or style configuration
- **WHEN** the caller assigns a malformed point, an axis pair of the wrong length, an unknown axis, a Y axis in the X position, an X axis in the Y position, or a zero, negative, or non-finite thickness
- **THEN** the assignment SHALL raise a configuration error and SHALL NOT partially replace that property's previous value

### Requirement: Frame-synchronous projection

DearCyGui SHALL project each endpoint using its current assigned axis
transforms in the native draw pass, without Python callbacks, persisted pixel
positions, or caller-maintained offsets. It SHALL draw the link between the
resulting pixels with a width that is independent of plot zoom.

#### Scenario: Pan or zoom only a secondary Y axis
- **WHEN** user interaction changes the Y2 transform while Y1, the X transform, and the plot rectangle remain fixed
- **THEN** the Y2 end SHALL follow its marker in the first rendered frame that reflects the new transform, and the Y1 end SHALL remain fixed
- **AND** the same behavior SHALL apply to Y3 when it is the secondary axis in use

#### Scenario: Change a horizontal transform or resize the plot
- **WHEN** an X axis pans or zooms, or the plot rectangle changes size
- **THEN** both endpoints SHALL coincide with their corresponding displayed markers in the same frame
- **AND** if the endpoints use different X axes, each SHALL follow its own X transform

### Requirement: Screen-space bend and bias

`DrawPlotLink` SHALL expose writable `bend_px` and `curve_bias` properties.
`bend_px` SHALL be finite and signed, defaulting to `0.0`; `curve_bias` SHALL be
finite in `[0.0, 1.0]`, defaulting to `0.5`. For distinct projected endpoints
and nonzero bend, the item SHALL generate a screen-space cubic Bézier without
introducing additional record anchors.

#### Scenario: Preserve straight links by default
- **WHEN** `bend_px` is zero, including with a non-default `curve_bias`
- **THEN** the item SHALL use the existing straight-line path and arrow geometry
- **AND** changing the bias SHALL NOT move either endpoint

#### Scenario: Change the side and magnitude of the bow
- **WHEN** the caller sets a nonzero finite `bend_px` on a link with distinct projected endpoints, with adaptation disabled and no eligible outward references
- **THEN** the mathematical curve SHALL join the same independently projected anchors and bow to the specified side by a maximum perpendicular displacement of `abs(bend_px)` ImGui draw-list pixel units before tessellation and rasterization
- **AND** a positive bend SHALL use the normal `(-dy, dx)` to the directed chord from `p1` to `p2`, while a negative bend SHALL use the opposite side
- **AND** reversing the sign SHALL mirror the bow across the projected chord without moving the anchors
- **AND** panning, zooming, or resizing SHALL recompute the curve from the current projections while retaining its pixel-space bend magnitude, subject to normal framebuffer scaling

#### Scenario: Bias the shape toward either endpoint
- **WHEN** the caller sets `curve_bias` to `0.5`
- **THEN** the bow SHALL be symmetric about the chord midpoint
- **AND** values below `0.5` SHALL pull the bow toward `p1`, while values above `0.5` SHALL pull it toward `p2`
- **AND** the bias SHALL control shape rather than specifying the exact chord fraction of the maximum bend

#### Scenario: Reject invalid curve properties
- **WHEN** the caller assigns a non-finite `bend_px` or a non-finite or out-of-range `curve_bias`
- **THEN** the assignment SHALL raise a configuration error and SHALL NOT replace that property's previous value
- **AND** both bias endpoints `0.0` and `1.0` SHALL be accepted

#### Scenario: Handle coincident projected endpoints
- **WHEN** both endpoints project to the same pixel, regardless of the stored bend or bias
- **THEN** the item SHALL use the existing coincident straight-line behavior and draw no arrowheads
- **AND** the stored shape properties SHALL remain unchanged and apply again when the projections separate

### Requirement: Optional distance-adaptive bend

`DrawPlotLink` SHALL expose writable `bend_ratio`, default `None`, accepting
only `None` or a finite nonnegative number. It SHALL calculate the effective
bend magnitude in the native render frame from the projected endpoint distance.

#### Scenario: Preserve the fixed bend by default
- **WHEN** `bend_ratio` is `None`
- **THEN** the effective magnitude SHALL be `abs(bend_px)` as before
- **AND** changing the ratio SHALL NOT modify the stored `bend_px` or `curve_bias`

#### Scenario: Limit the bend by screen distance
- **WHEN** `bend_ratio` is nonnegative and both endpoints project to a distance `d` apart
- **THEN** the mathematical curve's maximum perpendicular displacement SHALL be `min(abs(bend_px), bend_ratio * d)` display-space pixels before tessellation and rasterization
- **AND** the limit SHALL be recalculated from same-frame projections after independent axis motion or plot resize
- **AND** the ratio SHALL NOT be interpreted as a circular-arc radius

#### Scenario: Draw without a bow
- **WHEN** the ratio is zero, `bend_px` is zero, or the projected endpoints coincide
- **THEN** the item SHALL use the existing straight-link behavior and preserve the stored manual bend and bias

#### Scenario: Reject invalid ratios
- **WHEN** the caller assigns a negative or non-finite ratio
- **THEN** the assignment SHALL raise a configuration error without replacing the prior ratio

### Requirement: Explicit outward-routing references

`DrawPlotLink` SHALL expose writable `curve_references`, a pair of equally
long ordered point and axis-pair sequences, defaulting to `((), ())`. Each
reference SHALL use its supplied axes and SHALL NOT affect fit or hit testing.
Updates SHALL replace the full paired value atomically.

#### Scenario: Configure exact group anchors
- **WHEN** a caller supplies point and axis sequences of equal length using supported X/Y axis pairs
- **THEN** the item SHALL store the explicit data-space points and axes in their supplied order, including disabled axes and non-finite numeric points
- **AND** its getter SHALL return a detached snapshot rather than mutable internal storage
- **AND** `((), ())` SHALL disable outward routing

#### Scenario: Reject malformed reference updates
- **WHEN** the sequence lengths differ, a point is malformed or nonnumeric, or an axis pair is malformed, unsupported, or reversed
- **THEN** the update SHALL raise a configuration error without changing either previous sequence

#### Scenario: Project the group centroid
- **WHEN** a link has nonzero effective bend and configured reference anchors
- **THEN** it SHALL project each eligible anchor on its assigned axes in the current native frame and calculate their screen-space centroid
- **AND** it SHALL skip anchors on disabled axes or with non-finite source or projected coordinates, without treating finite off-plot coordinates as missing
- **AND** it SHALL NOT average raw coordinates across different axes or allocate a projected-reference array every frame

### Requirement: Outward screen-space bend direction

With eligible references and nonzero effective bend, `DrawPlotLink` SHALL choose
the bow side away from the projected reference centroid, overriding the stored
manual sign without modifying the stored bend or bias.

#### Scenario: Bow away on opposite sides
- **WHEN** the projected link midpoint is on either side of the projected group centroid
- **THEN** the selected normal direction SHALL satisfy `dot(sign * N, midpoint - centroid) >= 0`
- **AND** links on opposite sides SHALL bow away from the group in their current screen-space geometry

#### Scenario: Break a center tie deterministically
- **WHEN** the dot product is exactly zero and eligible references exist
- **THEN** the item SHALL choose the perpendicular pointing right when possible, otherwise the perpendicular pointing up in screen coordinates

#### Scenario: Fall back to the manual sign
- **WHEN** the reference sequences are empty or no reference can be projected
- **THEN** the item SHALL retain the existing sign of `bend_px` for that frame
- **AND** a later eligible reference SHALL affect the bow direction in its first projectable frame

#### Scenario: Independently toggle both modes
- **WHEN** the caller enables or disables adaptation and outward routing in any combination
- **THEN** the next frame SHALL use the corresponding adaptive magnitude and outward or manual direction
- **AND** disabling both SHALL restore existing fixed signed-bend behavior without changing stored endpoints, `bend_px`, or `curve_bias`
- **AND** arrowheads SHALL follow the effective curve's current endpoint tangents

#### Scenario: Follow current transforms
- **WHEN** independent Y or X axis navigation, zoom, or plot resize moves endpoints or references
- **THEN** the link SHALL remain attached and select its magnitude and outward direction using projections from that same frame
- **AND** references SHALL remain passive, excluded from fitting, and not become hit targets

### Requirement: Optional endpoint arrowheads

`DrawPlotLink` SHALL expose writable `arrow_p1` and `arrow_p2` booleans
defaulting to `False` and a positive, finite `arrow_size_px` defaulting to
`10.0`. The item SHALL draw open arrowheads pointing outward at the selected
endpoints, using the link's color and `thickness_px`. Arrowheads SHALL use
display-space geometry, clip to the plot, and never affect fit or create a
legend entry.

#### Scenario: Select either or both arrowheads
- **WHEN** the application enables `arrow_p1`, `arrow_p2`, or both on an existing link
- **THEN** only the selected endpoints SHALL show outward-pointing heads in the next frame
- **AND** disabling both SHALL remove the heads without changing the straight or curved path or recreating the link

#### Scenario: Keep arrowheads aligned and fixed-size
- **WHEN** the axes pan or zoom independently, or the plot resizes
- **THEN** each enabled head SHALL follow its endpoint and the outward screen-space path tangent in the same frame, using the chord direction for a straight link
- **AND** its display-space size SHALL remain unchanged unless capped by the projected chord length
- **AND** the uncapped head length SHALL be `arrow_size_px` and its total width SHALL equal its actual length

#### Scenario: Handle short and coincident segments
- **WHEN** the projected chord is shorter than the requested heads, whether the link is straight or curved
- **THEN** one head SHALL be capped at the chord length and two heads SHALL each be capped at half that length
- **AND** coincident projected endpoints SHALL produce no heads

#### Scenario: Suppress or clip arrowheads
- **WHEN** an endpoint is unavailable, or the projected endpoints coincide
- **THEN** no head SHALL be drawn
- **AND** when an endpoint is finite but off-plot, its head SHALL clip normally rather than being pinned to the plot edge
- **AND** unavailable endpoints SHALL suppress all heads even when a warning is drawn at the remaining endpoint

#### Scenario: Validate head size
- **WHEN** the caller assigns zero, a negative value, or a non-finite `arrow_size_px`
- **THEN** the assignment SHALL raise a configuration error and retain the previous value

### Requirement: Plot-local overlay behavior

DearCyGui SHALL render the link only in an active `DrawInPlot` drawing pass in
plot coordinates, honor the drawing item's and container's visibility, and
clip the link path to the plot rectangle. A link SHALL NOT register its own
legend item, submit fit points, or change which axes other drawings use.

#### Scenario: Clip a segment that crosses the plot
- **WHEN** the endpoints are outside the visible limits but the segment crosses the plot rectangle
- **THEN** the visible portion SHALL render inside the rectangle and no part of the link SHALL be drawn outside it

#### Scenario: Clip a curve that enters the plot
- **WHEN** both endpoints project outside the plot rectangle but a curved link enters it
- **THEN** the visible portion of the curve SHALL render inside the rectangle without treating either endpoint as unavailable

#### Scenario: Fit the plot with an outlying link
- **WHEN** autofit runs for the same visible data with and without a link whose coordinates lie outside the data bounds
- **THEN** the fitted axis limits SHALL be identical, even if `DrawInPlot.ignore_fit` is `False`

#### Scenario: Draw alongside ordinary lines or outside the plot
- **WHEN** a link and an ordinary `DrawLine` are drawn in the same `DrawInPlot`
- **THEN** `DrawLine` SHALL continue to use the container's axes and its existing fit behavior
- **AND** when a link is traversed by a non-plot draw list, it SHALL draw nothing without interfering with ordinary drawing items there

### Requirement: Unavailable endpoint handling

DearCyGui SHALL omit the entire link path for a frame when any endpoint axis
is disabled, an endpoint coordinate is non-finite, or either endpoint projection is
non-finite. It SHALL NOT substitute an axis or reuse a previous pixel position.

#### Scenario: Disable and re-enable a secondary axis
- **WHEN** a link references Y2 and that axis is disabled while the plot and overlay container remain visible
- **THEN** the whole link SHALL disappear
- **AND** re-enabling Y2 SHALL restore the link on that axis once both endpoints are projectable, without rebinding the item

#### Scenario: An endpoint is temporarily unavailable
- **WHEN** a previously drawable endpoint is assigned a non-finite coordinate or its projection becomes non-finite
- **THEN** the link path SHALL be absent on that frame
- **AND** the same item SHALL draw again as soon as both endpoints are usable

### Requirement: Opt-in missing-endpoint warning

`DrawPlotLink` SHALL expose a writable `warn_on_missing_endpoint` boolean that
defaults to `False`. When enabled and exactly one endpoint is unavailable, the
item SHALL draw a fixed display-size warning cross centered at the current
projection of the other endpoint instead of the link path. The warning SHALL obey
normal plot clipping and item and container visibility, contribute no fit
points, and register no separate legend item.

#### Scenario: Mark the remaining endpoint
- **WHEN** `warn_on_missing_endpoint=True` and one endpoint uses a disabled axis or cannot be projected to finite pixels
- **THEN** the cross SHALL appear at the other endpoint's current position in that frame, with no link path
- **AND** panning or zooming the remaining endpoint's axes SHALL move the cross with that endpoint without changing the cross's display-space size
- **AND** when both endpoints can be projected again, the configured link path SHALL replace the cross in the same frame

#### Scenario: Do not warn by default or without a usable anchor
- **WHEN** either endpoint is unavailable and `warn_on_missing_endpoint=False`, or when neither endpoint can be projected regardless of the setting
- **THEN** the item SHALL draw neither a link path nor a warning

#### Scenario: Do not treat clipping as failure
- **WHEN** an endpoint's projection is finite but lies outside the plot rectangle
- **THEN** the item SHALL NOT treat that endpoint as missing because it is off-screen
- **AND** if the other endpoint is unavailable and warnings are enabled, the cross SHALL be clipped at its true projected position rather than moved inside the plot

### Requirement: Configurable warning size

`DrawPlotLink` SHALL expose a writable, positive, finite `warning_size_px`
defaulting to `20.0`, specifying the cross's total display-space width and
height. Its two strokes SHALL remain 2 pixels wide.

#### Scenario: Configure warning size
- **WHEN** the caller changes `warning_size_px` to a positive finite value
- **THEN** the next frame SHALL render the warning with that display-space width and height, unchanged by plot zoom or theme line weight
- **AND** assigning zero, a negative value, or a non-finite value SHALL raise a configuration error without replacing the previous size

### Requirement: Standalone verification demo

The repository SHALL include `plot_link_demo.py` in the fork root, a standalone demo that
runs with the rebuilt DearCyGui package and uses synthetic data without
DearCyFi or external data sources. It SHALL open in a maximized window with
separate **Scatter**, **Candles and Quotes**, and **Performance** tabs.

#### Scenario: Switch between full-window test plots
- **WHEN** a developer selects either demo tab or resizes the window
- **THEN** only the selected plot SHALL be visible and SHALL fill the available tab area below the controls and instructions

#### Scenario: Exercise axis motion, clipping, and visibility locally
- **WHEN** a developer selects the **Scatter** tab in the demo
- **THEN** it SHALL display two scatter series on Y1 and Y2 in one plot and connect one marker from each series
- **AND** the developer SHALL be able to move Y2 independently, pan a marker off-screen to observe clipping, and disable and re-enable Y2 to observe the warning and recovery
- **AND** a separate series visibility control SHALL demonstrate that the demo can intentionally hide the series and its link together without a warning
- **AND** separate links SHALL visibly illustrate p1-only, p2-only, and bidirectional arrowheads alongside the plain link
- **AND** bend and bias controls SHALL allow a developer to compare straight and curved links, exercise both bend signs and the full bias range, and observe tangent-aligned curved arrowheads
- **AND** separate adaptive-bend and bow-away controls SHALL exercise all four combinations using synthetic references on different axes and links on opposite sides of their projected centroid
- **AND** switching either control SHALL preserve the manual bend and bias

#### Scenario: Exercise links between custom drawn glyphs
- **WHEN** a developer selects the **Candles and Quotes** tab in the demo
- **THEN** it SHALL display candles and individual quote markers drawn in separate `DrawInPlot` containers on different Y axes
- **AND** a link within that plot SHALL join one candle's close and one quote marker's center, with each end staying on its anchor when the developer pans or zooms either Y axis independently
- **AND** a nonzero-bend link with an arrowhead at the quote end SHALL demonstrate the features on custom-drawn glyphs

#### Scenario: Compare straight and curved link performance
- **WHEN** a developer selects the **Performance** tab
- **THEN** it SHALL provide a deterministic synthetic cross-axis workload with configurable counts from zero through at least 2,000 links, including presets for 0, 100, 1,000, and 2,000
- **AND** straight and curved modes SHALL use the same endpoint data, axes, item count, styling, and plot geometry, with configurable nonzero bend and bias for the curved mode
- **AND** the plot SHALL remain interactive and the demo SHALL render continuously without waiting for input
- **AND** controls SHALL allow switching modes, adjusting count, resetting measurements, and controlling vsync

#### Scenario: Interpret performance measurements
- **WHEN** the developer runs a workload after warmup
- **THEN** the demo SHALL display the count of samples and rolling mean and 95th-percentile viewport CPU rendering and whole-frame times, and FPS derived from the mean whole-frame time
- **AND** it SHALL show vsync state and rendered vertex and index counts and identify the timings as viewport-wide rather than isolated link or GPU timings
- **AND** it SHALL discard 30 warmup frames and retain the latest 120 samples, resetting on workload, shape, vsync, selected-tab, or manual reset changes
- **AND** it SHALL show the sample count but withhold timing statistics until 120 samples are available, and calculate the 95th percentile using the nearest-rank method
- **AND** the zero-link workload SHALL provide an approximate viewport baseline without claiming to isolate curve cost
