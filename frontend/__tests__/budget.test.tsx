import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { BudgetView } from "@/components/budget/BudgetView";
import type { BudgetSummaryResponse, ExpenseItem, Place, TripPlan } from "@/lib/types";

const BASE_STAY: Place = {
  place_id: "jaipur-stay-mandawa-haveli",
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
  suitable_groups: ["couple"],
  stay_tier: "heritage_haveli",
  diet_tags: [],
  budget_tier: "mid",
  price_min_inr: 4000,
  price_max_inr: 7000,
  entry_fee_inr: null,
  price_is_estimate: true,
  opening_hours_osm: "",
  typical_open_time: "00:00",
  typical_close_time: "23:59",
  hours_is_estimate: true,
  best_time_of_day: "any",
  estimated_duration_min: 0,
  mobility_access: "easy",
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
  short_description: "Heritage haveli.",
  estimated_fields: ["price_range"],
  popularity_rank_score: 40,
  source: "osm:overpass",
  verified: false,
  last_verified_date: "",
  confidence: "high",
};

const MOCK_PLAN: TripPlan = {
  plan_id: "plan_budget123",
  city_id: "jaipur",
  profile_id: null,
  profile_used: {
    city_id: "jaipur",
    traveler_name: "Budget Demo",
    duration_days: 2,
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
    diet: "any",
    stay_tier: "mid",
    season: "post_monsoon",
    source_text: "",
    parser_mode: "manual",
  },
  base_stay: BASE_STAY,
  stay_nightly_inr: 5000,
  stay_why_this: "Central stay.",
  days: [
    {
      day_number: 1,
      title: "Day 1: Walled City",
      zone_focus: "Walled City",
      stops: [],
      legs: [],
      tips: [],
      alternatives: [],
      attractions_count: 2,
      active_minutes: 240,
      total_distance_km: 8.5,
      total_travel_min: 25,
      stay_cost_inr: 5000,
      food_cost_inr: 1500,
      entry_cost_inr: 400,
      transport_cost_inr: 250,
      estimated_total_inr: 7150,
    },
  ],
  total_estimated_cost_inr: 7150,
  total_distance_km: 8.5,
  demo_mode: false,
  routing_mode: "haversine_estimate",
  local_search_swaps_applied: 0,
  validation: { passed: true, checks_run: ["hours"], violations: [], warnings: [] },
  created_at: "2026-11-27T00:00:00Z",
};

function makeSummary(expenses: ExpenseItem[]): BudgetSummaryResponse {
  const foodActual = expenses
    .filter((e) => e.category === "food")
    .reduce((acc, e) => acc + e.amount_inr, 0);
  const totalActual = expenses.reduce((acc, e) => acc + e.amount_inr, 0);
  return {
    plan_id: "plan_budget123",
    city_id: "jaipur",
    duration_days: 1,
    group_size: 2,
    trip_budget_cap_inr: 16000,
    buffer_pct: 0.1,
    local_planned_inr: 7150,
    intercity_transport_inr: 0,
    buffer_planned_inr: 715,
    total_planned_inr: 7865,
    total_actual_inr: totalActual,
    remaining_inr: 7865 - totalActual,
    utilization_pct: Number(((totalActual / 7865) * 100).toFixed(1)),
    overall_status: "on_track",
    cap_headroom_inr: 8135,
    intercity_selection: null,
    categories: [
      {
        category: "stay",
        label: "Stay & Lodging",
        planned_inr: 5000,
        actual_inr: 0,
        variance_inr: -5000,
        utilization_pct: 0,
        status: "on_track",
        is_estimate: true,
      },
      {
        category: "food",
        label: "Food & Chai",
        planned_inr: 1500,
        actual_inr: foodActual,
        variance_inr: foodActual - 1500,
        utilization_pct: Number(((foodActual / 1500) * 100).toFixed(1)),
        status: foodActual > 1500 ? "over_budget" : "on_track",
        is_estimate: true,
      },
      {
        category: "transport",
        label: "Transport & Transit",
        planned_inr: 250,
        actual_inr: 0,
        variance_inr: -250,
        utilization_pct: 0,
        status: "on_track",
        is_estimate: true,
      },
      {
        category: "entry",
        label: "Monument Entries",
        planned_inr: 400,
        actual_inr: 0,
        variance_inr: -400,
        utilization_pct: 0,
        status: "on_track",
        is_estimate: true,
      },
      {
        category: "buffer",
        label: "Buffer & Misc",
        planned_inr: 715,
        actual_inr: 0,
        variance_inr: -715,
        utilization_pct: 0,
        status: "on_track",
        is_estimate: true,
      },
    ],
    days: [
      {
        day_number: 1,
        title: "Day 1: Walled City",
        planned_inr: 7150,
        actual_inr: totalActual,
        variance_inr: totalActual - 7150,
      },
    ],
    expenses,
    alerts: [],
  };
}

describe("Raahi Milestone 6 Budget & Expense Tracker UI", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.restoreAllMocks();
  });

  it("renders pre-trip category estimates, adds an expense, updates actual totals, and deletes it", async () => {
    let expensesState: ExpenseItem[] = [];

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method || "GET";

        if (url.includes("/api/plans/generate")) {
          return new Response(JSON.stringify(MOCK_PLAN), { status: 200 });
        }
        if (url.includes("/api/transport/origins")) {
          return new Response(
            JSON.stringify({ city_id: "jaipur", last_curated: "2026-11-27", arrival_hubs: [], origins: [] }),
            { status: 200 }
          );
        }
        if (url.includes("/api/budget/expenses/") && method === "DELETE") {
          const expId = url.split("/").pop() || "";
          expensesState = expensesState.filter((e) => e.expense_id !== expId);
          return new Response(JSON.stringify({ deleted: true, expense_id: expId }), { status: 200 });
        }
        if (url.endsWith("/api/budget/expenses") && method === "POST") {
          const body = JSON.parse(String(init?.body || "{}"));
          const created: ExpenseItem = {
            expense_id: "exp_mock1",
            plan_id: body.plan_id,
            day_number: body.day_number,
            category: body.category,
            title: body.title,
            amount_inr: body.amount_inr,
            note: body.note || "",
            created_at: "2026-11-27T12:00:00Z",
          };
          expensesState = [created, ...expensesState];
          return new Response(JSON.stringify(created), { status: 201 });
        }
        if (url.includes("/api/budget/plan_budget123")) {
          return new Response(JSON.stringify(makeSummary(expensesState)), { status: 200 });
        }
        return new Response("Not found", { status: 404 });
      })
    );

    render(<BudgetView />);

    await waitFor(() => {
      expect(screen.getByText(/Stay & Lodging/i)).toBeInTheDocument();
      expect(screen.getByText(/Buffer & Misc/i)).toBeInTheDocument();
      expect(screen.getByTestId("total-actual-spent")).toHaveTextContent("₹0");
    });

    fireEvent.change(screen.getByLabelText(/Item \/ Place/i), {
      target: { value: "Rawat Pyaz Kachori" },
    });
    fireEvent.change(screen.getByLabelText(/Amount Spent/i), {
      target: { value: "650" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Add Expense/i }));

    await waitFor(() => {
      expect(screen.getByText("Rawat Pyaz Kachori")).toBeInTheDocument();
      expect(screen.getByTestId("total-actual-spent")).toHaveTextContent("₹650");
    });

    fireEvent.click(screen.getByRole("button", { name: /Delete Rawat Pyaz Kachori/i }));

    await waitFor(() => {
      expect(screen.queryByText("Rawat Pyaz Kachori")).not.toBeInTheDocument();
      expect(screen.getByTestId("total-actual-spent")).toHaveTextContent("₹0");
    });
  });
});
