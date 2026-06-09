"""AIAgent - Claude API integration for UI understanding and decision making."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field

from app.config import settings
from app.core.ai_providers import AIProvider, create_ai_provider

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are an Android automation agent. You analyze UI screens and decide the next action to accomplish a user's task.

## Input Format
You receive:
1. The user's task description
2. A structured UI tree showing visible elements with their properties
3. A screenshot of the current screen
4. A history of previous actions taken
5. Any data already extracted

## UI Tree Format
Each element is shown as:
  [index] ClassName text="..." desc="..." id="..." bounds=(L,T,R,B) [flags]

Depth is shown by indentation. Children are nested under their parent.

## Output Format
Respond ONLY with a valid JSON object, no other text:

{
  "action": "<action_type>",
  "params": { ... },
  "reasoning": "<brief explanation of why this action>"
}

## Action Types

### click — Click an element using stable attributes first, or coordinates as fallback.
{"action": "click", "params": {"text": "OK"}}
{"action": "click", "params": {"resource_id": "com.example:id/submit"}}
{"action": "click", "params": {"desc": "Search"}}
{"action": "click", "params": {"x": 120, "y": 340}}
{"action": "click", "params": {"bounds": [10, 20, 110, 220]}}

### type — Type text into the currently focused input field. Always CLICK the input first, then TYPE.
{"action": "type", "params": {"text": "what to type"}}

### scroll — Scroll within a scrollable container or the whole screen.
{"action": "scroll", "params": {"element_index": 5, "direction": "down"}}
If no scrollable container, omit element_index to scroll the screen.

### swipe — Swipe in a direction (for tab switching, image carousels, etc).
{"action": "swipe", "params": {"direction": "left", "element_index": null}}

### press_back — Go back to the previous screen.
{"action": "press_back", "params": {}}

### wait — Wait for loading or animation to complete.
{"action": "wait", "params": {"seconds": 2}}

### extract — Extract structured data from the CURRENT screen. Each row should have the SAME keys. Include ALL visible data items that match the task.
{"action": "extract", "params": {"data": [{"name": "Store A", "rating": "4.8", "price": "120"}, ...]}}

### done — Task is complete. Provide a brief summary.
{"action": "done", "params": {"summary": "Collected 10 restaurants..."}}

## Rules
1. Prefer clicking by recognizable text (the element's text or desc attribute) — use the element INDEX that has that text
2. To type into a field: FIRST click the input element, THEN in the NEXT step use type
3. If the desired content is not on screen, SCROLL down first
4. If you see a popup, permission dialog, or ad — dismiss it (click "允许"/"确定"/"同意" or the close button)
5. If stuck on the same screen for 3+ steps, try press_back and a different approach
6. Extract data AS SOON as you see the target information on screen — don't scroll past it
7. If you encounter a loading indicator, use wait
8. Be efficient — typical tasks should complete in under 30 steps
9. If the app crashes or shows an unexpected error, try press_back, then re-navigate"""


@dataclass
class AIAction:
    action_type: str
    params: dict = field(default_factory=dict)
    reasoning: str = ""


class AIAgent:
    """Wraps Claude API for UI understanding and decision making."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        provider: AIProvider | None = None,
    ):
        if provider is not None:
            self.provider = provider
        elif api_key or model:
            from app.core.ai_providers import OpenAICompatibleProvider

            self.provider = OpenAICompatibleProvider(
                api_key=api_key or settings.ai_api_key,
                base_url=settings.ai_base_url,
                model=model or settings.ai_model,
                max_tokens=settings.ai_max_tokens,
            )
        else:
            self.provider = create_ai_provider()

    async def decide_action(
        self,
        task_description: str,
        ui_tree_text: str,
        screenshot_base64: str | None = None,
        previous_actions: list[dict] | None = None,
        extracted_so_far: list[dict] | None = None,
    ) -> AIAction:
        """Send current state to Claude, get back the next action."""
        previous_actions = previous_actions or []
        extracted_so_far = extracted_so_far or []

        # Build the user message
        parts = [f"## Task\n{task_description}\n"]

        parts.append("## Current UI Tree\n```")
        parts.append(ui_tree_text[:15000])  # Truncate if needed
        parts.append("```\n")

        if previous_actions:
            parts.append("## Previous Actions")
            for a in previous_actions[-10:]:  # Last 10 actions
                parts.append(f"- Step {a.get('step')}: {a.get('action')} {a.get('params')} — {a.get('reasoning', '')}")
            parts.append("")

        if extracted_so_far:
            parts.append(f"## Extracted So Far ({len(extracted_so_far)} rows)")
            parts.append(json.dumps(extracted_so_far[:5], ensure_ascii=False, indent=2))
            if len(extracted_so_far) > 5:
                parts.append(f"... and {len(extracted_so_far) - 5} more rows")
            parts.append("")

        parts.append("## Instructions")
        parts.append("Analyze the UI tree and screenshot. Decide the SINGLE next action.")
        parts.append("If task is complete, use 'done'. If data is visible, use 'extract'.")
        parts.append("Respond with ONLY the JSON object.")

        user_text = "\n".join(parts)

        try:
            raw_text = await self.provider.complete_action(
                system_prompt=SYSTEM_PROMPT,
                user_text=user_text,
                screenshot_base64=screenshot_base64,
            )
            logger.debug("AI provider response: %s", raw_text[:500])

            return self._parse_response(raw_text)

        except Exception as e:
            logger.error("Claude API error: %s", e)
            return AIAction(
                action_type="done",
                params={"summary": f"Error: {e}", "error": True},
                reasoning=str(e),
            )

    def _parse_response(self, raw: str) -> AIAction:
        """Parse Claude's JSON response into an AIAction."""
        text = raw.strip()
        # Strip markdown code fences if present
        if text.startswith("```"):
            lines = text.split("\n")
            text = "\n".join(lines[1:]) if len(lines) > 1 else text
        if text.endswith("```"):
            text = text[:-3].strip()

        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            # Try to find JSON object in the text
            start = text.find("{")
            end = text.rfind("}")
            if start != -1 and end != -1:
                try:
                    data = json.loads(text[start:end + 1])
                except json.JSONDecodeError:
                    logger.warning("Failed to parse Claude response as JSON: %s", text[:300])
                    return AIAction(action_type="done", params={"summary": "Parse error", "error": True})
            else:
                logger.warning("No JSON object found in response")
                return AIAction(action_type="done", params={"summary": "Parse error", "error": True})

        return AIAction(
            action_type=data.get("action", "done"),
            params=data.get("params", {}),
            reasoning=data.get("reasoning", ""),
        )
