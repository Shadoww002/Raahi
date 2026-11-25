"use client";

import * as React from "react";
import {
  AlertTriangle,
  BedDouble,
  CheckCircle2,
  Clock,
  Info,
  Landmark,
  MapPin,
  Utensils,
} from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import type { Place, PlaceCategory } from "@/lib/types";
import { cn, formatInr } from "@/lib/utils";

const CATEGORY_META: Record<
  PlaceCategory,
  { label: string; icon: React.ComponentType<{ className?: string }> }
> = {
  attraction: { label: "Attraction", icon: Landmark },
  stay: { label: "Stay", icon: BedDouble },
  food: { label: "Food", icon: Utensils },
  tip: { label: "Local Tip", icon: Info },
};

interface PlaceCardProps {
  place: Place;
  whyThis?: string;
  onSelect?: (place: Place) => void;
  className?: string;
}

export function formatPriceBadge(place: Place): string {
  if (place.category === "attraction") {
    if (place.entry_fee_inr === 0) return "Free (OSM)";
    if (place.entry_fee_inr !== null) return formatInr(place.entry_fee_inr);
    return "Entry fee: Verify";
  }
  if (place.price_min_inr !== null && place.price_max_inr !== null) {
    const prefix = place.price_is_estimate ? "EST " : "";
    return `${prefix}${formatInr(place.price_min_inr)}–${formatInr(place.price_max_inr)}`;
  }
  return "Price: Verify";
}

export function formatHoursBadge(place: Place): string {
  if (place.opening_hours_osm && !place.hours_is_estimate) {
    return `${place.typical_open_time}–${place.typical_close_time} (OSM)`;
  }
  if (place.typical_open_time && place.typical_close_time) {
    return `EST ${place.typical_open_time}–${place.typical_close_time}`;
  }
  return "Hours: Verify";
}

export function PlaceCard({ place, whyThis, onSelect, className }: PlaceCardProps) {
  const cat = CATEGORY_META[place.category];
  const Icon = cat.icon;

  return (
    <article
      className={cn(
        "group flex flex-col justify-between rounded-2xl border border-borderSubtle bg-surface p-5 shadow-card transition-all duration-200 hover:-translate-y-0.5 hover:border-terracotta/40",
        className
      )}
    >
      <div>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Badge variant="indigo">
            <Icon className="h-3 w-3" aria-hidden="true" />
            {cat.label}
          </Badge>

          {place.verified ? (
            <Badge variant="verified">
              <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
              Verified
            </Badge>
          ) : (
            <Badge variant="estimate" title="Seeded from OpenStreetMap; hours/fee need verification">
              <AlertTriangle className="h-3 w-3" aria-hidden="true" />
              Unverified · OSM
            </Badge>
          )}
        </div>

        <h3 className="mt-3 font-display text-lg font-semibold leading-snug text-ink">
          {place.name}
        </h3>

        <p className="mt-1 flex items-center gap-1.5 text-xs font-medium text-inkMuted">
          <MapPin className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
          <span>{place.area}</span>
          <span aria-hidden="true">·</span>
          <span className="capitalize">{place.subcategory.replaceAll("_", " ")}</span>
        </p>

        <p className="mt-2.5 text-sm text-inkMuted line-clamp-2">
          {whyThis ? (
            <>
              <strong className="font-medium text-ink">Why this: </strong>
              {whyThis}
            </>
          ) : (
            place.short_description
          )}
        </p>
      </div>

      <div className="mt-4 pt-3 border-t border-borderSubtle/70">
        <div className="flex flex-wrap items-center gap-2 text-xs text-inkMuted">
          <span className="inline-flex items-center gap-1 rounded-lg bg-mutedSurface px-2 py-1">
            <Clock className="h-3 w-3 text-terracotta" aria-hidden="true" />
            {formatHoursBadge(place)}
          </span>
          <span className="inline-flex items-center rounded-lg bg-mutedSurface px-2 py-1 font-medium text-ink">
            {formatPriceBadge(place)}
          </span>
        </div>

        <div className="mt-3 flex items-center justify-between gap-2">
          <div className="flex flex-wrap gap-1.5">
            {place.vibes.slice(0, 3).map((vibe) => (
              <Badge key={vibe} variant="default" className="capitalize text-[11px]">
                {vibe.replaceAll("_", " ")}
              </Badge>
            ))}
          </div>

          {onSelect && (
            <button
              type="button"
              onClick={() => onSelect(place)}
              className="text-xs font-semibold text-terracotta hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-terracotta rounded px-1.5 py-0.5"
            >
              Details →
            </button>
          )}
        </div>
      </div>
    </article>
  );
}
