"use client";

import * as React from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowLeftRight,
  Bookmark,
  ChevronDown,
  ChevronUp,
  Clock,
  ExternalLink,
  MapPin,
  Navigation,
  Phone,
  Plus,
  Users,
  X,
} from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { formatHoursBadge, formatPriceBadge } from "@/components/places/PlaceCard";
import { useActiveTrip } from "@/lib/tripContext";
import type { Place, ScoreFactorContribution } from "@/lib/types";
import { cn, formatInr } from "@/lib/utils";

const WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

interface PlaceDetailDialogProps {
  place: Place | null;
  whyThis?: string;
  score?: number;
  factors?: ScoreFactorContribution[];
  demoPenaltyApplied?: number;
  previousLeg?: { fromName: string; distanceKm: number; travelMin: number } | null;
  nearbyPlaces?: Place[];
  activeDayNumber?: number;
  canAddToItinerary?: boolean;
  replaceTargetName?: string;
  onAddToItinerary?: (place: Place) => Promise<void> | void;
  onReplaceCurrentStop?: (place: Place) => Promise<void> | void;
  onSelectNearbyPlace?: (place: Place) => void;
  onClose: () => void;
}

function getFieldTrustLabel(isEstimate: boolean, hasValue: boolean, fallbackUnverified: boolean): string {
  if (!hasValue) return "Unavailable / Not listed";
  if (isEstimate) return "Estimated range";
  return fallbackUnverified ? "OSM / Catalog record" : "Confirmed";
}

export function PlaceDetailDialog({
  place,
  whyThis,
  score,
  factors,
  previousLeg,
  nearbyPlaces = [],
  activeDayNumber = 1,
  canAddToItinerary = false,
  replaceTargetName,
  onAddToItinerary,
  onReplaceCurrentStop,
  onSelectNearbyPlace,
  onClose,
}: PlaceDetailDialogProps) {
  const closeBtnRef = React.useRef<HTMLButtonElement>(null);
  const [imgFailed, setImgFailed] = React.useState(false);
  const [showSecondary, setShowSecondary] = React.useState(false);
  const [actionBusy, setActionBusy] = React.useState(false);
  const [actionFeedback, setActionFeedback] = React.useState("");
  const tripCtx = useActiveTrip();

  React.useEffect(() => {
    setImgFailed(false);
    setShowSecondary(false);
    setActionFeedback("");
  }, [place?.place_id]);

  React.useEffect(() => {
    if (!place) return;
    closeBtnRef.current?.focus();
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        onClose();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [place, onClose]);

  if (!place) return null;

  const isSaved = tripCtx?.isPlaceSaved(place.place_id) ?? false;
  const hasPhotoUrl = /^https?:\/\//i.test(place.wikimedia_commons) && !imgFailed;
  const osmUrl = place.osm_id
    ? `https://www.openstreetmap.org/${place.osm_type}/${place.osm_id}`
    : null;
  const googleMapsUrl = `https://www.google.com/maps/search/?api=1&query=${place.lat},${place.lon}`;

  const closedLabels = (place.closed_weekdays ?? [])
    .filter((d) => d >= 0 && d <= 6)
    .map((d) => WEEKDAY_NAMES[d]);

  const hasFees =
    place.entry_fee_indian_inr != null ||
    place.entry_fee_student_inr != null ||
    place.entry_fee_foreign_inr != null ||
    place.entry_fee_inr != null;

  const handleToggleSave = async () => {
    if (!tripCtx) return;
    const savedNow = await tripCtx.toggleSavePlace(place);
    setActionFeedback(savedNow ? "Saved to your Trip Workspace!" : "Removed from Saved Places.");
  };

  const handleAdd = async () => {
    if (!onAddToItinerary) return;
    setActionBusy(true);
    setActionFeedback("");
    try {
      await onAddToItinerary(place);
      setActionFeedback(`Added '${place.name}' to Day ${activeDayNumber}!`);
    } catch (err) {
      setActionFeedback(err instanceof Error ? err.message : "Could not add to itinerary.");
    } finally {
      setActionBusy(false);
    }
  };

  const handleReplace = async () => {
    if (!onReplaceCurrentStop) return;
    setActionBusy(true);
    setActionFeedback("");
    try {
      await onReplaceCurrentStop(place);
      setActionFeedback(`Replaced stop with '${place.name}'!`);
    } catch (err) {
      setActionFeedback(err instanceof Error ? err.message : "Could not replace stop.");
    } finally {
      setActionBusy(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/60 p-0 sm:p-4 sm:backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="place-detail-title"
      onClick={onClose}
    >
      <div
        className="w-full max-w-xl min-w-0 rounded-t-2xl sm:rounded-2xl border border-borderSubtle bg-surface p-5 sm:p-6 shadow-2xl max-h-[90vh] overflow-y-auto overscroll-contain"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header: Basic Info */}
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="indigo" className="capitalize">
                {place.city} · {place.category} · {place.subcategory.replaceAll("_", " ")}
              </Badge>
              {place.is_must_see && (
                <Badge variant="terracotta" className="text-[10px]">
                  Must-See
                </Badge>
              )}
              {typeof score === "number" && (
                <Badge variant="gold">{score.toFixed(0)}% Match</Badge>
              )}
            </div>
            <h2
              id="place-detail-title"
              className="mt-2 font-display text-2xl font-bold text-ink break-words"
            >
              {place.name}
            </h2>
            {place.name_local && (
              <p className="text-sm text-inkMuted">{place.name_local}</p>
            )}
          </div>

          <button
            ref={closeBtnRef}
            type="button"
            onClick={onClose}
            aria-label="Close place details"
            className="rounded-xl p-2 text-inkMuted hover:bg-mutedSurface hover:text-ink shrink-0"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        {/* Representative Image */}
        {hasPhotoUrl && (
          <figure className="mt-4 overflow-hidden rounded-xl border border-borderSubtle bg-mutedSurface/40">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={place.wikimedia_commons}
              alt={`${place.name} in ${place.area}`}
              loading="lazy"
              onError={() => setImgFailed(true)}
              className="h-44 sm:h-52 w-full object-cover"
            />
            {place.image_attribution && (
              <figcaption className="px-3 py-1.5 text-[11px] text-inkMuted border-t border-borderSubtle/60">
                {place.image_attribution}
              </figcaption>
            )}
          </figure>
        )}

        <p className="mt-4 text-sm text-inkMuted">{place.short_description}</p>

        {whyThis && (
          <div className="mt-4 rounded-xl border border-terracotta/30 bg-terracotta/5 p-3.5 text-sm">
            <p className="font-semibold text-ink">Why this fits your trip</p>
            <p className="mt-1 text-inkMuted">{whyThis}</p>
          </div>
        )}

        {/* Journey Context Strip when opened from Itinerary */}
        {previousLeg && (
          <div className="mt-3 rounded-xl border border-indigo/25 bg-indigo/5 px-3.5 py-2.5 text-xs flex flex-wrap items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 font-medium text-ink">
              <Navigation className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
              {previousLeg.distanceKm.toFixed(1)} km (~{previousLeg.travelMin} min travel) from{" "}
              <strong>{previousLeg.fromName}</strong>
            </span>
            <a
              href={googleMapsUrl}
              target="_blank"
              rel="noreferrer"
              className="font-semibold text-terracotta hover:underline inline-flex items-center gap-1"
            >
              Directions <ExternalLink className="h-3 w-3" aria-hidden="true" />
            </a>
          </div>
        )}

        {/* Primary Visiting Information Grid */}
        <dl className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 text-sm">
          <div className="rounded-xl bg-mutedSurface/60 p-3">
            <dt className="text-xs font-medium text-inkMuted flex items-center gap-1">
              <Clock className="h-3 w-3 text-terracotta" aria-hidden="true" />
              Opening &amp; Closing Hours
            </dt>
            <dd className="mt-1 font-medium text-ink">{formatHoursBadge(place)}</dd>
            <dd className="mt-0.5 text-[11px] text-inkMuted">
              {closedLabels.length > 0
                ? `Closed: ${closedLabels.join(", ")}`
                : place.opening_hours_osm
                  ? "No weekly closure listed in OSM"
                  : "Weekly closure not listed — confirm locally"}
            </dd>
          </div>

          <div className="rounded-xl bg-mutedSurface/60 p-3">
            <dt className="text-xs font-medium text-inkMuted">Entry Fees &amp; Price</dt>
            <dd className="mt-1 font-medium text-ink">{formatPriceBadge(place)}</dd>
            {place.category === "attraction" && (
              <dd className="mt-0.5 text-[11px] text-inkMuted">
                {place.entry_fee_indian_inr != null ||
                  place.entry_fee_student_inr != null ||
                  place.entry_fee_foreign_inr != null ? (
                  <>
                    {place.entry_fee_indian_inr != null && `Indian: ${formatInr(place.entry_fee_indian_inr)} `}
                    {place.entry_fee_student_inr != null && `· Student: ${formatInr(place.entry_fee_student_inr)} `}
                    {place.entry_fee_foreign_inr != null && `· Foreign: ${formatInr(place.entry_fee_foreign_inr)}`}
                    {place.price_is_estimate ? " (Estimated)" : ""}
                  </>
                ) : place.entry_fee_inr != null ? (
                  place.price_is_estimate ? "Estimated ticket range" : "Confirmed entry rate"
                ) : (
                  "Visitor fee tiers not listed"
                )}
              </dd>
            )}
          </div>

          <div className="rounded-xl bg-mutedSurface/60 p-3">
            <dt className="text-xs font-medium text-inkMuted">Suggested Duration &amp; Time</dt>
            <dd className="mt-1 text-xs font-medium text-ink">
              {place.estimated_duration_min > 0
                ? `Plan ~${place.estimated_duration_min} min`
                : "Base / flexible stay anchor"}{" "}
              · Best time: <span className="capitalize">{place.best_time_of_day}</span>
            </dd>
          </div>

          <div className="rounded-xl bg-mutedSurface/60 p-3">
            <dt className="text-xs font-medium text-inkMuted flex items-center gap-1">
              <Users className="h-3 w-3 text-indigo" aria-hidden="true" />
              Access &amp; Traveler Fit
            </dt>
            <dd className="mt-1 text-xs text-ink">
              Access:{" "}
              <span className="capitalize font-medium">
                {place.mobility_access === "unknown"
                  ? "Not listed"
                  : place.mobility_access.replaceAll("_", " ")}
              </span>{" "}
              · Setting: <span className="capitalize">{place.indoor_outdoor}</span>
            </dd>
            {place.suitable_groups.length > 0 && (
              <dd className="mt-0.5 text-[11px] text-inkMuted capitalize">
                Great for: {place.suitable_groups.join(", ")}
              </dd>
            )}
          </div>
        </dl>

        {/* Practical Visitor Tips / Guidelines */}
        {place.safety_note && (
          <div className="mt-4 rounded-xl border border-estimate/40 bg-estimate/10 p-3 text-xs text-ink flex items-start gap-2">
            <AlertTriangle className="h-4 w-4 text-estimate shrink-0 mt-0.5" aria-hidden="true" />
            <span>
              <strong className="font-semibold">Practical Visitor Note: </strong>
              {place.safety_note}
            </span>
          </div>
        )}

        {/* Collapsible Secondary Information (keeps mobile crisp & clutter-free) */}
        <div className="mt-4 border-t border-borderSubtle pt-3">
          <button
            type="button"
            aria-expanded={showSecondary}
            onClick={() => setShowSecondary((prev) => !prev)}
            className="flex w-full items-center justify-between text-xs font-semibold text-inkMuted hover:text-ink py-1"
          >
            <span>More Details, Weekday Schedule &amp; Data Provenance</span>
            {showSecondary ? (
              <ChevronUp className="h-4 w-4" aria-hidden="true" />
            ) : (
              <ChevronDown className="h-4 w-4" aria-hidden="true" />
            )}
          </button>

          {showSecondary && (
            <div className="mt-3 space-y-3 text-xs">
              {/* Factor Scores if opened from Recommender */}
              {factors && factors.length > 0 && (
                <div className="rounded-xl border border-borderSubtle bg-canvas p-3 space-y-2">
                  <div className="font-semibold text-ink">Match Breakdown</div>
                  {factors.map((f) => {
                    const maxPts = Math.max(1, f.weight * 100);
                    const pct = Math.min(100, Math.round((f.contribution / maxPts) * 100));
                    return (
                      <div key={f.key}>
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-medium text-ink">{f.label}</span>
                          <span className="font-mono text-ink">{pct}%</span>
                        </div>
                        <div className="mt-1 h-1.5 w-full rounded-full bg-mutedSurface overflow-hidden">
                          <div className="h-full rounded-full bg-terracotta" style={{ width: `${pct}%` }} />
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}

              {/* Weekday schedule */}
              {place.opening_hours_by_day && Object.keys(place.opening_hours_by_day).length > 0 && (
                <div className="rounded-xl border border-borderSubtle bg-mutedSurface/40 p-3">
                  <p className="font-semibold text-ink">Weekday Schedule</p>
                  <div className="mt-1.5 grid grid-cols-2 sm:grid-cols-4 gap-1.5 text-[11px] text-inkMuted">
                    {Object.entries(place.opening_hours_by_day).map(([dayKey, hrs]) => (
                      <span key={dayKey} className="rounded-lg bg-surface px-2 py-1 border border-borderSubtle/60">
                        <strong className="text-ink">{dayKey}:</strong> {hrs}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {/* Field-Level Accuracy Transparency (§3) */}
              <div className="rounded-xl border border-borderSubtle bg-canvas p-3 space-y-1 text-[11px] text-inkMuted">
                <p className="font-semibold text-ink text-xs">Source &amp; Field Accuracy</p>
                <p>
                  Hours:{" "}
                  <strong className="text-ink">
                    {getFieldTrustLabel(place.hours_is_estimate, Boolean(place.typical_open_time), !place.verified)}
                  </strong>{" "}
                  · Fees / Pricing:{" "}
                  <strong className="text-ink">
                    {getFieldTrustLabel(place.price_is_estimate, hasFees || place.price_min_inr != null, !place.verified)}
                  </strong>
                </p>
                <p>
                  Source: <span className="font-mono text-ink">{place.source}</span>
                  {place.last_verified_date && (
                    <>
                      {" "}
                      · Last verified: <span className="font-mono text-ink">{place.last_verified_date}</span>
                    </>
                  )}
                </p>
                <p>
                  Photography rules:{" "}
                  {place.osm_tags_summary.includes("camera")
                    ? "Camera terms listed in OSM tags — check ticket counter"
                    : place.subcategory === "temple_spiritual"
                      ? "Sanctum photography is often restricted inside Rajasthan temples"
                      : place.category === "attraction"
                        ? "Confirm camera or tripod fee at the gate counter on arrival"
                        : "Casual phone photos generally welcome; ask before portraits"}
                </p>
              </div>

              {/* Contacts & Address */}
              {(place.address || place.phone || place.website) && (
                <div className="space-y-1 text-inkMuted">
                  {place.address && <p className="break-words">Address: {place.address}</p>}
                  {place.phone && (
                    <p className="flex items-center gap-1.5 break-all">
                      <Phone className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                      {place.phone}
                    </p>
                  )}
                  {place.website && (
                    <p className="break-all">
                      Website:{" "}
                      <a href={place.website} target="_blank" rel="noreferrer" className="text-terracotta underline">
                        {place.website}
                      </a>
                    </p>
                  )}
                </div>
              )}

              {/* Nearby Attractions */}
              {nearbyPlaces.length > 0 && (
                <div>
                  <p className="font-semibold text-ink mb-1.5">Nearby Picks in {place.city}</p>
                  <div className="flex flex-wrap gap-1.5">
                    {nearbyPlaces.slice(0, 3).map((np) => (
                      <button
                        key={np.place_id}
                        type="button"
                        onClick={() => onSelectNearbyPlace?.(np)}
                        className="rounded-lg border border-borderSubtle bg-surface px-2.5 py-1 text-[11px] font-medium text-ink hover:border-terracotta/60 transition-colors"
                      >
                        {np.name} ({np.area})
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        {actionFeedback && (
          <div role="status" className="mt-3 rounded-xl border border-verified/35 bg-verified/10 px-3 py-2 text-xs text-ink">
            {actionFeedback}
          </div>
        )}

        {/* Action Footer */}
        <div className="mt-5 flex flex-wrap items-center justify-between gap-2 border-t border-borderSubtle pt-3">
          <div className="flex flex-wrap items-center gap-2">
            {tripCtx && (
              <Button
                type="button"
                variant={isSaved ? "secondary" : "outline"}
                size="sm"
                onClick={() => void handleToggleSave()}
              >
                <Bookmark className={cn("h-3.5 w-3.5", isSaved && "fill-current")} aria-hidden="true" />
                {isSaved ? "Saved" : "Save Place"}
              </Button>
            )}
            {canAddToItinerary && onAddToItinerary && place.category === "attraction" && (
              <Button type="button" size="sm" isLoading={actionBusy} onClick={() => void handleAdd()}>
                <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                Add to Day {activeDayNumber}
              </Button>
            )}
            {replaceTargetName && onReplaceCurrentStop && place.category === "attraction" && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                isLoading={actionBusy}
                onClick={() => void handleReplace()}
              >
                <ArrowLeftRight className="h-3.5 w-3.5" aria-hidden="true" />
                Replace {replaceTargetName}
              </Button>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2 ml-auto">
            <a
              href={googleMapsUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 rounded-xl border border-borderSubtle px-2.5 py-1.5 text-xs font-semibold text-ink hover:border-terracotta/50"
            >
              <Navigation className="h-3.5 w-3.5 text-indigo" aria-hidden="true" />
              Directions
            </a>
            <Link
              href="/map"
              className="inline-flex items-center gap-1 rounded-xl border border-borderSubtle px-2.5 py-1.5 text-xs font-semibold text-ink hover:border-terracotta/50"
            >
              <MapPin className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
              Show on Map
            </Link>
            {osmUrl && (
              <a
                href={osmUrl}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 text-xs font-semibold text-terracotta hover:underline px-1.5"
              >
                View on OpenStreetMap
                <ExternalLink className="h-3 w-3" aria-hidden="true" />
              </a>
            )}
            <Button type="button" variant="outline" size="sm" onClick={onClose}>
              Close
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
