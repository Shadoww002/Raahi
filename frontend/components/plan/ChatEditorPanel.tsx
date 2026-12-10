"use client";

import * as React from "react";
import { Check, Eye, RefreshCw, Send, Sparkles, Undo2, X } from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { chatEditPlan, editPlan, undoPlan } from "@/lib/api";
import type { PlanChangeDiff, TripPlan } from "@/lib/types";

interface ChatEditorPanelProps {
  plan: TripPlan;
  activeDayNumber: number;
  onPlanUpdated: (nextPlan: TripPlan) => void;
}

const EXAMPLE_EDITS = [
  "Keep the first two stops unchanged",
  "Make tomorrow less tiring",
  "Add a sunset viewpoint",
  "Reduce travel time",
  "Adapt Day 1 for rain",
];

export function ChatEditorPanel({
  plan,
  activeDayNumber,
  onPlanUpdated,
}: ChatEditorPanelProps) {
  const [message, setMessage] = React.useState("");
  const [previewFirst, setPreviewFirst] = React.useState(true);
  const [pendingMessage, setPendingMessage] = React.useState<string>("");
  const [previewDiff, setPreviewDiff] = React.useState<PlanChangeDiff | null>(null);
  const [busy, setBusy] = React.useState(false);
  const [statusMsg, setStatusMsg] = React.useState<string>("");
  const [errorMsg, setErrorMsg] = React.useState<string>("");

  if (!plan.plan_id || plan.is_read_only) return null;

  const handleChatSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const text = message.trim();
    if (!text) return;
    setBusy(true);
    setErrorMsg("");
    setStatusMsg("");
    setPreviewDiff(null);
    try {
      const res = await chatEditPlan(plan.plan_id, text, {
        activeDayNumber,
        previewOnly: previewFirst,
      });
      if (res.pending_confirmation && res.preview_diff) {
        setPreviewDiff(res.preview_diff);
        setPendingMessage(text);
        setStatusMsg(res.assistant_summary);
      } else {
        onPlanUpdated(res.plan);
        setStatusMsg(res.assistant_summary);
        setMessage("");
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not apply edit request.");
    } finally {
      setBusy(false);
    }
  };

  const handleAcceptPreview = async () => {
    if (!pendingMessage) return;
    setBusy(true);
    setErrorMsg("");
    try {
      const res = await chatEditPlan(plan.plan_id, pendingMessage, {
        activeDayNumber,
        previewOnly: false,
      });
      onPlanUpdated(res.plan);
      setStatusMsg(res.assistant_summary);
      setPreviewDiff(null);
      setPendingMessage("");
      setMessage("");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not apply confirmed change.");
    } finally {
      setBusy(false);
    }
  };

  const handleRejectPreview = () => {
    setPreviewDiff(null);
    setPendingMessage("");
    setStatusMsg("Preview discarded — your itinerary remains unchanged.");
  };

  const handleRegenUnlocked = async () => {
    setBusy(true);
    setErrorMsg("");
    setStatusMsg("");
    setPreviewDiff(null);
    try {
      const next = await editPlan(plan.plan_id, {
        action: "regenerate_unlocked",
        day_number: activeDayNumber,
      });
      onPlanUpdated(next);
      setStatusMsg(`Refreshed unlocked stops on Day ${activeDayNumber} while keeping locked picks.`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not refresh unlocked stops.");
    } finally {
      setBusy(false);
    }
  };

  const handleUndo = async () => {
    setBusy(true);
    setErrorMsg("");
    setPreviewDiff(null);
    try {
      const prev = await undoPlan(plan.plan_id);
      onPlanUpdated(prev);
      setStatusMsg("Restored your previous itinerary version.");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Nothing earlier to undo.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card className="border-terracotta/25 bg-surface">
      <CardContent className="p-4 sm:p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-terracotta" aria-hidden="true" />
            <span className="text-xs font-bold uppercase tracking-wider text-ink">
              Edit Itinerary With Plain English (Keeps Locked Stops)
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <label className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-canvas px-2.5 py-1 text-xs text-ink cursor-pointer">
              <input
                type="checkbox"
                checked={previewFirst}
                onChange={(e) => setPreviewFirst(e.target.checked)}
                className="h-3.5 w-3.5 accent-terracotta rounded"
              />
              <Eye className="h-3 w-3 text-indigo" aria-hidden="true" />
              Preview first
            </label>
            <Button
              type="button"
              size="sm"
              variant="outline"
              disabled={busy}
              onClick={() => void handleRegenUnlocked()}
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Refresh Day {activeDayNumber} (Keep Locked)
            </Button>
            {plan.can_undo && (
              <Button
                type="button"
                size="sm"
                variant="ghost"
                disabled={busy}
                onClick={() => void handleUndo()}
              >
                <Undo2 className="h-3.5 w-3.5" aria-hidden="true" />
                Undo Last Edit
              </Button>
            )}
          </div>
        </div>

        <form onSubmit={(e) => void handleChatSubmit(e)} className="flex flex-col sm:flex-row gap-2">
          <input
            type="text"
            aria-label="Ask Raahi to modify your itinerary"
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            placeholder="e.g. Make tomorrow less tiring, keep first two stops, add a sunset viewpoint..."
            className="flex-1 min-w-0 rounded-xl border border-borderSubtle bg-canvas px-3.5 py-2 text-sm text-ink placeholder:text-inkMuted/70 focus:border-terracotta focus:outline-none"
          />
          <Button type="submit" size="sm" isLoading={busy} className="shrink-0">
            <Send className="h-3.5 w-3.5" aria-hidden="true" />
            Apply Edit
          </Button>
        </form>

        <div className="flex flex-wrap gap-1.5">
          {EXAMPLE_EDITS.map((ex) => (
            <button
              key={ex}
              type="button"
              onClick={() => setMessage(ex)}
              className="rounded-full border border-borderSubtle bg-mutedSurface/60 px-2.5 py-1 text-[11px] text-inkMuted hover:text-ink transition-colors text-left"
            >
              &ldquo;{ex}&rdquo;
            </button>
          ))}
        </div>

        {/* Change Preview Confirmation Box (§4D) */}
        {previewDiff && (
          <div className="rounded-2xl border border-indigo/35 bg-indigo/5 p-3.5 space-y-2.5 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-bold text-ink">Proposed Changes Preview</span>
              <div className="flex flex-wrap gap-1.5">
                {previewDiff.travel_time_delta_min !== 0 && (
                  <Badge variant={previewDiff.travel_time_delta_min < 0 ? "verified" : "estimate"}>
                    Travel {previewDiff.travel_time_delta_min > 0 ? `+${previewDiff.travel_time_delta_min}` : previewDiff.travel_time_delta_min} min
                  </Badge>
                )}
                {previewDiff.cost_delta_inr !== 0 && (
                  <Badge variant="default">
                    Est. Cost {previewDiff.cost_delta_inr > 0 ? `+₹${previewDiff.cost_delta_inr}` : `-₹${Math.abs(previewDiff.cost_delta_inr)}`}
                  </Badge>
                )}
              </div>
            </div>
            <ul className="list-disc pl-4 space-y-1 text-inkMuted">
              {previewDiff.changes_summary.map((line, idx) => (
                <li key={idx} className="text-ink">{line}</li>
              ))}
            </ul>
            <div className="flex flex-wrap items-center gap-2 pt-1">
              <Button type="button" size="sm" isLoading={busy} onClick={() => void handleAcceptPreview()}>
                <Check className="h-3.5 w-3.5" aria-hidden="true" />
                Accept &amp; Save
              </Button>
              <Button type="button" size="sm" variant="outline" disabled={busy} onClick={handleRejectPreview}>
                <X className="h-3.5 w-3.5" aria-hidden="true" />
                Reject
              </Button>
            </div>
          </div>
        )}

        {statusMsg && !previewDiff && (
          <div role="status" className="rounded-xl bg-verified/10 border border-verified/30 px-3 py-2 text-xs text-ink">
            {statusMsg}
          </div>
        )}
        {errorMsg && (
          <div role="alert" className="rounded-xl bg-danger/10 border border-danger/30 px-3 py-2 text-xs text-danger">
            {errorMsg}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
