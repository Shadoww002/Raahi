import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { PlanView } from "@/components/plan/PlanView";
import type { Place, TripPlan } from "@/lib/types";

const BASE_STAY: Place = {
  place_id: "jaipur-stay-mandawa-haveli-w396925593",
  city: "jaipur",
  name: "Mandawa Haveli",
  name_local: "",
  category: "stay",
  subcategory: "heritage_haveli",
  lat: 26.9224,
  lon: 75.8061,
  area: "Bani Park & Station",
  address: "",
  vibes: ["heritage"],
  suitable_groups: ["solo", "couple", "family", "group"],
  stay_tier: "heritage_haveli",
  diet_tags: [],
  budget_tier: "mid",
  price_min_inr: 4000,
  price_max_inr: 11000,
  entry_fee_inr: null,
  price_is_estimate: true,
  opening_hours_osm: "",
  typical_open_time: "00:00",
  typical_close_time: "23:59",
  hours_is_estimate: true,
  best_time_of_day: "any",
  estimated_duration_min: 0,
  mobility_access: "unknown",
  crowd_level: "medium",
  indoor_outdoor: "indoor",
  phone: "",
  website: "",
  wikidata_id: "",
  wikimedia_commons: "",
  image_attribution: "",
  osm_type: "way",
  osm_id: 396925593,
  osm_tags_summary: "{}",
  short_description: "Heritage Haveli in Bani Park & Station.",
  estimated_fields: ["price_range"],
  popularity_rank_score: 45,
  source: "osm:overpass",
  verified: false,
  last_verified_date: "",
  confidence: "high",
};

const AMBER_FORT: Place = {
  ...BASE_STAY,
  place_id: "jaipur-attraction-amber-fort-r2591473",
  name: "Amber Fort",
  category: "attraction",
  subcategory: "fort_palace",
  stay_tier: "",
  area: "Amer & Jal Mahal",
  lat: 26.9861,
  lon: 75.8504,
  typical_open_time: "08:00",
  typical_close_time: "17:30",
  hours_is_estimate: false,
  estimated_duration_min: 120,
};

const LUNCH_SPOT: Place = {
  ...BASE_STAY,
  place_id: "jaipur-food-tea-house",
  name: "Tea House",
  category: "food",
  subcategory: "cafe",
  stay_tier: "",
  area: "MI Road & C-Scheme",
  price_min_inr: 250,
  price_max_inr: 700,
  estimated_duration_min: 45,
};

const MOCK_PLAN: TripPlan = {
  plan_id: "plan_mock123",
  city_id: "jaipur",
  profile_id: null,
  profile_used: {
    city_id: "jaipur",
    traveler_name: "Family Demo",
    duration_days: 2,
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
  base_stay: BASE_STAY,
  stay_nightly_inr: 7500,
  stay_why_this: "Matches heritage haveli stay tier.",
  days: [
    {
      day_number: 1,
      title: "Day 1: Amer & Jal Mahal",
      zone_focus: "Amer & Jal Mahal",
      stops: [
        {
          order_index: 0,
          role: "stay_start",
          place: BASE_STAY,
          arrival_min: 540,
          departure_min: 540,
          arrival_time: "09:00",
          departure_time: "09:00",
          duration_min: 0,
          open_min: 0,
          close_min: 1439,
          estimated_cost_inr: 7500,
          cost_is_estimate: true,
          score: 70,
          why_this: "Base stay",
        },
        {
          order_index: 1,
          role: "attraction",
          place: AMBER_FORT,
          arrival_min: 575,
          departure_min: 695,
          arrival_time: "09:35",
          departure_time: "11:35",
          duration_min: 120,
          open_min: 480,
          close_min: 1050,
          estimated_cost_inr: 400,
          cost_is_estimate: true,
          score: 80,
          why_this: "Matches your heritage vibes (+22.5).",
        },
        {
          order_index: 2,
          role: "lunch",
          place: LUNCH_SPOT,
          arrival_min: 725,
          departure_min: 770,
          arrival_time: "12:05",
          departure_time: "12:50",
          duration_min: 45,
          open_min: 510,
          close_min: 1320,
          estimated_cost_inr: 1900,
          cost_is_estimate: true,
          score: 75,
          why_this: "Vegetarian friendly cafe near route.",
        },
      ],
      legs: [
        {
          from_place_id: BASE_STAY.place_id,
          to_place_id: AMBER_FORT.place_id,
          from_name: BASE_STAY.name,
          to_name: AMBER_FORT.name,
          distance_km: 11.2,
          travel_min: 31,
          travel_source: "haversine_estimate",
          travel_is_estimate: true,
          geometry_coords: [],
        },
        {
          from_place_id: AMBER_FORT.place_id,
          to_place_id: LUNCH_SPOT.place_id,
          from_name: AMBER_FORT.name,
          to_name: LUNCH_SPOT.name,
          distance_km: 8.4,
          travel_min: 23,
          travel_source: "haversine_estimate",
          travel_is_estimate: true,
          geometry_coords: [],
        },
      ],
      tips: [],
      alternatives: [
        { ...AMBER_FORT, place_id: "jaipur-attraction-city-palace", name: "City Palace" },
      ],
      attractions_count: 1,
      active_minutes: 219,
      total_distance_km: 19.6,
      total_travel_min: 54,
      stay_cost_inr: 7500,
      food_cost_inr: 1900,
      entry_cost_inr: 400,
      transport_cost_inr: 392,
      estimated_total_inr: 10192,
    },
    {
      day_number: 2,
      title: "Day 2: Walled City / Pink City",
      zone_focus: "Walled City / Pink City",
      stops: [
        {
          order_index: 0,
          role: "stay_start",
          place: BASE_STAY,
          arrival_min: 540,
          departure_min: 540,
          arrival_time: "09:00",
          departure_time: "09:00",
          duration_min: 0,
          open_min: 0,
          close_min: 1439,
          estimated_cost_inr: 7500,
          cost_is_estimate: true,
          score: 70,
          why_this: "Base stay",
        },
      ],
      legs: [],
      tips: [],
      alternatives: [],
      attractions_count: 0,
      active_minutes: 0,
      total_distance_km: 0,
      total_travel_min: 0,
      stay_cost_inr: 7500,
      food_cost_inr: 0,
      entry_cost_inr: 0,
      transport_cost_inr: 0,
      estimated_total_inr: 7500,
    },
  ],
  total_estimated_cost_inr: 17692,
  total_distance_km: 19.6,
  demo_mode: false,
  routing_mode: "haversine_estimate",
  local_search_swaps_applied: 1,
  validation: {
    passed: true,
    checks_run: ["day_count", "hours", "budget"],
    violations: [],
    warnings: [],
  },
  created_at: "2026-11-26T00:00:00Z",
};

describe("Raahi Milestone 3 Plan View UI", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.restoreAllMocks();
  });

  it("renders generated multi-day plan, constraint badge, travel legs, and switches days", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/plans/generate")) {
          return new Response(JSON.stringify(MOCK_PLAN), { status: 200 });
        }
        return new Response("Not found", { status: 404 });
      })
    );

    render(<PlanView />);

    await waitFor(() => {
      expect(screen.getByText(/3\/3 Constraints Verified/i)).toBeInTheDocument();
      expect(screen.getByRole("heading", { name: "Amber Fort" })).toBeInTheDocument();
      expect(screen.getByText(/31 min · 11\.2 km/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("tab", { name: /Day 2/i }));
    expect(screen.getByRole("heading", { name: /Day 2: Walled City \/ Pink City/i })).toBeInTheDocument();
  });
});
