"use client";

import * as React from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowLeft,
  BedDouble,
  CalendarDays,
  CheckCircle2,
  Landmark,
  Map as MapIcon,
  Plus,
  Receipt,
  ShieldAlert,
  TrainFront,
  Trash2,
  Utensils,
  Wallet,
} from "lucide-react";

import { BudgetDonutChart } from "@/components/budget/BudgetDonutChart";
import { TripWorkspaceBar } from "@/components/trip/TripWorkspaceBar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Card";
import { FadeInUp } from "@/components/ui/MotionPrimitives";
import { SkeletonGrid } from "@/components/ui/SkeletonCard";
import {
  deleteExpense,
  fetchBudgetSummary,
  fetchLatestPlanForProfile,
  fetchPlanById,
  fetchTransportOrigins,
  generatePlan,
  getProfile,
  rankTransportOptions,
  recordExpense,
} from "@/lib/api";
import {
  PLAN_STORAGE_KEY,
  getCityLabel,
  isPlanStaleForProfile,
  useActiveCityId,
  useCityCatalog,
} from "@/lib/city";
import {
  flushOfflineExpenseQueue,
  getOfflineTripBundle,
  getQueuedOfflineExpenses,
  queueOfflineExpense,
  type QueuedOfflineExpense,
} from "@/lib/tripContext";
import type {
  BudgetCategory,
  BudgetStatus,
  BudgetSummaryResponse,
  ScoredTransportOption,
  TransportOriginSummary,
  TripPlan,
} from "@/lib/types";
import { cn, formatInr } from "@/lib/utils";

const STORAGE_KEY = "raahi_active_profile_id";
const BUFFER_PRESETS = [0.0, 0.05, 0.1, 0.15, 0.2] as const;

const CATEGORY_META: Record<
  BudgetCategory,
  {
    shortLabel: string;
    icon: React.ComponentType<{ className?: string }>;
    badgeVariant: "indigo" | "gold" | "terracotta" | "default";
  }
> = {
  stay: { shortLabel: "Stay", icon: BedDouble, badgeVariant: "indigo" },
  food: { shortLabel: "Food", icon: Utensils, badgeVariant: "gold" },
  transport: { shortLabel: "Transport", icon: TrainFront, badgeVariant: "terracotta" },
  entry: { shortLabel: "Entry Fees", icon: Landmark, badgeVariant: "default" },
  buffer: { shortLabel: "Buffer / Misc", icon: ShieldAlert, badgeVariant: "default" },
};

function statusBadgeMeta(status: BudgetStatus): {
  label: string;
  variant: "verified" | "estimate" | "danger";
  barClass: string;
} {
  if (status === "over_budget") {
    return { label: "Over Planned", variant: "danger", barClass: "bg-danger" };
  }
  if (status === "near_limit") {
    return { label: "Near Limit (≥85%)", variant: "estimate", barClass: "bg-gold" };
  }
  return { label: "On Track", variant: "verified", barClass: "bg-verified" };
}

interface QuickStopChip {
  dayNumber: number;
  category: BudgetCategory;
  title: string;
  amount: number;
}

export interface InitialExpenseDraft {
  dayNumber?: number;
  category?: BudgetCategory;
  title?: string;
  amountInr?: number;
}

export function BudgetView({
  initialPlanId,
  initialExpenseDraft,
}: {
  initialPlanId?: string;
  initialExpenseDraft?: InitialExpenseDraft;
}) {
  const cities = useCityCatalog();
  const [activeCityId] = useActiveCityId();
  const [plan, setPlan] = React.useState<TripPlan | null>(null);
  const [budget, setBudget] = React.useState<BudgetSummaryResponse | null>(null);
  const [bufferPct, setBufferPct] = React.useState<number>(0.1);

  const resolvedCityId = (initialPlanId && plan ? plan.city_id : plan?.city_id || activeCityId || "jaipur");
  const cityLabel = getCityLabel(resolvedCityId, cities);

  const [origins, setOrigins] = React.useState<TransportOriginSummary[]>([]);
  const [selectedOriginId, setSelectedOriginId] = React.useState<string>("");
  const [originOptions, setOriginOptions] = React.useState<ScoredTransportOption[]>([]);
  const [selectedTransportId, setSelectedTransportId] = React.useState<string>("");

  const [dayNumber, setDayNumber] = React.useState<number>(
    initialExpenseDraft?.dayNumber ?? 1
  );
  const [category, setCategory] = React.useState<BudgetCategory>(
    initialExpenseDraft?.category ?? "food"
  );
  const [title, setTitle] = React.useState<string>(initialExpenseDraft?.title ?? "");
  const [amountInput, setAmountInput] = React.useState<string>(
    initialExpenseDraft?.amountInr !== undefined ? String(initialExpenseDraft.amountInr) : ""
  );
  const [note, setNote] = React.useState<string>("");
  const [prefilledNotice, setPrefilledNotice] = React.useState<boolean>(
    Boolean(initialExpenseDraft?.title)
  );

  const [isLoading, setIsLoading] = React.useState<boolean>(true);
  const [isSubmitting, setIsSubmitting] = React.useState<boolean>(false);
  const [deletingId, setDeletingId] = React.useState<string | null>(null);
  const [errorMsg, setErrorMsg] = React.useState<string | null>(null);
  const [queuedOffline, setQueuedOffline] = React.useState<QueuedOfflineExpense[]>([]);
  const [syncNotice, setSyncNotice] = React.useState<string>("");

  const refreshQueued = React.useCallback((pid?: string) => {
    setQueuedOffline(getQueuedOfflineExpenses(pid));
  }, []);

  const reloadSummary = React.useCallback(
    async (
      targetPlanId: string,
      nextBuffer: number,
      originId: string,
      transportOptionId: string
    ) => {
      const summary = await fetchBudgetSummary(targetPlanId, {
        bufferPct: nextBuffer,
        originId: originId || null,
        transportOptionId: transportOptionId || null,
      });
      setBudget(summary);
    },
    []
  );

  React.useEffect(() => {
    let active = true;
    const bootstrap = async () => {
      setIsLoading(true);
      setErrorMsg(null);
      try {
        let resolvedPlan: TripPlan | null = null;
        if (initialPlanId) {
          resolvedPlan = await fetchPlanById(initialPlanId);
        } else {
          const savedProfileId =
            typeof window !== "undefined" ? window.localStorage.getItem(STORAGE_KEY) : null;
          let profCity = "";
          let loadedProfile = null;
          if (savedProfileId) {
            try {
              loadedProfile = await getProfile(savedProfileId);
              profCity = loadedProfile.city_id;
              if (profCity === activeCityId) {
                const existing = await fetchLatestPlanForProfile(savedProfileId);
                if (!isPlanStaleForProfile(existing, loadedProfile)) {
                  resolvedPlan = existing;
                }
              }
            } catch {
              resolvedPlan = null;
            }
          }
          if (!resolvedPlan) {
            resolvedPlan = await generatePlan({
              city_id: activeCityId,
              profile_id:
                loadedProfile && loadedProfile.city_id === activeCityId
                  ? savedProfileId
                  : null,
              profile:
                loadedProfile && loadedProfile.city_id !== activeCityId
                  ? { ...loadedProfile, city_id: activeCityId }
                  : null,
              use_osrm: false,
            });
          }
        }

        if (!active || !resolvedPlan) return;
        setPlan(resolvedPlan);

        fetchTransportOrigins(resolvedPlan.city_id || activeCityId)
          .then((res) => {
            if (active) setOrigins(res.origins);
          })
          .catch(() => {
            // Optional M5 selector stays hidden if origins endpoint unavailable
          });

        setDayNumber((prev) =>
          initialExpenseDraft?.dayNumber
            ? Math.min(resolvedPlan.days.length, Math.max(1, initialExpenseDraft.dayNumber))
            : resolvedPlan.days[0]?.day_number ?? prev
        );
        refreshQueued(resolvedPlan.plan_id);
        await reloadSummary(resolvedPlan.plan_id, 0.1, "", "");
      } catch (err) {
        if (!active) return;
        const fallbackPlanId =
          initialPlanId ||
          (typeof window !== "undefined" ? window.localStorage.getItem(PLAN_STORAGE_KEY) : null);
        const offline = fallbackPlanId ? getOfflineTripBundle(fallbackPlanId) : null;
        if (offline?.plan && offline?.budget) {
          setPlan(offline.plan);
          setBudget(offline.budget);
          refreshQueued(offline.plan.plan_id);
          setSyncNotice("Showing offline saved budget summary. New expenses will queue cleanly until back online.");
          setErrorMsg(null);
        } else {
          setErrorMsg(
            err instanceof Error ? err.message : "Could not load budget workspace."
          );
        }
      } finally {
        if (active) setIsLoading(false);
      }
    };
    void bootstrap();
    return () => {
      active = false;
    };
  }, [initialPlanId, activeCityId, reloadSummary]);

  const handleBufferChange = async (nextPct: number) => {
    setBufferPct(nextPct);
    if (!plan) return;
    try {
      await reloadSummary(plan.plan_id, nextPct, selectedOriginId, selectedTransportId);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed updating buffer.");
    }
  };

  const handleOriginSelect = async (nextOriginId: string) => {
    setSelectedOriginId(nextOriginId);
    if (!plan) return;

    if (!nextOriginId) {
      setOriginOptions([]);
      setSelectedTransportId("");
      await reloadSummary(plan.plan_id, bufferPct, "", "");
      return;
    }

    try {
      const ranked = await rankTransportOptions({
        city_id: plan.city_id,
        origin_id: nextOriginId,
        profile: plan.profile_used,
      });
      setOriginOptions(ranked.results);
      const topId = ranked.results[0]?.option.option_id ?? "";
      setSelectedTransportId(topId);
      if (topId) {
        await reloadSummary(plan.plan_id, bufferPct, nextOriginId, topId);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not attach transport corridor.");
    }
  };

  const handleTransportOptionSelect = async (nextOptionId: string) => {
    setSelectedTransportId(nextOptionId);
    if (!plan || !selectedOriginId || !nextOptionId) return;
    try {
      await reloadSummary(plan.plan_id, bufferPct, selectedOriginId, nextOptionId);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed attaching intercity option.");
    }
  };

  const handleAddExpense = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!plan) return;
    const parsedAmount = Number.parseInt(amountInput, 10);
    if (!title.trim() || Number.isNaN(parsedAmount) || parsedAmount < 0) {
      setErrorMsg("Enter a description and non-negative INR amount.");
      return;
    }

    setIsSubmitting(true);
    setErrorMsg(null);
    const expensePayload = {
      plan_id: plan.plan_id,
      day_number: dayNumber,
      category,
      title: title.trim(),
      amount_inr: parsedAmount,
      note: note.trim(),
    };
    try {
      if (typeof window !== "undefined" && !window.navigator.onLine) {
        queueOfflineExpense(expensePayload);
        refreshQueued(plan.plan_id);
        setTitle("");
        setAmountInput("");
        setNote("");
        setPrefilledNotice(false);
        setSyncNotice("Saved offline! Will auto-sync when connectivity returns.");
        return;
      }
      await recordExpense(expensePayload);
      setTitle("");
      setAmountInput("");
      setNote("");
      setPrefilledNotice(false);
      setSyncNotice("");
      await reloadSummary(plan.plan_id, bufferPct, selectedOriginId, selectedTransportId);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "";
      const isNetworkIssue =
        (typeof window !== "undefined" && !window.navigator.onLine) ||
        msg.toLowerCase().includes("failed to fetch") ||
        msg.toLowerCase().includes("network") ||
        msg.includes("(503)");
      if (isNetworkIssue) {
        queueOfflineExpense(expensePayload);
        refreshQueued(plan.plan_id);
        setTitle("");
        setAmountInput("");
        setNote("");
        setPrefilledNotice(false);
        setSyncNotice("Connection unavailable — saved to your offline queue to sync later.");
      } else {
        setErrorMsg(msg || "Failed saving expense.");
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleSyncOfflineQueue = async () => {
    if (!plan) return;
    setSyncNotice("Syncing queued expenses...");
    try {
      const synced = await flushOfflineExpenseQueue();
      refreshQueued(plan.plan_id);
      if (synced > 0) {
        await reloadSummary(plan.plan_id, bufferPct, selectedOriginId, selectedTransportId);
        setSyncNotice(`Synced ${synced} offline expense(s) to your trip!`);
      } else {
        setSyncNotice("No queued expenses could sync yet (check connection).");
      }
    } catch {
      setSyncNotice("Sync deferred until network stabilizes.");
    }
  };

  const handleDeleteExpense = async (expenseId: string) => {
    if (!plan) return;
    setDeletingId(expenseId);
    setErrorMsg(null);
    try {
      await deleteExpense(expenseId);
      await reloadSummary(plan.plan_id, bufferPct, selectedOriginId, selectedTransportId);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not delete expense.");
    } finally {
      setDeletingId(null);
    }
  };

  const quickChips: QuickStopChip[] = React.useMemo(() => {
    if (!plan) return [];
    const chips: QuickStopChip[] = [];
    for (const d of plan.days) {
      if (d.stay_cost_inr > 0 && chips.length === 0) {
        chips.push({
          dayNumber: d.day_number,
          category: "stay",
          title: `${plan.base_stay.name} (Night ${d.day_number})`,
          amount: d.stay_cost_inr,
        });
      }
      for (const s of d.stops) {
        if (chips.length >= 4) break;
        if (s.estimated_cost_inr <= 0) continue;
        if (s.role === "attraction") {
          chips.push({
            dayNumber: d.day_number,
            category: "entry",
            title: `${s.place.name} tickets`,
            amount: s.estimated_cost_inr,
          });
        } else if (s.role === "lunch" || s.role === "dinner") {
          chips.push({
            dayNumber: d.day_number,
            category: "food",
            title: `${s.role === "lunch" ? "Lunch" : "Dinner"} at ${s.place.name}`,
            amount: s.estimated_cost_inr,
          });
        }
      }
      if (d.transport_cost_inr > 0 && chips.length < 5) {
        chips.push({
          dayNumber: d.day_number,
          category: "transport",
          title: `Day ${d.day_number} auto / cab rides`,
          amount: d.transport_cost_inr,
        });
      }
    }
    return chips.slice(0, 5);
  }, [plan]);

  const maxCategoryAmount = React.useMemo(() => {
    if (!budget) return 1;
    return Math.max(
      1,
      ...budget.categories.map((c) => Math.max(c.planned_inr, c.actual_inr))
    );
  }, [budget]);

  return (
    <div className="space-y-6">
      <TripWorkspaceBar plan={plan} />

      {(syncNotice || queuedOffline.length > 0) && (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-gold/40 bg-gold/10 px-4 py-3 text-xs text-ink"
        >
          <span>
            {syncNotice || `${queuedOffline.length} offline expense(s) waiting to sync:`}{" "}
            {queuedOffline.length > 0 && (
              <strong>
                {queuedOffline.map((q) => `${q.title} (${formatInr(q.amount_inr)})`).join(" · ")}
              </strong>
            )}
          </span>
          {queuedOffline.length > 0 && (
            <Button type="button" size="sm" variant="outline" onClick={() => void handleSyncOfflineQueue()}>
              Sync Now
            </Button>
          )}
        </div>
      )}

      {/* Header */}
      <FadeInUp>
        <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <Badge variant="terracotta">
              <Wallet className="h-3 w-3" aria-hidden="true" />
              Trip Budget &amp; Expenses
            </Badge>
            <h1 className="mt-2 font-display text-3xl sm:text-4xl font-bold text-ink">
              {cityLabel} Budget &amp; Expense Tracker
            </h1>
            <p className="mt-1 text-sm sm:text-base text-inkMuted">
              Compare your estimated trip budget against your actual spending in {cityLabel}.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Link
              href={plan?.plan_id ? `/plan?plan_id=${encodeURIComponent(plan.plan_id)}` : "/plan"}
              className="inline-flex items-center gap-1.5 rounded-xl bg-terracotta px-4 py-2 text-xs font-semibold text-white hover:bg-terracotta-hover transition-colors shadow-sm"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              <CalendarDays className="h-3.5 w-3.5" aria-hidden="true" />
              Back to Itinerary
            </Link>
            {plan?.plan_id && (
              <Link
                href={`/map?plan_id=${encodeURIComponent(plan.plan_id)}`}
                className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-surface px-4 py-2 text-xs font-semibold text-ink hover:bg-mutedSurface transition-colors"
              >
                <MapIcon className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
                Route Map
              </Link>
            )}
            <Link
              href="/transport"
              className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-surface px-4 py-2 text-xs font-semibold text-ink hover:bg-mutedSurface transition-colors"
            >
              <TrainFront className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
              Compare Transport
            </Link>
          </div>
        </div>
      </FadeInUp>

      {errorMsg && (
        <div
          role="alert"
          className="rounded-2xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger"
        >
          {errorMsg}
        </div>
      )}

      {isLoading && (
        <SkeletonGrid
          count={4}
          colsClass="grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4"
          hasMedia={false}
        />
      )}

      {!isLoading && budget && plan && (
        <>
          {/* Buffer & Intercity Transport Config Strip */}
          <Card>
            <CardContent className="pt-5">
              <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
                <div className="space-y-1.5">
                  <span className="block text-xs font-semibold uppercase tracking-wide text-inkMuted">
                    Emergency Buffer
                  </span>
                  <div className="flex flex-wrap gap-2" role="group" aria-label="Emergency buffer percentage">
                    {BUFFER_PRESETS.map((pct) => {
                      const active = Math.abs(bufferPct - pct) < 1e-4;
                      return (
                        <button
                          key={pct}
                          type="button"
                          aria-pressed={active}
                          onClick={() => void handleBufferChange(pct)}
                          className={cn(
                            "rounded-xl border px-3 py-1.5 text-xs font-semibold transition-colors",
                            active
                              ? "border-terracotta bg-terracotta text-white"
                              : "border-borderSubtle bg-canvas text-ink hover:bg-mutedSurface"
                          )}
                        >
                          {Math.round(pct * 100)}%{pct === 0.1 ? " Default" : ""}
                        </button>
                      );
                    })}
                  </div>
                </div>

                {origins.length > 0 && (
                  <div className="flex flex-col gap-2.5 sm:flex-row sm:items-end min-w-0 w-full lg:w-auto">
                    <div className="min-w-0 w-full sm:w-auto">
                      <label
                        htmlFor="budget-origin-select"
                        className="block text-xs font-semibold uppercase tracking-wide text-inkMuted mb-1"
                      >
                        Include Travel to {cityLabel} (Round-Trip)
                      </label>
                      <select
                        id="budget-origin-select"
                        value={selectedOriginId}
                        onChange={(e) => void handleOriginSelect(e.target.value)}
                        className="w-full sm:w-auto min-w-0 max-w-full rounded-xl border border-borderSubtle bg-canvas px-3 py-2 text-sm sm:text-xs font-medium text-ink"
                      >
                        <option value="">{cityLabel} trip only (exclude travel to {cityLabel})</option>
                        {origins.map((o) => (
                          <option key={o.origin_id} value={o.origin_id}>
                            From {o.origin_name} ({o.distance_km} km)
                          </option>
                        ))}
                      </select>
                    </div>

                    {originOptions.length > 0 && (
                      <div className="min-w-0 w-full sm:w-auto">
                        <label
                          htmlFor="budget-transport-option-select"
                          className="block text-xs font-semibold uppercase tracking-wide text-inkMuted mb-1"
                        >
                          Selected Mode
                        </label>
                        <select
                          id="budget-transport-option-select"
                          value={selectedTransportId}
                          onChange={(e) => void handleTransportOptionSelect(e.target.value)}
                          className="w-full sm:w-auto min-w-0 max-w-full rounded-xl border border-borderSubtle bg-canvas px-3 py-2 text-sm sm:text-xs font-medium text-ink"
                        >
                          {originOptions.map((item) => (
                            <option key={item.option.option_id} value={item.option.option_id}>
                              {item.option.title} (~{formatInr(item.estimated_round_trip_group_inr)} RT)
                            </option>
                          ))}
                        </select>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </CardContent>
          </Card>

          {/* Top 4 KPI Cards */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardContent className="pt-5 space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-medium text-inkMuted">Pre-Trip Planned Total</span>
                  <Badge variant="estimate">EST</Badge>
                </div>
                <p className="font-mono text-2xl font-bold text-ink">
                  {formatInr(budget.total_planned_inr)}
                </p>
                <p className="text-xs text-inkMuted">
                  {formatInr(budget.local_planned_inr)} local
                  {budget.intercity_transport_inr > 0
                    ? ` + ${formatInr(budget.intercity_transport_inr)} round-trip`
                    : ""}
                  {" + "}
                  {formatInr(budget.buffer_planned_inr)} buffer
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardContent className="pt-5 space-y-1">
                <span className="text-xs font-medium text-inkMuted">Actual Spent So Far</span>
                <p
                  data-testid="total-actual-spent"
                  className="font-mono text-2xl font-bold text-terracotta"
                >
                  {formatInr(budget.total_actual_inr)}
                </p>
                <p className="text-xs text-inkMuted">
                  {budget.utilization_pct.toFixed(1)}% of planned budget · {budget.expenses.length}{" "}
                  {budget.expenses.length === 1 ? "entry" : "entries"}
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardContent className="pt-5 space-y-1">
                <span className="text-xs font-medium text-inkMuted">
                  {budget.remaining_inr >= 0 ? "Remaining Budget" : "Over Budget By"}
                </span>
                <p
                  className={cn(
                    "font-mono text-2xl font-bold",
                    budget.remaining_inr >= 0 ? "text-verified" : "text-danger"
                  )}
                >
                  {budget.remaining_inr >= 0
                    ? formatInr(budget.remaining_inr)
                    : `+${formatInr(Math.abs(budget.remaining_inr))}`}
                </p>
                <p className="text-xs text-inkMuted">
                  Your trip limit: {formatInr(budget.trip_budget_cap_inr)} (
                  {budget.cap_headroom_inr >= 0
                    ? `${formatInr(budget.cap_headroom_inr)} under limit`
                    : `${formatInr(Math.abs(budget.cap_headroom_inr))} over limit`}
                  )
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardContent className="pt-5 space-y-2">
                <span className="block text-xs font-medium text-inkMuted">Budget Health</span>
                <div>
                  <Badge variant={statusBadgeMeta(budget.overall_status).variant}>
                    {budget.overall_status === "on_track" ? (
                      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                    ) : (
                      <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    {statusBadgeMeta(budget.overall_status).label}
                  </Badge>
                </div>
                <p className="text-xs text-inkMuted">
                  {budget.duration_days} days · {budget.group_size}{" "}
                  {budget.group_size === 1 ? "traveler" : "travelers"} · {plan.base_stay.name}
                </p>
              </CardContent>
            </Card>
          </div>

          {/* Variance Alerts */}
          {budget.alerts.length > 0 && (
            <div
              role="status"
              className="rounded-2xl border border-gold/45 bg-gold/10 px-4 py-3 space-y-1"
            >
              <p className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-ink">
                <AlertTriangle className="h-4 w-4 text-gold" aria-hidden="true" />
                Live Budget Alerts
              </p>
              <ul className="list-disc pl-5 text-xs sm:text-sm text-ink space-y-0.5">
                {budget.alerts.map((alert) => (
                  <li key={alert}>{alert}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Main Grid: Category Planned vs Actual Chart + Add Expense Form */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-5 min-w-0">
            {/* Left 3 cols: Planned Allocation Donut + Category Planned vs Actual Bars + Day Breakdown */}
            <div className="space-y-6 lg:col-span-3 min-w-0">
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Planned Budget Allocation</CardTitle>
                  <CardDescription>
                    Interactive share across Stay, Food, Transport, Monument Entries &amp; Contingency Buffer.
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <BudgetDonutChart
                    categories={budget.categories}
                    totalPlannedInr={budget.total_planned_inr}
                  />
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>Planned vs Actual by Category</CardTitle>
                  <CardDescription>
                    Comparing estimated budgets against what you&apos;ve actually spent so far.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-5">
                  {budget.categories.map((cat) => {
                    const meta = CATEGORY_META[cat.category];
                    const Icon = meta.icon;
                    const st = statusBadgeMeta(cat.status);
                    const plannedWidth = Math.max(
                      cat.planned_inr > 0 ? 4 : 0,
                      Math.round((cat.planned_inr / maxCategoryAmount) * 100)
                    );
                    const actualWidth = Math.max(
                      cat.actual_inr > 0 ? 4 : 0,
                      Math.round((cat.actual_inr / maxCategoryAmount) * 100)
                    );

                    return (
                      <div key={cat.category} className="space-y-1.5">
                        <div className="flex flex-wrap items-center justify-between gap-2 text-xs sm:text-sm">
                          <span className="inline-flex items-center gap-2 font-semibold text-ink">
                            <Icon className="h-4 w-4 text-terracotta" aria-hidden="true" />
                            {cat.label}
                          </span>
                          <div className="flex items-center gap-2">
                            <span className="font-mono text-xs text-inkMuted">
                              {formatInr(cat.actual_inr)} / {formatInr(cat.planned_inr)}
                            </span>
                            <Badge variant={st.variant}>
                              {cat.variance_inr > 0
                                ? `+${formatInr(cat.variance_inr)}`
                                : cat.variance_inr < 0
                                  ? `-${formatInr(Math.abs(cat.variance_inr))}`
                                  : "₹0"}
                            </Badge>
                          </div>
                        </div>

                        {/* Dual Comparison Bar */}
                        <div className="space-y-1">
                          <div
                            className="h-2.5 w-full overflow-hidden rounded-full bg-mutedSurface"
                            title={`Planned: ${formatInr(cat.planned_inr)}`}
                          >
                            <div
                              className="h-full rounded-full bg-borderSubtle transition-all duration-500 ease-out"
                              style={{ width: `${plannedWidth}%` }}
                            />
                          </div>
                          <div
                            className="h-2.5 w-full overflow-hidden rounded-full bg-mutedSurface"
                            title={`Actual: ${formatInr(cat.actual_inr)} (${cat.utilization_pct}%)`}
                          >
                            <div
                              className={cn("h-full rounded-full transition-all duration-500 ease-out", st.barClass)}
                              style={{ width: `${actualWidth}%` }}
                            />
                          </div>
                        </div>

                        <div className="flex items-center justify-between text-[11px] text-inkMuted">
                          <span>{cat.utilization_pct.toFixed(0)}% spent</span>
                          <span>
                            {cat.status === "over_budget"
                              ? "Over estimate"
                              : `${formatInr(Math.max(0, cat.planned_inr - cat.actual_inr))} left`}
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </CardContent>
              </Card>

              {/* Daily Planned vs Actual Strip */}
              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="text-base">Day-by-Day Spend Breakdown</CardTitle>
                  <CardDescription>
                    Estimated daily budget vs. what you&apos;ve spent so far.
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    {budget.days.map((d) => (
                      <div
                        key={d.day_number}
                        className="rounded-xl border border-borderSubtle bg-canvas p-3 space-y-1"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-bold text-ink">{d.title}</span>
                          <Badge
                            variant={
                              d.actual_inr > d.planned_inr ? "danger" : "default"
                            }
                          >
                            {Math.round(
                              d.planned_inr > 0
                                ? (d.actual_inr / d.planned_inr) * 100
                                : 0
                            )}
                            %
                          </Badge>
                        </div>
                        <div className="flex items-baseline justify-between text-xs text-inkMuted">
                          <span>
                            Actual:{" "}
                            <strong className="font-mono text-ink">
                              {formatInr(d.actual_inr)}
                            </strong>
                          </span>
                          <span>
                            Planned:{" "}
                            <strong className="font-mono text-ink">
                              {formatInr(d.planned_inr)}
                            </strong>
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                </CardContent>
              </Card>
            </div>

            {/* Right 2 cols: Log Expense Form + Recorded Expenses */}
            <div className="space-y-6 lg:col-span-2 min-w-0">
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2 text-base">
                    <Plus className="h-4 w-4 text-terracotta" aria-hidden="true" />
                    Log In-Trip Expense
                  </CardTitle>
                  <CardDescription>
                    Track your in-trip expenses against your {cityLabel} plan.
                  </CardDescription>
                </CardHeader>

                <CardContent className="space-y-4">
                  {prefilledNotice && (
                    <div
                      role="status"
                      className="rounded-xl border border-terracotta/35 bg-terracotta/10 px-3 py-2 text-xs text-ink"
                    >
                      Pre-filled from your itinerary stop — adjust actual INR paid and click Add Expense.
                    </div>
                  )}

                  {quickChips.length > 0 && (
                    <div className="space-y-1.5">
                      <span className="block text-[11px] font-semibold uppercase tracking-wide text-inkMuted">
                        Quick-fill from your plan:
                      </span>
                      <div className="flex flex-wrap gap-1.5 min-w-0">
                        {quickChips.map((chip, idx) => (
                          <button
                            key={`${chip.title}-${idx}`}
                            type="button"
                            onClick={() => {
                              setDayNumber(chip.dayNumber);
                              setCategory(chip.category);
                              setTitle(chip.title);
                              setAmountInput(String(chip.amount));
                            }}
                            className="max-w-full truncate rounded-full border border-borderSubtle bg-mutedSurface/60 px-2.5 py-1 text-[11px] text-ink hover:border-terracotta/50 transition-colors"
                          >
                            + {chip.title.slice(0, 24)} ({formatInr(chip.amount)})
                          </button>
                        ))}
                      </div>
                    </div>
                  )}

                  <form onSubmit={handleAddExpense} className="space-y-3.5">
                    <div className="grid grid-cols-2 gap-3">
                      <div>
                        <label
                          htmlFor="expense-day"
                          className="block text-xs font-medium text-ink mb-1"
                        >
                          Day
                        </label>
                        <select
                          id="expense-day"
                          value={dayNumber}
                          onChange={(e) => setDayNumber(Number(e.target.value))}
                          className="w-full rounded-xl border border-borderSubtle bg-canvas px-3 py-2 text-xs text-ink"
                        >
                          {plan.days.map((d) => (
                            <option key={d.day_number} value={d.day_number}>
                              Day {d.day_number}
                            </option>
                          ))}
                        </select>
                      </div>

                      <div>
                        <label
                          htmlFor="expense-category"
                          className="block text-xs font-medium text-ink mb-1"
                        >
                          Category
                        </label>
                        <select
                          id="expense-category"
                          value={category}
                          onChange={(e) => setCategory(e.target.value as BudgetCategory)}
                          className="w-full rounded-xl border border-borderSubtle bg-canvas px-3 py-2 text-xs text-ink"
                        >
                          {(Object.keys(CATEGORY_META) as BudgetCategory[]).map((catKey) => (
                            <option key={catKey} value={catKey}>
                              {CATEGORY_META[catKey].shortLabel}
                            </option>
                          ))}
                        </select>
                      </div>
                    </div>

                    <div>
                      <label
                        htmlFor="expense-title"
                        className="block text-xs font-medium text-ink mb-1"
                      >
                        Item / Place
                      </label>
                      <input
                        id="expense-title"
                        type="text"
                        required
                        value={title}
                        onChange={(e) => setTitle(e.target.value)}
                        placeholder="e.g., Rawat Pyaz Kachori & lassi"
                        className="w-full rounded-xl border border-borderSubtle bg-canvas px-3 py-2 text-sm text-ink"
                      />
                    </div>

                    <div>
                      <label
                        htmlFor="expense-amount"
                        className="block text-xs font-medium text-ink mb-1"
                      >
                        Amount Spent (INR)
                      </label>
                      <input
                        id="expense-amount"
                        type="number"
                        min={0}
                        step={1}
                        required
                        value={amountInput}
                        onChange={(e) => setAmountInput(e.target.value)}
                        placeholder="e.g., 450"
                        className="w-full rounded-xl border border-borderSubtle bg-canvas px-3 py-2 font-mono text-sm text-ink"
                      />
                    </div>

                    <div>
                      <label
                        htmlFor="expense-note"
                        className="block text-xs font-medium text-ink mb-1"
                      >
                        Note (optional)
                      </label>
                      <input
                        id="expense-note"
                        type="text"
                        value={note}
                        onChange={(e) => setNote(e.target.value)}
                        placeholder="e.g., Paid via UPI, shared for 2"
                        className="w-full rounded-xl border border-borderSubtle bg-canvas px-3 py-2 text-xs text-ink"
                      />
                    </div>

                    <Button type="submit" isLoading={isSubmitting} className="w-full">
                      <Plus className="h-4 w-4" aria-hidden="true" />
                      Add Expense
                    </Button>
                  </form>
                </CardContent>
              </Card>

              {/* Expense Ledger */}
              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="flex items-center gap-2 text-base">
                    <Receipt className="h-4 w-4 text-terracotta" aria-hidden="true" />
                    Recorded Expenses ({budget.expenses.length})
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  {budget.expenses.length === 0 ? (
                    <p className="rounded-xl border border-dashed border-borderSubtle bg-canvas px-3.5 py-5 text-center text-xs text-inkMuted">
                      No expenses logged yet. Add a meal, entry ticket, hotel receipt, or quick-fill chip above to watch planned-vs-actual bars update live.
                    </p>
                  ) : (
                    <ul className="space-y-2.5">
                      {budget.expenses.map((exp) => {
                        const meta = CATEGORY_META[exp.category];
                        return (
                          <li
                            key={exp.expense_id}
                            className="flex items-start justify-between gap-2 rounded-xl border border-borderSubtle bg-canvas px-3 py-2.5"
                          >
                            <div className="min-w-0 space-y-1">
                              <div className="flex flex-wrap items-center gap-1.5">
                                <Badge variant={meta.badgeVariant}>
                                  {meta.shortLabel}
                                </Badge>
                                <span className="text-[11px] font-medium text-inkMuted">
                                  Day {exp.day_number}
                                </span>
                              </div>
                              <p className="truncate text-sm font-semibold text-ink">
                                {exp.title}
                              </p>
                              {exp.note && (
                                <p className="text-[11px] text-inkMuted">{exp.note}</p>
                              )}
                            </div>

                            <div className="flex items-center gap-2 shrink-0">
                              <span className="font-mono text-sm font-bold text-ink">
                                {formatInr(exp.amount_inr)}
                              </span>
                              <button
                                type="button"
                                disabled={deletingId === exp.expense_id}
                                aria-label={`Delete ${exp.title}`}
                                onClick={() => void handleDeleteExpense(exp.expense_id)}
                                className="rounded-lg p-1.5 text-inkMuted hover:bg-danger/10 hover:text-danger transition-colors"
                              >
                                <Trash2 className="h-4 w-4" aria-hidden="true" />
                              </button>
                            </div>
                          </li>
                        );
                      })}
                    </ul>
                  )}
                </CardContent>
              </Card>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
