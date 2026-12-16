"""Decides which emotion the robot dog shows, from where the conversation is."""
from conversation.sessionStates import SessionState
from conversation.states.afterScoring import HIGH_TENSION_THRESHOLD


def emotion_for_conversation(cm) -> str:
    """cm is the ConversationManager. Call this AFTER it produced a response, so the state is up to date.
    Returns one of: happy, calm, curious, concerned, sleepy (the emotions robot_window.py can draw)."""
    state = cm.state
    session = cm.session

    if state == SessionState.DURING:
        return "sleepy" if session.paused else "calm"      # relaxed during a pause, steady during the exercise
    if state == SessionState.BREATHING_OFFER:
        return "concerned"                                 # tension is still high: the dog cares
    if state == SessionState.AFTER_SCORING:
        return "happy"                                     # "Je hebt het heel goed gedaan!"
    if state == SessionState.AFTER:
        if session.pride_answered:
            return "happy"                                 # proud of the patient, session almost closed
        still_tense = (session.after_score or 0) >= HIGH_TENSION_THRESHOLD
        return "calm" if still_tense else "curious"        # after a breathing exercise: calm; else curious
    if state in (SessionState.ONBOARDING, SessionState.BEFORE_SCORING):
        return "curious"                                   # asking questions
    return "happy"                                         # greeting / waiting for "start"