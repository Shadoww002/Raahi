"use client";

import * as React from "react";

import type { BudgetCategory, CategoryBudgetComparison } from "@/lib/types";
import { cn, formatInr } from "@/lib/utils";

const CATEGORY_COLORS: Record<
  BudgetCategory,
  { stroke: string; dotClass: string; shortLabel: string }
> = {
  stay: { stroke: "#4F46E5", dotClass: "bg-indigo-600", shortLabel: "Stay" },
  food: { stroke: "#C88D23", dotClass: "bg-marigold", shortLabel: "Food" },
  transport: { stroke: "#C4512D", dotClass: "bg-terracotta", shortLabel: "Transport" },
  entry: { stroke: "#1F6E43", dotClass: "bg-verified", shortLabel: "Entry Fees" },
  buffer: { stroke: "#78716C", dotClass: "bg-stone-500", shortLabel: "Buffer" },
};

interface BudgetDonutChartProps {
  categories: CategoryBudgetComparison[];
  totalPlannedInr: number;
}

export function BudgetDonutChart({
  categories,
  totalPlannedInr,
}: BudgetDonutChartProps) {
  const [hoveredCat, setHoveredCat] = React.useState<BudgetCategory | null>(null);

  const radius = 54;
  const circumference = 2 * Math.PI * radius;
  const totalSum = Math.max(
    1,
    categories.reduce((acc, c) => acc + Math.max(0, c.planned_inr), 0)
  );

  let cumulativeFraction = 0;
  const segments = categories
    .filter((c) => c.planned_inr > 0)
    .map((cat) => {
      const fraction = cat.planned_inr / totalSum;
      const strokeLength = fraction * circumference;
      const dashOffset = -cumulativeFraction * circumference;
      cumulativeFraction += fraction;
      return {
        cat,
        fraction,
        pct: Math.round(fraction * 100),
        strokeLength,
        dashOffset,
        color: CATEGORY_COLORS[cat.category],
      };
    });

  const activeSegment = segments.find((s) => s.cat.category === hoveredCat) ?? null;

  return (
    <div className="flex flex-col items-center gap-5 sm:flex-row sm:items-center">
      <div className="relative h-40 w-40 shrink-0 flex items-center justify-center">
        <svg
          viewBox="0 0 140 140"
          className="h-40 w-40 -rotate-90"
          role="img"
          aria-label={`Planned budget distribution totaling ${formatInr(totalPlannedInr)} across ${segments.length} categories`}
        >
          <circle
            cx="70"
            cy="70"
            r={radius}
            fill="none"
            stroke="currentColor"
            className="text-mutedSurface"
            strokeWidth="18"
          />
          {segments.map((seg) => {
            const isActive = hoveredCat === seg.cat.category;
            return (
              <circle
                key={seg.cat.category}
                cx="70"
                cy="70"
                r={radius}
                fill="none"
                stroke={seg.color.stroke}
                strokeWidth={isActive ? 22 : 18}
                strokeDasharray={`${Math.max(1, seg.strokeLength - 1.5)} ${circumference}`}
                strokeDashoffset={seg.dashOffset}
                className="transition-all duration-300 cursor-pointer"
                onMouseEnter={() => setHoveredCat(seg.cat.category)}
                onMouseLeave={() => setHoveredCat(null)}
              />
            );
          })}
        </svg>

        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center px-3">
          <span className="text-[10px] font-semibold uppercase tracking-wide text-inkMuted">
            {activeSegment ? activeSegment.color.shortLabel : "Planned Total"}
          </span>
          <span className="font-mono text-base font-bold text-ink mt-0.5">
            {activeSegment
              ? formatInr(activeSegment.cat.planned_inr)
              : formatInr(totalPlannedInr)}
          </span>
          {activeSegment && (
            <span className="text-[11px] font-semibold text-terracotta">
              {activeSegment.pct}% share
            </span>
          )}
        </div>
      </div>

      <ul className="flex-1 w-full space-y-2 text-xs">
        {segments.map((seg) => {
          const isActive = hoveredCat === seg.cat.category;
          return (
            <li key={seg.cat.category}>
              <button
                type="button"
                aria-label={`${seg.cat.label}: ${formatInr(seg.cat.planned_inr)} (${seg.pct}%)`}
                onMouseEnter={() => setHoveredCat(seg.cat.category)}
                onMouseLeave={() => setHoveredCat(null)}
                onFocus={() => setHoveredCat(seg.cat.category)}
                onBlur={() => setHoveredCat(null)}
                className={cn(
                  "w-full flex items-center justify-between gap-2 rounded-xl px-2.5 py-1.5 transition-colors text-left",
                  isActive ? "bg-mutedSurface/80" : "hover:bg-mutedSurface/45"
                )}
              >
                <span className="flex items-center gap-2 font-medium text-ink">
                  <span
                    className={cn("h-2.5 w-2.5 rounded-full shrink-0", seg.color.dotClass)}
                    aria-hidden="true"
                  />
                  <span>{seg.color.shortLabel}</span>
                </span>
                <span className="font-mono text-inkMuted">
                  <strong className="text-ink">{formatInr(seg.cat.planned_inr)}</strong>{" "}
                  ({seg.pct}%)
                </span>
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
