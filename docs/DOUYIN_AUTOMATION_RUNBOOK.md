# Douyin Physical-Phone Automation Runbook

## Purpose

This document records the exact path that successfully worked on the connected Xiaomi Android phone for Douyin automation. Read this first before trying another Douyin run. It captures the stable sequence, the selectors and screens that mattered, the data we already collected, and the failure patterns that cost time.

## Environment That Worked

- Host OS: Windows
- Phone connection: USB ADB
- Device serial: `c4bcd7ad`
- Phone model: `23049RAD8C`
- Android version: `15`
- Douyin package: `com.ss.android.ugc.aweme`
- Notes package used for saving links: `com.miui.notes`
- Working ADB path on this machine: `C:\Program Files (x86)\pcsuite\adb\adb.exe`

## Pre-Run Checklist

1. Confirm the phone is present in `adb devices -l` and the state is `device`.
2. Confirm the backend is using the same `ADB_PATH`.
3. Keep actions single-threaded. Avoid reconnecting the same device rapidly.
4. Keep human-like delays enabled:
   - `HUMAN_REACTION_ENABLED=true`
   - `HUMAN_REACTION_MIN_MS=1200`
   - `HUMAN_REACTION_MAX_MS=2800`
5. Prefer `uiautomator2.dump_hierarchy()` as the first source of truth. Use screenshots only as backup context.

### Optional Fast Preflight Command

Before a new Douyin run, use the helper script:

```powershell
python douyin_preflight.py --device c4bcd7ad --adb-path "C:\Program Files (x86)\pcsuite\adb\adb.exe"
```

Expected behavior:

- exit code `0`: the phone is ADB-ready and already on the single-video detail page
- exit code `1`: not ready yet, with issues and next steps printed as JSON

### Task Start Guard

Douyin tasks in the backend now run this preflight automatically before the automation loop starts.

Current behavior:

- if another app is foreground, the backend first tries to switch back to Douyin
- if Douyin returns through a splash activity but the UI tree already shows a full-screen video feed, the task is allowed to continue
- if the phone is on Douyin search results, the backend tries to open a single result automatically
- if recovery still does not reach a usable page, the task fails before the automation loop starts
- if the phone is on a known single-video detail page, the task is allowed to continue

This guard is only applied when the task `app_package` is `com.ss.android.ugc.aweme`.

## Working Sequence For Douyin Feed Browsing

### 1. Launch Douyin

Use package launch or `monkey`:

```powershell
adb -s c4bcd7ad shell monkey -p com.ss.android.ugc.aweme -c android.intent.category.LAUNCHER 1
```

### 2. Do Not Browse In Multi-Video Search Results

When the user wants to inspect or collect data from videos, do not stay on a grid or multi-card results page. First enter a single video detail page, then swipe vertically between videos.

Working rule:

1. Open search results.
2. Tap a single result card.
3. Confirm the activity is the detail page.
4. Only then start vertical swiping.

### 3. Search Via Deep Link, Not Home Search Taps

The most stable way we found was to open Douyin search directly with a deep link. Tapping the top search area from the home page was less stable and could conflict with MIUI side UI.

Pattern:

```powershell
adb -s c4bcd7ad shell am start -a android.intent.action.VIEW -d "snssdk1128://search?keyword=<urlencoded query>"
```

Example:

```powershell
adb -s c4bcd7ad shell am start -a android.intent.action.VIEW -d "snssdk1128://search?keyword=%E4%B8%AD%E5%8C%BB%E5%A4%8F%E5%AD%A3%E5%85%BB%E7%94%9F"
```

### 4. Confirm Search Results Activity

The search results page that worked had activity:

- `com.ss.android.ugc.aweme.search.activity.SearchResultActivity`

On this screen, the first video result cover could appear only partially visible near the bottom. A small upward swipe could be required before tapping into the first result.

### 5. Confirm Single-Video Detail Activity

The stable detail page we used had activity:

- `com.ss.android.ugc.aweme.detail.ultra.ui.UltraDetailActivity`

Once on this page, the feed is one-video-per-screen and vertical swipes behave as expected for continuous browsing.

## Data Extraction That Worked On The Detail Page

The following fields were readable from the UI hierarchy on the single-video detail page:

- author
- video description
- likes
- comments
- favorites
- shares

Important detail:

- The action counts were often exposed through button text or `content-desc`.
- Parsing from the UI tree was much more reliable on the detail page than on mixed list pages.

## Link Copy Workflow That Worked

### 1. Open The Share Panel

The share button area that worked was around:

- resource id often observed as `com.ss.android.ugc.aweme:id/zk8`
- fallback coordinates near `x=995 y=1960`

### 2. Tap "Share Link"

In the share sheet, the "分享链接" action was located near the lower-right area. A reliable fallback coordinate was around:

- `1030,2210`

### 3. Do Not Rely On `adb shell cmd clipboard get`

On this phone, clipboard shell access returned:

- `No shell command implementation.`

That means shell clipboard reads are not a reliable default path here.

### 4. Read Clipboard Through MIUI Keyboard Clipboard

The reliable fallback was MIUI's clipboard panel:

1. Focus any text field.
2. Open the keyboard clipboard button.
3. Read the entries from the clipboard list.

Observed MIUI clipboard selectors:

- clipboard trigger area: `com.miui.phrase:id/input_bottom_layout_right`
- clipboard entry item: `com.miui.phrase:id/clipboard_text_item_top`

Those entries contained the full Douyin share text, including the short URL.

## Notes App Workflow That Worked For Saving Links

The successful save path on this device was:

1. Launch Xiaomi Notes: `com.miui.notes`
2. Tap `创建笔记`
3. A mind-note editor opened instead of a plain text note
4. Fill the title field first
5. Tap the body node area to create a dynamic editor
6. Input the body text
7. Tap `返回` to save and return to the notes list

Important detail:

- The note editor was a web-based mind note screen, not a plain native note editor.
- The title field was a real `EditText` with resource id `title`.
- The body field did not exist until the content area was tapped.
- After tapping the body area, a dynamic `EditText` appeared with a generated id such as `1e2aa1f5-b0bb-417e-88bf-c68ed7c20a6b`.

Observed app/activity pair for the editor:

- package: `com.miui.notes`
- activity: `.ui.activity.WebViewBrainActivity`

Observed save verification:

- returning to `.ui.NotesListActivity`
- title visible in note list
- body preview visible in note list

## Data Already Collected

Collected outputs are already in the project:

- [data/douyin_10_videos.json](C:\Users\idiot\Documents\android-ai-automation\data\douyin_10_videos.json)
- [data/douyin_tcm_summer_links.json](C:\Users\idiot\Documents\android-ai-automation\data\douyin_tcm_summer_links.json)

These files can be reused as reference samples for future prompt shaping or parser checks.

## Pitfalls And How To Recover

### Pitfall 1. Starting From A Multi-Video Screen

Symptom:

- Multiple videos or cards appear on one screen.
- Counts and metadata are noisy or belong to the wrong item.

Fix:

- Tap into a single video detail page first.
- Verify the activity is `UltraDetailActivity`.

### Pitfall 2. Using The Home Search Box

Symptom:

- Search tap misses the target.
- MIUI side UI or another overlay steals the interaction.

Fix:

- Use the deep-link search route.

### Pitfall 3. Assuming Screenshot-Only Understanding Is Enough

Symptom:

- Hard to identify exact UI nodes, counts, or actions consistently.

Fix:

- Use UI hierarchy as the primary input.
- Treat screenshots as secondary fallback only.

### Pitfall 4. Clipboard Command Fails

Symptom:

- `adb shell cmd clipboard get` returns `No shell command implementation.`

Fix:

- Read the copied share text through the MIUI keyboard clipboard panel.

### Pitfall 5. Notes App Opens Mind-Map Mode

Symptom:

- New note opens in a web-style mind note editor.
- Body input does not seem to exist at first.

Fix:

1. Fill the title field.
2. Tap the empty body area.
3. Wait for the dynamic `EditText` to appear.
4. Then call `send_keys(...)`.

### Pitfall 6. Fast Reconnects Cause Automation Service Problems

Symptom:

- `uiautomator2.exceptions.AccessibilityServiceAlreadyRegisteredError`

Fix:

- Avoid parallel reconnects to the same phone.
- Reuse the same live device session where possible.
- Keep actions sequential.

### Pitfall 7. Ultra-Fast Actions Look Robotic

Symptom:

- Taps, swipes, and transitions happen too fast.
- This increases the chance of app anti-abuse suspicion and unstable state.

Fix:

- Keep randomized human-like delays enabled.
- Wait for page transitions before the next action.

## Recommended Operating Rules For Future Runs

1. First verify ADB, then verify current package/activity, then act.
2. For Douyin search tasks, use the deep-link search route by default.
3. For content collection, enter single-video detail view before swiping.
4. Prefer selector-based interactions. Use coordinates only as fallback.
5. If a flow breaks, inspect the current UI tree before guessing.
6. If link extraction fails, check whether the share panel path changed before reworking the parser.
7. If notes saving fails, remember the body editor may be dynamic and created only after a tap.

## Quick Triage Order

When the next Douyin run goes wrong, inspect in this order:

1. Is the device still `device` in `adb devices -l`?
2. Is the current package/activity what we expect?
3. Are we on search results or a single-video detail page?
4. Did the target node exist in the UI dump?
5. Did a MIUI overlay or keyboard change the visible UI?
6. Did clipboard access fail because shell clipboard is unsupported?
7. Did we move too quickly and outrun the UI transition?

## Current Best-Known Outcome

The current best-known successful result from this repo state is:

1. Browse Douyin on a physical phone through ADB + uiautomator2.
2. Swipe through single-video detail pages with human-like delays.
3. Read author and interaction counts from the UI tree.
4. Search for `中医夏季养生`.
5. Find three videos with at least `1万` likes.
6. Copy their links.
7. Save those links into Xiaomi Notes on the phone.
