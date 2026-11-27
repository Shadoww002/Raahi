"use client";

import * as React from "react";
import Link from "next/link";
import {
  ArrowRight,
  Camera,
  CheckCircle2,
  Landmark,
  Minus,
  MoonStar,
  Palette,
  Plus,
  RotateCcw,
  ShoppingBag,
  Sparkles,
  Trees,
  Utensils,
  Wand2,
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
  bootstrapDemoTrip,
  fetchCityInfo,
  fetchPreviewPlaces,
  getProfile,
  parseProfileText,
  saveProfile,
  updateProfile,
} from "@/lib/api";
import {
  BUDGET_OPTIONS,
  DIET_OPTIONS,
  GROUP_OPTIONS,
  MOBILITY_OPTIONS,
  PACE_OPTIONS,
  SEASON_OPTIONS,
  STAY_TIER_OPTIONS,
  VIBE_OPTIONS,
  type BudgetTierPref,
  type CityInfo,
  type NLParseResponse,
  type Place,
  type SavedTripProfile,
  type TripProfileInput,
  type VibeTag,
} from "@/lib/types";
import { cn, formatInr } from "@/lib/utils";

const EXAMPLE_PROMPTS = [
  "3 days in Jaipur with parents, love forts and street food, relaxed pace, mid budget",
  "Solo weekend backpacking trip, hostels, photography and bazaars under ₹4,500",
  "2 nights romantic couple trip, heritage haveli, sunset views and cafes",
  "4 days family trip with kids and grandparents, wheelchair accessible temples, pure veg",
];

const DEFAULT_PROFILE: TripProfileInput = {
  city_id: "jaipur",
  traveler_name: "",
  duration_days: 3,
  group_type: "couple",
  group_size: 2,
  has_seniors: false,
  has_kids: false,
  budget_tier: "mid",
  total_budget_inr: null,
  daily_budget_inr: 7000,
  vibes: ["heritage", "food"],
  pace: "moderate",
  mobility: "moderate",
  diet: "any",
  stay_tier: "mid",
  season: "any",
  source_text: "",
  parser_mode: "manual",
};

const STORAGE_KEY = "raahi_active_profile_id";

const VIBE_ICON_MAP: Record<VibeTag, React.ComponentType<{ className?: string }>> = {
  heritage: Landmark,
  food: Utensils,
  shopping: ShoppingBag,
  spiritual: Sparkles,
  nature: Trees,
  photography: Camera,
  art_culture: Palette,
  nightlife: MoonStar,
};

export function OnboardingFlow() {
  const [nlText, setNlText] = React.useState("");
  const [profile, setProfile] = React.useState<TripProfileInput>(DEFAULT_PROFILE);
  const [parseResult, setParseResult] = React.useState<NLParseResponse | null>(null);
  const [savedProfile, setSavedProfile] = React.useState<SavedTripProfile | null>(null);
  const [showJsonPreview, setShowJsonPreview] = React.useState(false);

  const [cityInfo, setCityInfo] = React.useState<CityInfo | null>(null);
  const [previewPlaces, setPreviewPlaces] = React.useState<Place[]>([]);
  const [selectedPlace, setSelectedPlace] = React.useState<Place | null>(null);

  const [isParsing, setIsParsing] = React.useState(false);
  const [isSaving, setIsSaving] = React.useState(false);
  const [isBootstrappingDemo, setIsBootstrappingDemo] = React.useState(false);
  const [demoNotice, setDemoNotice] = React.useState<string | null>(null);
  const [errorMessage, setErrorMessage] = React.useState<string | null>(null);

  React.useEffect(() => {
    let active = true;
    fetchCityInfo("jaipur")
      .then((info) => {
        if (active) setCityInfo(info);
      })
      .catch(() => {
        // Non-blocking: onboarding still works if stats request hasn't completed
      });

    fetchPreviewPlaces("jaipur", "attraction", 3)
      .then((items) => {
        if (active) setPreviewPlaces(items);
      })
      .catch(() => {});

    const storedId =
      typeof window !== "undefined" ? window.localStorage.getItem(STORAGE_KEY) : null;
    if (storedId) {
      getProfile(storedId)
        .then((existing) => {
          if (!active) return;
          setSavedProfile(existing);
          const { profile_id: _id, created_at: _c, updated_at: _u, ...rest } = existing;
          setProfile(rest);
          if (rest.source_text) setNlText(rest.source_text);
        })
        .catch(() => {
          window.localStorage.removeItem(STORAGE_KEY);
        });
    }

    return () => {
      active = false;
    };
  }, []);

  const handleParse = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (nlText.trim().length < 3) {
      setErrorMessage("Write at least a few words describing your trip first.");
      return;
    }
    setErrorMessage(null);
    setIsParsing(true);
    try {
      const result = await parseProfileText(nlText.trim(), "jaipur");
      setParseResult(result);
      setProfile((prev) => ({
        ...result.profile,
        traveler_name: prev.traveler_name,
      }));
    } catch (err) {
      setErrorMessage(
        err instanceof Error
          ? `${err.message}. Check that the FastAPI backend is running on port 8000.`
          : "Could not parse your trip text."
      );
    } finally {
      setIsParsing(false);
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);
    setIsSaving(true);
    try {
      const saved = savedProfile
        ? await updateProfile(savedProfile.profile_id, profile)
        : await saveProfile(profile);
      setSavedProfile(saved);
      window.localStorage.setItem(STORAGE_KEY, saved.profile_id);
    } catch (err) {
      setErrorMessage(
        err instanceof Error
          ? `${err.message}. Check that the FastAPI backend is running on port 8000.`
          : "Could not save trip profile."
      );
    } finally {
      setIsSaving(false);
    }
  };

  const toggleVibe = (vibe: VibeTag) => {
    setProfile((prev) => {
      const exists = prev.vibes.includes(vibe);
      if (exists && prev.vibes.length === 1) {
        return prev; // Keep at least one vibe selected
      }
      const next = exists
        ? prev.vibes.filter((v) => v !== vibe)
        : [...prev.vibes, vibe];
      return { ...prev, vibes: next };
    });
  };

  const handleBudgetTierChange = (tier: BudgetTierPref) => {
    const preset = BUDGET_OPTIONS.find((b) => b.value === tier);
    const perPerson = preset?.dailyPerPerson ?? 3500;
    setProfile((prev) => ({
      ...prev,
      budget_tier: tier,
      daily_budget_inr: perPerson * prev.group_size,
      total_budget_inr: null,
      stay_tier:
        tier === "budget"
          ? prev.group_type === "solo"
            ? "hostel"
            : "budget"
          : tier === "luxury"
            ? "luxury"
            : "mid",
    }));
  };

  const handleStartFresh = () => {
    setSavedProfile(null);
    setParseResult(null);
    setNlText("");
    setProfile(DEFAULT_PROFILE);
    setDemoNotice(null);
    setErrorMessage(null);
    window.localStorage.removeItem(STORAGE_KEY);
    window.localStorage.removeItem("raahi_demo_mode");
    window.dispatchEvent(new Event("raahi-demo-changed"));
  };

  const handleLaunchDemoTrip = async () => {
    setErrorMessage(null);
    setDemoNotice(null);
    setIsBootstrappingDemo(true);
    try {
      const demo = await bootstrapDemoTrip("jaipur");
      setSavedProfile(demo.profile);
      const { profile_id: _id, created_at: _c, updated_at: _u, ...rest } = demo.profile;
      setProfile(rest);
      setNlText(rest.source_text);
      window.localStorage.setItem(STORAGE_KEY, demo.profile.profile_id);
      window.localStorage.setItem("raahi_demo_mode", "true");
      window.dispatchEvent(new Event("raahi-demo-changed"));
      setDemoNotice(demo.message);
    } catch (err) {
      setErrorMessage(
        err instanceof Error
          ? `${err.message}. Check that the FastAPI backend is running on port 8000.`
          : "Could not load sample demo trip."
      );
    } finally {
      setIsBootstrappingDemo(false);
    }
  };

  return (
    <div className="space-y-8">
      {/* Warm Padharo Hero */}
      <FadeInUp>
        <section className="relative overflow-hidden rounded-3xl border border-borderSubtle bg-surface p-5 sm:p-10 shadow-card">
          <div className="flex flex-col gap-6 sm:flex-row sm:items-center sm:justify-between">
            <div className="max-w-2xl">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="terracotta">Padharo!</Badge>
                {cityInfo && (
                  <Badge variant="gold">
                    {cityInfo.stats.total} Jaipur spots mapped (OSM)
                  </Badge>
                )}
              </div>

              <h1 className="mt-4 font-display text-3xl sm:text-5xl font-bold tracking-tight text-ink">
                Padharo! Let&apos;s shape your Jaipur journey.
              </h1>
              <p className="mt-3 text-base sm:text-lg text-inkMuted max-w-2xl">
                Describe your ideal trip in plain words or tune every detail below.
                You stay in control — we suggest, you decide.
              </p>

              <div className="mt-6 flex flex-wrap items-center gap-3">
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  isLoading={isBootstrappingDemo}
                  onClick={() => void handleLaunchDemoTrip()}
                >
                  <Sparkles className="h-4 w-4" aria-hidden="true" />
                  Launch Pre-Loaded Demo Trip (3-Day Jaipur)
                </Button>
                {demoNotice && (
                  <span role="status" className="text-xs font-semibold text-verified">
                    {demoNotice}
                  </span>
                )}
              </div>
            </div>

            <div className="hidden sm:flex shrink-0 items-center justify-center rounded-2xl border border-borderSubtle bg-[#f6f7f1] p-3.5 shadow-sm">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src="/logo.png"
                alt="Raahi — Jaipur Travel Companion"
                width={156}
                height={118}
                className="h-24 md:h-28 w-auto object-contain"
              />
            </div>
          </div>
        </section>
      </FadeInUp>

      {errorMessage && (
        <div
          role="alert"
          className="rounded-2xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger"
        >
          {errorMessage}
        </div>
      )}

      {/* 3-Step Onboarding Progress Indicator */}
      <nav aria-label="Onboarding progress" className="rounded-2xl border border-borderSubtle bg-surface p-3.5 sm:px-5 shadow-sm">
        <ol className="grid grid-cols-3 gap-2 text-xs">
          <li className="flex items-center gap-2">
            <span
              className={cn(
                "flex h-6 w-6 shrink-0 items-center justify-center rounded-full font-bold",
                parseResult || savedProfile
                  ? "bg-verified text-white"
                  : "bg-terracotta text-white"
              )}
            >
              {parseResult || savedProfile ? "✓" : "1"}
            </span>
            <span className="font-semibold text-ink truncate">Describe Trip</span>
          </li>
          <li className="flex items-center gap-2">
            <span
              className={cn(
                "flex h-6 w-6 shrink-0 items-center justify-center rounded-full font-bold",
                savedProfile
                  ? "bg-verified text-white"
                  : parseResult
                    ? "bg-terracotta text-white"
                    : "bg-mutedSurface text-inkMuted"
              )}
            >
              {savedProfile ? "✓" : "2"}
            </span>
            <span className={cn("truncate", savedProfile || parseResult ? "font-semibold text-ink" : "text-inkMuted")}>
              Fine-tune
            </span>
          </li>
          <li className="flex items-center gap-2">
            <span
              className={cn(
                "flex h-6 w-6 shrink-0 items-center justify-center rounded-full font-bold",
                savedProfile ? "bg-verified text-white" : "bg-mutedSurface text-inkMuted"
              )}
            >
              {savedProfile ? "✓" : "3"}
            </span>
            <span className={cn("truncate", savedProfile ? "font-semibold text-verified" : "text-inkMuted")}>
              Plan Ready
            </span>
          </li>
        </ol>
      </nav>

      {/* Step 1: Natural Language Input */}
      <FadeInUp delay={0.05}>
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <Sparkles className="h-5 w-5 text-terracotta" aria-hidden="true" />
                  1. Describe your trip (optional shortcut)
                </CardTitle>
                <CardDescription>
                  Write naturally — Raahi extracts duration, group, budget, vibes, and pace locally even without an AI key.
                </CardDescription>
              </div>
              {parseResult && (
                <Badge variant="verified">
                  {parseResult.parser_mode === "llm"
                    ? "Parsed with LLM"
                    : "Parsed locally · No API key needed"}
                </Badge>
              )}
            </div>
          </CardHeader>

          <CardContent>
            <form onSubmit={handleParse} className="space-y-4">
              <div>
                <label htmlFor="nl-trip-input" className="sr-only">
                  Describe your Jaipur trip preferences
                </label>
                <textarea
                  id="nl-trip-input"
                  rows={3}
                  value={nlText}
                  onChange={(e) => setNlText(e.target.value)}
                  placeholder="e.g., 3 days in Jaipur with parents, love forts and street food, relaxed pace, ₹18,000"
                  className="w-full min-w-0 rounded-xl border border-borderSubtle bg-canvas px-4 py-3 text-base sm:text-sm text-ink placeholder:text-inkMuted/70 focus:border-terracotta focus:outline-none"
                />
              </div>

              <div className="space-y-2">
                <span className="block text-xs font-medium text-inkMuted">Try an example prompt:</span>
                <div className="flex flex-wrap gap-2">
                  {EXAMPLE_PROMPTS.map((example) => (
                    <button
                      key={example}
                      type="button"
                      onClick={() => setNlText(example)}
                      className="rounded-xl border border-borderSubtle bg-mutedSurface/60 px-3 py-1.5 text-left text-xs text-inkMuted hover:border-terracotta/40 hover:text-ink transition-colors"
                    >
                      {example}
                    </button>
                  ))}
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3">
                <Button type="submit" isLoading={isParsing}>
                  <Wand2 className="h-4 w-4" aria-hidden="true" />
                  Understand My Trip
                </Button>

                {parseResult && (
                  <div className="text-xs text-inkMuted">
                    Detected{" "}
                    <strong className="text-ink">
                      {Math.round(parseResult.parse_confidence * 100)}%
                    </strong>{" "}
                    ({parseResult.matched_fields.join(", ") || "defaults"}).{" "}
                    {parseResult.defaulted_fields.length > 0 && (
                      <span>
                        Defaulted: {parseResult.defaulted_fields.join(", ")}.
                      </span>
                    )}
                  </div>
                )}
              </div>
            </form>
          </CardContent>
        </Card>
      </FadeInUp>

      {/* Step 2: Structured Control Form */}
      <FadeInUp delay={0.1}>
        <form onSubmit={handleSave}>
          <Card>
            <CardHeader>
              <CardTitle>2. Fine-tune your trip profile</CardTitle>
              <CardDescription>
                Every option below updates immediately and saves directly to your Raahi trip profile.
              </CardDescription>
            </CardHeader>

            <CardContent className="space-y-7">
              {/* Name & Duration */}
              <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
                <div className="min-w-0">
                  <label
                    htmlFor="traveler-name"
                    className="block text-sm font-medium text-ink"
                  >
                    Your name (optional)
                  </label>
                  <input
                    id="traveler-name"
                    type="text"
                    value={profile.traveler_name}
                    onChange={(e) =>
                      setProfile((p) => ({ ...p, traveler_name: e.target.value }))
                    }
                    placeholder="e.g., Sanjay"
                    className="mt-1.5 w-full min-w-0 rounded-xl border border-borderSubtle bg-canvas px-3.5 py-2.5 text-base sm:text-sm text-ink"
                  />
                </div>

                <div>
                  <span className="block text-sm font-medium text-ink">
                    Trip duration (days)
                  </span>
                  <div className="mt-1.5 flex items-center gap-3">
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      aria-label="Decrease trip days"
                      onClick={() =>
                        setProfile((p) => ({
                          ...p,
                          duration_days: Math.max(1, p.duration_days - 1),
                        }))
                      }
                    >
                      <Minus className="h-4 w-4" aria-hidden="true" />
                    </Button>
                    <span
                      data-testid="duration-value"
                      className="min-w-[5rem] text-center font-display text-xl font-semibold text-ink"
                    >
                      {profile.duration_days}{" "}
                      {profile.duration_days === 1 ? "day" : "days"}
                    </span>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      aria-label="Increase trip days"
                      onClick={() =>
                        setProfile((p) => ({
                          ...p,
                          duration_days: Math.min(14, p.duration_days + 1),
                        }))
                      }
                    >
                      <Plus className="h-4 w-4" aria-hidden="true" />
                    </Button>
                  </div>
                </div>
              </div>

              {/* Group Type & Composition */}
              <div className="space-y-3">
                <span className="block text-sm font-medium text-ink">
                  Who is traveling?
                </span>
                <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                  {GROUP_OPTIONS.map((opt) => {
                    const selected = profile.group_type === opt.value;
                    return (
                      <button
                        key={opt.value}
                        type="button"
                        aria-pressed={selected}
                        onClick={() =>
                          setProfile((p) => ({
                            ...p,
                            group_type: opt.value,
                            group_size:
                              opt.value === "solo"
                                ? 1
                                : opt.value === "couple"
                                  ? 2
                                  : Math.max(2, opt.defaultSize),
                          }))
                        }
                        className={cn(
                          "rounded-xl border px-3.5 py-2.5 text-sm font-medium transition-colors text-left",
                          selected
                            ? "border-terracotta bg-terracotta/10 text-terracotta"
                            : "border-borderSubtle bg-canvas text-ink hover:bg-mutedSurface/60"
                        )}
                      >
                        {opt.label}
                      </button>
                    );
                  })}
                </div>

                <div className="flex flex-wrap items-center gap-4 pt-1">
                  <label className="flex items-center gap-2 text-sm text-inkMuted">
                    <span>Travelers:</span>
                    <input
                      type="number"
                      min={1}
                      max={20}
                      value={profile.group_size}
                      onChange={(e) =>
                        setProfile((p) => ({
                          ...p,
                          group_size: Math.max(1, Math.min(20, Number(e.target.value) || 1)),
                        }))
                      }
                      className="w-16 rounded-lg border border-borderSubtle bg-canvas px-2 py-1 text-sm text-ink"
                    />
                  </label>

                  <label className="inline-flex items-center gap-2 text-sm text-ink cursor-pointer">
                    <input
                      type="checkbox"
                      checked={profile.has_seniors}
                      onChange={(e) =>
                        setProfile((p) => ({ ...p, has_seniors: e.target.checked }))
                      }
                      className="h-4 w-4 accent-terracotta rounded"
                    />
                    Seniors / parents in group
                  </label>

                  <label className="inline-flex items-center gap-2 text-sm text-ink cursor-pointer">
                    <input
                      type="checkbox"
                      checked={profile.has_kids}
                      onChange={(e) =>
                        setProfile((p) => ({ ...p, has_kids: e.target.checked }))
                      }
                      className="h-4 w-4 accent-terracotta rounded"
                    />
                    Traveling with kids
                  </label>
                </div>
              </div>

              {/* Budget */}
              <div className="space-y-3">
                <span className="block text-sm font-medium text-ink">
                  Budget comfort level
                </span>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                  {BUDGET_OPTIONS.map((opt) => {
                    const selected = profile.budget_tier === opt.value;
                    return (
                      <button
                        key={opt.value}
                        type="button"
                        aria-pressed={selected}
                        onClick={() => handleBudgetTierChange(opt.value)}
                        className={cn(
                          "rounded-xl border p-3.5 text-left transition-colors",
                          selected
                            ? "border-terracotta bg-terracotta/10"
                            : "border-borderSubtle bg-canvas hover:bg-mutedSurface/60"
                        )}
                      >
                        <div className="font-semibold text-sm text-ink">{opt.label}</div>
                        <div className="text-xs text-inkMuted mt-0.5">{opt.hint}</div>
                      </button>
                    );
                  })}
                </div>

                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 pt-1">
                  <label className="block text-xs font-medium text-inkMuted">
                    Daily group budget (INR)
                    <input
                      type="number"
                      min={500}
                      step={500}
                      value={profile.daily_budget_inr}
                      onChange={(e) =>
                        setProfile((p) => ({
                          ...p,
                          daily_budget_inr: Math.max(500, Number(e.target.value) || 500),
                        }))
                      }
                      className="mt-1 w-full rounded-xl border border-borderSubtle bg-canvas px-3 py-2 text-sm text-ink"
                    />
                  </label>

                  <label className="block text-xs font-medium text-inkMuted">
                    Optional total cap (INR)
                    <input
                      type="number"
                      min={500}
                      step={500}
                      placeholder="Auto from daily budget"
                      value={profile.total_budget_inr ?? ""}
                      onChange={(e) =>
                        setProfile((p) => ({
                          ...p,
                          total_budget_inr: e.target.value ? Number(e.target.value) : null,
                        }))
                      }
                      className="mt-1 w-full rounded-xl border border-borderSubtle bg-canvas px-3 py-2 text-sm text-ink"
                    />
                  </label>
                </div>
              </div>

              {/* Vibes */}
              <div className="space-y-3">
                <span className="block text-sm font-medium text-ink">
                  What vibes are you chasing? (select 1 or more)
                </span>
                <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                  {VIBE_OPTIONS.map((vibe) => {
                    const selected = profile.vibes.includes(vibe.value);
                    const VibeIcon = VIBE_ICON_MAP[vibe.value];
                    return (
                      <button
                        key={vibe.value}
                        type="button"
                        aria-pressed={selected}
                        onClick={() => toggleVibe(vibe.value)}
                        className={cn(
                          "rounded-xl border p-3 text-left transition-colors",
                          selected
                            ? "border-terracotta bg-terracotta/10 text-ink"
                            : "border-borderSubtle bg-canvas text-inkMuted hover:bg-mutedSurface/60 hover:text-ink"
                        )}
                      >
                        <div className="flex items-center gap-1.5 text-sm font-semibold">
                          <VibeIcon
                            className={cn(
                              "h-4 w-4 shrink-0",
                              selected ? "text-terracotta" : "text-inkMuted"
                            )}
                            aria-hidden="true"
                          />
                          <span>{vibe.label}</span>
                        </div>
                        <div className="text-[11px] opacity-80 mt-0.5">{vibe.hint}</div>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Pace, Mobility, Diet, Stay, Season */}
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                <div className="min-w-0">
                  <label htmlFor="pace-select" className="block text-sm font-medium text-ink">
                    Daily pace
                  </label>
                  <select
                    id="pace-select"
                    value={profile.pace}
                    onChange={(e) =>
                      setProfile((p) => ({
                        ...p,
                        pace: e.target.value as TripProfileInput["pace"],
                      }))
                    }
                    className="mt-1.5 w-full min-w-0 max-w-full rounded-xl border border-borderSubtle bg-canvas px-3 py-2.5 text-base sm:text-sm text-ink"
                  >
                    {PACE_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label} — {opt.hint}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="min-w-0">
                  <label htmlFor="mobility-select" className="block text-sm font-medium text-ink">
                    Mobility comfort
                  </label>
                  <select
                    id="mobility-select"
                    value={profile.mobility}
                    onChange={(e) =>
                      setProfile((p) => ({
                        ...p,
                        mobility: e.target.value as TripProfileInput["mobility"],
                      }))
                    }
                    className="mt-1.5 w-full min-w-0 max-w-full rounded-xl border border-borderSubtle bg-canvas px-3 py-2.5 text-base sm:text-sm text-ink"
                  >
                    {MOBILITY_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="min-w-0">
                  <label htmlFor="diet-select" className="block text-sm font-medium text-ink">
                    Food preference
                  </label>
                  <select
                    id="diet-select"
                    value={profile.diet}
                    onChange={(e) =>
                      setProfile((p) => ({
                        ...p,
                        diet: e.target.value as TripProfileInput["diet"],
                      }))
                    }
                    className="mt-1.5 w-full min-w-0 max-w-full rounded-xl border border-borderSubtle bg-canvas px-3 py-2.5 text-base sm:text-sm text-ink"
                  >
                    {DIET_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="min-w-0">
                  <label htmlFor="stay-select" className="block text-sm font-medium text-ink">
                    Preferred stay style
                  </label>
                  <select
                    id="stay-select"
                    value={profile.stay_tier}
                    onChange={(e) =>
                      setProfile((p) => ({
                        ...p,
                        stay_tier: e.target.value as TripProfileInput["stay_tier"],
                      }))
                    }
                    className="mt-1.5 w-full min-w-0 max-w-full rounded-xl border border-borderSubtle bg-canvas px-3 py-2.5 text-base sm:text-sm text-ink"
                  >
                    {STAY_TIER_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="min-w-0">
                  <label htmlFor="season-select" className="block text-sm font-medium text-ink">
                    Travel season
                  </label>
                  <select
                    id="season-select"
                    value={profile.season}
                    onChange={(e) =>
                      setProfile((p) => ({
                        ...p,
                        season: e.target.value as TripProfileInput["season"],
                      }))
                    }
                    className="mt-1.5 w-full min-w-0 max-w-full rounded-xl border border-borderSubtle bg-canvas px-3 py-2.5 text-base sm:text-sm text-ink"
                  >
                    {SEASON_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="pt-4 border-t border-borderSubtle space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <Button type="submit" size="lg" isLoading={isSaving}>
                    {savedProfile ? "Update Trip Profile" : "Save Trip Profile"}
                  </Button>

                  {savedProfile && (
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={handleStartFresh}
                    >
                      <RotateCcw className="h-4 w-4" aria-hidden="true" />
                      Start a new profile
                    </Button>
                  )}
                </div>
                <p className="text-xs text-inkMuted">
                  What happens next: Raahi scores Jaipur stays, dining &amp; sights for this profile, then builds your personalized day-by-day plan.
                </p>
              </div>
            </CardContent>
          </Card>
        </form>
      </FadeInUp>

      {/* Saved Confirmation Card */}
      {savedProfile && (
        <FadeInUp>
          <Card className="border-verified/40 bg-surface">
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <CardTitle className="flex items-center gap-2 text-verified">
                  <CheckCircle2 className="h-5 w-5" aria-hidden="true" />
                  Trip profile saved!
                </CardTitle>
                <Badge variant="indigo" className="capitalize">
                  {savedProfile.duration_days} days · {savedProfile.group_type}
                </Badge>
              </div>
              <CardDescription>
                Saved locally in Raahi. View your personalized day-by-day Jaipur itinerary or explore ranked picks below.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex flex-wrap gap-2 text-xs">
                <Badge variant="terracotta">
                  {savedProfile.duration_days} days · {savedProfile.group_type} (
                  {savedProfile.group_size})
                </Badge>
                <Badge variant="gold">
                  {formatInr(savedProfile.daily_budget_inr)}/day ({savedProfile.budget_tier})
                </Badge>
                <Badge variant="default">Pace: {savedProfile.pace}</Badge>
                <Badge variant="default">Stay: {savedProfile.stay_tier.replaceAll("_", " ")}</Badge>
                {savedProfile.vibes.map((v) => (
                  <Badge key={v} variant="indigo" className="capitalize">
                    {v.replaceAll("_", " ")}
                  </Badge>
                ))}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
                <div className="flex flex-wrap items-center gap-2.5">
                  <Link
                    href={`/plan?profile_id=${encodeURIComponent(savedProfile.profile_id)}`}
                    className="inline-flex items-center gap-2 rounded-xl bg-terracotta px-5 py-2.5 text-sm font-semibold text-white hover:bg-terracotta-hover transition-colors shadow-sm"
                  >
                    View My Itinerary
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                  <Link
                    href={`/explore?profile_id=${encodeURIComponent(savedProfile.profile_id)}`}
                    className="inline-flex items-center gap-2 rounded-xl border border-borderSubtle bg-surface px-4 py-2.5 text-sm font-semibold text-ink hover:bg-mutedSurface transition-colors"
                  >
                    Explore Ranked Picks
                  </Link>
                  <Link
                    href={`/transport?profile_id=${encodeURIComponent(savedProfile.profile_id)}`}
                    className="inline-flex items-center gap-2 rounded-xl border border-borderSubtle bg-surface px-4 py-2.5 text-sm font-semibold text-ink hover:bg-mutedSurface transition-colors"
                  >
                    Getting to Jaipur
                  </Link>
                  <Link
                    href={`/budget`}
                    className="inline-flex items-center gap-2 rounded-xl border border-borderSubtle bg-surface px-4 py-2.5 text-sm font-semibold text-ink hover:bg-mutedSurface transition-colors"
                  >
                    Budget Tracker
                  </Link>
                </div>

                <div className="flex items-center gap-3">
                  <span className="text-[11px] font-mono text-inkMuted">
                    Ref: {savedProfile.profile_id}
                  </span>
                  <button
                    type="button"
                    onClick={() => setShowJsonPreview((s) => !s)}
                    className="text-xs font-semibold text-terracotta hover:underline"
                  >
                    {showJsonPreview ? "Hide validated JSON" : "Inspect validated JSON"}
                  </button>
                </div>
              </div>
              {showJsonPreview && (
                <pre className="mt-2 w-full min-w-0 max-w-full overflow-x-auto rounded-xl bg-mutedSurface p-3 text-xs text-ink">
                  {JSON.stringify(savedProfile, null, 2)}
                </pre>
              )}
            </CardContent>
          </Card>
        </FadeInUp>
      )}

      {/* Live Preview Strip using canonical PlaceCard */}
      {previewPlaces.length > 0 && (
        <FadeInUp delay={0.15}>
          <section className="space-y-4">
            <div className="flex items-end justify-between gap-4">
              <div>
                <h2 className="font-display text-2xl font-bold text-ink">
                  Inside Raahi&apos;s Jaipur Data
                </h2>
                <p className="text-sm text-inkMuted">
                  Sample Jaipur highlights loaded live from SQLite with transparent source &amp; verification badges.
                </p>
              </div>
            </div>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
              {previewPlaces.map((place) => (
                <PlaceCard
                  key={place.place_id}
                  place={place}
                  onSelect={setSelectedPlace}
                />
              ))}
            </div>
          </section>
        </FadeInUp>
      )}

      <PlaceDetailDialog place={selectedPlace} onClose={() => setSelectedPlace(null)} />
    </div>
  );
}
