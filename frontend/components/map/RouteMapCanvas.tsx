"use client";

import * as React from "react";
import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";

import type { CorridorFoodStop, PlanDay } from "@/lib/types";
import {
  interpolateRouteAtProgress,
  type DayRoutePolyline,
  type LngLat,
} from "@/lib/routeAnimation";

export interface RouteMapCanvasHandle {
  updateFrame: (progress: number, followCamera: boolean) => void;
}

interface RouteMapCanvasProps {
  day: PlanDay;
  polyline: DayRoutePolyline;
  corridorFood: CorridorFoodStop[];
  progress: number;
  cameraFollow: boolean;
  fitTrigger: number;
  onStopClick: (stopIndex: number) => void;
  onFoodClick: (food: CorridorFoodStop) => void;
  onUserPan?: () => void;
}

const LIGHT_TILES = ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"];
const DARK_TILES = ["https://basemaps.cartocdn.com/dark_all/{z}/{x}/{y}.png"];

function buildRasterStyle(isDark: boolean): maplibregl.StyleSpecification {
  return {
    version: 8,
    sources: {
      osm: {
        type: "raster",
        tiles: isDark ? DARK_TILES : LIGHT_TILES,
        tileSize: 256,
        attribution: isDark
          ? "© OpenStreetMap contributors © CARTO"
          : "© OpenStreetMap contributors",
        maxzoom: 19,
      },
    },
    layers: [
      {
        id: "osm-background",
        type: "background",
        paint: {
          "background-color": isDark ? "#111629" : "#FAF5EC",
        },
      },
      {
        id: "osm-tiles",
        type: "raster",
        source: "osm",
        paint: {
          "raster-saturation": isDark ? 0 : -0.15,
          "raster-brightness-min": isDark ? 0.0 : 0.04,
        },
      },
    ],
  };
}

function buildStopsFeatureCollection(day: PlanDay, activeStopIndex: number) {
  return {
    type: "FeatureCollection" as const,
    features: day.stops.map((s, idx) => ({
      type: "Feature" as const,
      geometry: {
        type: "Point" as const,
        coordinates: [s.place.lon, s.place.lat],
      },
      properties: {
        stopIndex: idx,
        label: idx === 0 ? "S" : idx === day.stops.length - 1 ? "E" : String(idx),
        name: s.place.name,
        role: s.role,
        active: idx === activeStopIndex ? 1 : 0,
      },
    })),
  };
}

function buildFoodFeatureCollection(
  corridorFood: CorridorFoodStop[],
  progress: number
) {
  return {
    type: "FeatureCollection" as const,
    features: corridorFood.map((f, idx) => ({
      type: "Feature" as const,
      geometry: {
        type: "Point" as const,
        coordinates: [f.place.lon, f.place.lat],
      },
      properties: {
        foodIndex: idx,
        name: f.place.name,
        revealed: progress + 0.015 >= f.route_progress ? 1 : 0,
      },
    })),
  };
}

export const RouteMapCanvas = React.forwardRef<
  RouteMapCanvasHandle,
  RouteMapCanvasProps
>(function RouteMapCanvas(
  {
    day,
    polyline,
    corridorFood,
    progress,
    cameraFollow,
    fitTrigger,
    onStopClick,
    onFoodClick,
    onUserPan,
  },
  ref
) {
  const containerRef = React.useRef<HTMLDivElement>(null);
  const mapRef = React.useRef<maplibregl.Map | null>(null);
  const readyRef = React.useRef(false);
  const [webglUnavailable, setWebglUnavailable] = React.useState(false);

  const onStopClickRef = React.useRef(onStopClick);
  const onFoodClickRef = React.useRef(onFoodClick);
  const onUserPanRef = React.useRef(onUserPan);
  onStopClickRef.current = onStopClick;
  onFoodClickRef.current = onFoodClick;
  onUserPanRef.current = onUserPan;

  const dayRef = React.useRef(day);
  dayRef.current = day;
  const polylineRef = React.useRef(polyline);
  polylineRef.current = polyline;
  const corridorFoodRef = React.useRef(corridorFood);
  corridorFoodRef.current = corridorFood;
  const lastStopStateRef = React.useRef<string>("");
  const lastFoodStateRef = React.useRef<string>("");

  const pushGeoJsonFrame = React.useCallback(
    (p: number, followCamera: boolean) => {
      const map = mapRef.current;
      if (!map || !readyRef.current) return;
      const frame = interpolateRouteAtProgress(polylineRef.current, p);

      (map.getSource("route-completed") as maplibregl.GeoJSONSource | undefined)?.setData({
        type: "Feature",
        geometry: { type: "LineString", coordinates: frame.completedCoords },
        properties: {},
      });
      (map.getSource("traveler-marker") as maplibregl.GeoJSONSource | undefined)?.setData({
        type: "Feature",
        geometry: { type: "Point", coordinates: frame.markerCoord },
        properties: {},
      });

      const stopKey = `${dayRef.current.day_number}:${frame.activeStopIndex}`;
      if (stopKey !== lastStopStateRef.current) {
        lastStopStateRef.current = stopKey;
        (map.getSource("stops") as maplibregl.GeoJSONSource | undefined)?.setData(
          buildStopsFeatureCollection(dayRef.current, frame.activeStopIndex)
        );
      }

      const revealedCount = corridorFoodRef.current.filter(
        (f) => p + 0.015 >= f.route_progress
      ).length;
      const foodKey = `${dayRef.current.day_number}:${revealedCount}:${corridorFoodRef.current.length}`;
      if (foodKey !== lastFoodStateRef.current) {
        lastFoodStateRef.current = foodKey;
        (map.getSource("corridor-food") as maplibregl.GeoJSONSource | undefined)?.setData(
          buildFoodFeatureCollection(corridorFoodRef.current, p)
        );
      }

      if (followCamera) {
        map.jumpTo({ center: frame.markerCoord });
      }
    },
    []
  );

  React.useImperativeHandle(
    ref,
    () => ({
      updateFrame: (p: number, followCamera: boolean) => {
        pushGeoJsonFrame(p, followCamera);
      },
    }),
    [pushGeoJsonFrame]
  );

  const frame = React.useMemo(
    () => interpolateRouteAtProgress(polyline, progress),
    [polyline, progress]
  );

  // Initialize MapLibre once
  React.useEffect(() => {
    const el = containerRef.current;
    if (!el || mapRef.current) return;
    const initialDark =
      typeof document !== "undefined" &&
      document.documentElement.classList.contains("dark");

    let map: maplibregl.Map;
    try {
      map = new maplibregl.Map({
        container: el,
        style: buildRasterStyle(initialDark),
        center: polyline.coords[0] ?? [75.7873, 26.9124],
        zoom: 12.6,
        pitch: 18,
        touchPitch: false,
      });
    } catch {
      setWebglUnavailable(true);
      return;
    }

    const observer = new MutationObserver(() => {
      if (!readyRef.current || !mapRef.current) return;
      const isDarkNow = document.documentElement.classList.contains("dark");
      const src = mapRef.current.getSource("osm") as maplibregl.RasterTileSource | undefined;
      src?.setTiles(isDarkNow ? DARK_TILES : LIGHT_TILES);
      mapRef.current.setPaintProperty(
        "osm-background",
        "background-color",
        isDarkNow ? "#111629" : "#FAF5EC"
      );
      mapRef.current.setPaintProperty(
        "route-full-line",
        "line-color",
        isDarkNow ? "#93A8E8" : "#1B2440"
      );
    });
    observer.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["class"],
    });

    map.addControl(new maplibregl.NavigationControl({ showCompass: true }), "top-right");

    map.on("dragstart", () => {
      onUserPanRef.current?.();
    });

    map.on("load", () => {
      readyRef.current = true;

      map.addSource("route-full", {
        type: "geojson",
        data: {
          type: "Feature",
          geometry: { type: "LineString", coordinates: polylineRef.current.coords },
          properties: {},
        },
      });
      map.addSource("route-completed", {
        type: "geojson",
        data: {
          type: "Feature",
          geometry: { type: "LineString", coordinates: frame.completedCoords },
          properties: {},
        },
      });
      map.addSource("corridor-food", {
        type: "geojson",
        data: buildFoodFeatureCollection(corridorFoodRef.current, progress),
      });
      map.addSource("stops", {
        type: "geojson",
        data: buildStopsFeatureCollection(dayRef.current, frame.activeStopIndex),
      });
      map.addSource("traveler-marker", {
        type: "geojson",
        data: {
          type: "Feature",
          geometry: { type: "Point", coordinates: frame.markerCoord },
          properties: {},
        },
      });

      map.addLayer({
        id: "route-full-line",
        type: "line",
        source: "route-full",
        paint: {
          "line-color": "#1B2440",
          "line-width": 3.5,
          "line-opacity": 0.4,
          "line-dasharray": [2, 2],
        },
      });

      map.addLayer({
        id: "route-completed-line",
        type: "line",
        source: "route-completed",
        layout: { "line-cap": "round", "line-join": "round" },
        paint: {
          "line-color": "#C4512D",
          "line-width": 5,
          "line-opacity": 0.92,
        },
      });

      map.addLayer({
        id: "corridor-food-circles",
        type: "circle",
        source: "corridor-food",
        paint: {
          "circle-radius": ["case", ["==", ["get", "revealed"], 1], 8, 5],
          "circle-color": ["case", ["==", ["get", "revealed"], 1], "#C88D23", "#94A3B8"],
          "circle-stroke-width": 2,
          "circle-stroke-color": "#FFFDF9",
          "circle-opacity": ["case", ["==", ["get", "revealed"], 1], 0.95, 0.45],
        },
      });

      map.addLayer({
        id: "stops-circles",
        type: "circle",
        source: "stops",
        paint: {
          "circle-radius": ["case", ["==", ["get", "active"], 1], 14, 11],
          "circle-color": ["case", ["==", ["get", "active"], 1], "#C4512D", "#1B2440"],
          "circle-stroke-width": 2.5,
          "circle-stroke-color": "#FFFDF9",
        },
      });

      map.addLayer({
        id: "stops-labels",
        type: "symbol",
        source: "stops",
        layout: {
          "text-field": ["get", "label"],
          "text-size": 11,
          "text-font": ["Open Sans Bold", "Arial Unicode MS Bold"],
        },
        paint: { "text-color": "#FFFFFF" },
      });

      map.addLayer({
        id: "traveler-halo",
        type: "circle",
        source: "traveler-marker",
        paint: {
          "circle-radius": 14,
          "circle-color": "#C4512D",
          "circle-opacity": 0.25,
        },
      });

      map.addLayer({
        id: "traveler-dot",
        type: "circle",
        source: "traveler-marker",
        paint: {
          "circle-radius": 7,
          "circle-color": "#C4512D",
          "circle-stroke-width": 2.5,
          "circle-stroke-color": "#FFFFFF",
        },
      });

      map.on("click", "stops-circles", (e) => {
        const idx = e.features?.[0]?.properties?.stopIndex;
        if (typeof idx === "number") onStopClickRef.current(idx);
      });

      map.on("click", "corridor-food-circles", (e) => {
        const fIdx = e.features?.[0]?.properties?.foodIndex;
        if (typeof fIdx === "number" && corridorFoodRef.current[fIdx]) {
          onFoodClickRef.current(corridorFoodRef.current[fIdx]);
        }
      });

      map.on("mouseenter", "stops-circles", () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", "stops-circles", () => {
        map.getCanvas().style.cursor = "";
      });
      map.on("mouseenter", "corridor-food-circles", () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", "corridor-food-circles", () => {
        map.getCanvas().style.cursor = "";
      });
    });

    mapRef.current = map;
    return () => {
      observer.disconnect();
      readyRef.current = false;
      map.remove();
      mapRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Fit bounds when day or fitTrigger changes
  React.useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current) return;

    const fullSrc = map.getSource("route-full") as maplibregl.GeoJSONSource | undefined;
    fullSrc?.setData({
      type: "Feature",
      geometry: { type: "LineString", coordinates: polyline.coords },
      properties: {},
    });

    if (polyline.coords.length >= 2) {
      const bounds = polyline.coords.reduce(
        (b, coord) => b.extend(coord as LngLat),
        new maplibregl.LngLatBounds(polyline.coords[0], polyline.coords[0])
      );
      map.fitBounds(bounds, { padding: 56, duration: 650, maxZoom: 14.5 });
    }
  }, [day, polyline, fitTrigger]);

  // Smooth camera easeTo on discrete UI scrubber/stop jumps
  React.useEffect(() => {
    pushGeoJsonFrame(progress, false);
    const map = mapRef.current;
    if (map && readyRef.current && cameraFollow) {
      map.easeTo({ center: frame.markerCoord, duration: 450 });
    }
  }, [progress, cameraFollow, frame.markerCoord, pushGeoJsonFrame]);

  if (webglUnavailable) {
    const lons = polyline.coords.map((c) => c[0]);
    const lats = polyline.coords.map((c) => c[1]);
    const minLon = Math.min(...lons);
    const maxLon = Math.max(...lons, minLon + 0.01);
    const minLat = Math.min(...lats);
    const maxLat = Math.max(...lats, minLat + 0.01);

    const toSvg = ([lon, lat]: LngLat) => {
      const x = 30 + ((lon - minLon) / (maxLon - minLon)) * 540;
      const y = 270 - ((lat - minLat) / (maxLat - minLat)) * 240;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    };

    const markerSvg = toSvg(frame.markerCoord).split(",");

    return (
      <div
        data-testid="route-map-svg-fallback"
        className="relative h-full w-full rounded-2xl bg-mutedSurface/60 border border-borderSubtle flex items-center justify-center overflow-hidden"
      >
        <svg viewBox="0 0 600 300" className="h-full w-full" aria-label="Day route preview">
          <polyline
            fill="none"
            stroke="#1B2440"
            strokeOpacity="0.3"
            strokeWidth="3"
            strokeDasharray="6 6"
            points={polyline.coords.map(toSvg).join(" ")}
          />
          <polyline
            fill="none"
            stroke="#C4512D"
            strokeWidth="5"
            strokeLinecap="round"
            points={frame.completedCoords.map(toSvg).join(" ")}
          />
          {day.stops.map((s, idx) => {
            const [cx, cy] = toSvg([s.place.lon, s.place.lat]).split(",");
            return (
              <circle
                key={`${s.place.place_id}-${idx}`}
                cx={cx}
                cy={cy}
                r={idx === frame.activeStopIndex ? 8 : 6}
                fill={idx === frame.activeStopIndex ? "#C4512D" : "#1B2440"}
                stroke="#FFFDF9"
                strokeWidth="2"
              />
            );
          })}
          <circle
            cx={markerSvg[0]}
            cy={markerSvg[1]}
            r="9"
            fill="#C88D23"
            stroke="#FFFFFF"
            strokeWidth="2.5"
          />
        </svg>
        <span className="absolute bottom-2 right-3 text-[10px] text-inkMuted">
          Route Preview (OpenStreetMap WebGL disabled in headless browser)
        </span>
      </div>
    );
  }

  return (
    <div
      ref={containerRef}
      data-testid="maplibre-container"
      className="h-full w-full rounded-2xl overflow-hidden touch-pan-y overscroll-contain"
      aria-label={`Animated route map for Day ${day.day_number}`}
    />
  );
});
