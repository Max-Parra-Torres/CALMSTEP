import os
import csv
import time
import re
from enum import Enum
import datetime
from siren import play_siren_driving_by


class SessionState(Enum):
    ONBOARDING = "onboarding"
    BEFORE = "before"
    BEFORE_SCORING = "before_scoring"
    DURING = "during"
    AFTER_SCORING = "after_scoring"
    AFTER = "after"


# TODO: The first time the robot is turned on it needs to "get to know" the patient. Look at the requirements to know what exactly needs to be added!
# TODO: Add siren sound that plays when the session is started and the patient confirmed that they are ready
class ConversationManager:
    def __init__(self):
        self.state = SessionState.BEFORE
        self.user_data = {}
        self.onboarding_step = 0
        self.start_time = time.time()
        self.before_score = None
        self.after_score = None
        self.paused = False  # True while an exercise is paused (voice or pause button)
        self.onboarding_questions = [
            ("Wat is je naam?", "name"),
            ("Wat is je leeftijd?", "age"),
            ("Wat is je fobie?", "phobia"),
            ("Hoe kalmeer je jezelf na een therapie sessie?", "how-to-calm-down-after-session"),
            ("Waar ben je trots op?", "what-are-you-proud-of")
        ]
        self.user_folder = "user"
        if not os.path.exists(self.user_folder):
            os.makedirs(self.user_folder)

    # ------------------------------------------------------------------
    # Physical buttons (events come from physical_buttons.py via main.py)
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

    def _pause_session(self, confirmation_text: str = "Oké. ") -> str:
        self.paused = True
        return (f"{confirmation_text}"
                "Neem gerust een pauze en vergeet niet je ademhalingsoefeningen te doen. "
                "Over 5 minuten gaan we weer door. "
                "Druk op de start- of pauzeknop, of zeg 'verder' als je eerder klaar bent.")

    def _resume_session(self) -> str:
        self.paused = False
        return "Welkom terug! We gaan weer verder met de oefening."

    # ------------------------------------------------------------------

    def generate_response(self, question: str) -> str:
        # If it's the very first interaction, return the first onboarding question
        if self.state == SessionState.ONBOARDING and self.onboarding_step == 0:
            return self.onboarding_questions[0][0]

        q = question.lower()

        # Answers that can always trigger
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
            return self._handle_onboarding_state(q)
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

    def _handle_onboarding_state(self, q: str) -> str:
        # Store the answer to the previous question
        if self.onboarding_step < len(self.onboarding_questions):
            key = self.onboarding_questions[self.onboarding_step][1]
            self.user_data[key] = q
            self.onboarding_step += 1

            if self.onboarding_step < len(self.onboarding_questions):
                return self.onboarding_questions[self.onboarding_step][0]
            else:
                self.user_data["timing-of-session"] = self._get_session_duration()
                self._save_user_data()
                self.state = SessionState.BEFORE
                return "Bedankt! Ik heb je gegevens opgeslagen. Zeg 'start' of druk op de startknop om de sessie te beginnen."
        return "We zijn al klaar met de kennismaking."

    def _save_user_data(self):
        file_path = os.path.join(self.user_folder, "user_data.csv")
        fieldnames = [q[1] for q in self.onboarding_questions] + ["timing-of-session"]
        file_exists = os.path.isfile(file_path)
        with open(file_path, 'a', newline='') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            if not file_exists:
                writer.writeheader()
            writer.writerow(self.user_data)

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
        match = re.search(r'[1-5]', q)  # Check if the q contains a valid number 1-5
        if match:
            self.before_score = int(match.group())
            self.state = SessionState.DURING
            self.paused = False
            self.start_time = time.time()  # Reset timer for the actual session
            return f"Genoteerd, een {self.before_score}. Laten we beginnen met de sessie. Succes!"

        return "Ik kon geen getal vinden. Kun je een cijfer van 1 tot 10 geven voor je spanningsniveau?"

    def _handle_during_state(self, q: str) -> str:
        # Play siren sound and flash lights (not while the exercise is paused)
        if not self.paused:
            play_siren_driving_by()

        # Continue after a pause by voice (same as the start/pause button)
        if self.paused and ("verder" in q or "doorgaan" in q or "start" in q):
            return self._resume_session()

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
        if "ik ben klaar" in q or "kunnen we afronden" in q or "ik wil stoppen" in q:
            self.state = SessionState.AFTER
            self.paused = False
            # TODO: Implement a way to respond to the sentence of the patient
            return ("Je hebt het heel goed gedaan! "
                    "Kan je me in 1 zin vertellen waar je trots op bent wat je tijdens deze sessie hebt bereikt.")

        if self.paused:
            return "We hebben pauze. Druk op de start- of pauzeknop, of zeg 'verder' om door te gaan."

        return "We zijn nu bezig met de sessie. Neem je tijd. Als je wilt stoppen, zeg dan 'Ik wil stoppen'."

    def _handle_after_scoring_state(self, q: str) -> str:
        match = re.search(r'[1-5]', q)  # Check if the q contains a valid number 1-5
        if match:
            self.after_score = int(match.group())
            self.state = SessionState.AFTER
            return f"Genoteerd, een {self.after_score}. "

    def _handle_after_state(self, q: str) -> str:
        if "trots" in q or "bereikt" in q or "goed" in q:
            return "Dat is inderdaad iets om heel trots op te zijn. Goed gedaan! Zullen we de sessie voor nu afsluiten?"
        if "voortgang" in q:
            return ("Je voortgang is goed! Je hebt 80% van je opdrachten voltooid. "
                    "Denk eraan om je huiswerk regelmatig te maken en je voortgang bij te houden. "
                    "Blijf zo doorgaan! ")
        if "ja" in q or "afsluiten" in q:
            self.state = SessionState.BEFORE
            return ("Oke. De sessie is nu gestopt. "
                    "Je hebt het heel goed gedaan! "
                    "Nu is het tijd om je hoofd even leeg te maken. "
                    "Zet je favoriete podcast op en maak een lekkere wandeling. ")
        if "nee" in q:
            return "Oké, we sluiten nog niet af. Wat wil je nog bespreken?"

        return "De sessie is afgerond. Wil je de sessie afsluiten? Zeg ja of nee."
