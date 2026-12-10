"use client";

import * as React from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Compass,
  ExternalLink,
  Navigation,
  SkipForward,
} from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { editPlan, replanPlanDay } from "@/lib/api";
import type { PlanDay, ScheduledStop, TripPlan } from "@/lib/types";

interface InTripAssistantProps {
  plan: TripPlan;
  day: PlanDay;
  onPlanUpdated: (nextPlan: TripPlan) => void;
}

export function InTripAssistant({ plan, day, onPlanUpdated }: InTripAssistantProps) {
  const [busyId, setBusyId] = React.useState<string | null>(null);
  const [feedback, setFeedback] = React.useState<string>("");

  const actionableStops = day.stops.filter(
    (s) => s.role !== "stay_start" && s.role !== "stay_end"
  );
  const nextStop: ScheduledStop | undefined =
    actionableStops.find((s) => (s.status || "pending") === "pending") ??
    actionableStops[actionableStops.length - 1];

  const completedCount = actionableStops.filter((s) => s.status === "arrived").length;

  const handleStatus = async (placeId: string, status: "arrived" | "skipped") => {
    if (!plan.plan_id || plan.is_read_only) return;
    setBusyId(placeId);
    try {
      const updated = await editPlan(plan.plan_id, {
        action: "set_stop_status",
        day_number: day.day_number,
        place_id: placeId,
        status,
      });
      onPlanUpdated(updated);
      setFeedback(status === "arrived" ? "Marked arrived!" : "Stop skipped — moving to next.");
      window.setTimeout(() => setFeedback(""), 2500);
    } catch {
      setFeedback("Offline or read-only — status updates sync when online.");
    } finally {
      setBusyId(null);
    }
  };

  const handleQuickLate = async () => {
    if (!plan.plan_id || plan.is_read_only) return;
    setBusyId("late");
    try {
      const res = await replanPlanDay(plan.plan_id, {
        day_number: day.day_number,
        reason: "late",
        delay_minutes: 60,
      });
      onPlanUpdated(res.plan);
      setFeedback(res.changes_made[0] || "Shifted Day schedule by +1 hr.");
      window.setTimeout(() => setFeedback(""), 4000);
    } catch {
      setFeedback("Could not adjust schedule.");
    } finally {
      setBusyId(null);
    }
  };

  if (!nextStop) return null;

  const legToNext = day.legs.find((l) => l.to_place_id === nextStop.place.place_id);
  const mapsUrl = `https://www.google.com/maps/search/?api=1&query=${nextStop.place.lat},${nextStop.place.lon}`;
  const allDone = actionableStops.every((s) => s.status === "arrived" || s.status === "skipped");

  return (
    <Card className="border-indigo/30 bg-gradient-to-br from-surface via-surface to-indigo/5">
      <CardContent className="p-4 sm:p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Compass className="h-4 w-4 text-terracotta" aria-hidden="true" />
            <span className="text-xs font-bold uppercase tracking-wider text-terracotta">
              In-Trip Companion · What Should I Do Next?
            </span>
          </div>
          <div className="flex items-center gap-2">
            <Badge variant="verified">
              {completedCount}/{actionableStops.length} completed
            </Badge>
            {feedback && (
              <span role="status" className="text-xs font-semibold text-verified">
                {feedback}
              </span>
            )}
          </div>
        </div>

        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1 rounded-lg bg-mutedSurface px-2 py-0.5 text-xs font-mono font-semibold text-ink">
                <Clock className="h-3 w-3 text-terracotta" aria-hidden="true" />
                {nextStop.arrival_time} – {nextStop.departure_time}
              </span>
              {allDone ? (
                <Badge variant="verified">Day {day.day_number} Complete!</Badge>
              ) : (
                <Badge variant="gold">Up Next</Badge>
              )}
              {legToNext && (
                <span className="inline-flex items-center gap-1 text-xs text-inkMuted">
                  <Navigation className="h-3 w-3 text-terracotta" aria-hidden="true" />
                  {legToNext.travel_min} min ({legToNext.distance_km.toFixed(1)} km) from {legToNext.from_name}
                </span>
              )}
            </div>
            <p className="font-display text-lg font-bold text-ink">
              {nextStop.place.name}
            </p>
            <p className="text-xs text-inkMuted">
              {nextStop.place.area} ·{" "}
              {nextStop.place.hours_is_estimate ? "Est. hours" : "OSM hours"}: {nextStop.place.typical_open_time}–{nextStop.place.typical_close_time}
            </p>
            {(nextStop.safety_alert || nextStop.place.safety_note) && (
              <p className="inline-flex items-center gap-1.5 rounded-xl bg-estimate/10 border border-estimate/30 px-2.5 py-1 text-xs text-ink mt-1">
                <AlertTriangle className="h-3.5 w-3.5 text-estimate shrink-0" aria-hidden="true" />
                <span>{nextStop.safety_alert || nextStop.place.safety_note}</span>
              </p>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <a
              href={mapsUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-canvas px-3 py-2 text-xs font-semibold text-ink hover:border-terracotta/50 transition-colors"
            >
              Directions <ExternalLink className="h-3 w-3" aria-hidden="true" />
            </a>
            {!plan.is_read_only && plan.plan_id && !allDone && (
              <>
                <Button
                  type="button"
                  size="sm"
                  isLoading={busyId === nextStop.place.place_id}
                  onClick={() => void handleStatus(nextStop.place.place_id, "arrived")}
                >
                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                  Arrived
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={busyId !== null}
                  onClick={() => void handleStatus(nextStop.place.place_id, "skipped")}
                >
                  <SkipForward className="h-3.5 w-3.5" aria-hidden="true" />
                  Skip
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  isLoading={busyId === "late"}
                  onClick={() => void handleQuickLate()}
                >
                  Running +1h Late
                </Button>
              </>
            )}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
