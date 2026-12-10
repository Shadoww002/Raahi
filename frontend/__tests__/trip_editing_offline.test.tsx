import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { BudgetView } from "@/components/budget/BudgetView";
import { PlaceCard } from "@/components/places/PlaceCard";
import { PlanView } from "@/components/plan/PlanView";
import type { BudgetSummaryResponse, Place, TripPlan } from "@/lib/types";

vi.mock("next/navigation", () => ({
  usePathname: () => "/plan",
}));

const BASE_PLACE: Place = {
  place_id: "jaipur-attraction-amber-fort-1",
  city: "jaipur",
  name: "Amber Fort",
  name_local: "आमेर दुर्ग",
  category: "attraction",
  subcategory: "fort_palace",
  lat: 26.9855,
  lon: 75.8513,
  area: "Amer & Jal Mahal",
  address: "",
  vibes: ["heritage"],
  suitable_groups: ["family", "couple", "solo"],
  stay_tier: "",
  diet_tags: [],
  budget_tier: "mid",
  price_min_inr: null,
  price_max_inr: null,
  entry_fee_inr: null,
  price_is_estimate: true,
  opening_hours_osm: "Mo-Su 08:00-17:30",
  typical_open_time: "08:00",
  typical_close_time: "17:30",
  hours_is_estimate: false,
  best_time_of_day: "morning",
  estimated_duration_min: 120,
  mobility_access: "moderate_stairs",
  crowd_level: "high",
  indoor_outdoor: "mixed",
  phone: "",
  website: "",
  wikidata_id: "Q456817",
  wikimedia_commons: "",
  image_attribution: "",
  osm_type: "way",
  osm_id: 1,
  osm_tags_summary: "{}",
  short_description: "Hilltop Rajput palace-fort.",
  estimated_fields: ["entry_fee"],
  popularity_rank_score: 99,
  source: "osm:overpass",
  verified: false,
  last_verified_date: "",
  confidence: "high",
  verification_status: "estimated",
  is_must_see: true,
  safety_note: "Avoid unofficial guide touts at main gate.",
};

const ALT_PLACE: Place = {
  ...BASE_PLACE,
  place_id: "jaipur-attraction-nahargarh-2",
  name: "Nahargarh Fort",
  is_evening_experience: true,
  safety_note: "",
};

const SAMPLE_PLAN: TripPlan = {
  plan_id: "plan_edit_1",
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
    daily_budget_inr: 7000,
    vibes: ["heritage"],
    pace: "moderate",
    mobility: "moderate",
    diet: "any",
    stay_tier: "mid",
    season: "winter",
    source_text: "",
    parser_mode: "manual",
  },
  base_stay: {
    ...BASE_PLACE,
    place_id: "jaipur-stay-1",
    name: "Mandawa Haveli",
    category: "stay",
    subcategory: "heritage_haveli",
    stay_tier: "heritage_haveli",
    safety_note: "",
  },
  stay_nightly_inr: 4500,
  stay_why_this: "Central",
  days: [
    {
      day_number: 1,
      date_iso: "2026-12-15",
      weekday_label: "Tue",
      title: "Day 1: Amer & Jal Mahal",
      zone_focus: "Amer & Jal Mahal",
      stops: [
        {
          order_index: 0,
          role: "attraction",
          place: BASE_PLACE,
          arrival_min: 540,
          departure_min: 660,
          arrival_time: "09:00",
          departure_time: "11:00",
          duration_min: 120,
          open_min: 480,
          close_min: 1050,
          estimated_cost_inr: 200,
          cost_is_estimate: true,
          score: 94,
          why_this: "Iconic fort",
          locked: false,
          status: "pending",
          safety_alert: BASE_PLACE.safety_note,
        },
      ],
      legs: [],
      tips: [],
      alternatives: [ALT_PLACE],
      attractions_count: 1,
      active_minutes: 120,
      total_distance_km: 8.2,
      total_travel_min: 20,
      stay_cost_inr: 4500,
      food_cost_inr: 0,
      entry_cost_inr: 200,
      transport_cost_inr: 164,
      estimated_total_inr: 4864,
    },
  ],
  total_estimated_cost_inr: 4864,
  total_distance_km: 8.2,
  demo_mode: false,
  routing_mode: "haversine_estimate",
  local_search_swaps_applied: 0,
  can_undo: true,
  validation: { passed: true, checks_run: ["hours"], violations: [], warnings: [] },
  created_at: "2026-12-01T00:00:00Z",
};

describe("Raahi Editing, In-Trip Companion, Trust Badges & Offline Expense Queue", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.restoreAllMocks();
    Object.defineProperty(window.navigator, "onLine", { value: true, configurable: true });
  });

  it("hides Verified/Unverified status badges and shows Must-See highlight on PlaceCard", () => {
    const unknownPlace = { ...BASE_PLACE, verified: false, verification_status: "unknown", is_must_see: false };
    const verifiedPlace = { ...BASE_PLACE, verified: true, last_verified_date: "2026-12-01" };

    const { rerender } = render(<PlaceCard place={BASE_PLACE} />);
    expect(screen.queryByText(/Unverified · Est\./i)).not.toBeInTheDocument();
    expect(screen.getByText(/Must-See/i)).toBeInTheDocument();

    rerender(<PlaceCard place={unknownPlace} />);
    expect(screen.queryByText(/Unverified · Unknown/i)).not.toBeInTheDocument();

    rerender(<PlaceCard place={verifiedPlace} />);
    expect(screen.queryByText(/^Verified$/i)).not.toBeInTheDocument();
  });

  it("handles lock stop, mark arrived, and conversational chat-edit cleanly in PlanView", async () => {
    const updatedAfterLock: TripPlan = {
      ...SAMPLE_PLAN,
      days: [
        {
          ...SAMPLE_PLAN.days[0],
          stops: [{ ...SAMPLE_PLAN.days[0].stops[0], locked: true }],
        },
      ],
    };

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.includes("/api/auth/guest")) {
        return new Response(JSON.stringify({ token: "tok", expires_in_seconds: 3600, user: {} }), { status: 200 });
      }
      if (url.includes("/api/plans/plan_edit_1/edit")) {
        const body = JSON.parse(String(init?.body));
        if (body.action === "lock_stop") return new Response(JSON.stringify(updatedAfterLock), { status: 200 });
        return new Response(JSON.stringify(SAMPLE_PLAN), { status: 200 });
      }
      if (url.includes("/api/plans/plan_edit_1/chat-edit")) {
        return new Response(
          JSON.stringify({
            plan: SAMPLE_PLAN,
            assistant_summary: "Done! Adjusted pace to relaxed.",
            operations_applied: ["Adjusted overall trip pace"],
            used_llm: false,
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/plans/plan_edit_1")) {
        return new Response(JSON.stringify(SAMPLE_PLAN), { status: 200 });
      }
      return new Response("Not found", { status: 404 });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<PlanView initialPlanId="plan_edit_1" />);

    await waitFor(() => {
      expect(screen.getByText(/In-Trip Companion · What Should I Do Next\?/i)).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Lock Amber Fort/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Lock Amber Fort/i }));
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Unlock Amber Fort/i })).toBeInTheDocument();
    });

    const chatInput = screen.getByLabelText(/Ask Raahi to modify your itinerary/i);
    fireEvent.change(chatInput, { target: { value: "Make Day 1 relaxed" } });
    fireEvent.click(screen.getByRole("button", { name: /Apply Edit/i }));
    await waitFor(() => {
      expect(screen.getByText(/Done! Adjusted pace to relaxed\./i)).toBeInTheDocument();
    });
  });

  it("queues expenses offline in BudgetView when network is offline and shows pending banner", async () => {
    const budgetSummary: BudgetSummaryResponse = {
      plan_id: "plan_edit_1",
      city_id: "jaipur",
      duration_days: 1,
      group_size: 2,
      trip_budget_cap_inr: 7000,
      buffer_pct: 0.1,
      local_planned_inr: 4864,
      intercity_transport_inr: 0,
      buffer_planned_inr: 486,
      total_planned_inr: 5350,
      total_actual_inr: 0,
      remaining_inr: 5350,
      utilization_pct: 0,
      overall_status: "on_track",
      cap_headroom_inr: 2136,
      intercity_selection: null,
      categories: [
        { category: "stay", label: "Stay", planned_inr: 4500, actual_inr: 0, variance_inr: -4500, utilization_pct: 0, status: "on_track", is_estimate: true },
        { category: "food", label: "Food", planned_inr: 0, actual_inr: 0, variance_inr: 0, utilization_pct: 0, status: "on_track", is_estimate: true },
      ],
      days: [{ day_number: 1, title: "Day 1", planned_inr: 4864, actual_inr: 0, variance_inr: -4864 }],
      expenses: [],
      alerts: [],
    };

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/plans/plan_edit_1")) return new Response(JSON.stringify(SAMPLE_PLAN), { status: 200 });
        if (url.includes("/api/budget/plan_edit_1")) return new Response(JSON.stringify(budgetSummary), { status: 200 });
        if (url.includes("/api/transport/origins")) return new Response(JSON.stringify({ origins: [] }), { status: 200 });
        return new Response("Not found", { status: 404 });
      })
    );

    render(<BudgetView initialPlanId="plan_edit_1" />);
    await waitFor(() => {
      expect(screen.getByLabelText(/Item \/ Place/i)).toBeInTheDocument();
    });

    Object.defineProperty(window.navigator, "onLine", { value: false, configurable: true });
    fireEvent.change(screen.getByLabelText(/Item \/ Place/i), { target: { value: "Masala Chai" } });
    fireEvent.change(screen.getByLabelText(/Amount Spent/i), { target: { value: "80" } });
    fireEvent.click(screen.getByRole("button", { name: /Add Expense/i }));

    await waitFor(() => {
      expect(screen.getByText(/Saved offline! Will auto-sync/i)).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Sync Now/i })).toBeInTheDocument();
    });
  });
});
