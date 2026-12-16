from typing import TYPE_CHECKING

from conversation.sessionStates import SessionState

if TYPE_CHECKING:
    from conversation.conversationManager import ConversationManager


class StateHandler:
    """One state of the conversation. `handle` gets what the patient said and returns what the robot says.
    A handler reaches the rest of the robot (session data, siren, storage, other states) via `self.ctx`,
    which is the ConversationManager."""

    state: SessionState

    def __init__(self, ctx: "ConversationManager"):
        self.ctx = ctx

    def awaits_answer(self) -> bool:
        """True when the next thing the patient says is an answer to a question of the robot,
        so it must not be caught by the always-on shortcuts (hallo, dank, ...)."""
        return False

    def handle(self, text: str) -> str:
        raise NotImplementedError