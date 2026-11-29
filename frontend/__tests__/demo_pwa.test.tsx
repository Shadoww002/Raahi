import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AppShell } from "@/components/AppShell";
import { OnboardingFlow } from "@/components/onboarding/OnboardingFlow";

vi.mock("next/navigation", () => ({
  usePathname: () => "/",
}));

describe("Raahi Milestone 8 Accessibility, PWA & Demo Mode", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.restoreAllMocks();
  });

  it("renders Skip to main content link, main landmark, and registers service worker", async () => {
    const registerMock = vi.fn().mockResolvedValue({});
    Object.defineProperty(window.navigator, "serviceWorker", {
      value: { register: registerMock },
      configurable: true,
    });

    render(
      <AppShell>
        <div>Content body</div>
      </AppShell>
    );

    const skipLink = screen.getByRole("link", { name: /Skip to main content/i });
    expect(skipLink).toHaveAttribute("href", "#main-content");
    expect(screen.getByRole("main")).toHaveAttribute("id", "main-content");

    await waitFor(() => {
      expect(registerMock).toHaveBeenCalledWith("/sw.js");
    });
  });

  it("launches pre-loaded 3-day Demo Trip on OnboardingFlow and stores demo state", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/cities/")) {
          return new Response(
            JSON.stringify({
              city_id: "jaipur",
              display_name: "Jaipur",
              state: "Rajasthan",
              country: "India",
              currency: "INR",
              stats: { total: 510, attraction: 205, food: 170, stay: 135, tip: 12, verified: 0 },
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/places/preview")) {
          return new Response(JSON.stringify([]), { status: 200 });
        }
        if (url.includes("/api/demo/bootstrap")) {
          return new Response(
            JSON.stringify({
              city_id: "jaipur",
              demo_mode: true,
              expenses_seeded: 3,
              message: "Loaded 3-day Jaipur Demo Trip (plan_demo123) with verified schedule.",
              profile: {
                profile_id: "prof_demo123",
                city_id: "jaipur",
                traveler_name: "Aarav & Family (Demo)",
                duration_days: 3,
                group_type: "family",
                group_size: 4,
                has_seniors: true,
                has_kids: false,
                budget_tier: "mid",
                total_budget_inr: null,
                daily_budget_inr: 12000,
                vibes: ["heritage", "food", "spiritual"],
                pace: "relaxed",
                mobility: "accessible",
                diet: "veg",
                stay_tier: "heritage_haveli",
                season: "post_monsoon",
                source_text: "3 days family trip with parents in Jaipur",
                parser_mode: "manual",
                created_at: "2026-11-27T00:00:00Z",
                updated_at: "2026-11-27T00:00:00Z",
              },
              plan: {},
            }),
            { status: 200 }
          );
        }
        return new Response("Not found", { status: 404 });
      })
    );

    render(<OnboardingFlow />);

    fireEvent.click(screen.getByRole("button", { name: /Continue as Guest/i }));

    fireEvent.click(
      screen.getByRole("button", { name: /Launch Pre-Loaded Demo Trip/i })
    );

    await waitFor(() => {
      expect(screen.getByText(/Loaded 3-day Jaipur Demo Trip/i)).toBeInTheDocument();
      expect(window.localStorage.getItem("raahi_active_profile_id")).toBe("prof_demo123");
      expect(window.localStorage.getItem("raahi_demo_mode")).toBe("true");
    });
  });
});
