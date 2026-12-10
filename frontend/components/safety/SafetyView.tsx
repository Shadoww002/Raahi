"use client";

import * as React from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowLeft,
  CalendarDays,
  Check,
  Compass,
  Copy,
  MapPin,
  Phone,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";

import { TripWorkspaceBar } from "@/components/trip/TripWorkspaceBar";
import { Badge } from "@/components/ui/Badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Card";
import { FadeInUp } from "@/components/ui/MotionPrimitives";
import { SkeletonGrid } from "@/components/ui/SkeletonCard";
import {
  fetchCitySafety,
  fetchLatestPlanForProfile,
  getProfile,
} from "@/lib/api";
import { getCityLabel, useActiveCityId, useCityCatalog } from "@/lib/city";
import type { CitySafetyResponse, TripPlan } from "@/lib/types";
import { cn } from "@/lib/utils";

const STORAGE_KEY = "raahi_active_profile_id";

function severityBadge(level: "low" | "moderate" | "high"): {
  label: string;
  variant: "default" | "estimate" | "danger";
} {
  if (level === "high") return { label: "High Caution", variant: "danger" };
  if (level === "moderate") return { label: "Moderate", variant: "estimate" };
  return { label: "General Tip", variant: "default" };
}

export function SafetyView() {
  const cities = useCityCatalog();
  const [activeCityId] = useActiveCityId();
  const cityLabel = getCityLabel(activeCityId, cities);

  const [safety, setSafety] = React.useState<CitySafetyResponse | null>(null);
  const [activeAreas, setActiveAreas] = React.useState<string[]>([]);
  const [onlyMyZones, setOnlyMyZones] = React.useState(false);
  const [copiedId, setCopiedId] = React.useState<string | null>(null);
  const [isLoading, setIsLoading] = React.useState(true);
  const [errorMsg, setErrorMsg] = React.useState<string | null>(null);

  const handleCopyNumber = async (id: string, number: string) => {
    try {
      await navigator.clipboard.writeText(number);
      setCopiedId(id);
      setTimeout(() => setCopiedId((prev) => (prev === id ? null : prev)), 2000);
    } catch {
      // Clipboard unavailable in unsupported contexts
    }
  };

  React.useEffect(() => {
    let active = true;
    const loadAll = async () => {
      setIsLoading(true);
      setErrorMsg(null);
      setActiveAreas([]);
      try {
        const savedProfileId =
          typeof window !== "undefined" ? window.localStorage.getItem(STORAGE_KEY) : null;
        let targetCity = activeCityId;

        if (savedProfileId) {
          try {
            const prof = await getProfile(savedProfileId);
            if (!active) return;
            targetCity = activeCityId || prof.city_id;
            const plan: TripPlan = await fetchLatestPlanForProfile(savedProfileId);
            if (plan.city_id === targetCity) {
              const areas = Array.from(
                new Set(
                  plan.days.flatMap((d) => [
                    d.zone_focus,
                    ...d.stops.map((s) => s.place.area),
                  ])
                )
              ).filter(Boolean);
              if (active) setActiveAreas(areas);
            }
          } catch {
            // Active plan is optional context for safety highlighting
          }
        }

        const res = await fetchCitySafety(targetCity);
        if (!active) return;
        setSafety(res);
      } catch (err) {
        if (active) {
          setErrorMsg(
            err instanceof Error ? err.message : "Could not load curated safety panel."
          );
        }
      } finally {
        if (active) setIsLoading(false);
      }
    };
    void loadAll();
    return () => {
      active = false;
    };
  }, [activeCityId]);

  const visibleCautions = React.useMemo(() => {
    if (!safety) return [];
    if (!onlyMyZones || activeAreas.length === 0) return safety.area_cautions;
    const filtered = safety.area_cautions.filter((c) => activeAreas.includes(c.area));
    return filtered.length > 0 ? filtered : safety.area_cautions;
  }, [safety, onlyMyZones, activeAreas]);

  return (
    <div className="space-y-6">
      <TripWorkspaceBar />
      {/* Header */}
      <FadeInUp>
        <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <Badge variant="terracotta">
              <ShieldAlert className="h-3 w-3" aria-hidden="true" />
              Safety &amp; Street Smarts
            </Badge>
            <h1 className="mt-2 font-display text-3xl sm:text-4xl font-bold text-ink">
              {cityLabel} Safety Panel
            </h1>
            <p className="mt-1 text-sm sm:text-base text-inkMuted">
              Emergency helplines, neighborhood cautions, and common tourist scam warnings for a stress-free trip.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Link
              href="/plan"
              className="inline-flex items-center gap-1.5 rounded-xl bg-terracotta px-4 py-2 text-xs font-semibold text-white hover:bg-terracotta-hover transition-colors shadow-sm"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              <CalendarDays className="h-3.5 w-3.5" aria-hidden="true" />
              Back to Itinerary
            </Link>
            <Link
              href="/explore"
              className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-surface px-4 py-2 text-xs font-semibold text-ink hover:bg-mutedSurface transition-colors"
            >
              <Compass className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
              Explore Tips
            </Link>
          </div>
        </div>
      </FadeInUp>

      {errorMsg && (
        <div
          role="alert"
          className="rounded-2xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger"
        >
          {errorMsg}
        </div>
      )}

      {isLoading && (
        <SkeletonGrid
          count={3}
          colsClass="grid-cols-1 gap-4 md:grid-cols-3"
          hasMedia={false}
        />
      )}

      {!isLoading && safety && (
        <>
          {/* Section 1: Emergency Numbers */}
          <Card className="border-danger/35 bg-surface">
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle className="flex items-center gap-2">
                    <Phone className="h-5 w-5 text-danger" aria-hidden="true" />
                    Emergency Helplines (Rajasthan &amp; India)
                  </CardTitle>
                  <CardDescription>
                    Tap Dial on mobile or Copy on desktop. When calling India city numbers from overseas SIMs, prefix +91. Unverified entries are badged for local confirmation.
                  </CardDescription>
                </div>
                <Badge variant="estimate">Curated · Verify locally</Badge>
              </div>
            </CardHeader>

            <CardContent>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {safety.emergency_numbers.map((emg) => {
                  const isCopied = copiedId === emg.id;
                  return (
                    <div
                      key={emg.id}
                      className="rounded-2xl border border-borderSubtle bg-canvas p-4 flex flex-col justify-between gap-3"
                    >
                      <div className="space-y-1.5">
                        <div className="flex items-center justify-between gap-2">
                          <Badge variant="default">{emg.availability}</Badge>
                          {emg.verified && <Badge variant="verified">Verified</Badge>}
                        </div>
                        <h2 className="font-display text-base font-bold text-ink">
                          {emg.label}
                        </h2>
                        <p className="text-xs text-inkMuted">{emg.description}</p>
                      </div>

                      <div className="flex flex-wrap items-center gap-2">
                        <a
                          href={`tel:${emg.number}`}
                          className="flex-1 min-w-[9rem] inline-flex items-center justify-between rounded-xl bg-terracotta px-3.5 py-2 text-sm font-mono font-bold text-white hover:bg-terracotta-hover transition-colors"
                        >
                          <span>Dial {emg.number}</span>
                          <Phone className="h-4 w-4 shrink-0" aria-hidden="true" />
                        </a>
                        <button
                          type="button"
                          onClick={() => void handleCopyNumber(emg.id, emg.number)}
                          aria-label={`Copy ${emg.label} number ${emg.number}`}
                          className="inline-flex items-center gap-1 rounded-xl border border-borderSubtle bg-surface px-3 py-2 text-xs font-semibold text-ink hover:bg-mutedSurface transition-colors min-h-[38px]"
                        >
                          {isCopied ? (
                            <>
                              <Check className="h-3.5 w-3.5 text-verified" aria-hidden="true" />
                              Copied
                            </>
                          ) : (
                            <>
                              <Copy className="h-3.5 w-3.5 text-inkMuted" aria-hidden="true" />
                              Copy
                            </>
                          )}
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            </CardContent>
          </Card>

          {/* Section 2: Area Cautions */}
          <Card>
            <CardHeader>
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <CardTitle className="flex items-center gap-2">
                    <MapPin className="h-5 w-5 text-terracotta" aria-hidden="true" />
                    Neighborhood &amp; Zone Cautions
                  </CardTitle>
                  <CardDescription>
                    Specific area nuances aligned with your {cityLabel} itinerary neighborhoods.
                  </CardDescription>
                </div>

                {activeAreas.length > 0 && (
                  <button
                    type="button"
                    aria-pressed={onlyMyZones}
                    onClick={() => setOnlyMyZones((v) => !v)}
                    className={cn(
                      "rounded-xl border px-3.5 py-2 text-xs font-semibold transition-colors self-start sm:self-auto",
                      onlyMyZones
                        ? "border-terracotta bg-terracotta text-white"
                        : "border-borderSubtle bg-canvas text-ink hover:bg-mutedSurface"
                    )}
                  >
                    {onlyMyZones ? "Showing My Itinerary Areas" : "Filter to My Planned Areas"}
                  </button>
                )}
              </div>
            </CardHeader>

            <CardContent className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {visibleCautions.map((caution) => {
                const badge = severityBadge(caution.severity);
                const inPlan = activeAreas.includes(caution.area);
                return (
                  <div
                    key={caution.id}
                    className={cn(
                      "rounded-2xl border p-4 space-y-2",
                      inPlan
                        ? "border-terracotta/45 bg-terracotta/5"
                        : "border-borderSubtle bg-canvas"
                    )}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-display text-base font-bold text-ink">
                        {caution.area}
                      </span>
                      <div className="flex items-center gap-1.5">
                        {inPlan && <Badge variant="indigo">In your trip</Badge>}
                        <Badge variant={badge.variant}>{badge.label}</Badge>
                      </div>
                    </div>
                    <p className="text-xs font-medium text-terracotta">
                      Best window: {caution.best_hours_note}
                    </p>
                    <p className="text-xs text-inkMuted">{caution.summary}</p>
                    <p className="rounded-xl bg-mutedSurface/60 px-3 py-2 text-xs text-ink">
                      <strong className="font-semibold">What to do: </strong>
                      {caution.advice}
                    </p>
                  </div>
                );
              })}
            </CardContent>
          </Card>

          {/* Section 3: Common Scam Warnings */}
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <AlertTriangle className="h-5 w-5 text-gold" aria-hidden="true" />
                Common Tourist Scams &amp; How to Handle Them
              </CardTitle>
              <CardDescription>
                {cityLabel} is overwhelmingly welcoming — knowing these common tourist scripts keeps decisions calm and stress-free.
              </CardDescription>
            </CardHeader>

            <CardContent className="space-y-3">
              {safety.scam_warnings.map((scam) => {
                const badge = severityBadge(scam.risk_level);
                return (
                  <div
                    key={scam.id}
                    className="rounded-2xl border border-borderSubtle bg-canvas p-4 space-y-2"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="font-display text-base font-bold text-ink">
                        {scam.title}
                      </h3>
                      <div className="flex items-center gap-1.5">
                        <Badge variant={badge.variant}>{badge.label}</Badge>
                        <Badge variant="default">{scam.where_common}</Badge>
                      </div>
                    </div>
                    <p className="text-xs text-inkMuted">
                      <strong className="text-ink">Script: </strong>
                      {scam.how_it_works}
                    </p>
                    <p className="flex items-start gap-1.5 rounded-xl border border-verified/30 bg-verified/10 px-3 py-2 text-xs text-ink">
                      <ShieldCheck className="h-4 w-4 text-verified shrink-0 mt-0.5" aria-hidden="true" />
                      <span>
                        <strong className="font-semibold text-verified">Stay safe: </strong>
                        {scam.how_to_avoid}
                      </span>
                    </p>
                  </div>
                );
              })}
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
