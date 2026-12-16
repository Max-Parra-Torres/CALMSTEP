from conversation.parsing import SCORE_PROMPT_RETRY, parse_score
from conversation.stateHandler import SessionState, StateHandler


class BeforeScoringState(StateHandler):
    """Asks for the tension score before the exercise, then starts the exercise."""
    state = SessionState.BEFORE_SCORING

    def handle(self, text: str) -> str:
        score = parse_score(text.lower())
        if score is None:
            return SCORE_PROMPT_RETRY

        ctx = self.ctx
        ctx.session.begin(score)
        ctx.state = SessionState.DURING
        ctx.siren_pending = True     # the siren starts after the robot has said "Succes!" (on_response_spoken)
        return f"Genoteerd, een {score}. Laten we beginnen met de sessie. Succes!"