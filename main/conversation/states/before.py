from conversation.stateHandler import SessionState, StateHandler


class BeforeState(StateHandler):
    """Waiting for the patient to start the session."""
    state = SessionState.BEFORE

    def handle(self, text: str) -> str:
        q = text.lower()
        if "start" in q or "kunnen starten" in q or "kunnen beginnen" in q or "ik ben er klaar voor" in q:
            self.ctx.state = SessionState.BEFORE_SCORING
            return "Voordat we beginnen: op een schaal van 1 tot 10, hoe hoog is je spanningsniveau op dit moment?"
        if "hoeveel" in q and "opdrachten" in q:
            return "Je hebt momenteel 3 opdrachten openstaan."
        if "vervolg afspraak" in q or "volgende afspraak" in q:
            return "Je volgende afspraak is op 15 december om 14:00 uur."

        return "We zijn nog niet begonnen met de sessie. Zeg 'start' of druk op de startknop om te beginnen."