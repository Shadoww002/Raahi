import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ExploreView } from "@/components/explore/ExploreView";
import type { Place, RecommendationResponse } from "@/lib/types";

const MOCK_ANCHOR: Place = {
  place_id: "jaipur-attraction-amber-fort-r2591473",
  city: "jaipur",
  name: "Amber Fort",
  name_local: "",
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
  wikimedia_commons: "",
  image_attribution: "",
  osm_type: "relation",
  osm_id: 2591473,
  osm_tags_summary: '{"historic":"castle"}',
  short_description: "Fort Palace in Amer & Jal Mahal.",
  estimated_fields: ["entry_fee", "duration"],
  popularity_rank_score: 80,
  source: "osm:overpass",
  verified: false,
  last_verified_date: "",
  confidence: "high",
};

function makeResponse(category: Place["category"]): RecommendationResponse {
  const names: Record<Place["category"], string> = {
    attraction: "Amber Fort",
    stay: "Zostel Jaipur",
    food: "Shree Jagannath Gajak Bhandar",
    tip: "Arrive at Amber Fort before 09:00 AM",
  };
  return {
    city_id: "jaipur",
    category,
    demo_mode: false,
    anchor_name: "Jaipur center",
    anchor_lat: 26.9124,
    anchor_lon: 75.7873,
    weights_used: {
      vibe_match: 0.3,
      budget_fit: 0.2,
      group_and_mobility: 0.15,
      diet_and_style: 0.1,
      location_proximity: 0.1,
      prominence_richness: 0.1,
      data_trust: 0.05,
    },
    profile_used: {
      city_id: "jaipur",
      traveler_name: "Demo",
      duration_days: 3,
      group_type: "family",
      group_size: 4,
      has_seniors: true,
      has_kids: false,
      budget_tier: "mid",
      total_budget_inr: null,
      daily_budget_inr: 12000,
      vibes: ["spiritual", "heritage"],
      pace: "relaxed",
      mobility: "accessible",
      diet: "veg",
      stay_tier: "heritage_haveli",
      season: "winter",
      source_text: "",
      parser_mode: "manual",
    },
    total_candidates: 15,
    results: [
      {
        place: {
          ...MOCK_ANCHOR,
          place_id: `mock-${category}`,
          category,
          name: names[category],
          source: category === "tip" ? "curated:raahi" : "osm:overpass",
        },
        score: 78.4,
        base_score: 78.4,
        demo_penalty_applied: 0,
        distance_km: 2.3,
        factors: [
          {
            key: "vibe_match",
            label: "Vibe alignment",
            raw_score: 0.75,
            weight: 0.3,
            contribution: 22.5,
            detail: "Matches your heritage vibes",
          },
          {
            key: "budget_fit",
            label: "Budget fit",
            raw_score: 1.0,
            weight: 0.2,
            contribution: 20.0,
            detail: "Fits your mid budget",
          },
        ],
        why_this: "Matches your heritage vibes (+22.5) and Fits your mid budget (+20.0) in Amer & Jal Mahal.",
        explanation_mode: "template",
      },
    ],
  };
}

describe("Raahi Milestone 2 Unified Explore Views", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.restoreAllMocks();
  });

  it("switches across Attractions, Stays, Food, and Tips and opens score factor breakdown", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.includes("/api/recommendations/anchors")) {
        return new Response(JSON.stringify([MOCK_ANCHOR]), { status: 200 });
      }
      if (url.includes("/api/recommendations") && init?.method === "POST") {
        const body = JSON.parse(String(init.body));
        return new Response(JSON.stringify(makeResponse(body.category || "attraction")), {
          status: 200,
        });
      }
      return new Response("Not found", { status: 404 });
    });

    vi.stubGlobal("fetch", fetchMock);

    render(<ExploreView />);

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Amber Fort" })).toBeInTheDocument();
      expect(screen.getByText(/78\/100 Match/i)).toBeInTheDocument();
      expect(screen.getByText(/Matches your heritage vibes \(\+22\.5\)/i)).toBeInTheDocument();
    });

    // Open PlaceDetailDialog and inspect factor breakdown
    fireEvent.click(screen.getByRole("button", { name: /Details →/i }));
    expect(screen.getByText(/Transparent Score Factor Breakdown/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /^Close$/i }));

    // Switch to Stays, Food, and Don't-Miss Tips tabs
    fireEvent.click(screen.getByRole("tab", { name: /Stays/i }));
    await waitFor(() => {
      expect(screen.getByText("Zostel Jaipur")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("tab", { name: /Food/i }));
    await waitFor(() => {
      expect(screen.getByText("Shree Jagannath Gajak Bhandar")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("tab", { name: /Don't-Miss & Tips/i }));
    await waitFor(() => {
      expect(screen.getByText("Arrive at Amber Fort before 09:00 AM")).toBeInTheDocument();
    });
  });
});
