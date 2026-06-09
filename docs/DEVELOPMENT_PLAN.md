# Android AI Automation MVP Development Plan

## Goal

Build the project into a local MVP that can connect to a physical Android phone over ADB, observe the current app screen with UI hierarchy plus screenshot context, ask an OpenAI-compatible model for the next action, and execute that action through uiautomator2.

## Current State

- Backend: FastAPI service with task, device, WebSocket, persistence, and automation-loop scaffolding.
- Frontend: React dashboard for devices, task creation, task detail, live screenshots, step history, and exported data.
- Automation core: existing observe-decide-act loop using screenshots, uiautomator2 UI hierarchy dumps, AI action decisions, and uiautomator2 actions.
- Previous limitation: model calls were Anthropic-specific, and the smoke test was hardcoded to a local emulator path.

## V1 Technical Route

- Use a physical Android phone connected by USB ADB.
- Require USB debugging enabled and the phone authorized in `adb devices -l` with state `device`.
- Use `uiautomator2.dump_hierarchy()` as the primary screen-understanding source because it exposes text, content descriptions, resource IDs, bounds, and clickability.
- Use screenshots as secondary visual context for image-heavy, custom, or partially inaccessible UI.
- Execute actions through uiautomator2: click, type, scroll, swipe, back, and wait.
- Apply randomized human-like reaction delays before non-wait actions so task execution does not run at machine speed.
- Use an OpenAI-compatible chat-completions provider by default.
- Keep the current task API shape and avoid adding business-specific APIs in v1.

## Configuration

Configure the backend with `.env` values:

```env
AI_PROVIDER=openai_compatible
AI_BASE_URL=https://api.openai.com/v1
AI_API_KEY=sk-xxx
AI_MODEL=gpt-4o-mini
ADB_PATH=adb
MAX_SCREENSHOTS_PER_DIR=50
HUMAN_REACTION_ENABLED=true
HUMAN_REACTION_MIN_MS=1200
HUMAN_REACTION_MAX_MS=2800
DATABASE_URL=sqlite+aiosqlite:///./data/app.db
HOST=0.0.0.0
PORT=8000
```

Anthropic remains available as a compatibility provider with `AI_PROVIDER=anthropic` and the legacy Anthropic settings.

## Implementation Phases

### Phase 1: Local Phone Smoke Test

- Register a real phone serial in Device Manager.
- Confirm `adb devices -l` shows the phone as `device`.
- Run `python test_pipeline.py --device <serial>` from the repository root.
- Verify screenshot capture, UI hierarchy dump, UI parsing, and prompt preview.
- Optionally run `python test_pipeline.py --device <serial> --press-back` to verify screen control.

### Phase 2: Model Provider Swap

- Use the provider abstraction in `app.core.ai_providers`.
- Keep action output as strict JSON with these action types: `click`, `type`, `scroll`, `swipe`, `press_back`, `wait`, `extract`, and `done`.
- For click actions, prefer stable selectors: `resource_id`, `text`, or `desc`.
- If selectors are not available, allow coordinate fallback using `x` and `y`, or `bounds` as `[left, top, right, bottom]`.

### Phase 3: End-to-End MVP Run

- Create a device record for the phone.
- Create a simple task from the frontend, such as inspecting the current screen and pressing Back once.
- Start the task from Task Detail.
- Confirm the live screenshot updates, step history is written, and the task ends with a clear status.

## Acceptance Criteria

- `docs/DEVELOPMENT_PLAN.md` exists and explains the v1 route, requirements, phases, risks, and AccessibilityService follow-up.
- `.env.example` exposes OpenAI-compatible model configuration.
- The AI layer supports provider abstraction and still returns the existing `AIAction` shape.
- `test_pipeline.py` has no hardcoded emulator serial or local drive path.
- A connected physical phone can complete screenshot capture and UI hierarchy parsing through the smoke test.
- Click execution supports selector-based clicks and coordinate or bounds fallback.
- Screenshot storage is capped at 50 image files per screenshot directory by default, deleting the oldest files after each successful capture.
- Non-wait actions use randomized human-like delays with configurable bounds.

## Risks and Mitigations

- Some apps expose incomplete UI trees, especially WebView, canvas, games, maps, video, or custom-rendered screens. Mitigate with screenshot context and coordinate fallback.
- Some phones require extra developer options such as USB debugging security settings before simulated input works. Mitigate by documenting ADB authorization and smoke-test steps.
- Model providers vary in image-input compatibility even when they support OpenAI-style chat completions. Mitigate by keeping provider adapters isolated.
- Repeated automation runs can create many screenshots. Mitigate with `MAX_SCREENSHOTS_PER_DIR=50` and automatic deletion of the oldest screenshot images in each screenshot directory.
- Some apps may flag perfectly regular or ultra-fast automation. Mitigate with randomized human-like delays before non-wait actions.
- High-risk or heavily protected apps may block automation or trigger anti-abuse controls. V1 should focus on ordinary app UI and local validation.

## Future AccessibilityService Route

V1 does not build a phone-side companion APK. A later phase can add an Android AccessibilityService that reads `AccessibilityNodeInfo`, observes window-content changes, performs node actions with `performAction`, and executes gestures with `dispatchGesture`. That route can improve real-time event handling and reduce reliance on ADB, but it adds APK development, installation, permissions, and manual accessibility-service enablement.

## Operational Notes

- For the current Xiaomi physical-phone setup and Douyin automation path, read [DOUYIN_AUTOMATION_RUNBOOK.md](C:\Users\idiot\Documents\android-ai-automation\docs\DOUYIN_AUTOMATION_RUNBOOK.md) before starting a new run.
- That runbook records the exact search path, single-video detail-page requirement, link-copy workflow, notes-saving workflow, and known pitfalls that already cost debugging time.
