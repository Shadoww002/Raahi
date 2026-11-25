export type PlaceCategory = "stay" | "food" | "attraction" | "tip";
export type ConfidenceLevel = "high" | "medium" | "low";
export type BudgetTier = "free" | "budget" | "mid" | "luxury" | "unknown";

export interface Place {
  place_id: string;
  city: string;
  name: string;
  name_local: string;
  category: PlaceCategory;
  subcategory: string;
  lat: number;
  lon: number;
  area: string;
  address: string;
  vibes: string[];
  suitable_groups: string[];
  stay_tier: string;
  diet_tags: string[];
  budget_tier: BudgetTier;
  price_min_inr: number | null;
  price_max_inr: number | null;
  entry_fee_inr: number | null;
  price_is_estimate: boolean;
  opening_hours_osm: string;
  typical_open_time: string;
  typical_close_time: string;
  hours_is_estimate: boolean;
  best_time_of_day: string;
  estimated_duration_min: number;
  mobility_access: string;
  crowd_level: string;
  indoor_outdoor: string;
  phone: string;
  website: string;
  wikidata_id: string;
  wikimedia_commons: string;
  image_attribution: string;
  osm_type: "node" | "way" | "relation" | "curated";
  osm_id: number | null;
  osm_tags_summary: string;
  short_description: string;
  estimated_fields: string[];
  popularity_rank_score: number;
  source: string;
  verified: boolean;
  last_verified_date: string;
  confidence: ConfidenceLevel;
}

export type TravelGroupType = "solo" | "couple" | "family" | "group";
export type BudgetTierPref = "budget" | "mid" | "luxury";
export type TripPace = "relaxed" | "moderate" | "packed";
export type MobilityNeed = "accessible" | "moderate" | "active";
export type DietPreference = "any" | "veg" | "vegan" | "jain" | "non_veg";
export type StayTierPref = "hostel" | "budget" | "mid" | "heritage_haveli" | "luxury";
export type SeasonPref = "any" | "winter" | "summer" | "monsoon" | "post_monsoon";
export type VibeTag =
  | "heritage"
  | "spiritual"
  | "food"
  | "shopping"
  | "nature"
  | "nightlife"
  | "photography"
  | "art_culture";
export type ParserMode = "manual" | "rule_based" | "llm";

export interface TripProfileInput {
  city_id: string;
  traveler_name: string;
  duration_days: number;
  group_type: TravelGroupType;
  group_size: number;
  has_seniors: boolean;
  has_kids: boolean;
  budget_tier: BudgetTierPref;
  total_budget_inr: number | null;
  daily_budget_inr: number;
  vibes: VibeTag[];
  pace: TripPace;
  mobility: MobilityNeed;
  diet: DietPreference;
  stay_tier: StayTierPref;
  season: SeasonPref;
  source_text: string;
  parser_mode: ParserMode;
}

export interface SavedTripProfile extends TripProfileInput {
  profile_id: string;
  created_at: string;
  updated_at: string;
}

export interface NLParseResponse {
  profile: TripProfileInput;
  parser_mode: ParserMode;
  matched_fields: string[];
  defaulted_fields: string[];
  parse_confidence: number;
  notes: string[];
}

export interface CityInfo {
  city_id: string;
  display_name: string;
  state: string;
  country: string;
  currency: string;
  stats: {
    total: number;
    attraction: number;
    food: number;
    stay: number;
    tip: number;
    verified: number;
  };
}

export interface ScoreFactorContribution {
  key: string;
  label: string;
  raw_score: number;
  weight: number;
  contribution: number;
  detail: string;
}

export interface ScoredPlace {
  place: Place;
  score: number;
  base_score: number;
  demo_penalty_applied: number;
  distance_km: number;
  factors: ScoreFactorContribution[];
  why_this: string;
  explanation_mode: string;
}

export interface RecommendationResponse {
  city_id: string;
  category: PlaceCategory | null;
  demo_mode: boolean;
  anchor_name: string;
  anchor_lat: number;
  anchor_lon: number;
  weights_used: Record<string, number>;
  profile_used: TripProfileInput;
  total_candidates: number;
  results: ScoredPlace[];
}

export const VIBE_OPTIONS: { value: VibeTag; label: string; hint: string }[] = [
  { value: "heritage", label: "Forts & Heritage", hint: "Palaces, stepwells, monuments" },
  { value: "food", label: "Food & Chai", hint: "Street food, kachori, cafes" },
  { value: "shopping", label: "Bazaars & Crafts", hint: "Textiles, gems, souvenirs" },
  { value: "spiritual", label: "Temples & Calm", hint: "Mandirs, morning darshan" },
  { value: "nature", label: "Hills & Gardens", hint: "Sunsets, viewpoints, lakes" },
  { value: "photography", label: "Photography", hint: "Golden-hour Pink City spots" },
  { value: "art_culture", label: "Museums & Art", hint: "Galleries, local crafts" },
  { value: "nightlife", label: "Rooftops & Evenings", hint: "Late lounges, evening views" },
];

export const GROUP_OPTIONS: { value: TravelGroupType; label: string; defaultSize: number }[] = [
  { value: "solo", label: "Solo", defaultSize: 1 },
  { value: "couple", label: "Couple", defaultSize: 2 },
  { value: "family", label: "Family", defaultSize: 3 },
  { value: "group", label: "Friends / Group", defaultSize: 4 },
];

export const BUDGET_OPTIONS: {
  value: BudgetTierPref;
  label: string;
  dailyPerPerson: number;
  hint: string;
}[] = [
  { value: "budget", label: "Budget", dailyPerPerson: 1500, hint: "Hostels, street food, autos" },
  { value: "mid", label: "Comfortable Mid", dailyPerPerson: 3500, hint: "Boutique stays, cafes, cabs" },
  { value: "luxury", label: "Royal Luxury", dailyPerPerson: 9000, hint: "Palace stays, fine dining" },
];

export const PACE_OPTIONS: { value: TripPace; label: string; hint: string }[] = [
  { value: "relaxed", label: "Relaxed", hint: "2–3 unhurried stops/day" },
  { value: "moderate", label: "Balanced", hint: "3–4 stops with midday break" },
  { value: "packed", label: "Packed", hint: "Early start to late evening" },
];

export const MOBILITY_OPTIONS: { value: MobilityNeed; label: string }[] = [
  { value: "accessible", label: "Minimal stairs / Accessible" },
  { value: "moderate", label: "Normal walking" },
  { value: "active", label: "Active fort climbs & treks" },
];

export const DIET_OPTIONS: { value: DietPreference; label: string }[] = [
  { value: "any", label: "No restriction" },
  { value: "veg", label: "Vegetarian" },
  { value: "jain", label: "Jain-friendly" },
  { value: "vegan", label: "Vegan" },
  { value: "non_veg", label: "Non-veg friendly" },
];

export const STAY_TIER_OPTIONS: { value: StayTierPref; label: string }[] = [
  { value: "hostel", label: "Backpacker Hostel" },
  { value: "budget", label: "Budget Hotel / Guesthouse" },
  { value: "mid", label: "Mid-Range Boutique" },
  { value: "heritage_haveli", label: "Heritage Haveli" },
  { value: "luxury", label: "Luxury Palace / 5-Star" },
];

export const SEASON_OPTIONS: { value: SeasonPref; label: string }[] = [
  { value: "any", label: "Flexible dates" },
  { value: "winter", label: "Winter (Dec–Feb)" },
  { value: "post_monsoon", label: "Pleasant (Oct–Nov / Mar)" },
  { value: "summer", label: "Summer (Apr–Jun)" },
  { value: "monsoon", label: "Monsoon (Jul–Sep)" },
];
