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
  listSavedProfiles,
  parseProfileText,
  saveProfile,
  updateProfile,
  warmBackend,
} from "@/lib/api";
import {
  ACTIVE_CITY_KEY,
  clearTravelerSession,
  getCityExamplePrompt,
  getCityLabel,
  getStoredTravelerSession,
  PROFILE_STORAGE_KEY,
  setStoredTravelerSession,
  type TravelerAuthProvider,
  useActiveCityId,
  useCityCatalog,
} from "@/lib/city";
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

  const [isSignedIn, setIsSignedIn] = React.useState(false);
  const [signInName, setSignInName] = React.useState("");
  const [signInContact, setSignInContact] = React.useState("");
  const [travelerLabel, setTravelerLabel] = React.useState("");
  const [travelerProvider, setTravelerProvider] = React.useState<TravelerAuthProvider>("guest");
  const [travelerAvatar, setTravelerAvatar] = React.useState("");
  const [travelerEmail, setTravelerEmail] = React.useState("");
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
      setIsSignedIn(true);
      setTravelerLabel(session.name || "Guest");
      setTravelerProvider(session.authProvider);
      setTravelerAvatar(session.avatarUrl);
      setTravelerEmail(session.contact);
      setSignInName(session.name);
      setSignInContact(session.contact);
      if (session.name || session.contact) {
        setProfile((prev) => ({
          ...prev,
          traveler_name: prev.traveler_name || session.name,
          traveler_email: prev.traveler_email || (session.authProvider === "google" ? session.contact : ""),
        }));
      }
    }

    listSavedProfiles(6, session.authProvider === "google" ? session.contact : undefined)
      .then((list) => {
        if (active && Array.isArray(list)) {
          setRecentProfiles(list);
        }
      })
      .catch(() => { });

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
          if (existing.traveler_email) {
            setTravelerEmail((prev) => prev || existing.traveler_email || "");
          }
          if (typeof window !== "undefined" && !window.localStorage.getItem(ACTIVE_CITY_KEY)) {
            setActiveCityId(existing.city_id);
          }
          const { profile_id: _id, created_at: _c, updated_at: _u, ...rest } = existing;
          setProfile(rest);
          if (rest.source_text) setNlText(rest.source_text);
        })
        .catch(() => {
          window.localStorage.removeItem(PROFILE_STORAGE_KEY);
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
      .catch(() => { });

    fetchPreviewPlaces(cid, "attraction", 3)
      .then((items) => {
        if (active) setPreviewPlaces(items);
      })
      .catch(() => { });

    return () => {
      active = false;
    };
  }, [profile.city_id, activeCityId]);

  const handleSelectCity = (nextCityId: string) => {
    setActiveCityId(nextCityId);
    setDemoNotice(null);
    setProfile((prev) => ({ ...prev, city_id: nextCityId }));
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
      const updated = await updateProfile(savedProfile.profile_id, updatedPayload);
      setSavedProfile(updated);
      const { profile_id: _id2, created_at: _c2, updated_at: _u2, ...rest } = updated;
      setProfile(rest);
      window.localStorage.setItem(PROFILE_STORAGE_KEY, updated.profile_id);
      setDemoNotice(
        `Profile switched to ${getCityLabel(nextCityId, cities)} — your itinerary, map, transport & budget will now use ${getCityLabel(nextCityId, cities)}.`
      );
    } catch (err) {
      setErrorMessage(
        err instanceof Error
          ? `${err.message}. Check that the backend API is running.`
          : "Could not switch city on saved profile."
      );
    } finally {
      setIsChangingProfileCity(false);
    }
  };

  const handleGoogleSignIn = (traveler: AuthenticatedTraveler) => {
    setStoredTravelerSession(traveler.name, traveler.email, {
      authProvider: "google",
      avatarUrl: traveler.picture,
    });
    setTravelerLabel(traveler.name);
    setTravelerProvider("google");
    setTravelerAvatar(traveler.picture);
    setTravelerEmail(traveler.email);
    setSignInName(traveler.name);
    setSignInContact(traveler.email);
    setIsSignedIn(true);
    setErrorMessage(null);
    setProfile((prev) => ({
      ...prev,
      city_id: activeCityId || prev.city_id,
      traveler_name: traveler.name,
      traveler_email: traveler.email,
    }));
    listSavedProfiles(8, traveler.email)
      .then((list) => {
        if (Array.isArray(list)) setRecentProfiles(list);
      })
      .catch(() => { });
  };

  const handleSignInSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const display = signInName.trim() || "Guest";
    const provider: TravelerAuthProvider = signInName.trim() ? "name" : "guest";
    setStoredTravelerSession(display, signInContact, { authProvider: provider });
    setTravelerLabel(display);
    setTravelerProvider(provider);
    setTravelerAvatar("");
    setTravelerEmail(signInContact.trim());
    setIsSignedIn(true);
    setErrorMessage(null);
    setProfile((prev) => ({
      ...prev,
      city_id: activeCityId || prev.city_id,
      traveler_name: signInName.trim() || prev.traveler_name,
      traveler_email: signInContact.trim() || prev.traveler_email || "",
    }));
  };

  const handleGuestContinue = () => {
    setStoredTravelerSession("Guest", "", { authProvider: "guest" });
    setTravelerLabel("Guest");
    setTravelerProvider("guest");
    setTravelerAvatar("");
    setTravelerEmail("");
    setIsSignedIn(true);
    setErrorMessage(null);
    setProfile((prev) => ({
      ...prev,
      city_id: activeCityId || prev.city_id,
    }));
  };

  const handleResumeSavedProfile = (existing: SavedTripProfile) => {
    const display = existing.traveler_name || "Traveler";
    setStoredTravelerSession(display, existing.traveler_email || "", {
      authProvider: travelerProvider,
      avatarUrl: travelerAvatar,
    });
    window.localStorage.setItem(PROFILE_STORAGE_KEY, existing.profile_id);
    setActiveCityId(existing.city_id);
    setSavedProfile(existing);
    setTravelerLabel(display);
    setIsSignedIn(true);
    const { profile_id: _id, created_at: _c, updated_at: _u, ...rest } = existing;
    setProfile(rest);
    setNlText(rest.source_text || "");
    setErrorMessage(null);
  };

  const handleSignOut = () => {
    clearTravelerSession();
    setIsSignedIn(false);
    setTravelerLabel("");
    setTravelerProvider("guest");
    setTravelerAvatar("");
    setTravelerEmail("");
    setSavedProfile(null);
    setParseResult(null);
    setDemoNotice(null);
    setErrorMessage(null);
    setCitySearch("");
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
        ...result.profile,
        traveler_name: prev.traveler_name,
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
        traveler_email: profile.traveler_email || travelerEmail || "",
      };
      const saved = savedProfile
        ? await updateProfile(savedProfile.profile_id, payload)
        : await saveProfile(payload);
      setSavedProfile(saved);
      setActiveCityId(saved.city_id);
      if (saved.traveler_name) {
        setStoredTravelerSession(saved.traveler_name, saved.traveler_email || signInContact, {
          authProvider: travelerProvider,
          avatarUrl: travelerAvatar,
        });
        setTravelerLabel(saved.traveler_name);
      }
      window.localStorage.setItem(PROFILE_STORAGE_KEY, saved.profile_id);
    } catch (err) {
      setErrorMessage(
        err instanceof Error
          ? `${err.message}. Check that the backend API is running.`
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
        return prev;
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
    const currentCity = profile.city_id || activeCityId || "jaipur";
    setSavedProfile(null);
    setParseResult(null);
    setNlText("");
    setProfile({
      ...DEFAULT_PROFILE,
      city_id: currentCity,
      traveler_name: travelerLabel !== "Guest" ? travelerLabel : "",
    });
    setDemoNotice(null);
    setErrorMessage(null);
    window.localStorage.removeItem(PROFILE_STORAGE_KEY);
    window.localStorage.removeItem("raahi_demo_mode");
    window.dispatchEvent(new Event("raahi-demo-changed"));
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
      setIsSignedIn(true);
      setActiveCityId(demo.city_id);
      setSavedProfile(demo.profile);
      const { profile_id: _id, created_at: _c, updated_at: _u, ...rest } = demo.profile;
      setProfile(rest);
      setNlText(rest.source_text);
      window.localStorage.setItem(PROFILE_STORAGE_KEY, demo.profile.profile_id);
      window.localStorage.setItem("raahi_demo_mode", "true");
      window.dispatchEvent(new Event("raahi-demo-changed"));
      setDemoNotice(demo.message);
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

  return (
    <div className="space-y-8">
      {/* Warm Padharo Hero */}
      <FadeInUp>
        <section className="relative overflow-hidden rounded-3xl border border-borderSubtle bg-surface p-5 sm:p-10 shadow-card">
          <div className="flex flex-col gap-6 sm:flex-row sm:items-center sm:justify-between">
            <div className="max-w-2xl">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="terracotta">Padharo!</Badge>
                <Badge variant="indigo">5 Rajasthan Destinations</Badge>
                {isSignedIn && cityInfo?.stats && (
                  <Badge variant="gold">
                    {cityInfo.stats.total} {activeCityName} spots curated
                  </Badge>
                )}
              </div>

              <h1 className="mt-4 font-display text-3xl sm:text-5xl font-bold tracking-tight text-ink">
                {isSignedIn
                  ? `Padharo! Let's plan your ${activeCityName} trip.`
                  : "Padharo! Your Rajasthan trip, sorted."}
              </h1>
              <p className="mt-3 text-base sm:text-lg text-inkMuted max-w-2xl">
                {isSignedIn
                  ? "Search or choose a Rajasthan destination, customize your preferences or launch a 3-day demo, then explore routes, transport, budget & safety."
                  : "Sign in to open your personalized Rajasthan travel planner — search cities, set preferences, and access how-to-reach routes, maps, budgets & safety."}
              </p>

              {isSignedIn && (
                <div className="mt-6 flex flex-wrap items-center gap-3">
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    isLoading={isBootstrappingDemo}
                    onClick={() => void handleLaunchDemoTrip()}
                  >
                    <Sparkles className="h-4 w-4" aria-hidden="true" />
                    Launch Pre-Loaded Demo Trip (3-Day {activeCityName})
                  </Button>
                  {demoNotice && (
                    <span role="status" className="text-xs font-semibold text-verified">
                      {demoNotice}
                    </span>
                  )}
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

      {/* Stage 1: Clean Dedicated Sign-In Gate */}
      {!isSignedIn ? (
        <FadeInUp delay={0.05}>
          <Card className="border-terracotta/30">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <UserCheck className="h-5 w-5 text-terracotta" aria-hidden="true" />
                Sign in to start planning
              </CardTitle>
              <CardDescription>
                Sign in with Google or continue with your name / as a guest to open the Rajasthan trip planner.
              </CardDescription>
            </CardHeader>

            <CardContent className="space-y-6">
              <GoogleSignInButton onSuccess={handleGoogleSignIn} onError={setErrorMessage} />

              <div className="relative flex items-center py-1">
                <div className="flex-grow border-t border-borderSubtle" />
                <span className="mx-3 shrink-0 text-xs font-medium uppercase tracking-wide text-inkMuted">
                  or continue locally
                </span>
                <div className="flex-grow border-t border-borderSubtle" />
              </div>

              <form onSubmit={handleSignInSubmit} className="space-y-4">
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <div className="min-w-0">
                    <label htmlFor="signin-name" className="block text-sm font-medium text-ink">
                      Your name
                    </label>
                    <input
                      id="signin-name"
                      type="text"
                      value={signInName}
                      onChange={(e) => setSignInName(e.target.value)}
                      placeholder="e.g., Sanjay"
                      className="mt-1.5 w-full min-w-0 rounded-xl border border-borderSubtle bg-canvas px-3.5 py-2.5 text-base sm:text-sm text-ink focus:border-terracotta focus:outline-none"
                    />
                  </div>
                  <div className="min-w-0">
                    <label htmlFor="signin-contact" className="block text-sm font-medium text-ink">
                      Email or phone (optional)
                    </label>
                    <input
                      id="signin-contact"
                      type="text"
                      value={signInContact}
                      onChange={(e) => setSignInContact(e.target.value)}
                      placeholder="optional"
                      className="mt-1.5 w-full min-w-0 rounded-xl border border-borderSubtle bg-canvas px-3.5 py-2.5 text-base sm:text-sm text-ink focus:border-terracotta focus:outline-none"
                    />
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-3">
                  <Button type="submit" size="lg">
                    Continue to City &amp; Preferences
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Button>
                  <Button type="button" variant="outline" size="lg" onClick={handleGuestContinue}>
                    Continue as Guest
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>
        </FadeInUp>
      ) : (
        <>
          {/* Signed-in Session Bar */}
          <div className="space-y-3 rounded-2xl border border-borderSubtle bg-surface px-4 py-3 text-xs sm:text-sm shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2">
                {travelerAvatar ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={travelerAvatar}
                    alt={travelerLabel || "Traveler"}
                    className="h-6 w-6 rounded-full object-cover border border-borderSubtle shrink-0"
                  />
                ) : (
                  <UserCheck className="h-4 w-4 text-verified shrink-0" aria-hidden="true" />
                )}
                <span className="text-ink">
                  Signed in as <strong className="font-semibold">{travelerLabel || "Guest"}</strong>
                </span>
                {travelerProvider === "google" && (
                  <Badge variant="verified">Google</Badge>
                )}
                <span aria-hidden="true" className="text-inkMuted">·</span>
                <span className="inline-flex items-center gap-1 font-medium text-terracotta">
                  <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
                  {activeCityName}, Rajasthan
                </span>
              </div>

              <button
                type="button"
                onClick={handleSignOut}
                className={cn(
                  "inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-semibold transition-colors",
                  travelerProvider === "google"
                    ? "border-borderSubtle bg-canvas text-inkMuted hover:text-ink hover:bg-mutedSurface"
                    : "border-terracotta/40 bg-terracotta/10 text-terracotta hover:bg-terracotta/15"
                )}
              >
                <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                {travelerProvider === "google" ? "Sign Out / Switch Account" : "Sign in with Google / Switch"}
              </button>
            </div>

            {recentProfiles.length > 0 && (
              <div className="border-t border-borderSubtle pt-2.5 flex flex-wrap items-center gap-2">
                <span className="text-[11px] font-semibold uppercase tracking-wide text-inkMuted">
                  Saved trips:
                </span>
                {recentProfiles.slice(0, 4).map((rp) => (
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
                    <span>
                      {rp.traveler_name || "Traveler"} · {getCityLabel(rp.city_id, cities)} ({rp.duration_days}d)
                    </span>
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* 3-Step Onboarding Progress Indicator */}
          <nav
            aria-label="Onboarding progress"
            className="rounded-2xl border border-borderSubtle bg-surface p-3.5 sm:px-5 shadow-sm"
          >
            <ol className="grid grid-cols-3 gap-2 text-xs">
              <li className="flex items-center gap-2">
                <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-verified font-bold text-white">
                  ✓
                </span>
                <span className="font-semibold text-ink truncate">Choose City</span>
              </li>
              <li className="flex items-center gap-2">
                <span
                  className={cn(
                    "flex h-6 w-6 shrink-0 items-center justify-center rounded-full font-bold",
                    savedProfile
                      ? "bg-verified text-white"
                      : "bg-terracotta text-white"
                  )}
                >
                  {savedProfile ? "✓" : "2"}
                </span>
                <span className="font-semibold text-ink truncate">Preferences</span>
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
                <span
                  className={cn(
                    "truncate",
                    savedProfile ? "font-semibold text-verified" : "text-inkMuted"
                  )}
                >
                  Plan Ready
                </span>
              </li>
            </ol>
          </nav>

          {/* Step 1: Searchable Rajasthan Destination Picker */}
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
                      Search or pick your city — every itinerary, how-to-reach route, map &amp; safety guide updates to match.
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
                                <CheckCircle2
                                  className="h-4 w-4 text-terracotta shrink-0"
                                  aria-hidden="true"
                                />
                              )}
                            </div>
                            {c.tagline && (
                              <p className="mt-1 text-xs text-inkMuted line-clamp-2">
                                {c.tagline}
                              </p>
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
                      <strong>{activeCityName}</strong> while keeping all your preferences?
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

          {/* Step 2A: Natural Language Input */}
          <FadeInUp delay={0.05}>
            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <CardTitle className="flex items-center gap-2">
                      <Sparkles className="h-5 w-5 text-terracotta" aria-hidden="true" />
                      2. Describe your trip (optional shortcut)
                    </CardTitle>
                    <CardDescription>
                      Write naturally — Raahi detects your destination, duration, group, budget, vibes, and pace below.
                    </CardDescription>
                  </div>
                  {parseResult && (
                    <Badge variant="verified">Ready · Preferences detected</Badge>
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
                      <p className="text-xs font-medium text-verified">
                        Updated your preferences below — tweak anything anytime.
                      </p>
                    )}
                  </div>
                </form>
              </CardContent>
            </Card>
          </FadeInUp>

          {/* Step 2B: Structured Control Form */}
          <FadeInUp delay={0.1}>
            <form onSubmit={handleSave}>
              <Card>
                <CardHeader>
                  <CardTitle>3. Fine-tune your {activeCityName} preferences</CardTitle>
                  <CardDescription>
                    Everything saves to your {activeCityName} trip profile for personalized plans, maps, transport &amp; budget.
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
                      What happens next: Raahi picks the best {activeCityName} stays, dining &amp; sights for this profile, then builds your personalized day-by-day plan and animated route map.
                    </p>
                  </div>
                </CardContent>
              </Card>
            </form>
          </FadeInUp>

          {/* Saved Confirmation Hub — All Info & Profile City Switch */}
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
                        Everything for your {getCityLabel(savedProfile.city_id, cities)} trip is ready — open how to reach, day plans, map routes, food, budget &amp; safety below.
                      </CardDescription>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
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
                  </div>
                </CardHeader>
                <CardContent className="space-y-5">
                  <div className="flex flex-wrap gap-2 text-xs">
                    <Badge variant="terracotta">
                      {getCityLabel(savedProfile.city_id, cities)} · {savedProfile.duration_days} days · {savedProfile.group_type} (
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
                          Day-by-day {getCityLabel(savedProfile.city_id, cities)} plan &amp; swaps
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
                          Stop-by-stop playback &amp; route food picks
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
                          Cost estimate &amp; live expense log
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

      {/* Live Preview Strip (shown inside signed-in Home planner) */}
      {isSignedIn && previewPlaces.length > 0 && (
        <FadeInUp delay={0.15}>
          <section className="space-y-4">
            <div className="flex items-end justify-between gap-4">
              <div>
                <h2 className="font-display text-2xl font-bold text-ink">
                  Inside {activeCityName}
                </h2>
                <p className="text-sm text-inkMuted">
                  Sample highlights and landmarks across {activeCityName}.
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
