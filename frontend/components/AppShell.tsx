"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  CalendarDays,
  Compass,
  Download,
  Map as MapIcon,
  MapPin,
  Moon,
  ShieldAlert,
  Sparkles,
  Sun,
  TrainFront,
  Wallet,
  WifiOff,
  X,
} from "lucide-react";

import { cn } from "@/lib/utils";
import { useActiveCityId, useCityCatalog, useTravelerSession } from "@/lib/city";

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

const DESKTOP_NAV_ITEMS = [
  { href: "/", label: "Home", icon: Compass },
  { href: "/transport", label: "Transport", icon: TrainFront },
  { href: "/explore", label: "Explore", icon: Sparkles },
  { href: "/plan", label: "Itinerary", icon: CalendarDays },
  { href: "/map", label: "Map", icon: MapIcon },
  { href: "/budget", label: "Budget", icon: Wallet },
  { href: "/safety", label: "Safety", icon: ShieldAlert },
];

const MOBILE_BOTTOM_TABS = [
  { href: "/", label: "Home", icon: Compass },
  { href: "/plan", label: "Plan", icon: CalendarDays },
  { href: "/map", label: "Map", icon: MapIcon },
  { href: "/budget", label: "Budget", icon: Wallet },
  { href: "/safety", label: "Safety", icon: ShieldAlert },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const cities = useCityCatalog();
  const [activeCityId, setActiveCityId] = useActiveCityId();
  const travelerSession = useTravelerSession();
  const activeCityName =
    cities.find((c) => c.city_id === activeCityId)?.display_name ?? "Jaipur";
  const [darkMode, setDarkMode] = React.useState(false);
  const [isOffline, setIsOffline] = React.useState(false);
  const [isDemoMode, setIsDemoMode] = React.useState(false);
  const [installPrompt, setInstallPrompt] = React.useState<BeforeInstallPromptEvent | null>(
    null
  );
  const [installDismissed, setInstallDismissed] = React.useState(false);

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

    const handleBeforeInstall = (e: Event) => {
      e.preventDefault();
      setInstallPrompt(e as BeforeInstallPromptEvent);
    };
    window.addEventListener("beforeinstallprompt", handleBeforeInstall);

    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => {
        // Non-blocking in browsers/tests without SW support
      });
    }

    return () => {
      window.removeEventListener("raahi-demo-changed", syncDemoFlag);
      window.removeEventListener("online", syncOnlineStatus);
      window.removeEventListener("offline", syncOnlineStatus);
      window.removeEventListener("beforeinstallprompt", handleBeforeInstall);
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

  const handleInstallClick = async () => {
    if (!installPrompt) return;
    await installPrompt.prompt();
    await installPrompt.userChoice;
    setInstallPrompt(null);
  };

  const showStatusStrip = isOffline || isDemoMode || (installPrompt && !installDismissed);

  return (
    <div className="min-h-screen flex flex-col bg-canvas text-ink">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-xl focus:bg-terracotta focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-white focus:shadow-lg"
      >
        Skip to main content
      </a>

      <header className="sticky top-0 z-30 border-b border-borderSubtle bg-surface shadow-sm">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-2 px-3 py-2.5 sm:gap-4 sm:px-6 sm:py-3">
          <Link
            href="/"
            className="flex min-w-0 items-center gap-2 sm:gap-3 rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-terracotta"
          >
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/logo.png"
              alt="Raahi logo"
              width={53}
              height={40}
              className="h-9 sm:h-10 w-auto rounded-xl border border-borderSubtle/80 bg-[#f6f7f1] px-1 py-0.5 object-contain shadow-sm shrink-0"
            />
            <div className="min-w-0">
              <span className="font-display text-lg sm:text-xl font-bold tracking-tight text-ink truncate block">
                Raahi
              </span>
              <span
                className={cn(
                  "text-xs text-inkMuted truncate",
                  travelerSession.signedIn ? "hidden xl:block" : "hidden sm:block"
                )}
              >
                Welcome. Your trip, sorted.
              </span>
            </div>
          </Link>

          {/* Navigation tabs & city selector are enabled only after traveler sign-in */}
          <div className="flex shrink-0 items-center gap-1 sm:gap-1.5">
            {travelerSession.signedIn && (
              <nav aria-label="Primary navigation" className="flex shrink-0 items-center gap-1 sm:gap-1.5">
                <div className="hidden md:flex items-center gap-0.5 xl:gap-1">
                  {DESKTOP_NAV_ITEMS.map((item) => {
                    const Icon = item.icon;
                    const active = pathname === item.href;
                    return (
                      <Link
                        key={item.href}
                        href={item.href}
                        aria-current={active ? "page" : undefined}
                        aria-label={item.label}
                        className={cn(
                          "inline-flex items-center gap-1.5 rounded-xl px-2 py-1.5 text-xs xl:text-sm xl:px-2.5 xl:py-2 font-medium transition-colors",
                          active
                            ? "bg-mutedSurface text-terracotta font-semibold"
                            : "text-inkMuted hover:bg-mutedSurface/60 hover:text-ink"
                        )}
                      >
                        <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                        <span className="hidden lg:inline">{item.label}</span>
                      </Link>
                    );
                  })}
                </div>

                {/* Mobile Header Shortcuts for secondary routes not in bottom bar */}
                <div className="flex md:hidden items-center gap-1">
                  <Link
                    href="/explore"
                    aria-current={pathname === "/explore" ? "page" : undefined}
                    className={cn(
                      "inline-flex items-center gap-1 rounded-lg border border-borderSubtle px-2 py-1 text-[11px] font-semibold transition-colors min-h-[34px]",
                      pathname === "/explore"
                        ? "bg-mutedSurface text-terracotta border-terracotta/40"
                        : "bg-canvas text-ink"
                    )}
                  >
                    <Sparkles className="h-3 w-3 text-terracotta shrink-0" aria-hidden="true" />
                    Explore
                  </Link>
                  <Link
                    href="/transport"
                    aria-current={pathname === "/transport" ? "page" : undefined}
                    className={cn(
                      "inline-flex items-center gap-1 rounded-lg border border-borderSubtle px-2 py-1 text-[11px] font-semibold transition-colors min-h-[34px]",
                      pathname === "/transport"
                        ? "bg-mutedSurface text-terracotta border-terracotta/40"
                        : "bg-canvas text-ink"
                    )}
                  >
                    <TrainFront className="h-3 w-3 text-indigo shrink-0" aria-hidden="true" />
                    Transport
                  </Link>
                </div>

                <label className="hidden md:inline-flex items-center gap-1.5 rounded-full border border-borderSubtle bg-mutedSurface px-2.5 py-1 text-xs font-medium text-ink">
                  <MapPin className="h-3.5 w-3.5 text-terracotta shrink-0" aria-hidden="true" />
                  <select
                    aria-label="Destination city"
                    value={activeCityId}
                    onChange={(e) => setActiveCityId(e.target.value)}
                    className="bg-transparent text-xs font-semibold text-ink focus:outline-none cursor-pointer"
                  >
                    {cities.map((c) => (
                      <option key={c.city_id} value={c.city_id} className="bg-surface text-ink">
                        {c.display_name}
                      </option>
                    ))}
                  </select>
                </label>

                <Link
                  href="/"
                  title={travelerSession.contact || travelerSession.name || "Traveler account"}
                  className="inline-flex items-center gap-1.5 rounded-full border border-borderSubtle bg-surface px-2.5 py-1 text-xs font-medium text-ink hover:bg-mutedSurface transition-colors max-w-[140px]"
                >
                  {travelerSession.avatarUrl ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={travelerSession.avatarUrl}
                      alt={travelerSession.name || "Traveler"}
                      className="h-4 w-4 rounded-full object-cover shrink-0"
                    />
                  ) : (
                    <span
                      aria-hidden="true"
                      className="flex h-4 w-4 items-center justify-center rounded-full bg-terracotta/15 text-[10px] font-bold text-terracotta shrink-0"
                    >
                      {(travelerSession.name || "G").charAt(0).toUpperCase()}
                    </span>
                  )}
                  <span className="hidden sm:inline truncate">{travelerSession.name || "Guest"}</span>
                </Link>
              </nav>
            )}

            <button
              type="button"
              onClick={toggleTheme}
              aria-label={darkMode ? "Switch to light mode" : "Switch to dark mode"}
              className="inline-flex h-9 w-9 sm:h-10 sm:w-10 items-center justify-center rounded-xl border border-borderSubtle bg-surface text-inkMuted hover:bg-mutedSurface hover:text-ink transition-colors shrink-0"
            >
              {darkMode ? (
                <Sun className="h-4 w-4" aria-hidden="true" />
              ) : (
                <Moon className="h-4 w-4" aria-hidden="true" />
              )}
            </button>
          </div>
        </div>

        {travelerSession.signedIn && showStatusStrip && (
          <div className="border-t border-borderSubtle bg-mutedSurface px-4 py-1.5 text-xs">
            <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 sm:px-2">
              {isOffline ? (
                <span role="status" className="inline-flex items-center gap-1.5 font-semibold text-estimate">
                  <WifiOff className="h-3.5 w-3.5" aria-hidden="true" />
                  Offline mode — showing cached itinerary, safety helplines &amp; budget views.
                </span>
              ) : isDemoMode ? (
                <span role="status" className="inline-flex items-center gap-1.5 font-medium text-ink">
                  <Sparkles className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
                  Sample {activeCityName} Demo Trip active — feel free to customize or start fresh.
                </span>
              ) : (
                <span role="status" className="inline-flex items-center gap-1.5 font-medium text-ink">
                  <Download className="h-3.5 w-3.5 text-terracotta" aria-hidden="true" />
                  Install Raahi for instant offline Rajasthan access.
                </span>
              )}

              <div className="flex items-center gap-3">
                {installPrompt && !installDismissed && (
                  <span className="inline-flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => void handleInstallClick()}
                      className="rounded-lg bg-terracotta px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-terracotta-hover"
                    >
                      Install App
                    </button>
                    <button
                      type="button"
                      onClick={() => setInstallDismissed(true)}
                      aria-label="Dismiss install prompt"
                      className="text-inkMuted hover:text-ink p-0.5"
                    >
                      <X className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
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
          </div>
        )}
      </header>

      <main
        id="main-content"
        tabIndex={-1}
        className={cn(
          "mx-auto w-full max-w-6xl min-w-0 flex-1 px-4 py-5 sm:px-6 sm:py-10 focus:outline-none",
          travelerSession.signedIn ? "pb-24 md:pb-10" : "pb-10"
        )}
      >
        <div
          key={pathname}
          className="min-w-0 animate-[raahiFadeIn_140ms_ease-out]"
        >
          {travelerSession.ready &&
          !travelerSession.signedIn &&
          pathname !== "/" &&
          pathname !== "/design-system" ? (
            <div className="mx-auto max-w-xl rounded-3xl border border-terracotta/30 bg-surface p-6 sm:p-8 text-center shadow-card space-y-4">
              <span className="inline-flex items-center rounded-full border border-terracotta/25 bg-terracotta/10 px-3 py-1 text-xs font-semibold text-terracotta">
                Padharo!
              </span>
              <h1 className="font-display text-2xl sm:text-3xl font-bold text-ink">
                Start on Home first to plan your trip
              </h1>
              <p className="text-sm text-inkMuted">
                Enter your name, Rajasthan city, and starting city on Home (or continue as guest) — all itineraries, maps, transport &amp; budget tools unlock right after.
              </p>
              <div className="pt-2">
                <Link
                  href="/"
                  className="inline-flex items-center justify-center rounded-xl bg-terracotta px-5 py-2.5 text-sm font-semibold text-white hover:bg-terracotta-hover transition-colors shadow-sm"
                >
                  Continue on Home
                </Link>
              </div>
            </div>
          ) : (
            children
          )}
        </div>
      </main>

      {/* Fixed Mobile Bottom Navigation Bar (enabled after sign-in) */}
      {travelerSession.signedIn && (
        <nav
          aria-label="Mobile bottom navigation"
          className="fixed bottom-0 left-0 right-0 z-30 flex md:hidden border-t border-borderSubtle bg-surface shadow-[0_-4px_16px_-4px_rgba(27,36,64,0.12)] px-1 pt-1 pb-[max(0.25rem,env(safe-area-inset-bottom))]"
        >
          {MOBILE_BOTTOM_TABS.map((tab) => {
            const Icon = tab.icon;
            const active = pathname === tab.href;
            return (
              <Link
                key={tab.href}
                href={tab.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex flex-1 flex-col items-center justify-center gap-0.5 rounded-xl py-1.5 text-[11px] font-medium transition-colors min-h-[50px]",
                  active
                    ? "text-terracotta font-semibold bg-terracotta/10"
                    : "text-inkMuted hover:text-ink"
                )}
              >
                <Icon className="h-4 w-4" aria-hidden="true" />
                <span>{tab.label}</span>
              </Link>
            );
          })}
        </nav>
      )}

      <footer
        className={cn(
          "border-t border-borderSubtle bg-surface/70 py-5 text-xs text-inkMuted",
          travelerSession.signedIn ? "pb-24 md:pb-5" : "pb-5"
        )}
      >
        <div className="mx-auto flex max-w-6xl flex-col gap-2 px-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <p>
            <strong className="font-semibold text-ink">Raahi</strong> — Your Rajasthan travel
            companion · Padharo!
          </p>
          <p>
            Map data © OpenStreetMap contributors · Prices &amp; hours marked EST are estimates.
          </p>
        </div>
      </footer>
    </div>
  );
}
