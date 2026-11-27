import * as React from "react";

import { cn } from "@/lib/utils";

/** Structured shimmer placeholder matching Raahi PlaceCard geometry to avoid layout shift. */
export function SkeletonCard({
  hasMedia = true,
  className,
}: {
  hasMedia?: boolean;
  className?: string;
}) {
  return (
    <div
      aria-hidden="true"
      className={cn(
        "overflow-hidden rounded-2xl border border-borderSubtle bg-surface shadow-card animate-pulse",
        className
      )}
    >
      {hasMedia && <div className="h-32 w-full bg-mutedSurface/80" />}
      <div className="p-5 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <div className="h-5 w-24 rounded-full bg-mutedSurface" />
          <div className="h-5 w-20 rounded-full bg-mutedSurface" />
        </div>
        <div className="h-6 w-3/4 rounded-lg bg-mutedSurface" />
        <div className="h-3.5 w-1/2 rounded bg-mutedSurface/80" />
        <div className="space-y-2 pt-1">
          <div className="h-3 w-full rounded bg-mutedSurface/70" />
          <div className="h-3 w-5/6 rounded bg-mutedSurface/70" />
        </div>
        <div className="flex gap-2 pt-3 border-t border-borderSubtle/50">
          <div className="h-6 w-24 rounded-lg bg-mutedSurface/80" />
          <div className="h-6 w-20 rounded-lg bg-mutedSurface/80" />
        </div>
      </div>
    </div>
  );
}

/** Responsive grid of structured card skeletons for loading states. */
export function SkeletonGrid({
  count = 6,
  colsClass = "grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3",
  hasMedia = true,
}: {
  count?: number;
  colsClass?: string;
  hasMedia?: boolean;
}) {
  return (
    <div className={cn("grid", colsClass)} aria-busy="true" aria-label="Loading content">
      {Array.from({ length: count }, (_, idx) => (
        <SkeletonCard key={idx} hasMedia={hasMedia} />
      ))}
    </div>
  );
}
