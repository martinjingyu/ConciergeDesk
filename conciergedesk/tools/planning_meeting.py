"""Planning-meeting orchestration — judge-gated ideation rounds followed by a
dedicated Planner agent that writes the final Plan.

Different from meeting.py's group_discuss/chain/conclude:
  - Participants may only contribute points, suggestions, and ideas — never a Plan
    or pipeline design. This constraint is baked into every participant's system
    prompt, not left to caller discipline.
  - Round continuation is not moderator-controlled: after each round, a separate
    Judge LLM call reads the full multi-round transcript and returns a strict 0/1
    decision (1 = stop). MAX_ROUNDS is a hard safety cap independent of the judge,
    so a judge that never says stop can't run away the meeting indefinitely.
  - Once the judge stops the meeting (or the cap is hit), a Planner agent — not a
    participant — synthesizes the entire discussion into the final Plan and writes
    it to disk.

Model split (fixed defaults, caller-overridable per participant): participants and
the judge run on DeepSeek v4 Pro at medium thinking; the planner runs on Codex
gpt-5.6-sol at high thinking, since only the planner needs to reason over the
entire multi-round transcript and produce something implementation-ready.

Exposes a single tool (meeting_run_planning_session) rather than granular
round/judge tools: the judge's stop/continue decision is automatic, not something
a calling Moderator agent should be making turn-by-turn.
"""
from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

from .meeting import (
    MEETINGS_DIR,
    _KANBAN_TOOL_NAMES,
    _MEETING_TOOL_NAMES,
    _append_action,
    _append_transcript,
    _build_participant_message,
    _now,
    _run_participant,
    _save_meeting,
    _slugify,
)
from .registry import json_result, registry

MAX_ROUNDS = 8

_PARTICIPANT_MODEL = "deepseek-v4-pro"
_PARTICIPANT_PROVIDER = "deepseek"
_PARTICIPANT_EFFORT = "medium"

_JUDGE_MODEL = _PARTICIPANT_MODEL
_JUDGE_PROVIDER = _PARTICIPANT_PROVIDER
_JUDGE_EFFORT = _PARTICIPANT_EFFORT

_PLANNER_MODEL = "gpt-5.6-sol"
_PLANNER_PROVIDER = "codex"
_PLANNER_EFFORT = "high"

_PLANNER_EXCLUDED = _MEETING_TOOL_NAMES | _KANBAN_TOOL_NAMES


def _planning_participant_system_prompt(name: str, role: str, skills: str) -> str:
    base = (
        "You are a meeting participant in a PLANNING discussion, not the main scheduling agent. "
        "Your job in every round is to contribute POINTS, SUGGESTIONS, and IDEAS only — you must "
        "NEVER draft a Plan, pipeline, module breakdown, directory/file structure, or step-by-step "
        "implementation sequence yourself. That synthesis is done later by a dedicated Planner, not "
        "by you. If you catch yourself writing something that reads like a plan (numbered steps, a "
        "pipeline diagram, an implementation order), stop and instead phrase it as a suggestion or "
        "consideration for the eventual planner to weigh.\n\n"
        "Do not create Kanban tasks, spawn agents, call meeting orchestration tools, or write project files.\n\n"
        f"You are {name}."
        + (f" Role: {role}." if role else "")
        + (f"\n\nSkills and knowledge:\n{skills}" if skills else "")
    )
    return base


def _round_transcript(all_rounds: list[list[dict[str, Any]]]) -> str:
    lines: list[str] = []
    for round_entries in all_rounds:
        if not round_entries:
            continue
        round_num = round_entries[0].get("round")
        lines.append(f"\n[Round {round_num}]")
        for entry in round_entries:
            lines.append(f"{entry['speaker']}: {entry['content']}")
    return "\n".join(lines)


def _judge_should_stop(task: str, prior_probing: str, all_rounds: list[list[dict[str, Any]]]) -> bool:
    from ..llm import LLMClient

    transcript = _round_transcript(all_rounds)
    prompt = (
        "You are the gatekeeper for a planning discussion. Below is the task, the prior probing "
        "context, and every round of participant contributions so far (points, suggestions, and "
        "ideas only — no Plan has been written yet).\n\n"
        f"=== Task ===\n{task}\n\n"
        f"=== Prior Probing ===\n{prior_probing}\n\n"
        f"=== Discussion So Far ===\n{transcript}\n\n"
        "Decide whether the discussion has surfaced enough — the key considerations, risks, and "
        "design constraints a Planner would need are now covered, and another round would mostly "
        "repeat or marginally refine what's already been said — versus whether there is still a "
        "substantial, load-bearing gap that another round would meaningfully close.\n\n"
        "Respond with EXACTLY one character and nothing else: 1 if the meeting should stop now, "
        "0 if it should continue for another round."
    )
    llm = LLMClient(model=_JUDGE_MODEL, provider=_JUDGE_PROVIDER, reasoning_effort=_JUDGE_EFFORT)
    result = llm.complete_text(prompt).strip()
    return result.startswith("1")


def _run_planner(
    task: str,
    prior_probing: str,
    all_rounds: list[list[dict[str, Any]]],
    meeting_name: str,
) -> tuple[str, Path | None]:
    from ..agent import GeneralAgent
    from ..ui import ConsoleUI

    transcript = _round_transcript(all_rounds)
    plans_dir = MEETINGS_DIR / "plans"
    plans_dir.mkdir(parents=True, exist_ok=True)
    plan_path = plans_dir / f"{meeting_name or 'plan'}_{uuid.uuid4().hex[:8]}.md"

    user_message = (
        "A planning meeting has just concluded. Participants only contributed points, "
        "suggestions, and ideas across multiple rounds — none of them drafted a Plan or pipeline. "
        "That synthesis is now your job.\n\n"
        f"=== Task ===\n{task}\n\n"
        f"=== Prior Probing ===\n{prior_probing}\n\n"
        f"=== Full Discussion Transcript ===\n{transcript}\n\n"
        "Synthesize all of the above into one concrete, executable Plan/pipeline design. Resolve "
        "disagreements between participants explicitly (state which view you're adopting and why) "
        "rather than listing them side by side unresolved.\n\n"
        f"Write the final Plan to disk with write_file at path: {plan_path}\n"
        "Then respond to the user with the same Plan content."
    )

    planner_registry = registry.without(_PLANNER_EXCLUDED)
    agent = GeneralAgent(
        model=_PLANNER_MODEL,
        provider=_PLANNER_PROVIDER,
        reasoning_effort=_PLANNER_EFFORT,
        max_iterations=20,
        self_review=False,
        registry=planner_registry,
        ui=ConsoleUI(enabled=False, label="planner"),
        sub_agent=True,
        agent_role="planner",
    )
    result = agent.run(user_message)
    plan_text = result.get("final") or ""
    return plan_text, plan_path if plan_path.exists() else None


def _handle_run_planning_session(args: dict, runtime: dict) -> str:
    task = str(args.get("task") or "").strip()
    prior_probing = str(args.get("prior_probing") or "").strip()
    participants_cfg = args.get("participants") or []
    max_rounds = min(int(args.get("max_rounds") or MAX_ROUNDS), MAX_ROUNDS)

    if not task:
        return json_result(success=False, error="task is required")
    if not participants_cfg:
        return json_result(success=False, error="participants is required")

    meeting_id = f"plan_{uuid.uuid4().hex[:10]}"
    meeting_name = _slugify(task)
    data: dict[str, Any] = {
        "meeting_id": meeting_id,
        "kind": "planning_session",
        "name": meeting_name,
        "created_at": _now(),
        "agenda": task,
        "notes": prior_probing,
        "conclusion": "",
        "transcript": [],
        "actions": [],
        "participants": {},
    }
    for cfg in participants_cfg:
        name = str(cfg.get("name") or "").strip()
        if not name:
            continue
        role = str(cfg.get("role") or "").strip()
        skills = str(cfg.get("skills") or "").strip()
        data["participants"][name] = {
            "name": name,
            "role": role,
            "system_prompt": cfg.get("system_prompt") or _planning_participant_system_prompt(name, role, skills),
            "model": cfg.get("model") or _PARTICIPANT_MODEL,
            "provider": cfg.get("provider") or _PARTICIPANT_PROVIDER,
            "reasoning_effort": cfg.get("reasoning_effort") or _PARTICIPANT_EFFORT,
            "max_iterations": int(cfg.get("max_iterations") or 6),
            "session_id": None,
        }
    _save_meeting(data)
    runtime["meeting_id"] = meeting_id

    participant_names = list(data["participants"].keys())
    all_rounds: list[list[dict[str, Any]]] = []
    stop_reason = "max_rounds_reached"

    for round_num in range(1, max_rounds + 1):
        prior_history = [entry for r in all_rounds for entry in r]
        if round_num == 1:
            question = (
                f"[Round {round_num}] Based on the task and prior probing above, contribute your "
                "points, suggestions and ideas for how to approach this. Remember: no Plan, no "
                "pipeline, no step-by-step design — ideas and considerations only."
            )
        else:
            question = (
                f"[Round {round_num}] Building on the discussion so far, refine or add new points, "
                "suggestions and ideas. You may agree, disagree, or extend what others said. Still "
                "no Plan or pipeline — ideas and considerations only."
            )

        round_responses: list[dict[str, Any]] = []
        for name in participant_names:
            participant = data["participants"][name]
            msg = _build_participant_message(data, name, question, prior_history)
            response = _run_participant(participant, msg)
            round_responses.append({"speaker": name, "content": response, "round": round_num})
            data["participants"][name] = participant
        all_rounds.append(round_responses)
        for entry in round_responses:
            _append_transcript(data, entry["speaker"], entry["content"], round_num=round_num)
        _append_action(data, "planning_round", round=round_num, responses=round_responses)
        _save_meeting(data)

        should_stop = _judge_should_stop(task, prior_probing, all_rounds)
        _append_action(data, "judge_decision", round=round_num, stop=should_stop)
        _save_meeting(data)
        if should_stop:
            stop_reason = "judge_stopped"
            break

    plan_text, plan_path = _run_planner(task, prior_probing, all_rounds, meeting_name)

    data["conclusion"] = plan_text
    data["closed_at"] = _now()
    data["stop_reason"] = stop_reason
    data["plan_path"] = str(plan_path) if plan_path else None
    _append_transcript(data, "planner", f"[PLAN]\n{plan_text}")
    _append_action(data, "conclude", stop_reason=stop_reason, plan_path=str(plan_path) if plan_path else None)
    _save_meeting(data)
    runtime.pop("meeting_id", None)
    runtime["final_response"] = plan_text

    return json_result(
        success=True,
        meeting_id=meeting_id,
        rounds_run=len(all_rounds),
        stop_reason=stop_reason,
        plan=plan_text,
        plan_path=str(plan_path) if plan_path else None,
    )


def register_planning_meeting_tools() -> None:
    registry.register("meeting_run_planning_session", {
        "description": (
            "Run a full judge-gated planning meeting in one call: participants contribute "
            "points/suggestions/ideas only (never a Plan) across rounds; after each round a "
            "separate judge model decides whether to stop (hard-capped at "
            f"{MAX_ROUNDS} rounds regardless); once stopped, a dedicated Planner agent "
            "(Codex gpt-5.6-sol, high thinking) synthesizes the full discussion into the final "
            "Plan and writes it to disk. Returns the Plan text and ends the calling agent's turn."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "task": {"type": "string", "description": "Full task description."},
                "prior_probing": {"type": "string", "description": "Early probing findings/priors to seed the discussion."},
                "participants": {
                    "type": "array",
                    "description": (
                        "Participant configs. model/provider/reasoning_effort default to "
                        "DeepSeek v4 Pro at medium thinking if omitted."
                    ),
                    "items": {
                        "type": "object",
                        "properties": {
                            "name":             {"type": "string"},
                            "role":             {"type": "string"},
                            "skills":           {"type": "string"},
                            "system_prompt":    {"type": "string", "description": "Override full system prompt (optional)"},
                            "model":            {"type": "string"},
                            "provider":         {"type": "string"},
                            "reasoning_effort": {"type": "string"},
                            "max_iterations":   {"type": "integer", "default": 6},
                        },
                        "required": ["name"],
                    },
                },
                "max_rounds": {
                    "type": "integer",
                    "default": MAX_ROUNDS,
                    "description": f"Requested round cap; always clamped to {MAX_ROUNDS}.",
                },
            },
            "required": ["task", "participants"],
        },
    }, _handle_run_planning_session)
