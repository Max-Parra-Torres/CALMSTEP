"""Texts the robot says that are built from the patient's answers:
the breathing exercise and the reply to "what are you proud of"."""
import re

PRIDE_QUESTION = "Kan je me in 1 zin vertellen waar je trots op bent van wat je tijdens deze sessie hebt bereikt?"
CLOSING_QUESTION = "Zullen we de sessie voor nu afsluiten?"

BREATHING_OFFER = ("Dat is nog best hoog. Zullen we samen een korte ademhalingsoefening doen "
                   "om wat rustiger te worden? Zeg ja of nee.")
BREATHING_RETRY = "Wil je samen een ademhalingsoefening doen? Zeg ja of nee."

_NUMBER_WORDS = ["één", "twee", "drie", "vier", "vijf", "zes", "zeven", "acht", "negen", "tien"]


def _count(n: int) -> str:
    return ", ".join(_NUMBER_WORDS[:n])


def breathing_exercise(rounds: int = 3, inhale: int = 4, hold: int = 2, exhale: int = 6) -> str:
    """A spoken breathing exercise: in through the nose, hold, slowly out through the mouth.
    The counting and the '...' give the patient time; a longer exhale calms the body down."""
    text = [f"Prima. Ga ontspannen zitten en laat je schouders zakken. We doen dit samen {rounds} keer."]
    for _ in range(rounds):
        text.append(f"Adem langzaam in door je neus... {_count(inhale)}. "
                    f"Houd vast... {_count(hold)}. "
                    f"Adem rustig uit door je mond... {_count(exhale)}.")
    text.append("Goed zo. Hopelijk voel je je nu wat rustiger.")
    return " ".join(text)


# (pattern, reply): the first pattern that occurs in the patient's answer decides the reply.
_PRIDE_THEMES = [
    (r"\b(niets|niks|weet het niet|weet niet|geen idee|nergens)\b",
     "Dat is helemaal oké. Dat je er vandaag was en de oefening hebt gedaan, is al iets om trots op te zijn."),
    (r"\b(doorgezet|volgehouden|doorgegaan|uitgehouden|doorstaan|niet gestopt)\b",
     "Doorzetten terwijl het spannend is, is precies waar deze oefening om draait. Dat is echt knap van je!"),
    (r"\b(durfde|gedurfd|aangedurfd|aangegaan|gestart|begonnen|stap|eng)\b",
     "Het is niet makkelijk om te beginnen met iets wat spannend is. Dat je die stap hebt gezet, is dapper!"),
    (r"\b(rustig|kalm|ontspannen|ademhaling|geademd)\b",
     "Wat fijn dat je rustig kon blijven. Dat is iets wat je steeds beter gaat leren, en je laat nu al zien dat het kan!"),
    (r"\b(gelukt|gedaan|afgemaakt|voltooid|volbracht|geslaagd|beter)\b",
     "Wat goed dat het gelukt is! Dit is weer een stap vooruit."),
]
_PRIDE_DEFAULT = "Dat is inderdaad iets om heel trots op te zijn. Goed gedaan!"


def pride_reply(answer: str) -> str:
    """Responds to the patient's sentence about what they are proud of, and asks to close the session."""
    answer = answer.lower()
    for pattern, reply in _PRIDE_THEMES:
        if re.search(pattern, answer):
            return f"{reply} {CLOSING_QUESTION}"
    return f"{_PRIDE_DEFAULT} {CLOSING_QUESTION}"