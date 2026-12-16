import re

from conversation.responses import PRIDE_QUESTION, pride_reply
from conversation.session import SessionData
from conversation.stateHandler import SessionState, StateHandler


class AfterState(StateHandler):
    """The wrap-up: the "what are you proud of" question, then closing the session."""
    state = SessionState.AFTER

    def awaits_answer(self) -> bool:
        return not self.ctx.session.pride_answered

    def ask_pride_question(self, prefix: str = "") -> str:
        """Moves to this state and asks the pride question (used after the scoring / breathing offer)."""
        self.ctx.state = SessionState.AFTER
        self.ctx.session.pride_answered = False
        return prefix + PRIDE_QUESTION

    def handle(self, text: str) -> str:
        q = text.lower()
        ctx = self.ctx

        if re.search(r'\bvoortgang\b', q):
            return ("Je voortgang is goed! Je hebt 80% van je opdrachten voltooid. "
                    "Denk eraan om je huiswerk regelmatig te maken en je voortgang bij te houden. "
                    "Blijf zo doorgaan! ")

        # The first answer after the scoring is the answer to the "what are you proud of" question.
        # (Handled by state, not by keywords, so a pride sentence can't be mistaken for "ja"/"nee".)
        if not ctx.session.pride_answered:
            ctx.session.pride_answered = True
            ctx.session.pride_answer = q
            return pride_reply(q)

        if re.search(r'\b(ja|afsluiten)\b', q):
            ctx.save_session()
            ctx.session = SessionData()
            ctx.state = SessionState.BEFORE
            return ("Oke. De sessie is nu gestopt. "
                    "Je hebt het heel goed gedaan! "
                    "Nu is het tijd om je hoofd even leeg te maken. "
                    "Zet je favoriete podcast op en maak een lekkere wandeling. ")
        if re.search(r'\bnee\b', q):
            return "Oké, we sluiten nog niet af. Wat wil je nog bespreken?"

        return "De sessie is afgerond. Wil je de sessie afsluiten? Zeg ja of nee."