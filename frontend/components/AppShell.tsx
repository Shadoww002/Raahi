"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  CalendarDays,
  Compass,
  Map as MapIcon,
  MapPin,
  Moon,
  Palette,
  ShieldAlert,
  Sparkles,
  Sun,
  TrainFront,
  Wallet,
  WifiOff,
} from "lucide-react";

import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { href: "/", label: "Onboarding", icon: Compass },
  { href: "/transport", label: "Transport", icon: TrainFront },
  { href: "/explore", label: "Explore", icon: Sparkles },
  { href: "/plan", label: "Itinerary", icon: CalendarDays },
  { href: "/map", label: "Map", icon: MapIcon },
  { href: "/budget", label: "Budget", icon: Wallet },
  { href: "/safety", label: "Safety", icon: ShieldAlert },
  { href: "/design-system", label: "System", icon: Palette },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [darkMode, setDarkMode] = React.useState(false);
  const [isOffline, setIsOffline] = React.useState(false);
  const [isDemoMode, setIsDemoMode] = React.useState(false);

  React.useEffect(() => {
    const saved = window.localStorage.getItem("raahi_theme");
    const prefersDark =
      saved === "dark" ||
      (!saved && window.matchMedia?.("(prefers-color-scheme: dark)").matches);
    setDarkMode(prefersDark);
    document.documentElement.classList.toggle("dark", prefersDark);

    const syncDemoFlag = () => {
      setIsDemoMode(window.localStorage.getItem("raahi_demo_mode") === "true");
    };
    syncDemoFlag();
    window.addEventListener("raahi-demo-changed", syncDemoFlag);

    const syncOnlineStatus = () => {
      setIsOffline(!window.navigator.onLine);
    };
    syncOnlineStatus();
    window.addEventListener("online", syncOnlineStatus);
    window.addEventListener("offline", syncOnlineStatus);

    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => {
        // Non-blocking in browsers/tests without SW support
      });
    }

    return () => {
      window.removeEventListener("raahi-demo-changed", syncDemoFlag);
      window.removeEventListener("online", syncOnlineStatus);
      window.removeEventListener("offline", syncOnlineStatus);
    };
  }, []);

  const toggleTheme = () => {
    const next = !darkMode;
    setDarkMode(next);
    document.documentElement.classList.toggle("dark", next);
    window.localStorage.setItem("raahi_theme", next ? "dark" : "light");
  };

  const exitDemoMode = () => {
    window.localStorage.removeItem("raahi_demo_mode");
    window.localStorage.removeItem("raahi_active_profile_id");
    setIsDemoMode(false);
    window.dispatchEvent(new Event("raahi-demo-changed"));
  };

  return (
    <div className="min-h-screen flex flex-col bg-canvas text-ink">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-xl focus:bg-terracotta focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-white focus:shadow-lg"
      >
        Skip to main content
      </a>

      <header className="sticky top-0 z-30 border-b border-borderSubtle bg-surface/95 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <Link
            href="/"
            className="flex items-center gap-3 rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-terracotta"
          >
            <span
              className="flex h-10 w-10 items-center justify-center rounded-xl bg-terracotta text-white font-display text-lg font-bold shadow-sm"
              aria-hidden="true"
            >
              R
            </span>
            <div>
              <span className="font-display text-xl font-bold tracking-tight text-ink">
                Raahi
              </span>
              <span className="block text-xs text-inkMuted">
                Welcome. Your trip, sorted.
              </span>
            </div>
          </Link>

          <nav aria-label="Primary navigation" className="flex items-center gap-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  aria-label={item.label}
                  className={cn(
                    "inline-flex items-center gap-1.5 rounded-xl px-2.5 py-2 text-sm font-medium transition-colors",
                    active
                      ? "bg-mutedSurface text-terracotta"
                      : "text-inkMuted hover:bg-mutedSurface/60 hover:text-ink"
                  )}
                >
                  <Icon className="h-4 w-4" aria-hidden="true" />
                  <span className="hidden xl:inline">{item.label}</span>
                </Link>
              );
            })}

            <span className="hidden md:inline-flex items-center gap-1 rounded-full border border-borderSubtle bg-mutedSurface px-3 py-1 text-xs font-medium text-ink">
              <MapPin className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
              Jaipur
            </span>

            <button
              type="button"
              onClick={toggleTheme}
              aria-label={darkMode ? "Switch to light mode" : "Switch to dark mode"}
              className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-borderSubtle bg-surface text-inkMuted hover:bg-mutedSurface hover:text-ink transition-colors"
            >
              {darkMode ? (
                <Sun className="h-4 w-4" aria-hidden="true" />
              ) : (
                <Moon className="h-4 w-4" aria-hidden="true" />
              )}
            </button>
          </nav>
        </div>

        {(isOffline || isDemoMode) && (
          <div className="border-t border-borderSubtle bg-mutedSurface/80 px-4 py-1.5 text-xs">
            <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 sm:px-2">
              {isOffline ? (
                <span role="status" className="inline-flex items-center gap-1.5 font-semibold text-estimate">
                  <WifiOff className="h-3.5 w-3.5" aria-hidden="true" />
                  Offline mode — showing cached itinerary, safety helplines &amp; budget views.
                </span>
              ) : (
                <span role="status" className="inline-flex items-center gap-1.5 font-medium text-ink">
                  <Sparkles className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
                  Pre-loaded Sample Demo Trip active (unverified places visually badged).
                </span>
              )}
              {isDemoMode && (
                <button
                  type="button"
                  onClick={exitDemoMode}
                  className="font-semibold text-terracotta hover:underline"
                >
                  Exit Demo Mode
                </button>
              )}
            </div>
          </div>
        )}
      </header>

      <main
        id="main-content"
        tabIndex={-1}
        className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6 sm:py-10 focus:outline-none"
      >
        {children}
      </main>

      <footer className="border-t border-borderSubtle bg-surface/70 py-5 text-xs text-inkMuted">
        <div className="mx-auto flex max-w-6xl flex-col gap-2 px-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <p>
            <strong className="font-semibold text-ink">Raahi</strong> — Jaipur Travel Companion
            (Milestone 8: PWA Offline, Accessibility &amp; Demo Mode).
          </p>
          <p>
            Map facts sourced from OpenStreetMap (Overpass API). Estimates are always badged.
          </p>
        </div>
      </footer>
    </div>
  );
}
