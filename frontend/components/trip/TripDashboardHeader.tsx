"use client";

import * as React from "react";
import Link from "next/link";
import {
  AlertTriangle,
  BedDouble,
  CalendarDays,
  CheckCircle2,
  Clock,
  Compass,
  MapPin,
  ShieldAlert,
  TrainFront,
  Users,
  Wallet,
} from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import { Card, CardContent } from "@/components/ui/Card";
import type { BudgetSummaryResponse, ScheduledStop, TripPlan } from "@/lib/types";
import { cn, formatInr } from "@/lib/utils";

interface TripDashboardHeaderProps {
  plan: TripPlan;
  cityLabel: string;
  budget: BudgetSummaryResponse | null;
  onOpenStayDetails?: () => void;
  onJumpToDay?: (dayNumber: number) => void;
  onOpenAssistant?: () => void;
}

function computeTripStatus(plan: TripPlan): {
  label: "Upcoming" | "Ongoing" | "Completed";
  variant: "gold" | "verified" | "default";
} {
  const startIso = plan.profile_used.start_date?.trim();
  const endIso = plan.profile_used.end_date?.trim();
  const todayIso = new Date().toISOString().slice(0, 10);

  if (startIso) {
    if (todayIso < startIso) {
      return { label: "Upcoming", variant: "gold" };
    }
    if (endIso && todayIso > endIso) {
      return { label: "Completed", variant: "default" };
    }
    return { label: "Ongoing", variant: "verified" };
  }

  const actionable = plan.days.flatMap((d) =>
    d.stops.filter((s) => s.role !== "stay_start" && s.role !== "stay_end")
  );
  if (actionable.length > 0 && actionable.every((s) => s.status === "arrived" || s.status === "skipped")) {
    return { label: "Completed", variant: "default" };
  }
  if (actionable.some((s) => s.status === "arrived" || s.status === "skipped")) {
    return { label: "Ongoing", variant: "verified" };
  }
  return { label: "Upcoming", variant: "gold" };
}

export function TripDashboardHeader({
  plan,
  cityLabel,
  budget,
  onOpenStayDetails,
  onJumpToDay,
  onOpenAssistant,
}: TripDashboardHeaderProps) {
  const status = computeTripStatus(plan);

  const totalAttractions = plan.days.reduce((acc, d) => acc + d.attractions_count, 0);
  const allActionableStops: Array<{ dayNumber: number; stop: ScheduledStop }> = plan.days.flatMap((d) =>
    d.stops
      .filter((s) => s.role !== "stay_start" && s.role !== "stay_end")
      .map((s) => ({ dayNumber: d.day_number, stop: s }))
  );
  const completedCount = allActionableStops.filter(
    (item) => item.stop.status === "arrived" || item.stop.status === "skipped"
  ).length;
  const upcomingEntry =
    allActionableStops.find((item) => (item.stop.status || "pending") === "pending") ??
    allActionableStops[0];

  const dateRangeLabel = plan.profile_used.start_date
    ? plan.profile_used.end_date
      ? `${plan.profile_used.start_date} to ${plan.profile_used.end_date}`
      : `Starts ${plan.profile_used.start_date}`
    : `${plan.days.length}-day itinerary`;

  const tripName = plan.profile_used.traveler_name?.trim()
    ? `${plan.profile_used.traveler_name.trim()} · ${cityLabel} Trip`
    : `${cityLabel} Journey`;

  const reminders: string[] = [];
  for (const d of plan.days) {
    for (const s of d.stops) {
      if (s.closed_warning) reminders.push(`Day ${d.day_number}: ${s.closed_warning}`);
      else if (s.safety_alert && reminders.length < 2) {
        reminders.push(`Day ${d.day_number} (${s.place.name}): ${s.safety_alert}`);
      }
      if (reminders.length >= 2) break;
    }
    if (reminders.length >= 2) break;
  }

  return (
    <Card className="border-terracotta/30 bg-gradient-to-br from-surface via-surface to-sandstone/30 shadow-sm">
      <CardContent className="p-4 sm:p-6 space-y-4">
        {/* Top Row: Trip identity + status */}
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div className="space-y-1.5 min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant={status.variant}>{status.label}</Badge>
              <span className="inline-flex items-center gap-1 text-xs font-medium text-inkMuted">
                <MapPin className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
                {cityLabel}, Rajasthan
              </span>
              <span className="inline-flex items-center gap-1 text-xs font-medium text-inkMuted">
                <CalendarDays className="h-3.5 w-3.5 text-indigo" aria-hidden="true" />
                {dateRangeLabel}
              </span>
              <span className="inline-flex items-center gap-1 text-xs font-medium text-inkMuted">
                <Users className="h-3.5 w-3.5 text-indigo" aria-hidden="true" />
                {plan.profile_used.group_size} traveler{plan.profile_used.group_size > 1 ? "s" : ""} ·{" "}
                <span className="capitalize">{plan.profile_used.group_type}</span>
              </span>
            </div>
            <h2 className="font-display text-2xl sm:text-3xl font-bold text-ink break-words">
              {tripName}
            </h2>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            {onOpenAssistant && (
              <button
                type="button"
                onClick={onOpenAssistant}
                className="inline-flex items-center gap-1.5 rounded-xl bg-terracotta px-3 py-2 text-xs font-semibold text-white hover:bg-terracotta-hover transition-colors"
              >
                <Compass className="h-3.5 w-3.5" aria-hidden="true" />
                Ask Trip Assistant
              </button>
            )}
            <Link
              href="/transport"
              className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-canvas px-3 py-2 text-xs font-semibold text-ink hover:border-terracotta/50 transition-colors"
            >
              <TrainFront className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
              Getting There
            </Link>
            <Link
              href="/safety"
              className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-canvas px-3 py-2 text-xs font-semibold text-ink hover:border-terracotta/50 transition-colors"
            >
              <ShieldAlert className="h-3.5 w-3.5 text-estimate" aria-hidden="true" />
              Safety &amp; Helplines
            </Link>
          </div>
        </div>

        {/* Visual Journey Progress Strip across Days */}
        <div className="flex flex-wrap items-center gap-2 rounded-2xl border border-borderSubtle/80 bg-canvas/80 px-3.5 py-2.5">
          <span className="text-[11px] font-bold uppercase tracking-wider text-inkMuted">
            Journey Progress:
          </span>
          <span className="text-xs font-semibold text-ink">
            {completedCount}/{allActionableStops.length} activities done
          </span>
          <div className="flex flex-wrap items-center gap-1.5 sm:ml-auto">
            {plan.days.map((d) => {
              const stops = d.stops.filter((s) => s.role !== "stay_start" && s.role !== "stay_end");
              const dayDone = stops.length > 0 && stops.every((s) => s.status === "arrived" || s.status === "skipped");
              return (
                <button
                  key={d.day_number}
                  type="button"
                  onClick={() => onJumpToDay?.(d.day_number)}
                  className={cn(
                    "inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold transition-colors",
                    dayDone
                      ? "border-verified/40 bg-verified/10 text-verified"
                      : "border-borderSubtle bg-surface text-inkMuted hover:text-ink"
                  )}
                >
                  {dayDone && <CheckCircle2 className="h-3 w-3" aria-hidden="true" />}
                  Day {d.day_number}: {d.zone_focus.split("/")[0].trim()}
                </button>
              );
            })}
          </div>
        </div>

        {/* Real Trip Dashboard Metrics (only available / non-fabricated stats) */}
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <div className="rounded-xl border border-borderSubtle bg-surface p-3">
            <div className="flex items-center justify-between text-xs text-inkMuted">
              <span>Est. Trip Cost</span>
              <Wallet className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
            </div>
            <div className="mt-1 font-display text-lg font-bold text-ink">
              {formatInr(budget?.total_planned_inr ?? plan.total_estimated_cost_inr)}
            </div>
            <p className="text-[11px] text-inkMuted mt-0.5">
              {plan.total_distance_km.toFixed(1)} km total route
            </p>
          </div>

          <div className="rounded-xl border border-borderSubtle bg-surface p-3">
            <div className="flex items-center justify-between text-xs text-inkMuted">
              <span>Remaining Budget</span>
              <Wallet className="h-3.5 w-3.5 text-verified" aria-hidden="true" />
            </div>
            <div
              className={cn(
                "mt-1 font-display text-lg font-bold",
                budget && budget.remaining_inr < 0 ? "text-danger" : "text-ink"
              )}
            >
              {budget ? formatInr(budget.remaining_inr) : "Open /budget"}
            </div>
            <p className="text-[11px] text-inkMuted mt-0.5">
              {budget
                ? `${formatInr(budget.total_actual_inr)} spent so far`
                : "Log expenses to track live"}
            </p>
          </div>

          <div className="rounded-xl border border-borderSubtle bg-surface p-3">
            <div className="flex items-center justify-between text-xs text-inkMuted">
              <span>Planned Activities</span>
              <Compass className="h-3.5 w-3.5 text-indigo" aria-hidden="true" />
            </div>
            <div className="mt-1 font-display text-lg font-bold text-ink">
              {totalAttractions} sights · {allActionableStops.length} total
            </div>
            <p className="text-[11px] text-inkMuted mt-0.5 capitalize">
              Pace: {plan.profile_used.pace} · Stay:{" "}
              <button
                type="button"
                onClick={onOpenStayDetails}
                className="font-semibold text-terracotta hover:underline"
              >
                {plan.base_stay.name}
              </button>
            </p>
          </div>

          <div className="rounded-xl border border-borderSubtle bg-surface p-3">
            <div className="flex items-center justify-between text-xs text-inkMuted">
              <span>Upcoming Activity</span>
              <Clock className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
            </div>
            <div className="mt-1 font-display text-sm font-bold text-ink truncate">
              {upcomingEntry ? upcomingEntry.stop.place.name : "All planned stops done"}
            </div>
            <p className="text-[11px] text-inkMuted mt-0.5">
              {upcomingEntry
                ? `Day ${upcomingEntry.dayNumber} · ${upcomingEntry.stop.arrival_time}–${upcomingEntry.stop.departure_time}`
                : "Switch days or add new picks"}
            </p>
          </div>
        </div>

        {/* Base Stay & Important Reminders */}
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-inkMuted border-t border-borderSubtle/70 pt-3">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 text-ink font-medium">
              <BedDouble className="h-3.5 w-3.5 text-indigo" aria-hidden="true" />
              Base Stay: {plan.base_stay.name} ({formatInr(plan.stay_nightly_inr)}/night est.)
            </span>
          </div>
          {reminders.length > 0 && (
            <div className="flex items-start gap-1.5 text-xs text-ink">
              <AlertTriangle className="h-3.5 w-3.5 text-estimate shrink-0 mt-0.5" aria-hidden="true" />
              <span>{reminders[0]}</span>
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
