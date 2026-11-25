# Milestone 4 — HERO Animated Route Map (Concept, Math & Design Decisions)

> **Project:** Raahi — *"Welcome. Your trip, sorted."*
> **Purpose of this document:** Explain the geometry, 60fps playback math, smooth camera control, and route-corridor food matching powering Raahi's hero animated route map.

---

## 1. Concept & Intuition

A static list of places with times feels like a spreadsheet. Travelers understand a day best when they **watch their journey unfold across the city**: leaving their haveli at 09:00, gliding up to Amer Fort in the morning hills, pausing for lunch, winding back into the Pink City bazaars, and discovering popular kachori stalls or cafes right along the road they are already traveling.

Raahi's animated route map synchronizes four live elements along a single normalized timeline parameter $u \in [0, 1]$ for each day:
1. **The growing route polyline** (completed path in terracotta `#C4512D`, remaining path dashed indigo).
2. **A smooth 60fps moving traveler marker** + gentle camera tracking (`map.easeTo`).
3. **Active Stop Card & Leg HUD** showing current stop details, arrival/departure window, `"Why this"`, and travel time/distance for each leg.
4. **Popular Food Stops Along the Route** that light up as the traveler passes near them on the road corridor.

---

## 2. Step-by-Step Math & Algorithms

### Step 1: Cumulative Arc-Length Parameterization ($u \in [0, 1]$)

A day's route consists of $K$ legs joined end-to-end into a polyline of vertices $P_0, P_1, \dots, P_M$ where each $P_j = (\text{lon}_j, \text{lat}_j)$:

1. Compute physical segment lengths $L_j = \text{haversine\_km}(P_{j-1}, P_j)$ for $j = 1 \dots M$.
2. Build cumulative arc-length array:
   $$S_0 = 0, \qquad S_j = S_{j-1} + L_j, \qquad S_{\text{total}} = S_M$$
3. Normalize every vertex and every scheduled stop $i$ to a timeline fraction $u_j = S_j / S_{\text{total}} \in [0, 1]$.
4. Given any scrubber/animation progress $u \in [0, 1]$, find target arc length $s = u \cdot S_{\text{total}}$, locate the bracket $S_{j-1} \le s \le S_j$, and compute segment interpolation factor:
   $$\alpha = \frac{s - S_{j-1}}{S_j - S_{j-1}} \in [0, 1]$$
   Then the traveler marker position is:
   $$P(u) = (1 - \alpha) P_{j-1} + \alpha P_j$$
   And the completed route GeoJSON LineString is simply $[P_0, P_1, \dots, P_{j-1}, P(u)]$!

Because $s$ increases linearly with frame time $\Delta t$ (`requestAnimationFrame`), the marker moves at **constant geographic speed** along the polyline without jerking across densely vs sparsely sampled OSRM segments.

---

### Step 2: 60fps Playback Architecture (Avoiding React Re-Render Bottlenecks)

Updating React state 60 times per second causes full virtual-DOM reconciliation on every frame and degrades mobile frame rates. Instead:
- **`requestAnimationFrame` drives a mutable ref loop** (`progressRef.current`) that updates MapLibre's GeoJSON sources directly via `source.setData(...)` on the GPU/WebGL canvas at 60fps.
- **React UI state (`activeStopIndex`, `scrubberValue`) updates only at meaningful boundaries** (e.g., when crossing a stop milestone $u_{\text{stop}}$ or throttled to ~15–20 Hz for the scrubber bar), keeping DOM updates negligible while map rendering stays locked at 60fps.
- When `prefers-reduced-motion` is enabled or the user clicks **Next / Prev Stop** or drags the **Day Scrubber**, progress jumps smoothly to the exact stop $u_{\text{stop}}$.

---

### Step 3: Popular Food Stops Along the Route (Point-to-Segment Corridor Distance)

Given a day's polyline $[P_0, \dots, P_M]$ and every eligible `food` place $F$ (respecting `profile.diet` and excluding restaurants already scheduled for Lunch/Dinner that day):

1. Project coordinates around Jaipur center $(\phi_0, \lambda_0)$ into a flat local kilometer plane:
   $$x(\lambda) = (\lambda - \lambda_0) \cdot 111.32 \cdot \cos(\phi_0), \qquad y(\phi) = (\phi - \phi_0) \cdot 110.57$$
   *(Over Jaipur's ~30 km extent, equirectangular approximation error is $< 0.2\%$.)*
2. For each polyline segment $A_j \to B_j$ ($j = 1 \dots M$), let $\mathbf{v} = B_j - A_j$ and $\mathbf{w} = F - A_j$. Compute clamped projection parameter:
   $$t_j = \operatorname{clamp}\!\left(\frac{\mathbf{w} \cdot \mathbf{v}}{\|\mathbf{v}\|^2},\ 0,\ 1\right)$$
   Closest point on segment $j$ is $C_j = A_j + t_j \mathbf{v}$, and perpendicular distance is:
   $$d_j = \|F - C_j\|_2 \text{ (km)}$$
   Route progress at $C_j$ is:
   $$u_j(F) = \frac{S_{j-1} + t_j (S_j - S_{j-1})}{S_{\text{total}}}$$
3. Take the minimum corridor distance across all segments:
   $$d_{\perp}(F) = \min_{j} d_j, \qquad j^* = \arg\min_j d_j$$
4. Filter to food stops within corridor threshold $d_{\perp}(F) \le 0.75\text{ km}$ (750 meters off the planned path), and rank by corridor utility:
   $$U_{\text{corridor}}(F) = S_{\text{M2}}(F) - 15.0 \cdot d_{\perp}(F)$$
5. Return the top $6$ diverse food stops sorted along route progression $u_{j^*}(F)$ so each stop pops into focus exactly as the traveler passes it!

---

## 3. Design Decisions & Trade-offs

| Decision | Alternative Considered | Why We Chose This | Trade-off |
|---|---|---|---|
| **MapLibre GL JS + OSM raster tiles** | Google Maps SDK or Mapbox GL v2+ | 100% free, no API key or billing card required, open-source WebGL engine (`AGENTS.md`). | Public `tile.openstreetmap.org` tiles have fair-use rate limits and require internet (handled cleanly with background grid fallback). |
| **Direct `source.setData` in `requestAnimationFrame` + throttled React HUD** | React `useState` on every frame | Guarantees smooth 60fps marker & polyline animation on mobile viewports. | Slightly more imperative glue code in `RouteMapCanvas.tsx`. |
| **Equirectangular point-to-segment corridor math in Python** | External spatial DB (PostGIS) | Zero extra dependencies, sub-millisecond over 170 Jaipur restaurants, and fully unit-testable. | Local projection only valid within ~100 km of city center (always true for a city guide). |
| **Graceful WebGL fallback canvas** | Crash when WebGL is disabled | Keeps automated tests (`jsdom`) and low-end devices working cleanly without runtime exceptions. | Fallback preview lacks interactive pan/zoom tiles. |
