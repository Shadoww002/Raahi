"use client";

import * as React from "react";
import { ChevronDown, ChevronUp, Loader2, ShieldCheck } from "lucide-react";

import { fetchGoogleAuthConfig, verifyGoogleCredential } from "@/lib/api";
import type { AuthenticatedTraveler } from "@/lib/types";

declare global {
  interface Window {
    google?: {
      accounts?: {
        id?: {
          initialize: (opts: {
            client_id: string;
            callback: (resp: { credential?: string }) => void;
          }) => void;
          renderButton: (
            el: HTMLElement,
            opts: {
              theme?: "outline" | "filled_blue" | "filled_black";
              size?: "large" | "medium" | "small";
              shape?: "rectangular" | "pill" | "circle" | "square";
              text?: "signin_with" | "signup_with" | "continue_with";
              width?: number;
            }
          ) => void;
        };
      };
    };
  }
}

interface GoogleSignInButtonProps {
  onSuccess: (traveler: AuthenticatedTraveler) => void;
  onError?: (message: string) => void;
}

const GSI_SCRIPT_ID = "raahi-google-gsi";

export function GoogleSignInButton({ onSuccess, onError }: GoogleSignInButtonProps) {
  const [clientId, setClientId] = React.useState<string>(
    () => (process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID || "").trim()
  );
  const [gisReady, setGisReady] = React.useState(false);
  const [gisFailed, setGisFailed] = React.useState(false);
  const [isVerifying, setIsVerifying] = React.useState(false);
  const [showSetupHint, setShowSetupHint] = React.useState(false);
  const buttonRef = React.useRef<HTMLDivElement | null>(null);
  const onSuccessRef = React.useRef(onSuccess);
  const onErrorRef = React.useRef(onError);
  onSuccessRef.current = onSuccess;
  onErrorRef.current = onError;

  React.useEffect(() => {
    if (clientId) return;
    let active = true;
    fetchGoogleAuthConfig()
      .then((cfg) => {
        if (active && cfg.enabled && cfg.client_id) {
          setClientId(cfg.client_id);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [clientId]);

  React.useEffect(() => {
    if (!clientId || typeof window === "undefined") return;
    let cancelled = false;

    const handleCredential = async (resp: { credential?: string }) => {
      if (!resp.credential) {
        onErrorRef.current?.("Google did not return a sign-in credential.");
        return;
      }
      setIsVerifying(true);
      try {
        const verified = await verifyGoogleCredential(resp.credential);
        if (!cancelled) {
          onSuccessRef.current(verified);
        }
      } catch (err) {
        if (!cancelled) {
          onErrorRef.current?.(
            err instanceof Error
              ? err.message
              : "Could not verify Google sign-in. Try Guest mode below."
          );
        }
      } finally {
        if (!cancelled) setIsVerifying(false);
      }
    };

    const renderGoogleButton = () => {
      const api = window.google?.accounts?.id;
      if (!api || !buttonRef.current || cancelled) return;
      buttonRef.current.innerHTML = "";
      api.initialize({
        client_id: clientId,
        callback: (resp) => {
          void handleCredential(resp);
        },
      });
      api.renderButton(buttonRef.current, {
        theme: "outline",
        size: "large",
        shape: "pill",
        text: "continue_with",
        width: 300,
      });
      setGisReady(true);
    };

    if (window.google?.accounts?.id) {
      renderGoogleButton();
      return () => {
        cancelled = true;
      };
    }

    let script = document.getElementById(GSI_SCRIPT_ID) as HTMLScriptElement | null;
    const onScriptLoad = () => renderGoogleButton();
    const onScriptError = () => {
      if (!cancelled) setGisFailed(true);
    };

    if (!script) {
      script = document.createElement("script");
      script.id = GSI_SCRIPT_ID;
      script.src = "https://accounts.google.com/gsi/client";
      script.async = true;
      script.defer = true;
      script.addEventListener("load", onScriptLoad);
      script.addEventListener("error", onScriptError);
      document.head.appendChild(script);
    } else {
      script.addEventListener("load", onScriptLoad);
      script.addEventListener("error", onScriptError);
    }

    // Fallback poll in case existing script finished loading before listener attached
    const pollId = window.setInterval(() => {
      if (window.google?.accounts?.id) {
        window.clearInterval(pollId);
        renderGoogleButton();
      }
    }, 200);
    const timeoutId = window.setTimeout(() => {
      window.clearInterval(pollId);
      if (!window.google?.accounts?.id && !cancelled) {
        setGisFailed(true);
      }
    }, 5000);

    return () => {
      cancelled = true;
      window.clearInterval(pollId);
      window.clearTimeout(timeoutId);
      script?.removeEventListener("load", onScriptLoad);
      script?.removeEventListener("error", onScriptError);
    };
  }, [clientId]);

  if (clientId) {
    return (
      <div className="space-y-2">
        <div className="flex flex-col items-start gap-2">
          <div ref={buttonRef} className="min-h-[42px]" aria-label="Continue with Google" />
          {!gisReady && !isVerifying && !gisFailed && (
            <p className="inline-flex items-center gap-2 text-xs text-inkMuted">
              <Loader2 className="h-3.5 w-3.5 animate-spin text-terracotta" aria-hidden="true" />
              Loading Google Sign-In...
            </p>
          )}
          {gisFailed && !gisReady && (
            <p className="text-xs text-inkMuted">
              Google Sign-In could not load (check internet, ad-blocker, or localhost origin in Google Console) — you can still sign in below.
            </p>
          )}
        </div>
        {isVerifying && (
          <p className="inline-flex items-center gap-1.5 text-xs font-medium text-indigo">
            <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            Verifying your Google account (first server wake-up may take ~30s on free hosting)...
          </p>
        )}
      </div>
    );
  }

  return (
    <div className="rounded-2xl border border-borderSubtle bg-mutedSurface/40 p-3.5 space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="inline-flex items-center gap-2.5">
          <span
            aria-hidden="true"
            className="flex h-7 w-7 items-center justify-center rounded-full border border-borderSubtle bg-white text-xs font-bold text-[#4285F4] shadow-xs"
          >
            G
          </span>
          <div>
            <p className="text-xs font-semibold text-ink">Google Sign-In</p>
            <p className="text-[11px] text-inkMuted">
              Ready to enable (no client ID configured yet)
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setShowSetupHint((v) => !v)}
          className="inline-flex items-center gap-1 rounded-lg border border-borderSubtle bg-surface px-2.5 py-1 text-[11px] font-medium text-inkMuted hover:text-ink transition-colors"
        >
          <span>Setup guide</span>
          {showSetupHint ? (
            <ChevronUp className="h-3 w-3" aria-hidden="true" />
          ) : (
            <ChevronDown className="h-3 w-3" aria-hidden="true" />
          )}
        </button>
      </div>

      {showSetupHint && (
        <div className="rounded-xl border border-borderSubtle bg-canvas p-3 text-[11px] text-inkMuted space-y-1">
          <p className="font-semibold text-ink flex items-center gap-1.5">
            <ShieldCheck className="h-3.5 w-3.5 text-verified" aria-hidden="true" />
            Enable live Google Sign-In (100% free):
          </p>
          <p>
            1. Create an OAuth Web Client ID in Google Cloud Console with origins{" "}
            <code>http://localhost:3000</code> and your live site URL.
          </p>
          <p>
            2. Set <code>NEXT_PUBLIC_GOOGLE_CLIENT_ID</code> (Vercel) and{" "}
            <code>RAAHI_GOOGLE_CLIENT_ID</code> (Render) — the Google button activates automatically.
          </p>
        </div>
      )}
    </div>
  );
}
