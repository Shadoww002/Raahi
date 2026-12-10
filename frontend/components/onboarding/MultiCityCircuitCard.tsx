"use client";

import * as React from "react";
import Link from "next/link";
import { ArrowRight, CalendarDays, MapPin, ShieldCheck, TrainFront, Wallet } from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Card";
import { generateMultiCityCircuit } from "@/lib/api";
import { getCityLabel, PLAN_STORAGE_KEY, setStoredCityId } from "@/lib/city";
import { useActiveTrip } from "@/lib/tripContext";
import type {
  CityInfo,
  MultiCityCircuitResponse,
  TripProfileInput,
} from "@/lib/types";
import { cn, formatInr } from "@/lib/utils";

const PRESET_CIRCUITS: { id: string; title: string; cities: string[]; days: number; note: string }[] = [
  {
    id: "royal-desert",
    title: "Royal Desert Loop",
    cities: ["jaipur", "jodhpur", "jaisalmer"],
    days: 6,
    note: "Pink City forts → Blue City heritage → Thar Golden Fort",
  },
  {
    id: "lakes-heritage",
    title: "Pushkar & Udaipur Lakes",
    cities: ["jaipur", "pushkar", "udaipur"],
    days: 5,
    note: "Forts & markets → Sacred lake → Palace sunset",
  },
  {
    id: "mewar-marwar",
    title: "Udaipur & Jodhpur Express",
    cities: ["udaipur", "jodhpur"],
    days: 4,
    note: "Lake Pichola palaces → Mehrangarh cliff fort",
  },
];

interface MultiCityCircuitCardProps {
  cities: CityInfo[];
  profile: TripProfileInput;
}

export function MultiCityCircuitCard({ cities, profile }: MultiCityCircuitCardProps) {
  const tripCtx = useActiveTrip();
  const [selectedCities, setSelectedCities] = React.useState<string[]>([
    "jaipur",
    "jodhpur",
    "jaisalmer",
  ]);
  const [totalDays, setTotalDays] = React.useState<number>(6);
  const [circuit, setCircuit] = React.useState<MultiCityCircuitResponse | null>(
    tripCtx?.activeCircuit ?? null
  );
  const [busy, setBusy] = React.useState(false);
  const [errorMsg, setErrorMsg] = React.useState<string | null>(null);

  const toggleCity = (cid: string) => {
    setSelectedCities((prev) => {
      if (prev.includes(cid)) {
        return prev.length <= 2 ? prev : prev.filter((c) => c !== cid);
      }
      return prev.length >= 5 ? prev : [...prev, cid];
    });
  };

  const handleBuildCircuit = async () => {
    setBusy(true);
    setErrorMsg(null);
    try {
      const res = await generateMultiCityCircuit({
        city_ids: selectedCities,
        total_days: Math.max(selectedCities.length, totalDays),
        profile: {
          ...profile,
          city_id: selectedCities[0],
          duration_days: Math.max(selectedCities.length, totalDays),
        },
        save_legs: true,
      });
      setCircuit(res);
      tripCtx?.setActiveCircuit(res);
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Could not generate multi-city circuit."
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card className="border-indigo/30 bg-surface">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle className="flex items-center gap-2">
              <TrainFront className="h-5 w-5 text-terracotta" aria-hidden="true" />
              Multi-City Rajasthan Circuit Planner
            </CardTitle>
            <CardDescription>
              Combine 2–5 Rajasthan cities with coordinated dates, hotel base shifts &amp; intercity transit estimates.
            </CardDescription>
          </div>
          <Badge variant="indigo">Stage D Multi-City</Badge>
        </div>
      </CardHeader>

      <CardContent className="space-y-5">
        {/* Preset Routes */}
        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
          {PRESET_CIRCUITS.map((preset) => (
            <button
              key={preset.id}
              type="button"
              onClick={() => {
                setSelectedCities(preset.cities);
                setTotalDays(preset.days);
              }}
              className="rounded-xl border border-borderSubtle bg-canvas p-3 text-left hover:border-terracotta/50 transition-colors"
            >
              <div className="text-xs font-bold text-ink">{preset.title}</div>
              <div className="text-[11px] font-semibold text-terracotta mt-0.5">
                {preset.cities.map((c) => getCityLabel(c, cities)).join(" → ")} · {preset.days}d
              </div>
              <p className="text-[11px] text-inkMuted mt-1">{preset.note}</p>
            </button>
          ))}
        </div>

        {/* City Selection Order */}
        <div className="space-y-2">
          <span className="block text-xs font-semibold uppercase tracking-wide text-inkMuted">
            Route Order ({selectedCities.map((c) => getCityLabel(c, cities)).join(" → ")})
          </span>
          <div className="flex flex-wrap gap-2">
            {cities.map((c) => {
              const order = selectedCities.indexOf(c.city_id);
              const active = order !== -1;
              return (
                <button
                  key={c.city_id}
                  type="button"
                  aria-pressed={active}
                  onClick={() => toggleCity(c.city_id)}
                  className={cn(
                    "rounded-xl border px-3 py-1.5 text-xs font-semibold transition-colors",
                    active
                      ? "border-terracotta bg-terracotta text-white"
                      : "border-borderSubtle bg-canvas text-ink hover:bg-mutedSurface"
                  )}
                >
                  {active ? `${order + 1}. ` : "+ "}
                  {c.display_name}
                </button>
              );
            })}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-4">
          <label className="text-xs font-medium text-ink flex items-center gap-2">
            Total Circuit Days:
            <input
              type="number"
              min={selectedCities.length}
              max={14}
              value={totalDays}
              onChange={(e) =>
                setTotalDays(
                  Math.max(selectedCities.length, Math.min(14, Number(e.target.value) || selectedCities.length))
                )
              }
              className="w-16 rounded-lg border border-borderSubtle bg-canvas px-2 py-1 text-sm text-ink"
            />
          </label>

          <Button type="button" isLoading={busy} onClick={() => void handleBuildCircuit()}>
            Build Coordinated Circuit →
          </Button>
        </div>

        {errorMsg && (
          <div role="alert" className="rounded-xl border border-danger/40 bg-danger/10 px-3 py-2 text-xs text-danger">
            {errorMsg}
          </div>
        )}

        {circuit && (
          <div className="space-y-4 rounded-2xl border border-verified/35 bg-canvas p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="font-display text-lg font-bold text-ink">{circuit.circuit_title}</h3>
                <p className="text-xs text-inkMuted">
                  Est. total: <strong className="text-ink">{formatInr(circuit.total_estimated_cost_inr)}</strong>{" "}
                  (City stays &amp; activities {formatInr(circuit.total_local_cost_inr)} + Intercity legs{" "}
                  {formatInr(circuit.total_intercity_cost_inr)})
                </p>
              </div>
              {circuit.all_validations_passed && (
                <Badge variant="verified">
                  <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                  All {circuit.city_plans.length} legs validated
                </Badge>
              )}
            </div>

            <div className="space-y-3">
              {circuit.city_plans.map((cp, idx) => {
                const intercity = idx > 0 ? circuit.intercity_legs[idx - 1] : null;
                return (
                  <React.Fragment key={`${cp.city_id}-${idx}`}>
                    {intercity && (
                      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-gold/40 bg-gold/10 px-3 py-2 text-xs">
                        <span className="flex items-center gap-1.5 font-medium text-ink">
                          <TrainFront className="h-3.5 w-3.5 text-terracotta shrink-0" aria-hidden="true" />
                          Transit: {intercity.from_city_name} → {intercity.to_city_name} via{" "}
                          <strong>{intercity.recommended_title}</strong> ({intercity.duration_hours}h · Est.{" "}
                          {formatInr(intercity.estimated_cost_inr)})
                        </span>
                        {intercity.booking_link && (
                          <a
                            href={intercity.booking_link}
                            target="_blank"
                            rel="noreferrer"
                            className="font-semibold text-terracotta hover:underline"
                          >
                            Check Schedules →
                          </a>
                        )}
                      </div>
                    )}

                    <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-borderSubtle bg-surface p-3.5">
                      <div>
                        <div className="flex items-center gap-2 text-xs font-bold text-ink">
                          <MapPin className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
                          <span>
                            Leg {idx + 1}: {getCityLabel(cp.city_id, cities)} ({cp.days.length} days)
                          </span>
                          {cp.days[0]?.date_iso && (
                            <Badge variant="default">
                              {cp.days[0].date_iso} → {cp.days[cp.days.length - 1]?.date_iso}
                            </Badge>
                          )}
                        </div>
                        <p className="text-xs text-inkMuted mt-1">
                          Base stay: <strong className="text-ink">{cp.base_stay.name}</strong> ·{" "}
                          <Wallet className="inline h-3 w-3 text-verified" aria-hidden="true" />{" "}
                          {formatInr(cp.total_estimated_cost_inr)}
                        </p>
                      </div>

                      <Link
                        href={cp.plan_id ? `/plan?plan_id=${encodeURIComponent(cp.plan_id)}` : "/plan"}
                        onClick={() => {
                          setStoredCityId(cp.city_id);
                          if (typeof window !== "undefined" && cp.plan_id) {
                            window.localStorage.setItem(PLAN_STORAGE_KEY, cp.plan_id);
                          }
                        }}
                        className="inline-flex items-center gap-1 rounded-xl bg-terracotta px-3 py-1.5 text-xs font-semibold text-white hover:bg-terracotta-hover transition-colors"
                      >
                        <CalendarDays className="h-3.5 w-3.5" aria-hidden="true" />
                        Open {getCityLabel(cp.city_id, cities)} Days
                        <ArrowRight className="h-3 w-3" aria-hidden="true" />
                      </Link>
                    </div>
                  </React.Fragment>
                );
              })}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
