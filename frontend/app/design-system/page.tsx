"use client";

import * as React from "react";

import { PlaceCard } from "@/components/places/PlaceCard";
import { PlaceDetailDialog } from "@/components/places/PlaceDetailDialog";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import type { Place } from "@/lib/types";

const SWATCHES = [
  { name: "Morning Sandstone (Canvas)", hex: "#FAF5EC", cls: "bg-canvas border" },
  { name: "Warm Cream (Surface)", hex: "#FFFDF9", cls: "bg-surface border" },
  { name: "Terracotta (Primary CTA)", hex: "#C4512D", cls: "bg-terracotta text-white" },
  { name: "Deep Indigo (Anchor)", hex: "#1B2440", cls: "bg-indigoDeep text-white" },
  { name: "Marigold Gold (Accent)", hex: "#C88D23", cls: "bg-marigold text-white" },
];

const DEMO_CARDS: Place[] = [
  {
    place_id: "demo-amber-fort",
    city: "jaipur",
    name: "Amber Fort",
    name_local: "आमेर दुर्ग",
    category: "attraction",
    subcategory: "fort_palace",
    lat: 26.9861,
    lon: 75.8504,
    area: "Amer & Jal Mahal",
    address: "Devisinghpura, Amer",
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
    short_description: "Fort Palace in Amer & Jal Mahal (historic=castle).",
    estimated_fields: ["entry_fee", "duration", "crowd_level"],
    popularity_rank_score: 80,
    source: "osm:overpass",
    verified: false,
    last_verified_date: "",
    confidence: "high",
  },
  {
    place_id: "demo-zostel",
    city: "jaipur",
    name: "Zostel Jaipur",
    name_local: "",
    category: "stay",
    subcategory: "hostel",
    lat: 26.9293,
    lon: 75.8284,
    area: "Walled City / Pink City",
    address: "",
    vibes: ["heritage"],
    suitable_groups: ["solo", "group"],
    stay_tier: "hostel",
    diet_tags: [],
    budget_tier: "budget",
    price_min_inr: 450,
    price_max_inr: 1200,
    entry_fee_inr: null,
    price_is_estimate: true,
    opening_hours_osm: "24/7",
    typical_open_time: "00:00",
    typical_close_time: "23:59",
    hours_is_estimate: false,
    best_time_of_day: "any",
    estimated_duration_min: 0,
    mobility_access: "unknown",
    crowd_level: "medium",
    indoor_outdoor: "indoor",
    phone: "",
    website: "",
    wikidata_id: "",
    wikimedia_commons: "",
    image_attribution: "",
    osm_type: "node",
    osm_id: 4297704489,
    osm_tags_summary: '{"tourism":"hostel"}',
    short_description: "Hostel in Walled City / Pink City (tourism=hostel).",
    estimated_fields: ["price_range", "crowd_level"],
    popularity_rank_score: 45,
    source: "osm:overpass",
    verified: false,
    last_verified_date: "",
    confidence: "high",
  },
  {
    place_id: "demo-gajak",
    city: "jaipur",
    name: "Shree Jagannath Gajak Bhandar",
    name_local: "",
    category: "food",
    subcategory: "sweets_snacks",
    lat: 26.9198,
    lon: 75.8266,
    area: "Walled City / Pink City",
    address: "",
    vibes: ["food"],
    suitable_groups: ["solo", "couple", "family", "group"],
    stay_tier: "",
    diet_tags: ["veg", "sweets"],
    budget_tier: "budget",
    price_min_inr: 100,
    price_max_inr: 350,
    entry_fee_inr: null,
    price_is_estimate: true,
    opening_hours_osm: "Mo-Su 09:00-21:00",
    typical_open_time: "09:00",
    typical_close_time: "21:00",
    hours_is_estimate: false,
    best_time_of_day: "any",
    estimated_duration_min: 25,
    mobility_access: "unknown",
    crowd_level: "medium",
    indoor_outdoor: "indoor",
    phone: "",
    website: "",
    wikidata_id: "",
    wikimedia_commons: "",
    image_attribution: "",
    osm_type: "node",
    osm_id: 4716648089,
    osm_tags_summary: '{"shop":"confectionery"}',
    short_description: "Sweets & Snacks in Walled City / Pink City.",
    estimated_fields: ["price_range", "duration", "crowd_level"],
    popularity_rank_score: 40,
    source: "osm:overpass",
    verified: true,
    last_verified_date: "2026-11-26",
    confidence: "medium",
  },
];

export default function DesignSystemPage() {
  const [selected, setSelected] = React.useState<Place | null>(null);

  return (
    <div className="space-y-8">
      <div>
        <Badge variant="gold">Raahi Design System · v1</Badge>
        <h1 className="mt-2 font-display text-3xl sm:text-4xl font-bold text-ink">
          Jaipur Visual Language &amp; Component Pattern
        </h1>
        <p className="mt-2 text-sm sm:text-base text-inkMuted max-w-2xl">
          Defined in Milestone 1 and reused across every stay, food, attraction, and itinerary view.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Color Palette</CardTitle>
          <CardDescription>Sandstone canvas, terracotta CTAs, deep indigo ink, marigold accents.</CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-3 sm:grid-cols-5">
          {SWATCHES.map((s) => (
            <div key={s.name} className="rounded-xl border border-borderSubtle overflow-hidden">
              <div className={`h-16 p-3 text-xs font-mono ${s.cls}`}>{s.hex}</div>
              <div className="p-2.5 text-xs font-medium text-ink bg-surface">{s.name}</div>
            </div>
          ))}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Buttons &amp; Provenance Badges</CardTitle>
          <CardDescription>High-contrast states with explicit verified vs estimate signaling.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-wrap gap-3">
            <Button variant="primary">Primary CTA</Button>
            <Button variant="secondary">Indigo Anchor</Button>
            <Button variant="outline">Outline</Button>
            <Button variant="ghost">Ghost</Button>
          </div>
          <div className="flex flex-wrap gap-2">
            <Badge variant="verified">Verified</Badge>
            <Badge variant="estimate">Unverified · OSM</Badge>
            <Badge variant="terracotta">Padharo!</Badge>
            <Badge variant="indigo">Heritage</Badge>
            <Badge variant="gold">Top Match</Badge>
          </div>
        </CardContent>
      </Card>

      <section className="space-y-4">
        <div>
          <h2 className="font-display text-2xl font-bold text-ink">
            Unified Place Card &amp; Detail Pattern
          </h2>
          <p className="text-sm text-inkMuted">
            One component renders Attraction, Stay, and Food items identically. Click &ldquo;Details →&rdquo; to inspect provenance.
          </p>
        </div>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          {DEMO_CARDS.map((card) => (
            <PlaceCard
              key={card.place_id}
              place={card}
              whyThis="Matches your heritage & local snacks preferences."
              onSelect={setSelected}
            />
          ))}
        </div>
      </section>

      <PlaceDetailDialog place={selected} onClose={() => setSelected(null)} />
    </div>
  );
}
