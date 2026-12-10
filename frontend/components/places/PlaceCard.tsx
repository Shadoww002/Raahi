"use client";

import * as React from "react";
import {
  BedDouble,
  Bookmark,
  Clock,
  Info,
  Landmark,
  MapPin,
  Navigation,
  Sparkles,
  Utensils,
} from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import { useActiveTrip } from "@/lib/tripContext";
import type { Place, PlaceCategory, ScoreFactorContribution } from "@/lib/types";
import { cn, formatInr } from "@/lib/utils";

const CATEGORY_META: Record<
  PlaceCategory,
  {
    label: string;
    icon: React.ComponentType<{ className?: string }>;
    headerGradient: string;
    iconTint: string;
  }
> = {
  attraction: {
    label: "Attraction",
    icon: Landmark,
    headerGradient:
      "from-terracotta/20 via-marigold/15 to-mutedSurface dark:from-terracotta/30 dark:via-indigo/25 dark:to-mutedSurface",
    iconTint: "text-terracotta",
  },
  stay: {
    label: "Stay",
    icon: BedDouble,
    headerGradient:
      "from-indigoDeep/15 via-terracotta/10 to-mutedSurface dark:from-indigo/30 dark:via-terracotta/20 dark:to-mutedSurface",
    iconTint: "text-indigo",
  },
  food: {
    label: "Food",
    icon: Utensils,
    headerGradient:
      "from-marigold/25 via-terracotta/10 to-mutedSurface dark:from-marigold/25 dark:via-terracotta/20 dark:to-mutedSurface",
    iconTint: "text-marigold",
  },
  tip: {
    label: "Local Tip",
    icon: Info,
    headerGradient:
      "from-verified/15 via-marigold/10 to-mutedSurface dark:from-verified/25 dark:via-indigo/20 dark:to-mutedSurface",
    iconTint: "text-verified",
  },
};

interface PlaceCardProps {
  place: Place;
  whyThis?: string;
  score?: number;
  factors?: ScoreFactorContribution[];
  distanceKm?: number;
  anchorLabel?: string;
  demoMode?: boolean;
  onSelect?: (place: Place) => void;
  className?: string;
}

export function formatPriceBadge(place: Place): string {
  if (place.category === "tip") {
    return place.budget_tier === "free" ? "Advisory" : "Tip";
  }
  if (place.category === "attraction") {
    if (place.entry_fee_inr === 0) return "Free entry";
    if (place.entry_fee_inr !== null) return formatInr(place.entry_fee_inr);
    return "Entry fee: Check gate";
  }
  if (place.price_min_inr !== null && place.price_max_inr !== null) {
    const prefix = place.price_is_estimate ? "Est. " : "";
    return `${prefix}${formatInr(place.price_min_inr)}–${formatInr(place.price_max_inr)}`;
  }
  return "Price: Varies";
}

export function formatHoursBadge(place: Place): string {
  if (place.category === "tip") {
    return `Best: ${place.best_time_of_day}`;
  }
  if (place.opening_hours_osm && !place.hours_is_estimate) {
    return `${place.typical_open_time}–${place.typical_close_time}`;
  }
  if (place.typical_open_time && place.typical_close_time) {
    return `Est. ${place.typical_open_time}–${place.typical_close_time}`;
  }
  return "Hours: Verify locally";
}

export function PlaceCard({
  place,
  whyThis,
  score,
  factors,
  distanceKm,
  anchorLabel,
  demoMode,
  onSelect,
  className,
}: PlaceCardProps) {
  const cat = CATEGORY_META[place.category];
  const Icon = cat.icon;
  const [imgFailed, setImgFailed] = React.useState(false);
  const tripCtx = useActiveTrip();
  const isSaved = tripCtx?.isPlaceSaved(place.place_id) ?? false;

  const hasPhotoUrl =
    /^https?:\/\//i.test(place.wikimedia_commons) && !imgFailed;

  const topFactors = React.useMemo(() => {
    if (!factors || factors.length === 0) return [];
    return [...factors]
      .filter((f) => f.weight > 0)
      .sort((a, b) => b.contribution - a.contribution)
      .slice(0, 2);
  }, [factors]);

  return (
    <article
      className={cn(
        "group min-w-0 flex flex-col justify-between overflow-hidden rounded-2xl border border-borderSubtle bg-surface shadow-card transition-transform duration-200 hover:-translate-y-0.5 hover:border-terracotta/40",
        className
      )}
    >
      <div className="min-w-0">
        {/* Visual Header: License-safe Wikimedia Commons photo or architectural Jaipur placeholder */}
        <div
          className={cn(
            "relative h-32 w-full overflow-hidden border-b border-borderSubtle/60 bg-gradient-to-br",
            cat.headerGradient
          )}
        >
          {hasPhotoUrl ? (
            <>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={place.wikimedia_commons}
                alt={`${place.name} in ${place.area}`}
                loading="lazy"
                onError={() => setImgFailed(true)}
                className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
              />
              <span className="sr-only">{place.image_attribution}</span>
            </>
          ) : (
            <div className="flex h-full w-full items-center justify-between px-5">
              <div className="flex items-center gap-3">
                <span className="flex h-11 w-11 items-center justify-center rounded-2xl border border-borderSubtle/70 bg-surface/85 shadow-sm backdrop-blur">
                  <Icon className={cn("h-5 w-5", cat.iconTint)} aria-hidden="true" />
                </span>
                <div>
                  <span className="block text-[10px] font-semibold uppercase tracking-wider text-inkMuted">
                    {place.area}
                  </span>
                  <span className="block text-xs font-medium capitalize text-ink">
                    {place.subcategory.replaceAll("_", " ")}
                  </span>
                </div>
              </div>
              <svg
                aria-hidden="true"
                viewBox="0 0 64 48"
                className="h-14 w-16 text-terracotta/20 dark:text-gold/20 shrink-0"
                fill="currentColor"
              >
                <path d="M8 44V24c0-9 10-15 24-20 14 5 24 11 24 20v20h-8V25c0-6-7-10-16-13-9 3-16 7-16 13v19H8zm16 0V30c0-4 3.5-7 8-9 4.5 2 8 5 8 9v14H24z" />
              </svg>
            </div>
          )}
        </div>

        <div className="p-5 pb-0">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-1.5">
              <Badge variant="indigo">
                <Icon className="h-3 w-3" aria-hidden="true" />
                {cat.label}
              </Badge>

              {typeof score === "number" && (
                <Badge variant="gold">
                  <Sparkles className="h-3 w-3" aria-hidden="true" />
                  {score.toFixed(0)}% Match
                </Badge>
              )}
            </div>

            <div className="flex items-center gap-1.5">
              {place.is_must_see && (
                <Badge variant="terracotta" className="text-[10px]">
                  Must-See
                </Badge>
              )}
              {tripCtx && (
                <button
                  type="button"
                  aria-label={isSaved ? `Remove ${place.name} from saved places` : `Save ${place.name}`}
                  aria-pressed={isSaved}
                  onClick={(e) => {
                    e.stopPropagation();
                    void tripCtx.toggleSavePlace(place);
                  }}
                  className={cn(
                    "rounded-lg border p-1 transition-colors",
                    isSaved
                      ? "border-terracotta bg-terracotta/15 text-terracotta"
                      : "border-borderSubtle bg-canvas text-inkMuted hover:text-ink"
                  )}
                  title={isSaved ? "Saved in Trip Workspace" : "Save to Trip Workspace"}
                >
                  <Bookmark
                    className={cn("h-3.5 w-3.5", isSaved && "fill-current")}
                    aria-hidden="true"
                  />
                </button>
              )}
            </div>
          </div>

          <h3 className="mt-3 font-display text-lg font-semibold leading-snug text-ink break-words">
            {place.name}
          </h3>

          <p className="mt-1 flex flex-wrap items-center gap-x-1.5 gap-y-0.5 text-xs font-medium text-inkMuted">
            <MapPin className="h-3.5 w-3.5 text-terracotta shrink-0" aria-hidden="true" />
            <span>{place.area}</span>
            <span aria-hidden="true">·</span>
            <span className="capitalize">{place.subcategory.replaceAll("_", " ")}</span>
            {typeof distanceKm === "number" && (
              <>
                <span aria-hidden="true">·</span>
                <span className="inline-flex items-center gap-0.5 text-ink">
                  <Navigation className="h-3 w-3 text-terracotta" aria-hidden="true" />
                  {distanceKm.toFixed(1)} km{anchorLabel ? ` to ${anchorLabel}` : ""}
                </span>
              </>
            )}
          </p>

          <p className="mt-2.5 text-sm text-inkMuted line-clamp-3">
            {whyThis ? (
              <>
                <strong className="font-semibold text-ink">Why this: </strong>
                {whyThis}
              </>
            ) : (
              place.short_description
            )}
          </p>

          {topFactors.length > 0 && (
            <div className="mt-3 space-y-1.5 rounded-xl bg-mutedSurface/45 p-2.5">
              {topFactors.map((f) => {
                const maxPts = Math.max(1, f.weight * 100);
                const pct = Math.min(100, Math.round((f.contribution / maxPts) * 100));
                return (
                  <div key={f.key} className="space-y-0.5 text-[11px]">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium text-ink truncate">{f.label}</span>
                      <span className="font-mono text-terracotta shrink-0">
                        {pct}%
                      </span>
                    </div>
                    <div className="h-1 w-full overflow-hidden rounded-full bg-borderSubtle/80">
                      <div
                        className="h-full rounded-full bg-terracotta"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      <div className="mx-5 mb-5 mt-4 pt-3 border-t border-borderSubtle/70">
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
