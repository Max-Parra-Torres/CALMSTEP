from conversation.onboardingDataHelper import USER_FIELDS
from conversation.sessionStates import SessionState
from conversation.stateHandler import StateHandler


class OnboardingState(StateHandler):
    """Getting to know a new patient: asks the onboarding questions one by one."""
    state = SessionState.ONBOARDING

    def awaits_answer(self) -> bool:
        return True

    def handle(self, text: str) -> str:
        ctx = self.ctx
        # The very first interaction: ask the first question (nothing to store yet)
        if not ctx.onboarding.started:
            return ctx.onboarding.start()

        next_question = ctx.onboarding.answer(text.strip())  # keep the original capitalisation
        if next_question:
            return next_question

        ctx.user_data = ctx.onboarding.answers
        ctx.storage.save_user(ctx.user_data, USER_FIELDS)
        ctx.state = SessionState.BEFORE
        return "Bedankt! Ik heb je gegevens opgeslagen. Zeg 'start' of druk op de startknop om de sessie te beginnen."