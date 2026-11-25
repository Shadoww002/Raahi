"use client";

import * as React from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowLeftRight,
  BedDouble,
  CalendarDays,
  CheckCircle2,
  ChevronRight,
  Clock,
  Compass,
  Landmark,
  Map as MapIcon,
  Navigation,
  RefreshCw,
  ShieldCheck,
  Utensils,
} from "lucide-react";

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
import {
  fetchLatestPlanForProfile,
  generatePlan,
  getProfile,
  swapPlanStop,
} from "@/lib/api";
import type {
  Place,
  SavedTripProfile,
  ScheduledStop,
  StopRole,
  TripPlan,
  TripProfileInput,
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

const QUICK_PERSONAS: { id: string; label: string; profile: TripProfileInput }[] = [
  {
    id: "family_senior",
    label: "Family + Seniors (3d, Mid, Veg)",
    profile: {
      city_id: "jaipur",
      traveler_name: "Family Demo",
      duration_days: 3,
      group_type: "family",
      group_size: 4,
      has_seniors: true,
      has_kids: false,
      budget_tier: "mid",
      total_budget_inr: null,
      daily_budget_inr: 12000,
      vibes: ["heritage", "spiritual"],
      pace: "relaxed",
      mobility: "accessible",
      diet: "veg",
      stay_tier: "heritage_haveli",
      season: "winter",
      source_text: "",
      parser_mode: "manual",
    },
  },
  {
    id: "solo_backpacker",
    label: "Solo Backpacker (2d, Hostel, Budget)",
    profile: {
      city_id: "jaipur",
      traveler_name: "Solo Demo",
      duration_days: 2,
      group_type: "solo",
      group_size: 1,
      has_seniors: false,
      has_kids: false,
      budget_tier: "budget",
      total_budget_inr: 3200,
      daily_budget_inr: 1600,
      vibes: ["photography", "shopping"],
      pace: "packed",
      mobility: "active",
      diet: "any",
      stay_tier: "hostel",
      season: "any",
      source_text: "",
      parser_mode: "manual",
    },
  },
  {
    id: "luxury_nightlife",
    label: "Friends Luxury & Nightlife (3d)",
    profile: {
      city_id: "jaipur",
      traveler_name: "Group Demo",
      duration_days: 3,
      group_type: "group",
      group_size: 4,
      has_seniors: false,
      has_kids: false,
      budget_tier: "luxury",
      total_budget_inr: 114000,
      daily_budget_inr: 38000,
      vibes: ["nightlife", "food"],
      pace: "moderate",
      mobility: "moderate",
      diet: "non_veg",
      stay_tier: "luxury",
      season: "post_monsoon",
      source_text: "",
      parser_mode: "manual",
    },
  },
];

const STORAGE_KEY = "raahi_active_profile_id";

export function PlanView({ initialProfileId }: { initialProfileId?: string }) {
  const [savedProfile, setSavedProfile] = React.useState<SavedTripProfile | null>(null);
  const [personaId, setPersonaId] = React.useState<string>("saved");
  const [plan, setPlan] = React.useState<TripPlan | null>(null);
  const [activeDay, setActiveDay] = React.useState<number>(1);

  const [demoMode, setDemoMode] = React.useState(false);
  const [useOsrm, setUseOsrm] = React.useState(false);
  const [isLoading, setIsLoading] = React.useState(true);
  const [isSwappingId, setIsSwappingId] = React.useState<string | null>(null);
  const [swapTargetByStop, setSwapTargetByStop] = React.useState<Record<string, string>>({});
  const [errorMsg, setErrorMsg] = React.useState<string | null>(null);
  const [selectedPlace, setSelectedPlace] = React.useState<Place | null>(null);

  const runPlanGeneration = React.useCallback(
    async (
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
        const generated = await generatePlan({
          city_id: "jaipur",
          profile_id: useSaved ? loadedProfile.profile_id : null,
          profile: useSaved ? null : (preset?.profile ?? QUICK_PERSONAS[0].profile),
          demo_mode: demo,
          use_osrm: osrm,
        });
        setPlan(generated);
        setActiveDay(1);
      } catch (err) {
        setErrorMsg(
          err instanceof Error ? err.message : "Could not generate itinerary."
        );
      } finally {
        setIsLoading(false);
      }
    },
    []
  );

  React.useEffect(() => {
    let active = true;
    const targetId =
      initialProfileId ||
      (typeof window !== "undefined" ? window.localStorage.getItem(STORAGE_KEY) : null);

    if (targetId) {
      getProfile(targetId)
        .then(async (prof) => {
          if (!active) return;
          setSavedProfile(prof);
          setPersonaId("saved");
          try {
            const existing = await fetchLatestPlanForProfile(prof.profile_id);
            if (active) {
              setPlan(existing);
              setIsLoading(false);
              return;
            }
          } catch {
            // No saved plan yet -> generate one cleanly
          }
          if (active) {
            await runPlanGeneration("saved", prof, false, false);
          }
        })
        .catch(() => {
          if (!active) return;
          setPersonaId("family_senior");
          void runPlanGeneration("family_senior", null, false, false);
        });
    } else {
      setPersonaId("family_senior");
      void runPlanGeneration("family_senior", null, false, false);
    }

    return () => {
      active = false;
    };
  }, [initialProfileId, runPlanGeneration]);

  const handlePersonaSelect = (nextId: string) => {
    setPersonaId(nextId);
    void runPlanGeneration(nextId, savedProfile, demoMode, useOsrm);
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

  const currentDay = plan?.days.find((d) => d.day_number === activeDay) ?? plan?.days[0];

  return (
    <div className="space-y-6">
      <FadeInUp>
        <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <Badge variant="terracotta">
              <CalendarDays className="h-3 w-3" aria-hidden="true" />
              Deterministic Itinerary
            </Badge>
            <h1 className="mt-2 font-display text-3xl sm:text-4xl font-bold text-ink">
              Your Jaipur Day-by-Day Plan
            </h1>
            <p className="mt-1 text-sm sm:text-base text-inkMuted">
              Built with greedy construction + local-search optimization, respecting opening hours, travel times, meals, mobility, and budget.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {plan?.plan_id && (
              <Link
                href={`/map?plan_id=${encodeURIComponent(plan.plan_id)}`}
                className="inline-flex items-center gap-1.5 rounded-xl bg-terracotta px-4 py-2 text-xs font-semibold text-white hover:bg-terracotta-hover transition-colors shadow-sm"
              >
                <MapIcon className="h-3.5 w-3.5" aria-hidden="true" />
                Animate Route Map
              </Link>
            )}
            <Link
              href="/explore"
              className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-surface px-4 py-2 text-xs font-semibold text-ink hover:bg-mutedSurface transition-colors"
            >
              Browse Ranked Picks
            </Link>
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

      {/* Controls & Persona Bar */}
      <Card>
        <CardHeader className="pb-3">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div>
              <CardTitle className="text-base">Plan Controls</CardTitle>
              <CardDescription>
                Same input produces the exact same plan every run. Toggle options and regenerate anytime.
              </CardDescription>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <label className="inline-flex items-center gap-2 rounded-xl border border-borderSubtle bg-canvas px-3 py-1.5 text-xs text-ink cursor-pointer">
                <input
                  type="checkbox"
                  checked={demoMode}
                  onChange={(e) => setDemoMode(e.target.checked)}
                  className="h-4 w-4 accent-terracotta rounded"
                />
                Demo Mode
              </label>

              <label className="inline-flex items-center gap-2 rounded-xl border border-borderSubtle bg-canvas px-3 py-1.5 text-xs text-ink cursor-pointer">
                <input
                  type="checkbox"
                  checked={useOsrm}
                  onChange={(e) => setUseOsrm(e.target.checked)}
                  className="h-4 w-4 accent-terracotta rounded"
                />
                Use OSRM road route (fallback: Haversine)
              </label>

              <Button
                type="button"
                size="sm"
                isLoading={isLoading}
                onClick={() =>
                  void runPlanGeneration(personaId, savedProfile, demoMode, useOsrm)
                }
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                Regenerate Plan
              </Button>
            </div>
          </div>
        </CardHeader>

        <CardContent>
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
        </CardContent>
      </Card>

      {errorMsg && (
        <div
          role="alert"
          className="rounded-2xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger"
        >
          {errorMsg}
        </div>
      )}

      {isLoading ? (
        <div className="space-y-4" aria-busy="true">
          <div className="h-32 animate-pulse rounded-2xl border border-borderSubtle bg-mutedSurface/60" />
          <div className="h-72 animate-pulse rounded-2xl border border-borderSubtle bg-mutedSurface/60" />
        </div>
      ) : plan && currentDay ? (
        <>
          {/* Summary + Validator Status + Base Stay */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <Card className="lg:col-span-2">
              <CardHeader className="pb-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <Badge variant="indigo">Base Stay · {plan.base_stay.area}</Badge>
                  {plan.validation.passed ? (
                    <Badge variant="verified">
                      <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                      {plan.validation.checks_run.length}/
                      {plan.validation.checks_run.length} Constraints Verified
                    </Badge>
                  ) : (
                    <Badge variant="danger">
                      <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
                      Constraint Warning
                    </Badge>
                  )}
                </div>
                <CardTitle className="mt-2">{plan.base_stay.name}</CardTitle>
                <CardDescription>{plan.stay_why_this}</CardDescription>
              </CardHeader>
              <CardContent className="flex flex-wrap items-center justify-between gap-3 text-xs text-inkMuted">
                <span>
                  Nightly est.:{" "}
                  <strong className="text-ink">
                    {formatInr(plan.stay_nightly_inr)}/night
                  </strong>{" "}
                  (EST for {plan.profile_used.group_size} travelers)
                </span>
                <button
                  type="button"
                  onClick={() => setSelectedPlace(plan.base_stay)}
                  className="font-semibold text-terracotta hover:underline"
                >
                  Inspect Stay Details →
                </button>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-base">Trip Overview</CardTitle>
                <CardDescription>
                  Routing:{" "}
                  {plan.routing_mode === "osrm"
                    ? "OSRM live road geometry"
                    : "Estimated (Haversine × 1.35 @ 22 km/h)"}
                </CardDescription>
              </CardHeader>
              <CardContent className="grid grid-cols-2 gap-3 text-xs">
                <div className="rounded-xl bg-mutedSurface/60 p-3">
                  <div className="text-inkMuted">Total Est. Spend</div>
                  <div className="mt-1 font-display text-lg font-bold text-ink">
                    {formatInr(plan.total_estimated_cost_inr)}
                  </div>
                </div>
                <div className="rounded-xl bg-mutedSurface/60 p-3">
                  <div className="text-inkMuted">Total Travel</div>
                  <div className="mt-1 font-display text-lg font-bold text-ink">
                    {plan.total_distance_km.toFixed(1)} km
                  </div>
                </div>
                <div className="col-span-2 flex items-center justify-between text-[11px] text-inkMuted">
                  <span>Pace: {plan.profile_used.pace}</span>
                  <span>2-opt swaps applied: {plan.local_search_swaps_applied}</span>
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Day Selector Tabs */}
          <div role="tablist" aria-label="Itinerary days" className="flex flex-wrap gap-2">
            {plan.days.map((day) => {
              const selected = day.day_number === currentDay.day_number;
              return (
                <button
                  key={day.day_number}
                  role="tab"
                  aria-selected={selected}
                  type="button"
                  onClick={() => setActiveDay(day.day_number)}
                  className={cn(
                    "rounded-2xl border px-4 py-2.5 text-left transition-all",
                    selected
                      ? "border-terracotta bg-terracotta text-white shadow-sm"
                      : "border-borderSubtle bg-surface text-ink hover:bg-mutedSurface"
                  )}
                >
                  <div className="text-xs font-bold">Day {day.day_number}</div>
                  <div className={cn("text-[11px]", selected ? "text-white/90" : "text-inkMuted")}>
                    {day.zone_focus} · {day.attractions_count} stops
                  </div>
                </button>
              );
            })}
          </div>

          {/* Active Day Summary Strip */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-borderSubtle bg-surface px-5 py-3.5 text-xs">
            <div>
              <h2 className="font-display text-xl font-bold text-ink">{currentDay.title}</h2>
              <p className="text-inkMuted mt-0.5">
                Active time: <strong className="text-ink">{Math.floor(currentDay.active_minutes / 60)}h {currentDay.active_minutes % 60}m</strong> ·{" "}
                Transit: <strong className="text-ink">{currentDay.total_distance_km.toFixed(1)} km ({currentDay.total_travel_min} min)</strong>
              </p>
            </div>

            <div className="flex flex-wrap gap-2">
              <Badge variant="default">Stay {formatInr(currentDay.stay_cost_inr)}</Badge>
              <Badge variant="default">Food {formatInr(currentDay.food_cost_inr)}</Badge>
              <Badge variant="default">Entry {formatInr(currentDay.entry_cost_inr)}</Badge>
              <Badge variant="default">Transit {formatInr(currentDay.transport_cost_inr)}</Badge>
              <Badge variant="gold">Day Est. {formatInr(currentDay.estimated_total_inr)}</Badge>
            </div>
          </div>

          {/* Chronological Stops Timeline */}
          <div className="space-y-3">
            {currentDay.stops.map((stop, idx) => {
              const meta = ROLE_META[stop.role];
              const Icon = meta.icon;
              const leg = currentDay.legs[idx];
              const isSwappable =
                stop.role === "attraction" && currentDay.alternatives.length > 0;

              return (
                <React.Fragment key={`${stop.role}-${stop.place.place_id}-${idx}`}>
                  <Card className="overflow-hidden">
                    <CardContent className="p-4 sm:p-5">
                      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                        <div className="space-y-1.5 flex-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="inline-flex items-center gap-1 rounded-lg bg-mutedSurface px-2.5 py-1 text-xs font-mono font-semibold text-ink">
                              <Clock className="h-3 w-3 text-terracotta" aria-hidden="true" />
                              {stop.arrival_time}
                              {stop.duration_min > 0 ? ` – ${stop.departure_time}` : ""}
                            </span>

                            <Badge variant={meta.badge}>
                              <Icon className="h-3 w-3" aria-hidden="true" />
                              {meta.label}
                            </Badge>

                            {stop.place.verified ? (
                              <Badge variant="verified">
                                <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                                Verified
                              </Badge>
                            ) : (
                              <Badge variant="estimate">Unverified · OSM</Badge>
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
                        </div>

                        <div className="flex flex-wrap items-center gap-2 shrink-0">
                          {isSwappable && (
                            <div className="flex items-center gap-1.5">
                              <select
                                aria-label={`Swap ${stop.place.name}`}
                                value={
                                  swapTargetByStop[stop.place.place_id] ||
                                  currentDay.alternatives[0].place_id
                                }
                                onChange={(e) =>
                                  setSwapTargetByStop((prev) => ({
                                    ...prev,
                                    [stop.place.place_id]: e.target.value,
                                  }))
                                }
                                className="max-w-[11rem] rounded-xl border border-borderSubtle bg-canvas px-2.5 py-1.5 text-xs text-ink"
                              >
                                {currentDay.alternatives.map((alt) => (
                                  <option key={alt.place_id} value={alt.place_id}>
                                    {alt.name}
                                  </option>
                                ))}
                              </select>
                              <Button
                                type="button"
                                variant="outline"
                                size="sm"
                                isLoading={isSwappingId === stop.place.place_id}
                                onClick={() => void handleSwap(currentDay.day_number, stop)}
                              >
                                <ArrowLeftRight className="h-3.5 w-3.5" aria-hidden="true" />
                                Swap
                              </Button>
                            </div>
                          )}

                          <Button
                            type="button"
                            variant="ghost"
                            size="sm"
                            onClick={() => setSelectedPlace(stop.place)}
                          >
                            Details →
                          </Button>
                        </div>
                      </div>
                    </CardContent>
                  </Card>

                  {leg && (
                    <div className="flex items-center gap-2 px-4 py-0.5 text-xs text-inkMuted">
                      <div className="h-5 w-0.5 bg-borderSubtle ml-3" aria-hidden="true" />
                      <Navigation className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
                      <span>
                        {leg.travel_min} min · {leg.distance_km.toFixed(1)} km (
                        {leg.travel_is_estimate ? "Est. road time" : "OSRM road route"})
                      </span>
                    </div>
                  )}
                </React.Fragment>
              );
            })}
          </div>

          {/* Day Tips Strip */}
          {currentDay.tips.length > 0 && (
            <section className="space-y-3 pt-2">
              <h3 className="font-display text-lg font-bold text-ink">
                Day {currentDay.day_number} Don&apos;t-Miss Advisories
              </h3>
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                {currentDay.tips.map((tip) => (
                  <PlaceCard
                    key={tip.place_id}
                    place={tip}
                    onSelect={setSelectedPlace}
                  />
                ))}
              </div>
            </section>
          )}
        </>
      ) : null}

      <PlaceDetailDialog place={selectedPlace} onClose={() => setSelectedPlace(null)} />
    </div>
  );
}
