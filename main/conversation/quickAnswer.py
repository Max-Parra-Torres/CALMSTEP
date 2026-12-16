"""Answers that work in (almost) every state: greetings, the time, who the robot is, thanks."""
import datetime


def quick_answer(q: str) -> str | None:
    """Returns the robot's answer to a shortcut phrase in q (lowercase), or None if there is none."""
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
    return None