# ruff: noqa: ARG001  (firme fisse dei callback del Claude Agent SDK)
"""Agente di sviluppo: Claude Agent SDK (dipendenza facoltativa «dev-agent»). Ogni chiamata a uno strumento
passa da un hook PreToolUse collegato a policy.check_tool; tutto ciò che chiederebbe un permesso è negato."""

from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any, Protocol

from searchjob.ai.roles import ROLES_DIR

Check = Callable[[str, dict], str | None]
MAX_TURNS = 40
MAX_BUDGET_USD = 2.0


class DevAgent(Protocol):
    def run(self, task: str, cwd: Path, check: Check, on_event: Callable[[str], None]) -> None: ...


def make_hook(check: Check, on_event: Callable[[str], None]) -> Callable[..., Awaitable[dict[str, Any]]]:
    async def hook(data: dict[str, Any], tool_use_id: str | None, context: Any) -> dict[str, Any]:
        name, args = str(data.get("tool_name") or ""), dict(data.get("tool_input") or {})
        reason = check(name, args)
        if reason:
            on_event(f"Bloccato {name}: {reason}")
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                       "permissionDecision": "deny" if reason else "allow",
                                       **({"permissionDecisionReason": reason} if reason else {})}}
    return hook


class ClaudeSdkAgent:
    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    def run(self, task: str, cwd: Path, check: Check, on_event: Callable[[str], None]) -> None:
        import anyio
        from claude_agent_sdk import (
            AssistantMessage,
            ClaudeAgentOptions,
            ClaudeSDKClient,
            HookMatcher,
            PermissionResultDeny,
            ResultMessage,
            TextBlock,
            ToolUseBlock,
        )

        async def deny_rest(name: str, args: dict, context: Any) -> PermissionResultDeny:
            return PermissionResultDeny(message="Permesso non concesso nella modalità sviluppatore")

        options = ClaudeAgentOptions(
            cwd=str(cwd), setting_sources=[], max_turns=MAX_TURNS, max_budget_usd=MAX_BUDGET_USD,
            system_prompt={"type": "preset", "preset": "claude_code",
                           "append": (ROLES_DIR / "sviluppatore" / "system.md").read_text(encoding="utf-8")},
            disallowed_tools=["WebFetch", "WebSearch", "Task"],
            hooks={"PreToolUse": [HookMatcher(matcher=None, hooks=[make_hook(check, on_event)])]},  # type: ignore[list-item]
            can_use_tool=deny_rest, env={"ANTHROPIC_API_KEY": self.api_key})

        async def main() -> None:
            async with ClaudeSDKClient(options=options) as client:
                await client.query(task)
                async for message in client.receive_response():
                    if isinstance(message, AssistantMessage):
                        for block in message.content:
                            if isinstance(block, TextBlock) and block.text.strip():
                                on_event(block.text.strip()[:300])
                            elif isinstance(block, ToolUseBlock):
                                target = block.input.get("file_path") or block.input.get("command") or ""
                                on_event(f"{block.name} {str(target)[:150]}")
                    elif isinstance(message, ResultMessage) and message.is_error:
                        raise RuntimeError(f"L'agente si è fermato: {message.subtype}")
        anyio.run(main)
