from conversation.stateHandler import SessionState, StateHandler


class DuringState(StateHandler):
    """The exercise itself. The siren is started by on_response_spoken() and ends the exercise by itself
    (handle_siren_finished), so nothing has to be played here. This class also holds the exercise
    controls (pause / resume / end) that the buttons and the siren use."""
    state = SessionState.DURING

    # ---- controls -----------------------------------------------------
    def pause(self, confirmation_text: str = "Oké. ") -> str:
        self.ctx.session.paused = True
        self.ctx.siren.pause()
        return (f"{confirmation_text}"
                "Neem gerust een pauze en vergeet niet je ademhalingsoefeningen te doen. "
                "Over 5 minuten gaan we weer door. "
                "Druk op de start- of pauzeknop, of zeg 'verder' als je eerder klaar bent.")

    def resume(self) -> str:
        self.ctx.session.paused = False
        self.ctx.siren.resume()
        return "Welkom terug! We gaan weer verder met de oefening."

    def end(self) -> str:
        ctx = self.ctx
        ctx.siren.stop()
        ctx.state = SessionState.AFTER_SCORING
        ctx.session.paused = False
        ctx.session.duration = ctx.session.elapsed()  # exercise time only
        return ("Je hebt het heel goed gedaan! "
                "Voordat we afsluiten: op een schaal van 1 tot 10, hoe hoog is je spanningsniveau nu?")

    # ---- what the patient says ----------------------------------------
    def handle(self, text: str) -> str:
        q = text.lower()
        paused = self.ctx.session.paused

        # Continue after a pause by voice (same as the start/pause button)
        if paused and ("verder" in q or "doorgaan" in q or "start" in q):
            return self.resume()

        # Stopping comes first, so "ik wil stoppen, het is zwaar" really stops
        if "ik ben klaar" in q or "kunnen we afronden" in q or "ik wil stoppen" in q:
            return self.end()
        if "pauze" in q:
            if "kan" in q or "kunnen" in q:
                confirmation_text = "Ja, dat kunnen we doen! "
            elif "mag" in q or "mogen" in q:
                confirmation_text = "Ja, dat mag zeker! "
            else:
                confirmation_text = "Oké. "
            return self.pause(confirmation_text)
        if "moeilijk" in q or "zwaar" in q or "lastig" in q:
            return ("Het is heel normaal dat dit moeilijk of zwaar aanvoelt. "
                    "Je doet het hartstikke goed door toch door te zetten. Neem even de tijd als je dat nodig hebt.")

        if paused:
            return "We hebben pauze. Druk op de start- of pauzeknop, of zeg 'verder' om door te gaan."

        return "We zijn nu bezig met de sessie. Neem je tijd. Als je wilt stoppen, zeg dan 'Ik wil stoppen'."