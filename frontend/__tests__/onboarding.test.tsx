import React from "react";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { OnboardingFlow } from "@/components/onboarding/OnboardingFlow";
import { PlaceCard } from "@/components/places/PlaceCard";
import { PlaceDetailDialog } from "@/components/places/PlaceDetailDialog";
import { extractApiErrorMessage } from "@/lib/api";
import { isPlanStaleForProfile } from "@/lib/city";
import type { Place, TripPlan, TripProfileInput } from "@/lib/types";

const SAMPLE_PLACE: Place = {
  place_id: "jaipur-attraction-hawa-mahal-n542886858",
  city: "jaipur",
  name: "Hawa Mahal",
  name_local: "हवा महल",
  category: "attraction",
  subcategory: "monument",
  lat: 26.9239,
  lon: 75.8269,
  area: "Walled City / Pink City",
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
  opening_hours_osm: "Mon-Su 09:00-18:30",
  typical_open_time: "09:00",
  typical_close_time: "18:30",
  hours_is_estimate: true,
  best_time_of_day: "morning",
  estimated_duration_min: 60,
  mobility_access: "moderate_stairs",
  crowd_level: "high",
  indoor_outdoor: "mixed",
  phone: "",
  website: "",
  wikidata_id: "Q734690",
  wikimedia_commons: "",
  image_attribution: "",
  osm_type: "node",
  osm_id: 542886858,
  osm_tags_summary: '{"historic":"monument"}',
  short_description: "Monument in Walled City / Pink City.",
  estimated_fields: ["typical_hours", "entry_fee"],
  popularity_rank_score: 65,
  source: "osm:overpass",
  verified: false,
  last_verified_date: "",
  confidence: "high",
};

describe("Raahi Milestone 1 Onboarding & Design System", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.restoreAllMocks();
  });

  it("renders Padharo greeting and parses + saves a profile via API", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/cities") || url.includes("/api/cities?")) {
        return new Response(
          JSON.stringify([
            {
              city_id: "jaipur",
              display_name: "Jaipur",
              tagline: "Pink City · Forts, palaces & bustling bazaars",
              state: "Rajasthan",
              country: "India",
              currency: "INR",
              stats: { total: 510, attraction: 205, food: 170, stay: 135, tip: 12, verified: 0 },
            },
            {
              city_id: "udaipur",
              display_name: "Udaipur",
              tagline: "City of Lakes · Sunset palaces & lakeside ghats",
              state: "Rajasthan",
              country: "India",
              currency: "INR",
              stats: { total: 215, attraction: 81, food: 49, stay: 85, tip: 7, verified: 0 },
            },
          ]),
          { status: 200 }
        );
      }
      if (url.includes("/api/cities/")) {
        const isUdaipur = url.includes("/api/cities/udaipur");
        return new Response(
          JSON.stringify({
            city_id: isUdaipur ? "udaipur" : "jaipur",
            display_name: isUdaipur ? "Udaipur" : "Jaipur",
            state: "Rajasthan",
            country: "India",
            currency: "INR",
            stats: { total: isUdaipur ? 215 : 510, attraction: 81, food: 49, stay: 85, tip: 7, verified: 0 },
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/places/preview")) {
        return new Response(JSON.stringify([SAMPLE_PLACE]), { status: 200 });
      }
      if (url.includes("/api/profiles/parse")) {
        return new Response(
          JSON.stringify({
            profile: {
              city_id: "jaipur",
              traveler_name: "",
              duration_days: 4,
              group_type: "family",
              group_size: 3,
              has_seniors: true,
              has_kids: false,
              budget_tier: "mid",
              total_budget_inr: 20000,
              daily_budget_inr: 5000,
              vibes: ["heritage", "food"],
              pace: "relaxed",
              mobility: "accessible",
              diet: "veg",
              stay_tier: "mid",
              season: "winter",
              source_text: "4 days with parents",
              parser_mode: "rule_based",
            },
            parser_mode: "rule_based",
            matched_fields: ["duration_days", "group_type", "budget", "vibes", "pace"],
            defaulted_fields: [],
            parse_confidence: 0.83,
            notes: [],
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/auth/config")) {
        return new Response(JSON.stringify({ enabled: false, client_id: "" }), { status: 200 });
      }
      if (url.includes("/api/profiles") && (!init?.method || init.method === "GET")) {
        return new Response(JSON.stringify([]), { status: 200 });
      }
      if (url.includes("/api/profiles") && (init?.method === "POST" || init?.method === "PUT")) {
        const body = JSON.parse(String(init.body));
        return new Response(
          JSON.stringify({
            ...body,
            profile_id: "prof_test123",
            created_at: "2026-11-26T00:00:00Z",
            updated_at: "2026-11-26T00:00:00Z",
          }),
          { status: init.method === "POST" ? 201 : 200 }
        );
      }
      return new Response("Not found", { status: 404 });
    });

    vi.stubGlobal("fetch", fetchMock);

    render(<OnboardingFlow />);

    // Open value-first Homepage renders greeting, Start Planning, and Demo CTA immediately without a login wall
    expect(screen.getByText(/Padharo! Your Rajasthan trip, sorted\./i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Start Planning/i })).toBeInTheDocument();
    expect(screen.queryByText(/Ready to enable/i)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Launch Pre-Loaded Demo Trip/i })).toBeInTheDocument();

    // Optional Guest Details & Origin City save cleanly without blocking preferences
    fireEvent.change(screen.getByLabelText(/Traveler Name/i), { target: { value: "Sanjay" } });
    fireEvent.change(screen.getByLabelText(/Travelling from where\?/i), { target: { value: "Mumbai" } });
    fireEvent.click(screen.getByRole("button", { name: /Save Guest Info/i }));
    expect(window.localStorage.getItem("raahi_origin_city")).toBe("Mumbai");

    // Step 1: Searchable Rajasthan Cities + Multi-City toggle visible immediately
    expect(screen.getByText(/1\. Choose your Rajasthan destination/i)).toBeInTheDocument();

    const searchInput = screen.getByLabelText(/Search Rajasthan city/i);
    fireEvent.change(searchInput, { target: { value: "Udaipur" } });
    const cityGroup = screen.getByRole("group", { name: /Rajasthan destination cities/i });
    expect(within(cityGroup).getByRole("button", { name: /Udaipur/i })).toBeInTheDocument();
    expect(within(cityGroup).queryByRole("button", { name: /Jaipur/i })).not.toBeInTheDocument();
    fireEvent.change(searchInput, { target: { value: "" } });

    const textarea = screen.getByLabelText(/Describe your Jaipur trip preferences/i);
    fireEvent.change(textarea, { target: { value: "4 days with parents, forts and food" } });
    fireEvent.click(screen.getByRole("button", { name: /Understand My Trip/i }));

    await waitFor(() => {
      expect(screen.getByTestId("duration-value")).toHaveTextContent("4 days");
    });

    fireEvent.click(screen.getByRole("button", { name: /Save Trip Profile/i }));

    await waitFor(() => {
      expect(screen.getByText(/Trip profile saved!/i)).toBeInTheDocument();
      expect(
        screen.getByRole("link", { name: /View My Itinerary/i })
      ).toHaveAttribute("href", "/plan?profile_id=prof_test123");
      expect(screen.getByRole("link", { name: /Getting to Jaipur/i })).toBeInTheDocument();
      expect(screen.getByRole("link", { name: /Animated Route Map/i })).toBeInTheDocument();
    });

    // Change city directly inside Saved Profile card
    const citySelect = screen.getByLabelText(/Change destination city in profile/i);
    fireEvent.change(citySelect, { target: { value: "udaipur" } });

    await waitFor(() => {
      expect(screen.getByRole("link", { name: /Getting to Udaipur/i })).toBeInTheDocument();
    });
  });

  it("renders PlaceCard without clutter badges and opens/closes PlaceDetailDialog", () => {
    const onClose = vi.fn();
    const { rerender } = render(
      <PlaceCard place={SAMPLE_PLACE} onSelect={() => { }} />
    );

    expect(screen.getByText("Hawa Mahal")).toBeInTheDocument();
    expect(screen.queryByText(/Unverified/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/^Verified$/i)).not.toBeInTheDocument();

    rerender(<PlaceDetailDialog place={SAMPLE_PLACE} onClose={onClose} />);
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: /View on OpenStreetMap/i })
    ).toBeInTheDocument();

    fireEvent.keyDown(window, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("resumes saved profile directly on open Homepage and allows Multi-City circuit tab toggle", async () => {
    window.localStorage.setItem("raahi_active_profile_id", "prof_legacy123");
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/cities/jaipur")) {
          return new Response(
            JSON.stringify({
              city_id: "jaipur",
              display_name: "Jaipur",
              state: "Rajasthan",
              country: "India",
              currency: "INR",
              stats: { total: 452, attraction: 171, food: 146, stay: 135, tip: 12, verified: 0 },
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/profiles/prof_legacy123")) {
          return new Response(
            JSON.stringify({
              profile_id: "prof_legacy123",
              city_id: "jaipur",
              traveler_name: "Legacy User",
              duration_days: 3,
              group_type: "couple",
              group_size: 2,
              has_seniors: false,
              has_kids: false,
              budget_tier: "mid",
              total_budget_inr: null,
              daily_budget_inr: 7000,
              vibes: ["heritage", "food"],
              pace: "moderate",
              mobility: "moderate",
              diet: "any",
              stay_tier: "mid",
              season: "any",
              source_text: "",
              parser_mode: "manual",
              created_at: "2026-11-26T00:00:00Z",
              updated_at: "2026-11-26T00:00:00Z",
            }),
            { status: 200 }
          );
        }
        return new Response(JSON.stringify([]), { status: 200 });
      })
    );

    render(<OnboardingFlow />);

    await waitFor(() => {
      expect(screen.getByText(/Continue your trip:/i)).toBeInTheDocument();
      expect(screen.getByRole("tab", { name: /Multi-City Circuit/i })).toBeInTheDocument();
      expect(screen.queryByText(/Google Sign-In/i)).not.toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("tab", { name: /Multi-City Circuit/i }));
    expect(screen.getByText(/Multi-City Rajasthan Circuit Planner/i)).toBeInTheDocument();
  });

  it("extracts readable FastAPI 422 validation messages and detects stale plans", () => {
    expect(
      extractApiErrorMessage(
        {
          detail: [
            { loc: ["body", "end_date"], msg: "Value error, End date must be on or after start date" },
            { loc: ["body", "daily_budget_inr"], msg: "Input should be less than or equal to 1000000" },
          ],
        },
        422
      )
    ).toBe(
      "End date must be on or after start date; Input should be less than or equal to 1000000"
    );

    const baseProfile: TripProfileInput = {
      city_id: "jaipur",
      traveler_name: "Sanjay",
      duration_days: 3,
      group_type: "couple",
      group_size: 2,
      has_seniors: false,
      has_kids: false,
      budget_tier: "mid",
      total_budget_inr: null,
      daily_budget_inr: 7000,
      vibes: ["heritage", "food"],
      pace: "moderate",
      mobility: "moderate",
      diet: "any",
      stay_tier: "mid",
      season: "any",
      source_text: "",
      parser_mode: "manual",
    };

    const plan = {
      plan_id: "plan_1",
      city_id: "jaipur",
      profile_id: "prof_1",
      profile_used: { ...baseProfile },
      base_stay: SAMPLE_PLACE,
      stay_nightly_inr: 2500,
      stay_why_this: "",
      days: [],
      total_estimated_cost_inr: 15000,
      total_distance_km: 10,
      demo_mode: false,
      routing_mode: "haversine",
      local_search_swaps_applied: 0,
      validation: { passed: true, checks_run: [], violations: [], warnings: [] },
      version: 1,
      can_undo: false,
      is_read_only: false,
      created_at: null,
    } as TripPlan;

    expect(isPlanStaleForProfile(plan, baseProfile)).toBe(false);
    expect(isPlanStaleForProfile(plan, { ...baseProfile, duration_days: 5 })).toBe(true);
    expect(isPlanStaleForProfile(plan, { ...baseProfile, daily_budget_inr: 3000 })).toBe(true);
    expect(
      isPlanStaleForProfile({ ...plan, version: 2, can_undo: true }, { ...baseProfile, duration_days: 5 })
    ).toBe(false);
  });

  it("scales budget with group tweaks and recovers transparently when PUT returns 404", async () => {
    window.localStorage.setItem("raahi_active_profile_id", "prof_stale_404");
    window.localStorage.setItem("raahi_active_plan_id", "plan_old");

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = (init?.method || "GET").toUpperCase();
        if (url.includes("/api/auth/guest")) {
          return new Response(
            JSON.stringify({
              token: "guest_tok",
              token_type: "bearer",
              expires_in_seconds: 3600,
              user: { sub: "g", email: "", name: "Guest", picture: "", email_verified: false, auth_provider: "guest" },
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/cities/jaipur")) {
          return new Response(
            JSON.stringify({
              city_id: "jaipur",
              display_name: "Jaipur",
              state: "Rajasthan",
              country: "India",
              currency: "INR",
              stats: { total: 452, attraction: 171, food: 146, stay: 135, tip: 12, verified: 0 },
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/profiles/prof_stale_404") && method === "GET") {
          return new Response(
            JSON.stringify({
              profile_id: "prof_stale_404",
              city_id: "jaipur",
              traveler_name: "Sanjay",
              duration_days: 3,
              group_type: "couple",
              group_size: 2,
              adults_count: 2,
              children_count: 0,
              seniors_count: 0,
              has_seniors: false,
              has_kids: false,
              budget_tier: "mid",
              total_budget_inr: null,
              daily_budget_inr: 7000,
              vibes: ["heritage", "food"],
              pace: "moderate",
              mobility: "moderate",
              diet: "any",
              stay_tier: "mid",
              season: "any",
              source_text: "",
              parser_mode: "manual",
              created_at: "2026-11-26T00:00:00Z",
              updated_at: "2026-11-26T00:00:00Z",
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/profiles/prof_stale_404") && method === "PUT") {
          return new Response(JSON.stringify({ detail: "Profile not found." }), { status: 404 });
        }
        if (url.endsWith("/api/profiles") && method === "POST") {
          const body = JSON.parse(String(init?.body || "{}"));
          return new Response(
            JSON.stringify({
              ...body,
              profile_id: "prof_recovered",
              created_at: "2026-11-26T00:00:00Z",
              updated_at: "2026-11-26T00:00:00Z",
            }),
            { status: 201 }
          );
        }
        return new Response(JSON.stringify([]), { status: 200 });
      })
    );

    render(<OnboardingFlow />);
    await waitFor(() => {
      expect(screen.getByText(/Continue your trip:/i)).toBeInTheDocument();
    });

    const adultsInput = screen.getByLabelText(/Adults \(18–59\)/i);
    fireEvent.change(adultsInput, { target: { value: "4" } });

    const dailyBudgetInput = screen.getByLabelText(/Daily group budget \(INR\)/i) as HTMLInputElement;
    expect(Number(dailyBudgetInput.value)).toBe(14000);

    fireEvent.click(screen.getByRole("button", { name: /Update Trip Profile/i }));

    await waitFor(() => {
      expect(window.localStorage.getItem("raahi_active_profile_id")).toBe("prof_recovered");
      expect(window.localStorage.getItem("raahi_active_plan_id")).toBeNull();
    });
  });
});
