"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Bookmark,
  CalendarDays,
  CheckCircle2,
  Copy,
  Download,
  Map as MapIcon,
  Share2,
  ShieldAlert,
  Sparkles,
  TrainFront,
  Wallet,
} from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import { sharePlan } from "@/lib/api";
import { useActiveTrip } from "@/lib/tripContext";
import type { TripPlan } from "@/lib/types";
import { cn } from "@/lib/utils";

const TRIP_SECTIONS = [
  { href: "/plan", label: "Trip Workspace", icon: CalendarDays },
  { href: "/map", label: "Route Map", icon: MapIcon },
  { href: "/explore", label: "Explore Places", icon: Sparkles },
  { href: "/transport", label: "Transport", icon: TrainFront },
  { href: "/budget", label: "Budget", icon: Wallet },
  { href: "/safety", label: "Safety & Scams", icon: ShieldAlert },
];

export function TripWorkspaceBar({ plan }: { plan?: TripPlan | null }) {
  const pathname = usePathname();
  const tripCtx = useActiveTrip();
  const [shareMsg, setShareMsg] = React.useState<string>("");
  const [offlineMsg, setOfflineMsg] = React.useState<string>("");
  const [busyOffline, setBusyOffline] = React.useState(false);

  const handleShare = async () => {
    if (!plan?.plan_id) return;
    try {
      const res = await sharePlan(plan.plan_id);
      const url = `${window.location.origin}/plan?share=${encodeURIComponent(res.share_token)}`;
      await navigator.clipboard?.writeText(url).catch(() => {});
      setShareMsg("Read-only share link copied!");
      window.setTimeout(() => setShareMsg(""), 3500);
    } catch {
      setShareMsg("Save trip first to share.");
      window.setTimeout(() => setShareMsg(""), 3000);
    }
  };

  const handleDownloadOffline = async () => {
    if (!plan || !tripCtx) return;
    setBusyOffline(true);
    try {
      await tripCtx.downloadTripOffline(plan);
      setOfflineMsg("Saved for offline travel!");
      window.setTimeout(() => setOfflineMsg(""), 3500);
    } catch {
      setOfflineMsg("Offline save unavailable");
    } finally {
      setBusyOffline(false);
    }
  };

  return (
    <div className="rounded-2xl border border-borderSubtle bg-surface/90 p-2.5 sm:px-3.5 shadow-sm space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 overflow-x-auto pb-0.5 min-w-0">
          {TRIP_SECTIONS.map((sec) => {
            const Icon = sec.icon;
            const active = pathname === sec.href;
            return (
              <Link
                key={sec.href}
                href={sec.href}
                className={cn(
                  "inline-flex shrink-0 items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold transition-colors",
                  active
                    ? "bg-terracotta text-white shadow-sm"
                    : "bg-mutedSurface/60 text-inkMuted hover:bg-mutedSurface hover:text-ink"
                )}
              >
                <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                <span>{sec.label}</span>
              </Link>
            );
          })}
        </div>

        {plan && (
          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => {
                if (typeof window !== "undefined") {
                  window.dispatchEvent(new CustomEvent("raahi-open-assistant"));
                }
              }}
              className="inline-flex items-center gap-1 rounded-xl border border-indigo/30 bg-indigo/5 px-2.5 py-1.5 text-xs font-semibold text-indigo hover:bg-indigo/10 transition-colors"
            >
              <Sparkles className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
              AI Helper
            </button>
            {tripCtx && (
              <Link
                href="/plan#saved-places"
                className="inline-flex items-center gap-1 rounded-xl border border-borderSubtle bg-canvas px-2.5 py-1.5 text-xs font-semibold text-ink hover:border-terracotta/50 transition-colors"
              >
                <Bookmark className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
                Saved ({tripCtx.savedPlaces.length})
              </Link>
            )}
            {plan.is_read_only && (
              <Badge variant="indigo">Read-Only Shared View</Badge>
            )}
            {plan.plan_id && !plan.is_read_only && (
              <button
                type="button"
                onClick={() => void handleShare()}
                className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-canvas px-2.5 py-1.5 text-xs font-semibold text-ink hover:border-terracotta/50 transition-colors"
              >
                {shareMsg ? <Copy className="h-3.5 w-3.5 text-verified" /> : <Share2 className="h-3.5 w-3.5 text-terracotta" />}
                <span>{shareMsg || "Share Read-Only"}</span>
              </button>
            )}
            <button
              type="button"
              disabled={busyOffline}
              onClick={() => void handleDownloadOffline()}
              className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-canvas px-2.5 py-1.5 text-xs font-semibold text-ink hover:border-verified/60 transition-colors"
            >
              {tripCtx?.offlineBundle?.plan_id === plan.plan_id || offlineMsg ? (
                <CheckCircle2 className="h-3.5 w-3.5 text-verified" aria-hidden="true" />
              ) : (
                <Download className="h-3.5 w-3.5 text-indigo" aria-hidden="true" />
              )}
              <span>
                {busyOffline
                  ? "Saving..."
                  : offlineMsg ||
                    (tripCtx?.offlineBundle?.plan_id === plan.plan_id
                      ? "Offline Saved"
                      : "Download Offline")}
              </span>
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
