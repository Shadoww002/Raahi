# Raahi Application Screenshots Guide

This directory is reserved for live UI captures of **Raahi — Rajasthan Travel Companion**.

To display screenshots directly in the root [README](../../README.md), capture the screens below against a running local or deployed instance (`1440×900` desktop viewport and `390×844` mobile DevTools viewport) and save them with these exact filenames:

| Filename | Recommended Size | Route / Trigger | What to Highlight |
|---|---|---|---|
| `01-home-onboarding.png` | `1440×900` | `/` | `"Padharo!"` hero, city pills (`Jaipur`, `Udaipur`, `Jodhpur`, `Jaisalmer`, `Pushkar`), Single-City vs Multi-City Circuit toggle, and natural-language preference box |
| `02-trip-creation.png` | `1440×900` | `/#plan-builder` | Extracted preferences (`Adults / Children / Seniors`, `Indian / Student / Foreign` fee tier, dietary rules, pace, start/end dates, budget controls) |
| `03-trip-workspace.png` | `1440×900` | `/plan` | Trip Overview Dashboard (`Upcoming` / `Ongoing` / `Completed` status, estimated vs remaining budget KPIs, day progress bar, saved places) |
| `04-itinerary-editor.png` | `1440×900` | `/plan` | Morning / Afternoon / Evening stop timeline, `Must-See` highlight pills, Lock/Reorder/Duration controls, Undo, and preview-first Chat Editor |
| `05-interactive-map.png` | `1440×900` *(or `390×844` mobile)* | `/map` | MapLibre GL JS route polyline, 60fps animated traveler playback marker, Day Scrubber, leg duration/distance metrics, and **Food Along This Route** drawer |
| `06-budget-tracker.png` | `1440×900` | `/budget` | 5-category planned-vs-actual breakdown, `BudgetDonutChart`, expense entry form, and offline expense queue banner |
| `07-ai-travel-assistant.png` | `1440×900` | Floating **Ask Raahi** drawer | Bottom-right corner floating chatbot answering a trip-grounded question with follow-up prompt chips and `Add to Day` / `Show on Map` actions |
| `08-attraction-details-safety.png` | `1440×900` | `PlaceDetailDialog` & `/safety` | Opening hours by weekday, visitor-category entry fees, confirmed vs estimated field tags, Wikipedia/Commons attribution, and emergency dial links |

Once the PNG files are added here, replace the screenshot table in the root `README.md` with standard Markdown image blocks:

```markdown
### 1. Home & Onboarding
![Raahi Home and Onboarding](docs/screenshots/01-home-onboarding.png)

### 2. Trip Workspace Dashboard
![Raahi Trip Workspace Dashboard](docs/screenshots/03-trip-workspace.png)

### 3. Interactive Animated Route Map
![Raahi Interactive Route Map](docs/screenshots/05-interactive-map.png)
```
