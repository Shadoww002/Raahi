"use client";

import * as React from "react";

import { fetchCities } from "@/lib/api";
import type { CityInfo, TripPlan, TripProfileInput } from "@/lib/types";

export const ACTIVE_CITY_KEY = "raahi_active_city_id";
export const TRAVELER_SIGNED_IN_KEY = "raahi_signed_in";
export const TRAVELER_NAME_KEY = "raahi_traveler_name";
export const TRAVELER_EMAIL_KEY = "raahi_traveler_email";
export const TRAVELER_ORIGIN_KEY = "raahi_origin_city";
export const TRAVELER_PROVIDER_KEY = "raahi_auth_provider";
export const TRAVELER_AVATAR_KEY = "raahi_traveler_avatar";
export const TRAVELER_AUTH_VERSION_KEY = "raahi_auth_version";
export const CURRENT_AUTH_VERSION = "3";
export const PROFILE_STORAGE_KEY = "raahi_active_profile_id";
export const PLAN_STORAGE_KEY = "raahi_active_plan_id";
export const SESSION_TOKEN_KEY = "raahi_session_token";

export const DEFAULT_CITY_CATALOG: CityInfo[] = [
  {
    city_id: "jaipur",
    display_name: "Jaipur",
    tagline: "Pink City · Forts, palaces & bustling bazaars",
    state: "Rajasthan",
    country: "India",
    currency: "INR",
    center: { lat: 26.9124, lon: 75.7873 },
    stats: { total: 522, attraction: 0, food: 0, stay: 0, tip: 0, verified: 0 },
  },
  {
    city_id: "udaipur",
    display_name: "Udaipur",
    tagline: "City of Lakes · Sunset ghats, palaces & calm cafes",
    state: "Rajasthan",
    country: "India",
    currency: "INR",
    center: { lat: 24.5854, lon: 73.7125 },
    stats: { total: 222, attraction: 0, food: 0, stay: 0, tip: 0, verified: 0 },
  },
  {
    city_id: "jodhpur",
    display_name: "Jodhpur",
    tagline: "Blue City · Mehrangarh Fort, stepwells & spices",
    state: "Rajasthan",
    country: "India",
    currency: "INR",
    center: { lat: 26.2889, lon: 73.0243 },
    stats: { total: 205, attraction: 0, food: 0, stay: 0, tip: 0, verified: 0 },
  },
  {
    city_id: "jaisalmer",
    display_name: "Jaisalmer",
    tagline: "Golden City · Living fort, havelis & Thar dunes",
    state: "Rajasthan",
    country: "India",
    currency: "INR",
    center: { lat: 26.9157, lon: 70.9083 },
    stats: { total: 115, attraction: 0, food: 0, stay: 0, tip: 0, verified: 0 },
  },
  {
    city_id: "pushkar",
    display_name: "Pushkar",
    tagline: "Sacred Lake · Ghats, Brahma Temple & Aravalli hills",
    state: "Rajasthan",
    country: "India",
    currency: "INR",
    center: { lat: 26.4899, lon: 74.5511 },
    stats: { total: 84, attraction: 0, food: 0, stay: 0, tip: 0, verified: 0 },
  },
];

const FALLBACK_LABELS: Record<string, string> = Object.fromEntries(
  DEFAULT_CITY_CATALOG.map((c) => [c.city_id, c.display_name])
);

export function getCityLabel(cityId: string | undefined | null, cities?: CityInfo[]): string {
  const cid = (cityId || "jaipur").toLowerCase();
  const found = cities?.find((c) => c.city_id === cid);
  if (found?.display_name) return found.display_name;
  if (FALLBACK_LABELS[cid]) return FALLBACK_LABELS[cid];
  return cid.charAt(0).toUpperCase() + cid.slice(1);
}

export function getCityExamplePrompt(cityId: string, cities?: CityInfo[]): string {
  const name = getCityLabel(cityId, cities);
  switch (cityId) {
    case "udaipur":
      return "3 days in Udaipur with parents, lakeside ghats, palaces and vegetarian cafes, relaxed pace";
    case "jodhpur":
      return "2 days in Jodhpur, Mehrangarh fort, blue city stepwells, spicy street food and hostels";
    case "jaisalmer":
      return "3 days in Jaisalmer with friends, Golden Fort, havelis and Sam desert camp sunset";
    case "pushkar":
      return "2 days peaceful getaway in Pushkar, ghats, sunrise hill temples and pure veg cafes";
    default:
      return `3 days in ${name} with parents, love forts and street food, relaxed pace, mid budget`;
  }
}

export function getStoredCityId(): string {
  if (typeof window === "undefined") return "jaipur";
  const saved = window.localStorage.getItem(ACTIVE_CITY_KEY);
  return saved && saved.trim() ? saved.trim() : "jaipur";
}

export function setStoredCityId(cityId: string): void {
  if (typeof window === "undefined" || !cityId) return;
  const prev = window.localStorage.getItem(ACTIVE_CITY_KEY);
  window.localStorage.setItem(ACTIVE_CITY_KEY, cityId);
  if (prev !== cityId) {
    window.dispatchEvent(new CustomEvent("raahi-city-changed", { detail: cityId }));
  }
}

export type TravelerAuthProvider = "google" | "name" | "guest";

export interface TravelerSession {
  signedIn: boolean;
  name: string;
  contact: string;
  originCity: string;
  authProvider: TravelerAuthProvider;
  avatarUrl: string;
}

export function getStoredTravelerSession(): TravelerSession {
  if (typeof window === "undefined") {
    return {
      signedIn: false,
      name: "",
      contact: "",
      originCity: "",
      authProvider: "guest",
      avatarUrl: "",
    };
  }
  const signedIn =
    window.localStorage.getItem(TRAVELER_SIGNED_IN_KEY) === "true" &&
    window.localStorage.getItem(TRAVELER_AUTH_VERSION_KEY) === CURRENT_AUTH_VERSION;
  const rawProvider = window.localStorage.getItem(TRAVELER_PROVIDER_KEY);
  const authProvider: TravelerAuthProvider =
    rawProvider === "google" || rawProvider === "name" ? rawProvider : "guest";
  return {
    signedIn,
    name: window.localStorage.getItem(TRAVELER_NAME_KEY) ?? "",
    contact: window.localStorage.getItem(TRAVELER_EMAIL_KEY) ?? "",
    originCity: window.localStorage.getItem(TRAVELER_ORIGIN_KEY) ?? "",
    authProvider,
    avatarUrl: window.localStorage.getItem(TRAVELER_AVATAR_KEY) ?? "",
  };
}

export function setStoredTravelerSession(
  name: string,
  contact = "",
  options?: { authProvider?: TravelerAuthProvider; avatarUrl?: string; originCity?: string }
): void {
  if (typeof window === "undefined") return;
  const trimmedName = name.trim();
  const provider: TravelerAuthProvider =
    options?.authProvider ?? (trimmedName && trimmedName !== "Guest" ? "name" : "guest");
  window.localStorage.setItem(TRAVELER_SIGNED_IN_KEY, "true");
  window.localStorage.setItem(TRAVELER_AUTH_VERSION_KEY, CURRENT_AUTH_VERSION);
  window.localStorage.setItem(TRAVELER_NAME_KEY, trimmedName);
  window.localStorage.setItem(TRAVELER_PROVIDER_KEY, provider);
  if (contact.trim()) {
    window.localStorage.setItem(TRAVELER_EMAIL_KEY, contact.trim());
  } else {
    window.localStorage.removeItem(TRAVELER_EMAIL_KEY);
  }
  if (options?.originCity !== undefined) {
    if (options.originCity.trim()) {
      window.localStorage.setItem(TRAVELER_ORIGIN_KEY, options.originCity.trim());
    } else {
      window.localStorage.removeItem(TRAVELER_ORIGIN_KEY);
    }
  }
  if (options?.avatarUrl?.trim()) {
    window.localStorage.setItem(TRAVELER_AVATAR_KEY, options.avatarUrl.trim());
  } else {
    window.localStorage.removeItem(TRAVELER_AVATAR_KEY);
  }
  window.dispatchEvent(new Event("raahi-traveler-changed"));
}

export function clearTravelerSession(): void {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(TRAVELER_SIGNED_IN_KEY);
  window.localStorage.removeItem(TRAVELER_AUTH_VERSION_KEY);
  window.localStorage.removeItem(TRAVELER_NAME_KEY);
  window.localStorage.removeItem(TRAVELER_EMAIL_KEY);
  window.localStorage.removeItem(TRAVELER_ORIGIN_KEY);
  window.localStorage.removeItem(TRAVELER_PROVIDER_KEY);
  window.localStorage.removeItem(TRAVELER_AVATAR_KEY);
  window.localStorage.removeItem(PROFILE_STORAGE_KEY);
  window.localStorage.removeItem(PLAN_STORAGE_KEY);
  window.localStorage.removeItem(SESSION_TOKEN_KEY);
  window.localStorage.removeItem("raahi_demo_mode");
  window.dispatchEvent(new Event("raahi-demo-changed"));
  window.dispatchEvent(new Event("raahi-traveler-changed"));
  window.dispatchEvent(new Event("raahi-trip-changed"));
}

export function useTravelerSession(): TravelerSession & { ready: boolean } {
  const [session, setSession] = React.useState<TravelerSession & { ready: boolean }>({
    signedIn: false,
    name: "",
    contact: "",
    originCity: "",
    authProvider: "guest",
    avatarUrl: "",
    ready: false,
  });

  React.useEffect(() => {
    const sync = () => setSession({ ...getStoredTravelerSession(), ready: true });
    sync();
    window.addEventListener("raahi-traveler-changed", sync);
    window.addEventListener("storage", sync);
    return () => {
      window.removeEventListener("raahi-traveler-changed", sync);
      window.removeEventListener("storage", sync);
    };
  }, []);

  return session;
}

export async function fetchCitiesSafe(): Promise<CityInfo[]> {
  try {
    const list = await fetchCities();
    return Array.isArray(list) && list.length > 0 ? list : DEFAULT_CITY_CATALOG;
  } catch {
    return DEFAULT_CITY_CATALOG;
  }
}

export function useCityCatalog(): CityInfo[] {
  const [cities, setCities] = React.useState<CityInfo[]>(DEFAULT_CITY_CATALOG);

  React.useEffect(() => {
    let active = true;
    fetchCities()
      .then((list) => {
        if (active && Array.isArray(list) && list.length > 0) {
          setCities(list);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  return cities;
}

export function useActiveCityId(): [string, (nextCityId: string) => void] {
  const [cityId, setCityIdState] = React.useState<string>("jaipur");

  React.useEffect(() => {
    setCityIdState(getStoredCityId());
    const onCityChanged = () => {
      setCityIdState(getStoredCityId());
    };
    window.addEventListener("raahi-city-changed", onCityChanged);
    return () => {
      window.removeEventListener("raahi-city-changed", onCityChanged);
    };
  }, []);

  const updateCityId = React.useCallback((nextCityId: string) => {
    setCityIdState(nextCityId);
    setStoredCityId(nextCityId);
  }, []);

  return [cityId, updateCityId];
}

export function isPlanStaleForProfile(
  plan: TripPlan | null | undefined,
  profile: TripProfileInput | null | undefined
): boolean {
  if (!plan?.profile_used || !profile) return false;
  // Never overwrite plans that have been manually edited or shared read-only.
  if (plan.is_read_only || (plan.version ?? 1) > 1 || plan.can_undo) {
    return false;
  }
  const a = plan.profile_used;
  const b = profile;
  if (a.city_id !== b.city_id) return true;
  if (a.duration_days !== b.duration_days) return true;
  if (a.group_size !== b.group_size) return true;
  if ((a.group_type || "solo") !== (b.group_type || "solo")) return true;
  if (a.budget_tier !== b.budget_tier) return true;
  if (a.daily_budget_inr !== b.daily_budget_inr) return true;
  if ((a.total_budget_inr ?? null) !== (b.total_budget_inr ?? null)) return true;
  if (a.pace !== b.pace) return true;
  if (a.mobility !== b.mobility) return true;
  if (a.diet !== b.diet) return true;
  if (a.stay_tier !== b.stay_tier) return true;
  if (a.season !== b.season) return true;
  if ((a.start_date || "") !== (b.start_date || "")) return true;
  if ((a.end_date || "") !== (b.end_date || "")) return true;
  if ((a.visitor_type || "indian") !== (b.visitor_type || "indian")) return true;
  if (Boolean(a.safety_priority) !== Boolean(b.safety_priority)) return true;
  if (Boolean(a.has_seniors) !== Boolean(b.has_seniors)) return true;
  if (Boolean(a.has_kids) !== Boolean(b.has_kids)) return true;

  const vibesA = [...(a.vibes || [])].sort().join(",");
  const vibesB = [...(b.vibes || [])].sort().join(",");
  return vibesA !== vibesB;
}
