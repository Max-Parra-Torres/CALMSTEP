"""The getting-to-know questions for a new patient (goes in conversation/)."""
import datetime
import time

ONBOARDING_QUESTIONS = [
    ("Wat is je naam?", "name"),
    ("Wat is je leeftijd?", "age"),
    ("Wat is je fobie?", "phobia"),
    ("Hoe kalmeer je jezelf na een therapie sessie?", "how-to-calm-down-after-session"),
    ("Waar ben je trots op?", "what-are-you-proud-of"),
]

# Column names of user_data.csv
USER_FIELDS = [key for _, key in ONBOARDING_QUESTIONS] + ["timing-of-session"]


class Onboarding:
    def __init__(self):
        self.step = 0
        self.started = False          # True once the first question has been asked
        self.started_at = None
        self.answers = {}

    def start(self) -> str:
        """Marks the onboarding as started and returns the first question."""
        self.started = True
        self.started_at = time.time()
        return ONBOARDING_QUESTIONS[0][0]

    def answer(self, text: str) -> str | None:
        """Stores the answer to the current question.
        Returns the next question, or None when all questions are answered."""
        key = ONBOARDING_QUESTIONS[self.step][1]
        self.answers[key] = text
        self.step += 1

        if self.step < len(ONBOARDING_QUESTIONS):
            return ONBOARDING_QUESTIONS[self.step][0]

        # How long the getting-to-know took (from the first question)
        seconds = int(time.time() - self.started_at)
        self.answers["timing-of-session"] = str(datetime.timedelta(seconds=seconds))
        return None