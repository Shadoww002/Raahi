"use client";

import * as React from "react";
import Link from "next/link";
import {
  ArrowRight,
  CalendarDays,
  Camera,
  CheckCircle2,
  Compass,
  Landmark,
  LogOut,
  Map as MapIcon,
  MapPin,
  Minus,
  MoonStar,
  Palette,
  Plus,
  RotateCcw,
  Search,
  ShieldAlert,
  ShieldCheck,
  ShoppingBag,
  Sparkles,
  TrainFront,
  Trees,
  UserCheck,
  Utensils,
  Wallet,
  Wand2,
  X,
} from "lucide-react";

import { GoogleSignInButton } from "@/components/auth/GoogleSignInButton";
import { MultiCityCircuitCard } from "@/components/onboarding/MultiCityCircuitCard";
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
  fetchTransportOrigins,
  getProfile,
  listSavedProfiles,
  logoutSession,
  parseProfileText,
  saveProfile,
  startGuestSession,
  updateProfile,
  warmBackend,
} from "@/lib/api";
import {
  ACTIVE_CITY_KEY,
  clearTravelerSession,
  getCityExamplePrompt,
  getCityLabel,
  getStoredTravelerSession,
  PLAN_STORAGE_KEY,
  PROFILE_STORAGE_KEY,
  setStoredTravelerSession,
  type TravelerAuthProvider,
  useActiveCityId,
  useCityCatalog,
} from "@/lib/city";
import { useActiveTrip } from "@/lib/tripContext";
import {
  BUDGET_OPTIONS,
  DIET_OPTIONS,
  GROUP_OPTIONS,
  MOBILITY_OPTIONS,
  PACE_OPTIONS,
  SEASON_OPTIONS,
  STAY_TIER_OPTIONS,
  VIBE_OPTIONS,
  type AuthenticatedTraveler,
  type BudgetTierPref,
  type CityInfo,
  type NLParseResponse,
  type Place,
  type SavedTripProfile,
  type TransportOriginSummary,
  type TripProfileInput,
  type VibeTag,
} from "@/lib/types";
import { cn, formatInr } from "@/lib/utils";

const EXAMPLE_PROMPTS = [
  "3 days in Udaipur with parents, lakeside ghats and vegetarian cafes, relaxed pace, mid budget",
  "Solo weekend backpacking in Jodhpur, hostels, fort photography and bazaars under ₹4,500",
  "3 days in Jaisalmer with friends, Golden Fort, havelis and Sam desert camp sunset",
  "4 days family trip with kids and grandparents, wheelchair accessible temples, pure veg",
];

const DEFAULT_PROFILE: TripProfileInput = {
  city_id: "jaipur",
  traveler_name: "",
  traveler_email: "",
  duration_days: 3,
  group_type: "couple",
  group_size: 2,
  has_seniors: false,
  has_kids: false,
  adults_count: 2,
  children_count: 0,
  seniors_count: 0,
  visitor_type: "indian",
  safety_priority: false,
  start_date: "",
  end_date: "",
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
  const cities = useCityCatalog();
  const [activeCityId, setActiveCityId] = useActiveCityId();
  const tripCtx = useActiveTrip();

  const [planningMode, setPlanningMode] = React.useState<"single" | "circuit">("single");
  const [signInName, setSignInName] = React.useState("");
  const [originCity, setOriginCity] = React.useState("");
  const [originSuggestions, setOriginSuggestions] = React.useState<TransportOriginSummary[]>([]);
  const [travelerLabel, setTravelerLabel] = React.useState("");
  const [travelerEmail, setTravelerEmail] = React.useState("");
  const [travelerProvider, setTravelerProvider] = React.useState<TravelerAuthProvider>("guest");
  const [recentProfiles, setRecentProfiles] = React.useState<SavedTripProfile[]>([]);
  const [citySearch, setCitySearch] = React.useState("");
  const [isChangingProfileCity, setIsChangingProfileCity] = React.useState(false);

  const [nlText, setNlText] = React.useState("");
  const [profile, setProfile] = React.useState<TripProfileInput>(DEFAULT_PROFILE);
  const [parseResult, setParseResult] = React.useState<NLParseResponse | null>(null);
  const [savedProfile, setSavedProfile] = React.useState<SavedTripProfile | null>(null);

  const [cityInfo, setCityInfo] = React.useState<CityInfo | null>(null);
  const [previewPlaces, setPreviewPlaces] = React.useState<Place[]>([]);
  const [selectedPlace, setSelectedPlace] = React.useState<Place | null>(null);

  const [isParsing, setIsParsing] = React.useState(false);
  const [isSaving, setIsSaving] = React.useState(false);
  const [isBootstrappingDemo, setIsBootstrappingDemo] = React.useState(false);
  const [demoNotice, setDemoNotice] = React.useState<string | null>(null);
  const [errorMessage, setErrorMessage] = React.useState<string | null>(null);

  const activeCityName = getCityLabel(profile.city_id || activeCityId, cities);
  const filteredCities = React.useMemo(() => {
    const q = citySearch.trim().toLowerCase();
    if (!q) return cities;
    return cities.filter(
      (c) =>
        c.display_name.toLowerCase().includes(q) ||
        c.city_id.toLowerCase().includes(q) ||
        (c.tagline ?? "").toLowerCase().includes(q)
    );
  }, [cities, citySearch]);

  React.useEffect(() => {
    let active = true;
    warmBackend();

    const session = getStoredTravelerSession();
    if (session.signedIn) {
      setTravelerLabel(session.name || "Guest");
      setTravelerEmail(session.contact || "");
      setTravelerProvider(session.authProvider);
      setOriginCity(session.originCity);
      setSignInName(session.name);
    }

    listSavedProfiles(6)
      .then((list) => {
        if (active && Array.isArray(list)) {
          setRecentProfiles(list);
        }
      })
      .catch(() => {});

    const storedId =
      typeof window !== "undefined" ? window.localStorage.getItem(PROFILE_STORAGE_KEY) : null;
    if (storedId) {
      getProfile(storedId)
        .then((existing) => {
          if (!active) return;
          setSavedProfile(existing);
          if (existing.traveler_name) {
            setTravelerLabel((prev) => prev || existing.traveler_name);
          }
          if (typeof window !== "undefined" && !window.localStorage.getItem(ACTIVE_CITY_KEY)) {
            setActiveCityId(existing.city_id);
          }
          const { profile_id: _id, created_at: _c, updated_at: _u, ...rest } = existing;
          setProfile({
            ...DEFAULT_PROFILE,
            ...rest,
          });
          if (rest.source_text) setNlText(rest.source_text);
        })
        .catch(() => {
          if (typeof window !== "undefined") {
            window.localStorage.removeItem(PROFILE_STORAGE_KEY);
          }
        });
    }

    return () => {
      active = false;
    };
  }, [setActiveCityId]);

  React.useEffect(() => {
    setProfile((prev) => (prev.city_id === activeCityId ? prev : { ...prev, city_id: activeCityId }));
  }, [activeCityId]);

  React.useEffect(() => {
    const cid = profile.city_id || activeCityId || "jaipur";
    let active = true;

    fetchCityInfo(cid)
      .then((info) => {
        if (active) setCityInfo(info);
      })
      .catch(() => {});

    fetchPreviewPlaces(cid, "attraction", 3)
      .then((items) => {
        if (active) setPreviewPlaces(items);
      })
      .catch(() => {});

    fetchTransportOrigins(cid)
      .then((res) => {
        if (active && Array.isArray(res?.origins)) {
          setOriginSuggestions(res.origins);
        }
      })
      .catch(() => {});

    return () => {
      active = false;
    };
  }, [profile.city_id, activeCityId]);

  const handleSelectCity = (nextCityId: string) => {
    setActiveCityId(nextCityId);
    setDemoNotice(null);
    setProfile((prev) => ({ ...prev, city_id: nextCityId }));
  };

  const persistProfileSafely = async (
    payload: TripProfileInput,
    existingId?: string | null
  ): Promise<SavedTripProfile> => {
    const normalized: TripProfileInput = {
      ...payload,
      duration_days: Math.max(1, Math.min(14, Math.round(payload.duration_days || 1))),
      group_size: Math.max(1, Math.min(20, Math.round(payload.group_size || 1))),
      daily_budget_inr: Math.max(
        500,
        Math.min(1_000_000, Math.round(payload.daily_budget_inr || 500))
      ),
      total_budget_inr:
        payload.total_budget_inr != null
          ? Math.max(500, Math.min(5_000_000, Math.round(payload.total_budget_inr)))
          : null,
      end_date:
        payload.start_date && payload.end_date && payload.end_date < payload.start_date
          ? payload.start_date
          : payload.end_date,
    };

    if (existingId) {
      try {
        return await updateProfile(existingId, normalized);
      } catch (err) {
        const msg = err instanceof Error ? err.message.toLowerCase() : "";
        // Render free-tier restarts can evict ephemeral SQLite rows -> create a fresh row transparently.
        if (msg.includes("profile not found") || msg.includes("(404)")) {
          return await saveProfile(normalized);
        }
        throw err;
      }
    }
    return await saveProfile(normalized);
  };

  const handleChangeProfileCity = async (nextCityId: string) => {
    setActiveCityId(nextCityId);
    setDemoNotice(null);
    setErrorMessage(null);
    setProfile((prev) => ({ ...prev, city_id: nextCityId }));
    if (!savedProfile) return;

    setIsChangingProfileCity(true);
    try {
      const { profile_id: _id, created_at: _c, updated_at: _u, ...currentFields } = savedProfile;
      const updatedPayload: TripProfileInput = {
        ...currentFields,
        ...profile,
        city_id: nextCityId,
      };
      const updated = await persistProfileSafely(updatedPayload, savedProfile.profile_id);
      setSavedProfile(updated);
      const { profile_id: _id2, created_at: _c2, updated_at: _u2, ...rest } = updated;
      setProfile({ ...DEFAULT_PROFILE, ...rest });
      window.localStorage.setItem(PROFILE_STORAGE_KEY, updated.profile_id);
      window.localStorage.removeItem(PLAN_STORAGE_KEY);
      window.dispatchEvent(new Event("raahi-trip-changed"));
      setDemoNotice(
        `Profile switched to ${getCityLabel(nextCityId, cities)} — your itinerary, map, transport & budget will now use ${getCityLabel(nextCityId, cities)}.`
      );
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Could not switch city on saved profile.";
      const isNetwork = /failed to fetch|network|\(50[234]\)/i.test(msg);
      setErrorMessage(isNetwork ? `${msg}. Check that the backend API is running.` : msg);
    } finally {
      setIsChangingProfileCity(false);
    }
  };

  const handleGuestSessionUpdate = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    const display = signInName.trim() || "Guest";
    const provider: TravelerAuthProvider = signInName.trim() ? "name" : "guest";
    setStoredTravelerSession(display, travelerEmail, {
      authProvider: provider,
      originCity: originCity.trim(),
    });
    setTravelerLabel(display);
    setTravelerProvider(provider);
    setProfile((prev) => ({
      ...prev,
      traveler_name: signInName.trim() || prev.traveler_name,
    }));
    await startGuestSession(display, originCity.trim()).catch(() => null);
  };

  const handleGoogleSuccess = (user: AuthenticatedTraveler) => {
    const display = user.name || user.email || "Traveler";
    setStoredTravelerSession(display, user.email, {
      authProvider: "google",
      avatarUrl: user.picture,
      originCity: originCity.trim(),
    });
    setTravelerLabel(display);
    setTravelerEmail(user.email);
    setTravelerProvider("google");
    setSignInName(user.name);
    setProfile((prev) => ({
      ...prev,
      traveler_name: user.name || prev.traveler_name,
      traveler_email: user.email || prev.traveler_email,
    }));
    void listSavedProfiles(6)
      .then((list) => {
        if (Array.isArray(list)) setRecentProfiles(list);
      })
      .catch(() => {});
  };

  const handleResumeSavedProfile = (existing: SavedTripProfile) => {
    const display = existing.traveler_name || "Traveler";
    setStoredTravelerSession(display, existing.traveler_email || "", {
      authProvider: travelerProvider,
      originCity: originCity.trim(),
    });
    window.localStorage.setItem(PROFILE_STORAGE_KEY, existing.profile_id);
    setActiveCityId(existing.city_id);
    setSavedProfile(existing);
    setTravelerLabel(display);
    const { profile_id: _id, created_at: _c, updated_at: _u, ...rest } = existing;
    setProfile({ ...DEFAULT_PROFILE, ...rest });
    setNlText(rest.source_text || "");
    setErrorMessage(null);
  };

  const handleSignOut = () => {
    void logoutSession();
    clearTravelerSession();
    setTravelerLabel("");
    setTravelerEmail("");
    setTravelerProvider("guest");
    setOriginCity("");
    setSignInName("");
    setSavedProfile(null);
    setParseResult(null);
    setDemoNotice(null);
    setErrorMessage(null);
    setRecentProfiles([]);
    setProfile({ ...DEFAULT_PROFILE, city_id: activeCityId || "jaipur" });
  };

  const handleParse = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (nlText.trim().length < 3) {
      setErrorMessage("Write at least a few words describing your trip first.");
      return;
    }
    setErrorMessage(null);
    setIsParsing(true);
    try {
      const targetCity = profile.city_id || activeCityId || "jaipur";
      const result = await parseProfileText(nlText.trim(), targetCity);
      setParseResult(result);
      setActiveCityId(result.profile.city_id);
      setProfile((prev) => ({
        ...DEFAULT_PROFILE,
        ...result.profile,
        traveler_name: prev.traveler_name || signInName.trim(),
        traveler_email: prev.traveler_email || travelerEmail,
      }));
    } catch (err) {
      setErrorMessage(
        err instanceof Error
          ? `${err.message}. Check that the backend API is running.`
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
      const targetCity = profile.city_id || activeCityId || "jaipur";
      const payload: TripProfileInput = {
        ...profile,
        city_id: targetCity,
        traveler_name: profile.traveler_name || signInName.trim() || "Guest",
        traveler_email: profile.traveler_email || travelerEmail,
      };
      const saved = await persistProfileSafely(payload, savedProfile?.profile_id);
      setSavedProfile(saved);
      setActiveCityId(saved.city_id);
      setStoredTravelerSession(saved.traveler_name || "Guest", saved.traveler_email || "", {
        authProvider: travelerProvider,
        originCity: originCity.trim(),
      });
      setTravelerLabel(saved.traveler_name || "Guest");
      window.localStorage.setItem(PROFILE_STORAGE_KEY, saved.profile_id);
      window.localStorage.removeItem(PLAN_STORAGE_KEY);
      window.dispatchEvent(new Event("raahi-trip-changed"));
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Could not save trip profile.";
      const isNetwork = /failed to fetch|network|\(50[234]\)/i.test(msg);
      setErrorMessage(isNetwork ? `${msg}. Check that the backend API is running.` : msg);
    } finally {
      setIsSaving(false);
    }
  };

  const scaleBudgetForGroupSize = (prev: TripProfileInput, nextTotal: number): number => {
    const prevSize = Math.max(1, prev.group_size || 1);
    const presetPerPerson =
      BUDGET_OPTIONS.find((b) => b.value === prev.budget_tier)?.dailyPerPerson ?? 3500;
    const rawDaily =
      prev.daily_budget_inr === presetPerPerson * prevSize
        ? presetPerPerson * nextTotal
        : Math.round((prev.daily_budget_inr / prevSize) * nextTotal);
    return Math.max(500, Math.min(1_000_000, rawDaily));
  };

  const applyDurationDays = (prev: TripProfileInput, targetDays: number): TripProfileInput => {
    const clampedDays = Math.max(1, Math.min(14, targetDays));
    const next: TripProfileInput = { ...prev, duration_days: clampedDays };
    if (prev.start_date && prev.end_date) {
      const start = new Date(`${prev.start_date}T00:00:00`);
      if (!Number.isNaN(start.getTime())) {
        start.setDate(start.getDate() + clampedDays - 1);
        next.end_date = start.toISOString().slice(0, 10);
      }
    }
    if (prev.total_budget_inr != null && prev.total_budget_inr >= 500) {
      next.daily_budget_inr = Math.max(
        500,
        Math.min(1_000_000, Math.round(prev.total_budget_inr / clampedDays))
      );
    }
    return next;
  };

  const updateMemberCounts = (nextAdults: number, nextKids: number, nextSeniors: number) => {
    const a = Math.max(0, Math.min(16, nextAdults));
    const k = Math.max(0, Math.min(10, nextKids));
    const s = Math.max(0, Math.min(10, nextSeniors));
    const total = Math.max(1, Math.min(20, a + k + s));
    setProfile((p) => ({
      ...p,
      adults_count: a,
      children_count: k,
      seniors_count: s,
      has_kids: k > 0,
      has_seniors: s > 0,
      group_size: total,
      daily_budget_inr:
        p.total_budget_inr != null ? p.daily_budget_inr : scaleBudgetForGroupSize(p, total),
      group_type:
        k > 0 || s > 0
          ? "family"
          : total === 1
            ? "solo"
            : total === 2
              ? "couple"
              : "group",
    }));
  };

  const handleDateChange = (field: "start_date" | "end_date", value: string) => {
    setProfile((p) => {
      const next: TripProfileInput = { ...p, [field]: value };
      if (next.start_date && next.end_date) {
        const d1 = new Date(`${next.start_date}T00:00:00`);
        const d2 = new Date(`${next.end_date}T00:00:00`);
        if (next.end_date < next.start_date) {
          next.end_date = next.start_date;
          next.duration_days = 1;
        } else {
          const diffDays = Math.round((d2.getTime() - d1.getTime()) / 86_400_000) + 1;
          if (Number.isFinite(diffDays) && diffDays >= 1) {
            const clampedDays = Math.min(14, diffDays);
            next.duration_days = clampedDays;
            if (diffDays > 14 && !Number.isNaN(d1.getTime())) {
              const cappedEnd = new Date(d1.getTime());
              cappedEnd.setDate(cappedEnd.getDate() + 13);
              next.end_date = cappedEnd.toISOString().slice(0, 10);
            }
          }
        }
        if (next.total_budget_inr != null && next.total_budget_inr >= 500) {
          next.daily_budget_inr = Math.max(
            500,
            Math.min(1_000_000, Math.round(next.total_budget_inr / Math.max(1, next.duration_days)))
          );
        }
      }
      return next;
    });
  };

  const toggleVibe = (vibe: VibeTag) => {
    setProfile((prev) => {
      const exists = prev.vibes.includes(vibe);
      if (exists && prev.vibes.length === 1) return prev;
      const next = exists ? prev.vibes.filter((v) => v !== vibe) : [...prev.vibes, vibe];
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
    const currentCity = profile.city_id || activeCityId || "jaipur";
    setSavedProfile(null);
    setParseResult(null);
    setNlText("");
    setProfile({
      ...DEFAULT_PROFILE,
      city_id: currentCity,
      traveler_name: travelerLabel && travelerLabel !== "Guest" ? travelerLabel : "",
    });
    setDemoNotice(null);
    setErrorMessage(null);
    window.localStorage.removeItem(PROFILE_STORAGE_KEY);
    window.localStorage.removeItem(PLAN_STORAGE_KEY);
    window.localStorage.removeItem("raahi_demo_mode");
    window.dispatchEvent(new Event("raahi-demo-changed"));
    window.dispatchEvent(new Event("raahi-trip-changed"));
  };

  const handleLaunchDemoTrip = async (cityOverride?: string) => {
    const targetCity = cityOverride || profile.city_id || activeCityId || "jaipur";
    setErrorMessage(null);
    setDemoNotice(null);
    setIsBootstrappingDemo(true);
    try {
      const demo = await bootstrapDemoTrip(targetCity);
      const display = demo.profile.traveler_name || "Demo Traveler";
      setStoredTravelerSession(display, "");
      setTravelerLabel(display);
      setActiveCityId(demo.city_id);
      setSavedProfile(demo.profile);
      const { profile_id: _id, created_at: _c, updated_at: _u, ...rest } = demo.profile;
      setProfile({ ...DEFAULT_PROFILE, ...rest });
      setNlText(rest.source_text);
      window.localStorage.setItem(PROFILE_STORAGE_KEY, demo.profile.profile_id);
      if (demo.plan?.plan_id) {
        window.localStorage.setItem(PLAN_STORAGE_KEY, demo.plan.plan_id);
      }
      window.localStorage.setItem("raahi_demo_mode", "true");
      window.dispatchEvent(new Event("raahi-demo-changed"));
      window.dispatchEvent(new Event("raahi-trip-changed"));
      const cleanedMsg = (demo.message || `3-day ${activeCityName} sample trip is ready.`)
        .replace(/\s*\(plan_[^)]+\)/i, "")
        .replace(/\s*with verified schedule\.?/i, "")
        .trim();
      setDemoNotice(cleanedMsg || `3-day ${activeCityName} sample trip is ready.`);
    } catch (err) {
      setErrorMessage(
        err instanceof Error
          ? `${err.message}. Check that the backend API is running.`
          : "Could not load sample demo trip."
      );
    } finally {
      setIsBootstrappingDemo(false);
    }
  };

  const adultsVal = profile.adults_count ?? Math.max(0, profile.group_size - (profile.children_count ?? 0) - (profile.seniors_count ?? 0));
  const kidsVal = profile.children_count ?? (profile.has_kids ? 1 : 0);
  const seniorsVal = profile.seniors_count ?? (profile.has_seniors ? 1 : 0);

  return (
    <div className="space-y-8">
      {/* Warm Value-First Hero */}
      <FadeInUp>
        <section className="relative overflow-hidden rounded-3xl border border-borderSubtle bg-surface p-5 sm:p-10 shadow-card">
          <div className="flex flex-col gap-6 sm:flex-row sm:items-center sm:justify-between">
            <div className="max-w-2xl">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="terracotta">Padharo!</Badge>
                <Badge variant="indigo">5 Rajasthan Cities</Badge>
                {cityInfo?.stats && (
                  <Badge variant="gold">
                    {cityInfo.stats.total} {activeCityName} places indexed
                  </Badge>
                )}
              </div>

              <h1 className="mt-4 font-display text-3xl sm:text-5xl font-bold tracking-tight text-ink">
                Padharo! Your Rajasthan trip, sorted.
              </h1>
              <p className="mt-3 text-base sm:text-lg text-inkMuted max-w-2xl">
                Tell Raahi your dates, budget, and travel group — get a realistic, editable{" "}
                {activeCityName} itinerary, animated route map, transport options, safety alerts, and offline tracking.
              </p>

              <div className="mt-6 flex flex-col sm:flex-row sm:flex-wrap sm:items-center gap-2.5 sm:gap-3">
                <a
                  href="#plan-builder"
                  className="inline-flex min-h-11 w-full sm:w-auto items-center justify-center gap-2 rounded-xl bg-terracotta px-5 py-2.5 text-sm font-semibold text-white hover:bg-terracotta-hover transition-colors shadow-sm"
                >
                  Start Planning
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </a>

                <Button
                  type="button"
                  variant="outline"
                  size="md"
                  isLoading={isBootstrappingDemo}
                  onClick={() => void handleLaunchDemoTrip()}
                  className="w-full sm:w-auto border-terracotta/35 bg-terracotta/5 text-terracotta hover:bg-terracotta/10 font-semibold"
                >
                  <Sparkles className="h-4 w-4 shrink-0" aria-hidden="true" />
                  Try 3-Day {activeCityName} Sample
                </Button>
              </div>

              {demoNotice && (
                <div
                  role="status"
                  className="mt-3 inline-flex max-w-full items-center gap-2 rounded-xl border border-verified/35 bg-verified/10 px-3.5 py-2 text-xs font-medium text-verified"
                >
                  <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  <span>{demoNotice}</span>
                </div>
              )}
            </div>

            <div className="hidden sm:flex shrink-0 items-center justify-center rounded-2xl border border-borderSubtle bg-[#f6f7f1] p-3.5 shadow-sm">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src="/logo.png"
                alt="Raahi — Rajasthan Travel Companion"
                width={156}
                height={118}
                className="h-24 md:h-28 w-auto object-contain"
              />
            </div>
          </div>

          {/* How Raahi Works strip */}
          <div className="mt-6 grid grid-cols-1 gap-3 border-t border-borderSubtle pt-5 sm:grid-cols-3 text-xs">
            <div className="rounded-xl bg-mutedSurface/45 p-3">
              <strong className="font-semibold text-ink">1. Describe or Pick Preferences</strong>
              <p className="mt-0.5 text-inkMuted">Type naturally or tap vibes, dates, group mix, and visitor category.</p>
            </div>
            <div className="rounded-xl bg-mutedSurface/45 p-3">
              <strong className="font-semibold text-ink">2. Review &amp; Edit Real Routes</strong>
              <p className="mt-0.5 text-inkMuted">Lock favourites, reorder stops, check closures, or chat-edit anytime.</p>
            </div>
            <div className="rounded-xl bg-mutedSurface/45 p-3">
              <strong className="font-semibold text-ink">3. Travel Confidently &amp; Offline</strong>
              <p className="mt-0.5 text-inkMuted">Follow live &ldquo;What&apos;s next?&rdquo;, scam cautions, and offline expense logs.</p>
            </div>
          </div>
        </section>
      </FadeInUp>

      {/* Continue Existing Trip / Saved Trips Banner */}
      {(savedProfile || recentProfiles.length > 0 || tripCtx?.activePlanId) && (
        <div className="rounded-2xl border border-verified/35 bg-surface px-4 py-3.5 shadow-sm flex flex-wrap items-center justify-between gap-3 text-xs sm:text-sm">
          <div className="flex flex-wrap items-center gap-2">
            <UserCheck className="h-4 w-4 text-verified shrink-0" aria-hidden="true" />
            <span className="font-semibold text-ink">Continue your trip:</span>
            {savedProfile && (
              <Link
                href={`/plan?profile_id=${encodeURIComponent(savedProfile.profile_id)}`}
                className="inline-flex items-center gap-1.5 rounded-xl bg-terracotta/10 border border-terracotta/30 px-3 py-1 text-xs font-semibold text-terracotta hover:bg-terracotta/20"
              >
                <CalendarDays className="h-3.5 w-3.5" aria-hidden="true" />
                Open {getCityLabel(savedProfile.city_id, cities)} ({savedProfile.duration_days}d) →
              </Link>
            )}
            {recentProfiles.slice(0, 3).map((rp) => (
              <button
                key={rp.profile_id}
                type="button"
                onClick={() => handleResumeSavedProfile(rp)}
                className={cn(
                  "inline-flex items-center gap-1.5 rounded-xl border px-2.5 py-1 text-xs font-medium transition-colors",
                  savedProfile?.profile_id === rp.profile_id
                    ? "border-terracotta bg-terracotta/10 text-terracotta"
                    : "border-borderSubtle bg-mutedSurface/60 text-ink hover:border-terracotta/50"
                )}
              >
                <MapPin className="h-3 w-3 text-terracotta" aria-hidden="true" />
                {rp.traveler_name || "Guest"} · {getCityLabel(rp.city_id, cities)} ({rp.duration_days}d)
              </button>
            ))}
          </div>

          {travelerLabel && (
            <button
              type="button"
              onClick={handleSignOut}
              className="inline-flex max-w-full items-center gap-1 text-xs font-semibold text-inkMuted hover:text-ink min-w-0"
            >
              <LogOut className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <span className="truncate">Switch Traveller ({travelerLabel})</span>
            </button>
          )}
        </div>
      )}

      {errorMessage && (
        <div
          role="alert"
          className="rounded-2xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger"
        >
          {errorMessage}
        </div>
      )}

      {/* Optional Guest Details + Google Sign-In Bar */}
      <Card className="border-borderSubtle bg-surface">
        <CardContent className="pt-4 pb-4">
          <form onSubmit={(e) => void handleGuestSessionUpdate(e)} className="flex flex-col gap-3 lg:flex-row lg:items-end lg:justify-between">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3 flex-1">
              <label className="text-xs font-medium text-inkMuted">
                Traveler Name (Guest mode active)
                <input
                  id="signin-name"
                  type="text"
                  value={signInName}
                  onChange={(e) => {
                    setSignInName(e.target.value);
                    setProfile((p) => ({ ...p, traveler_name: e.target.value }));
                  }}
                  placeholder="e.g., Sanjay"
                  className="mt-1 w-full rounded-xl border border-borderSubtle bg-canvas px-3 py-2 text-sm text-ink"
                />
              </label>

              <label className="text-xs font-medium text-inkMuted">
                Travelling from where?
                <input
                  id="signin-origin"
                  type="text"
                  list="raahi-origin-suggestions"
                  value={originCity}
                  onChange={(e) => setOriginCity(e.target.value)}
                  placeholder="e.g., Delhi, Mumbai, Ahmedabad"
                  className="mt-1 w-full rounded-xl border border-borderSubtle bg-canvas px-3 py-2 text-sm text-ink"
                />
                <datalist id="raahi-origin-suggestions">
                  {(originSuggestions.length > 0
                    ? originSuggestions.map((o) => o.origin_name)
                    : ["Delhi", "Mumbai", "Ahmedabad", "Jaipur", "Bengaluru", "Kolkata"]
                  ).map((c) => (
                    <option key={c} value={c} />
                  ))}
                </datalist>
              </label>

              <div className="flex flex-wrap items-end gap-2 min-w-0">
                <Button type="submit" size="sm" variant="outline">
                  Save Guest Info
                </Button>
                <GoogleSignInButton
                  onSuccess={handleGoogleSuccess}
                  onError={(msg) => setErrorMessage(msg)}
                />
              </div>
            </div>
          </form>
        </CardContent>
      </Card>

      {/* Progress Stepper + Mode Switch */}
      <div id="plan-builder" className="space-y-4">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <nav
            aria-label="Onboarding progress"
            className="w-full md:flex-1 min-w-0 rounded-2xl border border-borderSubtle bg-surface p-3 sm:px-5 shadow-sm"
          >
            <ol className="grid grid-cols-3 gap-1.5 sm:gap-2 text-[11px] sm:text-xs">
              <li className="flex items-center gap-1.5 sm:gap-2 min-w-0">
                <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-verified font-bold text-white">
                  ✓
                </span>
                <span className="font-semibold text-ink truncate">Choose City</span>
              </li>
              <li className="flex items-center gap-1.5 sm:gap-2 min-w-0">
                <span
                  className={cn(
                    "flex h-6 w-6 shrink-0 items-center justify-center rounded-full font-bold",
                    savedProfile ? "bg-verified text-white" : "bg-terracotta text-white"
                  )}
                >
                  {savedProfile ? "✓" : "2"}
                </span>
                <span className="font-semibold text-ink truncate">Preferences</span>
              </li>
              <li className="flex items-center gap-1.5 sm:gap-2 min-w-0">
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

          <div
            className="grid w-full grid-cols-2 sm:inline-flex sm:w-auto rounded-2xl border border-borderSubtle bg-surface p-1 shadow-sm"
            role="tablist"
            aria-label="Trip scope"
          >
            <button
              type="button"
              role="tab"
              aria-selected={planningMode === "single"}
              onClick={() => setPlanningMode("single")}
              className={cn(
                "rounded-xl px-3.5 py-2 text-xs font-semibold transition-colors",
                planningMode === "single" ? "bg-terracotta text-white" : "text-inkMuted hover:text-ink"
              )}
            >
              Single City Trip
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={planningMode === "circuit"}
              onClick={() => setPlanningMode("circuit")}
              className={cn(
                "rounded-xl px-3.5 py-2 text-xs font-semibold transition-colors",
                planningMode === "circuit" ? "bg-terracotta text-white" : "text-inkMuted hover:text-ink"
              )}
            >
              Multi-City Circuit
            </button>
          </div>
        </div>

        {planningMode === "circuit" ? (
          <MultiCityCircuitCard cities={cities} profile={profile} />
        ) : (
          <>
            {/* Step 1: Popular Rajasthan Destinations Search Picker */}
            <FadeInUp delay={0.03}>
              <Card>
                <CardHeader>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <CardTitle className="flex items-center gap-2">
                        <MapPin className="h-5 w-5 text-terracotta" aria-hidden="true" />
                        1. Choose your Rajasthan destination
                      </CardTitle>
                      <CardDescription>
                        Search or pick your city — every itinerary, how-to-reach route, map &amp; safety guide adapts.
                      </CardDescription>
                    </div>
                    <Badge variant="indigo">
                      {filteredCities.length} of {cities.length} cities
                    </Badge>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="relative">
                    <label htmlFor="city-search-input" className="sr-only">
                      Search Rajasthan city
                    </label>
                    <Search
                      className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-inkMuted"
                      aria-hidden="true"
                    />
                    <input
                      id="city-search-input"
                      type="search"
                      value={citySearch}
                      onChange={(e) => setCitySearch(e.target.value)}
                      placeholder="Search a city in Rajasthan (e.g., Udaipur, Lakes, Blue City, Desert)..."
                      className="w-full min-w-0 rounded-xl border border-borderSubtle bg-canvas pl-10 pr-10 py-2.5 text-base sm:text-sm text-ink placeholder:text-inkMuted/70 focus:border-terracotta focus:outline-none"
                    />
                    {citySearch && (
                      <button
                        type="button"
                        onClick={() => setCitySearch("")}
                        aria-label="Clear city search"
                        className="absolute right-3 top-1/2 -translate-y-1/2 rounded-lg p-1 text-inkMuted hover:text-ink"
                      >
                        <X className="h-4 w-4" aria-hidden="true" />
                      </button>
                    )}
                  </div>

                  {filteredCities.length === 0 ? (
                    <div className="rounded-2xl border border-borderSubtle bg-mutedSurface/40 p-5 text-center space-y-2">
                      <p className="text-sm font-medium text-ink">
                        No Rajasthan destination matched &ldquo;{citySearch}&rdquo;.
                      </p>
                      <Button type="button" size="sm" variant="outline" onClick={() => setCitySearch("")}>
                        Show all Rajasthan cities
                      </Button>
                    </div>
                  ) : (
                    <div
                      className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5"
                      role="group"
                      aria-label="Rajasthan destination cities"
                    >
                      {filteredCities.map((c) => {
                        const selected = (profile.city_id || activeCityId) === c.city_id;
                        return (
                          <button
                            key={c.city_id}
                            type="button"
                            aria-pressed={selected}
                            onClick={() => handleSelectCity(c.city_id)}
                            className={cn(
                              "rounded-2xl border p-3.5 text-left transition-all flex flex-col justify-between gap-2",
                              selected
                                ? "border-terracotta bg-terracotta/10 ring-1 ring-terracotta/30 shadow-sm"
                                : "border-borderSubtle bg-canvas hover:bg-mutedSurface/60"
                            )}
                          >
                            <div>
                              <div className="flex items-center justify-between gap-2">
                                <span className="font-display text-base font-bold text-ink">
                                  {c.display_name}
                                </span>
                                {selected && (
                                  <CheckCircle2 className="h-4 w-4 text-terracotta shrink-0" aria-hidden="true" />
                                )}
                              </div>
                              {c.tagline && (
                                <p className="mt-1 text-xs text-inkMuted line-clamp-2">{c.tagline}</p>
                              )}
                            </div>
                            <span className="text-[11px] font-semibold text-indigo">
                              {c.stats.total} places ready
                            </span>
                          </button>
                        );
                      })}
                    </div>
                  )}

                  {savedProfile && savedProfile.city_id !== (profile.city_id || activeCityId) && (
                    <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-gold/40 bg-gold/10 px-4 py-3 text-xs">
                      <span className="text-ink">
                        Your saved profile currently points to{" "}
                        <strong>{getCityLabel(savedProfile.city_id, cities)}</strong>. Apply{" "}
                        <strong>{activeCityName}</strong> while keeping all preferences?
                      </span>
                      <Button
                        type="button"
                        size="sm"
                        isLoading={isChangingProfileCity}
                        onClick={() => void handleChangeProfileCity(profile.city_id || activeCityId)}
                      >
                        Switch Profile to {activeCityName}
                      </Button>
                    </div>
                  )}
                </CardContent>
              </Card>
            </FadeInUp>

            {/* Step 2A: Natural Language Trip Request */}
            <FadeInUp delay={0.05}>
              <Card>
                <CardHeader>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <CardTitle className="flex items-center gap-2">
                        <Sparkles className="h-5 w-5 text-terracotta" aria-hidden="true" />
                        2. Describe your trip naturally (optional shortcut)
                      </CardTitle>
                      <CardDescription>
                        Write freely — Raahi extracts group count, budget, dates, vibes, diet &amp; safety notes for your review.
                      </CardDescription>
                    </div>
                    {parseResult && (
                      <Badge variant="verified">
                        Preferences Ready
                      </Badge>
                    )}
                  </div>
                </CardHeader>

                <CardContent>
                  <form onSubmit={handleParse} className="space-y-4">
                    <div>
                      <label htmlFor="nl-trip-input" className="sr-only">
                        Describe your {activeCityName} trip preferences
                      </label>
                      <textarea
                        id="nl-trip-input"
                        rows={3}
                        value={nlText}
                        onChange={(e) => setNlText(e.target.value)}
                        placeholder={`e.g., ${getCityExamplePrompt(profile.city_id || activeCityId, cities)}`}
                        className="w-full min-w-0 rounded-xl border border-borderSubtle bg-canvas px-4 py-3 text-base sm:text-sm text-ink placeholder:text-inkMuted/70 focus:border-terracotta focus:outline-none"
                      />
                    </div>

                    <div className="space-y-2">
                      <span className="block text-xs font-medium text-inkMuted">
                        Try an example prompt:
                      </span>
                      <div className="flex flex-wrap gap-2">
                        {EXAMPLE_PROMPTS.map((example) => (
                          <button
                            key={example}
                            type="button"
                            onClick={() => setNlText(example)}
                            className="max-w-full break-words rounded-xl border border-borderSubtle bg-mutedSurface/60 px-3 py-1.5 text-left text-xs text-inkMuted hover:border-terracotta/40 hover:text-ink transition-colors"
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
                        <p className="text-xs font-medium text-verified">
                          Extracted below — review and tweak anything before building your itinerary.
                        </p>
                      )}
                    </div>
                  </form>
                </CardContent>
              </Card>
            </FadeInUp>

            {/* Step 2B: Structured Controls */}
            <FadeInUp delay={0.1}>
              <form onSubmit={handleSave}>
                <Card>
                  <CardHeader>
                    <CardTitle>3. Review &amp; customize your {activeCityName} preferences</CardTitle>
                    <CardDescription>
                      Your choices drive attraction timing, closures, transport comfort &amp; budget.
                    </CardDescription>
                  </CardHeader>

                  <CardContent className="space-y-7">
                    {/* Name, Dates & Duration */}
                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                      <div className="min-w-0">
                        <label htmlFor="traveler-name" className="block text-sm font-medium text-ink">
                          Your name (optional)
                        </label>
                        <input
                          id="traveler-name"
                          type="text"
                          value={profile.traveler_name}
                          onChange={(e) => setProfile((p) => ({ ...p, traveler_name: e.target.value }))}
                          placeholder="e.g., Sanjay"
                          className="mt-1.5 w-full min-w-0 rounded-xl border border-borderSubtle bg-canvas px-3 py-2 text-sm text-ink"
                        />
                      </div>

                      <div className="min-w-0">
                        <label htmlFor="trip-start-date" className="block text-sm font-medium text-ink">
                          Start date (checks closures)
                        </label>
                        <input
                          id="trip-start-date"
                          type="date"
                          value={profile.start_date || ""}
                          onChange={(e) => handleDateChange("start_date", e.target.value)}
                          className="mt-1.5 w-full min-w-0 max-w-full box-border rounded-xl border border-borderSubtle bg-canvas px-3 py-2 text-sm text-ink"
                        />
                      </div>

                      <div className="min-w-0">
                        <label htmlFor="trip-end-date" className="block text-sm font-medium text-ink">
                          End date (optional)
                        </label>
                        <input
                          id="trip-end-date"
                          type="date"
                          value={profile.end_date || ""}
                          min={profile.start_date || undefined}
                          onChange={(e) => handleDateChange("end_date", e.target.value)}
                          className="mt-1.5 w-full min-w-0 max-w-full box-border rounded-xl border border-borderSubtle bg-canvas px-3 py-2 text-sm text-ink"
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
                              setProfile((p) => applyDurationDays(p, p.duration_days - 1))
                            }
                          >
                            <Minus className="h-4 w-4" aria-hidden="true" />
                          </Button>
                          <span data-testid="duration-value" className="min-w-[4.5rem] text-center font-display text-xl font-semibold text-ink">
                            {profile.duration_days} {profile.duration_days === 1 ? "day" : "days"}
                          </span>
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            aria-label="Increase trip days"
                            onClick={() =>
                              setProfile((p) => applyDurationDays(p, p.duration_days + 1))
                            }
                          >
                            <Plus className="h-4 w-4" aria-hidden="true" />
                          </Button>
                        </div>
                      </div>
                    </div>

                    {/* Exact Group Mix */}
                    <div className="space-y-3">
                      <span className="block text-sm font-medium text-ink">
                        Who is travelling? (exact composition helps accuracy)
                      </span>
                      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                        {GROUP_OPTIONS.map((opt) => {
                          const selected = profile.group_type === opt.value;
                          return (
                            <button
                              key={opt.value}
                              type="button"
                              aria-pressed={selected}
                              onClick={() => {
                                const sz = opt.value === "solo" ? 1 : opt.value === "couple" ? 2 : opt.defaultSize;
                                setProfile((p) => ({
                                  ...p,
                                  group_type: opt.value,
                                  group_size: sz,
                                  adults_count: sz,
                                  children_count: 0,
                                  seniors_count: 0,
                                  has_kids: false,
                                  has_seniors: false,
                                  daily_budget_inr:
                                    p.total_budget_inr != null
                                      ? p.daily_budget_inr
                                      : scaleBudgetForGroupSize(p, sz),
                                }));
                              }}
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

                      <div className="grid grid-cols-1 gap-3 sm:grid-cols-4 pt-1">
                        <label className="text-xs font-medium text-inkMuted">
                          Adults (18–59)
                          <input
                            type="number"
                            min={0}
                            max={16}
                            value={adultsVal}
                            onChange={(e) => updateMemberCounts(Number(e.target.value) || 0, kidsVal, seniorsVal)}
                            className="mt-1 w-full rounded-xl border border-borderSubtle bg-canvas px-3 py-1.5 text-sm text-ink"
                          />
                        </label>
                        <label className="text-xs font-medium text-inkMuted">
                          Children (under 18)
                          <input
                            type="number"
                            min={0}
                            max={10}
                            value={kidsVal}
                            onChange={(e) => updateMemberCounts(adultsVal, Number(e.target.value) || 0, seniorsVal)}
                            className="mt-1 w-full rounded-xl border border-borderSubtle bg-canvas px-3 py-1.5 text-sm text-ink"
                          />
                        </label>
                        <label className="text-xs font-medium text-inkMuted">
                          Seniors / Grandparents (60+)
                          <input
                            type="number"
                            min={0}
                            max={10}
                            value={seniorsVal}
                            onChange={(e) => updateMemberCounts(adultsVal, kidsVal, Number(e.target.value) || 0)}
                            className="mt-1 w-full rounded-xl border border-borderSubtle bg-canvas px-3 py-1.5 text-sm text-ink"
                          />
                        </label>
                        <label className="text-xs font-medium text-inkMuted">
                          Entry fee category
                          <select
                            value={profile.visitor_type || "indian"}
                            onChange={(e) =>
                              setProfile((p) => ({
                                ...p,
                                visitor_type: e.target.value as "indian" | "student" | "foreign",
                              }))
                            }
                            className="mt-1 w-full rounded-xl border border-borderSubtle bg-canvas px-3 py-1.5 text-sm text-ink"
                          >
                            <option value="indian">Indian Resident</option>
                            <option value="student">Student (valid ID)</option>
                            <option value="foreign">Foreign Visitor</option>
                          </select>
                        </label>
                      </div>
                    </div>

                    {/* Budget */}
                    <div className="space-y-3">
                      <span className="block text-sm font-medium text-ink">
                        Budget comfort level (total group size: {profile.group_size})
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
                            max={1000000}
                            step={500}
                            value={profile.daily_budget_inr}
                            onChange={(e) => {
                              const raw = Number(e.target.value);
                              setProfile((p) => ({
                                ...p,
                                daily_budget_inr: Number.isFinite(raw)
                                  ? Math.min(1_000_000, Math.max(0, Math.round(raw)))
                                  : 500,
                                total_budget_inr: null,
                              }));
                            }}
                            onBlur={() =>
                              setProfile((p) => ({
                                ...p,
                                daily_budget_inr: Math.max(
                                  500,
                                  Math.min(1_000_000, Math.round(p.daily_budget_inr || 500))
                                ),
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
                            max={5000000}
                            step={500}
                            placeholder="Auto from daily budget"
                            value={profile.total_budget_inr ?? ""}
                            onChange={(e) => {
                              const rawStr = e.target.value;
                              if (!rawStr) {
                                setProfile((p) => ({ ...p, total_budget_inr: null }));
                                return;
                              }
                              const parsed = Math.min(
                                5_000_000,
                                Math.max(0, Math.round(Number(rawStr) || 0))
                              );
                              setProfile((p) => ({
                                ...p,
                                total_budget_inr: parsed,
                                daily_budget_inr:
                                  parsed >= 500
                                    ? Math.max(
                                        500,
                                        Math.min(
                                          1_000_000,
                                          Math.round(parsed / Math.max(1, p.duration_days))
                                        )
                                      )
                                    : p.daily_budget_inr,
                              }));
                            }}
                            onBlur={() =>
                              setProfile((p) => {
                                if (p.total_budget_inr == null) return p;
                                const clampedTotal = Math.max(
                                  500,
                                  Math.min(5_000_000, Math.round(p.total_budget_inr))
                                );
                                return {
                                  ...p,
                                  total_budget_inr: clampedTotal,
                                  daily_budget_inr: Math.max(
                                    500,
                                    Math.min(
                                      1_000_000,
                                      Math.round(clampedTotal / Math.max(1, p.duration_days))
                                    )
                                  ),
                                };
                              })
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
                                "min-w-0 rounded-xl border p-2.5 sm:p-3 text-left transition-colors",
                                selected
                                  ? "border-terracotta bg-terracotta/10 text-ink"
                                  : "border-borderSubtle bg-canvas text-inkMuted hover:bg-mutedSurface/60 hover:text-ink"
                              )}
                            >
                              <div className="flex items-center gap-1.5 text-xs sm:text-sm font-semibold min-w-0">
                                <VibeIcon
                                  className={cn("h-4 w-4 shrink-0", selected ? "text-terracotta" : "text-inkMuted")}
                                  aria-hidden="true"
                                />
                                <span className="break-words min-w-0">{vibe.label}</span>
                              </div>
                              <div className="text-[11px] opacity-80 mt-0.5">{vibe.hint}</div>
                            </button>
                          );
                        })}
                      </div>
                    </div>

                    {/* Pace, Mobility, Diet, Stay, Season & Safety */}
                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                      <div className="min-w-0">
                        <label htmlFor="pace-select" className="block text-sm font-medium text-ink">
                          Daily pace
                        </label>
                        <select
                          id="pace-select"
                          value={profile.pace}
                          onChange={(e) =>
                            setProfile((p) => ({ ...p, pace: e.target.value as TripProfileInput["pace"] }))
                          }
                          className="mt-1.5 w-full rounded-xl border border-borderSubtle bg-canvas px-3 py-2.5 text-sm text-ink"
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
                            setProfile((p) => ({ ...p, mobility: e.target.value as TripProfileInput["mobility"] }))
                          }
                          className="mt-1.5 w-full rounded-xl border border-borderSubtle bg-canvas px-3 py-2.5 text-sm text-ink"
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
                            setProfile((p) => ({ ...p, diet: e.target.value as TripProfileInput["diet"] }))
                          }
                          className="mt-1.5 w-full rounded-xl border border-borderSubtle bg-canvas px-3 py-2.5 text-sm text-ink"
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
                            setProfile((p) => ({ ...p, stay_tier: e.target.value as TripProfileInput["stay_tier"] }))
                          }
                          className="mt-1.5 w-full rounded-xl border border-borderSubtle bg-canvas px-3 py-2.5 text-sm text-ink"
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
                            setProfile((p) => ({ ...p, season: e.target.value as TripProfileInput["season"] }))
                          }
                          className="mt-1.5 w-full rounded-xl border border-borderSubtle bg-canvas px-3 py-2.5 text-sm text-ink"
                        >
                          {SEASON_OPTIONS.map((opt) => (
                            <option key={opt.value} value={opt.value}>
                              {opt.label}
                            </option>
                          ))}
                        </select>
                      </div>

                      <div className="flex items-end pb-1">
                        <label className="inline-flex items-center gap-2 rounded-xl border border-borderSubtle bg-canvas px-3 py-2.5 text-xs font-medium text-ink cursor-pointer w-full">
                          <input
                            type="checkbox"
                            checked={Boolean(profile.safety_priority)}
                            onChange={(e) =>
                              setProfile((p) => ({ ...p, safety_priority: e.target.checked }))
                            }
                            className="h-4 w-4 accent-terracotta rounded"
                          />
                          <ShieldCheck className="h-4 w-4 text-verified shrink-0" aria-hidden="true" />
                          <span>Prioritize well-lit &amp; safe evening routes</span>
                        </label>
                      </div>
                    </div>

                    <div className="pt-4 border-t border-borderSubtle space-y-2">
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <Button type="submit" size="lg" isLoading={isSaving}>
                          {savedProfile ? "Update Trip Profile" : "Save Trip Profile"}
                        </Button>

                        {savedProfile && (
                          <Button type="button" variant="ghost" size="sm" onClick={handleStartFresh}>
                            <RotateCcw className="h-4 w-4" aria-hidden="true" />
                            Start a new profile
                          </Button>
                        )}
                      </div>
                      <p className="text-xs text-inkMuted">
                        What happens next: Raahi creates a personalized day-by-day itinerary with route map, transport options, budget &amp; safety panel.
                      </p>
                    </div>
                  </CardContent>
                </Card>
              </form>
            </FadeInUp>

            {/* Saved Profile Confirmation Hub */}
            {savedProfile && (
              <FadeInUp>
                <Card className="border-verified/40 bg-surface">
                  <CardHeader>
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <CardTitle className="flex items-center gap-2 text-verified">
                          <CheckCircle2 className="h-5 w-5" aria-hidden="true" />
                          Trip profile saved!
                        </CardTitle>
                        <CardDescription className="mt-1">
                          Everything for your {getCityLabel(savedProfile.city_id, cities)} trip is ready below.
                        </CardDescription>
                      </div>

                      <label className="inline-flex items-center gap-2 rounded-xl border border-borderSubtle bg-canvas px-3 py-1.5 text-xs font-medium text-ink">
                        <span className="text-inkMuted">Change city:</span>
                        <select
                          aria-label="Change destination city in profile"
                          value={savedProfile.city_id}
                          disabled={isChangingProfileCity}
                          onChange={(e) => void handleChangeProfileCity(e.target.value)}
                          className="bg-transparent font-semibold text-terracotta focus:outline-none cursor-pointer"
                        >
                          {cities.map((c) => (
                            <option key={c.city_id} value={c.city_id} className="bg-surface text-ink">
                              {c.display_name}
                            </option>
                          ))}
                        </select>
                      </label>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-5">
                    <div className="flex flex-wrap gap-2 text-xs">
                      <Badge variant="terracotta">
                        {getCityLabel(savedProfile.city_id, cities)} · {savedProfile.duration_days} days ·{" "}
                        {savedProfile.group_type} ({savedProfile.group_size})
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

                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                      <Link
                        href={`/plan?profile_id=${encodeURIComponent(savedProfile.profile_id)}`}
                        className="flex items-start gap-3 rounded-2xl border border-terracotta/40 bg-terracotta/10 p-4 hover:bg-terracotta/15 transition-colors"
                      >
                        <CalendarDays className="h-5 w-5 text-terracotta shrink-0 mt-0.5" aria-hidden="true" />
                        <div className="min-w-0">
                          <span className="flex items-center gap-1.5 text-sm font-semibold text-ink">
                            View My Itinerary
                            <ArrowRight className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
                          </span>
                          <p className="mt-0.5 text-xs text-inkMuted">
                            Day-by-day {getCityLabel(savedProfile.city_id, cities)} plan &amp; edits
                          </p>
                        </div>
                      </Link>

                      <Link
                        href={`/transport?profile_id=${encodeURIComponent(savedProfile.profile_id)}`}
                        className="flex items-start gap-3 rounded-2xl border border-borderSubtle bg-canvas p-4 hover:bg-mutedSurface/60 transition-colors"
                      >
                        <TrainFront className="h-5 w-5 text-indigo shrink-0 mt-0.5" aria-hidden="true" />
                        <div className="min-w-0">
                          <span className="block text-sm font-semibold text-ink">
                            Getting to {getCityLabel(savedProfile.city_id, cities)}
                          </span>
                          <p className="mt-0.5 text-xs text-inkMuted">
                            Trains, buses, flights &amp; fare estimates
                          </p>
                        </div>
                      </Link>

                      <Link
                        href={`/map?profile_id=${encodeURIComponent(savedProfile.profile_id)}`}
                        className="flex items-start gap-3 rounded-2xl border border-borderSubtle bg-canvas p-4 hover:bg-mutedSurface/60 transition-colors"
                      >
                        <MapIcon className="h-5 w-5 text-terracotta shrink-0 mt-0.5" aria-hidden="true" />
                        <div className="min-w-0">
                          <span className="block text-sm font-semibold text-ink">
                            Animated Route Map
                          </span>
                          <p className="mt-0.5 text-xs text-inkMuted">
                            Stop-by-stop playback &amp; corridor food
                          </p>
                        </div>
                      </Link>

                      <Link
                        href={`/explore?profile_id=${encodeURIComponent(savedProfile.profile_id)}`}
                        className="flex items-start gap-3 rounded-2xl border border-borderSubtle bg-canvas p-4 hover:bg-mutedSurface/60 transition-colors"
                      >
                        <Compass className="h-5 w-5 text-indigo shrink-0 mt-0.5" aria-hidden="true" />
                        <div className="min-w-0">
                          <span className="block text-sm font-semibold text-ink">
                            Explore Ranked Picks
                          </span>
                          <p className="mt-0.5 text-xs text-inkMuted">
                            Stays, dining, sightseeing &amp; local tips
                          </p>
                        </div>
                      </Link>

                      <Link
                        href="/budget"
                        className="flex items-start gap-3 rounded-2xl border border-borderSubtle bg-canvas p-4 hover:bg-mutedSurface/60 transition-colors"
                      >
                        <Wallet className="h-5 w-5 text-verified shrink-0 mt-0.5" aria-hidden="true" />
                        <div className="min-w-0">
                          <span className="block text-sm font-semibold text-ink">
                            Budget Tracker
                          </span>
                          <p className="mt-0.5 text-xs text-inkMuted">
                            Cost estimate &amp; offline expense log
                          </p>
                        </div>
                      </Link>

                      <Link
                        href="/safety"
                        className="flex items-start gap-3 rounded-2xl border border-borderSubtle bg-canvas p-4 hover:bg-mutedSurface/60 transition-colors"
                      >
                        <ShieldAlert className="h-5 w-5 text-terracotta shrink-0 mt-0.5" aria-hidden="true" />
                        <div className="min-w-0">
                          <span className="block text-sm font-semibold text-ink">
                            Safety &amp; Scam Alerts
                          </span>
                          <p className="mt-0.5 text-xs text-inkMuted">
                            Emergency numbers &amp; area cautions
                          </p>
                        </div>
                      </Link>
                    </div>
                  </CardContent>
                </Card>
              </FadeInUp>
            )}
          </>
        )}
      </div>

      {/* Live Destination Inspiration Strip */}
      {previewPlaces.length > 0 && (
        <FadeInUp delay={0.15}>
          <section className="space-y-4">
            <div className="flex items-end justify-between gap-4">
              <div>
                <h2 className="font-display text-2xl font-bold text-ink">
                  Inside {activeCityName}
                </h2>
                <p className="text-sm text-inkMuted">
                  Sample signature landmarks across {activeCityName}.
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
