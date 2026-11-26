import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { DayReplanPanel } from "@/components/plan/DayReplanPanel";
import { SafetyView } from "@/components/safety/SafetyView";
import type { CitySafetyResponse, PlanDay, Place, ReplanResponse, TripPlan } from "@/lib/types";

const BASE_PLACE: Place = {
  place_id: "jaipur-attraction-amber",
  city: "jaipur",
  name: "Amber Fort",
  name_local: "",
  category: "attraction",
  subcategory: "fort_palace",
  lat: 26.9861,
  lon: 75.8504,
  area: "Amer & Jal Mahal",
  address: "",
  vibes: ["heritage"],
  suitable_groups: ["couple"],
  stay_tier: "",
  diet_tags: [],
  budget_tier: "mid",
  price_min_inr: 100,
  price_max_inr: 500,
  entry_fee_inr: 200,
  price_is_estimate: true,
  opening_hours_osm: "",
  typical_open_time: "08:00",
  typical_close_time: "17:30",
  hours_is_estimate: false,
  best_time_of_day: "morning",
  estimated_duration_min: 120,
  mobility_access: "moderate_stairs",
  crowd_level: "high",
  indoor_outdoor: "outdoor",
  phone: "",
  website: "",
  wikidata_id: "",
  wikimedia_commons: "",
  image_attribution: "",
  osm_type: "way",
  osm_id: 1,
  osm_tags_summary: "{}",
  short_description: "Hilltop fort.",
  estimated_fields: ["price_range"],
  popularity_rank_score: 90,
  source: "osm:overpass",
  verified: false,
  last_verified_date: "",
  confidence: "high",
};

const MOCK_DAY: PlanDay = {
  day_number: 1,
  title: "Day 1: Amer & Jal Mahal",
  zone_focus: "Amer & Jal Mahal",
  stops: [
    {
      order_index: 0,
      role: "stay_start",
      place: { ...BASE_PLACE, place_id: "stay-1", name: "Haveli Stay", category: "stay" },
      arrival_min: 540,
      departure_min: 540,
      arrival_time: "09:00",
      departure_time: "09:00",
      duration_min: 0,
      open_min: 0,
      close_min: 1439,
      estimated_cost_inr: 4000,
      cost_is_estimate: true,
      score: 80,
      why_this: "Base",
    },
    {
      order_index: 1,
      role: "attraction",
      place: BASE_PLACE,
      arrival_min: 570,
      departure_min: 690,
      arrival_time: "09:30",
      departure_time: "11:30",
      duration_min: 120,
      open_min: 480,
      close_min: 1050,
      estimated_cost_inr: 200,
      cost_is_estimate: true,
      score: 88,
      why_this: "Great fort",
    },
  ],
  legs: [],
  tips: [],
  alternatives: [],
  attractions_count: 1,
  active_minutes: 150,
  total_distance_km: 10,
  total_travel_min: 30,
  stay_cost_inr: 4000,
  food_cost_inr: 0,
  entry_cost_inr: 200,
  transport_cost_inr: 150,
  estimated_total_inr: 4350,
};

const MOCK_PLAN: TripPlan = {
  plan_id: "plan_m7demo",
  city_id: "jaipur",
  profile_id: null,
  profile_used: {
    city_id: "jaipur",
    traveler_name: "Demo",
    duration_days: 1,
    group_type: "couple",
    group_size: 2,
    has_seniors: false,
    has_kids: false,
    budget_tier: "mid",
    total_budget_inr: null,
    daily_budget_inr: 8000,
    vibes: ["heritage"],
    pace: "moderate",
    mobility: "moderate",
    diet: "any",
    stay_tier: "mid",
    season: "post_monsoon",
    source_text: "",
    parser_mode: "manual",
  },
  base_stay: MOCK_DAY.stops[0].place,
  stay_nightly_inr: 4000,
  stay_why_this: "Central",
  days: [MOCK_DAY],
  total_estimated_cost_inr: 4350,
  total_distance_km: 10,
  demo_mode: false,
  routing_mode: "haversine_estimate",
  local_search_swaps_applied: 0,
  validation: { passed: true, checks_run: ["hours"], violations: [], warnings: [] },
  created_at: "2026-11-27T00:00:00Z",
};

const MOCK_SAFETY: CitySafetyResponse = {
  city_id: "jaipur",
  meta: { last_curated: "2026-11-27" },
  emergency_numbers: [
    {
      id: "emg-112",
      label: "All-in-One Emergency Helpline (ERSS)",
      number: "112",
      description: "Police, fire, and medical.",
      availability: "24x7",
      source: "curated:raahi",
      verified: false,
      last_verified_date: "",
      confidence: "high",
    },
  ],
  area_cautions: [
    {
      id: "caution-nahargarh",
      area: "Nahargarh & Hills",
      severity: "high",
      best_hours_note: "Descend after sunset",
      summary: "Dark hill road after evening.",
      advice: "Pre-arrange return cab.",
      source: "curated:raahi",
      verified: false,
      last_verified_date: "",
      confidence: "high",
    },
  ],
  scam_warnings: [
    {
      id: "scam-monument-closed",
      title: "'The Fort Is Closed Today' Detour",
      risk_level: "high",
      where_common: "Hawa Mahal approach",
      how_it_works: "Touts claim gate closed and suggest gem shops.",
      how_to_avoid: "Verify at the official gate counter.",
      source: "curated:raahi",
      verified: false,
      last_verified_date: "",
      confidence: "high",
    },
  ],
};

describe("Raahi Milestone 7 Dynamic Re-plan & Safety UI", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.restoreAllMocks();
  });

  it("triggers rain replanning on DayReplanPanel and displays adapted summary", async () => {
    const replanResp: ReplanResponse = {
      plan: MOCK_PLAN,
      reason: "rain",
      day_number: 1,
      changes_made: ["Rain swap: replaced outdoor 'Amber Fort' with sheltered 'Albert Hall Museum'."],
      dropped_place_names: ["Amber Fort"],
      added_place_names: ["Albert Hall Museum"],
      new_start_time: "09:00",
    };

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        if (String(input).includes("/replan")) {
          return new Response(JSON.stringify(replanResp), { status: 200 });
        }
        return new Response("Not found", { status: 404 });
      })
    );

    const onUpdated = vi.fn();
    render(<DayReplanPanel planId="plan_m7demo" day={MOCK_DAY} onPlanUpdated={onUpdated} />);

    fireEvent.click(screen.getByRole("button", { name: /Switch to Rain-Safe/i }));

    await waitFor(() => {
      expect(screen.getByText(/Day 1 Adapted \(rain\)/i)).toBeInTheDocument();
      expect(screen.getByText(/Albert Hall Museum/i)).toBeInTheDocument();
      expect(onUpdated).toHaveBeenCalledTimes(1);
    });
  });

  it("renders SafetyView with emergency dial numbers, area cautions, and scam warnings", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        if (String(input).includes("/api/safety")) {
          return new Response(JSON.stringify(MOCK_SAFETY), { status: 200 });
        }
        return new Response("Not found", { status: 404 });
      })
    );

    render(<SafetyView />);

    await waitFor(() => {
      expect(screen.getByRole("link", { name: /Dial 112/i })).toHaveAttribute("href", "tel:112");
      expect(screen.getByText(/Nahargarh & Hills/i)).toBeInTheDocument();
      expect(screen.getByText(/'The Fort Is Closed Today' Detour/i)).toBeInTheDocument();
    });
  });
});
