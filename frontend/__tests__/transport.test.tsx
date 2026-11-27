import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { TransportView } from "@/components/transport/TransportView";
import type { TransportOriginsResponse, TransportRankResponse } from "@/lib/types";

const MOCK_ORIGINS: TransportOriginsResponse = {
  city_id: "jaipur",
  last_curated: "2026-11-27",
  arrival_hubs: [
    {
      hub_id: "jaipur-junction",
      name: "Jaipur Junction Railway Station (JP)",
      mode: "train",
      area: "Bani Park & Station",
      distance_to_center_km: 2.2,
      last_mile_note: "Direct Jaipur Metro (Pink Line) nearby.",
    },
  ],
  origins: [
    {
      origin_id: "delhi",
      origin_name: "Delhi NCR",
      distance_km: 280,
      option_count: 2,
      modes: ["train", "flight"],
    },
    {
      origin_id: "bengaluru",
      origin_name: "Bengaluru",
      distance_km: 1980,
      option_count: 2,
      modes: ["flight", "train"],
    },
  ],
};

const MOCK_DELHI_RANK: TransportRankResponse = {
  city_id: "jaipur",
  origin_id: "delhi",
  origin_name: "Delhi NCR",
  distance_km: 280,
  preferred_mode: "any",
  profile_used: {
    city_id: "jaipur",
    traveler_name: "Family Demo",
    duration_days: 3,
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
  weights_used: {
    budget_fit: 0.25,
    comfort_score: 0.2,
    duration_efficiency: 0.2,
    season_weather_fit: 0.15,
    safety_rating: 0.1,
    preference_match: 0.1,
  },
  arrival_hubs: MOCK_ORIGINS.arrival_hubs,
  last_curated: "2026-11-27",
  results: [
    {
      option: {
        option_id: "del-train-express",
        mode: "train",
        sub_mode: "train_express",
        title: "Vande Bharat / Shatabdi Express",
        operator_hint: "Indian Railways (NDLS -> JP)",
        budget_tier: "mid",
        pricing_unit: "per_person",
        price_min_inr: 450,
        price_max_inr: 1450,
        duration_hours: 4.5,
        door_to_door_hours: 5.2,
        comfort_rating: 4.5,
        safety_rating: 4.7,
        season_scores: { winter: 0.85 },
        season_note: "Comfortable winter daytime rail.",
        booking_label: "Search trains on IRCTC",
        deep_link: "https://www.irctc.co.in/nget/train-search",
        secondary_label: "",
        secondary_link: "",
        source: "curated:raahi",
        verified: false,
        last_verified_date: "",
        confidence: "high",
      },
      score: 88.4,
      estimated_one_way_group_inr: 3800,
      estimated_one_way_per_person_inr: 950,
      estimated_round_trip_group_inr: 7600,
      is_estimate: true,
      factors: [
        {
          key: "budget_fit",
          label: "Budget Fit",
          raw_score: 0.92,
          weight: 0.25,
          contribution: 23.0,
          detail: "Est. ₹7,600 round-trip for 4",
        },
      ],
      why_this: "Strong on budget fit and travel time fit — Est. ₹3,800 one-way group (~₹950/person).",
      arrival_hub: MOCK_ORIGINS.arrival_hubs[0],
    },
  ],
};

const MOCK_BLR_RANK: TransportRankResponse = {
  ...MOCK_DELHI_RANK,
  origin_id: "bengaluru",
  origin_name: "Bengaluru",
  distance_km: 1980,
  results: [
    {
      ...MOCK_DELHI_RANK.results[0],
      option: {
        ...MOCK_DELHI_RANK.results[0].option,
        option_id: "blr-flight",
        mode: "flight",
        sub_mode: "flight",
        title: "Direct Flight (BLR -> JAI)",
        booking_label: "Check fares on Google Flights",
        deep_link: "https://www.google.com/travel/flights?q=Flights+to+Jaipur+from+Bengaluru",
      },
      score: 90.1,
    },
  ],
};

describe("Raahi Milestone 5 Transport UI", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.restoreAllMocks();
  });

  it("renders ranked transport options, factor breakdown, outbound deep links, and switches origins", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.includes("/api/transport/origins")) {
        return new Response(JSON.stringify(MOCK_ORIGINS), { status: 200 });
      }
      if (url.includes("/api/transport/rank")) {
        const body = init?.body ? JSON.parse(String(init.body)) : {};
        const payload = body.origin_id === "bengaluru" ? MOCK_BLR_RANK : MOCK_DELHI_RANK;
        return new Response(JSON.stringify(payload), { status: 200 });
      }
      return new Response("Not found", { status: 404 });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<TransportView />);

    await waitFor(() => {
      expect(screen.getByText(/Vande Bharat \/ Shatabdi Express/i)).toBeInTheDocument();
      expect(screen.getByText(/88%/i)).toBeInTheDocument();
      expect(screen.getByText(/Strong on budget fit and travel time fit/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /See why this ranks #1/i }));
    expect(screen.getByText(/Est\. ₹7,600 round-trip for 4/i)).toBeInTheDocument();
    expect(screen.getByText("92%")).toBeInTheDocument();
    expect(screen.queryByText(/pts/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/% wt/i)).not.toBeInTheDocument();

    const bookingLink = screen.getByRole("link", { name: /Search trains on IRCTC/i });
    expect(bookingLink).toHaveAttribute("href", "https://www.irctc.co.in/nget/train-search");

    fireEvent.click(screen.getByRole("button", { name: /Bengaluru/i }));

    await waitFor(() => {
      expect(screen.getByText(/Direct Flight \(BLR -> JAI\)/i)).toBeInTheDocument();
      expect(screen.getByText(/90%/i)).toBeInTheDocument();
    });
  });
});
