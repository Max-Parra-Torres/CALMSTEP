"""Data of one exercise session (from the first score until the results are saved)."""
import datetime
import time
from dataclasses import dataclass, field

SESSION_FIELDS = ["date", "name", "before-score", "after-score", "session-duration", "proud-of"]


@dataclass
class SessionData:
    before_score: int | None = None
    after_score: int | None = None
    pride_answer: str | None = None
    pride_answered: bool = False      # False until the patient answered the "what are you proud of" question
    active: bool = False              # True from the start of an exercise until its results are saved
    started_at: datetime.datetime | None = None
    duration: str | None = None       # exercise time, set when the exercise ends
    paused: bool = False              # True while an exercise is paused (voice or pause button)
    start_time: float = field(default_factory=time.time)

    def begin(self, before_score: int):
        """The exercise starts now."""
        self.before_score = before_score
        self.paused = False
        self.active = True
        self.started_at = datetime.datetime.now()
        self.start_time = time.time()  # reset timer for the actual session

    def elapsed(self) -> str:
        return str(datetime.timedelta(seconds=int(time.time() - self.start_time)))

    def to_row(self, name: str) -> dict:
        return {
            "date": self.started_at.strftime("%Y-%m-%d %H:%M"),
            "name": name,
            "before-score": self.before_score,
            "after-score": self.after_score,
            # If the session was cut short during the exercise the end time is "now"
            "session-duration": self.duration or self.elapsed(),
            "proud-of": self.pride_answer or "",
        }