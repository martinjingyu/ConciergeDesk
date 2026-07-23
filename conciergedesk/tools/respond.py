from __future__ import annotations

from .registry import json_result, registry


def _respond_to_user(args: dict, runtime: dict) -> str:
    message = str(args.get("message") or "").strip()
    runtime["final_response"] = message
    return json_result(success=True, message="Final response captured")


def _talk_to_user(args: dict, runtime: dict) -> str:
    """Mechanically identical to respond_to_user (same runtime["final_response"] slot,
    same "end the turn" effect) -- exists only because chief's own respond_to_user is
    ambiguous during a talk_to_chief-triggered turn: is this text the answer TO THE
    STAFF who asked, or a question chief needs to bounce back TO THE REAL USER because
    it doesn't actually know? talk_to_chief (tools/staff.py) inspects which of these
    two tools chief actually called and shapes its own result to the calling staff
    accordingly, instead of always assuming "this is a usable answer" -- see its
    _last_turn_used_talk_to_user() helper."""
    message = str(args.get("message") or "").strip()
    runtime["final_response"] = message
    return json_result(success=True, message="Question for the user captured -- ending this turn.")


registry.register(
    "respond_to_user",
    {
        "description": (
            "Finish the current turn and send a final response to the user. "
            "Use this after completing the requested work, saving files, or reaching a clear blocker."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "message": {
                    "type": "string",
                    "description": "The final user-facing answer. Mention saved report paths and any blockers.",
                }
            },
            "required": ["message"],
        },
    },
    _respond_to_user,
)

registry.register(
    "talk_to_user",
    {
        "description": (
            "Finish the current turn by asking the REAL user a question, as opposed to "
            "answering one -- use this instead of respond_to_user specifically when you've "
            "decided, mid-turn, that you're missing something only the user can supply (not "
            "something inferable from memory/files/other staff) and need to ask rather than "
            "guess. This matters most when this turn was triggered by a staff member's own "
            "talk_to_chief call: respond_to_user in that context is captured as your answer "
            "TO THAT STAFF MEMBER, but talk_to_user signals this is actually a question for "
            "the user, so the staff member doesn't mistake it for a usable fact."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "message": {
                    "type": "string",
                    "description": "The question, addressed to the user in your own words.",
                }
            },
            "required": ["message"],
        },
    },
    _talk_to_user,
)
