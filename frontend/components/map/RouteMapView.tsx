"use client";

import * as React from "react";
import Link from "next/link";
import { useReducedMotion } from "framer-motion";
import {
  ArrowLeft,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Clock,
  LocateFixed,
  Map as MapIcon,
  Maximize2,
  Minimize2,
  Navigation,
  Pause,
  Play,
  Sparkles,
  Utensils,
  WifiOff,
} from "lucide-react";

import {
  RouteMapCanvas,
  type RouteMapCanvasHandle,
} from "@/components/map/RouteMapCanvas";
import { PlaceDetailDialog } from "@/components/places/PlaceDetailDialog";
import { TripWorkspaceBar } from "@/components/trip/TripWorkspaceBar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { SkeletonCard } from "@/components/ui/SkeletonCard";
import {
  editPlan,
  fetchLatestPlanForProfile,
  fetchPlanMapData,
  generatePlan,
  getProfile,
} from "@/lib/api";
import {
  buildDayRoutePolyline,
  interpolateRouteAtProgress,
} from "@/lib/routeAnimation";
import {
  getCityLabel,
  isPlanStaleForProfile,
  useActiveCityId,
  useCityCatalog,
} from "@/lib/city";
import type { CorridorFoodStop, Place, PlanMapData, SavedTripProfile } from "@/lib/types";
import { cn, formatInr } from "@/lib/utils";

const STORAGE_KEY = "raahi_active_profile_id";
const SPEED_OPTIONS = [1, 2, 4] as const;

export function RouteMapView({ initialPlanId }: { initialPlanId?: string }) {
  const prefersReducedMotion = useReducedMotion();
  const cities = useCityCatalog();
  const [activeCityId] = useActiveCityId();

  const [mapData, setMapData] = React.useState<PlanMapData | null>(null);
  const [activeDayNum, setActiveDayNum] = React.useState<number>(1);
  const [progress, setProgress] = React.useState<number>(0);
  const [isPlaying, setIsPlaying] = React.useState<boolean>(false);
  const [speed, setSpeed] = React.useState<(typeof SPEED_OPTIONS)[number]>(1);
  const [cameraFollow, setCameraFollow] = React.useState<boolean>(true);
  const [fitTrigger, setFitTrigger] = React.useState<number>(0);
  const [useOsrm, setUseOsrm] = React.useState<boolean>(false);
  const [isFullscreen, setIsFullscreen] = React.useState<boolean>(false);
  const [isOffline, setIsOffline] = React.useState<boolean>(false);

  const stageRef = React.useRef<HTMLDivElement>(null);
  const canvasRef = React.useRef<RouteMapCanvasHandle>(null);
  const progressRef = React.useRef<number>(0);
  const cameraFollowRef = React.useRef<boolean>(true);
  cameraFollowRef.current = cameraFollow;
  progressRef.current = progress;

  const [isLoading, setIsLoading] = React.useState<boolean>(true);
  const [errorMsg, setErrorMsg] = React.useState<string | null>(null);
  const [selectedPlace, setSelectedPlace] = React.useState<Place | null>(null);

  const loadMapForPlanId = React.useCallback(async (planId: string) => {
    const data = await fetchPlanMapData(planId);
    setMapData(data);
    setActiveDayNum(data.plan.days[0]?.day_number ?? 1);
    setProgress(0);
    setIsPlaying(false);
  }, []);

  React.useEffect(() => {
    const syncOnline = () => setIsOffline(!window.navigator.onLine);
    syncOnline();
    window.addEventListener("online", syncOnline);
    window.addEventListener("offline", syncOnline);

    const handleFsChange = () => {
      if (!document.fullscreenElement) {
        setIsFullscreen(false);
      }
    };
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") setIsFullscreen(false);
    };
    document.addEventListener("fullscreenchange", handleFsChange);
    window.addEventListener("keydown", handleEsc);
    return () => {
      window.removeEventListener("online", syncOnline);
      window.removeEventListener("offline", syncOnline);
      document.removeEventListener("fullscreenchange", handleFsChange);
      window.removeEventListener("keydown", handleEsc);
    };
  }, []);

  const toggleFullscreen = async () => {
    if (isFullscreen) {
      if (typeof document !== "undefined" && document.fullscreenElement) {
        await document.exitFullscreen().catch(() => {});
      }
      setIsFullscreen(false);
      return;
    }
    const el = stageRef.current;
    if (el && typeof el.requestFullscreen === "function") {
      try {
        await el.requestFullscreen();
        setIsFullscreen(true);
        return;
      } catch {
        // Fall back to fixed viewport overlay when fullscreen API is unavailable
      }
    }
    setIsFullscreen(true);
  };

  React.useEffect(() => {
    let active = true;
    const bootstrap = async () => {
      setIsLoading(true);
      setErrorMsg(null);
      try {
        if (initialPlanId) {
          await loadMapForPlanId(initialPlanId);
          return;
        }
        const savedProfId =
          typeof window !== "undefined" ? window.localStorage.getItem(STORAGE_KEY) : null;
        let profileForFallback: SavedTripProfile | null = null;
        if (savedProfId) {
          try {
            const prof = await getProfile(savedProfId);
            profileForFallback = prof;
            if (prof.city_id === activeCityId) {
              const existing = await fetchLatestPlanForProfile(savedProfId);
              if (active && existing.plan_id && !isPlanStaleForProfile(existing, prof)) {
                await loadMapForPlanId(existing.plan_id);
                return;
              }
            }
          } catch {
            // Fall through to generate a fresh plan
          }
        }
        const generated = await generatePlan({
          city_id: activeCityId,
          profile_id:
            profileForFallback && profileForFallback.city_id === activeCityId
              ? savedProfId
              : null,
          profile:
            profileForFallback && profileForFallback.city_id !== activeCityId
              ? { ...profileForFallback, city_id: activeCityId }
              : null,
          use_osrm: false,
        });
        if (active && generated.plan_id) {
          await loadMapForPlanId(generated.plan_id);
        }
      } catch (err) {
        if (active) {
          setErrorMsg(
            err instanceof Error ? err.message : "Could not load animated route map."
          );
        }
      } finally {
        if (active) setIsLoading(false);
      }
    };
    void bootstrap();
    return () => {
      active = false;
    };
  }, [initialPlanId, activeCityId, loadMapForPlanId]);

  const currentDay =
    mapData?.plan.days.find((d) => d.day_number === activeDayNum) ??
    mapData?.plan.days[0];

  const polyline = React.useMemo(
    () => (currentDay ? buildDayRoutePolyline(currentDay) : null),
    [currentDay]
  );

  const corridorFood: CorridorFoodStop[] = React.useMemo(() => {
    if (!mapData || !currentDay) return [];
    return mapData.corridor_food_by_day[String(currentDay.day_number)] ?? [];
  }, [mapData, currentDay]);

  const frame = React.useMemo(
    () => (polyline ? interpolateRouteAtProgress(polyline, progress) : null),
    [polyline, progress]
  );

  // 60fps requestAnimationFrame loop driving MapLibre GeoJSON directly while throttling React HUD
  React.useEffect(() => {
    if (!isPlaying || prefersReducedMotion) return;
    let rafId = 0;
    let lastTs = performance.now();
    let lastUiSync = progressRef.current;
    const baseDurationMs = 18000;

    const tick = (now: number) => {
      const dt = Math.min(100, now - lastTs);
      lastTs = now;
      const next = Math.min(1, progressRef.current + (dt * speed) / baseDurationMs);
      progressRef.current = next;

      // Imperative 60fps MapLibre source update (zero React DOM churn)
      canvasRef.current?.updateFrame(next, cameraFollowRef.current);

      // Sync React HUD / scrubber at ~8-10 Hz or when playback ends
      if (next >= 1 || Math.abs(next - lastUiSync) >= 0.012) {
        lastUiSync = next;
        setProgress(next);
        if (next >= 1) {
          setIsPlaying(false);
          return;
        }
      }
      rafId = requestAnimationFrame(tick);
    };

    rafId = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(rafId);
  }, [isPlaying, speed, prefersReducedMotion]);

  const jumpToStop = (stopIndex: number) => {
    if (!polyline) return;
    const clamped = Math.max(0, Math.min(polyline.stopMilestones.length - 1, stopIndex));
    const milestone = polyline.stopMilestones[clamped];
    if (milestone) {
      setIsPlaying(false);
      setProgress(milestone.progress);
      setCameraFollow(true);
    }
  };

  const handleToggleOsrm = async (checked: boolean) => {
    if (!mapData) return;
    setUseOsrm(checked);
    setIsLoading(true);
    try {
      const generated = await generatePlan({
        city_id: mapData.plan.city_id,
        profile_id: mapData.plan.profile_id,
        profile: mapData.plan.profile_used,
        demo_mode: mapData.plan.demo_mode,
        use_osrm: checked,
      });
      await loadMapForPlanId(generated.plan_id);
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Failed to switch routing mode."
      );
    } finally {
      setIsLoading(false);
    }
  };

  const activeStop =
    currentDay && frame
      ? currentDay.stops[frame.activeStopIndex] ?? currentDay.stops[0]
      : null;
  const activeLeg =
    currentDay && frame
      ? currentDay.legs[frame.activeLegIndex] ?? null
      : null;

  const resolvedCityId = mapData?.plan.city_id || activeCityId || "jaipur";
  const cityLabel = getCityLabel(resolvedCityId, cities);

  return (
    <div className="space-y-5 min-w-0">
      <TripWorkspaceBar plan={mapData?.plan} />
      {/* Header + Day Scrubber Switcher */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <Badge variant="terracotta">
            <MapIcon className="h-3 w-3" aria-hidden="true" />
            Interactive Route Map
          </Badge>
          <h1 className="mt-2 font-display text-2xl sm:text-4xl font-bold text-ink">
            Watch Your {cityLabel} Day Unfold
          </h1>
          <p className="mt-1 text-xs sm:text-sm text-inkMuted">
            Stop-by-stop route playback, leg travel times, and popular food stops along your corridor.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <label className="inline-flex items-center gap-2 rounded-xl border border-borderSubtle bg-surface px-3 py-2 text-xs text-ink cursor-pointer min-h-[40px]">
            <input
              type="checkbox"
              checked={useOsrm}
              onChange={(e) => void handleToggleOsrm(e.target.checked)}
              className="h-4 w-4 accent-terracotta rounded"
            />
            Detailed Road Path
          </label>
          <Link
            href={
              mapData?.plan.plan_id
                ? `/plan?plan_id=${encodeURIComponent(mapData.plan.plan_id)}`
                : "/plan"
            }
            className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-surface px-3.5 py-2 text-xs font-semibold text-ink hover:bg-mutedSurface transition-colors min-h-[40px]"
          >
            <ArrowLeft className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
            <CalendarDays className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
            Back to Itinerary
          </Link>
        </div>
      </div>

      {errorMsg && (
        <div
          role="alert"
          className="rounded-2xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger"
        >
          {errorMsg}
        </div>
      )}

      {isLoading || !mapData || !currentDay || !polyline || !frame ? (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12" aria-busy="true">
          <div className="lg:col-span-8">
            <SkeletonCard className="h-[50vh]" hasMedia={false} />
          </div>
          <div className="lg:col-span-4 space-y-4">
            <SkeletonCard hasMedia={false} />
            <SkeletonCard hasMedia={false} />
          </div>
        </div>
      ) : (
        <>
          {/* Day Tabs */}
          <div
            role="tablist"
            aria-label="Route map days"
            className="flex gap-2 overflow-x-auto pb-1 sm:flex-wrap min-w-0"
          >
            {mapData.plan.days.map((day) => {
              const selected = day.day_number === currentDay.day_number;
              return (
                <button
                  key={day.day_number}
                  role="tab"
                  aria-selected={selected}
                  type="button"
                  onClick={() => {
                    setActiveDayNum(day.day_number);
                    setProgress(0);
                    setIsPlaying(false);
                    setFitTrigger((n) => n + 1);
                  }}
                  className={cn(
                    "shrink-0 rounded-2xl border px-4 py-2 text-left transition-colors min-h-[44px]",
                    selected
                      ? "border-terracotta bg-terracotta text-white shadow-sm"
                      : "border-borderSubtle bg-surface text-ink hover:bg-mutedSurface"
                  )}
                >
                  <div className="text-xs font-bold">Day {day.day_number}</div>
                  <div className={cn("text-[11px]", selected ? "text-white/90" : "text-inkMuted")}>
                    {day.zone_focus} · {day.total_distance_km.toFixed(1)} km
                  </div>
                </button>
              );
            })}
          </div>

          {/* Main Map + Active Stop Grid (Mobile-first stacked, Desktop split) */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-12 min-w-0">
            {/* Map Stage */}
            <div className="lg:col-span-8 space-y-3 min-w-0">
              <div
                ref={stageRef}
                className={cn(
                  "relative w-full border border-borderSubtle bg-surface shadow-card overflow-hidden",
                  isFullscreen
                    ? "fixed inset-0 z-50 h-[100dvh] w-full rounded-none"
                    : "h-[46vh] sm:h-[50vh] min-h-[290px] max-h-[580px] rounded-2xl"
                )}
              >
                <RouteMapCanvas
                  ref={canvasRef}
                  day={currentDay}
                  polyline={polyline}
                  corridorFood={corridorFood}
                  progress={progress}
                  cameraFollow={cameraFollow}
                  fitTrigger={fitTrigger}
                  onStopClick={(idx) => jumpToStop(idx)}
                  onFoodClick={(f) => setSelectedPlace(f.place)}
                  onUserPan={() => setCameraFollow(false)}
                />

                <div className="absolute top-2.5 left-2.5 z-10 flex flex-wrap items-center gap-1.5 max-w-[78%]">
                  <Badge variant="indigo" className="bg-surface shadow-sm max-w-[140px] sm:max-w-xs truncate">
                    {currentDay.title}
                  </Badge>
                  <button
                    type="button"
                    onClick={() => {
                      setCameraFollow(false);
                      setFitTrigger((n) => n + 1);
                    }}
                    className="inline-flex items-center gap-1 rounded-full border border-borderSubtle bg-surface px-2.5 py-1 text-[11px] font-semibold text-ink shadow-sm hover:bg-mutedSurface"
                  >
                    <LocateFixed className="h-3 w-3 text-terracotta" aria-hidden="true" />
                    Fit Day
                  </button>
                  <button
                    type="button"
                    onClick={() => void toggleFullscreen()}
                    aria-label={isFullscreen ? "Exit fullscreen map" : "Fullscreen map"}
                    className="inline-flex items-center gap-1 rounded-full border border-borderSubtle bg-surface px-2.5 py-1 text-[11px] font-semibold text-ink shadow-sm hover:bg-mutedSurface"
                  >
                    {isFullscreen ? (
                      <>
                        <Minimize2 className="h-3 w-3 text-terracotta" aria-hidden="true" />
                        Exit
                      </>
                    ) : (
                      <>
                        <Maximize2 className="h-3 w-3 text-terracotta" aria-hidden="true" />
                        Fullscreen
                      </>
                    )}
                  </button>
                </div>

                {isOffline && (
                  <div
                    role="status"
                    className="absolute bottom-3 left-3 right-3 z-10 flex items-center gap-2 rounded-xl border border-gold/50 bg-surface px-3 py-2 text-xs text-ink shadow-md"
                  >
                    <WifiOff className="h-4 w-4 text-estimate shrink-0" aria-hidden="true" />
                    <span>
                      <strong>Offline ·</strong> Map tiles need internet. Your route path and stop sequence below remain available.
                    </span>
                  </div>
                )}
              </div>

              {/* Playback Controls + Day Scrubber */}
              <Card>
                <CardContent className="p-3.5 sm:p-4 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5">
                      <Button
                        type="button"
                        size="sm"
                        aria-label={isPlaying ? "Pause route playback" : "Play route playback"}
                        onClick={() => {
                          if (progress >= 0.999) setProgress(0);
                          setCameraFollow(true);
                          setIsPlaying((p) => !p);
                        }}
                        className="min-h-[40px]"
                      >
                        {isPlaying ? (
                          <>
                            <Pause className="h-4 w-4" aria-hidden="true" />
                            Pause
                          </>
                        ) : (
                          <>
                            <Play className="h-4 w-4" aria-hidden="true" />
                            Play Day
                          </>
                        )}
                      </Button>

                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        aria-label="Previous stop"
                        onClick={() => jumpToStop(frame.activeStopIndex - 1)}
                        disabled={frame.activeStopIndex <= 0}
                        className="min-h-[40px] px-2.5"
                      >
                        <ChevronLeft className="h-4 w-4" aria-hidden="true" />
                      </Button>

                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        aria-label="Next stop"
                        onClick={() => jumpToStop(frame.activeStopIndex + 1)}
                        disabled={frame.activeStopIndex >= currentDay.stops.length - 1}
                        className="min-h-[40px] px-2.5"
                      >
                        <ChevronRight className="h-4 w-4" aria-hidden="true" />
                      </Button>
                    </div>

                    <div className="flex items-center gap-1.5">
                      <span className="text-xs text-inkMuted mr-1">Speed:</span>
                      {SPEED_OPTIONS.map((opt) => (
                        <button
                          key={opt}
                          type="button"
                          onClick={() => setSpeed(opt)}
                          className={cn(
                            "rounded-lg px-2.5 py-1 text-xs font-semibold border transition-colors min-h-[34px]",
                            speed === opt
                              ? "border-terracotta bg-terracotta/10 text-terracotta"
                              : "border-borderSubtle bg-canvas text-inkMuted hover:text-ink"
                          )}
                        >
                          {opt}×
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* Interactive Day Scrubber */}
                  <div className="space-y-1.5 min-w-0">
                    <div className="flex flex-wrap items-center justify-between gap-1.5 text-xs text-inkMuted">
                      <label htmlFor="day-route-scrubber" className="font-medium text-ink">
                        Day Scrubber ({Math.round(progress * 100)}%)
                      </label>
                      {activeLeg && (
                        <span className="inline-flex items-center gap-1 font-medium text-ink">
                          <Navigation className="h-3 w-3 text-terracotta" aria-hidden="true" />
                          Leg {frame.activeLegIndex + 1}: {activeLeg.travel_min} min ·{" "}
                          {activeLeg.distance_km.toFixed(1)} km (
                          {activeLeg.travel_is_estimate ? "est." : "road"})
                        </span>
                      )}
                    </div>

                    <input
                      id="day-route-scrubber"
                      type="range"
                      min={0}
                      max={1000}
                      value={Math.round(progress * 1000)}
                      onChange={(e) => {
                        setIsPlaying(false);
                        setProgress(Number(e.target.value) / 1000);
                      }}
                      className="w-full accent-terracotta cursor-pointer h-2"
                    />

                    {/* Clickable Stop Jump Pills */}
                    <div className="flex gap-1.5 overflow-x-auto pb-1">
                      {currentDay.stops.map((s, idx) => (
                        <button
                          key={`${s.place.place_id}-${idx}`}
                          type="button"
                          onClick={() => jumpToStop(idx)}
                          className={cn(
                            "shrink-0 rounded-full border px-2.5 py-1 text-[11px] font-medium transition-colors",
                            idx === frame.activeStopIndex
                              ? "border-terracotta bg-terracotta text-white"
                              : "border-borderSubtle bg-canvas text-inkMuted hover:text-ink"
                          )}
                        >
                          {idx === 0
                            ? "Start"
                            : idx === currentDay.stops.length - 1
                              ? "End"
                              : `${idx}. ${s.place.name.slice(0, 18)}`}
                        </button>
                      ))}
                    </div>
                  </div>
                </CardContent>
              </Card>

              {/* Stop Sequence Card (always helpful, especially when offline tiles cannot load) */}
              <Card>
                <CardContent className="p-4 space-y-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="font-display text-sm font-bold text-ink">
                      Day {currentDay.day_number} Route Sequence {isOffline ? "(Offline Ready)" : ""}
                    </h3>
                    <span className="text-[11px] text-inkMuted">
                      {currentDay.total_distance_km.toFixed(1)} km · {currentDay.total_travel_min} min transit
                    </span>
                  </div>
                  <ol className="grid grid-cols-1 gap-2 sm:grid-cols-2 text-xs">
                    {currentDay.stops.map((stop, idx) => (
                      <li key={`seq-${stop.place.place_id}-${idx}`}>
                        <button
                          type="button"
                          onClick={() => jumpToStop(idx)}
                          className={cn(
                            "w-full text-left rounded-xl border px-3 py-2 transition-colors flex items-center justify-between gap-2",
                            idx === frame.activeStopIndex
                              ? "border-terracotta bg-terracotta/10 text-ink font-semibold"
                              : "border-borderSubtle bg-canvas text-inkMuted hover:text-ink"
                          )}
                        >
                          <span className="truncate">
                            {idx + 1}. {stop.place.name}
                          </span>
                          <span className="font-mono text-[11px] shrink-0">
                            {stop.arrival_time}
                          </span>
                        </button>
                      </li>
                    ))}
                  </ol>
                </CardContent>
              </Card>
            </div>

            {/* Right / Mobile Stacked Column: Active Stop Card + Food Stops Along Route */}
            <div className="lg:col-span-4 space-y-4 min-w-0">
              {activeStop && (
                <Card className="border-terracotta/40">
                  <CardContent className="p-4 sm:p-5 space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <Badge variant="terracotta">
                        Stop {frame.activeStopIndex + 1} of {currentDay.stops.length}
                      </Badge>
                      <span className="inline-flex items-center gap-1 text-xs font-mono text-inkMuted">
                        <Clock className="h-3 w-3 text-terracotta" aria-hidden="true" />
                        {activeStop.arrival_time}
                        {activeStop.duration_min > 0 ? `–${activeStop.departure_time}` : ""}
                      </span>
                    </div>

                    <div>
                      <h2 className="font-display text-xl font-bold text-ink">
                        {activeStop.place.name}
                      </h2>
                      <p className="text-xs text-inkMuted mt-0.5">
                        {activeStop.place.area} ·{" "}
                        <span className="capitalize">
                          {activeStop.role.replaceAll("_", " ")}
                        </span>
                        {activeStop.estimated_cost_inr > 0 && (
                          <> · EST {formatInr(activeStop.estimated_cost_inr)}</>
                        )}
                      </p>
                    </div>

                    {activeStop.why_this && (
                      <p className="text-sm text-inkMuted">
                        <strong className="text-ink font-medium">Why this: </strong>
                        {activeStop.why_this}
                      </p>
                    )}

                    {activeLeg && (
                      <div className="rounded-xl bg-mutedSurface/60 p-3 text-xs text-inkMuted">
                        <span className="font-semibold text-ink">Next leg: </span>
                        {activeLeg.from_name} → {activeLeg.to_name} ({activeLeg.travel_min} min ·{" "}
                        {activeLeg.distance_km.toFixed(1)} km)
                      </div>
                    )}

                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => setSelectedPlace(activeStop.place)}
                      className="w-full"
                    >
                      Inspect Full Stop Details →
                    </Button>
                  </CardContent>
                </Card>
              )}

              {/* Popular Food Stops Appearing Along Route */}
              <Card>
                <CardContent className="p-4 sm:p-5 space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="font-display text-base font-bold text-ink flex items-center gap-1.5">
                      <Utensils className="h-4 w-4 text-marigold" aria-hidden="true" />
                      Food Along This Route
                    </h3>
                    <Badge variant="gold">{corridorFood.length} spots</Badge>
                  </div>

                  {corridorFood.length === 0 ? (
                    <p className="text-xs text-inkMuted">
                      No additional food spots matched within 850m of this route corridor.
                    </p>
                  ) : (
                    <div className="space-y-2.5">
                      {corridorFood.map((cf) => {
                        const revealed = progress + 0.015 >= cf.route_progress;
                        return (
                          <button
                            key={cf.place.place_id}
                            type="button"
                            onClick={() => setSelectedPlace(cf.place)}
                            className={cn(
                              "w-full text-left rounded-xl border p-3 transition-all",
                              revealed
                                ? "border-marigold bg-marigold/10 shadow-sm"
                                : "border-borderSubtle bg-canvas opacity-75 hover:opacity-100"
                            )}
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-semibold text-xs text-ink">
                                {cf.place.name}
                              </span>
                              {revealed ? (
                                <Badge variant="gold" className="text-[10px]">
                                  <Sparkles className="h-2.5 w-2.5" aria-hidden="true" />
                                  Along Route
                                </Badge>
                              ) : (
                                <span className="text-[10px] text-inkMuted">
                                  {Math.round(cf.route_progress * 100)}% mark
                                </span>
                              )}
                            </div>
                            <p className="mt-1 text-[11px] text-inkMuted">
                              {cf.corridor_distance_km.toFixed(2)} km off Leg {cf.near_leg_index + 1} ·{" "}
                              {cf.place.subcategory.replaceAll("_", " ")}
                            </p>
                          </button>
                        );
                      })}
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>
          </div>
        </>
      )}

      <PlaceDetailDialog
        place={selectedPlace}
        activeDayNumber={activeDayNum}
        canAddToItinerary={Boolean(mapData?.plan.plan_id && !mapData?.plan.is_read_only)}
        previousLeg={
          selectedPlace && activeStop && selectedPlace.place_id === activeStop.place.place_id && activeLeg
            ? {
                fromName: activeLeg.from_name,
                distanceKm: activeLeg.distance_km,
                travelMin: activeLeg.travel_min,
              }
            : null
        }
        nearbyPlaces={
          selectedPlace
            ? [
                ...corridorFood.map((cf) => cf.place),
                ...(currentDay?.alternatives ?? []),
              ]
                .filter((p) => p.place_id !== selectedPlace.place_id)
                .slice(0, 6)
            : []
        }
        onAddToItinerary={
          mapData?.plan.plan_id && !mapData.plan.is_read_only
            ? async (p) => {
                const updated = await editPlan(mapData.plan.plan_id!, {
                  action: "add_stop",
                  day_number: activeDayNum,
                  place_id: p.place_id,
                });
                setMapData((prev) => (prev ? { ...prev, plan: updated } : prev));
              }
            : undefined
        }
        onSelectNearbyPlace={(p) => setSelectedPlace(p)}
        onClose={() => setSelectedPlace(null)}
      />
    </div>
  );
}
