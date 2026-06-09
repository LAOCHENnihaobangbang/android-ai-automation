import pytest

from app.core.ai_agent import AIAgent
from app.core.ai_providers import AIProvider


class FakeProvider(AIProvider):
    async def complete_action(self, *, system_prompt, user_text, screenshot_base64):
        assert "Android automation agent" in system_prompt
        assert "## Task" in user_text
        assert screenshot_base64 == "abc123"
        return '{"action": "wait", "params": {"seconds": 1}, "reasoning": "let the screen settle"}'


@pytest.mark.asyncio
async def test_ai_agent_uses_injected_provider_and_returns_ai_action():
    agent = AIAgent(provider=FakeProvider())

    action = await agent.decide_action(
        task_description="Wait briefly",
        ui_tree_text='[1] Button text="OK" bounds=(1,2,3,4)',
        screenshot_base64="abc123",
    )

    assert action.action_type == "wait"
    assert action.params == {"seconds": 1}
    assert action.reasoning == "let the screen settle"
