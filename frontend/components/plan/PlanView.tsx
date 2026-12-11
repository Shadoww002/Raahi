"use client";

import * as React from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowDown,
  ArrowLeftRight,
  ArrowUp,
  BedDouble,
  CalendarDays,
  Check,
  ChevronDown,
  ChevronUp,
  Clock,
  Compass,
  GripVertical,
  Landmark,
  Lock,
  Map as MapIcon,
  Navigation,
  Plus,
  RefreshCw,
  Search,
  Share2,
  ShieldCheck,
  SlidersHorizontal,
  Trash2,
  Undo2,
  Unlock,
  Utensils,
} from "lucide-react";

import { ChatEditorPanel } from "@/components/plan/ChatEditorPanel";
import { DayReplanPanel } from "@/components/plan/DayReplanPanel";
import { InTripAssistant } from "@/components/plan/InTripAssistant";
import { SavedPlacesPanel } from "@/components/trip/SavedPlacesPanel";
import { TripDashboardHeader } from "@/components/trip/TripDashboardHeader";
import { TripWorkspaceBar } from "@/components/trip/TripWorkspaceBar";
import { PlaceCard } from "@/components/places/PlaceCard";
import { PlaceDetailDialog } from "@/components/places/PlaceDetailDialog";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Card";
import { FadeInUp } from "@/components/ui/MotionPrimitives";
import { SkeletonGrid } from "@/components/ui/SkeletonCard";
import {
  editPlan,
  fetchBudgetSummary,
  fetchLatestPlanForProfile,
  fetchPlanById,
  fetchSharedPlan,
  generatePlan,
  getProfile,
  postRecommendations,
  sharePlan,
  swapPlanStop,
  undoPlan,
  updateProfile,
} from "@/lib/api";
import {
  getCityLabel,
  isPlanStaleForProfile,
  PLAN_STORAGE_KEY,
  useActiveCityId,
  useCityCatalog,
} from "@/lib/city";
import { QUICK_PERSONAS } from "@/lib/personas";
import { getOfflineTripBundle } from "@/lib/tripContext";
import type {
  BudgetCategory,
  BudgetSummaryResponse,
  Place,
  PlanDay,
  SavedTripProfile,
  ScheduledStop,
  StopRole,
  TripPlan,
} from "@/lib/types";
import { cn, formatInr } from "@/lib/utils";

const ROLE_META: Record<
  StopRole,
  { label: string; icon: React.ComponentType<{ className?: string }>; badge: "indigo" | "terracotta" | "gold" | "default" }
> = {
  stay_start: { label: "Start from Stay", icon: BedDouble, badge: "indigo" },
  attraction: { label: "Sightseeing", icon: Landmark, badge: "terracotta" },
  lunch: { label: "Lunch Slot", icon: Utensils, badge: "gold" },
  dinner: { label: "Dinner Slot", icon: Utensils, badge: "gold" },
  stay_end: { label: "Return to Stay", icon: BedDouble, badge: "default" },
};

const STORAGE_KEY = "raahi_active_profile_id";

function getDayCharacterLabel(day: PlanDay): string {
  const counts: Record<string, number> = {};
  for (const stop of day.stops) {
    if (stop.role !== "attraction") continue;
    const sub = stop.place.subcategory;
    if (sub === "fort_palace" || sub === "monument" || sub === "heritage_site") {
      counts["Forts & Heritage"] = (counts["Forts & Heritage"] ?? 0) + 1;
    } else if (sub === "bazaar_shopping") {
      counts["Markets & Craft"] = (counts["Markets & Craft"] ?? 0) + 1;
    } else if (sub === "temple_spiritual") {
      counts["Temples & Calm"] = (counts["Temples & Calm"] ?? 0) + 1;
    } else if (sub === "park_garden" || sub === "viewpoint") {
      counts["Gardens & Views"] = (counts["Gardens & Views"] ?? 0) + 1;
    } else if (sub === "museum" || sub === "art_gallery") {
      counts["Arts & Museums"] = (counts["Arts & Museums"] ?? 0) + 1;
    }
  }
  const ranked = Object.entries(counts).sort((a, b) => b[1] - a[1]);
  return ranked[0]?.[0] ?? "Day Highlights";
}

function stopExpenseCategory(role: StopRole): BudgetCategory {
  if (role === "stay_start" || role === "stay_end") return "stay";
  if (role === "lunch" || role === "dinner") return "food";
  return "entry";
}

function getPeriodBucket(arrivalTime: string): "Morning" | "Afternoon" | "Evening" {
  const hour = Number.parseInt(arrivalTime.split(":")[0] || "9", 10);
  if (Number.isNaN(hour) || hour < 12) return "Morning";
  if (hour < 17) return "Afternoon";
  return "Evening";
}

interface PlaceDetailContext {
  place: Place;
  previousLeg?: { fromName: string; distanceKm: number; travelMin: number } | null;
  dayNumber?: number;
  replaceTargetId?: string;
  replaceTargetName?: string;
}

export function PlanView({
  initialProfileId,
  initialPlanId,
  initialShareToken,
}: {
  initialProfileId?: string;
  initialPlanId?: string;
  initialShareToken?: string;
}) {
  const cities = useCityCatalog();
  const [activeCityId, setActiveCityId] = useActiveCityId();
  const appliedInitialProfileCityRef = React.useRef<string | null>(null);

  const [savedProfile, setSavedProfile] = React.useState<SavedTripProfile | null>(null);
  const [personaId, setPersonaId] = React.useState<string>("saved");
  const [plan, setPlan] = React.useState<TripPlan | null>(null);
  const [activeDay, setActiveDay] = React.useState<number>(1);
  const [copiedShare, setCopiedShare] = React.useState<boolean>(false);
  const [offlineBanner, setOfflineBanner] = React.useState<boolean>(false);

  const [demoMode, setDemoMode] = React.useState(false);
  const [useOsrm, setUseOsrm] = React.useState(false);
  const [isLoading, setIsLoading] = React.useState(true);
  const [isSwappingId, setIsSwappingId] = React.useState<string | null>(null);
  const [isEditingId, setIsEditingId] = React.useState<string | null>(null);
  const [addStopId, setAddStopId] = React.useState<string>("");
  const [swapTargetByStop, setSwapTargetByStop] = React.useState<Record<string, string>>({});
  const [errorMsg, setErrorMsg] = React.useState<string | null>(null);
  const [detailState, setDetailState] = React.useState<PlaceDetailContext | null>(null);
  const [budgetSummary, setBudgetSummary] = React.useState<BudgetSummaryResponse | null>(null);
  const [showAllDays, setShowAllDays] = React.useState<boolean>(false);
  const [showStyleOptions, setShowStyleOptions] = React.useState<boolean>(false);
  const [collapsedDays, setCollapsedDays] = React.useState<Record<number, boolean>>({});
  const [cityAttractions, setCityAttractions] = React.useState<Place[]>([]);
  const [catalogQuery, setCatalogQuery] = React.useState<string>("");
  const [draggedStop, setDraggedStop] = React.useState<{ dayNumber: number; placeId: string } | null>(null);

  React.useEffect(() => {
    let active = true;
    if (!plan?.city_id) {
      setCityAttractions([]);
      return;
    }
    postRecommendations({
      city_id: plan.city_id,
      profile_id: plan.profile_id ?? undefined,
      profile: plan.profile_id ? undefined : plan.profile_used,
      category: "attraction",
      limit: 35,
    })
      .then((res) => {
        if (active && Array.isArray(res?.results)) {
          setCityAttractions(res.results.map((item) => item.place));
        }
      })
      .catch(() => {
        if (active) setCityAttractions([]);
      });
    return () => {
      active = false;
    };
  }, [plan?.city_id, plan?.profile_id]);

  React.useEffect(() => {
    const onPlanSync = (ev: Event) => {
      const next = (ev as CustomEvent<TripPlan>).detail;
      if (next?.plan_id && next.plan_id === plan?.plan_id && next !== plan) {
        setPlan(next);
      }
    };
    window.addEventListener("raahi-plan-updated", onPlanSync);
    return () => window.removeEventListener("raahi-plan-updated", onPlanSync);
  }, [plan]);

  React.useEffect(() => {
    let active = true;
    if (!plan?.plan_id) {
      setBudgetSummary(null);
      return;
    }
    fetchBudgetSummary(plan.plan_id)
      .then((res) => {
        if (active && res && typeof res.total_planned_inr === "number") {
          setBudgetSummary(res);
        }
      })
      .catch(() => {
        if (active) setBudgetSummary(null);
      });
    return () => {
      active = false;
    };
  }, [plan?.plan_id, plan?.total_estimated_cost_inr]);

  const resolvedCityId =
    (initialPlanId || initialShareToken) && plan
      ? plan.city_id
      : activeCityId || savedProfile?.city_id || plan?.city_id || "jaipur";
  const cityLabel = getCityLabel(resolvedCityId, cities);

  const runPlanGeneration = React.useCallback(
    async (
      cityId: string,
      selectedPersona: string,
      loadedProfile: SavedTripProfile | null,
      demo: boolean,
      osrm: boolean
    ) => {
      setIsLoading(true);
      setErrorMsg(null);
      try {
        const useSaved = selectedPersona === "saved" && loadedProfile !== null;
        const preset = QUICK_PERSONAS.find((p) => p.id === selectedPersona);
        const matchesSavedCity = useSaved && loadedProfile.city_id === cityId;
        const generated = await generatePlan({
          city_id: cityId,
          profile_id: matchesSavedCity ? loadedProfile.profile_id : null,
          profile: matchesSavedCity
            ? null
            : useSaved
              ? { ...loadedProfile, city_id: cityId }
              : { ...(preset?.profile ?? QUICK_PERSONAS[0].profile), city_id: cityId },
          demo_mode: demo,
          use_osrm: osrm,
        });
        setPlan(generated);
        if (typeof window !== "undefined" && generated.plan_id) {
          window.localStorage.setItem(PLAN_STORAGE_KEY, generated.plan_id);
          window.dispatchEvent(new Event("raahi-trip-changed"));
        }
        setOfflineBanner(false);
        setActiveDay(1);
      } catch (err) {
        const storedPlanId =
          typeof window !== "undefined" ? window.localStorage.getItem(PLAN_STORAGE_KEY) : null;
        const offline = storedPlanId ? getOfflineTripBundle(storedPlanId) : null;
        if (offline?.plan) {
          setPlan(offline.plan);
          setOfflineBanner(true);
          setErrorMsg(null);
        } else {
          setErrorMsg(
            err instanceof Error ? err.message : "Could not generate itinerary."
          );
        }
      } finally {
        setIsLoading(false);
      }
    },
    []
  );

  React.useEffect(() => {
    let active = true;
    const bootstrap = async () => {
      if (initialShareToken) {
        try {
          const shared = await fetchSharedPlan(initialShareToken);
          if (!active) return;
          setPlan(shared);
          setIsLoading(false);
          return;
        } catch (err) {
          if (active) {
            setErrorMsg(err instanceof Error ? err.message : "Shared link is invalid or expired.");
            setIsLoading(false);
          }
          return;
        }
      }

      if (initialPlanId) {
        try {
          const loaded = await fetchPlanById(initialPlanId);
          if (!active) return;
          setPlan(loaded);
          if (typeof window !== "undefined" && loaded.plan_id) {
            window.localStorage.setItem(PLAN_STORAGE_KEY, loaded.plan_id);
            window.dispatchEvent(new Event("raahi-trip-changed"));
          }
          if (loaded.profile_id) {
            getProfile(loaded.profile_id)
              .then((p) => {
                if (active) {
                  setSavedProfile(p);
                  setPersonaId("saved");
                }
              })
              .catch(() => { });
          }
          setIsLoading(false);
          return;
        } catch {
          // Fall through to profile/default lookup if shared plan_id does not exist
        }
      }

      const targetId =
        initialProfileId ||
        (typeof window !== "undefined" ? window.localStorage.getItem(STORAGE_KEY) : null);

      if (targetId) {
        getProfile(targetId)
          .then(async (prof) => {
            if (!active) return;
            setSavedProfile(prof);
            setPersonaId("saved");
            const shouldAdoptProfileCity =
              Boolean(initialProfileId) &&
              appliedInitialProfileCityRef.current !== prof.profile_id;
            if (shouldAdoptProfileCity) {
              appliedInitialProfileCityRef.current = prof.profile_id;
              if (prof.city_id && prof.city_id !== activeCityId) {
                setActiveCityId(prof.city_id);
                return;
              }
            }
            const effectiveCity = activeCityId || prof.city_id || "jaipur";
            if (effectiveCity === prof.city_id) {
              try {
                const existing = await fetchLatestPlanForProfile(prof.profile_id);
                if (active && !isPlanStaleForProfile(existing, prof)) {
                  setPlan(existing);
                  setIsLoading(false);
                  return;
                }
              } catch {
                // No saved plan yet -> generate one cleanly
              }
            }
            if (active) {
              await runPlanGeneration(effectiveCity, "saved", prof, false, false);
            }
          })
          .catch(() => {
            if (!active) return;
            setPersonaId("family_senior");
            void runPlanGeneration(activeCityId || "jaipur", "family_senior", null, false, false);
          });
      } else {
        setPersonaId("family_senior");
        void runPlanGeneration(activeCityId || "jaipur", "family_senior", null, false, false);
      }
    };

    void bootstrap();
    return () => {
      active = false;
    };
  }, [initialProfileId, initialPlanId, initialShareToken, activeCityId, setActiveCityId, runPlanGeneration]);

  const handleSwitchCity = async (nextCityId: string) => {
    setActiveCityId(nextCityId);
    if (savedProfile) {
      try {
        const { profile_id: _id, created_at: _c, updated_at: _u, ...rest } = savedProfile;
        const updated = await updateProfile(savedProfile.profile_id, {
          ...rest,
          city_id: nextCityId,
        });
        setSavedProfile(updated);
      } catch {
        // Non-blocking: local city view still regenerates for nextCityId cleanly
      }
    }
  };

  const handleShareLink = async () => {
    if (!plan?.plan_id || typeof window === "undefined") return;
    try {
      const shareRes = await sharePlan(plan.plan_id);
      const shareUrl = `${window.location.origin}/plan?share=${encodeURIComponent(shareRes.share_token)}`;
      await navigator.clipboard?.writeText(shareUrl);
      setCopiedShare(true);
      setTimeout(() => setCopiedShare(false), 2500);
    } catch {
      const fallbackUrl = `${window.location.origin}/plan?plan_id=${encodeURIComponent(plan.plan_id)}`;
      await navigator.clipboard?.writeText(fallbackUrl).catch(() => { });
      setCopiedShare(true);
      setTimeout(() => setCopiedShare(false), 2500);
    }
  };

  const handlePersonaSelect = (nextId: string) => {
    setPersonaId(nextId);
    void runPlanGeneration(resolvedCityId, nextId, savedProfile, demoMode, useOsrm);
  };

  const handleSwap = async (dayNumber: number, stop: ScheduledStop) => {
    if (!plan || !plan.plan_id) return;
    const dayObj = plan.days.find((d) => d.day_number === dayNumber);
    const chosenAlt =
      swapTargetByStop[stop.place.place_id] || dayObj?.alternatives[0]?.place_id;
    if (!chosenAlt) return;

    setIsSwappingId(stop.place.place_id);
    setErrorMsg(null);
    try {
      const updated = await swapPlanStop(
        plan.plan_id,
        dayNumber,
        stop.place.place_id,
        chosenAlt
      );
      setPlan(updated);
    } catch (err) {
      setErrorMsg(
        err instanceof Error
          ? err.message
          : "That replacement does not fit within opening hours, energy, or budget."
      );
    } finally {
      setIsSwappingId(null);
    }
  };

  const handleStopEdit = async (
    dayNumber: number,
    action: "lock_stop" | "unlock_stop" | "remove_stop" | "add_stop",
    placeId: string
  ) => {
    if (!plan?.plan_id || plan.is_read_only || !placeId) return;
    setIsEditingId(`${action}-${placeId}`);
    setErrorMsg(null);
    try {
      const next = await editPlan(plan.plan_id, {
        action,
        day_number: dayNumber,
        place_id: placeId,
      });
      setPlan(next);
      if (action === "add_stop") setAddStopId("");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not update stop.");
    } finally {
      setIsEditingId(null);
    }
  };

  const handleReorderAttraction = async (dayObj: PlanDay, placeId: string, dir: -1 | 1) => {
    if (!plan?.plan_id || plan.is_read_only) return;
    const attrIds = dayObj.stops.filter((s) => s.role === "attraction").map((s) => s.place.place_id);
    const idx = attrIds.indexOf(placeId);
    const swapIdx = idx + dir;
    if (idx < 0 || swapIdx < 0 || swapIdx >= attrIds.length) return;
    const nextOrder = [...attrIds];
    [nextOrder[idx], nextOrder[swapIdx]] = [nextOrder[swapIdx], nextOrder[idx]];

    setIsEditingId(`reorder-${placeId}`);
    setErrorMsg(null);
    try {
      const next = await editPlan(plan.plan_id, {
        action: "reorder_stops",
        day_number: dayObj.day_number,
        ordered_place_ids: nextOrder,
      });
      setPlan(next);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Reordering this stop conflicts with timings.");
    } finally {
      setIsEditingId(null);
    }
  };

  const handleMoveToDay = async (
    sourceDayNumber: number,
    placeId: string,
    targetDayNumber: number
  ) => {
    if (!plan?.plan_id || plan.is_read_only || sourceDayNumber === targetDayNumber) return;
    setIsEditingId(`move-${placeId}`);
    setErrorMsg(null);
    try {
      const next = await editPlan(plan.plan_id, {
        action: "move_stop",
        day_number: sourceDayNumber,
        target_day_number: targetDayNumber,
        place_id: placeId,
      });
      setPlan(next);
      setActiveDay(targetDayNumber);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not move stop to that day.");
    } finally {
      setIsEditingId(null);
    }
  };

  const handleUpdateDuration = async (
    dayNumber: number,
    placeId: string,
    durationMin: number
  ) => {
    if (!plan?.plan_id || plan.is_read_only) return;
    setIsEditingId(`duration-${placeId}`);
    setErrorMsg(null);
    try {
      const next = await editPlan(plan.plan_id, {
        action: "update_duration",
        day_number: dayNumber,
        place_id: placeId,
        duration_min: durationMin,
      });
      setPlan(next);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not adjust visit duration.");
    } finally {
      setIsEditingId(null);
    }
  };

  const handleDropReorder = async (dayObj: PlanDay, targetPlaceId: string) => {
    if (!draggedStop || draggedStop.dayNumber !== dayObj.day_number || draggedStop.placeId === targetPlaceId) {
      setDraggedStop(null);
      return;
    }
    if (!plan?.plan_id || plan.is_read_only) {
      setDraggedStop(null);
      return;
    }
    const attrIds = dayObj.stops.filter((s) => s.role === "attraction").map((s) => s.place.place_id);
    const fromIdx = attrIds.indexOf(draggedStop.placeId);
    const toIdx = attrIds.indexOf(targetPlaceId);
    setDraggedStop(null);
    if (fromIdx < 0 || toIdx < 0) return;
    const nextOrder = [...attrIds];
    const [moved] = nextOrder.splice(fromIdx, 1);
    nextOrder.splice(toIdx, 0, moved);
    setIsEditingId(`reorder-${draggedStop.placeId}`);
    setErrorMsg(null);
    try {
      const next = await editPlan(plan.plan_id, {
        action: "reorder_stops",
        day_number: dayObj.day_number,
        ordered_place_ids: nextOrder,
      });
      setPlan(next);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Reordering this stop conflicts with timings.");
    } finally {
      setIsEditingId(null);
    }
  };

  const openPlaceDetail = (
    place: Place,
    ctx?: Omit<PlaceDetailContext, "place">
  ) => {
    setDetailState({
      place,
      previousLeg: ctx?.previousLeg ?? null,
      dayNumber: ctx?.dayNumber,
      replaceTargetId: ctx?.replaceTargetId,
      replaceTargetName: ctx?.replaceTargetName,
    });
  };

  const currentDay = plan?.days.find((d) => d.day_number === activeDay) ?? plan?.days[0];
  const nearbyCandidates = React.useMemo(() => {
    if (!detailState?.place || !currentDay) return [];
    const seen = new Set<string>([detailState.place.place_id]);
    const list: Place[] = [];
    for (const alt of currentDay.alternatives) {
      if (!seen.has(alt.place_id)) {
        seen.add(alt.place_id);
        list.push(alt);
      }
    }
    for (const p of cityAttractions) {
      if (!seen.has(p.place_id)) {
        seen.add(p.place_id);
        list.push(p);
      }
    }
    for (const s of currentDay.stops) {
      if (s.role !== "stay_start" && s.role !== "stay_end" && !seen.has(s.place.place_id)) {
        seen.add(s.place.place_id);
        list.push(s.place);
      }
    }
    return list.slice(0, 6);
  }, [detailState?.place, currentDay, cityAttractions]);

  const renderDayTimelineContent = (dayObj: PlanDay) => {
    let lastPeriod: string | null = null;
    const canMutateDay = Boolean(plan?.plan_id && !plan?.is_read_only);
    const activeAttractions = dayObj.stops.filter((s) => s.role === "attraction");
    const dayCollapsedSingle = !showAllDays && Boolean(collapsedDays[dayObj.day_number]);
    const scheduledIdsOnDay = new Set(dayObj.stops.map((s) => s.place.place_id));
    const dayAltIds = new Set(dayObj.alternatives.map((a) => a.place_id));
    const extraCitySights = cityAttractions.filter(
      (p) => !scheduledIdsOnDay.has(p.place_id) && !dayAltIds.has(p.place_id)
    );
    const queryNorm = catalogQuery.trim().toLowerCase();
    const filteredAddAlts = queryNorm
      ? dayObj.alternatives.filter(
        (p) =>
          p.name.toLowerCase().includes(queryNorm) ||
          p.area.toLowerCase().includes(queryNorm)
      )
      : dayObj.alternatives;
    const filteredAddCatalog = queryNorm
      ? extraCitySights.filter(
        (p) =>
          p.name.toLowerCase().includes(queryNorm) ||
          p.area.toLowerCase().includes(queryNorm)
      )
      : extraCitySights;
    const firstAddCandidate = filteredAddAlts[0]?.place_id || filteredAddCatalog[0]?.place_id || "";
    const effectiveAddId =
      [...filteredAddAlts, ...filteredAddCatalog].some((p) => p.place_id === addStopId)
        ? addStopId
        : firstAddCandidate;

    return (
      <div className="space-y-4">
        {/* Active Day Summary Strip */}
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-borderSubtle bg-surface px-4 sm:px-5 py-3.5 text-xs min-w-0">
          <div className="min-w-0">
            <h2 className="font-display text-lg sm:text-xl font-bold text-ink break-words">{dayObj.title}</h2>
            <p className="text-inkMuted mt-0.5">
              Active time:{" "}
              <strong className="text-ink">
                {Math.floor(dayObj.active_minutes / 60)}h {dayObj.active_minutes % 60}m
              </strong>{" "}
              · Transit:{" "}
              <strong className="text-ink">
                {dayObj.total_distance_km.toFixed(1)} km ({dayObj.total_travel_min} min)
              </strong>
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="default">Stay {formatInr(dayObj.stay_cost_inr)}</Badge>
            <Badge variant="default">Food {formatInr(dayObj.food_cost_inr)}</Badge>
            <Badge variant="default">Entry {formatInr(dayObj.entry_cost_inr)}</Badge>
            <Badge variant="default">Transit {formatInr(dayObj.transport_cost_inr)}</Badge>
            <Badge variant="gold">Day Est. {formatInr(dayObj.estimated_total_inr)}</Badge>
            {!showAllDays && (
              <button
                type="button"
                aria-expanded={!dayCollapsedSingle}
                onClick={() =>
                  setCollapsedDays((prev) => ({
                    ...prev,
                    [dayObj.day_number]: !prev[dayObj.day_number],
                  }))
                }
                className="inline-flex items-center gap-1 rounded-xl border border-borderSubtle bg-canvas px-2.5 py-1 text-[11px] font-semibold text-inkMuted hover:text-ink"
              >
                {dayCollapsedSingle ? (
                  <>
                    Expand Day <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                  </>
                ) : (
                  <>
                    Collapse <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
                  </>
                )}
              </button>
            )}
          </div>
        </div>

        {!dayCollapsedSingle && (
          <>
            {/* Dynamic Re-plan Controls (M7) */}
            {plan?.plan_id && (
              <DayReplanPanel
                planId={plan.plan_id}
                day={dayObj}
                onPlanUpdated={setPlan}
              />
            )}

            {/* Chronological Stops Timeline */}
            <div className="space-y-3">
              {dayObj.stops.map((stop, idx) => {
                const meta = ROLE_META[stop.role];
                const Icon = meta.icon;
                const leg = dayObj.legs[idx];
                const prevStop = idx > 0 ? dayObj.stops[idx - 1] : null;
                const prevLeg = idx > 0 ? dayObj.legs[idx - 1] : null;
                const isSwappable = stop.role === "attraction" && dayObj.alternatives.length > 0;
                const period = getPeriodBucket(stop.arrival_time);
                const showPeriodHeader = period !== lastPeriod;
                lastPeriod = period;
                const isDraggable = canMutateDay && stop.role === "attraction" && activeAttractions.length > 1;

                return (
                  <React.Fragment key={`${dayObj.day_number}-${stop.role}-${stop.place.place_id}-${idx}`}>
                    {showPeriodHeader && (
                      <div className="flex items-center gap-2 pt-1.5">
                        <span className="rounded-full bg-indigoDeep/10 px-3 py-0.5 text-[11px] font-bold uppercase tracking-wider text-indigoDeep dark:bg-gold/15 dark:text-gold">
                          {period}
                        </span>
                        <div className="h-px flex-1 bg-borderSubtle/80" aria-hidden="true" />
                      </div>
                    )}

                    <div
                      draggable={isDraggable}
                      onDragStart={() => {
                        if (isDraggable) {
                          setDraggedStop({ dayNumber: dayObj.day_number, placeId: stop.place.place_id });
                        }
                      }}
                      onDragOver={(e) => {
                        if (isDraggable && draggedStop?.dayNumber === dayObj.day_number) {
                          e.preventDefault();
                        }
                      }}
                      onDrop={() => {
                        if (isDraggable) {
                          void handleDropReorder(dayObj, stop.place.place_id);
                        }
                      }}
                      onDragEnd={() => setDraggedStop(null)}
                      className={cn(
                        "transition-opacity",
                        draggedStop?.placeId === stop.place.place_id &&
                        draggedStop?.dayNumber === dayObj.day_number &&
                        "opacity-60"
                      )}
                    >
                      <Card className="overflow-hidden">
                        <CardContent className="p-4 sm:p-5">
                          <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between min-w-0">
                            <div className="space-y-1.5 flex-1 min-w-0">
                              <div className="flex flex-wrap items-center gap-2">
                                {isDraggable && (
                                  <span
                                    className="inline-flex items-center text-inkMuted cursor-grab"
                                    title="Drag to reorder"
                                    aria-hidden="true"
                                  >
                                    <GripVertical className="h-4 w-4" />
                                  </span>
                                )}
                                <span className="inline-flex items-center gap-1 rounded-lg bg-mutedSurface px-2.5 py-1 text-xs font-mono font-semibold text-ink">
                                  <Clock className="h-3 w-3 text-terracotta" aria-hidden="true" />
                                  {stop.arrival_time}
                                  {stop.duration_min > 0 ? ` – ${stop.departure_time}` : ""}
                                </span>

                                <Badge variant={meta.badge}>
                                  <Icon className="h-3 w-3" aria-hidden="true" />
                                  {meta.label}
                                </Badge>
                                {stop.role === "attraction" && stop.place.is_must_see && (
                                  <Badge variant="terracotta">Must-See</Badge>
                                )}
                                {stop.locked && (
                                  <Badge variant="terracotta">Locked</Badge>
                                )}
                              </div>

                              <h3 className="font-display text-lg font-semibold text-ink">
                                {stop.place.name}
                              </h3>
                              <p className="text-xs text-inkMuted">
                                {stop.place.area} ·{" "}
                                {stop.duration_min > 0 ? `${stop.duration_min} min planned` : "Base anchor"}
                                {stop.estimated_cost_inr > 0 && (
                                  <> · EST {formatInr(stop.estimated_cost_inr)}</>
                                )}
                              </p>
                              {stop.why_this && (
                                <p className="text-sm text-inkMuted pt-1">
                                  <strong className="text-ink font-medium">Why this: </strong>
                                  {stop.why_this}
                                </p>
                              )}
                              {(stop.safety_alert || stop.place.safety_note) && (
                                <p className="flex w-full items-start gap-1.5 rounded-lg bg-estimate/10 border border-estimate/30 px-2.5 py-1 text-xs text-ink mt-1 break-words min-w-0">
                                  <AlertTriangle className="h-3.5 w-3.5 text-estimate shrink-0 mt-0.5" aria-hidden="true" />
                                  <span className="min-w-0 break-words">{stop.safety_alert || stop.place.safety_note}</span>
                                </p>
                              )}
                            </div>

                            <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto shrink-0 min-w-0">
                              {canMutateDay && stop.role === "attraction" && (
                                <div className="flex flex-wrap items-center gap-1">
                                  <button
                                    type="button"
                                    aria-label={stop.locked ? `Unlock ${stop.place.name}` : `Lock ${stop.place.name}`}
                                    disabled={isEditingId !== null}
                                    onClick={() =>
                                      void handleStopEdit(
                                        dayObj.day_number,
                                        stop.locked ? "unlock_stop" : "lock_stop",
                                        stop.place.place_id
                                      )
                                    }
                                    className={cn(
                                      "rounded-lg border px-2 py-1.5 text-xs transition-colors",
                                      stop.locked
                                        ? "border-terracotta bg-terracotta/15 text-terracotta"
                                        : "border-borderSubtle bg-canvas text-inkMuted hover:text-ink"
                                    )}
                                    title={stop.locked ? "Locked in schedule" : "Lock this stop during regeneration"}
                                  >
                                    {stop.locked ? (
                                      <Lock className="h-3.5 w-3.5" aria-hidden="true" />
                                    ) : (
                                      <Unlock className="h-3.5 w-3.5" aria-hidden="true" />
                                    )}
                                  </button>
                                  <button
                                    type="button"
                                    aria-label={`Move ${stop.place.name} earlier`}
                                    disabled={isEditingId !== null}
                                    onClick={() =>
                                      void handleReorderAttraction(dayObj, stop.place.place_id, -1)
                                    }
                                    className="rounded-lg border border-borderSubtle bg-canvas p-1.5 text-inkMuted hover:text-ink"
                                    title="Move earlier"
                                  >
                                    <ArrowUp className="h-3.5 w-3.5" aria-hidden="true" />
                                  </button>
                                  <button
                                    type="button"
                                    aria-label={`Move ${stop.place.name} later`}
                                    disabled={isEditingId !== null}
                                    onClick={() =>
                                      void handleReorderAttraction(dayObj, stop.place.place_id, 1)
                                    }
                                    className="rounded-lg border border-borderSubtle bg-canvas p-1.5 text-inkMuted hover:text-ink"
                                    title="Move later"
                                  >
                                    <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />
                                  </button>
                                  <button
                                    type="button"
                                    aria-label={`Remove ${stop.place.name}`}
                                    disabled={isEditingId !== null || stop.locked}
                                    onClick={() =>
                                      void handleStopEdit(
                                        dayObj.day_number,
                                        "remove_stop",
                                        stop.place.place_id
                                      )
                                    }
                                    className="rounded-lg border border-borderSubtle bg-canvas p-1.5 text-inkMuted hover:text-danger hover:border-danger/50 disabled:opacity-40"
                                    title={stop.locked ? "Unlock before removing" : "Remove from day"}
                                  >
                                    <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                                  </button>

                                  {!stop.locked && (
                                    <select
                                      aria-label={`Duration for ${stop.place.name}`}
                                      disabled={isEditingId !== null}
                                      value={[30, 45, 60, 90, 120, 150, 180].includes(stop.duration_min) ? stop.duration_min : 90}
                                      onChange={(e) =>
                                        void handleUpdateDuration(
                                          dayObj.day_number,
                                          stop.place.place_id,
                                          Number(e.target.value)
                                        )
                                      }
                                      className="max-w-full rounded-xl border border-borderSubtle bg-canvas px-2 py-1.5 text-xs text-ink"
                                      title="Adjust planned visit duration"
                                    >
                                      {[30, 45, 60, 90, 120, 150, 180].map((mins) => (
                                        <option key={mins} value={mins}>
                                          {mins} min
                                        </option>
                                      ))}
                                    </select>
                                  )}

                                  {!stop.locked && plan && plan.days.length > 1 && (
                                    <select
                                      aria-label={`Move ${stop.place.name} to day`}
                                      disabled={isEditingId !== null}
                                      value={dayObj.day_number}
                                      onChange={(e) =>
                                        void handleMoveToDay(
                                          dayObj.day_number,
                                          stop.place.place_id,
                                          Number(e.target.value)
                                        )
                                      }
                                      className="max-w-full rounded-xl border border-borderSubtle bg-canvas px-2 py-1.5 text-xs text-ink"
                                      title="Move stop to another day"
                                    >
                                      {plan.days.map((d) => (
                                        <option key={d.day_number} value={d.day_number}>
                                          Day {d.day_number}
                                        </option>
                                      ))}
                                    </select>
                                  )}
                                </div>
                              )}

                              {isSwappable && (
                                <div className="flex items-center gap-1.5 w-full sm:w-auto min-w-0">
                                  <select
                                    aria-label={`Swap ${stop.place.name}`}
                                    value={
                                      swapTargetByStop[stop.place.place_id] ||
                                      dayObj.alternatives[0].place_id
                                    }
                                    onChange={(e) =>
                                      setSwapTargetByStop((prev) => ({
                                        ...prev,
                                        [stop.place.place_id]: e.target.value,
                                      }))
                                    }
                                    className="min-w-0 flex-1 sm:flex-none sm:max-w-[11rem] max-w-full rounded-xl border border-borderSubtle bg-canvas px-2.5 py-2 text-sm sm:text-xs text-ink"
                                  >
                                    <optgroup label={`Recommended for Day ${dayObj.day_number}`}>
                                      {dayObj.alternatives.map((alt) => (
                                        <option key={alt.place_id} value={alt.place_id}>
                                          {alt.name}
                                        </option>
                                      ))}
                                    </optgroup>
                                    {extraCitySights.length > 0 && (
                                      <optgroup label={`More ${cityLabel} Sights`}>
                                        {extraCitySights.map((alt) => (
                                          <option key={alt.place_id} value={alt.place_id}>
                                            {alt.name} ({alt.area})
                                          </option>
                                        ))}
                                      </optgroup>
                                    )}
                                  </select>
                                  <Button
                                    type="button"
                                    variant="outline"
                                    size="sm"
                                    isLoading={isSwappingId === stop.place.place_id}
                                    onClick={() => void handleSwap(dayObj.day_number, stop)}
                                  >
                                    <ArrowLeftRight className="h-3.5 w-3.5" aria-hidden="true" />
                                    Swap
                                  </Button>
                                </div>
                              )}

                              {plan?.plan_id &&
                                stop.estimated_cost_inr > 0 &&
                                stop.role !== "stay_end" && (
                                  <Link
                                    href={`/budget?plan_id=${encodeURIComponent(plan.plan_id)}&day=${dayObj.day_number}&category=${stopExpenseCategory(stop.role)}&title=${encodeURIComponent(stop.place.name)}&amount=${stop.estimated_cost_inr}`}
                                    className="inline-flex items-center gap-1 rounded-xl border border-borderSubtle bg-canvas px-2.5 py-1.5 text-xs font-semibold text-ink hover:border-terracotta/50 hover:text-terracotta transition-colors"
                                  >
                                    <Plus className="h-3 w-3" aria-hidden="true" />
                                    Log ₹
                                  </Link>
                                )}

                              <Button
                                type="button"
                                variant="ghost"
                                size="sm"
                                onClick={() =>
                                  openPlaceDetail(stop.place, {
                                    previousLeg:
                                      prevStop && prevLeg
                                        ? {
                                          fromName: prevStop.place.name,
                                          distanceKm: prevLeg.distance_km,
                                          travelMin: prevLeg.travel_min,
                                        }
                                        : null,
                                    dayNumber: dayObj.day_number,
                                    replaceTargetId:
                                      stop.role === "attraction" ? stop.place.place_id : undefined,
                                    replaceTargetName:
                                      stop.role === "attraction" ? stop.place.name : undefined,
                                  })
                                }
                              >
                                Details →
                              </Button>
                            </div>
                          </div>
                        </CardContent>
                      </Card>
                    </div>

                    {leg && (
                      <div className="flex items-center gap-2 px-4 py-0.5 text-xs text-inkMuted">
                        <div className="h-5 w-0.5 bg-borderSubtle ml-3" aria-hidden="true" />
                        <Navigation className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
                        <span>
                          {leg.travel_min} min · {leg.distance_km.toFixed(1)} km (
                          {leg.travel_is_estimate ? "est. drive" : "road route"})
                        </span>
                      </div>
                    )}
                  </React.Fragment>
                );
              })}
            </div>

            {/* Add Attraction to Day Control (with city catalog search) */}
            {canMutateDay && (dayObj.alternatives.length > 0 || extraCitySights.length > 0) && (
              <div className="flex flex-col gap-3 rounded-2xl border border-dashed border-terracotta/40 bg-surface px-4 py-3 text-xs sm:flex-row sm:items-center sm:justify-between">
                <span className="font-semibold text-ink">
                  Want to add another sight to Day {dayObj.day_number}?
                </span>
                <div className="flex flex-wrap items-center gap-2">
                  {extraCitySights.length > 0 && (
                    <div className="relative flex items-center">
                      <Search className="h-3.5 w-3.5 text-inkMuted absolute left-2.5 pointer-events-none" aria-hidden="true" />
                      <input
                        type="search"
                        aria-label="Search sights to add"
                        value={catalogQuery}
                        onChange={(e) => setCatalogQuery(e.target.value)}
                        placeholder="Filter city sights..."
                        className="rounded-xl border border-borderSubtle bg-canvas pl-8 pr-2.5 py-1.5 text-xs text-ink w-40 sm:w-44 focus:border-terracotta focus:outline-none"
                      />
                    </div>
                  )}
                  <select
                    aria-label={`Add attraction to Day ${dayObj.day_number}`}
                    value={effectiveAddId}
                    onChange={(e) => setAddStopId(e.target.value)}
                    disabled={!effectiveAddId}
                    className="rounded-xl border border-borderSubtle bg-canvas px-3 py-1.5 text-xs text-ink max-w-[14rem]"
                  >
                    {filteredAddAlts.map((alt) => (
                      <option key={alt.place_id} value={alt.place_id}>
                        {alt.name} ({alt.area})
                      </option>
                    ))}
                    {filteredAddCatalog.length > 0 && (
                      <optgroup label={`More ${cityLabel} Attractions`}>
                        {filteredAddCatalog.map((alt) => (
                          <option key={alt.place_id} value={alt.place_id}>
                            {alt.name} ({alt.area})
                          </option>
                        ))}
                      </optgroup>
                    )}
                  </select>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    disabled={!effectiveAddId}
                    isLoading={isEditingId?.startsWith("add_stop")}
                    onClick={() =>
                      effectiveAddId &&
                      void handleStopEdit(
                        dayObj.day_number,
                        "add_stop",
                        effectiveAddId
                      )
                    }
                  >
                    <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                    Add Stop
                  </Button>
                </div>
              </div>
            )}

            {/* Day Tips Strip */}
            {dayObj.tips.length > 0 && (
              <section className="space-y-3 pt-2">
                <h3 className="font-display text-lg font-bold text-ink">
                  Day {dayObj.day_number} Don&apos;t-Miss Advisories
                </h3>
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  {dayObj.tips.map((tip) => (
                    <PlaceCard
                      key={tip.place_id}
                      place={tip}
                      onSelect={(p) => openPlaceDetail(p, { dayNumber: dayObj.day_number })}
                    />
                  ))}
                </div>
              </section>
            )}
          </>
        )}
      </div>
    );
  };

  return (
    <div className="space-y-6">
      <TripWorkspaceBar plan={plan} />

      {offlineBanner && (
        <div role="status" className="rounded-2xl border border-estimate/40 bg-estimate/10 px-4 py-3 text-xs font-medium text-ink">
          Viewing offline downloaded itinerary bundle — live cloud edits are paused until back online.
        </div>
      )}
      <FadeInUp>
        <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <Badge variant="terracotta">
              <CalendarDays className="h-3 w-3" aria-hidden="true" />
              Your {cityLabel} Itinerary
            </Badge>
            <h1 className="mt-2 font-display text-3xl sm:text-4xl font-bold text-ink">
              Your {cityLabel} Day-by-Day Plan
            </h1>
            <p className="mt-1 text-sm sm:text-base text-inkMuted">
              Thoughtfully paced around opening hours, meals, comfort, and your daily budget.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {plan?.plan_id && (
              <>
                <Link
                  href={`/map?plan_id=${encodeURIComponent(plan.plan_id)}`}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-terracotta px-4 py-2 text-xs font-semibold text-white hover:bg-terracotta-hover transition-colors shadow-sm"
                >
                  <MapIcon className="h-3.5 w-3.5" aria-hidden="true" />
                  Animate Route Map
                </Link>
                <Link
                  href={`/budget?plan_id=${encodeURIComponent(plan.plan_id)}`}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-indigoDeep px-4 py-2 text-xs font-semibold text-white dark:text-canvas hover:opacity-90 transition-opacity shadow-sm"
                >
                  Track Budget
                </Link>
                <button
                  type="button"
                  onClick={() => void handleShareLink()}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-surface px-3.5 py-2 text-xs font-semibold text-ink hover:bg-mutedSurface transition-colors"
                >
                  {copiedShare ? (
                    <>
                      <Check className="h-3.5 w-3.5 text-verified" aria-hidden="true" />
                      Link Copied!
                    </>
                  ) : (
                    <>
                      <Share2 className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
                      Share Plan
                    </>
                  )}
                </button>
              </>
            )}
            <Link
              href={
                savedProfile
                  ? `/transport?profile_id=${encodeURIComponent(savedProfile.profile_id)}`
                  : "/transport"
              }
              className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-surface px-4 py-2 text-xs font-semibold text-ink hover:bg-mutedSurface transition-colors"
            >
              Getting to {cityLabel}
            </Link>
            <Link
              href="/safety"
              className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-surface px-4 py-2 text-xs font-semibold text-ink hover:bg-mutedSurface transition-colors"
            >
              Safety Panel
            </Link>
            <Link
              href="/explore"
              className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-surface px-4 py-2 text-xs font-semibold text-ink hover:bg-mutedSurface transition-colors"
            >
              Browse Ranked Picks
            </Link>
            <label className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-surface px-3 py-2 text-xs font-semibold text-ink">
              <span className="text-inkMuted">City:</span>
              <select
                aria-label="Switch trip city"
                value={resolvedCityId}
                onChange={(e) => void handleSwitchCity(e.target.value)}
                className="bg-transparent font-semibold text-terracotta focus:outline-none cursor-pointer"
              >
                {cities.map((c) => (
                  <option key={c.city_id} value={c.city_id} className="bg-surface text-ink">
                    {c.display_name}
                  </option>
                ))}
              </select>
            </label>
            <Link
              href="/"
              className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-surface px-4 py-2 text-xs font-semibold text-ink hover:bg-mutedSurface transition-colors"
            >
              <Compass className="h-4 w-4 text-terracotta" aria-hidden="true" />
              Edit Profile
            </Link>
          </div>
        </div>
      </FadeInUp>

      {!savedProfile && !isLoading && (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-gold/40 bg-gold/10 px-4 py-3 text-xs sm:text-sm text-ink"
        >
          <span>
            <strong className="font-semibold">Previewing sample itinerary persona.</strong>{" "}
            Create your own trip profile to tailor days, pace, diet, and stay comfort.
          </span>
          <Link
            href="/"
            className="inline-flex items-center gap-1 rounded-xl bg-terracotta px-3 py-1.5 text-xs font-semibold text-white hover:bg-terracotta-hover transition-colors shrink-0"
          >
            Set My Profile →
          </Link>
        </div>
      )}

      {errorMsg && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger"
        >
          <span>{errorMsg}</span>
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={() =>
              void runPlanGeneration(resolvedCityId, personaId, savedProfile, demoMode, useOsrm)
            }
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Retry
          </Button>
        </div>
      )}

      {plan?.quality_notes
        ?.filter((note) => note.toLowerCase().includes("budget stretch"))
        .map((note, idx) => (
          <div
            key={`budget-stretch-${idx}`}
            role="status"
            className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-gold/50 bg-gold/10 px-4 py-3 text-xs sm:text-sm text-ink"
          >
            <span className="flex items-start gap-2">
              <AlertTriangle className="h-4 w-4 text-gold shrink-0 mt-0.5" aria-hidden="true" />
              <span>{note}</span>
            </span>
            <Link
              href="/"
              className="inline-flex items-center gap-1 rounded-xl border border-borderSubtle bg-surface px-3 py-1.5 text-xs font-semibold text-ink hover:bg-mutedSurface transition-colors shrink-0"
            >
              Adjust Budget →
            </Link>
          </div>
        ))}

      {isLoading ? (
        <SkeletonGrid count={3} colsClass="grid-cols-1 gap-4" hasMedia={false} />
      ) : plan && currentDay ? (
        <>
          {/* Centralized Trip Workspace Overview */}
          <TripDashboardHeader
            plan={plan}
            cityLabel={cityLabel}
            budget={budgetSummary}
            onOpenStayDetails={() => openPlaceDetail(plan.base_stay)}
            onJumpToDay={(dayNumber) => {
              setActiveDay(dayNumber);
              setShowAllDays(false);
            }}
            onOpenAssistant={() => {
              if (typeof window !== "undefined") {
                window.dispatchEvent(
                  new CustomEvent("raahi-open-assistant", {
                    detail: { dayNumber: currentDay.day_number },
                  })
                );
              }
            }}
          />

          {/* Compact Base Stay + Validator + Style Controls Strip */}
          <Card>
            <CardContent className="p-4 sm:p-5 space-y-3">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <div className="space-y-1 min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="indigo">Base Stay · {plan.base_stay.area}</Badge>
                    {plan.validation.passed ? (
                      <Badge variant="verified">
                        <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                        Balanced Schedule
                      </Badge>
                    ) : (
                      <Badge variant="danger">
                        <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
                        Tight Schedule
                      </Badge>
                    )}
                    {plan.quality_notes && plan.quality_notes.length > 0 && (
                      <span className="text-[11px] font-medium text-verified">
                        {plan.quality_notes[0]}
                      </span>
                    )}
                  </div>
                  <div className="text-sm font-semibold text-ink">
                    {plan.base_stay.name}{" "}
                    <span className="font-normal text-xs text-inkMuted">
                      — {plan.stay_why_this} (EST {formatInr(plan.stay_nightly_inr)}/night)
                    </span>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  <button
                    type="button"
                    onClick={() => openPlaceDetail(plan.base_stay)}
                    className="rounded-xl border border-borderSubtle bg-canvas px-3 py-1.5 text-xs font-semibold text-terracotta hover:border-terracotta/50 transition-colors"
                  >
                    Inspect Stay Details →
                  </button>
                  <button
                    type="button"
                    aria-expanded={showStyleOptions}
                    onClick={() => setShowStyleOptions((v) => !v)}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-canvas px-3 py-1.5 text-xs font-semibold text-ink hover:bg-mutedSurface transition-colors"
                  >
                    <SlidersHorizontal className="h-3.5 w-3.5 text-indigo" aria-hidden="true" />
                    {showStyleOptions ? "Hide Plan Options" : "Customize Style"}
                  </button>
                </div>
              </div>

              {showStyleOptions && (
                <div className="border-t border-borderSubtle pt-3 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="flex flex-wrap items-center gap-2">
                      <label className="inline-flex items-center gap-2 rounded-xl border border-borderSubtle bg-canvas px-3 py-1.5 text-xs text-ink cursor-pointer">
                        <input
                          type="checkbox"
                          checked={demoMode}
                          onChange={(e) => setDemoMode(e.target.checked)}
                          className="h-4 w-4 accent-terracotta rounded"
                        />
                        Prefer verified places
                      </label>

                      <label className="inline-flex items-center gap-2 rounded-xl border border-borderSubtle bg-canvas px-3 py-1.5 text-xs text-ink cursor-pointer">
                        <input
                          type="checkbox"
                          checked={useOsrm}
                          onChange={(e) => setUseOsrm(e.target.checked)}
                          className="h-4 w-4 accent-terracotta rounded"
                        />
                        Detailed road paths
                      </label>
                    </div>

                    <Button
                      type="button"
                      size="sm"
                      isLoading={isLoading}
                      onClick={() =>
                        void runPlanGeneration(resolvedCityId, personaId, savedProfile, demoMode, useOsrm)
                      }
                    >
                      <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                      Regenerate Plan
                    </Button>
                  </div>

                  <div className="flex flex-wrap gap-2">
                    {savedProfile && (
                      <button
                        type="button"
                        onClick={() => handlePersonaSelect("saved")}
                        className={cn(
                          "rounded-xl border px-3.5 py-2 text-xs font-semibold transition-colors",
                          personaId === "saved"
                            ? "border-terracotta bg-terracotta text-white"
                            : "border-borderSubtle bg-canvas text-ink hover:bg-mutedSurface"
                        )}
                      >
                        Your Saved Profile ({savedProfile.traveler_name || savedProfile.group_type},{" "}
                        {savedProfile.duration_days}d)
                      </button>
                    )}
                    {QUICK_PERSONAS.map((p) => (
                      <button
                        key={p.id}
                        type="button"
                        onClick={() => handlePersonaSelect(p.id)}
                        className={cn(
                          "rounded-xl border px-3.5 py-2 text-xs font-medium transition-colors",
                          personaId === p.id
                            ? "border-terracotta bg-terracotta/10 text-terracotta font-semibold"
                            : "border-borderSubtle bg-canvas text-inkMuted hover:bg-mutedSurface hover:text-ink"
                        )}
                      >
                        {p.label}
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          {/* What Should I Do Next? Live In-Trip Assistant */}
          <InTripAssistant
            plan={plan}
            day={currentDay}
            onPlanUpdated={setPlan}
          />

          {/* Natural-Language Chat Editor + Undo + Partial Day Regeneration */}
          <ChatEditorPanel
            plan={plan}
            activeDayNumber={currentDay.day_number}
            onPlanUpdated={setPlan}
          />

          {/* Day Selector Tabs + Direct Undo & All-Days Accordion Toggle */}
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div
              role="tablist"
              aria-label="Itinerary days"
              className="flex gap-2 overflow-x-auto pb-1 sm:flex-wrap min-w-0 flex-1"
            >
              {plan.days.map((day) => {
                const selected = !showAllDays && day.day_number === currentDay.day_number;
                const themeLabel = getDayCharacterLabel(day);
                return (
                  <button
                    key={day.day_number}
                    role="tab"
                    aria-selected={selected}
                    type="button"
                    onClick={() => {
                      setShowAllDays(false);
                      setActiveDay(day.day_number);
                    }}
                    className={cn(
                      "shrink-0 max-w-[calc(100vw-3.5rem)] sm:max-w-xs rounded-2xl border px-3.5 sm:px-4 py-2.5 text-left transition-colors",
                      selected
                        ? "border-terracotta bg-terracotta text-white shadow-sm"
                        : "border-borderSubtle bg-surface text-ink hover:bg-mutedSurface"
                    )}
                  >
                    <div className="flex flex-wrap items-center gap-1.5 text-xs font-bold">
                      <span>
                        Day {day.day_number}
                        {day.weekday_label ? ` (${day.weekday_label})` : ""}
                      </span>
                      <span
                        className={cn(
                          "rounded-full px-2 py-0.5 text-[10px] font-semibold",
                          selected
                            ? "bg-white/20 text-white"
                            : "bg-mutedSurface text-inkMuted"
                        )}
                      >
                        {themeLabel}
                      </span>
                    </div>
                    <div className={cn("mt-0.5 text-[11px] truncate", selected ? "text-white/90" : "text-inkMuted")}>
                      {day.zone_focus} · {day.attractions_count} stops
                    </div>
                  </button>
                );
              })}
            </div>

            <div className="flex flex-wrap items-center gap-2 shrink-0 self-start sm:self-center">
              {plan.can_undo && plan.plan_id && !plan.is_read_only && (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  disabled={isEditingId !== null}
                  onClick={async () => {
                    if (!plan.plan_id) return;
                    setIsEditingId("undo");
                    setErrorMsg(null);
                    try {
                      const prev = await undoPlan(plan.plan_id);
                      setPlan(prev);
                    } catch (err) {
                      setErrorMsg(err instanceof Error ? err.message : "Could not undo change.");
                    } finally {
                      setIsEditingId(null);
                    }
                  }}
                >
                  <Undo2 className="h-3.5 w-3.5" aria-hidden="true" />
                  Undo Edit
                </Button>
              )}

              {plan.days.length > 1 && (
                <Button
                  type="button"
                  variant={showAllDays ? "primary" : "outline"}
                  size="sm"
                  onClick={() => setShowAllDays((v) => !v)}
                >
                  {showAllDays ? "Focused Day View" : "Expand All Days"}
                </Button>
              )}
            </div>
          </div>

          {!showAllDays ? (
            renderDayTimelineContent(currentDay)
          ) : (
            <div className="space-y-4">
              {plan.days.map((dayObj) => {
                const isCollapsed = Boolean(collapsedDays[dayObj.day_number]);
                return (
                  <div
                    key={dayObj.day_number}
                    className="rounded-2xl border border-borderSubtle bg-surface/60 p-3 sm:p-4"
                  >
                    <button
                      type="button"
                      aria-expanded={!isCollapsed}
                      onClick={() =>
                        setCollapsedDays((prev) => ({
                          ...prev,
                          [dayObj.day_number]: !prev[dayObj.day_number],
                        }))
                      }
                      className="flex w-full items-center justify-between gap-3 text-left"
                    >
                      <div>
                        <span className="text-xs font-bold uppercase tracking-wider text-terracotta">
                          Day {dayObj.day_number}
                          {dayObj.weekday_label ? ` · ${dayObj.weekday_label}` : ""}
                        </span>
                        <h3 className="font-display text-lg font-bold text-ink">
                          {dayObj.title} ({dayObj.attractions_count} sights)
                        </h3>
                      </div>
                      <span className="inline-flex items-center gap-1 rounded-xl border border-borderSubtle bg-canvas px-3 py-1.5 text-xs font-semibold text-inkMuted">
                        {isCollapsed ? (
                          <>
                            Expand <ChevronDown className="h-4 w-4" aria-hidden="true" />
                          </>
                        ) : (
                          <>
                            Collapse <ChevronUp className="h-4 w-4" aria-hidden="true" />
                          </>
                        )}
                      </span>
                    </button>
                    {!isCollapsed && (
                      <div className="mt-4">{renderDayTimelineContent(dayObj)}</div>
                    )}
                  </div>
                );
              })}
            </div>
          )}

          {/* Saved Places Workspace Section */}
          <div id="saved-places" className="scroll-mt-20">
            <SavedPlacesPanel
              cityId={plan.city_id}
              activeDayNumber={currentDay.day_number}
              canAddToPlan={Boolean(plan.plan_id && !plan.is_read_only)}
              onSelectPlace={(p) => openPlaceDetail(p, { dayNumber: currentDay.day_number })}
              onAddToDay={(p) =>
                void handleStopEdit(currentDay.day_number, "add_stop", p.place_id)
              }
            />
          </div>
        </>
      ) : null}

      <PlaceDetailDialog
        place={detailState?.place ?? null}
        previousLeg={detailState?.previousLeg ?? null}
        nearbyPlaces={nearbyCandidates}
        activeDayNumber={detailState?.dayNumber ?? currentDay?.day_number}
        canAddToItinerary={Boolean(plan?.plan_id && !plan?.is_read_only)}
        replaceTargetName={detailState?.replaceTargetName}
        onAddToItinerary={
          plan?.plan_id && !plan?.is_read_only
            ? async (p) => {
              await handleStopEdit(
                detailState?.dayNumber ?? currentDay?.day_number ?? 1,
                "add_stop",
                p.place_id
              );
              setDetailState(null);
            }
            : undefined
        }
        onReplaceCurrentStop={
          plan?.plan_id && !plan?.is_read_only && detailState?.replaceTargetId
            ? async (replacement) => {
              const targetDay = detailState?.dayNumber ?? currentDay?.day_number ?? 1;
              const next = await editPlan(plan.plan_id!, {
                action: "replace_stop",
                day_number: targetDay,
                place_id: detailState.replaceTargetId!,
                replacement_place_id: replacement.place_id,
              });
              setPlan(next);
              setDetailState(null);
            }
            : undefined
        }
        onSelectNearbyPlace={(p) =>
          openPlaceDetail(p, {
            dayNumber: detailState?.dayNumber ?? currentDay?.day_number,
            replaceTargetId: detailState?.replaceTargetId,
            replaceTargetName: detailState?.replaceTargetName,
          })
        }
        onClose={() => setDetailState(null)}
      />
    </div>
  );
}
