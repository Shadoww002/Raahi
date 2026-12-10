"use client";

import * as React from "react";
import { Bot, MessageCircle, Sparkles, X } from "lucide-react";

import { TripAssistantPanel } from "@/components/assistant/TripAssistantPanel";
import { PlaceDetailDialog } from "@/components/places/PlaceDetailDialog";
import { editPlan, fetchPlanById } from "@/lib/api";
import { getCityLabel, useActiveCityId, useCityCatalog } from "@/lib/city";
import { getOfflineTripBundle, useActiveTrip } from "@/lib/tripContext";
import type { Place, TripPlan } from "@/lib/types";
import { cn } from "@/lib/utils";

export function FloatingTripChatbot() {
  const tripCtx = useActiveTrip();
  const cities = useCityCatalog();
  const [cityId] = useActiveCityId();

  const [open, setOpen] = React.useState(false);
  const [activePlan, setActivePlan] = React.useState<TripPlan | null>(null);
  const [dayNumber, setDayNumber] = React.useState<number>(1);
  const [detailPlace, setDetailPlace] = React.useState<Place | null>(null);
  const [turnsCount, setTurnsCount] = React.useState<number>(0);

  const drawerRef = React.useRef<HTMLElement>(null);
  const fabRef = React.useRef<HTMLButtonElement>(null);

  const activePlanId = tripCtx?.activePlanId ?? null;
  const effectiveCityId = activePlan?.city_id || cityId || "jaipur";
  const cityLabel = getCityLabel(effectiveCityId, cities);

  React.useEffect(() => {
    const onOpenRequest = (ev: Event) => {
      setOpen(true);
      const custom = ev as CustomEvent<{ dayNumber?: number }>;
      if (custom.detail?.dayNumber) {
        setDayNumber(custom.detail.dayNumber);
      }
    };
    const onPlanUpdated = (ev: Event) => {
      const custom = ev as CustomEvent<TripPlan>;
      if (custom.detail?.plan_id) {
        setActivePlan(custom.detail);
      }
    };
    window.addEventListener("raahi-open-assistant", onOpenRequest);
    window.addEventListener("raahi-plan-updated", onPlanUpdated);
    return () => {
      window.removeEventListener("raahi-open-assistant", onOpenRequest);
      window.removeEventListener("raahi-plan-updated", onPlanUpdated);
    };
  }, []);

  React.useEffect(() => {
    if (!open || detailPlace) return;
    const onPointerDown = (e: Event) => {
      const target = e.target as Node | null;
      if (!target) return;
      if (drawerRef.current?.contains(target) || fabRef.current?.contains(target)) {
        return;
      }
      setOpen(false);
    };
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("mousedown", onPointerDown);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("mousedown", onPointerDown);
    };
  }, [open, detailPlace]);

  React.useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !detailPlace) {
        setOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, detailPlace]);

  React.useEffect(() => {
    let active = true;
    if (!activePlanId) {
      setActivePlan(null);
      return;
    }
    if (!open) return;

    const offline = getOfflineTripBundle(activePlanId);
    if (offline?.plan && activePlan?.plan_id !== activePlanId) {
      setActivePlan(offline.plan);
    }

    fetchPlanById(activePlanId)
      .then((loaded) => {
        if (active) {
          setActivePlan(loaded);
        }
      })
      .catch(() => {
        if (active && offline?.plan) {
          setActivePlan(offline.plan);
        }
      });

    return () => {
      active = false;
    };
  }, [activePlanId, open, activePlan?.plan_id]);

  const handlePlanChanged = React.useCallback((nextPlan: TripPlan) => {
    setActivePlan(nextPlan);
    if (typeof window !== "undefined") {
      window.dispatchEvent(new CustomEvent("raahi-plan-updated", { detail: nextPlan }));
    }
  }, []);

  return (
    <>
      {/* Persistent Floating Chat Popover Window (kept mounted so chat & draft survive minimize) */}
      <section
        ref={drawerRef}
        role="dialog"
        aria-modal="false"
        aria-label="Raahi AI Travel Assistant"
        hidden={!open}
        className={cn(
          "fixed right-3 left-3 bottom-[8.25rem] md:left-auto md:right-6 md:bottom-24 md:w-[25.5rem] h-[min(70vh,34rem)] z-50 rounded-2xl border border-borderSubtle bg-surface shadow-2xl flex-col overflow-hidden animate-[raahiFadeIn_150ms_ease-out]",
          open ? "flex" : "hidden"
        )}
      >
        {/* Chatbot Header */}
        <div className="bg-gradient-to-r from-indigoDeep via-indigoDeep to-terracotta text-white px-4 py-3 flex items-center justify-between gap-2 shrink-0">
          <div className="flex items-center gap-2.5 min-w-0">
            <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-white/15 shrink-0">
              <Bot className="h-4 w-4 text-gold" aria-hidden="true" />
            </span>
            <div className="min-w-0">
              <div className="flex items-center gap-1.5">
                <h2 className="font-display text-sm font-bold truncate">
                  Raahi Travel Assistant
                </h2>
                <Sparkles className="h-3 w-3 text-gold shrink-0" aria-hidden="true" />
              </div>
              <p className="text-[11px] text-white/85 truncate">
                {activePlan
                  ? `${cityLabel} · Day ${Math.min(dayNumber, activePlan.days.length)} context active`
                  : `${cityLabel} Travel Helper`}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-1.5 shrink-0">
            {activePlan && activePlan.days.length > 1 && (
              <select
                aria-label="Assistant active day"
                value={Math.min(dayNumber, activePlan.days.length)}
                onChange={(e) => setDayNumber(Number(e.target.value))}
                className="rounded-lg border border-white/25 bg-white/15 px-1.5 py-1 text-[11px] font-semibold text-white focus:outline-none cursor-pointer"
              >
                {activePlan.days.map((d) => (
                  <option key={d.day_number} value={d.day_number} className="text-ink bg-surface">
                    Day {d.day_number}
                  </option>
                ))}
              </select>
            )}
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label="Minimize Raahi assistant"
              className="rounded-lg p-1.5 text-white/85 hover:bg-white/15 hover:text-white transition-colors"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </div>

        {/* Chat Feed & Composer */}
        <TripAssistantPanel
          variant="widget"
          plan={activePlan}
          activePlanIdHint={activePlanId}
          cityFallbackId={effectiveCityId}
          activeDayNumber={activePlan ? Math.min(dayNumber, activePlan.days.length) : 1}
          onPlanUpdated={handlePlanChanged}
          onSelectPlace={(p) => setDetailPlace(p)}
          onTurnsCountChange={setTurnsCount}
        />
      </section>

      {/* Persistent Bottom-Right Floating Chatbot Trigger */}
      <button
        ref={fabRef}
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-label={open ? "Close Raahi AI Travel Assistant" : "Open Raahi AI Travel Assistant"}
        aria-expanded={open}
        className={cn(
          "fixed right-4 bottom-[4.75rem] md:right-6 md:bottom-6 z-40 inline-flex items-center gap-2 rounded-full shadow-xl transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-terracotta focus-visible:ring-offset-2",
          open
            ? "bg-indigoDeep text-white h-12 w-12 justify-center"
            : "bg-gradient-to-br from-terracotta to-indigoDeep text-white px-3.5 py-3 sm:px-4 hover:scale-[1.03] active:scale-[0.98]"
        )}
      >
        {open ? (
          <X className="h-5 w-5" aria-hidden="true" />
        ) : (
          <>
            <span className="relative flex h-6 w-6 items-center justify-center rounded-full bg-white/15">
              <MessageCircle className="h-4 w-4" aria-hidden="true" />
              {turnsCount > 0 ? (
                <span className="absolute -top-1.5 -right-1.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-gold px-1 text-[10px] font-bold text-indigoDeep">
                  {Math.min(99, Math.ceil(turnsCount / 2))}
                </span>
              ) : (
                <span
                  className="absolute -top-0.5 -right-0.5 h-2 w-2 rounded-full bg-gold ring-2 ring-terracotta"
                  aria-hidden="true"
                />
              )}
            </span>
            <span className="hidden sm:inline text-xs font-bold tracking-wide">
              Ask Raahi
            </span>
          </>
        )}
      </button>

      {/* Place Detail Preview triggered from Chatbot Suggestions */}
      <PlaceDetailDialog
        place={detailPlace}
        activeDayNumber={activePlan ? Math.min(dayNumber, activePlan.days.length) : 1}
        canAddToItinerary={Boolean(activePlan?.plan_id && !activePlan?.is_read_only)}
        onAddToItinerary={
          activePlan?.plan_id && !activePlan?.is_read_only
            ? async (p) => {
                const updated = await editPlan(activePlan.plan_id!, {
                  action: "add_stop",
                  day_number: Math.min(dayNumber, activePlan.days.length),
                  place_id: p.place_id,
                });
                handlePlanChanged(updated);
                setDetailPlace(null);
              }
            : undefined
        }
        onClose={() => setDetailPlace(null)}
      />
    </>
  );
}
