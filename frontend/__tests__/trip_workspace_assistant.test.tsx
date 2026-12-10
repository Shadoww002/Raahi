import React from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";

import { FloatingTripChatbot } from "@/components/assistant/FloatingTripChatbot";
import { TripAssistantPanel } from "@/components/assistant/TripAssistantPanel";
import { ChatEditorPanel } from "@/components/plan/ChatEditorPanel";
import { PlanView } from "@/components/plan/PlanView";
import { PlaceDetailDialog } from "@/components/places/PlaceDetailDialog";
import { TripDashboardHeader } from "@/components/trip/TripDashboardHeader";
import { ActiveTripProvider } from "@/lib/tripContext";
import type { BudgetSummaryResponse, Place, TripPlan } from "@/lib/types";

const BASE_STAY: Place = {
  place_id: "jai-stay-haveli",
  city: "jaipur",
  name: "Jaipur Heritage Haveli",
  name_local: "",
  category: "stay",
  subcategory: "heritage_haveli",
  lat: 26.9224,
  lon: 75.8061,
  area: "Bani Park",
  address: "23 Jacob Road",
  vibes: ["heritage"],
  suitable_groups: ["solo", "couple", "family", "group"],
  stay_tier: "heritage_haveli",
  diet_tags: [],
  budget_tier: "mid",
  price_min_inr: 2200,
  price_max_inr: 3200,
  entry_fee_inr: null,
  price_is_estimate: true,
  opening_hours_osm: "",
  typical_open_time: "00:00",
  typical_close_time: "23:59",
  hours_is_estimate: true,
  best_time_of_day: "any",
  estimated_duration_min: 0,
  mobility_access: "moderate",
  crowd_level: "low",
  indoor_outdoor: "indoor",
  phone: "",
  website: "",
  wikidata_id: "",
  wikimedia_commons: "",
  image_attribution: "",
  osm_type: "way",
  osm_id: 396925593,
  osm_tags_summary: "tourism=hotel",
  short_description: "Central heritage haveli stay.",
  estimated_fields: ["price_range"],
  popularity_rank_score: 70,
  source: "osm+curated_rajasthan",
  verified: true,
  last_verified_date: "2026-03-01",
  confidence: "high",
};

const BASE_PLACE: Place = {
  ...BASE_STAY,
  place_id: "jai-attr-amber",
  name: "Amber Fort",
  category: "attraction",
  subcategory: "fort_palace",
  stay_tier: "",
  lat: 26.9855,
  lon: 75.8513,
  area: "Amer",
  short_description: "Hilltop Rajput fort complex above Maota Lake.",
  price_min_inr: 100,
  price_max_inr: 500,
  entry_fee_inr: 100,
  entry_fee_indian_inr: 100,
  entry_fee_student_inr: 50,
  entry_fee_foreign_inr: 500,
  estimated_duration_min: 120,
  typical_open_time: "08:00",
  typical_close_time: "17:30",
  closed_weekdays: [0],
  opening_hours_osm: "Mo off; Tu-Su 08:00-17:30",
  opening_hours_by_day: { Mon: "Closed", Tue: "08:00-17:30" },
  best_time_of_day: "morning",
  suitable_groups: ["solo", "family"],
  vibes: ["heritage"],
  indoor_outdoor: "mixed",
  mobility_access: "moderate",
  crowd_level: "high",
  is_must_see: true,
  safety_note: "Start early to avoid uphill midday sun.",
  price_is_estimate: true,
  hours_is_estimate: false,
  osm_tags_summary: "historic=fort",
  osm_id: 12345,
};

const SECOND_PLACE: Place = {
  ...BASE_PLACE,
  place_id: "jai-attr-museum",
  name: "Albert Hall Museum",
  subcategory: "museum",
  area: "Ram Niwas",
  lat: 26.9116,
  lon: 75.8195,
  indoor_outdoor: "indoor",
  mobility_access: "accessible",
  closed_weekdays: [],
  entry_fee_indian_inr: 40,
  entry_fee_student_inr: 20,
  entry_fee_foreign_inr: 300,
  best_time_of_day: "afternoon",
};

const EVENING_PLACE: Place = {
  ...BASE_PLACE,
  place_id: "jai-attr-hawa",
  name: "Hawa Mahal Courtyard",
  area: "Old City",
  lat: 26.9239,
  lon: 75.8267,
  closed_weekdays: [],
  best_time_of_day: "evening",
};

function makeSamplePlan(overrides?: Partial<TripPlan>): TripPlan {
  return {
    plan_id: "plan_ws_1",
    city_id: "jaipur",
    profile_id: "prof_ws_1",
    profile_used: {
      city_id: "jaipur",
      traveler_name: "Aarav",
      duration_days: 2,
      group_size: 2,
      group_type: "couple",
      has_seniors: false,
      has_kids: false,
      budget_tier: "mid",
      total_budget_inr: 15000,
      daily_budget_inr: 7500,
      vibes: ["heritage", "food"],
      diet: "veg",
      pace: "moderate",
      mobility: "moderate",
      stay_tier: "heritage_haveli",
      season: "winter",
      source_text: "",
      parser_mode: "manual",
      start_date: "2027-01-10",
      end_date: "2027-01-11",
    },
    is_read_only: false,
    base_stay: BASE_STAY,
    stay_nightly_inr: 2500,
    stay_why_this: "Central stay near transit.",
    total_estimated_cost_inr: 9200,
    total_distance_km: 18.4,
    demo_mode: false,
    routing_mode: "haversine_estimate",
    local_search_swaps_applied: 0,
    days: [
      {
        day_number: 1,
        weekday_label: "Mon",
        title: "Day 1 · Royal Forts & Old City",
        zone_focus: "Amer & Old City",
        stops: [
          {
            order_index: 0,
            role: "stay_start",
            place: BASE_STAY,
            arrival_min: 510,
            departure_min: 510,
            arrival_time: "08:30",
            departure_time: "08:30",
            duration_min: 0,
            open_min: 0,
            close_min: 1439,
            estimated_cost_inr: 0,
            cost_is_estimate: true,
            score: 70,
            why_this: "",
            status: "pending",
          },
          {
            order_index: 1,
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
            score: 88,
            why_this: "Iconic fort with cool morning breeze.",
            locked: false,
            status: "arrived",
          },
          {
            order_index: 2,
            role: "attraction",
            place: SECOND_PLACE,
            arrival_min: 810,
            departure_min: 900,
            arrival_time: "13:30",
            departure_time: "15:00",
            duration_min: 90,
            open_min: 540,
            close_min: 1050,
            estimated_cost_inr: 80,
            cost_is_estimate: true,
            score: 82,
            why_this: "Shaded indoor museum galleries for peak heat.",
            locked: false,
            status: "pending",
          },
          {
            order_index: 3,
            role: "attraction",
            place: EVENING_PLACE,
            arrival_min: 1050,
            departure_min: 1110,
            arrival_time: "17:30",
            departure_time: "18:30",
            duration_min: 60,
            open_min: 540,
            close_min: 1140,
            estimated_cost_inr: 100,
            cost_is_estimate: true,
            score: 84,
            why_this: "Golden hour sandstone facade.",
            locked: false,
            status: "pending",
          },
        ],
        legs: [
          {
            from_place_id: "jai-stay-haveli",
            to_place_id: "jai-attr-amber",
            from_name: "Jaipur Heritage Haveli",
            to_name: "Amber Fort",
            distance_km: 8.2,
            travel_min: 22,
            travel_source: "haversine_estimate",
            travel_is_estimate: true,
            geometry_coords: [],
          },
          {
            from_place_id: "jai-attr-amber",
            to_place_id: "jai-attr-museum",
            from_name: "Amber Fort",
            to_name: "Albert Hall Museum",
            distance_km: 5.4,
            travel_min: 16,
            travel_source: "haversine_estimate",
            travel_is_estimate: true,
            geometry_coords: [],
          },
          {
            from_place_id: "jai-attr-museum",
            to_place_id: "jai-attr-hawa",
            from_name: "Albert Hall Museum",
            to_name: "Hawa Mahal Courtyard",
            distance_km: 1.8,
            travel_min: 8,
            travel_source: "haversine_estimate",
            travel_is_estimate: true,
            geometry_coords: [],
          },
        ],
        alternatives: [
          {
            ...BASE_PLACE,
            place_id: "jai-attr-nahargarh",
            name: "Nahargarh Fort Terrace",
            area: "Aravalli Ridge",
            closed_weekdays: [],
          },
        ],
        tips: [],
        active_minutes: 310,
        total_distance_km: 15.4,
        total_travel_min: 46,
        stay_cost_inr: 2500,
        food_cost_inr: 1100,
        entry_cost_inr: 380,
        transport_cost_inr: 620,
        estimated_total_inr: 4600,
        attractions_count: 3,
      },
      {
        day_number: 2,
        weekday_label: "Tue",
        title: "Day 2 · Bazaars & Crafts",
        zone_focus: "Johari & Pink City",
        stops: [
          {
            order_index: 0,
            role: "attraction",
            place: EVENING_PLACE,
            arrival_min: 600,
            departure_min: 690,
            arrival_time: "10:00",
            departure_time: "11:30",
            duration_min: 90,
            open_min: 540,
            close_min: 1140,
            estimated_cost_inr: 100,
            cost_is_estimate: true,
            score: 80,
            why_this: "Craft heritage walk.",
            locked: false,
            status: "pending",
          },
        ],
        legs: [],
        alternatives: [],
        tips: [],
        active_minutes: 120,
        total_distance_km: 3.0,
        total_travel_min: 14,
        stay_cost_inr: 2500,
        food_cost_inr: 1100,
        entry_cost_inr: 100,
        transport_cost_inr: 400,
        estimated_total_inr: 4100,
        attractions_count: 1,
      },
    ],
    validation: {
      passed: true,
      checks_run: ["day_count", "hours", "budget"],
      violations: [],
      warnings: [],
    },
    quality_notes: ["Includes Rajasthan heritage headline sights."],
    can_undo: false,
    created_at: "2026-12-01T10:00:00Z",
    ...overrides,
  };
}

function makeSampleBudget(overrides?: Partial<BudgetSummaryResponse>): BudgetSummaryResponse {
  return {
    plan_id: "plan_ws_1",
    city_id: "jaipur",
    duration_days: 2,
    group_size: 2,
    trip_budget_cap_inr: 15000,
    buffer_pct: 10,
    local_planned_inr: 9200,
    intercity_transport_inr: 0,
    buffer_planned_inr: 920,
    total_planned_inr: 9200,
    total_actual_inr: 3100,
    remaining_inr: 6100,
    utilization_pct: 33.7,
    overall_status: "on_track",
    cap_headroom_inr: 5800,
    intercity_selection: null,
    days: [],
    categories: [],
    expenses: [],
    alerts: [],
    ...overrides,
  };
}

describe("Raahi Trip Workspace, Assistant, Details & Editing Suite", () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.sessionStorage.clear();
    vi.restoreAllMocks();
  });

  afterEach(() => {
    cleanup();
  });

  it("TripDashboardHeader shows accurate status, real budget vs no-budget honesty, and upcoming activity", () => {
    const plan = makeSamplePlan();
    const budget = makeSampleBudget();

    const onOpenStayDetails = vi.fn();
    const onJumpToDay = vi.fn();

    const { rerender } = render(
      <TripDashboardHeader
        plan={plan}
        cityLabel="Jaipur"
        budget={budget}
        onOpenStayDetails={onOpenStayDetails}
        onJumpToDay={onJumpToDay}
      />
    );

    expect(screen.getByText(/^Upcoming$/i)).toBeInTheDocument();
    expect(screen.getByText(/2027-01-10 to 2027-01-11/i)).toBeInTheDocument();
    expect(screen.getByText("₹6,100")).toBeInTheDocument();
    expect(screen.getByText("₹3,100 spent so far")).toBeInTheDocument();
    expect(screen.getByText("Albert Hall Museum")).toBeInTheDocument();
    expect(screen.getByText(/1\/4 activities done/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Day 2:/i }));
    expect(onJumpToDay).toHaveBeenCalledWith(2);

    // Without budget loaded, never fabricate remaining ₹ amounts
    rerender(
      <TripDashboardHeader
        plan={makeSamplePlan({
          profile_used: {
            ...plan.profile_used,
            start_date: "2025-01-01",
            end_date: "2025-01-02",
          },
        })}
        cityLabel="Jaipur"
        budget={null}
      />
    );
    expect(screen.getByText(/^Completed$/i)).toBeInTheDocument();
    expect(screen.getByText(/Log expenses to track live/i)).toBeInTheDocument();
  });

  it("TripAssistantPanel retrieves trip context, displays suggested places & confirmation buttons, and handles errors cleanly", async () => {
    const plan = makeSamplePlan();
    const onPlanUpdated = vi.fn();
    const onSelectPlace = vi.fn();

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.includes("/api/auth/guest")) {
        return new Response(
          JSON.stringify({
            access_token: "tok_test_ws",
            user: { user_id: "usr_guest_ws", provider: "guest", display_name: "Guest" },
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/saved-places")) {
        return new Response(JSON.stringify([]), { status: 200 });
      }
      if (url.includes("/api/assistant/query")) {
        const body = JSON.parse((init?.body as string) || "{}");
        expect(body.plan_id).toBe("plan_ws_1");
        expect(body.day_number).toBe(1);
        return new Response(
          JSON.stringify({
            answer:
              "Albert Hall Museum is indoor and 5.4 km away. You also have ₹6,100 left if you want an extra cafe break.",
            intent: "rain_weather",
            context_used: ["Day 1 itinerary", "Remaining budget"],
            suggested_places: [
              {
                place: {
                  ...SECOND_PLACE,
                  place_id: "jai-attr-nahargarh",
                  name: "City Palace Courtyards",
                },
                distance_km: 1.4,
                reason: "1.4 km away · close to your Day 1 route",
              },
            ],
            proposed_actions: [
              {
                label: "Adapt Day 1 for Rain",
                action_type: "replan_rain",
                requires_confirmation: true,
                replan_payload: {
                  day_number: 1,
                  reason: "rain",
                  current_time: "14:00",
                },
              },
            ],
            used_llm: false,
            fallback_reason: "deterministic_grounded",
          }),
          { status: 200 }
        );
      }
      if (url.includes("/replan")) {
        return new Response(
          JSON.stringify({
            plan,
            reason: "rain",
            changes_made: ["Swapped outdoor fort for City Palace galleries."],
          }),
          { status: 200 }
        );
      }
      return new Response("Not found", { status: 404 });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <ActiveTripProvider>
        <TripAssistantPanel
          plan={plan}
          activeDayNumber={1}
          onPlanUpdated={onPlanUpdated}
          onSelectPlace={onSelectPlace}
        />
      </ActiveTripProvider>
    );

    fireEvent.click(screen.getByRole("button", { name: /It is raining\. What should I do instead\?/i }));

    await waitFor(() => {
      expect(screen.getByText(/Albert Hall Museum is indoor/i)).toBeInTheDocument();
      expect(screen.getByText("City Palace Courtyards")).toBeInTheDocument();
    });

    // Confirmation required before calling /replan
    expect(onPlanUpdated).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: /Confirm: Adapt Day 1 for Rain/i }));

    await waitFor(() => {
      expect(onPlanUpdated).toHaveBeenCalledTimes(1);
      expect(screen.getByText(/Swapped outdoor fort/i)).toBeInTheDocument();
    });
  });

  it("PlaceDetailDialog renders visitor tier fees, closure notices, expandable accuracy provenance, and triggers actions + Escape", async () => {
    const onAdd = vi.fn().mockResolvedValue(undefined);
    const onClose = vi.fn();

    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.includes("/api/saved-places")) {
        return new Response(JSON.stringify([]), { status: 200 });
      }
      return new Response("{}", { status: 200 });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <ActiveTripProvider>
        <PlaceDetailDialog
          place={BASE_PLACE}
          whyThis="Matches your heritage interests."
          previousLeg={{ fromName: "Jaipur Heritage Haveli", distanceKm: 8.2, travelMin: 22 }}
          activeDayNumber={1}
          canAddToItinerary={true}
          onAddToItinerary={onAdd}
          onClose={onClose}
        />
      </ActiveTripProvider>
    );

    expect(screen.getByText(/Why this fits your trip/i)).toBeInTheDocument();
    expect(screen.getByText(/8\.2 km \(~22 min travel\) from/i)).toBeInTheDocument();
    expect(screen.getByText(/Closed: Monday/i)).toBeInTheDocument();
    expect(screen.getByText(/Indian: ₹100 · Student: ₹50 · Foreign: ₹500/i)).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: /Directions/i }).length).toBeGreaterThanOrEqual(1);

    // Expand provenance section
    fireEvent.click(screen.getByRole("button", { name: /More Details, Weekday Schedule & Data Provenance/i }));
    expect(screen.getByText(/Source & Field Accuracy/i)).toBeInTheDocument();
    expect(screen.getByText(/Estimated range/i)).toBeInTheDocument();
    expect(screen.getByText(/Unavailable — not specified in OSM\/curated catalog/i)).toBeInTheDocument();
    expect(screen.getByText("2026-03-01")).toBeInTheDocument();

    // Add to itinerary
    fireEvent.click(screen.getByRole("button", { name: /Add to Day 1/i }));
    await waitFor(() => expect(onAdd).toHaveBeenCalledWith(BASE_PLACE));

    // Escape key closes dialog
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("ChatEditorPanel supports Preview first -> Accept & Save without premature commit", async () => {
    const plan = makeSamplePlan();
    const updatedPlan = makeSamplePlan({ can_undo: true });
    const onPlanUpdated = vi.fn();

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.includes("/api/auth/guest")) {
        return new Response(
          JSON.stringify({
            access_token: "tok_test_ws",
            user: { user_id: "usr_guest_ws", provider: "guest", display_name: "Guest" },
          }),
          { status: 200 }
        );
      }
      if (url.includes("/chat-edit")) {
        const body = JSON.parse((init?.body as string) || "{}");
        return new Response(
          JSON.stringify({
            plan: body.preview_only ? plan : updatedPlan,
            interpretation: "Reduced travel fatigue by trimming 1 distant sight on Day 2.",
            edit_applied: { action: "update_preferences" },
            pending_confirmation: Boolean(body.preview_only),
            preview_diff: {
              changes_summary: ["Removed Hawa Mahal Courtyard on Day 2 to ease schedule."],
              affected_days: [2],
              travel_time_delta_min: -18,
              cost_delta_inr: -250,
            },
            used_llm: false,
            fallback_reason: "rule_based_chat_parser",
          }),
          { status: 200 }
        );
      }
      return new Response("Not found", { status: 404 });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<ChatEditorPanel plan={plan} activeDayNumber={1} onPlanUpdated={onPlanUpdated} />);

    // Preview first is enabled by default so NL edits show diff before applying
    expect(screen.getByRole("checkbox", { name: /Preview first/i })).toBeChecked();
    fireEvent.change(screen.getByLabelText(/Ask Raahi to modify your itinerary/i), {
      target: { value: "Make tomorrow less tiring" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Apply Edit/i }));

    await waitFor(() => {
      expect(screen.getByText(/Proposed Changes Preview/i)).toBeInTheDocument();
      expect(screen.getByText(/Travel -18 min/i)).toBeInTheDocument();
    });
    expect(onPlanUpdated).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: /Accept & Save/i }));
    await waitFor(() => expect(onPlanUpdated).toHaveBeenCalledWith(updatedPlan));
  });

  it("PlanView displays centralized TripDashboardHeader, Morning/Afternoon/Evening dividers, Expand All Days, and duration controls", async () => {
    const plan = makeSamplePlan();
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.includes("/api/auth/guest")) {
        return new Response(
          JSON.stringify({
            access_token: "tok_test_ws",
            user: { user_id: "usr_guest_ws", provider: "guest", display_name: "Guest" },
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/cities")) {
        return new Response(JSON.stringify([{ city_id: "jaipur", display_name: "Jaipur" }]), { status: 200 });
      }
      if (url.includes("/api/plans/plan_ws_1/edit")) {
        const body = JSON.parse((init?.body as string) || "{}");
        if (body.action === "update_duration") {
          const next = makeSamplePlan();
          next.days[0].stops[1].duration_min = body.duration_min;
          return new Response(JSON.stringify(next), { status: 200 });
        }
      }
      if (url.includes("/api/budget/plan_ws_1")) {
        return new Response(
          JSON.stringify(
            makeSampleBudget({
              total_actual_inr: 1200,
              remaining_inr: 8000,
            })
          ),
          { status: 200 }
        );
      }
      if (url.includes("/api/recommendations")) {
        return new Response(
          JSON.stringify({
            city_id: "jaipur",
            category: "attraction",
            demo_mode: false,
            anchor_name: "Jaipur Heritage Haveli",
            anchor_lat: 26.92,
            anchor_lon: 75.8,
            weights_used: {},
            profile_used: plan.profile_used,
            total_candidates: 1,
            results: [
              {
                place: {
                  ...BASE_PLACE,
                  place_id: "jai-attr-stepwell",
                  name: "Panna Meena Ka Kund",
                  area: "Amer",
                  is_must_see: false,
                },
                score: 80,
                base_score: 80,
                demo_penalty_applied: 0,
                distance_km: 1.2,
                factors: [],
                why_this: "Historic stepwell near Amber.",
                explanation_mode: "rule",
              },
            ],
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/plans/plan_ws_1")) {
        return new Response(JSON.stringify(plan), { status: 200 });
      }
      if (url.includes("/api/saved-places")) {
        return new Response(JSON.stringify([]), { status: 200 });
      }
      return new Response("Not found", { status: 404 });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <ActiveTripProvider>
        <PlanView initialPlanId="plan_ws_1" />
      </ActiveTripProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("Morning")).toBeInTheDocument();
      expect(screen.getByText("Afternoon")).toBeInTheDocument();
      expect(screen.getByText("Evening")).toBeInTheDocument();
      expect(screen.getByText("₹8,000")).toBeInTheDocument();
      expect(screen.getAllByText("Must-See").length).toBeGreaterThanOrEqual(1);
      expect(screen.getByLabelText("Search sights to add")).toBeInTheDocument();
    });

    // Search filter narrows city catalog sights inside Add Stop control
    fireEvent.change(screen.getByLabelText("Search sights to add"), {
      target: { value: "Panna" },
    });
    const addSelect = screen.getByLabelText("Add attraction to Day 1") as HTMLSelectElement;
    expect(addSelect.value).toBe("jai-attr-stepwell");
    fireEvent.change(screen.getByLabelText("Search sights to add"), {
      target: { value: "" },
    });

    // Single-day Collapse toggle works cleanly even in focused day view
    fireEvent.click(screen.getByRole("button", { name: /^Collapse$/i }));
    expect(screen.queryByLabelText("Duration for Amber Fort")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Expand Day/i }));
    expect(screen.getByLabelText("Duration for Amber Fort")).toBeInTheDocument();

    // Expand all days toggle shows Day 2 heading concurrently
    fireEvent.click(screen.getByRole("button", { name: /Expand All Days/i }));
    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: "Day 2 · Bazaars & Crafts" })
      ).toBeInTheDocument();
    });

    // Duration selector triggers update_duration backend call
    const durationSelect = screen.getByLabelText("Duration for Amber Fort");
    fireEvent.change(durationSelect, { target: { value: "150" } });

    await waitFor(() => {
      const calls = fetchMock.mock.calls.filter(([u]) => String(u).includes("/edit"));
      expect(calls.length).toBeGreaterThanOrEqual(1);
    });
  });

  it("FloatingTripChatbot renders bottom-right launcher icon, opens popup chat drawer on click or event, and responds cleanly", async () => {
    const plan = makeSamplePlan();
    window.localStorage.setItem("raahi_active_plan_id", "plan_ws_1");

    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.includes("/api/auth/guest")) {
        return new Response(
          JSON.stringify({
            access_token: "tok_fab",
            user: { user_id: "usr_guest_fab", provider: "guest", display_name: "Guest" },
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/cities")) {
        return new Response(JSON.stringify([{ city_id: "jaipur", display_name: "Jaipur" }]), { status: 200 });
      }
      if (url.includes("/api/saved-places")) {
        return new Response(JSON.stringify([]), { status: 200 });
      }
      if (url.includes("/api/plans/plan_ws_1")) {
        return new Response(JSON.stringify(plan), { status: 200 });
      }
      if (url.includes("/api/assistant/query")) {
        return new Response(
          JSON.stringify({
            answer: "**Day 1 Schedule**\n• **Upcoming:** Albert Hall Museum at 13:30",
            intent: "stop_guidance",
            context_used: ["city:Jaipur", "plan:Day 1/2"],
            suggested_places: [],
            proposed_actions: [],
            used_llm: false,
          }),
          { status: 200 }
        );
      }
      return new Response("Not found", { status: 404 });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <ActiveTripProvider>
        <FloatingTripChatbot />
      </ActiveTripProvider>
    );

    const fab = screen.getByRole("button", { name: /Open Raahi AI Travel Assistant/i });
    expect(fab).toBeInTheDocument();
    expect(screen.queryByRole("dialog", { name: /Raahi AI Travel Assistant/i })).not.toBeInTheDocument();

    fireEvent.click(fab);
    await waitFor(() => {
      expect(screen.getByRole("dialog", { name: /Raahi AI Travel Assistant/i })).toBeInTheDocument();
      expect(screen.getByText(/Padharo! How can I help\?/i)).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText(/Ask Raahi trip assistant/i), {
      target: { value: "Which attractions are still pending?" },
    });
    fireEvent.click(screen.getByRole("button", { name: /^Ask$/i }));

    await waitFor(() => {
      expect(screen.getByText(/Day 1 Schedule/i)).toBeInTheDocument();
      expect(screen.getByText(/Upcoming:/i)).toBeInTheDocument();
      expect(screen.getByText(/Albert Hall Museum at 13:30/i)).toBeInTheDocument();
      expect(screen.queryByText(/city:Jaipur/i)).not.toBeInTheDocument();
      expect(screen.getByText(/Jaipur · Day 1\/2/i)).toBeInTheDocument();
    });

    // Type an unsent draft message, then touch/click outside to minimize
    fireEvent.change(screen.getByLabelText(/Ask Raahi trip assistant/i), {
      target: { value: "Draft dining question" },
    });
    fireEvent.pointerDown(document.body);
    expect(screen.queryByRole("dialog", { name: /Raahi AI Travel Assistant/i })).not.toBeInTheDocument();

    // Reopen and confirm chat history AND unsent draft are preserved cleanly
    fireEvent.click(screen.getByRole("button", { name: /Open Raahi AI Travel Assistant/i }));
    await waitFor(() => {
      expect(screen.getByRole("dialog", { name: /Raahi AI Travel Assistant/i })).toBeInTheDocument();
      expect(screen.getByText(/Albert Hall Museum at 13:30/i)).toBeInTheDocument();
      expect(screen.getByLabelText(/Ask Raahi trip assistant/i)).toHaveValue("Draft dining question");
    });

    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: /Raahi AI Travel Assistant/i })).not.toBeInTheDocument();

    // Custom open event triggered from Dashboard / Workspace bar re-opens drawer
    fireEvent(window, new CustomEvent("raahi-open-assistant"));
    await waitFor(() => {
      expect(screen.getByRole("dialog", { name: /Raahi AI Travel Assistant/i })).toBeInTheDocument();
    });
  });
});
