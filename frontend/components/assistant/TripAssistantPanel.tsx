"use client";

import * as React from "react";
import Link from "next/link";
import {
  Bookmark,
  Check,
  Compass,
  Loader2,
  MapPin,
  Navigation,
  Plus,
  Send,
  Sparkles,
} from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { editPlan, queryTravelAssistant, replanPlanDay } from "@/lib/api";
import { useActiveTrip } from "@/lib/tripContext";
import type {
  AssistantActionSuggestion,
  AssistantQueryResponse,
  AssistantSuggestedPlace,
  Place,
  TripPlan,
} from "@/lib/types";
import { cn } from "@/lib/utils";

interface ChatTurn {
  id: string;
  role: "user" | "assistant";
  text: string;
  response?: AssistantQueryResponse;
}

interface TripAssistantPanelProps {
  plan: TripPlan;
  activeDayNumber: number;
  onPlanUpdated: (nextPlan: TripPlan) => void;
  onSelectPlace: (place: Place) => void;
}

const DEFAULT_SUGGESTIONS = [
  "I have two hours free. What can I visit?",
  "Find good vegetarian restaurants nearby",
  "It is raining. What should I do instead?",
  "How much of my budget is remaining?",
  "How do I reach the next attraction?",
  "Which attractions are still pending?",
];

export function TripAssistantPanel({
  plan,
  activeDayNumber,
  onPlanUpdated,
  onSelectPlace,
}: TripAssistantPanelProps) {
  const tripCtx = useActiveTrip();
  const storageKey = `raahi_assistant_history_${plan.plan_id || plan.city_id}`;

  const [turns, setTurns] = React.useState<ChatTurn[]>([]);
  const [input, setInput] = React.useState("");
  const [busy, setBusy] = React.useState(false);
  const [confirmingKey, setConfirmingKey] = React.useState<string | null>(null);
  const [errorMsg, setErrorMsg] = React.useState("");
  const [actionNotice, setActionNotice] = React.useState("");
  const [userCoords, setUserCoords] = React.useState<{ lat: number; lon: number } | null>(null);
  const [locStatus, setLocStatus] = React.useState<string>("");

  React.useEffect(() => {
    if (typeof window === "undefined") return;
    try {
      const raw = window.sessionStorage.getItem(storageKey);
      if (raw) {
        const parsed = JSON.parse(raw) as ChatTurn[];
        if (Array.isArray(parsed)) setTurns(parsed);
      } else {
        setTurns([]);
      }
    } catch {
      setTurns([]);
    }
  }, [storageKey]);

  const persistTurns = React.useCallback(
    (next: ChatTurn[]) => {
      setTurns(next);
      if (typeof window !== "undefined") {
        try {
          window.sessionStorage.setItem(storageKey, JSON.stringify(next.slice(-12)));
        } catch {
          // Ignore storage limit errors
        }
      }
    },
    [storageKey]
  );

  const handleRequestLocation = () => {
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      setLocStatus("Location unavailable in this browser; using your itinerary anchor.");
      return;
    }
    setLocStatus("Requesting permission...");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setUserCoords({ lat: pos.coords.latitude, lon: pos.coords.longitude });
        setLocStatus("GPS location active for nearby recommendations.");
      },
      () => {
        setUserCoords(null);
        setLocStatus("Location permission declined — using your next scheduled stop as anchor.");
      },
      { timeout: 6000 }
    );
  };

  const askAssistant = async (promptText: string) => {
    const trimmed = promptText.trim();
    if (!trimmed || busy) return;
    setErrorMsg("");
    setActionNotice("");
    const userTurn: ChatTurn = { id: `u_${Date.now()}`, role: "user", text: trimmed };
    const updatedTurns = [...turns, userTurn];
    persistTurns(updatedTurns);
    setInput("");
    setBusy(true);

    try {
      const res = await queryTravelAssistant({
        plan_id: plan.plan_id || null,
        city_id: plan.city_id,
        day_number: activeDayNumber,
        message: trimmed,
        user_lat: userCoords?.lat ?? null,
        user_lon: userCoords?.lon ?? null,
        history: updatedTurns.slice(-6).map((t) => ({ role: t.role, text: t.text })),
      });
      const asstTurn: ChatTurn = {
        id: `a_${Date.now()}`,
        role: "assistant",
        text: res.answer,
        response: res,
      };
      persistTurns([...updatedTurns, asstTurn]);
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Could not reach assistant right now. Try again."
      );
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmAction = async (act: AssistantActionSuggestion, key: string) => {
    if (!plan.plan_id || plan.is_read_only) return;
    setConfirmingKey(key);
    setErrorMsg("");
    setActionNotice("");
    try {
      if (act.edit_payload) {
        const nextPlan = await editPlan(plan.plan_id, act.edit_payload);
        onPlanUpdated(nextPlan);
        setActionNotice(`Applied: ${act.label}`);
      } else if (act.replan_payload) {
        const res = await replanPlanDay(plan.plan_id, act.replan_payload);
        onPlanUpdated(res.plan);
        setActionNotice(res.changes_made[0] || `Applied: ${act.label}`);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not apply suggested change.");
    } finally {
      setConfirmingKey(null);
    }
  };

  const handleAddSuggestedPlace = async (sp: AssistantSuggestedPlace) => {
    if (!plan.plan_id || plan.is_read_only || sp.place.category !== "attraction") return;
    setConfirmingKey(sp.place.place_id);
    setErrorMsg("");
    try {
      const next = await editPlan(plan.plan_id, {
        action: "add_stop",
        day_number: activeDayNumber,
        place_id: sp.place.place_id,
      });
      onPlanUpdated(next);
      setActionNotice(`Added '${sp.place.name}' to Day ${activeDayNumber}.`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not add spot within day timing.");
    } finally {
      setConfirmingKey(null);
    }
  };

  return (
    <Card className="border-indigo/30 bg-surface">
      <CardHeader className="pb-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle className="flex items-center gap-2 text-lg">
              <Sparkles className="h-4 w-4 text-terracotta" aria-hidden="true" />
              In-Trip AI Travel Helper
            </CardTitle>
            <CardDescription>
              Ask about free time nearby, vegetarian spots, rain swaps, remaining budget, or what&apos;s next on Day {activeDayNumber}.
            </CardDescription>
          </div>
          <button
            type="button"
            onClick={handleRequestLocation}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-semibold transition-colors",
              userCoords
                ? "border-verified bg-verified/10 text-verified"
                : "border-borderSubtle bg-canvas text-inkMuted hover:text-ink"
            )}
          >
            <Navigation className="h-3.5 w-3.5" aria-hidden="true" />
            {userCoords ? "GPS Active" : "Use My Location (Optional)"}
          </button>
        </div>
        {locStatus && <p className="text-[11px] text-inkMuted mt-1">{locStatus}</p>}
      </CardHeader>

      <CardContent className="space-y-4">
        {/* Contextual Quick Prompt Chips */}
        <div className="flex flex-wrap gap-1.5">
          {DEFAULT_SUGGESTIONS.map((prompt) => (
            <button
              key={prompt}
              type="button"
              disabled={busy}
              onClick={() => void askAssistant(prompt)}
              className="rounded-full border border-borderSubtle bg-canvas px-3 py-1 text-xs text-inkMuted hover:border-terracotta/50 hover:text-ink transition-colors text-left"
            >
              {prompt}
            </button>
          ))}
        </div>

        {/* Conversation History */}
        {turns.length > 0 && (
          <div className="space-y-3 max-h-[28rem] overflow-y-auto pr-1">
            {turns.map((turn) => (
              <div
                key={turn.id}
                className={cn(
                  "rounded-2xl p-3.5 text-sm space-y-2.5",
                  turn.role === "user"
                    ? "bg-terracotta/10 border border-terracotta/25 ml-6"
                    : "bg-canvas border border-borderSubtle mr-2"
                )}
              >
                <div className="flex items-center justify-between gap-2 text-[11px] font-bold uppercase tracking-wider text-inkMuted">
                  <span>{turn.role === "user" ? "You" : "Raahi Assistant"}</span>
                  {turn.response?.context_used && turn.response.context_used.length > 0 && (
                    <span className="font-normal normal-case">
                      Using {turn.response.context_used.slice(0, 3).join(" · ")}
                    </span>
                  )}
                </div>

                <p className="text-ink leading-relaxed">{turn.text}</p>

                {/* Suggested Places */}
                {turn.response?.suggested_places && turn.response.suggested_places.length > 0 && (
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 pt-1">
                    {turn.response.suggested_places.map((sp) => {
                      const saved = tripCtx?.isPlaceSaved(sp.place.place_id) ?? false;
                      return (
                        <div
                          key={sp.place.place_id}
                          className="rounded-xl border border-borderSubtle bg-surface p-2.5 text-xs space-y-1.5"
                        >
                          <div className="flex items-start justify-between gap-2">
                            <span className="font-semibold text-ink">{sp.place.name}</span>
                            <Badge variant="gold">{sp.distance_km.toFixed(1)} km</Badge>
                          </div>
                          <p className="text-[11px] text-inkMuted">{sp.reason}</p>
                          <div className="flex flex-wrap items-center gap-1.5 pt-1">
                            <button
                              type="button"
                              onClick={() => onSelectPlace(sp.place)}
                              className="rounded-lg border border-borderSubtle px-2 py-1 text-[11px] font-semibold text-ink hover:bg-mutedSurface"
                            >
                              Details
                            </button>
                            <button
                              type="button"
                              onClick={() => void tripCtx?.toggleSavePlace(sp.place)}
                              className="inline-flex items-center gap-1 rounded-lg border border-borderSubtle px-2 py-1 text-[11px] font-semibold text-ink hover:bg-mutedSurface"
                            >
                              <Bookmark className="h-3 w-3" aria-hidden="true" />
                              {saved ? "Saved" : "Save"}
                            </button>
                            {!plan.is_read_only && plan.plan_id && sp.place.category === "attraction" && (
                              <button
                                type="button"
                                disabled={confirmingKey !== null}
                                onClick={() => void handleAddSuggestedPlace(sp)}
                                className="inline-flex items-center gap-1 rounded-lg bg-terracotta/15 px-2 py-1 text-[11px] font-semibold text-terracotta hover:bg-terracotta/25"
                              >
                                <Plus className="h-3 w-3" aria-hidden="true" />
                                Add to Day {activeDayNumber}
                              </button>
                            )}
                            <Link
                              href="/map"
                              className="inline-flex items-center gap-1 text-[11px] font-semibold text-terracotta hover:underline ml-auto"
                            >
                              <MapPin className="h-3 w-3" aria-hidden="true" />
                              Map
                            </Link>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}

                {/* Action Buttons / Confirmations */}
                {turn.response?.proposed_actions && turn.response.proposed_actions.length > 0 && (
                  <div className="flex flex-wrap gap-2 pt-1">
                    {turn.response.proposed_actions.map((act, idx) => {
                      const key = `${turn.id}_act_${idx}`;
                      if (act.action_type === "view_map") {
                        return (
                          <Link
                            key={key}
                            href="/map"
                            className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-surface px-3 py-1.5 text-xs font-semibold text-ink hover:border-terracotta/50"
                          >
                            <Compass className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
                            {act.label}
                          </Link>
                        );
                      }
                      if (act.action_type === "open_budget") {
                        return (
                          <Link
                            key={key}
                            href="/budget"
                            className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-surface px-3 py-1.5 text-xs font-semibold text-ink hover:border-terracotta/50"
                          >
                            {act.label}
                          </Link>
                        );
                      }
                      if ((act.edit_payload || act.replan_payload) && !plan.is_read_only && plan.plan_id) {
                        return (
                          <Button
                            key={key}
                            type="button"
                            size="sm"
                            isLoading={confirmingKey === key}
                            onClick={() => void handleConfirmAction(act, key)}
                          >
                            <Check className="h-3.5 w-3.5" aria-hidden="true" />
                            {act.requires_confirmation ? `Confirm: ${act.label}` : act.label}
                          </Button>
                        );
                      }
                      return null;
                    })}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}

        {busy && (
          <div className="flex items-center gap-2 text-xs text-inkMuted px-2">
            <Loader2 className="h-3.5 w-3.5 animate-spin text-terracotta" aria-hidden="true" />
            Checking your itinerary, opening hours, and remaining budget...
          </div>
        )}

        {actionNotice && (
          <div role="status" className="rounded-xl border border-verified/35 bg-verified/10 px-3 py-2 text-xs text-ink">
            {actionNotice}
          </div>
        )}
        {errorMsg && (
          <div role="alert" className="rounded-xl border border-danger/35 bg-danger/10 px-3 py-2 text-xs text-danger">
            {errorMsg}
          </div>
        )}

        <form
          onSubmit={(e) => {
            e.preventDefault();
            void askAssistant(input);
          }}
          className="flex flex-col sm:flex-row gap-2"
        >
          <input
            type="text"
            aria-label="Ask Raahi trip assistant"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask e.g. 'I have 2 hours free', 'Veg cafes nearby', or 'How much budget is left?'"
            className="flex-1 min-w-0 rounded-xl border border-borderSubtle bg-canvas px-3.5 py-2 text-sm text-ink placeholder:text-inkMuted/70 focus:border-terracotta focus:outline-none"
          />
          <Button type="submit" size="sm" isLoading={busy} className="shrink-0">
            <Send className="h-3.5 w-3.5" aria-hidden="true" />
            Ask Helper
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
