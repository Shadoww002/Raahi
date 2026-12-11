import {
  getStoredTravelerSession,
  PLAN_STORAGE_KEY,
  PROFILE_STORAGE_KEY,
  SESSION_TOKEN_KEY,
  setStoredCityId,
  setStoredTravelerSession,
} from "./city";
import type {
  AssistantQueryRequestPayload,
  AssistantQueryResponse,
  AuthSessionResponse,
  AuthenticatedTraveler,
  BudgetSummaryResponse,
  BudgetTierPref,
  ChatEditResponse,
  CityInfo,
  CitySafetyResponse,
  DemoBootstrapResponse,
  DietPreference,
  ExpenseCreatePayload,
  ExpenseItem,
  GoogleAuthConfig,
  MultiCityCircuitRequestPayload,
  MultiCityCircuitResponse,
  NLParseResponse,
  Place,
  PlaceCategory,
  PlanChangeDiff,
  PlanEditRequestPayload,
  PlanMapData,
  PreferredTransportMode,
  RecommendationResponse,
  ReplanRequestPayload,
  ReplanResponse,
  SavedPlaceItem,
  SavedTripProfile,
  ShareLinkResponse,
  StayTierPref,
  TransportOriginsResponse,
  TransportRankResponse,
  TripPlan,
  TripProfileInput,
} from "./types";

const API_BASE = (process.env.NEXT_PUBLIC_API_URL || "").replace(/\/+$/, "");

let pendingGuestSessionPromise: Promise<string | null> | null = null;

function getStoredSessionToken(): string | null {
  if (typeof window === "undefined") return null;
  const tok = window.localStorage.getItem(SESSION_TOKEN_KEY);
  return tok && tok.trim() ? tok.trim() : null;
}

export function setStoredSessionToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token && token.trim()) {
    window.localStorage.setItem(SESSION_TOKEN_KEY, token.trim());
  } else {
    window.localStorage.removeItem(SESSION_TOKEN_KEY);
  }
}

export async function ensureGuestSession(forceRefresh = false): Promise<string | null> {
  const existing = getStoredSessionToken();
  if (existing && !forceRefresh) return existing;
  if (typeof window === "undefined") return null;

  if (!pendingGuestSessionPromise || forceRefresh) {
    pendingGuestSessionPromise = (async () => {
      try {
        const stored = getStoredTravelerSession();
        const res = await fetch(`${API_BASE}/api/auth/guest`, {
          method: "POST",
          credentials: "include",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            name: stored.name || "Guest",
            origin_city: stored.originCity || "",
          }),
        });
        if (!res.ok) return null;
        const data = (await res.json()) as AuthSessionResponse | { token?: string };
        if (data?.token) {
          setStoredSessionToken(data.token);
          return data.token;
        }
        return null;
      } catch {
        return null;
      } finally {
        pendingGuestSessionPromise = null;
      }
    })();
  }

  return pendingGuestSessionPromise;
}

interface RequestOptions extends RequestInit {
  requiresAuth?: boolean;
}

export function extractApiErrorMessage(body: unknown, status: number): string {
  if (body && typeof body === "object") {
    const record = body as { detail?: unknown; message?: unknown };
    if (typeof record.detail === "string" && record.detail.trim()) {
      return record.detail.trim();
    }
    if (Array.isArray(record.detail)) {
      const parts = record.detail
        .map((item) => {
          if (typeof item === "string") return item.trim();
          if (item && typeof item === "object" && "msg" in item) {
            const rawMsg = (item as { msg?: unknown }).msg;
            if (typeof rawMsg === "string") {
              return rawMsg.replace(/^Value error,\s*/i, "").trim();
            }
          }
          return "";
        })
        .filter(Boolean);
      if (parts.length > 0) {
        return parts.join("; ");
      }
    }
    if (typeof record.message === "string" && record.message.trim()) {
      return record.message.trim();
    }
  }
  return `Request failed (${status})`;
}

const IDEMPOTENT_RETRY_PREFIXES = [
  "/api/profiles/parse",
  "/api/recommendations",
  "/api/transport/rank",
  "/api/plans/generate",
];

function shouldRetryTransient(path: string, isGet: boolean, status: number): boolean {
  if (status !== 502 && status !== 503 && status !== 504) {
    return false;
  }
  if (isGet) {
    return true;
  }
  return IDEMPOTENT_RETRY_PREFIXES.some((prefix) => path.startsWith(prefix));
}

async function requestJson<T>(path: string, init?: RequestOptions): Promise<T> {
  const isGet = !init?.method || init.method.toUpperCase() === "GET";
  const requiresAuth = init?.requiresAuth ?? false;
  const url = `${API_BASE}${path}`;

  let token = getStoredSessionToken();
  if (requiresAuth && !token) {
    token = await ensureGuestSession();
  }

  const makeInit = (tok: string | null): RequestInit => {
    const { requiresAuth: _omit, ...rest } = init || {};
    return {
      ...rest,
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        ...(tok ? { Authorization: `Bearer ${tok}` } : {}),
        ...(init?.headers || {}),
      },
    };
  };

  let res = await fetch(url, makeInit(token));
  if (requiresAuth && res.status === 401) {
    const refreshed = await ensureGuestSession(true);
    if (refreshed) {
      res = await fetch(url, makeInit(refreshed));
    }
  }
  if (shouldRetryTransient(path, isGet, res.status)) {
    await new Promise((resolve) => setTimeout(resolve, 1500));
    res = await fetch(url, makeInit(getStoredSessionToken()));
  }

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      message = extractApiErrorMessage(body, res.status);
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

export async function startGuestSession(
  name = "Guest",
  originCity = ""
): Promise<AuthSessionResponse> {
  const data = await requestJson<AuthSessionResponse>("/api/auth/guest", {
    method: "POST",
    body: JSON.stringify({ name: name.trim() || "Guest", origin_city: originCity.trim() }),
  });
  if (data.token) {
    setStoredSessionToken(data.token);
  }
  return data;
}

export async function verifyGoogleCredential(credential: string): Promise<AuthenticatedTraveler> {
  const raw = await requestJson<AuthSessionResponse | AuthenticatedTraveler>("/api/auth/google", {
    method: "POST",
    body: JSON.stringify({ credential }),
  });
  if ("token" in raw && raw.user) {
    setStoredSessionToken(raw.token);
    return raw.user;
  }
  return raw as AuthenticatedTraveler;
}

export async function logoutSession(): Promise<void> {
  setStoredSessionToken(null);
  try {
    await requestJson<{ logged_out: boolean }>("/api/auth/logout", { method: "POST" });
  } catch {
    // Clear client session even if network is offline
  }
}

export function fetchCities(): Promise<CityInfo[]> {
  return requestJson<CityInfo[]>("/api/cities");
}

export function fetchCityInfo(cityId = "jaipur"): Promise<CityInfo> {
  return requestJson<CityInfo>(`/api/cities/${encodeURIComponent(cityId)}`);
}

export function listSavedProfiles(limit = 12): Promise<SavedTripProfile[]> {
  const params = new URLSearchParams({ limit: String(limit) });
  return requestJson<SavedTripProfile[]>(`/api/profiles?${params.toString()}`, {
    requiresAuth: true,
  });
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
    requiresAuth: true,
    body: JSON.stringify(profile),
  });
}

export function updateProfile(
  profileId: string,
  profile: TripProfileInput
): Promise<SavedTripProfile> {
  return requestJson<SavedTripProfile>(`/api/profiles/${encodeURIComponent(profileId)}`, {
    method: "PUT",
    requiresAuth: true,
    body: JSON.stringify(profile),
  });
}

export function deleteProfile(profileId: string): Promise<{ deleted: boolean; profile_id: string }> {
  return requestJson<{ deleted: boolean; profile_id: string }>(
    `/api/profiles/${encodeURIComponent(profileId)}`,
    { method: "DELETE", requiresAuth: true }
  );
}

export function getProfile(profileId: string): Promise<SavedTripProfile> {
  return requestJson<SavedTripProfile>(`/api/profiles/${encodeURIComponent(profileId)}`, {
    requiresAuth: true,
  });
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
    requiresAuth: Boolean(payload.profile_id),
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

export function listMyPlans(limit = 20): Promise<TripPlan[]> {
  return requestJson<TripPlan[]>(`/api/plans?limit=${limit}`, { requiresAuth: true });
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
    requiresAuth: true,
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

export function generateMultiCityCircuit(
  payload: MultiCityCircuitRequestPayload
): Promise<MultiCityCircuitResponse> {
  return requestJson<MultiCityCircuitResponse>("/api/plans/circuit", {
    method: "POST",
    requiresAuth: Boolean(payload.save_legs),
    body: JSON.stringify(payload),
  });
}

export function fetchLatestPlanForProfile(profileId: string): Promise<TripPlan> {
  return requestJson<TripPlan>(
    `/api/plans/by-profile/${encodeURIComponent(profileId)}`,
    { requiresAuth: true }
  );
}

export function fetchPlanById(planId: string): Promise<TripPlan> {
  return requestJson<TripPlan>(`/api/plans/${encodeURIComponent(planId)}`, {
    requiresAuth: true,
  });
}

export function fetchSharedPlan(shareToken: string): Promise<TripPlan> {
  return requestJson<TripPlan>(`/api/plans/shared/${encodeURIComponent(shareToken)}`);
}

export function sharePlan(planId: string): Promise<ShareLinkResponse> {
  return requestJson<ShareLinkResponse>(`/api/plans/${encodeURIComponent(planId)}/share`, {
    method: "POST",
    requiresAuth: true,
  });
}

export function swapPlanStop(
  planId: string,
  dayNumber: number,
  oldPlaceId: string,
  newPlaceId: string
): Promise<TripPlan> {
  return requestJson<TripPlan>(`/api/plans/${encodeURIComponent(planId)}/swap`, {
    method: "POST",
    requiresAuth: true,
    body: JSON.stringify({
      day_number: dayNumber,
      old_place_id: oldPlaceId,
      new_place_id: newPlaceId,
    }),
  });
}

export function previewPlanEdit(
  planId: string,
  payload: PlanEditRequestPayload
): Promise<PlanChangeDiff> {
  return requestJson<PlanChangeDiff>(
    `/api/plans/${encodeURIComponent(planId)}/edit-preview`,
    {
      method: "POST",
      requiresAuth: true,
      body: JSON.stringify(payload),
    }
  );
}

export function editPlan(
  planId: string,
  payload: PlanEditRequestPayload
): Promise<TripPlan> {
  return requestJson<TripPlan>(`/api/plans/${encodeURIComponent(planId)}/edit`, {
    method: "POST",
    requiresAuth: true,
    body: JSON.stringify(payload),
  });
}

export function chatEditPlan(
  planId: string,
  message: string,
  options?: { activeDayNumber?: number; previewOnly?: boolean }
): Promise<ChatEditResponse> {
  return requestJson<ChatEditResponse>(`/api/plans/${encodeURIComponent(planId)}/chat-edit`, {
    method: "POST",
    requiresAuth: true,
    body: JSON.stringify({
      message,
      active_day_number: options?.activeDayNumber ?? 1,
      preview_only: options?.previewOnly ?? false,
    }),
  });
}

export function queryTravelAssistant(
  payload: AssistantQueryRequestPayload
): Promise<AssistantQueryResponse> {
  return requestJson<AssistantQueryResponse>("/api/assistant/query", {
    method: "POST",
    requiresAuth: true,
    body: JSON.stringify(payload),
  });
}

export function listSavedPlaces(cityId?: string): Promise<SavedPlaceItem[]> {
  const qs = cityId ? `?city_id=${encodeURIComponent(cityId)}` : "";
  return requestJson<SavedPlaceItem[]>(`/api/saved-places${qs}`, {
    requiresAuth: true,
  });
}

export function savePlaceBookmark(
  placeId: string,
  cityId: string,
  note = ""
): Promise<SavedPlaceItem> {
  return requestJson<SavedPlaceItem>("/api/saved-places", {
    method: "POST",
    requiresAuth: true,
    body: JSON.stringify({ place_id: placeId, city_id: cityId, note }),
  });
}

export function removeSavedPlace(
  placeId: string
): Promise<{ deleted: boolean; place_id: string }> {
  return requestJson<{ deleted: boolean; place_id: string }>(
    `/api/saved-places/${encodeURIComponent(placeId)}`,
    {
      method: "DELETE",
      requiresAuth: true,
    }
  );
}

export function undoPlan(planId: string): Promise<TripPlan> {
  return requestJson<TripPlan>(`/api/plans/${encodeURIComponent(planId)}/undo`, {
    method: "POST",
    requiresAuth: true,
  });
}

export function replanPlanDay(
  planId: string,
  payload: ReplanRequestPayload
): Promise<ReplanResponse> {
  return requestJson<ReplanResponse>(`/api/plans/${encodeURIComponent(planId)}/replan`, {
    method: "POST",
    requiresAuth: true,
    body: JSON.stringify(payload),
  });
}

export function fetchPlanMapData(planId: string): Promise<PlanMapData> {
  return requestJson<PlanMapData>(`/api/plans/${encodeURIComponent(planId)}/map-data`, {
    requiresAuth: true,
  });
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
    requiresAuth: Boolean(payload.profile_id),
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
    `/api/budget/${encodeURIComponent(planId)}${qs ? `?${qs}` : ""}`,
    { requiresAuth: true }
  );
}

export function recordExpense(payload: ExpenseCreatePayload): Promise<ExpenseItem> {
  return requestJson<ExpenseItem>("/api/budget/expenses", {
    method: "POST",
    requiresAuth: true,
    body: JSON.stringify(payload),
  });
}

export function deleteExpense(expenseId: string): Promise<{ deleted: boolean; expense_id: string }> {
  return requestJson<{ deleted: boolean; expense_id: string }>(
    `/api/budget/expenses/${encodeURIComponent(expenseId)}`,
    { method: "DELETE", requiresAuth: true }
  );
}

export function fetchCitySafety(cityId = "jaipur"): Promise<CitySafetyResponse> {
  return requestJson<CitySafetyResponse>(
    `/api/safety?city_id=${encodeURIComponent(cityId)}`
  );
}

export async function bootstrapDemoTrip(cityId = "jaipur"): Promise<DemoBootstrapResponse> {
  const res = await requestJson<DemoBootstrapResponse>(
    `/api/demo/bootstrap?city_id=${encodeURIComponent(cityId)}`,
    { method: "POST", requiresAuth: true }
  );
  if (typeof window !== "undefined" && res?.plan?.plan_id) {
    window.localStorage.setItem(PROFILE_STORAGE_KEY, res.profile.profile_id);
    window.localStorage.setItem(PLAN_STORAGE_KEY, res.plan.plan_id);
    window.localStorage.setItem("raahi_demo_mode", "true");
    setStoredCityId(res.city_id);
    if (!getStoredTravelerSession().signedIn) {
      setStoredTravelerSession(res.profile.traveler_name || "Guest", "", {
        authProvider: "guest",
      });
    }
    window.dispatchEvent(new Event("raahi-demo-changed"));
    window.dispatchEvent(new Event("raahi-trip-changed"));
  }
  return res;
}
