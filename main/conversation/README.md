# The conversation package

This package decides what the robot says. `main.py` handles the microphone, speech-to-text and text-to-speech; it hands us a sentence and we hand back the sentence the robot should say. Everything in between lives here.

The whole thing is a small state machine. The robot is always in exactly one state, every state is its own class in `states/`, and a state decides what to answer and which state comes next.

## The big picture

```
ONBOARDING -> BEFORE -> BEFORE_SCORING -> DURING -> AFTER_SCORING -> AFTER -> BEFORE
                                                          |            ^
                                                          v            |
                                                   BREATHING_OFFER ----+
```

`ONBOARDING` is skipped when we already know the patient. `BREATHING_OFFER` only happens when the tension score after the exercise is 7 or higher. After the session is closed we go back to `BEFORE`, so the robot can start another session without a restart.

## What main.py calls

`ConversationManager` (in `conversationManager.py`) is the only class `main.py` needs.

| Method | When to call it |
|---|---|
| `get_introduction()` | Once at startup. Returns the greeting. For a new patient it already includes the first onboarding question. |
| `generate_response(text)` | Every time the patient said something. Returns what the robot says. |
| `handle_button(name)` | When the Arduino sends `start` or `pause`. Returns text to say, or `None` if the press changes nothing. |
| `on_response_spoken()` | After the robot has finished speaking. This is what actually starts the siren (see below). |
| `handle_siren_finished()` | When the siren has played all its cycles. Returns the text that ends the exercise, or `None` if it was already ended. |
| `shutdown()` | When the robot is switched off. Stops the siren and saves a session that was cut short. |

The constructor takes an optional `on_siren_finished` callback. It is called from the siren thread when the siren is done, so `main.py` should only use it to put an event on a queue and do the real work on its own thread.

### Why the siren starts in on_response_spoken

When the patient gives their first score, the robot answers "Genoteerd, een 6. ... Succes!". The siren must not play over that. So the state only sets `siren_pending = True`, and the manager starts the siren the next time `on_response_spoken()` is called. If the patient presses pause in between, the siren starts and is paused straight away.

## The states

Every state has a `handle(text)` method. The text arrives as the speech recognizer wrote it; most states lowercase it first.

### ONBOARDING (`states/onboarding.py`)
Asks the five questions from `onboardingDataHelper.py` one at a time (name, age, phobia, how they calm down, what they are proud of). Answers are stored exactly as said, with the original capitalisation. After the last one it writes a row to `user_data.csv` and moves to `BEFORE`.

### BEFORE (`states/before.py`)
Waits for the patient to start. These phrases move on to `BEFORE_SCORING`: "start", "kunnen starten", "kunnen beginnen", "ik ben er klaar voor". The start button does the same. It also answers two questions about open assignments and the next appointment, but those answers are placeholders for now.

### BEFORE_SCORING (`states/beforeScoring.py`)
Looks for a score from 1 to 10. If there isn't one, it asks again. If there is, it starts the session timer, goes to `DURING` and sets `siren_pending`.

### DURING (`states/during.py`)
The exercise. The siren runs by itself; this state only reacts to what the patient says.

| Patient says | What happens |
|---|---|
| "ik wil stoppen", "ik ben klaar", "kunnen we afronden" | Ends the exercise, asks for the second score |
| "pauze" | Pauses the siren and the exercise |
| "verder", "doorgaan", "start" (while paused) | Continues |
| "moeilijk", "zwaar", "lastig" | Encouragement, nothing changes |
| anything else | A short reminder that the session is going on |

The stop phrases are checked first, so "ik wil stoppen, het is zwaar" really stops. The pause and resume buttons call the same `pause()` and `resume()` methods as the voice commands. The exercise also ends when the siren finishes, through `handle_siren_finished()`.

### AFTER_SCORING (`states/afterScoring.py`)
Asks for the second score. At `HIGH_TENSION_THRESHOLD` (7) or above it goes to `BREATHING_OFFER`, otherwise straight to the pride question.

### BREATHING_OFFER (`states/breathingOffer.py`)
Asks whether the patient wants a breathing exercise. "Ja" speaks the exercise from `responses.py` and continues with the pride question. "Nee" skips it. Anything else gets the question again.

### AFTER (`states/after.py`)
Asks what the patient is proud of. The first answer is always taken as the answer to that question, whatever words are in it, and the robot replies with `pride_reply()`. After that it asks whether to close the session: "ja" or "afsluiten" saves the session, starts a fresh `SessionData` and goes back to `BEFORE`; "nee" keeps the session open.

## How the patient's words are understood

`parsing.py` has the three helpers that every state uses.

- **`parse_score(text)`** finds a digit from 1 to 10 first, then Dutch number words ("zeven"). The word "een" only counts as 1 when it is the whole sentence, because otherwise every "een" in normal speech would be read as a score.
- **`is_yes(text)`** matches ja, jawel, graag, oke/oké, prima, zeker, doe maar.
- **`is_no(text)`** matches nee, nu niet, liever niet, hoeft niet.

### Quick answers
`quickAnswer.py` handles small talk that works in any state: "hallo"/"hoi", "hoe laat", "wie ben je", "dank"/"bedankt". The manager checks these before the current state, except when the state says it is waiting for an answer (`awaits_answer()` returns `True`). That is the case during onboarding, the breathing offer and the pride question, so that someone answering "hoi" to "wat is je naam" doesn't get a greeting back instead of being registered.

## What a state can use

Each state gets the manager as `self.ctx`:

| Attribute | What it is |
|---|---|
| `ctx.state` | The current state. Assign a `SessionState` to switch. |
| `ctx.session` | The `SessionData` of the current session: scores, pride answer, timing, paused flag |
| `ctx.siren` | The `SirenPlayer` |
| `ctx.siren_pending` | Set to `True` to start the siren after the robot finishes speaking |
| `ctx.storage` | Reads and writes the csv files |
| `ctx.onboarding`, `ctx.user_data` | Onboarding progress and the known patient |
| `ctx.handlers` | Dict of all state handlers, to call something in another state |
| `ctx.save_session()` | Writes the finished session to `session_results.csv` |

`session.py` holds one session's data in the `SessionData` dataclass. `begin()` starts the timer, `elapsed()` gives the time as text, and `to_row()` makes the csv row. A new session starts with a new `SessionData()`.

## Saved data

Both files are in `user/` and are only appended to.

- `user_data.csv`: one row per onboarding. On startup the last row is the current patient. If the file doesn't exist, the robot starts with onboarding.
- `session_results.csv`: `date, name, before-score, after-score, session-duration, proud-of`. The duration is the time of the exercise only, not the time spent on the questions around it. A session that is interrupted is still saved by `shutdown()`.

## An example run

```
Robot:   Hallo! Ik ben de robot hond van team calmstep. ... Wat is je naam?     (ONBOARDING)
Patient: Max
...                                                  (four more questions)
Robot:   Bedankt! Ik heb je gegevens opgeslagen. Zeg 'start' ...                -> BEFORE
Patient: start
Robot:   Voordat we beginnen: ... hoe hoog is je spanningsniveau?               -> BEFORE_SCORING
Patient: zes
Robot:   Genoteerd, een 6. Laten we beginnen met de sessie. Succes!             -> DURING
         (the robot finishes speaking, the siren starts)
Patient: pauze
Robot:   Oké. Neem gerust een pauze ...                                         (paused)
Patient: verder
Robot:   Welkom terug! We gaan weer verder met de oefening.
         (the siren is done)
Robot:   Je hebt het heel goed gedaan! ... hoe hoog is je spanningsniveau nu?   -> AFTER_SCORING
Patient: acht
Robot:   Genoteerd, een 8. Dat is nog best hoog. Zullen we samen ...            -> BREATHING_OFFER
Patient: ja
Robot:   Prima. Ga ontspannen zitten ... Kan je me in 1 zin vertellen waar je trots op bent ...   -> AFTER
Patient: ik heb doorgezet
Robot:   Doorzetten terwijl het spannend is ... Zullen we de sessie voor nu afsluiten?
Patient: ja
Robot:   Oke. De sessie is nu gestopt. ...                                      -> BEFORE
```

## Trying it without a microphone

You can talk to the conversation logic from the terminal. Run this from the `main/` folder (the siren still needs its audio file and libraries):

```python
from conversation.conversationManager import ConversationManager

c = ConversationManager()
print(c.get_introduction())
while True:
    print(c.generate_response(input("> ")))
    c.on_response_spoken()   # what main.py does when the robot stops talking
```

To see a siren that finishes, you can call `c.handle_siren_finished()` yourself while in the `DURING` state.

## Things to watch out for

- **Quick answers use plain substring matching.** In `DURING`, "ik wil stoppen, dank je" is answered with "Graag gedaan!" and the exercise does not stop, because "dank" is caught first. The same goes for a score sentence that contains "hoi". If this turns out to be annoying in practice, the fix is to let `DURING`, `BEFORE_SCORING` and `AFTER_SCORING` also return `True` from `awaits_answer()`.
- **"voortgang" is checked before the pride answer.** If someone's pride answer contains that word, they get the progress reply and their answer is not stored.
- **The first number wins.** "Ik zat op een 6 maar nu een 8" is read as 6.
- **Placeholders:** the 80% progress, "3 opdrachten" and the appointment date are hard coded and not read from anywhere.

## Adding or changing a state

1. Add a value to `SessionState` in `sessionStates.py`.
2. Write a class in `states/` that inherits from `StateHandler`, sets `state = SessionState.NAME` and implements `handle(text)`. Override `awaits_answer()` if it asks the patient a question.
3. Add the class to `ALL_STATES` in `states/__init__.py`.
4. Set `ctx.state = SessionState.NAME` from the state that should lead to it.

Only change the wording of what the robot says inside the states themselves (or in `responses.py` for the breathing exercise and pride replies), so all the texts stay easy to find.