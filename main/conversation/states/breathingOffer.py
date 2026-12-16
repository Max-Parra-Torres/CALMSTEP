from conversation.parsing import is_no, is_yes
from conversation.responses import BREATHING_RETRY, breathing_exercise
from conversation.stateHandler import SessionState, StateHandler


class BreathingOfferState(StateHandler):
    """Tension is still high after the exercise: does the patient want a breathing exercise?"""
    state = SessionState.BREATHING_OFFER

    def awaits_answer(self) -> bool:
        return True

    def handle(self, text: str) -> str:
        q = text.lower()
        after = self.ctx.handlers[SessionState.AFTER]
        if is_yes(q):
            return after.ask_pride_question(breathing_exercise() + " ")
        if is_no(q):
            return after.ask_pride_question("Geen probleem. ")
        return BREATHING_RETRY