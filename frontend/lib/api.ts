import type {
  AuthenticatedTraveler,
  BudgetSummaryResponse,
  BudgetTierPref,
  CityInfo,
  CitySafetyResponse,
  DietPreference,
  ExpenseCreatePayload,
  ExpenseItem,
  GoogleAuthConfig,
  NLParseResponse,
  Place,
  PlaceCategory,
  PlanMapData,
  PreferredTransportMode,
  RecommendationResponse,
  ReplanRequestPayload,
  ReplanResponse,
  SavedTripProfile,
  StayTierPref,
  TransportOriginsResponse,
  TransportRankResponse,
  TripPlan,
  TripProfileInput,
} from "./types";

const API_BASE = (process.env.NEXT_PUBLIC_API_URL || "").replace(/\/+$/, "");

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const isGet = !init?.method || init.method.toUpperCase() === "GET";
  const url = `${API_BASE}${path}`;
  const reqInit: RequestInit = {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
  };

  let res = await fetch(url, reqInit);
  if (isGet && (res.status === 502 || res.status === 503 || res.status === 504)) {
    // Brief retry to ride through cold-start wakeups on free-tier hosting.
    await new Promise((resolve) => setTimeout(resolve, 1500));
    res = await fetch(url, reqInit);
  }

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") {
        message = body.detail;
      }
    } catch {
      // Ignore JSON parse failure on non-JSON error responses
    }
    throw new Error(message);
  }

  return res.json() as Promise<T>;
}

export function fetchGoogleAuthConfig(): Promise<GoogleAuthConfig> {
  return requestJson<GoogleAuthConfig>("/api/auth/config");
}

export function warmBackend(): void {
  if (!API_BASE) return;
  void fetch(`${API_BASE}/api/health`).catch(() => {});
}

export function verifyGoogleCredential(credential: string): Promise<AuthenticatedTraveler> {
  return requestJson<AuthenticatedTraveler>("/api/auth/google", {
    method: "POST",
    body: JSON.stringify({ credential }),
  });
}

export function fetchCities(): Promise<CityInfo[]> {
  return requestJson<CityInfo[]>("/api/cities");
}

export function fetchCityInfo(cityId = "jaipur"): Promise<CityInfo> {
  return requestJson<CityInfo>(`/api/cities/${encodeURIComponent(cityId)}`);
}

export function listSavedProfiles(
  limit = 12,
  travelerEmail?: string
): Promise<SavedTripProfile[]> {
  const params = new URLSearchParams({ limit: String(limit) });
  if (travelerEmail?.trim()) {
    params.set("traveler_email", travelerEmail.trim());
  }
  return requestJson<SavedTripProfile[]>(`/api/profiles?${params.toString()}`);
}

export function fetchPreviewPlaces(
  cityId = "jaipur",
  category?: PlaceCategory,
  limit = 6
): Promise<Place[]> {
  const params = new URLSearchParams({ city_id: cityId, limit: String(limit) });
  if (category) {
    params.set("category", category);
  }
  return requestJson<Place[]>(`/api/places/preview?${params.toString()}`);
}

export function parseProfileText(
  text: string,
  cityId = "jaipur"
): Promise<NLParseResponse> {
  return requestJson<NLParseResponse>("/api/profiles/parse", {
    method: "POST",
    body: JSON.stringify({ text, city_id: cityId }),
  });
}

export function saveProfile(profile: TripProfileInput): Promise<SavedTripProfile> {
  return requestJson<SavedTripProfile>("/api/profiles", {
    method: "POST",
    body: JSON.stringify(profile),
  });
}

export function updateProfile(
  profileId: string,
  profile: TripProfileInput
): Promise<SavedTripProfile> {
  return requestJson<SavedTripProfile>(`/api/profiles/${encodeURIComponent(profileId)}`, {
    method: "PUT",
    body: JSON.stringify(profile),
  });
}

export function getProfile(profileId: string): Promise<SavedTripProfile> {
  return requestJson<SavedTripProfile>(`/api/profiles/${encodeURIComponent(profileId)}`);
}

export function fetchAnchorStops(cityId = "jaipur", limit = 8): Promise<Place[]> {
  return requestJson<Place[]>(
    `/api/recommendations/anchors?city_id=${encodeURIComponent(cityId)}&limit=${limit}`
  );
}

export interface RecommendationQueryInput {
  city_id?: string;
  profile_id?: string | null;
  profile?: TripProfileInput | null;
  category?: PlaceCategory;
  anchor_place_id?: string | null;
  diet_filter?: DietPreference | null;
  budget_filter?: BudgetTierPref | null;
  stay_tier_filter?: StayTierPref | null;
  demo_mode?: boolean;
  limit?: number;
}

export function postRecommendations(
  payload: RecommendationQueryInput
): Promise<RecommendationResponse> {
  return requestJson<RecommendationResponse>("/api/recommendations", {
    method: "POST",
    body: JSON.stringify({
      city_id: payload.city_id ?? "jaipur",
      profile_id: payload.profile_id ?? null,
      profile: payload.profile ?? null,
      category: payload.category ?? null,
      anchor_place_id: payload.anchor_place_id ?? null,
      diet_filter: payload.diet_filter ?? null,
      budget_filter: payload.budget_filter ?? null,
      stay_tier_filter: payload.stay_tier_filter ?? null,
      demo_mode: payload.demo_mode ?? false,
      limit: payload.limit ?? 12,
    }),
  });
}

export function generatePlan(payload: {
  city_id?: string;
  profile_id?: string | null;
  profile?: TripProfileInput | null;
  demo_mode?: boolean;
  use_osrm?: boolean;
}): Promise<TripPlan> {
  return requestJson<TripPlan>("/api/plans/generate", {
    method: "POST",
    body: JSON.stringify({
      city_id: payload.city_id ?? "jaipur",
      profile_id: payload.profile_id ?? null,
      profile: payload.profile ?? null,
      demo_mode: payload.demo_mode ?? false,
      use_osrm: payload.use_osrm ?? false,
      save: true,
    }),
  });
}

export function fetchLatestPlanForProfile(profileId: string): Promise<TripPlan> {
  return requestJson<TripPlan>(
    `/api/plans/by-profile/${encodeURIComponent(profileId)}`
  );
}

export function fetchPlanById(planId: string): Promise<TripPlan> {
  return requestJson<TripPlan>(`/api/plans/${encodeURIComponent(planId)}`);
}

export function swapPlanStop(
  planId: string,
  dayNumber: number,
  oldPlaceId: string,
  newPlaceId: string
): Promise<TripPlan> {
  return requestJson<TripPlan>(`/api/plans/${encodeURIComponent(planId)}/swap`, {
    method: "POST",
    body: JSON.stringify({
      day_number: dayNumber,
      old_place_id: oldPlaceId,
      new_place_id: newPlaceId,
    }),
  });
}

export function replanPlanDay(
  planId: string,
  payload: ReplanRequestPayload
): Promise<ReplanResponse> {
  return requestJson<ReplanResponse>(`/api/plans/${encodeURIComponent(planId)}/replan`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchPlanMapData(planId: string): Promise<PlanMapData> {
  return requestJson<PlanMapData>(`/api/plans/${encodeURIComponent(planId)}/map-data`);
}

export function fetchTransportOrigins(cityId = "jaipur"): Promise<TransportOriginsResponse> {
  return requestJson<TransportOriginsResponse>(
    `/api/transport/origins?city_id=${encodeURIComponent(cityId)}`
  );
}

export function rankTransportOptions(payload: {
  city_id?: string;
  origin_id: string;
  profile_id?: string | null;
  profile?: TripProfileInput | null;
  preferred_mode?: PreferredTransportMode;
}): Promise<TransportRankResponse> {
  return requestJson<TransportRankResponse>("/api/transport/rank", {
    method: "POST",
    body: JSON.stringify({
      city_id: payload.city_id ?? "jaipur",
      origin_id: payload.origin_id,
      profile_id: payload.profile_id ?? null,
      profile: payload.profile ?? null,
      preferred_mode: payload.preferred_mode ?? "any",
    }),
  });
}

export function fetchBudgetSummary(
  planId: string,
  options?: {
    bufferPct?: number;
    originId?: string | null;
    transportOptionId?: string | null;
  }
): Promise<BudgetSummaryResponse> {
  const params = new URLSearchParams();
  if (options?.bufferPct !== undefined) {
    params.set("buffer_pct", String(options.bufferPct));
  }
  if (options?.originId && options?.transportOptionId) {
    params.set("origin_id", options.originId);
    params.set("transport_option_id", options.transportOptionId);
  }
  const qs = params.toString();
  return requestJson<BudgetSummaryResponse>(
    `/api/budget/${encodeURIComponent(planId)}${qs ? `?${qs}` : ""}`
  );
}

export function recordExpense(payload: ExpenseCreatePayload): Promise<ExpenseItem> {
  return requestJson<ExpenseItem>("/api/budget/expenses", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function deleteExpense(expenseId: string): Promise<{ deleted: boolean; expense_id: string }> {
  return requestJson<{ deleted: boolean; expense_id: string }>(
    `/api/budget/expenses/${encodeURIComponent(expenseId)}`,
    { method: "DELETE" }
  );
}

export function fetchCitySafety(cityId = "jaipur"): Promise<CitySafetyResponse> {
  return requestJson<CitySafetyResponse>(
    `/api/safety?city_id=${encodeURIComponent(cityId)}`
  );
}


export function bootstrapDemoTrip(cityId = "jaipur"): Promise<import("./types").DemoBootstrapResponse> {
  return requestJson<import("./types").DemoBootstrapResponse>(
    `/api/demo/bootstrap?city_id=${encodeURIComponent(cityId)}`,
    { method: "POST" }
  );
}
