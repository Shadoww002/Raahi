import type {
  CityInfo,
  NLParseResponse,
  Place,
  PlaceCategory,
  SavedTripProfile,
  TripProfileInput,
} from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
  });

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

export function fetchCityInfo(cityId = "jaipur"): Promise<CityInfo> {
  return requestJson<CityInfo>(`/api/cities/${encodeURIComponent(cityId)}`);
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
