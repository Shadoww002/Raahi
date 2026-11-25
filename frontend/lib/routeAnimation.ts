import type { PlanDay } from "./types";

export type LngLat = [number, number];

export interface StopMilestone {
  stopIndex: number;
  progress: number;
  coord: LngLat;
}

export interface DayRoutePolyline {
  coords: LngLat[];
  cumDistKm: number[];
  totalDistKm: number;
  stopMilestones: StopMilestone[];
  legProgressRanges: { start: number; end: number; legIndex: number }[];
}

export interface RouteFrameState {
  markerCoord: LngLat;
  bearingDeg: number;
  completedCoords: LngLat[];
  activeStopIndex: number;
  activeLegIndex: number;
}

function haversineKm(a: LngLat, b: LngLat): number {
  const toRad = (deg: number) => (deg * Math.PI) / 180;
  const dLat = toRad(b[1] - a[1]);
  const dLon = toRad(b[0] - a[0]);
  const lat1 = toRad(a[1]);
  const lat2 = toRad(b[1]);
  const sinDLat = Math.sin(dLat / 2);
  const sinDLon = Math.sin(dLon / 2);
  const h =
    sinDLat * sinDLat + Math.cos(lat1) * Math.cos(lat2) * sinDLon * sinDLon;
  return 6371 * 2 * Math.atan2(Math.sqrt(h), Math.sqrt(Math.max(0, 1 - h)));
}

function bearingDegrees(a: LngLat, b: LngLat): number {
  const toRad = (deg: number) => (deg * Math.PI) / 180;
  const toDeg = (rad: number) => (rad * 180) / Math.PI;
  const lat1 = toRad(a[1]);
  const lat2 = toRad(b[1]);
  const dLon = toRad(b[0] - a[0]);
  const y = Math.sin(dLon) * Math.cos(lat2);
  const x =
    Math.cos(lat1) * Math.sin(lat2) -
    Math.sin(lat1) * Math.cos(lat2) * Math.cos(dLon);
  return (toDeg(Math.atan2(y, x)) + 360) % 360;
}

function subdivideSegment(a: LngLat, b: LngLat, steps = 8): LngLat[] {
  const pts: LngLat[] = [];
  for (let i = 0; i <= steps; i++) {
    const t = i / steps;
    pts.push([a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])]);
  }
  return pts;
}

export function buildDayRoutePolyline(day: PlanDay): DayRoutePolyline {
  const coords: LngLat[] = [];
  const stopVertexIndices: number[] = [];

  if (day.stops.length === 0) {
    return {
      coords: [[75.7873, 26.9124]],
      cumDistKm: [0],
      totalDistKm: 0,
      stopMilestones: [],
      legProgressRanges: [],
    };
  }

  stopVertexIndices.push(0);

  for (let legIdx = 0; legIdx < day.legs.length; legIdx++) {
    const leg = day.legs[legIdx];
    const fromStop = day.stops[legIdx];
    const toStop = day.stops[legIdx + 1];
    let rawCoords: LngLat[] =
      leg.geometry_coords && leg.geometry_coords.length >= 2
        ? (leg.geometry_coords.map((c) => [c[0], c[1]]) as LngLat[])
        : [
            [fromStop.place.lon, fromStop.place.lat],
            [toStop.place.lon, toStop.place.lat],
          ];

    if (rawCoords.length === 2) {
      rawCoords = subdivideSegment(rawCoords[0], rawCoords[1], 10);
    }

    if (coords.length === 0) {
      coords.push(...rawCoords);
    } else {
      coords.push(...rawCoords.slice(1));
    }
    stopVertexIndices.push(coords.length - 1);
  }

  if (coords.length === 0) {
    const first = day.stops[0].place;
    coords.push([first.lon, first.lat]);
  }

  const cumDistKm: number[] = [0];
  for (let i = 1; i < coords.length; i++) {
    cumDistKm.push(cumDistKm[i - 1] + haversineKm(coords[i - 1], coords[i]));
  }
  const totalDistKm = cumDistKm[cumDistKm.length - 1];

  const stopMilestones: StopMilestone[] = stopVertexIndices.map((vIdx, stopIdx) => ({
    stopIndex: stopIdx,
    progress: totalDistKm > 1e-6 ? cumDistKm[vIdx] / totalDistKm : 0,
    coord: coords[vIdx],
  }));

  const legProgressRanges = day.legs.map((_, legIndex) => ({
    legIndex,
    start: stopMilestones[legIndex]?.progress ?? 0,
    end: stopMilestones[legIndex + 1]?.progress ?? 1,
  }));

  return {
    coords,
    cumDistKm,
    totalDistKm,
    stopMilestones,
    legProgressRanges,
  };
}

export function interpolateRouteAtProgress(
  polyline: DayRoutePolyline,
  rawProgress: number
): RouteFrameState {
  const u = Math.max(0, Math.min(1, rawProgress));
  const { coords, cumDistKm, totalDistKm, stopMilestones, legProgressRanges } =
    polyline;

  if (coords.length < 2 || totalDistKm <= 1e-6) {
    return {
      markerCoord: coords[0],
      bearingDeg: 0,
      completedCoords: [coords[0]],
      activeStopIndex: 0,
      activeLegIndex: 0,
    };
  }

  const targetS = u * totalDistKm;
  let segIdx = 0;
  for (let i = 1; i < cumDistKm.length; i++) {
    if (cumDistKm[i] >= targetS) {
      segIdx = i - 1;
      break;
    }
    segIdx = i - 1;
  }

  const s0 = cumDistKm[segIdx];
  const s1 = cumDistKm[segIdx + 1];
  const segLen = Math.max(1e-9, s1 - s0);
  const alpha = Math.max(0, Math.min(1, (targetS - s0) / segLen));

  const p0 = coords[segIdx];
  const p1 = coords[segIdx + 1];
  const markerCoord: LngLat = [
    p0[0] + alpha * (p1[0] - p0[0]),
    p0[1] + alpha * (p1[1] - p0[1]),
  ];

  const completedCoords = [...coords.slice(0, segIdx + 1), markerCoord];
  const bearingDeg = bearingDegrees(p0, p1);

  let activeStopIndex = 0;
  for (const m of stopMilestones) {
    if (u + 1e-4 >= m.progress) {
      activeStopIndex = m.stopIndex;
    }
  }

  let activeLegIndex = 0;
  for (const r of legProgressRanges) {
    if (u >= r.start && u <= r.end + 1e-4) {
      activeLegIndex = r.legIndex;
      break;
    }
  }

  return {
    markerCoord,
    bearingDeg,
    completedCoords,
    activeStopIndex,
    activeLegIndex,
  };
}
