import os
import csv
import time
import re
from enum import Enum
import datetime
from typing import Callable
from siren import SirenPlayer

class SessionState(Enum):
    ONBOARDING = "onboarding"
    BEFORE = "before"
    BEFORE_SCORING = "before_scoring"
    DURING = "during"
    AFTER_SCORING = "after_scoring"
    AFTER = "after"


# Dutch number words the speech recognizer may write out instead of digits
# ("een" is handled separately in _parse_score because it is also the article "een")
SCORE_WORDS = {
    "één": 1, "twee": 2, "drie": 3, "vier": 4, "vijf": 5,
    "zes": 6, "zeven": 7, "acht": 8, "negen": 9, "tien": 10,
}

SCORE_PROMPT_RETRY = "Ik kon geen getal vinden. Kun je een cijfer van 1 tot 10 geven voor je spanningsniveau?"


class ConversationManager:
    def __init__(self, on_siren_finished: Callable[[], None] | None = None):
        # on_siren_finished is called (from the siren thread) when all siren cycles are done.
        # main.py uses it to put a "siren_done" event on its queue.
        self.on_siren_finished = on_siren_finished
        self.siren = SirenPlayer()
        self.siren.preload()              # build the siren audio now, so the exercise starts without delay
        self._siren_pending = False       # True when the siren should start as soon as the robot stops speaking

        self.user_folder = "user"
        if not os.path.exists(self.user_folder):
            os.makedirs(self.user_folder)

        self.user_data = {}
        self.onboarding_step = 0
        self.onboarding_started = False   # True once the first onboarding question has been asked
        self.onboarding_started_at = None
        self.start_time = time.time()
        self.before_score = None
        self.after_score = None
        self.pride_answer = None
        self.pride_answered = False       # False until the patient answered the "what are you proud of" question
        self.session_active = False       # True from the start of an exercise until its results are saved
        self.session_started_at = None
        self.session_duration = None
        self.paused = False  # True while an exercise is paused (voice or pause button)
        self.onboarding_questions = [
            ("Wat is je naam?", "name"),
            ("Wat is je leeftijd?", "age"),
            ("Wat is je fobie?", "phobia"),
            ("Hoe kalmeer je jezelf na een therapie sessie?", "how-to-calm-down-after-session"),
            ("Waar ben je trots op?", "what-are-you-proud-of")
        ]

        # Known patient -> skip onboarding. First time the robot is used -> get to know the patient.
        self.state = SessionState.BEFORE if self._load_user() else SessionState.ONBOARDING

    # ------------------------------------------------------------------
    # Physical buttons (events come from twistKnob.py via main.py)
    # 'mic_on' and 'off' are handled in main.py (record audio / shut down).
    # ------------------------------------------------------------------
    def handle_button(self, button: str) -> str | None:
        """Returns the text the robot should say, or None if the press changes nothing."""
        if button == "start":
            # While paused, start continues the exercise
            if self.paused:
                return self._resume_session()
            # Same as the patient saying "start"
            if self.state == SessionState.BEFORE:
                return self._handle_before_state("start")
            return None

        if button == "pause":
            if self.state != SessionState.DURING:
                return "Pauzeren kan alleen tijdens een oefening."
            # The pause button toggles: pause <-> continue
            if self.paused:
                return self._resume_session()
            return self._pause_session()

        return None

    def shutdown(self):
        """Call when the robot is turned off: stops the siren and saves a session that was cut short."""
        self.siren.stop()
        self._save_session_results()

    def get_introduction(self) -> str:
        """What the robot says when the program starts: it introduces itself.
        A new patient is then immediately asked the first onboarding question."""
        intro = ("Hallo! Ik ben de robot hond van team calmstep. "
                 "Ik help je met je huiswerk voor de blootstellingstherapie. "
                 "Woef! ")

        if self.state == SessionState.ONBOARDING:
            self.onboarding_started = True
            self.onboarding_started_at = time.time()
            return (intro +
                    "Omdat we elkaar nog niet kennen, stel ik je eerst een paar vragen. " +
                    self.onboarding_questions[0][0])

        return intro + "Fijn dat je er weer bent! Zeg 'start' of druk op de startknop om de sessie te beginnen."

    def on_response_spoken(self):
        """Call after the robot has finished speaking. Starts the siren if the exercise was just started
        (so the siren never plays over the robot's voice)."""
        if self._siren_pending:
            self._siren_pending = False
            if self.state == SessionState.DURING:
                self.siren.start(self.on_siren_finished)
                if self.paused:               # the patient paused before the siren could start
                    self.siren.pause()

    def handle_siren_finished(self) -> str | None:
        """Call when the siren has played all its cycles. Ends the exercise and asks for the second score.
        Returns None if the exercise was already ended (for example the patient said 'ik wil stoppen')."""
        if self.state != SessionState.DURING:
            return None
        return self._end_exercise()

    def _end_exercise(self) -> str:
        self.siren.stop()
        self.state = SessionState.AFTER_SCORING
        self.paused = False
        self.session_duration = self._get_session_duration()  # exercise time only
        return ("Je hebt het heel goed gedaan! "
                "Voordat we afsluiten: op een schaal van 1 tot 10, hoe hoog is je spanningsniveau nu?")

    def _pause_session(self, confirmation_text: str = "Oké. ") -> str:
        self.paused = True
        self.siren.pause()
        return (f"{confirmation_text}"
                "Neem gerust een pauze en vergeet niet je ademhalingsoefeningen te doen. "
                "Over 5 minuten gaan we weer door. "
                "Druk op de start- of pauzeknop, of zeg 'verder' als je eerder klaar bent.")

    def _resume_session(self) -> str:
        self.paused = False
        self.siren.resume()
        return "Welkom terug! We gaan weer verder met de oefening."

    # ------------------------------------------------------------------

    def _awaiting_free_text(self) -> bool:
        """True when the next thing the patient says is an answer to an open question,
        so it must not be caught by the always-on shortcuts (hallo, dank, ...)."""
        return (self.state == SessionState.ONBOARDING
                or (self.state == SessionState.AFTER and not self.pride_answered))

    def generate_response(self, question: str) -> str:
        # If it's the very first interaction, return the first onboarding question
        if self.state == SessionState.ONBOARDING and not self.onboarding_started:
            self.onboarding_started = True
            self.onboarding_started_at = time.time()
            return self.onboarding_questions[0][0]

        q = question.lower()

        # Answers that can always trigger (not while the patient is answering an open question)
        if not self._awaiting_free_text():
            if "hallo" in q or "hoi" in q:
                return "Hallo! Hoe kan ik je helpen?"
            if "hoe laat" in q:
                now = datetime.datetime.now().strftime("%H:%M")
                return f"Het is nu {now}."
            if "wie ben je" in q or "stel jezelf" in q or "je bent" in q:
                return (
                    "Ik ben de toekomstige therapie robot die nederlandse politieagenten moet helpen met het maken van blootstellingstherapie huiswerk. "
                    "Ik ben er klaar voor om de wereld een betere plek te maken samen met team calmstep! ")
            if "dank" in q or "bedankt" in q:
                return "Graag gedaan!"

        # Route based on state
        if self.state == SessionState.ONBOARDING:
            return self._handle_onboarding_state(question.strip())  # keep the original capitalisation
        elif self.state == SessionState.BEFORE:
            return self._handle_before_state(q)
        elif self.state == SessionState.BEFORE_SCORING:
            return self._handle_before_scoring_state(q)
        elif self.state == SessionState.DURING:
            return self._handle_during_state(q)
        elif self.state == SessionState.AFTER_SCORING:
            return self._handle_after_scoring_state(q)
        elif self.state == SessionState.AFTER:
            return self._handle_after_state(q)

    def _get_session_duration(self) -> str:
        duration_seconds = time.time() - self.start_time
        return str(datetime.timedelta(seconds=int(duration_seconds)))

    def _parse_score(self, q: str) -> int | None:
        """Finds a tension score from 1 to 10 in what the patient said ('7', 'zeven', '10')."""
        match = re.search(r'\b(10|[1-9])\b', q)
        if match:
            return int(match.group())
        match = re.search(r'\b(' + '|'.join(SCORE_WORDS) + r')\b', q)
        if match:
            return SCORE_WORDS[match.group()]
        if q.strip(" .,!?") == "een":
            return 1
        return None

    # ------------------------------------------------------------------
    # Onboarding / user data
    # ------------------------------------------------------------------
    def _load_user(self) -> bool:
        """Loads the last saved patient from user_data.csv. Returns False if nobody is known yet."""
        file_path = os.path.join(self.user_folder, "user_data.csv")
        if not os.path.isfile(file_path):
            return False
        with open(file_path, newline='', encoding="utf-8", errors="replace") as csvfile:
            rows = list(csv.DictReader(csvfile))
        if not rows:
            return False
        self.user_data = dict(rows[-1])
        return True

    def _handle_onboarding_state(self, answer: str) -> str:
        # Store the answer to the previous question
        if self.onboarding_step < len(self.onboarding_questions):
            key = self.onboarding_questions[self.onboarding_step][1]
            self.user_data[key] = answer
            self.onboarding_step += 1

            if self.onboarding_step < len(self.onboarding_questions):
                return self.onboarding_questions[self.onboarding_step][0]
            else:
                # How long the getting-to-know took (from the first question)
                seconds = int(time.time() - self.onboarding_started_at)
                self.user_data["timing-of-session"] = str(datetime.timedelta(seconds=seconds))
                self._save_user_data()
                self.state = SessionState.BEFORE
                return "Bedankt! Ik heb je gegevens opgeslagen. Zeg 'start' of druk op de startknop om de sessie te beginnen."
        return "We zijn al klaar met de kennismaking."

    def _save_user_data(self):
        file_path = os.path.join(self.user_folder, "user_data.csv")
        fieldnames = [q[1] for q in self.onboarding_questions] + ["timing-of-session"]
        file_exists = os.path.isfile(file_path)
        with open(file_path, 'a', newline='', encoding="utf-8") as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            if not file_exists:
                writer.writeheader()
            writer.writerow(self.user_data)

    # ------------------------------------------------------------------
    # Session results
    # ------------------------------------------------------------------
    def _save_session_results(self):
        if not self.session_active:
            return
        file_path = os.path.join(self.user_folder, "session_results.csv")
        fieldnames = ["date", "name", "before-score", "after-score", "session-duration", "proud-of"]
        file_exists = os.path.isfile(file_path)
        row = {
            "date": self.session_started_at.strftime("%Y-%m-%d %H:%M"),
            "name": self.user_data.get("name", ""),
            "before-score": self.before_score,
            "after-score": self.after_score,
            # If the session was cut short during the exercise the end time is "now"
            "session-duration": self.session_duration or self._get_session_duration(),
            "proud-of": self.pride_answer or "",
        }
        with open(file_path, 'a', newline='', encoding="utf-8") as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            if not file_exists:
                writer.writeheader()
            writer.writerow(row)
        self.session_active = False

    def _reset_session(self):
        self.before_score = None
        self.after_score = None
        self.pride_answer = None
        self.pride_answered = False
        self.session_duration = None
        self.session_started_at = None
        self.paused = False

    # ------------------------------------------------------------------
    # States
    # ------------------------------------------------------------------
    def _handle_before_state(self, q: str) -> str:
        if "start" in q or "kunnen starten" in q or "kunnen beginnen" in q or "ik ben er klaar voor" in q:
            self.state = SessionState.BEFORE_SCORING
            return "Voordat we beginnen: op een schaal van 1 tot 10, hoe hoog is je spanningsniveau op dit moment?"
        if "hoeveel" in q and "opdrachten" in q:
            return "Je hebt momenteel 3 opdrachten openstaan."
        if "vervolg afspraak" in q or "volgende afspraak" in q:
            return "Je volgende afspraak is op 15 december om 14:00 uur."

        return "We zijn nog niet begonnen met de sessie. Zeg 'start' of druk op de startknop om te beginnen."

    def _handle_before_scoring_state(self, q: str) -> str:
        score = self._parse_score(q)
        if score is None:
            return SCORE_PROMPT_RETRY

        self.before_score = score
        self.state = SessionState.DURING
        self.paused = False
        self.session_active = True
        self.session_started_at = datetime.datetime.now()
        self.start_time = time.time()  # Reset timer for the actual session
        self._siren_pending = True     # the siren starts after the robot has said "Succes!" (on_response_spoken)
        return f"Genoteerd, een {score}. Laten we beginnen met de sessie. Succes!"

    def _handle_during_state(self, q: str) -> str:
        # The siren is started by on_response_spoken() and ends the exercise by itself
        # (handle_siren_finished), so nothing has to be played here.

        # Continue after a pause by voice (same as the start/pause button)
        if self.paused and ("verder" in q or "doorgaan" in q or "start" in q):
            return self._resume_session()

        # Stopping comes first, so "ik wil stoppen, het is zwaar" really stops
        if "ik ben klaar" in q or "kunnen we afronden" in q or "ik wil stoppen" in q:
            return self._end_exercise()
        if "pauze" in q:
            if "kan" in q or "kunnen" in q:
                confirmation_text = "Ja, dat kunnen we doen! "
            elif "mag" in q or "mogen" in q:
                confirmation_text = "Ja, dat mag zeker! "
            else:
                confirmation_text = "Oké. "
            return self._pause_session(confirmation_text)
        if "moeilijk" in q or "zwaar" in q or "lastig" in q:
            return ("Het is heel normaal dat dit moeilijk of zwaar aanvoelt. "
                    "Je doet het hartstikke goed door toch door te zetten. Neem even de tijd als je dat nodig hebt.")

        if self.paused:
            return "We hebben pauze. Druk op de start- of pauzeknop, of zeg 'verder' om door te gaan."

        return "We zijn nu bezig met de sessie. Neem je tijd. Als je wilt stoppen, zeg dan 'Ik wil stoppen'."

    def _handle_after_scoring_state(self, q: str) -> str:
        score = self._parse_score(q)
        if score is None:
            return SCORE_PROMPT_RETRY

        self.after_score = score
        self.state = SessionState.AFTER
        self.pride_answered = False
        return (f"Genoteerd, een {score}. "
                "Kan je me in 1 zin vertellen waar je trots op bent van wat je tijdens deze sessie hebt bereikt?")

    def _handle_after_state(self, q: str) -> str:
        if re.search(r'\bvoortgang\b', q):
            return ("Je voortgang is goed! Je hebt 80% van je opdrachten voltooid. "
                    "Denk eraan om je huiswerk regelmatig te maken en je voortgang bij te houden. "
                    "Blijf zo doorgaan! ")

        # The first answer after the scoring is the answer to the "what are you proud of" question.
        # (Handled by state, not by keywords, so a pride sentence can't be mistaken for "ja"/"nee".)
        if not self.pride_answered:
            self.pride_answered = True
            self.pride_answer = q
            # TODO: Implement a way to respond to the sentence of the patient
            return "Dat is inderdaad iets om heel trots op te zijn. Goed gedaan! Zullen we de sessie voor nu afsluiten?"

        if re.search(r'\b(ja|afsluiten)\b', q):
            self._save_session_results()
            self._reset_session()
            self.state = SessionState.BEFORE
            return ("Oke. De sessie is nu gestopt. "
                    "Je hebt het heel goed gedaan! "
                    "Nu is het tijd om je hoofd even leeg te maken. "
                    "Zet je favoriete podcast op en maak een lekkere wandeling. ")
        if re.search(r'\bnee\b', q):
            return "Oké, we sluiten nog niet af. Wat wil je nog bespreken?"

        return "De sessie is afgerond. Wil je de sessie afsluiten? Zeg ja of nee."