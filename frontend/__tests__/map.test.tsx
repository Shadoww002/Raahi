import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { RouteMapView } from "@/components/map/RouteMapView";
import {
  buildDayRoutePolyline,
  interpolateRouteAtProgress,
} from "@/lib/routeAnimation";
import type { Place, PlanDay, PlanMapData } from "@/lib/types";

const BASE_PLACE: Place = {
  place_id: "jaipur-stay-mandawa",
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
  osm_id: 1,
  osm_tags_summary: "{}",
  short_description: "Heritage Haveli in Bani Park.",
  estimated_fields: [],
  popularity_rank_score: 45,
  source: "osm:overpass",
  verified: false,
  last_verified_date: "",
  confidence: "high",
};

const DAY_ONE: PlanDay = {
  day_number: 1,
  title: "Day 1: Walled City / Pink City",
  zone_focus: "Walled City / Pink City",
  stops: [
    {
      order_index: 0,
      role: "stay_start",
      place: BASE_PLACE,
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
      place: {
        ...BASE_PLACE,
        place_id: "jaipur-attraction-hawa-mahal",
        name: "Hawa Mahal",
        category: "attraction",
        subcategory: "monument",
        lat: 26.9239,
        lon: 75.8269,
        area: "Walled City / Pink City",
      },
      arrival_min: 560,
      departure_min: 620,
      arrival_time: "09:20",
      departure_time: "10:20",
      duration_min: 60,
      open_min: 540,
      close_min: 1050,
      estimated_cost_inr: 200,
      cost_is_estimate: true,
      score: 84,
      why_this: "Matches your heritage vibes (+22.5).",
    },
  ],
  legs: [
    {
      from_place_id: "jaipur-stay-mandawa",
      to_place_id: "jaipur-attraction-hawa-mahal",
      from_name: "Mandawa Haveli",
      to_name: "Hawa Mahal",
      distance_km: 2.8,
      travel_min: 8,
      travel_source: "haversine_estimate",
      travel_is_estimate: true,
      geometry_coords: [
        [75.8061, 26.9224],
        [75.8269, 26.9239],
      ],
    },
  ],
  tips: [],
  alternatives: [],
  attractions_count: 1,
  active_minutes: 68,
  total_distance_km: 2.8,
  total_travel_min: 8,
  stay_cost_inr: 7500,
  food_cost_inr: 0,
  entry_cost_inr: 200,
  transport_cost_inr: 56,
  estimated_total_inr: 7756,
};

const MOCK_MAP_DATA: PlanMapData = {
  plan: {
    plan_id: "plan_map123",
    city_id: "jaipur",
    profile_id: null,
    profile_used: {
      city_id: "jaipur",
      traveler_name: "Tester",
      duration_days: 1,
      group_type: "couple",
      group_size: 2,
      has_seniors: false,
      has_kids: false,
      budget_tier: "mid",
      total_budget_inr: null,
      daily_budget_inr: 8000,
      vibes: ["heritage", "food"],
      pace: "moderate",
      mobility: "moderate",
      diet: "veg",
      stay_tier: "heritage_haveli",
      season: "winter",
      source_text: "",
      parser_mode: "manual",
    },
    base_stay: BASE_PLACE,
    stay_nightly_inr: 7500,
    stay_why_this: "Heritage Haveli base",
    days: [DAY_ONE],
    total_estimated_cost_inr: 7756,
    total_distance_km: 2.8,
    demo_mode: false,
    routing_mode: "haversine_estimate",
    local_search_swaps_applied: 0,
    validation: { passed: true, checks_run: ["day_count"], violations: [], warnings: [] },
    created_at: "2026-11-26T00:00:00Z",
  },
  corridor_food_by_day: {
    "1": [
      {
        place: {
          ...BASE_PLACE,
          place_id: "jaipur-food-lassiwala",
          name: "Lassiwala",
          category: "food",
          subcategory: "street_food",
          lat: 26.915,
          lon: 75.819,
        },
        corridor_distance_km: 0.22,
        route_progress: 0.55,
        near_leg_index: 0,
        score: 79,
        why_this: "0.22 km off route (Leg 1) · Local street food.",
      },
    ],
  },
};

describe("Raahi Milestone 4 Route Animation & Map View", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.restoreAllMocks();
  });

  it("interpolates day polyline smoothly across [0, 1]", () => {
    const poly = buildDayRoutePolyline(DAY_ONE);
    expect(poly.stopMilestones).toHaveLength(2);
    expect(poly.stopMilestones[0].progress).toBe(0);
    expect(poly.stopMilestones[1].progress).toBeCloseTo(1, 4);

    const mid = interpolateRouteAtProgress(poly, 0.5);
    expect(mid.markerCoord[0]).toBeGreaterThan(75.8061);
    expect(mid.markerCoord[0]).toBeLessThan(75.8269);
    expect(mid.activeLegIndex).toBe(0);

    const end = interpolateRouteAtProgress(poly, 1.0);
    expect(end.activeStopIndex).toBe(1);
  });

  it("renders playback controls, day scrubber, leg travel time, and corridor food stops", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/plans/generate")) {
          return new Response(JSON.stringify(MOCK_MAP_DATA.plan), { status: 200 });
        }
        if (url.includes("/map-data")) {
          return new Response(JSON.stringify(MOCK_MAP_DATA), { status: 200 });
        }
        return new Response("Not found", { status: 404 });
      })
    );

    render(<RouteMapView />);

    await waitFor(() => {
      expect(screen.getByText(/Watch Your Jaipur Day Unfold/i)).toBeInTheDocument();
      expect(screen.getByText(/Leg 1: 8 min · 2\.8 km/i)).toBeInTheDocument();
      expect(screen.getByText("Lassiwala")).toBeInTheDocument();
    });

    // Advance scrubber to 70% -> crosses Lassiwala (0.55) and highlights "Along Route"
    const scrubber = screen.getByLabelText(/Day Scrubber/i);
    fireEvent.change(scrubber, { target: { value: "700" } });

    expect(screen.getByText(/Along Route/i)).toBeInTheDocument();

    // Jump to Next Stop -> activates Hawa Mahal stop card
    fireEvent.click(screen.getByRole("button", { name: /Next stop/i }));
    expect(screen.getByRole("heading", { name: "Hawa Mahal" })).toBeInTheDocument();
  });
});
