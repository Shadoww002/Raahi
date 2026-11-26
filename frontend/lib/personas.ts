import type { TripProfileInput } from "./types";

export interface DemoPersona {
  id: string;
  label: string;
  profile: TripProfileInput;
}

export const QUICK_PERSONAS: DemoPersona[] = [
  {
    id: "family_senior",
    label: "Family + Seniors (3d, Mid, Veg)",
    profile: {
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
  },
  {
    id: "solo_backpacker",
    label: "Solo Backpacker (2d, Hostel, Budget)",
    profile: {
      city_id: "jaipur",
      traveler_name: "Solo Demo",
      duration_days: 2,
      group_type: "solo",
      group_size: 1,
      has_seniors: false,
      has_kids: false,
      budget_tier: "budget",
      total_budget_inr: 3200,
      daily_budget_inr: 1600,
      vibes: ["photography", "shopping"],
      pace: "packed",
      mobility: "active",
      diet: "any",
      stay_tier: "hostel",
      season: "any",
      source_text: "",
      parser_mode: "manual",
    },
  },
  {
    id: "luxury_nightlife",
    label: "Friends Luxury & Nightlife (3d)",
    profile: {
      city_id: "jaipur",
      traveler_name: "Group Demo",
      duration_days: 3,
      group_type: "group",
      group_size: 4,
      has_seniors: false,
      has_kids: false,
      budget_tier: "luxury",
      total_budget_inr: 114000,
      daily_budget_inr: 38000,
      vibes: ["nightlife", "food"],
      pace: "moderate",
      mobility: "moderate",
      diet: "non_veg",
      stay_tier: "luxury",
      season: "post_monsoon",
      source_text: "",
      parser_mode: "manual",
    },
  },
];
