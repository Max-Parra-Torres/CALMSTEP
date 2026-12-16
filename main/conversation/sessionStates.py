from enum import Enum


class SessionState(Enum):
    ONBOARDING = "onboarding"
    BEFORE = "before"
    BEFORE_SCORING = "before_scoring"
    DURING = "during"
    AFTER_SCORING = "after_scoring"
    BREATHING_OFFER = "breathing_offer"   # high tension after the exercise: offer a breathing exercise
    AFTER = "after"