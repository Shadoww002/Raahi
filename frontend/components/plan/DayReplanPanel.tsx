"use client";

import * as React from "react";
import Link from "next/link";
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  CloudRain,
  ShieldAlert,
  Store,
} from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { replanPlanDay } from "@/lib/api";
import type { PlanDay, ReplanReason, ReplanResponse, TripPlan } from "@/lib/types";

interface DayReplanPanelProps {
  planId: string;
  day: PlanDay;
  onPlanUpdated: (updated: TripPlan) => void;
}

export function DayReplanPanel({ planId, day, onPlanUpdated }: DayReplanPanelProps) {
  const repairableStops = React.useMemo(
    () =>
      day.stops.filter(
        (s) => s.role === "attraction" || s.role === "lunch" || s.role === "dinner"
      ),
    [day.stops]
  );

  const [closedStopId, setClosedStopId] = React.useState<string>(
    repairableStops[0]?.place.place_id ?? ""
  );
  const [delayMinutes, setDelayMinutes] = React.useState<number>(90);
  const [activeReason, setActiveReason] = React.useState<ReplanReason | null>(null);
  const [lastResult, setLastResult] = React.useState<ReplanResponse | null>(null);
  const [errorMsg, setErrorMsg] = React.useState<string | null>(null);

  React.useEffect(() => {
    setClosedStopId(repairableStops[0]?.place.place_id ?? "");
    setLastResult(null);
    setErrorMsg(null);
  }, [day.day_number, repairableStops]);

  const triggerReplan = async (reason: ReplanReason) => {
    setActiveReason(reason);
    setErrorMsg(null);
    try {
      const res = await replanPlanDay(planId, {
        day_number: day.day_number,
        reason,
        closed_place_id: reason === "closed" ? closedStopId || null : null,
        delay_minutes: reason === "late" ? delayMinutes : 90,
      });
      setLastResult(res);
      onPlanUpdated(res.plan);
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Could not adapt itinerary right now."
      );
    } finally {
      setActiveReason(null);
    }
  };

  return (
    <Card className="border-indigo/25 bg-surface">
      <CardHeader className="pb-3">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle className="text-base">
              Adapt Day {day.day_number} for Surprises
            </CardTitle>
            <CardDescription>
              Re-optimizes opening hours, shelter, and meal windows deterministically without losing constraints.
            </CardDescription>
          </div>
          <Link
            href="/safety"
            className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-canvas px-3 py-1.5 text-xs font-semibold text-ink hover:bg-mutedSurface transition-colors self-start sm:self-auto"
          >
            <ShieldAlert className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
            Safety &amp; Scam Panel
          </Link>
        </div>
      </CardHeader>

      <CardContent className="space-y-4">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
          {/* 1. Place Closed */}
          <div className="rounded-xl border border-borderSubtle bg-canvas p-3 space-y-2.5">
            <div className="flex items-center gap-1.5 text-xs font-bold text-ink">
              <Store className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
              1. Place Closed
            </div>
            <label htmlFor={`replan-closed-${day.day_number}`} className="sr-only">
              Select closed stop on Day {day.day_number}
            </label>
            <select
              id={`replan-closed-${day.day_number}`}
              value={closedStopId}
              onChange={(e) => setClosedStopId(e.target.value)}
              className="w-full min-w-0 max-w-full rounded-lg border border-borderSubtle bg-surface px-2.5 py-2 text-sm sm:text-xs text-ink"
            >
              {repairableStops.map((stop) => (
                <option key={stop.place.place_id} value={stop.place.place_id}>
                  {stop.place.name} ({stop.role})
                </option>
              ))}
            </select>
            <Button
              type="button"
              size="sm"
              variant="outline"
              isLoading={activeReason === "closed"}
              disabled={!closedStopId || activeReason !== null}
              onClick={() => void triggerReplan("closed")}
              className="w-full"
            >
              Replace Closed Stop
            </Button>
          </div>

          {/* 2. Rain */}
          <div className="rounded-xl border border-borderSubtle bg-canvas p-3 flex flex-col justify-between gap-2.5">
            <div className="space-y-1">
              <div className="flex items-center gap-1.5 text-xs font-bold text-ink">
                <CloudRain className="h-3.5 w-3.5 text-indigo" aria-hidden="true" />
                2. Rain / Heat Shelter
              </div>
              <p className="text-[11px] text-inkMuted">
                Swaps uncovered outdoor forts or stepwells for indoor museums and covered venues.
              </p>
            </div>
            <Button
              type="button"
              size="sm"
              variant="outline"
              isLoading={activeReason === "rain"}
              disabled={activeReason !== null}
              onClick={() => void triggerReplan("rain")}
              className="w-full"
            >
              Switch to Rain-Safe
            </Button>
          </div>

          {/* 3. Running Late */}
          <div className="rounded-xl border border-borderSubtle bg-canvas p-3 space-y-2.5">
            <div className="flex items-center gap-1.5 text-xs font-bold text-ink">
              <Clock className="h-3.5 w-3.5 text-gold" aria-hidden="true" />
              3. Running Late
            </div>
            <label htmlFor={`replan-delay-${day.day_number}`} className="sr-only">
              Select delay duration
            </label>
            <select
              id={`replan-delay-${day.day_number}`}
              value={delayMinutes}
              onChange={(e) => setDelayMinutes(Number(e.target.value))}
              className="w-full min-w-0 max-w-full rounded-lg border border-borderSubtle bg-surface px-2.5 py-2 text-sm sm:text-xs text-ink"
            >
              <option value={60}>+60 minutes later start</option>
              <option value={90}>+90 minutes later start</option>
              <option value={120}>+2 hours later start</option>
              <option value={180}>+3 hours later start</option>
            </select>
            <Button
              type="button"
              size="sm"
              variant="outline"
              isLoading={activeReason === "late"}
              disabled={activeReason !== null}
              onClick={() => void triggerReplan("late")}
              className="w-full"
            >
              Shift Day Schedule
            </Button>
          </div>
        </div>

        {errorMsg && (
          <div
            role="alert"
            className="flex items-center gap-2 rounded-xl border border-danger/35 bg-danger/10 px-3 py-2 text-xs text-danger"
          >
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            {errorMsg}
          </div>
        )}

        {lastResult && (
          <div
            role="status"
            className="rounded-xl border border-verified/35 bg-verified/10 px-3.5 py-2.5 space-y-1 text-xs text-ink"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 font-semibold text-verified">
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                Day {lastResult.day_number} Adapted ({lastResult.reason})
              </span>
              <Badge variant={lastResult.plan.validation.passed ? "verified" : "danger"}>
                {lastResult.plan.validation.passed ? "Constraints Verified" : "Check Warning"}
              </Badge>
            </div>
            <ul className="list-disc pl-5 space-y-0.5">
              {lastResult.changes_made.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
