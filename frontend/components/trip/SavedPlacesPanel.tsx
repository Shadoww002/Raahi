"use client";

import * as React from "react";
import { Bookmark, BookmarkX, ExternalLink, MapPin, Plus } from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { useActiveTrip } from "@/lib/tripContext";
import type { Place } from "@/lib/types";

interface SavedPlacesPanelProps {
  cityId: string;
  activeDayNumber: number;
  canAddToPlan: boolean;
  onSelectPlace: (place: Place) => void;
  onAddToDay?: (place: Place) => void;
}

export function SavedPlacesPanel({
  cityId,
  activeDayNumber,
  canAddToPlan,
  onSelectPlace,
  onAddToDay,
}: SavedPlacesPanelProps) {
  const tripCtx = useActiveTrip();
  const savedAll = tripCtx?.savedPlaces ?? [];
  const citySaved = savedAll.filter((s) => !cityId || s.city_id === cityId);

  return (
    <Card>
      <CardHeader className="pb-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle className="flex items-center gap-2 text-lg">
              <Bookmark className="h-4 w-4 text-terracotta" aria-hidden="true" />
              Saved Places ({citySaved.length})
            </CardTitle>
            <CardDescription>
              Bookmark spots while exploring and drop them into Day {activeDayNumber} anytime.
            </CardDescription>
          </div>
        </div>
      </CardHeader>

      <CardContent>
        {citySaved.length === 0 ? (
          <div className="rounded-xl border border-dashed border-borderSubtle bg-canvas/70 p-6 text-center text-sm text-inkMuted">
            No saved places for this city yet. Open any place card&apos;s bookmark button or Details dialog to save spots here.
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {citySaved.map((item) => {
              const p = item.place;
              return (
                <div
                  key={item.place_id}
                  className="rounded-xl border border-borderSubtle bg-canvas p-3.5 flex flex-col justify-between gap-3"
                >
                  <div className="space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <Badge variant="indigo" className="capitalize">
                        {p.category} · {p.subcategory.replaceAll("_", " ")}
                      </Badge>
                      <button
                        type="button"
                        aria-label={`Remove ${p.name} from saved places`}
                        onClick={() => void tripCtx?.toggleSavePlace(p)}
                        className="rounded-lg p-1 text-inkMuted hover:text-danger transition-colors"
                        title="Remove bookmark"
                      >
                        <BookmarkX className="h-4 w-4" aria-hidden="true" />
                      </button>
                    </div>
                    <h4 className="font-display text-base font-bold text-ink">{p.name}</h4>
                    <p className="flex items-center gap-1 text-xs text-inkMuted">
                      <MapPin className="h-3 w-3 text-terracotta" aria-hidden="true" />
                      {p.area}
                      {p.typical_open_time ? ` · ${p.typical_open_time}–${p.typical_close_time}` : ""}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <Button type="button" size="sm" variant="ghost" onClick={() => onSelectPlace(p)}>
                      Details
                    </Button>
                    {canAddToPlan && p.category === "attraction" && onAddToDay && (
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() => onAddToDay(p)}
                      >
                        <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                        Add to Day {activeDayNumber}
                      </Button>
                    )}
                    <a
                      href={`https://www.google.com/maps/search/?api=1&query=${p.lat},${p.lon}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-xs font-semibold text-terracotta hover:underline ml-auto"
                    >
                      Map <ExternalLink className="h-3 w-3" aria-hidden="true" />
                    </a>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
