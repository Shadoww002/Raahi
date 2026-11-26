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

  React.useEffect(() => {
    const saved = window.localStorage.getItem("raahi_theme");
    const prefersDark =
      saved === "dark" ||
      (!saved && window.matchMedia?.("(prefers-color-scheme: dark)").matches);
    setDarkMode(prefersDark);
    document.documentElement.classList.toggle("dark", prefersDark);
  }, []);

  const toggleTheme = () => {
    const next = !darkMode;
    setDarkMode(next);
    document.documentElement.classList.toggle("dark", next);
    window.localStorage.setItem("raahi_theme", next ? "dark" : "light");
  };

  return (
    <div className="min-h-screen flex flex-col bg-canvas text-ink">
      <header className="sticky top-0 z-30 border-b border-borderSubtle bg-surface/90 backdrop-blur">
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
              className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-borderSubtle bg-surface text-inkMuted hover:bg-mutedSurface hover:text-ink transition-colors"
            >
              {darkMode ? (
                <Sun className="h-4 w-4" aria-hidden="true" />
              ) : (
                <Moon className="h-4 w-4" aria-hidden="true" />
              )}
            </button>
          </nav>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6 sm:py-10">
        {children}
      </main>

      <footer className="border-t border-borderSubtle bg-surface/70 py-5 text-xs text-inkMuted">
        <div className="mx-auto flex max-w-6xl flex-col gap-2 px-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <p>
            <strong className="font-semibold text-ink">Raahi</strong> — Jaipur Travel Companion
            (Milestone 7: Dynamic Re-planning &amp; Safety Panel).
          </p>
          <p>
            Map facts sourced from OpenStreetMap (Overpass API). Estimates are always badged.
          </p>
        </div>
      </footer>
    </div>
  );
}
