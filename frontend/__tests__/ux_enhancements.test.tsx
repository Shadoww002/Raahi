import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AppShell } from "@/components/AppShell";
import { setStoredTravelerSession } from "@/lib/city";
import { BudgetView } from "@/components/budget/BudgetView";
import { OnboardingFlow } from "@/components/onboarding/OnboardingFlow";
import { PlaceCard } from "@/components/places/PlaceCard";
import { PlaceDetailDialog } from "@/components/places/PlaceDetailDialog";
import { PlanView } from "@/components/plan/PlanView";
import { RouteMapView } from "@/components/map/RouteMapView";
import { SafetyView } from "@/components/safety/SafetyView";
import type {
  BudgetSummaryResponse,
  CitySafetyResponse,
  Place,
  PlanMapData,
  ScoreFactorContribution,
  TripPlan,
} from "@/lib/types";

vi.mock("next/navigation", () => ({
  usePathname: () => "/plan",
}));

const PHOTO_PLACE: Place = {
  place_id: "jaipur-attraction-amber-fort-r2591473",
  city: "jaipur",
  name: "Amber Fort",
  name_local: "आमेर दुर्ग",
  category: "attraction",
  subcategory: "fort_palace",
  lat: 26.9861,
  lon: 75.8504,
  area: "Amer & Jal Mahal",
  address: "",
  vibes: ["heritage", "photography"],
  suitable_groups: ["solo", "couple", "family", "group"],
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
  wikimedia_commons:
    "https://thumb.wikimedia.org/wikipedia/commons/thumb/e/e5/Jaipur_03-2016_04_Amber_Fort.jpg/960px-Jaipur_03-2016_04_Amber_Fort.jpg",
  image_attribution: "Wikimedia Commons · Photo: A.Savin · FAL",
  osm_type: "relation",
  osm_id: 2591473,
  osm_tags_summary: '{"historic":"castle"}',
  short_description: "Hilltop palace-fort overlooking Maota Lake.",
  estimated_fields: ["entry_fee", "duration"],
  popularity_rank_score: 90,
  source: "osm:overpass",
  verified: false,
  last_verified_date: "",
  confidence: "high",
};

const FACTORS: ScoreFactorContribution[] = [
  {
    key: "vibe_match",
    label: "Vibe Alignment",
    raw_score: 0.9,
    weight: 0.3,
    contribution: 27.0,
    detail: "Matches heritage vibes",
  },
  {
    key: "budget_fit",
    label: "Budget Fit",
    raw_score: 1.0,
    weight: 0.2,
    contribution: 20.0,
    detail: "Within budget tier",
  },
];

describe("Raahi Post-M9 UX Enhancements", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.restoreAllMocks();
  });

  it("provides open value-first navigation, mobile tabs, footer & city picker without login gate", async () => {
    const { rerender } = render(
      <AppShell>
        <div>Body Content</div>
      </AppShell>
    );

    expect(screen.getByRole("navigation", { name: /Primary navigation/i })).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: /Mobile bottom navigation/i })).toBeInTheDocument();
    expect(screen.getByText("Body Content")).toBeInTheDocument();
    expect(screen.getByText(/Guest Mode/i)).toBeInTheDocument();

    setStoredTravelerSession("Sanjay", "sanjay@example.com");
    rerender(
      <AppShell>
        <div>Body Content</div>
      </AppShell>
    );

    await waitFor(() => {
      expect(screen.getByText("Sanjay")).toBeInTheDocument();
    });

    const logoImg = screen.getByRole("img", { name: /Raahi logo/i });
    expect(logoImg).toHaveAttribute("src", "/logo.png");

    const primaryNav = screen.getByRole("navigation", { name: /Primary navigation/i });
    expect(primaryNav.textContent).not.toMatch(/System/i);
    const desktopLabels = Array.from(primaryNav.querySelectorAll("a[aria-label]"))
      .slice(0, 7)
      .map((a) => a.getAttribute("aria-label"));
    expect(desktopLabels).toEqual([
      "Home",
      "Transport",
      "Trip",
      "Explore",
      "Map",
      "Budget",
      "Safety",
    ]);

    expect(screen.queryByText(/Milestone 8/i)).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Design System/i })).not.toBeInTheDocument();
    expect(screen.getByText(/Your Rajasthan travel companion · Padharo!/i)).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: /Destination city/i })).toHaveValue("jaipur");
  });

  it("renders Wikimedia photo with attribution and mini factor bars on PlaceCard & PlaceDetailDialog", () => {
    render(
      <>
        <PlaceCard
          place={PHOTO_PLACE}
          score={86}
          whyThis="Matches heritage vibes."
          factors={FACTORS}
        />
        <PlaceDetailDialog place={PHOTO_PLACE} onClose={() => {}} />
      </>
    );

    const images = screen.getAllByRole("img", { name: /Amber Fort in Amer & Jal Mahal/i });
    expect(images).toHaveLength(2);
    expect(images[0]).toHaveAttribute("src", PHOTO_PLACE.wikimedia_commons);
    expect(screen.getByText("Vibe Alignment")).toBeInTheDocument();
    expect(screen.getByText("90%")).toBeInTheDocument();
    expect(screen.getAllByText(/Photo: A\.Savin/i).length).toBeGreaterThanOrEqual(1);
  });

  it("renders 3-step onboarding progress stepper and full untruncated example prompts", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(JSON.stringify([]), { status: 200 }))
    );

    render(<OnboardingFlow />);
    expect(screen.getByRole("navigation", { name: /Onboarding progress/i })).toBeInTheDocument();
    expect(
      screen.getByText(/4 days family trip with kids and grandparents, wheelchair accessible temples, pure veg/i)
    ).toBeInTheDocument();
  });

  it("renders BudgetDonutChart and pre-fills Log Expense draft from query parameters", async () => {
    const plan: TripPlan = {
      plan_id: "plan_ux1",
      city_id: "jaipur",
      profile_id: null,
      profile_used: {
        city_id: "jaipur",
        traveler_name: "Tester",
        duration_days: 2,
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
      base_stay: { ...PHOTO_PLACE, place_id: "stay-1", name: "Haveli", category: "stay" },
      stay_nightly_inr: 4000,
      stay_why_this: "Central",
      days: [
        {
          day_number: 1,
          title: "Day 1: Amer",
          zone_focus: "Amer & Jal Mahal",
          stops: [],
          legs: [],
          tips: [],
          alternatives: [],
          attractions_count: 1,
          active_minutes: 120,
          total_distance_km: 5,
          total_travel_min: 20,
          stay_cost_inr: 4000,
          food_cost_inr: 1000,
          entry_cost_inr: 400,
          transport_cost_inr: 200,
          estimated_total_inr: 5600,
        },
        {
          day_number: 2,
          title: "Day 2: Old City",
          zone_focus: "Walled City / Pink City",
          stops: [],
          legs: [],
          tips: [],
          alternatives: [],
          attractions_count: 1,
          active_minutes: 120,
          total_distance_km: 4,
          total_travel_min: 15,
          stay_cost_inr: 4000,
          food_cost_inr: 1000,
          entry_cost_inr: 200,
          transport_cost_inr: 150,
          estimated_total_inr: 5350,
        },
      ],
      total_estimated_cost_inr: 10950,
      total_distance_km: 9,
      demo_mode: false,
      routing_mode: "haversine_estimate",
      local_search_swaps_applied: 0,
      validation: { passed: true, checks_run: ["hours"], violations: [], warnings: [] },
      created_at: "2026-11-27T00:00:00Z",
    };

    const summary: BudgetSummaryResponse = {
      plan_id: "plan_ux1",
      city_id: "jaipur",
      duration_days: 2,
      group_size: 2,
      trip_budget_cap_inr: 14000,
      buffer_pct: 0.1,
      local_planned_inr: 10950,
      intercity_transport_inr: 0,
      buffer_planned_inr: 1095,
      total_planned_inr: 12045,
      total_actual_inr: 0,
      remaining_inr: 12045,
      utilization_pct: 0,
      overall_status: "on_track",
      cap_headroom_inr: 1955,
      intercity_selection: null,
      categories: [
        { category: "stay", label: "Stay & Lodging", planned_inr: 8000, actual_inr: 0, variance_inr: -8000, utilization_pct: 0, status: "on_track", is_estimate: true },
        { category: "food", label: "Food & Chai", planned_inr: 2000, actual_inr: 0, variance_inr: -2000, utilization_pct: 0, status: "on_track", is_estimate: true },
        { category: "transport", label: "Transport & Transit", planned_inr: 350, actual_inr: 0, variance_inr: -350, utilization_pct: 0, status: "on_track", is_estimate: true },
        { category: "entry", label: "Monument Entries", planned_inr: 600, actual_inr: 0, variance_inr: -600, utilization_pct: 0, status: "on_track", is_estimate: true },
        { category: "buffer", label: "Buffer & Misc", planned_inr: 1095, actual_inr: 0, variance_inr: -1095, utilization_pct: 0, status: "on_track", is_estimate: true },
      ],
      days: [],
      expenses: [],
      alerts: [],
    };

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/plans/plan_ux1")) return new Response(JSON.stringify(plan), { status: 200 });
        if (url.includes("/api/transport/origins")) return new Response(JSON.stringify({ city_id: "jaipur", last_curated: "2026-11-27", arrival_hubs: [], origins: [] }), { status: 200 });
        if (url.includes("/api/budget/plan_ux1")) return new Response(JSON.stringify(summary), { status: 200 });
        return new Response("Not found", { status: 404 });
      })
    );

    render(
      <BudgetView
        initialPlanId="plan_ux1"
        initialExpenseDraft={{
          dayNumber: 2,
          category: "entry",
          title: "Amber Fort",
          amountInr: 400,
        }}
      />
    );

    await waitFor(() => {
      expect(screen.getByText(/Planned Budget Allocation/i)).toBeInTheDocument();
      expect(screen.getByRole("img", { name: /Planned budget distribution/i })).toBeInTheDocument();
      expect(screen.getByLabelText(/Item \/ Place/i)).toHaveValue("Amber Fort");
      expect(screen.getByLabelText(/Amount Spent/i)).toHaveValue(400);
      expect(screen.getByLabelText(/^Day$/i)).toHaveValue("2");
      expect(screen.getByLabelText(/^Category$/i)).toHaveValue("entry");
    });
  });

  it("renders Copy button on SafetyView emergency helpline and Day Theme + Quick Log on PlanView", async () => {
    const writeTextMock = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText: writeTextMock },
      configurable: true,
    });

    const safetyResp: CitySafetyResponse = {
      city_id: "jaipur",
      meta: { last_curated: "2026-11-27" },
      emergency_numbers: [
        {
          id: "emg-112",
          label: "ERSS Helpline",
          number: "112",
          description: "Emergency police/medical.",
          availability: "24x7",
          source: "curated:raahi",
          verified: false,
          last_verified_date: "",
          confidence: "high",
        },
      ],
      area_cautions: [],
      scam_warnings: [],
    };

    const plan: TripPlan = {
      plan_id: "plan_ux2",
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
      base_stay: { ...PHOTO_PLACE, place_id: "stay-1", name: "Haveli", category: "stay" },
      stay_nightly_inr: 4000,
      stay_why_this: "Central",
      days: [
        {
          day_number: 1,
          title: "Day 1: Amer",
          zone_focus: "Amer & Jal Mahal",
          stops: [
            {
              order_index: 0,
              role: "attraction",
              place: PHOTO_PLACE,
              arrival_min: 570,
              departure_min: 690,
              arrival_time: "09:30",
              departure_time: "11:30",
              duration_min: 120,
              open_min: 480,
              close_min: 1050,
              estimated_cost_inr: 400,
              cost_is_estimate: true,
              score: 88,
              why_this: "Iconic heritage site",
            },
          ],
          legs: [],
          tips: [],
          alternatives: [],
          attractions_count: 1,
          active_minutes: 120,
          total_distance_km: 5,
          total_travel_min: 20,
          stay_cost_inr: 4000,
          food_cost_inr: 0,
          entry_cost_inr: 400,
          transport_cost_inr: 200,
          estimated_total_inr: 4600,
        },
      ],
      total_estimated_cost_inr: 4600,
      total_distance_km: 5,
      demo_mode: false,
      routing_mode: "haversine_estimate",
      local_search_swaps_applied: 0,
      validation: { passed: true, checks_run: ["hours"], violations: [], warnings: [] },
      created_at: "2026-11-27T00:00:00Z",
    };

    const mapData: PlanMapData = { plan, corridor_food_by_day: { "1": [] } };

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/safety")) return new Response(JSON.stringify(safetyResp), { status: 200 });
        if (url.includes("/api/plans/plan_ux2/map-data")) return new Response(JSON.stringify(mapData), { status: 200 });
        if (url.includes("/api/plans/plan_ux2")) return new Response(JSON.stringify(plan), { status: 200 });
        return new Response("Not found", { status: 404 });
      })
    );

    const safetyRender = render(<SafetyView />);
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Copy ERSS Helpline number 112/i })).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /Copy ERSS Helpline number 112/i }));
    expect(writeTextMock).toHaveBeenCalledWith("112");
    safetyRender.unmount();

    const planRender = render(<PlanView initialPlanId="plan_ux2" />);
    await waitFor(() => {
      expect(screen.getByText(/Forts & Heritage/i)).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Share Plan/i })).toBeInTheDocument();
      expect(screen.getByRole("link", { name: /Log ₹/i })).toHaveAttribute(
        "href",
        expect.stringContaining("/budget?plan_id=plan_ux2&day=1&category=entry")
      );
    });
    planRender.unmount();

    render(<RouteMapView initialPlanId="plan_ux2" />);
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Fullscreen map/i })).toBeInTheDocument();
      expect(screen.getByRole("link", { name: /Back to Itinerary/i })).toHaveAttribute(
        "href",
        "/plan?plan_id=plan_ux2"
      );
      expect(screen.getByText(/Day 1 Route Sequence/i)).toBeInTheDocument();
    });
  });
});
