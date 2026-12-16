from typing import Callable

from siren import SirenPlayer                # siren.py sits outside the package
from .onboardingDataHelper import Onboarding
from .session import SessionData
from .quickAnswer import quick_answer
from .sessionStates import SessionState
from .states import ALL_STATES
from .storage import Storage


class ConversationManager:
    """Glue between main.py and the conversation states.
    Each state has its own handler in the states/ package; this class owns the shared things
    (session data, siren, storage), routes what the patient says to the handler of the current
    state, and handles the physical buttons and the siren events."""

    def __init__(self, on_siren_finished: Callable[[], None] | None = None):
        # on_siren_finished is called (from the siren thread) when all siren cycles are done.
        # main.py uses it to put a "siren_done" event on its queue.
        self.on_siren_finished = on_siren_finished
        self.siren = SirenPlayer()
        self.siren.preload()              # build the siren audio now, so the exercise starts without delay
        self.siren_pending = False        # True when the siren should start as soon as the robot stops speaking

        self.storage = Storage("user")
        self.onboarding = Onboarding()
        self.session = SessionData()
        self.user_data = self.storage.load_last_user() or {}

        self.handlers = {cls.state: cls(self) for cls in ALL_STATES}

        # Known patient -> skip onboarding. First time the robot is used -> get to know the patient.
        self.state = SessionState.BEFORE if self.user_data else SessionState.ONBOARDING

    @property
    def paused(self) -> bool:
        return self.session.paused

    @paused.setter
    def paused(self, value: bool):
        self.session.paused = value

    # ------------------------------------------------------------------
    # What the patient says
    # ------------------------------------------------------------------
    def generate_response(self, question: str) -> str:
        handler = self.handlers[self.state]

        # Shortcuts can always trigger (not while the patient is answering a question)
        if not handler.awaits_answer():
            answer = quick_answer(question.lower())
            if answer:
                return answer

        return handler.handle(question.strip())

    # ------------------------------------------------------------------
    # Physical buttons (events come from twistKnob.py via main.py)
    # 'mic_on' and 'off' are handled in main.py (record audio / shut down).
    # ------------------------------------------------------------------
    def handle_button(self, button: str) -> str | None:
        """Returns the text the robot should say, or None if the press changes nothing."""
        during = self.handlers[SessionState.DURING]

        if button == "start":
            # While paused, start continues the exercise
            if self.paused:
                return during.resume()
            # Same as the patient saying "start"
            if self.state == SessionState.BEFORE:
                return self.handlers[SessionState.BEFORE].handle("start")
            return None

        if button == "pause":
            if self.state != SessionState.DURING:
                return "Pauzeren kan alleen tijdens een oefening."
            # The pause button toggles: pause <-> continue
            return during.resume() if self.paused else during.pause()

        return None

    # ------------------------------------------------------------------
    # Introduction, siren and shutdown (called by main.py)
    # ------------------------------------------------------------------
    def get_introduction(self) -> str:
        """What the robot says when the program starts: it introduces itself.
        A new patient is then immediately asked the first onboarding question."""
        intro = ("Hallo! Ik ben de robot hond van team calmstep. "
                 "Ik help je met je huiswerk voor de blootstellingstherapie. "
                 "Woef! ")

        if self.state == SessionState.ONBOARDING:
            return (intro +
                    "Omdat we elkaar nog niet kennen, stel ik je eerst een paar vragen. " +
                    self.onboarding.start())

        return intro + "Fijn dat je er weer bent! Zeg 'start' of druk op de startknop om de sessie te beginnen."

    def on_response_spoken(self):
        """Call after the robot has finished speaking. Starts the siren if the exercise was just started
        (so the siren never plays over the robot's voice)."""
        if self.siren_pending:
            self.siren_pending = False
            if self.state == SessionState.DURING:
                self.siren.start(self.on_siren_finished)
                if self.paused:               # the patient paused before the siren could start
                    self.siren.pause()

    def handle_siren_finished(self) -> str | None:
        """Call when the siren has played all its cycles. Ends the exercise and asks for the second score.
        Returns None if the exercise was already ended (for example the patient said 'ik wil stoppen')."""
        if self.state != SessionState.DURING:
            return None
        return self.handlers[SessionState.DURING].end()

    def shutdown(self):
        """Call when the robot is turned off: stops the siren and saves a session that was cut short."""
        self.siren.stop()
        self.save_session()

    # ------------------------------------------------------------------
    def save_session(self):
        """Writes the session results to session_results.csv (once per session)."""
        if not self.session.active:
            return
        self.storage.save_session(self.session.to_row(self.user_data.get("name", "")))
        self.session.active = False