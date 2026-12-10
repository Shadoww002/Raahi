"use client";

import * as React from "react";
import Link from "next/link";
import {
  Bus,
  CalendarDays,
  Car,
  ChevronDown,
  ChevronUp,
  Clock,
  Compass,
  ExternalLink,
  MapPin,
  Plane,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  TrainFront,
  Users,
} from "lucide-react";

import { TripWorkspaceBar } from "@/components/trip/TripWorkspaceBar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { SkeletonGrid } from "@/components/ui/SkeletonCard";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Card";
import { FadeInUp } from "@/components/ui/MotionPrimitives";
import {
  fetchTransportOrigins,
  getProfile,
  rankTransportOptions,
} from "@/lib/api";
import {
  getCityLabel,
  getStoredTravelerSession,
  useActiveCityId,
  useCityCatalog,
} from "@/lib/city";
import { QUICK_PERSONAS } from "@/lib/personas";
import type {
  PreferredTransportMode,
  SavedTripProfile,
  ScoredTransportOption,
  TransportMode,
  TransportOriginSummary,
  TransportRankResponse,
} from "@/lib/types";
import { cn, formatInr } from "@/lib/utils";

const STORAGE_KEY = "raahi_active_profile_id";

const MODE_OPTIONS: {
  value: PreferredTransportMode;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}[] = [
    { value: "any", label: "Any Mode", icon: Sparkles },
    { value: "train", label: "Train", icon: TrainFront },
    { value: "flight", label: "Flight", icon: Plane },
    { value: "car", label: "Cab / Drive", icon: Car },
    { value: "bus", label: "Bus", icon: Bus },
  ];

const MODE_ICON: Record<TransportMode, React.ComponentType<{ className?: string }>> = {
  train: TrainFront,
  flight: Plane,
  bus: Bus,
  car: Car,
};

export function TransportView({ initialProfileId }: { initialProfileId?: string }) {
  const cities = useCityCatalog();
  const [activeCityId] = useActiveCityId();

  const [savedProfile, setSavedProfile] = React.useState<SavedTripProfile | null>(null);
  const [personaId, setPersonaId] = React.useState<string>("family_senior");
  const [origins, setOrigins] = React.useState<TransportOriginSummary[]>([]);
  const [selectedOriginId, setSelectedOriginId] = React.useState<string>("delhi");
  const [preferredMode, setPreferredMode] = React.useState<PreferredTransportMode>("any");
  const [rankData, setRankData] = React.useState<TransportRankResponse | null>(null);
  const [expandedFactors, setExpandedFactors] = React.useState<Record<string, boolean>>({});
  const [isLoading, setIsLoading] = React.useState(true);
  const [errorMsg, setErrorMsg] = React.useState<string | null>(null);

  const resolvedCityId = activeCityId || savedProfile?.city_id || "jaipur";
  const cityLabel = getCityLabel(resolvedCityId, cities);

  const runRanking = React.useCallback(
    async (
      cityId: string,
      originId: string,
      selectedPersona: string,
      loadedProfile: SavedTripProfile | null,
      modePref: PreferredTransportMode
    ) => {
      setIsLoading(true);
      setErrorMsg(null);
      try {
        const useSaved = selectedPersona === "saved" && loadedProfile !== null;
        const preset = QUICK_PERSONAS.find((p) => p.id === selectedPersona);
        const matchesSavedCity = useSaved && loadedProfile.city_id === cityId;
        const res = await rankTransportOptions({
          city_id: cityId,
          origin_id: matchesSavedCity ? originId : originId,
          profile_id: matchesSavedCity ? loadedProfile.profile_id : null,
          profile: matchesSavedCity
            ? null
            : useSaved
              ? { ...loadedProfile, city_id: cityId }
              : { ...(preset ?? QUICK_PERSONAS[0]).profile, city_id: cityId },
          preferred_mode: modePref,
        });
        setRankData(res);
      } catch (err) {
        setErrorMsg(
          err instanceof Error
            ? err.message
            : "Could not rank transport corridors right now."
        );
      } finally {
        setIsLoading(false);
      }
    },
    []
  );

  React.useEffect(() => {
    let active = true;
    const init = async () => {
      let resolvedProfile: SavedTripProfile | null = null;
      const targetProfileId =
        initialProfileId || window.localStorage.getItem(STORAGE_KEY) || "";
      if (targetProfileId) {
        try {
          resolvedProfile = await getProfile(targetProfileId);
        } catch {
          resolvedProfile = null;
        }
      }

      const targetCity =
        initialProfileId && resolvedProfile
          ? resolvedProfile.city_id
          : activeCityId || resolvedProfile?.city_id || "jaipur";

      try {
        const originsRes = await fetchTransportOrigins(targetCity);
        if (!active) return;
        setOrigins(originsRes.origins);
        const storedOrigin = getStoredTravelerSession().originCity.trim().toLowerCase();
        const matchedOrigin = storedOrigin
          ? originsRes.origins.find(
              (o) =>
                o.origin_id.toLowerCase() === storedOrigin ||
                o.origin_name.toLowerCase().includes(storedOrigin) ||
                storedOrigin.includes(o.origin_name.toLowerCase())
            )
          : undefined;
        const defaultOrigin = matchedOrigin?.origin_id || originsRes.origins[0]?.origin_id || "delhi";
        setSelectedOriginId(defaultOrigin);
        if (resolvedProfile) {
          setSavedProfile(resolvedProfile);
          setPersonaId("saved");
          await runRanking(targetCity, defaultOrigin, "saved", resolvedProfile, "any");
        } else {
          setPersonaId(QUICK_PERSONAS[0].id);
          await runRanking(targetCity, defaultOrigin, QUICK_PERSONAS[0].id, null, "any");
        }
      } catch (err) {
        if (!active) return;
        setErrorMsg(
          err instanceof Error ? err.message : "Failed to load transport corridors."
        );
        setIsLoading(false);
      }
    };
    void init();
    return () => {
      active = false;
    };
  }, [initialProfileId, activeCityId, runRanking]);

  const handleOriginChange = (nextOrigin: string) => {
    setSelectedOriginId(nextOrigin);
    void runRanking(resolvedCityId, nextOrigin, personaId, savedProfile, preferredMode);
  };

  const handlePersonaChange = (nextPersona: string) => {
    setPersonaId(nextPersona);
    void runRanking(resolvedCityId, selectedOriginId, nextPersona, savedProfile, preferredMode);
  };

  const handleModeChange = (nextMode: PreferredTransportMode) => {
    setPreferredMode(nextMode);
    void runRanking(resolvedCityId, selectedOriginId, personaId, savedProfile, nextMode);
  };

  const toggleFactorBreakdown = (optionId: string) => {
    setExpandedFactors((prev) => ({
      ...prev,
      [optionId]: !prev[optionId],
    }));
  };

  return (
    <div className="space-y-6">
      <TripWorkspaceBar />
      {/* Header */}
      <FadeInUp>
        <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <Badge variant="terracotta">
              <TrainFront className="h-3 w-3" aria-hidden="true" />
              Getting to {cityLabel} · Estimates
            </Badge>
            <h1 className="mt-2 font-display text-3xl sm:text-4xl font-bold text-ink">
              Getting to {cityLabel}
            </h1>
            <p className="mt-1 text-sm sm:text-base text-inkMuted">
              Best ways to reach {cityLabel} matched to your budget, schedule, and group — with official booking links.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Link
              href={
                savedProfile
                  ? `/plan?profile_id=${encodeURIComponent(savedProfile.profile_id)}`
                  : "/plan"
              }
              className="inline-flex items-center gap-1.5 rounded-xl bg-terracotta px-4 py-2 text-xs font-semibold text-white hover:bg-terracotta-hover transition-colors shadow-sm"
            >
              <CalendarDays className="h-3.5 w-3.5" aria-hidden="true" />
              Day-by-Day Itinerary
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

      {/* Origin, Persona, & Preferred Mode Controls */}
      <Card>
        <CardHeader className="pb-3">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle className="text-base">Choose Your Starting City & Preferences</CardTitle>
              <CardDescription>
                Compare budget, comfort, duration, season suitability, and safety across routes to {cityLabel}.
              </CardDescription>
            </div>
            <Button
              type="button"
              variant="outline"
              size="sm"
              isLoading={isLoading}
              onClick={() =>
                void runRanking(resolvedCityId, selectedOriginId, personaId, savedProfile, preferredMode)
              }
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Re-rank
            </Button>
          </div>
        </CardHeader>

        <CardContent className="space-y-5">
          {/* Origin Selector */}
          <div className="space-y-2">
            <span className="block text-xs font-semibold uppercase tracking-wide text-inkMuted">
              Origin City
            </span>
            <div className="flex flex-wrap gap-2" role="group" aria-label="Origin city">
              {origins.map((origin) => {
                const selected = selectedOriginId === origin.origin_id;
                return (
                  <button
                    key={origin.origin_id}
                    type="button"
                    aria-pressed={selected}
                    onClick={() => handleOriginChange(origin.origin_id)}
                    className={cn(
                      "rounded-xl border px-3.5 py-2 text-xs font-semibold transition-colors",
                      selected
                        ? "border-terracotta bg-terracotta text-white shadow-sm"
                        : "border-borderSubtle bg-canvas text-ink hover:bg-mutedSurface"
                    )}
                  >
                    {origin.origin_name}{" "}
                    <span className={selected ? "text-white/85" : "text-inkMuted"}>
                      ({origin.distance_km} km)
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Persona Selector */}
          <div className="space-y-2">
            <span className="block text-xs font-semibold uppercase tracking-wide text-inkMuted">
              Traveler Profile
            </span>
            <div className="flex flex-wrap gap-2" role="group" aria-label="Traveler profile">
              {savedProfile && (
                <button
                  type="button"
                  aria-pressed={personaId === "saved"}
                  onClick={() => handlePersonaChange("saved")}
                  className={cn(
                    "rounded-xl border px-3.5 py-2 text-xs font-semibold transition-colors",
                    personaId === "saved"
                      ? "border-indigoDeep bg-indigoDeep text-white dark:text-canvas"
                      : "border-borderSubtle bg-canvas text-ink hover:bg-mutedSurface"
                  )}
                >
                  Your Saved Profile ({savedProfile.group_size} · {savedProfile.duration_days}d ·{" "}
                  {savedProfile.budget_tier})
                </button>
              )}
              {QUICK_PERSONAS.map((preset) => {
                const selected = personaId === preset.id;
                return (
                  <button
                    key={preset.id}
                    type="button"
                    aria-pressed={selected}
                    onClick={() => handlePersonaChange(preset.id)}
                    className={cn(
                      "rounded-xl border px-3.5 py-2 text-xs font-semibold transition-colors",
                      selected
                        ? "border-indigoDeep bg-indigoDeep text-white dark:text-canvas"
                        : "border-borderSubtle bg-canvas text-ink hover:bg-mutedSurface"
                    )}
                  >
                    {preset.label}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Preferred Mode Filter */}
          <div className="space-y-2">
            <span className="block text-xs font-semibold uppercase tracking-wide text-inkMuted">
              Preferred Mode
            </span>
            <div className="flex flex-wrap gap-2" role="group" aria-label="Preferred transport mode">
              {MODE_OPTIONS.map((m) => {
                const Icon = m.icon;
                const selected = preferredMode === m.value;
                return (
                  <button
                    key={m.value}
                    type="button"
                    aria-pressed={selected}
                    onClick={() => handleModeChange(m.value)}
                    className={cn(
                      "inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-semibold transition-colors",
                      selected
                        ? "border-terracotta bg-terracotta/12 text-terracotta"
                        : "border-borderSubtle bg-canvas text-inkMuted hover:text-ink hover:bg-mutedSurface"
                    )}
                  >
                    <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                    {m.label}
                  </button>
                );
              })}
            </div>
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

      {!savedProfile && !isLoading && (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-gold/40 bg-gold/10 px-4 py-3 text-xs sm:text-sm text-ink"
        >
          <span>
            <strong className="font-semibold">Ranking with a sample persona.</strong>{" "}
            Save your own trip profile so transit comfort, budget, and group size reflect your group.
          </span>
          <Link
            href="/"
            className="inline-flex items-center gap-1 rounded-xl bg-terracotta px-3 py-1.5 text-xs font-semibold text-white hover:bg-terracotta-hover transition-colors shrink-0"
          >
            Set My Profile →
          </Link>
        </div>
      )}

      {/* Ranked Transport Options */}
      {isLoading && (
        <SkeletonGrid count={3} colsClass="grid-cols-1 gap-4" hasMedia={false} />
      )}

      {!isLoading && rankData && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3 min-w-0">
          <div className="space-y-4 lg:col-span-2 min-w-0">
            {rankData.results.map((item, idx) => (
              <TransportOptionCard
                key={item.option.option_id}
                item={item}
                rank={idx + 1}
                groupSize={rankData.profile_used.group_size}
                expanded={Boolean(expandedFactors[item.option.option_id])}
                onToggleFactors={() => toggleFactorBreakdown(item.option.option_id)}
              />
            ))}
          </div>

          {/* Arrival Hubs & Honest Estimate Note */}
          <aside className="space-y-4 min-w-0">
            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="flex items-center gap-2 text-base">
                  <MapPin className="h-4 w-4 text-terracotta" aria-hidden="true" />
                  {cityLabel} Arrival Gateways
                </CardTitle>
                <CardDescription>
                  Last-mile orientation from station, airport, and Sindhi Camp bus stand.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {rankData.arrival_hubs.map((hub) => {
                  const Icon = MODE_ICON[hub.mode];
                  return (
                    <div
                      key={hub.hub_id}
                      className="rounded-xl border border-borderSubtle bg-canvas p-3 space-y-1"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink">
                          <Icon className="h-4 w-4 text-terracotta" aria-hidden="true" />
                          {hub.name}
                        </span>
                        <Badge variant="default">{hub.distance_to_center_km} km</Badge>
                      </div>
                      <p className="text-xs text-inkMuted">{hub.area}</p>
                      <p className="text-xs text-ink">{hub.last_mile_note}</p>
                    </div>
                  );
                })}
              </CardContent>
            </Card>

            <Card className="border-gold/35 bg-surface">
              <CardContent className="pt-5 space-y-2 text-xs text-inkMuted">
                <p className="font-semibold text-ink flex items-center gap-1.5">
                  <ShieldCheck className="h-4 w-4 text-gold" aria-hidden="true" />
                  Fares Are Estimates
                </p>
                <p>
                  All fares and travel times are curated estimates to help you plan. Always check live availability and final prices on the official booking site before you book.
                </p>
              </CardContent>
            </Card>
          </aside>
        </div>
      )}
    </div>
  );
}

function TransportOptionCard({
  item,
  rank,
  groupSize,
  expanded,
  onToggleFactors,
}: {
  item: ScoredTransportOption;
  rank: number;
  groupSize: number;
  expanded: boolean;
  onToggleFactors: () => void;
}) {
  const { option } = item;
  const Icon = MODE_ICON[option.mode];
  const isTop = rank === 1;

  return (
    <Card
      className={cn(
        "transition-shadow",
        isTop && "border-terracotta/55 ring-1 ring-terracotta/25 shadow-md"
      )}
    >
      <CardHeader className="pb-3">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              {isTop ? (
                <Badge variant="terracotta">#{rank} Best Match</Badge>
              ) : (
                <Badge variant="default">#{rank}</Badge>
              )}
              <Badge variant="indigo" className="capitalize">
                <Icon className="h-3 w-3" aria-hidden="true" />
                {option.mode}
              </Badge>
              {!option.verified && (
                <Badge variant="estimate">Est. fare &amp; time</Badge>
              )}
            </div>

            <CardTitle className="text-lg sm:text-xl">{option.title}</CardTitle>
            <CardDescription>{option.operator_hint}</CardDescription>
          </div>

          <div className="flex items-center gap-2 sm:flex-col sm:items-end sm:text-right">
            <span className="font-mono text-2xl font-bold text-terracotta">
              {item.score.toFixed(0)}%
            </span>
            <span className="text-[11px] uppercase tracking-wide text-inkMuted">
              match
            </span>
          </div>
        </div>
      </CardHeader>

      <CardContent className="space-y-4">
        {/* Key Numbers Strip */}
        <div className="grid grid-cols-2 gap-3 rounded-xl border border-borderSubtle bg-canvas p-3 sm:grid-cols-4">
          <div>
            <span className="block text-[11px] uppercase tracking-wide text-inkMuted">
              One-Way ({groupSize > 1 ? `${groupSize} pax` : "Solo"})
            </span>
            <span className="font-mono text-sm font-bold text-ink">
              {formatInr(item.estimated_one_way_group_inr)}
            </span>
            <span className="block text-[11px] text-inkMuted">
              ~{formatInr(item.estimated_one_way_per_person_inr)}/person
            </span>
          </div>

          <div>
            <span className="block text-[11px] uppercase tracking-wide text-inkMuted">
              Round-Trip Est.
            </span>
            <span className="font-mono text-sm font-bold text-ink">
              {formatInr(item.estimated_round_trip_group_inr)}
            </span>
            <span className="block text-[11px] text-inkMuted">
              {formatInr(option.price_min_inr)}–{formatInr(option.price_max_inr)}{" "}
              {option.pricing_unit === "per_vehicle" ? "/cab" : "/seat"}
            </span>
          </div>

          <div>
            <span className="block text-[11px] uppercase tracking-wide text-inkMuted">
              Travel Time
            </span>
            <span className="inline-flex items-center gap-1 font-mono text-sm font-bold text-ink">
              <Clock className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
              {option.duration_hours}h
            </span>
            <span className="block text-[11px] text-inkMuted">
              ~{option.door_to_door_hours}h door-to-door
            </span>
          </div>

          <div>
            <span className="block text-[11px] uppercase tracking-wide text-inkMuted">
              Arrival & Safety
            </span>
            <span className="inline-flex items-center gap-1 text-sm font-semibold text-ink">
              <Users className="h-3.5 w-3.5 text-indigo" aria-hidden="true" />
              {option.comfort_rating.toFixed(1)}/5 comfort
            </span>
            <span className="block text-[11px] text-inkMuted">
              {option.safety_rating.toFixed(1)}/5 safety
              {item.arrival_hub ? ` · ${item.arrival_hub.distance_to_center_km} km from center` : " · Door-to-door"}
            </span>
          </div>
        </div>

        {/* Grounded Why-This Explanation */}
        <div className="rounded-xl border border-terracotta/25 bg-terracotta/5 px-3.5 py-2.5 text-xs sm:text-sm text-ink">
          <strong className="font-semibold text-terracotta">Why this: </strong>
          {item.why_this}
        </div>

        {/* Toggle Fit Breakdown */}
        <div>
          <button
            type="button"
            aria-expanded={expanded}
            onClick={onToggleFactors}
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo hover:underline"
          >
            {expanded ? (
              <>
                <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
                Hide why this ranks #{rank}
              </>
            ) : (
              <>
                <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                See why this ranks #{rank}
              </>
            )}
          </button>

          {expanded && (
            <div className="mt-3 space-y-2 rounded-xl border border-borderSubtle bg-mutedSurface/40 p-3">
              {item.factors.map((f) => {
                const maxPts = Math.max(1, f.weight * 100);
                const pct = Math.min(100, Math.round((f.contribution / maxPts) * 100));
                return (
                  <div key={f.key} className="space-y-1 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium text-ink">{f.label}</span>
                      <span className="font-mono font-semibold text-terracotta">
                        {pct}%
                      </span>
                    </div>
                    <div className="h-1.5 w-full overflow-hidden rounded-full bg-borderSubtle">
                      <div
                        className="h-full rounded-full bg-terracotta"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                    <p className="text-[11px] text-inkMuted">{f.detail}</p>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Outbound Booking Deep Links */}
        <div className="flex flex-wrap items-center justify-between gap-2 pt-1 border-t border-borderSubtle/70">
          <div className="flex flex-wrap items-center gap-2">
            <a
              href={option.deep_link}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigoDeep px-3.5 py-2 text-xs font-semibold text-white dark:text-canvas hover:opacity-90 transition-opacity"
            >
              {option.booking_label}
              <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
            </a>

            {option.secondary_link && option.secondary_label && (
              <a
                href={option.secondary_link}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-surface px-3.5 py-2 text-xs font-semibold text-ink hover:bg-mutedSurface transition-colors"
              >
                {option.secondary_label}
                <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
              </a>
            )}
          </div>

          <span className="text-[11px] text-inkMuted">
            Opens official site in a new tab (search your dates there) · Fares are estimates
          </span>
        </div>
      </CardContent>
    </Card>
  );
}
