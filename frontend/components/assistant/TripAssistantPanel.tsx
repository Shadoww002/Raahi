"use client";

import * as React from "react";
import Link from "next/link";
import {
  Bookmark,
  Bot,
  Check,
  Compass,
  Loader2,
  MapPin,
  Navigation,
  Plus,
  RotateCcw,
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
  plan?: TripPlan | null;
  activePlanIdHint?: string | null;
  cityFallbackId?: string;
  activeDayNumber: number;
  variant?: "card" | "widget";
  onPlanUpdated?: (nextPlan: TripPlan) => void;
  onSelectPlace?: (place: Place) => void;
  onTurnsCountChange?: (count: number) => void;
}

const DEFAULT_SUGGESTIONS = [
  "I have two hours free. What can I visit?",
  "Find good vegetarian restaurants nearby",
  "It is raining. What should I do instead?",
  "How much of my budget is remaining?",
  "How do I reach the next attraction?",
  "Which attractions are still pending?",
];

function formatContextTag(raw: string): string {
  if (raw.startsWith("city:")) return raw.slice(5);
  if (raw.startsWith("plan:")) return raw.slice(5);
  if (raw.startsWith("stop:")) return `Near ${raw.slice(5)}`;
  if (raw.startsWith("stay:")) return `Stay: ${raw.slice(5)}`;
  if (raw === "budget:live_ledger") return "Live Budget";
  if (raw === "weather:open-meteo") return "Live Weather";
  if (raw === "location:user_gps") return "GPS";
  return raw;
}

function renderInlineBold(text: string): React.ReactNode {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={i} className="font-semibold">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return <React.Fragment key={i}>{part}</React.Fragment>;
  });
}

function FormattedChatText({ text, isUser }: { text: string; isUser: boolean }) {
  const lines = text
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean);

  if (lines.length <= 1 && !text.includes("**")) {
    return <p className={cn("leading-relaxed", isUser ? "text-white" : "text-ink")}>{text}</p>;
  }

  return (
    <div className={cn("space-y-1.5 leading-relaxed", isUser ? "text-white" : "text-ink")}>
      {lines.map((line, idx) => {
        const isBullet = line.startsWith("• ") || line.startsWith("- ") || line.startsWith("* ");
        if (isBullet) {
          return (
            <div key={idx} className="flex items-start gap-2 pl-0.5 text-xs sm:text-[13px]">
              <span className="mt-[0.42rem] h-1.5 w-1.5 rounded-full bg-terracotta shrink-0" aria-hidden="true" />
              <span className="flex-1 min-w-0">{renderInlineBold(line.slice(2).trim())}</span>
            </div>
          );
        }
        return (
          <p key={idx} className="text-xs sm:text-sm">
            {renderInlineBold(line)}
          </p>
        );
      })}
    </div>
  );
}

export function TripAssistantPanel({
  plan = null,
  activePlanIdHint = null,
  cityFallbackId = "jaipur",
  activeDayNumber,
  variant = "card",
  onPlanUpdated,
  onSelectPlace,
  onTurnsCountChange,
}: TripAssistantPanelProps) {
  const tripCtx = useActiveTrip();
  const effectiveCityId = plan?.city_id || cityFallbackId;
  const storageKey = `raahi_assistant_history_${plan?.plan_id || activePlanIdHint || effectiveCityId}`;
  const messagesEndRef = React.useRef<HTMLDivElement>(null);

  const [turns, setTurns] = React.useState<ChatTurn[]>([]);
  const [input, setInput] = React.useState("");
  const [busy, setBusy] = React.useState(false);
  const [confirmingKey, setConfirmingKey] = React.useState<string | null>(null);
  const [errorMsg, setErrorMsg] = React.useState("");
  const [actionNotice, setActionNotice] = React.useState("");
  const [userCoords, setUserCoords] = React.useState<{ lat: number; lon: number } | null>(null);
  const [locStatus, setLocStatus] = React.useState<string>("");

  React.useEffect(() => {
    onTurnsCountChange?.(turns.length);
  }, [turns.length, onTurnsCountChange]);

  React.useEffect(() => {
    if (variant === "widget") {
      messagesEndRef.current?.scrollIntoView?.({ behavior: "smooth" });
    }
  }, [turns.length, busy, variant]);

  React.useEffect(() => {
    if (typeof window === "undefined") return;
    try {
      const raw = window.sessionStorage.getItem(storageKey);
      if (raw) {
        const parsed = JSON.parse(raw) as ChatTurn[];
        if (Array.isArray(parsed)) setTurns(parsed);
      }
    } catch {
      // Preserve in-memory conversation if storage fails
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
      const previouslyShownIds = Array.from(
        new Set(
          turns.flatMap(
            (t) => t.response?.suggested_places?.map((sp) => sp.place.place_id) ?? []
          )
        )
      ).slice(0, 60);
      const res = await queryTravelAssistant({
        plan_id: plan?.plan_id || null,
        city_id: effectiveCityId,
        day_number: activeDayNumber,
        message: trimmed,
        user_lat: userCoords?.lat ?? null,
        user_lon: userCoords?.lon ?? null,
        history: updatedTurns.slice(-6).map((t) => ({ role: t.role, text: t.text })),
        excluded_place_ids: previouslyShownIds,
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
    if (!plan?.plan_id || plan.is_read_only) return;
    setConfirmingKey(key);
    setErrorMsg("");
    setActionNotice("");
    try {
      if (act.edit_payload) {
        const nextPlan = await editPlan(plan.plan_id, act.edit_payload);
        onPlanUpdated?.(nextPlan);
        setActionNotice(`Applied: ${act.label}`);
      } else if (act.replan_payload) {
        const res = await replanPlanDay(plan.plan_id, act.replan_payload);
        onPlanUpdated?.(res.plan);
        setActionNotice(res.changes_made[0] || `Applied: ${act.label}`);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not apply suggested change.");
    } finally {
      setConfirmingKey(null);
    }
  };

  const handleAddSuggestedPlace = async (sp: AssistantSuggestedPlace) => {
    if (!plan?.plan_id || plan.is_read_only || sp.place.category !== "attraction") return;
    setConfirmingKey(sp.place.place_id);
    setErrorMsg("");
    try {
      const next = await editPlan(plan.plan_id, {
        action: "add_stop",
        day_number: activeDayNumber,
        place_id: sp.place.place_id,
      });
      onPlanUpdated?.(next);
      setActionNotice(`Added '${sp.place.name}' to Day ${activeDayNumber}.`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not add spot within day timing.");
    } finally {
      setConfirmingKey(null);
    }
  };

  const handleClearChat = () => {
    persistTurns([]);
    setErrorMsg("");
    setActionNotice("");
  };

  const isWidget = variant === "widget";

  const chatInner = (
    <div className={cn(isWidget ? "flex flex-col h-full min-h-0" : "space-y-4")}>
      {/* Widget Toolbar Strip (GPS + Clear) */}
      {isWidget && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-borderSubtle bg-canvas/70 px-3.5 py-2 text-[11px] shrink-0">
          <button
            type="button"
            onClick={handleRequestLocation}
            className={cn(
              "inline-flex items-center gap-1 rounded-lg border px-2 py-1 font-medium transition-colors",
              userCoords
                ? "border-verified bg-verified/10 text-verified"
                : "border-borderSubtle bg-surface text-inkMuted hover:text-ink"
            )}
          >
            <Navigation className="h-3 w-3" aria-hidden="true" />
            {userCoords ? "GPS Active" : "Use GPS"}
          </button>
          {turns.length > 0 && (
            <button
              type="button"
              onClick={handleClearChat}
              className="inline-flex items-center gap-1 text-inkMuted hover:text-ink font-medium"
            >
              <RotateCcw className="h-3 w-3" aria-hidden="true" />
              New chat
            </button>
          )}
        </div>
      )}
      {isWidget && locStatus && (
        <p className="px-3.5 pt-1.5 text-[11px] text-inkMuted shrink-0">{locStatus}</p>
      )}

      {/* Scrollable Chat Feed */}
      <div
        className={cn(
          isWidget
            ? "flex-1 min-h-0 overflow-y-auto px-3.5 py-3 space-y-3"
            : "space-y-3"
        )}
      >
        {isWidget && turns.length === 0 && (
          <div className="rounded-2xl rounded-bl-sm border border-borderSubtle bg-mutedSurface/60 p-3 text-xs text-ink space-y-2">
            <div className="flex items-center gap-1.5 font-semibold text-terracotta">
              <Bot className="h-3.5 w-3.5" aria-hidden="true" />
              Padharo! How can I help?
            </div>
            <p className="text-inkMuted leading-relaxed">
              {plan
                ? `Ask about your Day ${activeDayNumber} stops, nearby veg food, weather swaps, remaining budget, or directions.`
                : `Ask about sights, heritage walks, vegetarian spots, or weather in ${effectiveCityId}.`}
            </p>
          </div>
        )}

        {/* Contextual Quick Prompt Chips */}
        {(!isWidget || turns.length === 0) && (
          <div className="flex flex-wrap gap-1.5">
            {DEFAULT_SUGGESTIONS.map((prompt) => (
              <button
                key={prompt}
                type="button"
                disabled={busy}
                onClick={() => void askAssistant(prompt)}
                className="rounded-full border border-borderSubtle bg-canvas px-2.5 py-1 text-[11px] text-inkMuted hover:border-terracotta/50 hover:text-ink transition-colors text-left"
              >
                {prompt}
              </button>
            ))}
          </div>
        )}

        {/* Conversation History */}
        {turns.length > 0 && (
          <div className={cn("space-y-2.5", !isWidget && "max-h-[28rem] overflow-y-auto pr-1")}>
            {turns.map((turn, turnIdx) => (
              <div
                key={turn.id}
                className={cn(
                  "rounded-2xl p-3 text-xs sm:text-sm space-y-2",
                  turn.role === "user"
                    ? "bg-terracotta text-white ml-8 rounded-br-sm"
                    : "bg-canvas border border-borderSubtle mr-4 rounded-bl-sm text-ink"
                )}
              >
                <div
                  className={cn(
                    "flex items-center justify-between gap-2 text-[10px] font-bold uppercase tracking-wider",
                    turn.role === "user" ? "text-white/80" : "text-inkMuted"
                  )}
                >
                  <span>{turn.role === "user" ? "You" : "Raahi Assistant"}</span>
                  {turn.response?.context_used && turn.response.context_used.length > 0 && (
                    <span className="font-normal normal-case truncate max-w-[14rem]">
                      {turn.response.context_used.slice(0, 2).map(formatContextTag).join(" · ")}
                    </span>
                  )}
                </div>

                <FormattedChatText text={turn.text} isUser={turn.role === "user"} />

                {/* Suggested Places */}
                {turn.response?.suggested_places && turn.response.suggested_places.length > 0 && (
                  <div className={cn("grid grid-cols-1 gap-2 pt-1", !isWidget && "sm:grid-cols-2")}>
                    {turn.response.suggested_places.map((sp) => {
                      const saved = tripCtx?.isPlaceSaved(sp.place.place_id) ?? false;
                      return (
                        <div
                          key={sp.place.place_id}
                          className="rounded-xl border border-borderSubtle bg-surface p-2.5 text-xs space-y-1.5 text-ink"
                        >
                          <div className="flex items-start justify-between gap-2">
                            <span className="font-semibold text-ink">{sp.place.name}</span>
                            <Badge variant="gold">{sp.distance_km.toFixed(1)} km</Badge>
                          </div>
                          <p className="text-[11px] text-inkMuted">{sp.reason}</p>
                          <div className="flex flex-wrap items-center gap-1.5 pt-1">
                            {onSelectPlace && (
                              <button
                                type="button"
                                onClick={() => onSelectPlace(sp.place)}
                                className="rounded-lg border border-borderSubtle px-2 py-1 text-[11px] font-semibold text-ink hover:bg-mutedSurface"
                              >
                                Details
                              </button>
                            )}
                            <button
                              type="button"
                              onClick={() => void tripCtx?.toggleSavePlace(sp.place)}
                              className="inline-flex items-center gap-1 rounded-lg border border-borderSubtle px-2 py-1 text-[11px] font-semibold text-ink hover:bg-mutedSurface"
                            >
                              <Bookmark className="h-3 w-3" aria-hidden="true" />
                              {saved ? "Saved" : "Save"}
                            </button>
                            {plan && !plan.is_read_only && plan.plan_id && sp.place.category === "attraction" && (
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
                      if ((act.edit_payload || act.replan_payload) && plan && !plan.is_read_only && plan.plan_id) {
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

                {/* Clickable Contextual Follow-Up Chips on Latest Assistant Reply */}
                {turn.role === "assistant" &&
                  turnIdx === turns.length - 1 &&
                  turn.response?.follow_up_prompts &&
                  turn.response.follow_up_prompts.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {turn.response.follow_up_prompts.slice(0, 3).map((fp) => (
                        <button
                          key={fp}
                          type="button"
                          disabled={busy}
                          onClick={() => void askAssistant(fp)}
                          className="rounded-full border border-borderSubtle bg-surface px-2.5 py-0.5 text-[11px] text-inkMuted hover:border-terracotta/50 hover:text-ink transition-colors"
                        >
                          {fp}
                        </button>
                      ))}
                    </div>
                  )}
              </div>
            ))}
          </div>
        )}

        {busy && (
          <div className="flex items-center gap-2 text-xs text-inkMuted px-2">
            <Loader2 className="h-3.5 w-3.5 animate-spin text-terracotta" aria-hidden="true" />
            Checking your itinerary, opening hours, weather &amp; budget...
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
        <div ref={messagesEndRef} />
      </div>

      {/* Input Composer */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void askAssistant(input);
        }}
        className={cn(
          "flex gap-2 shrink-0",
          isWidget
            ? "border-t border-borderSubtle bg-surface p-3"
            : "flex-col sm:flex-row"
        )}
      >
        <input
          type="text"
          aria-label="Ask Raahi trip assistant"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={
            isWidget
              ? "Ask about free time, veg food, rain, budget..."
              : "Ask e.g. 'I have 2 hours free', 'Veg cafes nearby', or 'How much budget is left?'"
          }
          className="flex-1 min-w-0 rounded-xl border border-borderSubtle bg-canvas px-3 py-2 text-sm text-ink placeholder:text-inkMuted/70 focus:border-terracotta focus:outline-none"
        />
        <Button type="submit" size="sm" isLoading={busy} className="shrink-0">
          <Send className="h-3.5 w-3.5" aria-hidden="true" />
          <span className={cn(isWidget && "sr-only sm:not-sr-only")}>Ask</span>
        </Button>
      </form>
    </div>
  );

  if (isWidget) {
    return chatInner;
  }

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

      <CardContent>{chatInner}</CardContent>
    </Card>
  );
}
