from enum import Enum
import datetime

class SessionState(Enum):
    FIRST = "first"
    BEFORE = "before"
    DURING = "during"
    AFTER = "after"

# TODO: The first time the robot is turned on it needs to "get to know" the patient. Look at the requirements to know what exactly needs to be added!
# TODO: Implement user scoring at beginning and end of session to see how it went
# TODO: Add siren sound that plays when the session is started and the patient confirmed that they are ready
class ConversationManager:
    def __init__(self):
        self.state = SessionState.BEFORE # Always start in BEFORE state

    def generate_response(self, question: str) -> str:
        q = question.lower()

        if not q:
            return "Ik heb je niet goed verstaan."

        # General comments that always work
        if "hallo" in q or "hoi" in q:
            return "Hallo! Hoe kan ik je helpen?"
        if "hoe laat" in q:
            now = datetime.datetime.now().strftime("%H:%M")
            return f"Het is nu {now}."
        if "wie ben je" in q or "stel jezelf" in q or "je bent" in q:
            return ("Ik ben de toekomstige therapie robot die nederlandse politieagenten moet helpen met het maken van blootstellingstherapie huiswerk. "
                    "Ik ben er klaar voor om de wereld een betere plek te maken samen met team calmstep! ")
        if "dank" in q or "bedankt" in q:
            return "Graag gedaan!"

        # Specific logic per fase of the session
        if self.state == SessionState.BEFORE:
            return self._handle_before_state(q)
        elif self.state == SessionState.DURING:
            return self._handle_during_state(q)
        elif self.state == SessionState.AFTER:
            return self._handle_after_state(q)

        return f"Je zei: {question}. Daar heb ik nog geen antwoord op."

    def _handle_before_state(self, q: str) -> str:
        if "kunnen starten" in q or "kunnen beginnen" in q or "ik ben er klaar voor" in q:
            self.state = SessionState.DURING
            return "Goed om te horen. Laten we beginnen met de sessie."
        if "hoeveel" in q and "opdrachten" in q:
            return "Je hebt momenteel 3 opdrachten openstaan."
        if "vervolg afspraak" in q or "volgende afspraak" in q:
            return "Je volgende afspraak is op 15 juni om 14:00 uur."
        
        return "We zijn nog niet begonnen met de sessie. Zeg 'start' om te beginnen."

    def _handle_during_state(self, q: str) -> str:
        if "pauze" in q:
            if "kan" in q or "kunnen" in q:
                confirmation_text = "Ja, dat kunnen we doen! "
            elif "mag" in q or "mogen" in q:
                confirmation_text = "Ja, dat mag zeker! "
            else:
                confirmation_text = "Oké. "
            return (f"{confirmation_text}"
                    "Neem gerust een pauze en vergeet niet je ademhalingsoefeningen te doen. "
                    "Over 5 minuten gaan we weer door. ")
        if "moeilijk" in q or "zwaar" in q or "lastig" in q:
            return ("Het is heel normaal dat dit moeilijk of zwaar aanvoelt. "
                    "Je doet het hartstikke goed door toch door te zetten. Neem even de tijd als je dat nodig hebt.")
        if "ik ben klaar" in q or "kunnen we afronden" in q or "ik wil stoppen" in q:
            self.state = SessionState.AFTER
            # TODO: Implement a way to respond to the sentence of the patient
            return ("Je hebt het heel goed gedaan! "
                    "Kan je me in 1 zin vertellen waar je trots op bent wat je tijdens deze sessie hebt bereikt.")
        
        return "We zijn nu bezig met de sessie. Neem je tijd. Als je wilt stoppen, zeg dan 'Ik wil stoppen'."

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
