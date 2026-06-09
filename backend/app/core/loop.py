"""Core automation loop: observe → decide → act → repeat."""

from __future__ import annotations

import asyncio
import base64
import logging
import random
import time
from collections.abc import AsyncGenerator, Callable, Awaitable
from dataclasses import dataclass, field

from app.config import settings
from app.core.ai_agent import AIAgent, AIAction
from app.core.action_executor import ActionExecutor
from app.core.device_manager import DeviceManager, Device
from app.core.ui_parser import UIParser

logger = logging.getLogger(__name__)


@dataclass
class StepResult:
    step: int
    action: dict
    extracted_data: list[dict] = field(default_factory=list)
    screenshot_b64: str | None = None
    success: bool = True


def human_reaction_delay_seconds(
    action_type: str,
    *,
    min_ms: int,
    max_ms: int,
    enabled: bool,
    rng: random.Random | None = None,
) -> float:
    """Return a human-like pre-action delay in seconds."""
    if not enabled or action_type in {"wait", "done"}:
        return 0.0

    low = max(0, min_ms)
    high = max(low, max_ms)

    # Slightly slower for actions that usually involve a little more attention.
    if action_type in {"type", "scroll", "swipe", "press_back"}:
        high += 400

    chooser = rng or random
    return chooser.uniform(low / 1000.0, high / 1000.0)


async def automation_loop(
    device: Device,
    task_description: str,
    device_manager: DeviceManager,
    ui_parser: UIParser,
    ai_agent: AIAgent,
    action_executor: ActionExecutor,
    max_steps: int = 50,
    on_step: Callable[[StepResult], Awaitable[None]] | None = None,
) -> tuple[list[dict], str]:
    """
    Core observe-decide-act loop.

    Yields StepResult at each step for real-time frontend updates.
    Returns (extracted_data, summary) at completion.
    """
    step = 0
    previous_actions: list[dict] = []
    extracted_data: list[dict] = []
    last_ui_tree_text: str = ""
    same_screen_count: int = 0
    step_delay = settings.step_delay_ms / 1000.0

    while step < max_steps:
        step += 1
        t_start = time.time()

        # ── 1. Observe ──
        screenshot_path = f"{settings.screenshots_dir}/task_{device.device_id}_step_{step}.png"
        screenshot_bytes = await device_manager.take_screenshot(device, screenshot_path)

        if screenshot_bytes is None:
            logger.warning("Step %d: screenshot failed", step)
            if on_step:
                await on_step(StepResult(step=step, action={"type": "error", "msg": "Screenshot failed"}, success=False))
            continue

        screenshot_b64 = base64.b64encode(screenshot_bytes).decode()

        xml_str = await action_executor.get_ui_hierarchy(device)
        ui_tree = ui_parser.parse_xml(xml_str)
        ui_tree_text = ui_parser.to_prompt_context(ui_tree)

        # Detect stuck state
        if ui_tree_text == last_ui_tree_text:
            same_screen_count += 1
        else:
            same_screen_count = 0
        last_ui_tree_text = ui_tree_text

        # ── 2. Decide ──
        if same_screen_count >= 3:
            # Stuck — tell Claude it needs to try something different
            action = AIAction(
                action_type="press_back",
                params={},
                reasoning="Stuck on same screen for 3+ steps, going back to try alternative",
            )
        else:
            action = await ai_agent.decide_action(
                task_description=task_description,
                ui_tree_text=ui_tree_text,
                screenshot_base64=screenshot_b64,
                previous_actions=previous_actions,
                extracted_so_far=extracted_data,
            )

        # ── 3. Execute ──
        if action.action_type == "done":
            logger.info("Task complete at step %d: %s", step, action.params.get("summary", ""))
            if on_step:
                await on_step(StepResult(
                    step=step,
                    action={"type": "done", "reasoning": action.reasoning, "params": action.params},
                    screenshot_b64=screenshot_b64,
                ))
            return extracted_data, action.params.get("summary", "Task completed")

        elif action.action_type == "extract":
            new_data = action.params.get("data", [])
            extracted_data.extend(new_data)
            logger.info("Step %d: extracted %d rows (total: %d)", step, len(new_data), len(extracted_data))

        else:
            reaction_delay = human_reaction_delay_seconds(
                action.action_type,
                min_ms=settings.human_reaction_min_ms,
                max_ms=settings.human_reaction_max_ms,
                enabled=settings.human_reaction_enabled,
            )
            if reaction_delay > 0:
                logger.info("Step %d: waiting %.2fs before %s", step, reaction_delay, action.action_type)
                await asyncio.sleep(reaction_delay)
            success = await action_executor.execute(device, action)
            if not success:
                logger.warning("Step %d: action %s failed", step, action.action_type)

        # ── 4. Record ──
        step_record = {
            "step": step,
            "action": action.action_type,
            "params": action.params,
            "reasoning": action.reasoning,
            "success": action.action_type in ("extract", "done") or True,
        }
        previous_actions.append(step_record)

        # ── 5. Notify ──
        if on_step:
            await on_step(StepResult(
                step=step,
                action={
                    "type": action.action_type,
                    "params": action.params,
                    "reasoning": action.reasoning,
                },
                extracted_data=extracted_data,
                screenshot_b64=screenshot_b64,
            ))

        elapsed = time.time() - t_start
        if elapsed < step_delay:
            await asyncio.sleep(step_delay - elapsed)

    logger.warning("Task reached max_steps (%d) without completing", max_steps)
    return extracted_data, f"Reached maximum steps ({max_steps})"
