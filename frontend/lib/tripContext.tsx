"use client";

import * as React from "react";

import {
  fetchBudgetSummary,
  fetchCitySafety,
  fetchPlanById,
  fetchPlanMapData,
  listSavedPlaces,
  recordExpense,
  removeSavedPlace,
  savePlaceBookmark,
} from "./api";
import {
  PLAN_STORAGE_KEY,
  PROFILE_STORAGE_KEY,
  SESSION_TOKEN_KEY,
  useActiveCityId,
} from "./city";
import type {
  BudgetSummaryResponse,
  CitySafetyResponse,
  ExpenseCreatePayload,
  MultiCityCircuitResponse,
  Place,
  PlanMapData,
  SavedPlaceItem,
  TripPlan,
} from "./types";

export const OFFLINE_TRIP_PREFIX = "raahi_offline_bundle_";
export const OFFLINE_EXPENSE_QUEUE_KEY = "raahi_offline_expense_queue";
export const CIRCUIT_STORAGE_KEY = "raahi_active_circuit";
export const SAVED_PLACES_STORAGE_KEY = "raahi_saved_places";

export interface OfflineTripBundle {
  plan_id: string;
  city_id: string;
  downloaded_at: string;
  plan: TripPlan;
  mapData?: PlanMapData | null;
  safety?: CitySafetyResponse | null;
  budget?: BudgetSummaryResponse | null;
}

export interface QueuedOfflineExpense extends ExpenseCreatePayload {
  queued_id: string;
  queued_at: string;
}

export function getOfflineTripBundle(planId: string): OfflineTripBundle | null {
  if (typeof window === "undefined" || !planId) return null;
  try {
    const raw = window.localStorage.getItem(`${OFFLINE_TRIP_PREFIX}${planId}`);
    return raw ? (JSON.parse(raw) as OfflineTripBundle) : null;
  } catch {
    return null;
  }
}

export function saveOfflineTripBundle(bundle: OfflineTripBundle): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(
      `${OFFLINE_TRIP_PREFIX}${bundle.plan_id}`,
      JSON.stringify(bundle)
    );
    window.dispatchEvent(new Event("raahi-trip-changed"));
  } catch {
    // Ignore storage quota errors safely
  }
}

export function getQueuedOfflineExpenses(planId?: string): QueuedOfflineExpense[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(OFFLINE_EXPENSE_QUEUE_KEY);
    const items = raw ? (JSON.parse(raw) as QueuedOfflineExpense[]) : [];
    return planId ? items.filter((i) => i.plan_id === planId) : items;
  } catch {
    return [];
  }
}

export function queueOfflineExpense(payload: ExpenseCreatePayload): QueuedOfflineExpense {
  const item: QueuedOfflineExpense = {
    ...payload,
    queued_id: `off_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
    queued_at: new Date().toISOString(),
  };
  if (typeof window !== "undefined") {
    const existing = getQueuedOfflineExpenses();
    window.localStorage.setItem(
      OFFLINE_EXPENSE_QUEUE_KEY,
      JSON.stringify([...existing, item])
    );
    window.dispatchEvent(new Event("raahi-trip-changed"));
  }
  return item;
}

export async function flushOfflineExpenseQueue(): Promise<number> {
  if (typeof window === "undefined" || !window.navigator.onLine) return 0;
  const all = getQueuedOfflineExpenses();
  if (all.length === 0) return 0;

  let synced = 0;
  const remaining: QueuedOfflineExpense[] = [];
  for (const item of all) {
    try {
      const { queued_id: _id, queued_at: _at, ...payload } = item;
      await recordExpense(payload);
      synced += 1;
    } catch {
      remaining.push(item);
    }
  }
  window.localStorage.setItem(OFFLINE_EXPENSE_QUEUE_KEY, JSON.stringify(remaining));
  if (synced > 0) {
    window.dispatchEvent(new Event("raahi-trip-changed"));
  }
  return synced;
}

interface ActiveTripContextValue {
  activeCityId: string;
  setActiveCityId: (cityId: string) => void;
  activeProfileId: string | null;
  activePlanId: string | null;
  setActiveIds: (profileId: string | null, planId: string | null) => void;
  activeCircuit: MultiCityCircuitResponse | null;
  setActiveCircuit: (circuit: MultiCityCircuitResponse | null) => void;
  offlineBundle: OfflineTripBundle | null;
  queuedExpensesCount: number;
  savedPlaces: SavedPlaceItem[];
  isPlaceSaved: (placeId: string) => boolean;
  toggleSavePlace: (place: Place, note?: string) => Promise<boolean>;
  refreshSavedPlaces: (cityId?: string) => Promise<void>;
  downloadTripOffline: (plan: TripPlan) => Promise<OfflineTripBundle>;
  syncOfflineQueue: () => Promise<number>;
}

const ActiveTripContext = React.createContext<ActiveTripContextValue | null>(null);

export function ActiveTripProvider({ children }: { children: React.ReactNode }) {
  const [activeCityId, setActiveCityId] = useActiveCityId();
  const [activeProfileId, setActiveProfileId] = React.useState<string | null>(null);
  const [activePlanId, setActivePlanId] = React.useState<string | null>(null);
  const [activeCircuit, setActiveCircuitState] = React.useState<MultiCityCircuitResponse | null>(
    null
  );
  const [offlineBundle, setOfflineBundle] = React.useState<OfflineTripBundle | null>(null);
  const [queuedExpensesCount, setQueuedExpensesCount] = React.useState(0);
  const [savedPlaces, setSavedPlaces] = React.useState<SavedPlaceItem[]>([]);

  const syncFromStorage = React.useCallback(() => {
    if (typeof window === "undefined") return;
    const prof = window.localStorage.getItem(PROFILE_STORAGE_KEY);
    const plan = window.localStorage.getItem(PLAN_STORAGE_KEY);
    setActiveProfileId(prof);
    setActivePlanId(plan);
    setOfflineBundle(plan ? getOfflineTripBundle(plan) : null);
    setQueuedExpensesCount(getQueuedOfflineExpenses().length);
    try {
      const rawSaved = window.localStorage.getItem(SAVED_PLACES_STORAGE_KEY);
      if (rawSaved) {
        const parsed = JSON.parse(rawSaved) as SavedPlaceItem[];
        if (Array.isArray(parsed)) setSavedPlaces(parsed);
      }
    } catch {
      // Ignore corrupt local saved places cache
    }
    try {
      const rawCircuit = window.localStorage.getItem(CIRCUIT_STORAGE_KEY);
      setActiveCircuitState(rawCircuit ? (JSON.parse(rawCircuit) as MultiCityCircuitResponse) : null);
    } catch {
      setActiveCircuitState(null);
    }
  }, []);

  const refreshSavedPlaces = React.useCallback(async (cityId?: string) => {
    if (typeof window === "undefined") return;
    if (!window.localStorage.getItem(SESSION_TOKEN_KEY)) return;
    try {
      const items = await listSavedPlaces(cityId);
      setSavedPlaces(items);
      if (!cityId) {
        window.localStorage.setItem(SAVED_PLACES_STORAGE_KEY, JSON.stringify(items));
      }
    } catch {
      // Keep local bookmarks when offline
    }
  }, []);

  const isPlaceSaved = React.useCallback(
    (placeId: string) => savedPlaces.some((s) => s.place_id === placeId),
    [savedPlaces]
  );

  const toggleSavePlace = React.useCallback(
    async (place: Place, note = ""): Promise<boolean> => {
      const currentlySaved = savedPlaces.some((s) => s.place_id === place.place_id);
      if (currentlySaved) {
        const next = savedPlaces.filter((s) => s.place_id !== place.place_id);
        setSavedPlaces(next);
        if (typeof window !== "undefined") {
          window.localStorage.setItem(SAVED_PLACES_STORAGE_KEY, JSON.stringify(next));
        }
        try {
          await removeSavedPlace(place.place_id);
        } catch {
          // Local bookmark removal already reflected cleanly
        }
        return false;
      }

      const optimistic: SavedPlaceItem = {
        id: `local_${place.place_id}`,
        city_id: place.city,
        place_id: place.place_id,
        note,
        created_at: new Date().toISOString(),
        place,
      };
      const next = [optimistic, ...savedPlaces];
      setSavedPlaces(next);
      if (typeof window !== "undefined") {
        window.localStorage.setItem(SAVED_PLACES_STORAGE_KEY, JSON.stringify(next));
      }
      try {
        const persisted = await savePlaceBookmark(place.place_id, place.city, note);
        setSavedPlaces((prev) => [
          persisted,
          ...prev.filter((item) => item.place_id !== persisted.place_id),
        ]);
      } catch {
        // Offline/mock fallback retains local bookmark
      }
      return true;
    },
    [savedPlaces]
  );

  React.useEffect(() => {
    syncFromStorage();
    const onOnline = () => {
      void flushOfflineExpenseQueue().then((n) => {
        if (n > 0) syncFromStorage();
      });
    };
    window.addEventListener("raahi-trip-changed", syncFromStorage);
    window.addEventListener("storage", syncFromStorage);
    window.addEventListener("online", onOnline);
    return () => {
      window.removeEventListener("raahi-trip-changed", syncFromStorage);
      window.removeEventListener("storage", syncFromStorage);
      window.removeEventListener("online", onOnline);
    };
  }, [syncFromStorage]);

  const setActiveIds = React.useCallback(
    (profileId: string | null, planId: string | null) => {
      if (typeof window !== "undefined") {
        if (profileId) window.localStorage.setItem(PROFILE_STORAGE_KEY, profileId);
        else window.localStorage.removeItem(PROFILE_STORAGE_KEY);
        if (planId) window.localStorage.setItem(PLAN_STORAGE_KEY, planId);
        else window.localStorage.removeItem(PLAN_STORAGE_KEY);
        window.dispatchEvent(new Event("raahi-trip-changed"));
      }
      syncFromStorage();
    },
    [syncFromStorage]
  );

  const setActiveCircuit = React.useCallback((circuit: MultiCityCircuitResponse | null) => {
    setActiveCircuitState(circuit);
    if (typeof window !== "undefined") {
      if (circuit) {
        window.localStorage.setItem(CIRCUIT_STORAGE_KEY, JSON.stringify(circuit));
      } else {
        window.localStorage.removeItem(CIRCUIT_STORAGE_KEY);
      }
      window.dispatchEvent(new Event("raahi-trip-changed"));
    }
  }, []);

  const downloadTripOffline = React.useCallback(
    async (plan: TripPlan): Promise<OfflineTripBundle> => {
      let latestPlan = plan;
      if (plan.plan_id) {
        try {
          latestPlan = await fetchPlanById(plan.plan_id);
        } catch {
          // Keep active in-memory plan when already offline
        }
      }
      const [mapRes, safetyRes, budgetRes] = await Promise.all([
        plan.plan_id ? fetchPlanMapData(plan.plan_id).catch(() => null) : Promise.resolve(null),
        fetchCitySafety(plan.city_id).catch(() => null),
        plan.plan_id ? fetchBudgetSummary(plan.plan_id).catch(() => null) : Promise.resolve(null),
      ]);
      const bundle: OfflineTripBundle = {
        plan_id: latestPlan.plan_id || `local_${latestPlan.city_id}`,
        city_id: latestPlan.city_id,
        downloaded_at: new Date().toISOString(),
        plan: latestPlan,
        mapData: mapRes,
        safety: safetyRes,
        budget: budgetRes,
      };
      saveOfflineTripBundle(bundle);
      syncFromStorage();
      return bundle;
    },
    [syncFromStorage]
  );

  const syncOfflineQueue = React.useCallback(async () => {
    const count = await flushOfflineExpenseQueue();
    syncFromStorage();
    return count;
  }, [syncFromStorage]);

  return (
    <ActiveTripContext.Provider
      value={{
        activeCityId,
        setActiveCityId,
        activeProfileId,
        activePlanId,
        setActiveIds,
        activeCircuit,
        setActiveCircuit,
        offlineBundle,
        queuedExpensesCount,
        savedPlaces,
        isPlaceSaved,
        toggleSavePlace,
        refreshSavedPlaces,
        downloadTripOffline,
        syncOfflineQueue,
      }}
    >
      {children}
    </ActiveTripContext.Provider>
  );
}

export function useActiveTrip(): ActiveTripContextValue | null {
  return React.useContext(ActiveTripContext);
}
