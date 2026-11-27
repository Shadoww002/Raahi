"use client";

import * as React from "react";
import Link from "next/link";
import {
  BedDouble,
  Compass,
  Info,
  Landmark,
  ShieldAlert,
  SlidersHorizontal,
  Sparkles,
  Utensils,
} from "lucide-react";

import { PlaceCard } from "@/components/places/PlaceCard";
import { PlaceDetailDialog } from "@/components/places/PlaceDetailDialog";
import { Badge } from "@/components/ui/Badge";
import { SkeletonGrid } from "@/components/ui/SkeletonCard";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Card";
import { FadeInUp } from "@/components/ui/MotionPrimitives";
import { fetchAnchorStops, getProfile, postRecommendations } from "@/lib/api";
import {
  DIET_OPTIONS,
  STAY_TIER_OPTIONS,
  type DietPreference,
  type Place,
  type PlaceCategory,
  type RecommendationResponse,
  type SavedTripProfile,
  type ScoredPlace,
  type StayTierPref,
  type TripProfileInput,
} from "@/lib/types";
import { cn } from "@/lib/utils";

const CATEGORY_TABS: {
  value: PlaceCategory;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  subtitle: string;
}[] = [
  {
    value: "attraction",
    label: "Attractions",
    icon: Landmark,
    subtitle: "Forts, palaces, temples, viewpoints & bazaars ranked for your vibes.",
  },
  {
    value: "stay",
    label: "Stays",
    icon: BedDouble,
    subtitle: "Hostels to heritage havelis with distance to Jaipur landmarks.",
  },
  {
    value: "food",
    label: "Food",
    icon: Utensils,
    subtitle: "Street snacks, cafes & Rajasthani dining filtered by diet and proximity.",
  },
  {
    value: "tip",
    label: "Don't-Miss & Tips",
    icon: Info,
    subtitle: "Curated hidden gems, crowd windows, etiquette & scam warnings.",
  },
];

const DEMO_PERSONAS: { id: string; label: string; profile: TripProfileInput }[] = [
  {
    id: "family_senior",
    label: "Family + Seniors (Mid, Veg)",
    profile: {
      city_id: "jaipur",
      traveler_name: "Demo: Family",
      duration_days: 3,
      group_type: "family",
      group_size: 4,
      has_seniors: true,
      has_kids: false,
      budget_tier: "mid",
      total_budget_inr: null,
      daily_budget_inr: 12000,
      vibes: ["spiritual", "heritage"],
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
    label: "Solo Backpacker (Hostel, Budget)",
    profile: {
      city_id: "jaipur",
      traveler_name: "Demo: Solo",
      duration_days: 2,
      group_type: "solo",
      group_size: 1,
      has_seniors: false,
      has_kids: false,
      budget_tier: "budget",
      total_budget_inr: 4500,
      daily_budget_inr: 2250,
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
    label: "Friends Luxury & Nightlife",
    profile: {
      city_id: "jaipur",
      traveler_name: "Demo: Group",
      duration_days: 4,
      group_type: "group",
      group_size: 4,
      has_seniors: false,
      has_kids: false,
      budget_tier: "luxury",
      total_budget_inr: 120000,
      daily_budget_inr: 30000,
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

export function ExploreView({ initialProfileId }: { initialProfileId?: string }) {
  const [category, setCategory] = React.useState<PlaceCategory>("attraction");
  const [savedProfile, setSavedProfile] = React.useState<SavedTripProfile | null>(null);
  const [personaId, setPersonaId] = React.useState<string>("saved");

  const [anchors, setAnchors] = React.useState<Place[]>([]);
  const [anchorPlaceId, setAnchorPlaceId] = React.useState<string>("");
  const [dietFilter, setDietFilter] = React.useState<DietPreference | "">("");
  const [stayTierFilter, setStayTierFilter] = React.useState<StayTierPref | "">("");
  const [demoMode, setDemoMode] = React.useState(false);

  const [response, setResponse] = React.useState<RecommendationResponse | null>(null);
  const [selectedScored, setSelectedScored] = React.useState<ScoredPlace | null>(null);
  const [isLoading, setIsLoading] = React.useState(true);
  const [errorMsg, setErrorMsg] = React.useState<string | null>(null);

  React.useEffect(() => {
    let active = true;
    fetchAnchorStops("jaipur", 8)
      .then((list) => {
        if (active) setAnchors(list);
      })
      .catch(() => {});

    const targetId =
      initialProfileId ||
      (typeof window !== "undefined" ? window.localStorage.getItem(STORAGE_KEY) : null);

    if (targetId) {
      getProfile(targetId)
        .then((prof) => {
          if (!active) return;
          setSavedProfile(prof);
          setPersonaId("saved");
        })
        .catch(() => {
          if (active) setPersonaId("family_senior");
        });
    } else {
      setPersonaId("family_senior");
    }

    return () => {
      active = false;
    };
  }, [initialProfileId]);

  React.useEffect(() => {
    let active = true;
    setIsLoading(true);
    setErrorMsg(null);

    const activeDemo = DEMO_PERSONAS.find((p) => p.id === personaId);
    const useSaved = personaId === "saved" && savedProfile !== null;

    if (!useSaved && !activeDemo) {
      return;
    }

    postRecommendations({
      city_id: "jaipur",
      profile_id: useSaved ? savedProfile.profile_id : null,
      profile: useSaved ? null : activeDemo!.profile,
      category,
      anchor_place_id: anchorPlaceId || null,
      diet_filter: category === "food" && dietFilter ? dietFilter : null,
      stay_tier_filter: category === "stay" && stayTierFilter ? stayTierFilter : null,
      demo_mode: demoMode,
      limit: 12,
    })
      .then((res) => {
        if (active) setResponse(res);
      })
      .catch((err) => {
        if (active) {
          setErrorMsg(
            err instanceof Error
              ? err.message
              : "Could not load recommendations from Raahi API."
          );
        }
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });

    return () => {
      active = false;
    };
  }, [category, personaId, savedProfile, anchorPlaceId, dietFilter, stayTierFilter, demoMode]);

  const activeTabMeta = CATEGORY_TABS.find((t) => t.value === category)!;

  return (
    <div className="space-y-6">
      <FadeInUp>
        <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <Badge variant="terracotta">
              <Sparkles className="h-3 w-3" aria-hidden="true" />
              Unified Recommender
            </Badge>
            <h1 className="mt-2 font-display text-3xl sm:text-4xl font-bold text-ink">
              Personalized Jaipur Picks
            </h1>
            <p className="mt-1 text-sm sm:text-base text-inkMuted">
              One weighted scoring engine across Attractions, Stays, Food, and Don&apos;t-Miss Tips — every pick shows its real score factors.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 self-start sm:self-auto">
            <Link
              href={
                personaId === "saved" && savedProfile
                  ? `/plan?profile_id=${encodeURIComponent(savedProfile.profile_id)}`
                  : "/plan"
              }
              className="inline-flex items-center gap-1.5 rounded-xl bg-terracotta px-4 py-2 text-xs font-semibold text-white hover:bg-terracotta-hover transition-colors shadow-sm"
            >
              Generate Day-by-Day Plan →
            </Link>
            <Link
              href="/"
              className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-surface px-4 py-2 text-xs font-semibold text-ink hover:bg-mutedSurface transition-colors"
            >
              <Compass className="h-4 w-4 text-terracotta" aria-hidden="true" />
              Edit Trip Profile
            </Link>
          </div>
        </div>
      </FadeInUp>

      {/* Sample Persona Banner when no saved profile exists */}
      {!savedProfile && (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-gold/40 bg-gold/10 px-4 py-3 text-xs sm:text-sm text-ink"
        >
          <span>
            <strong className="font-semibold">Viewing sample traveler persona.</strong>{" "}
            Complete quick onboarding so Raahi scores Jaipur specifically for your group, vibes &amp; budget.
          </span>
          <Link
            href="/"
            className="inline-flex items-center gap-1 rounded-xl bg-terracotta px-3 py-1.5 text-xs font-semibold text-white hover:bg-terracotta-hover transition-colors shrink-0"
          >
            Personalize Profile →
          </Link>
        </div>
      )}

      {/* Profile / Persona Switcher & Demo Mode Bar */}
      <Card>
        <CardHeader className="pb-3">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div>
              <CardTitle className="text-base flex items-center gap-2">
                <SlidersHorizontal className="h-4 w-4 text-terracotta" aria-hidden="true" />
                Active Scoring Profile
              </CardTitle>
              <CardDescription>
                Switch between your saved trip profile and contrasting sample personas to see rankings and explanations adapt live.
              </CardDescription>
            </div>

            <label className="inline-flex items-center gap-2 rounded-xl border border-borderSubtle bg-canvas px-3 py-2 text-xs font-medium text-ink cursor-pointer self-start">
              <input
                type="checkbox"
                checked={demoMode}
                onChange={(e) => setDemoMode(e.target.checked)}
                className="h-4 w-4 accent-terracotta rounded"
              />
              <ShieldAlert className="h-3.5 w-3.5 text-estimate" aria-hidden="true" />
              Demo Mode (de-prioritize unverified)
            </label>
          </div>
        </CardHeader>

        <CardContent className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {savedProfile && (
              <button
                type="button"
                onClick={() => setPersonaId("saved")}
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
            {DEMO_PERSONAS.map((persona) => (
              <button
                key={persona.id}
                type="button"
                onClick={() => setPersonaId(persona.id)}
                className={cn(
                  "rounded-xl border px-3.5 py-2 text-xs font-medium transition-colors",
                  personaId === persona.id
                    ? "border-terracotta bg-terracotta/10 text-terracotta font-semibold"
                    : "border-borderSubtle bg-canvas text-inkMuted hover:bg-mutedSurface hover:text-ink"
                )}
              >
                {persona.label}
              </button>
            ))}
          </div>

          {response && (
            <div className="flex flex-wrap items-center gap-2 rounded-xl bg-mutedSurface/60 px-3 py-2 text-[11px] text-inkMuted">
              <span className="font-semibold text-ink">Config Weights:</span>
              <span>Vibes {Math.round((response.weights_used.vibe_match ?? 0) * 100)}%</span>
              <span>· Budget {Math.round((response.weights_used.budget_fit ?? 0) * 100)}%</span>
              <span>· Group/Mobility {Math.round((response.weights_used.group_and_mobility ?? 0) * 100)}%</span>
              <span>· Style/Diet {Math.round((response.weights_used.diet_and_style ?? 0) * 100)}%</span>
              <span>· Distance {Math.round((response.weights_used.location_proximity ?? 0) * 100)}%</span>
              <span>· Richness {Math.round((response.weights_used.prominence_richness ?? 0) * 100)}%</span>
              <span>· Trust {Math.round((response.weights_used.data_trust ?? 0) * 100)}%</span>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Unified Category Tabs */}
      <div
        role="tablist"
        aria-label="Place categories"
        className="grid grid-cols-2 gap-2 sm:grid-cols-4"
      >
        {CATEGORY_TABS.map((tab) => {
          const Icon = tab.icon;
          const active = category === tab.value;
          return (
            <button
              key={tab.value}
              role="tab"
              aria-selected={active}
              type="button"
              onClick={() => setCategory(tab.value)}
              className={cn(
                "flex items-center justify-center gap-2 rounded-2xl border px-4 py-3 text-sm font-semibold transition-all",
                active
                  ? "border-terracotta bg-terracotta text-white shadow-sm"
                  : "border-borderSubtle bg-surface text-inkMuted hover:bg-mutedSurface hover:text-ink"
              )}
            >
              <Icon className="h-4 w-4" aria-hidden="true" />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      {/* View-specific contextual filters (still powered by ONE recommender) */}
      <div className="flex flex-col gap-3 rounded-2xl border border-borderSubtle bg-surface p-4 sm:flex-row sm:items-center sm:justify-between min-w-0">
        <p className="text-sm text-inkMuted min-w-0">{activeTabMeta.subtitle}</p>

        <div className="flex flex-col sm:flex-row sm:flex-wrap sm:items-center gap-2.5 w-full sm:w-auto min-w-0">
          {anchors.length > 0 && category !== "tip" && (
            <label className="flex items-center gap-1.5 text-xs font-medium text-inkMuted min-w-0 w-full sm:w-auto">
              <span className="shrink-0">Near:</span>
              <select
                aria-label="Distance anchor stop"
                value={anchorPlaceId}
                onChange={(e) => setAnchorPlaceId(e.target.value)}
                className="w-full sm:w-auto min-w-0 max-w-full rounded-xl border border-borderSubtle bg-canvas px-2.5 py-2 text-sm sm:text-xs text-ink"
              >
                <option value="">Jaipur city center</option>
                {anchors.map((a) => (
                  <option key={a.place_id} value={a.place_id}>
                    {a.name}
                  </option>
                ))}
              </select>
            </label>
          )}

          {category === "food" && (
            <label className="flex items-center gap-1.5 text-xs font-medium text-inkMuted min-w-0 w-full sm:w-auto">
              <span className="shrink-0">Diet:</span>
              <select
                aria-label="Food diet filter"
                value={dietFilter}
                onChange={(e) => setDietFilter(e.target.value as DietPreference | "")}
                className="w-full sm:w-auto min-w-0 max-w-full rounded-xl border border-borderSubtle bg-canvas px-2.5 py-2 text-sm sm:text-xs text-ink"
              >
                <option value="">From profile</option>
                {DIET_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </label>
          )}

          {category === "stay" && (
            <label className="flex items-center gap-1.5 text-xs font-medium text-inkMuted min-w-0 w-full sm:w-auto">
              <span className="shrink-0">Stay tier:</span>
              <select
                aria-label="Stay tier filter"
                value={stayTierFilter}
                onChange={(e) => setStayTierFilter(e.target.value as StayTierPref | "")}
                className="w-full sm:w-auto min-w-0 max-w-full rounded-xl border border-borderSubtle bg-canvas px-2.5 py-2 text-sm sm:text-xs text-ink"
              >
                <option value="">All tiers</option>
                {STAY_TIER_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </label>
          )}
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

      {isLoading ? (
        <SkeletonGrid count={6} />
      ) : response && response.results.length > 0 ? (
        <div className="space-y-3">
          <p className="text-xs text-inkMuted">
            Showing top <strong className="text-ink">{response.results.length}</strong>{" "}
            of {response.total_candidates} candidates · Anchor:{" "}
            <strong className="text-ink">{response.anchor_name}</strong>
          </p>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {response.results.map((scored) => (
              <PlaceCard
                key={scored.place.place_id}
                place={scored.place}
                whyThis={scored.why_this}
                score={scored.score}
                factors={scored.factors}
                distanceKm={scored.distance_km}
                anchorLabel={
                  anchorPlaceId ? response.anchor_name : undefined
                }
                demoMode={demoMode}
                onSelect={() => setSelectedScored(scored)}
              />
            ))}
          </div>
        </div>
      ) : (
        <Card>
          <CardContent className="py-10 text-center text-sm text-inkMuted">
            No matches found for the current filters. Try clearing your diet or stay tier filter.
          </CardContent>
        </Card>
      )}

      <PlaceDetailDialog
        place={selectedScored?.place ?? null}
        whyThis={selectedScored?.why_this}
        score={selectedScored?.score}
        factors={selectedScored?.factors}
        demoPenaltyApplied={selectedScored?.demo_penalty_applied}
        onClose={() => setSelectedScored(null)}
      />
    </div>
  );
}
