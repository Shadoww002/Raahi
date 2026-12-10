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
  verification_status?: string;
  is_must_see?: boolean;
  is_evening_experience?: boolean;
  is_chain?: boolean;
  opening_hours_by_day?: Record<string, string>;
  closed_weekdays?: number[];
  entry_fee_indian_inr?: number | null;
  entry_fee_student_inr?: number | null;
  entry_fee_foreign_inr?: number | null;
  safety_note?: string;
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

export interface GoogleAuthConfig {
  enabled: boolean;
  client_id: string;
}

export interface AuthenticatedTraveler {
  user_id?: string;
  sub: string;
  email: string;
  name: string;
  picture: string;
  origin_city?: string;
  email_verified: boolean;
  auth_provider: string;
}

export interface AuthSessionResponse {
  token: string;
  token_type: string;
  expires_in_seconds: number;
  user: AuthenticatedTraveler;
}

export interface TripProfileInput {
  city_id: string;
  traveler_name: string;
  traveler_email?: string;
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
  start_date?: string;
  end_date?: string;
  visitor_type?: "indian" | "student" | "foreign";
  adults_count?: number | null;
  children_count?: number;
  seniors_count?: number;
  safety_priority?: boolean;
  evening_preference?: string;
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
  tagline?: string;
  state: string;
  country: string;
  currency: string;
  center?: { lat: number; lon: number };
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

export type StopRole =
  | "stay_start"
  | "attraction"
  | "lunch"
  | "dinner"
  | "stay_end";

export interface ScheduledStop {
  order_index: number;
  role: StopRole;
  place: Place;
  arrival_min: number;
  departure_min: number;
  arrival_time: string;
  departure_time: string;
  duration_min: number;
  open_min: number;
  close_min: number;
  estimated_cost_inr: number;
  cost_is_estimate: boolean;
  score: number;
  why_this: string;
  locked?: boolean;
  status?: "pending" | "arrived" | "skipped";
  safety_alert?: string;
  closed_warning?: string;
}

export interface RouteLeg {
  from_place_id: string;
  to_place_id: string;
  from_name: string;
  to_name: string;
  distance_km: number;
  travel_min: number;
  travel_source: string;
  travel_is_estimate: boolean;
  geometry_coords: number[][];
}

export interface PlanDay {
  day_number: number;
  date_iso?: string;
  weekday_label?: string;
  title: string;
  zone_focus: string;
  stops: ScheduledStop[];
  legs: RouteLeg[];
  tips: Place[];
  alternatives: Place[];
  attractions_count: number;
  active_minutes: number;
  total_distance_km: number;
  total_travel_min: number;
  stay_cost_inr: number;
  food_cost_inr: number;
  entry_cost_inr: number;
  transport_cost_inr: number;
  estimated_total_inr: number;
}

export interface PlanValidationResult {
  passed: boolean;
  checks_run: string[];
  violations: string[];
  warnings: string[];
}

export interface TripPlan {
  plan_id: string;
  city_id: string;
  profile_id: string | null;
  profile_used: TripProfileInput;
  base_stay: Place;
  stay_nightly_inr: number;
  stay_why_this: string;
  days: PlanDay[];
  total_estimated_cost_inr: number;
  total_distance_km: number;
  demo_mode: boolean;
  routing_mode: string;
  local_search_swaps_applied: number;
  validation: PlanValidationResult;
  version?: number;
  can_undo?: boolean;
  share_token?: string | null;
  is_read_only?: boolean;
  quality_notes?: string[];
  created_at: string | null;
}

export interface ShareLinkResponse {
  plan_id: string;
  share_token: string;
  read_only: boolean;
}

export type PlanEditAction =
  | "add_stop"
  | "remove_stop"
  | "replace_stop"
  | "move_stop"
  | "reorder_stops"
  | "update_duration"
  | "lock_stop"
  | "unlock_stop"
  | "regenerate_unlocked"
  | "update_preferences"
  | "set_stop_status";

export interface PlanEditRequestPayload {
  action: PlanEditAction;
  day_number?: number;
  target_day_number?: number | null;
  place_id?: string | null;
  replacement_place_id?: string | null;
  ordered_place_ids?: string[] | null;
  duration_min?: number | null;
  pace?: TripPace | null;
  daily_budget_inr?: number | null;
  status?: "pending" | "arrived" | "skipped" | null;
  preview?: boolean;
}

export interface PlanChangeDiff {
  candidate_plan: TripPlan;
  changes_summary: string[];
  added_place_names: string[];
  removed_place_names: string[];
  preserved_locked_names: string[];
  travel_time_delta_min: number;
  cost_delta_inr: number;
  applied: boolean;
  edit_request?: PlanEditRequestPayload | null;
}

export interface ChatEditResponse {
  plan: TripPlan;
  assistant_summary: string;
  operations_applied: string[];
  used_llm: boolean;
  pending_confirmation?: boolean;
  preview_diff?: PlanChangeDiff | null;
}

export interface IntercityTransitLeg {
  from_city_id: string;
  to_city_id: string;
  from_city_name: string;
  to_city_name: string;
  mode: string;
  recommended_title: string;
  duration_hours: number;
  estimated_cost_inr: number;
  cost_is_estimate: boolean;
  notes: string;
  booking_link: string;
}

export interface MultiCityCircuitRequestPayload {
  city_ids: string[];
  total_days: number;
  days_per_city?: number[] | null;
  profile?: TripProfileInput | null;
  demo_mode?: boolean;
  use_osrm?: boolean;
  save_legs?: boolean;
}

export interface MultiCityCircuitResponse {
  circuit_title: string;
  total_days: number;
  city_ids: string[];
  city_plans: TripPlan[];
  intercity_legs: IntercityTransitLeg[];
  total_local_cost_inr: number;
  total_intercity_cost_inr: number;
  total_estimated_cost_inr: number;
  all_validations_passed: boolean;
}

export interface CorridorFoodStop {
  place: Place;
  corridor_distance_km: number;
  route_progress: number;
  near_leg_index: number;
  score: number;
  why_this: string;
  locked?: boolean;
  status?: "pending" | "arrived" | "skipped";
  safety_alert?: string;
  closed_warning?: string;
}

export interface PlanMapData {
  plan: TripPlan;
  corridor_food_by_day: Record<string, CorridorFoodStop[]>;
}

export type TransportMode = "train" | "flight" | "bus" | "car";
export type PreferredTransportMode = "any" | TransportMode;
export type PricingUnit = "per_person" | "per_vehicle";

export interface ArrivalHub {
  hub_id: string;
  name: string;
  mode: TransportMode;
  area: string;
  distance_to_center_km: number;
  last_mile_note: string;
}

export interface CuratedTransportOption {
  option_id: string;
  mode: TransportMode;
  sub_mode: string;
  title: string;
  operator_hint: string;
  budget_tier: BudgetTierPref;
  pricing_unit: PricingUnit;
  price_min_inr: number;
  price_max_inr: number;
  duration_hours: number;
  door_to_door_hours: number;
  comfort_rating: number;
  safety_rating: number;
  season_scores: Record<string, number>;
  season_note: string;
  booking_label: string;
  deep_link: string;
  secondary_label: string;
  secondary_link: string;
  source: string;
  verified: boolean;
  last_verified_date: string;
  confidence: ConfidenceLevel;
  verification_status?: string;
  is_must_see?: boolean;
  is_evening_experience?: boolean;
  is_chain?: boolean;
  opening_hours_by_day?: Record<string, string>;
  closed_weekdays?: number[];
  entry_fee_indian_inr?: number | null;
  entry_fee_student_inr?: number | null;
  entry_fee_foreign_inr?: number | null;
  safety_note?: string;
}

export interface TransportOriginSummary {
  origin_id: string;
  origin_name: string;
  distance_km: number;
  option_count: number;
  modes: TransportMode[];
}

export interface TransportOriginsResponse {
  city_id: string;
  last_curated: string;
  arrival_hubs: ArrivalHub[];
  origins: TransportOriginSummary[];
}

export interface ScoredTransportOption {
  option: CuratedTransportOption;
  score: number;
  estimated_one_way_group_inr: number;
  estimated_one_way_per_person_inr: number;
  estimated_round_trip_group_inr: number;
  is_estimate: boolean;
  factors: ScoreFactorContribution[];
  why_this: string;
  arrival_hub: ArrivalHub | null;
}

export interface TransportRankResponse {
  city_id: string;
  origin_id: string;
  origin_name: string;
  distance_km: number;
  preferred_mode: PreferredTransportMode;
  profile_used: TripProfileInput;
  weights_used: Record<string, number>;
  arrival_hubs: ArrivalHub[];
  last_curated: string;
  results: ScoredTransportOption[];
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


// --- Milestone 6: Budget & Expense Tracker Types ---

export type BudgetCategory = "stay" | "food" | "transport" | "entry" | "buffer";
export type BudgetStatus = "on_track" | "near_limit" | "over_budget";

export interface ExpenseCreatePayload {
  plan_id: string;
  day_number: number;
  category: BudgetCategory;
  title: string;
  amount_inr: number;
  note?: string;
}

export interface ExpenseItem {
  expense_id: string;
  plan_id: string;
  day_number: number;
  category: BudgetCategory;
  title: string;
  amount_inr: number;
  note: string;
  created_at: string;
}

export interface CategoryBudgetComparison {
  category: BudgetCategory;
  label: string;
  planned_inr: number;
  actual_inr: number;
  variance_inr: number;
  utilization_pct: number;
  status: BudgetStatus;
  is_estimate: boolean;
}

export interface DayBudgetComparison {
  day_number: number;
  title: string;
  planned_inr: number;
  actual_inr: number;
  variance_inr: number;
}

export interface IntercityTransportSelection {
  origin_id: string;
  origin_name: string;
  option_id: string;
  title: string;
  round_trip_group_inr: number;
}

export interface BudgetSummaryResponse {
  plan_id: string;
  city_id: string;
  duration_days: number;
  group_size: number;
  trip_budget_cap_inr: number;
  buffer_pct: number;
  local_planned_inr: number;
  intercity_transport_inr: number;
  buffer_planned_inr: number;
  total_planned_inr: number;
  total_actual_inr: number;
  remaining_inr: number;
  utilization_pct: number;
  overall_status: BudgetStatus;
  cap_headroom_inr: number;
  intercity_selection: IntercityTransportSelection | null;
  categories: CategoryBudgetComparison[];
  days: DayBudgetComparison[];
  expenses: ExpenseItem[];
  alerts: string[];
}


// --- Milestone 7: Re-planning & Safety Panel Types ---

export type ReplanReason = "closed" | "rain" | "late";

export interface ReplanRequestPayload {
  day_number: number;
  reason: ReplanReason;
  closed_place_id?: string | null;
  delay_minutes?: number;
}

export interface ReplanResponse {
  plan: TripPlan;
  reason: ReplanReason;
  day_number: number;
  changes_made: string[];
  dropped_place_names: string[];
  added_place_names: string[];
  new_start_time: string;
}

export interface EmergencyNumber {
  id: string;
  label: string;
  number: string;
  description: string;
  availability: string;
  source: string;
  verified: boolean;
  last_verified_date: string;
  confidence: ConfidenceLevel;
  verification_status?: string;
  is_must_see?: boolean;
  is_evening_experience?: boolean;
  is_chain?: boolean;
  opening_hours_by_day?: Record<string, string>;
  closed_weekdays?: number[];
  entry_fee_indian_inr?: number | null;
  entry_fee_student_inr?: number | null;
  entry_fee_foreign_inr?: number | null;
  safety_note?: string;
}

export interface AreaCaution {
  id: string;
  area: string;
  severity: "low" | "moderate" | "high";
  best_hours_note: string;
  summary: string;
  advice: string;
  source: string;
  verified: boolean;
  last_verified_date: string;
  confidence: ConfidenceLevel;
  verification_status?: string;
  is_must_see?: boolean;
  is_evening_experience?: boolean;
  is_chain?: boolean;
  opening_hours_by_day?: Record<string, string>;
  closed_weekdays?: number[];
  entry_fee_indian_inr?: number | null;
  entry_fee_student_inr?: number | null;
  entry_fee_foreign_inr?: number | null;
  safety_note?: string;
}

export interface ScamWarning {
  id: string;
  title: string;
  risk_level: "low" | "moderate" | "high";
  where_common: string;
  how_it_works: string;
  how_to_avoid: string;
  source: string;
  verified: boolean;
  last_verified_date: string;
  confidence: ConfidenceLevel;
  verification_status?: string;
  is_must_see?: boolean;
  is_evening_experience?: boolean;
  is_chain?: boolean;
  opening_hours_by_day?: Record<string, string>;
  closed_weekdays?: number[];
  entry_fee_indian_inr?: number | null;
  entry_fee_student_inr?: number | null;
  entry_fee_foreign_inr?: number | null;
  safety_note?: string;
}

export interface CitySafetyResponse {
  city_id: string;
  meta: Record<string, string>;
  emergency_numbers: EmergencyNumber[];
  area_cautions: AreaCaution[];
  scam_warnings: ScamWarning[];
}


// --- Milestone 8: Demo Mode Bootstrap ---

export interface DemoBootstrapResponse {
  city_id: string;
  profile: SavedTripProfile;
  plan: TripPlan;
  expenses_seeded: number;
  demo_mode: boolean;
  message: string;
}

export interface AssistantActionSuggestion {
  action_type:
    | "add_stop"
    | "replace_stop"
    | "replan"
    | "edit_pace"
    | "view_map"
    | "open_budget"
    | "save_place"
    | "none";
  label: string;
  day_number: number;
  place_id?: string | null;
  requires_confirmation: boolean;
  edit_payload?: PlanEditRequestPayload | null;
  replan_payload?: ReplanRequestPayload | null;
}

export interface AssistantSuggestedPlace {
  place: Place;
  distance_km: number;
  travel_min: number;
  reason: string;
  already_in_itinerary: boolean;
}

export interface AssistantHistoryTurn {
  role: "user" | "assistant";
  text: string;
}

export interface AssistantQueryRequestPayload {
  plan_id?: string | null;
  city_id: string;
  day_number?: number;
  message: string;
  user_lat?: number | null;
  user_lon?: number | null;
  free_minutes?: number | null;
  history?: AssistantHistoryTurn[];
  excluded_place_ids?: string[];
}

export interface AssistantQueryResponse {
  answer: string;
  intent: string;
  used_llm: boolean;
  context_used: string[];
  missing_context: string[];
  suggested_places: AssistantSuggestedPlace[];
  proposed_actions: AssistantActionSuggestion[];
  follow_up_prompts: string[];
}

export interface SavedPlaceItem {
  id: string;
  city_id: string;
  place_id: string;
  note: string;
  created_at: string;
  place: Place;
}
