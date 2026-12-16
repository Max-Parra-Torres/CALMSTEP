from conversation.parsing import SCORE_PROMPT_RETRY, parse_score
from conversation.responses import BREATHING_OFFER
from conversation.stateHandler import SessionState, StateHandler

# From this tension score (1-10) after the exercise the robot offers a breathing exercise
HIGH_TENSION_THRESHOLD = 7


class AfterScoringState(StateHandler):
    """Asks for the tension score after the exercise."""
    state = SessionState.AFTER_SCORING

    def handle(self, text: str) -> str:
        score = parse_score(text.lower())
        if score is None:
            return SCORE_PROMPT_RETRY

        self.ctx.session.after_score = score
        confirmation = f"Genoteerd, een {score}. "

        # Stress is still high: offer a breathing exercise before closing the session
        if score >= HIGH_TENSION_THRESHOLD:
            self.ctx.state = SessionState.BREATHING_OFFER
            return confirmation + BREATHING_OFFER
        return self.ctx.handlers[SessionState.AFTER].ask_pride_question(confirmation)