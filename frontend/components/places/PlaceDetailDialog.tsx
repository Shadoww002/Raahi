"use client";

import * as React from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  MapPin,
  Phone,
  X,
} from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { formatHoursBadge, formatPriceBadge } from "@/components/places/PlaceCard";
import type { Place, ScoreFactorContribution } from "@/lib/types";

interface PlaceDetailDialogProps {
  place: Place | null;
  whyThis?: string;
  score?: number;
  factors?: ScoreFactorContribution[];
  demoPenaltyApplied?: number;
  onClose: () => void;
}

export function PlaceDetailDialog({
  place,
  whyThis,
  score,
  factors,
  onClose,
}: PlaceDetailDialogProps) {
  const closeBtnRef = React.useRef<HTMLButtonElement>(null);
  const [imgFailed, setImgFailed] = React.useState(false);

  React.useEffect(() => {
    setImgFailed(false);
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

  const hasPhotoUrl = /^https?:\/\//i.test(place.wikimedia_commons) && !imgFailed;
  const osmUrl = place.osm_id
    ? `https://www.openstreetmap.org/${place.osm_type}/${place.osm_id}`
    : null;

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
        <div className="flex items-start justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="indigo" className="capitalize">
                {place.category} · {place.subcategory.replaceAll("_", " ")}
              </Badge>
              {place.verified ? (
                <Badge variant="verified">
                  <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                  Verified
                </Badge>
              ) : place.verification_status === "unknown" ? (
                <Badge variant="default">
                  <AlertTriangle className="h-3 w-3 text-estimate" aria-hidden="true" />
                  Unverified · Unknown
                </Badge>
              ) : (
                <Badge variant="estimate">
                  <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                  Unverified · Est.
                </Badge>
              )}
              {typeof score === "number" && (
                <Badge variant="gold">{score.toFixed(0)}% Match</Badge>
              )}
            </div>
            <h2
              id="place-detail-title"
              className="mt-2 font-display text-2xl font-bold text-ink"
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
            className="rounded-xl p-2 text-inkMuted hover:bg-mutedSurface hover:text-ink"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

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
            <p className="font-semibold text-ink">Why Raahi picked this</p>
            <p className="mt-1 text-inkMuted">{whyThis}</p>
          </div>
        )}

        {factors && factors.length > 0 && (
          <div className="mt-4 rounded-xl border border-borderSubtle bg-canvas p-4">
            <div className="flex items-center justify-between text-xs font-semibold text-ink">
              <span>Why this fits your trip</span>
            </div>
            <div className="mt-3 space-y-2">
              {factors.map((f) => {
                const maxPts = Math.max(1, f.weight * 100);
                const pct = Math.min(100, Math.round((f.contribution / maxPts) * 100));
                return (
                  <div key={f.key} className="text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium text-ink">{f.label}</span>
                      <span className="font-mono text-ink">{pct}%</span>
                    </div>
                    <div className="mt-1 h-1.5 w-full rounded-full bg-mutedSurface overflow-hidden">
                      <div
                        className="h-full rounded-full bg-terracotta"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                    <p className="mt-0.5 text-[11px] text-inkMuted">{f.detail}</p>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        <dl className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-2 text-sm">
          <div className="rounded-xl bg-mutedSurface/60 p-3">
            <dt className="text-xs font-medium text-inkMuted">Neighborhood</dt>
            <dd className="mt-1 font-medium text-ink flex items-center gap-1.5">
              <MapPin className="h-3.5 w-3.5 text-terracotta shrink-0" aria-hidden="true" />
              {place.area}
            </dd>
          </div>

          <div className="rounded-xl bg-mutedSurface/60 p-3">
            <dt className="text-xs font-medium text-inkMuted">Timing / Opening Hours</dt>
            <dd className="mt-1 font-medium text-ink">{formatHoursBadge(place)}</dd>
          </div>

          <div className="rounded-xl bg-mutedSurface/60 p-3">
            <dt className="text-xs font-medium text-inkMuted">Price / Entry Fee</dt>
            <dd className="mt-1 font-medium text-ink">{formatPriceBadge(place)}</dd>
          </div>

          <div className="rounded-xl bg-mutedSurface/60 p-3">
            <dt className="text-xs font-medium text-inkMuted">Visit Info</dt>
            <dd className="mt-1 text-xs text-ink">
              Best: <span className="capitalize">{place.best_time_of_day}</span> ·{" "}
              Setting: <span className="capitalize">{place.indoor_outdoor}</span> ·{" "}
              Access: <span className="capitalize">{place.mobility_access.replaceAll("_", " ")}</span>
            </dd>
          </div>
        </dl>

        {place.opening_hours_by_day && Object.keys(place.opening_hours_by_day).length > 0 && (
          <div className="mt-4 rounded-xl border border-borderSubtle bg-mutedSurface/40 p-3">
            <p className="text-xs font-semibold text-ink">Weekday Timings (OSM)</p>
            <div className="mt-1.5 grid grid-cols-2 sm:grid-cols-4 gap-1.5 text-[11px] text-inkMuted">
              {Object.entries(place.opening_hours_by_day).map(([dayKey, hrs]) => (
                <span key={dayKey} className="rounded-lg bg-surface px-2 py-1 border border-borderSubtle/60">
                  <strong className="text-ink">{dayKey}:</strong> {hrs}
                </span>
              ))}
            </div>
          </div>
        )}

        {place.safety_note && (
          <div className="mt-4 rounded-xl border border-estimate/40 bg-estimate/10 p-3 text-xs text-ink flex items-start gap-2">
            <AlertTriangle className="h-4 w-4 text-estimate shrink-0 mt-0.5" aria-hidden="true" />
            <span>
              <strong className="font-semibold">Safety &amp; Visitor Tip: </strong>
              {place.safety_note}
            </span>
          </div>
        )}

        {(place.phone || place.website || place.address) && (
          <div className="mt-4 space-y-1.5 text-xs text-inkMuted border-t border-borderSubtle pt-3 min-w-0">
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
                <a
                  href={place.website}
                  target="_blank"
                  rel="noreferrer"
                  className="text-terracotta underline break-all"
                >
                  {place.website}
                </a>
              </p>
            )}
          </div>
        )}

        <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
          {osmUrl ? (
            <a
              href={osmUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-terracotta hover:underline"
            >
              View on OpenStreetMap
              <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
            </a>
          ) : (
            <span />
          )}

          <Button type="button" variant="outline" size="sm" onClick={onClose}>
            Close
          </Button>
        </div>
      </div>
    </div>
  );
}
