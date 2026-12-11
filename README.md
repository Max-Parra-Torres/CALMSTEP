# Project CALMSTEP

# Who we are

We are a team of developers passionate about creating innovative solutions.
We are currently following our minor in social robotics at the University of applied sciences in Utrecht.
Our team consists of 3 members:
Max, Nida and Sophia.

---

# Our Mission

In this project we aim to develop a social robot that (for now) helps dutch police officers with doing exposure therapy homework. (later this can be expanded to a more broad range of clients and use cases).
The robot will be able to guide the user through a series of exercises and provide feedback on their performance. 
The robot will also be able to track the user's progress over time and provide personalized recommendations for future exercises.

---

# General information
 
For summaries of what we learned you can go to the docs folder.
This will inform you of our current knowledge level regarding social robotis and HRI.
 
I think this goes without saying but make sure you download the requirements.txt file and install the necessary dependencies before running the project. 
You can do this by running the following command in your terminal:
```shell
pip install -r requirements.txt
```
 
I also recommend installing the [Omni Viewer plugin](https://plugins.jetbrains.com/plugin/28550-omni-viewer).
This plugin allows you to play audio files produced by the tools in this project right in your IDE.
Not necessary but it makes life a lot easier.
 
---
 
# Example Phrases
 
Here are some example phrases you can use to interact with the robot (in Dutch). The conversation is divided into the phases `Onboarding` (first use only), `Before`, `During`, and `After` the session.
 
### General Commands (Always work)
 
These work in every phase, except while the robot is waiting for an answer to one of its own questions (the onboarding questions and the "what are you proud of" question after a session).
 
- "Hallo" or "Hoi" - Greets the robot.
- "Hoe laat is het?" - Asks for the current time.
- "Wie ben je?" or "Stel jezelf voor" - Asks the robot to introduce itself.
- "Bedankt" - Thanks the robot.
 
### Before the Session
 
- "Hoeveel opdrachten heb ik?" - Checks open assignments.
- "Wanneer is mijn volgende afspraak?" - Checks the next appointment.
- "Start", "Kunnen we starten?" or "Ik ben er klaar voor" - Starts the therapy session (the robot first asks for your tension score, then moves to the `During` state).
 
### During the Session
 
- "Ik wil even pauze" - Requests a 5-minute break.
- "Verder" - Continues after a break.
- "Ik vind het moeilijk" or "Het is zwaar" - The robot will provide encouragement.
- "Ik ben klaar", "Kunnen we afronden?" or "Ik wil stoppen" - Ends the active exercise (the robot asks for your tension score again, then moves to the *After* state).
 
### After the Session
 
- "Ik ben trots op..." - Shares what you achieved during the session (the first thing you say after the score is taken as this answer).
- "Wat is mijn voortgang?" - Asks for a progress update.
- "Ja" or "Sessie afsluiten" - Closes the session completely
 
---
 
# Physical Buttons
 
The Arduino (see `twistKnob.py`) has four buttons. Each one does the same as a spoken command. For testing without the Arduino you can use the keyboard instead.
 
| Button | Keyboard | What it does |
|--------|----------|--------------|
| `mic_on` | Enter | Starts recording: the robot listens to what you say |
| `start` | `s` | Starts the session (same as saying "start"), or continues after a pause |
| `pause` | `p` | Pauses the exercise, press again to continue (same as saying "pauze" / "verder") |
| `off` | `q` | Turns the robot off. A session that was cut short is still saved |
 
---
 
# Example Flow
 
Below is a complete example of a conversation, from the very first use of the robot to the end of a session.
Everything the patient says is spoken after pressing the mic button (or Enter).
 
### 1. Onboarding (first use only)
 
The first time the robot is used it doesn't know the patient yet, so it gets to know them first.
The first thing the patient says only wakes the robot up. After that, every answer is stored in `user/user_data.csv`.
On the next start the robot recognizes the patient and skips this part.
 
| Patient | Robot |
|---------|-------|
| "Hallo" | "Wat is je naam?" |
| "Max" | "Wat is je leeftijd?" |
| "35" | "Wat is je fobie?" |
| "Sirenes" | "Hoe kalmeer je jezelf na een therapie sessie?" |
| "Ik luister naar muziek" | "Waar ben je trots op?" |
| "Dat ik hier ben" | "Bedankt! Ik heb je gegevens opgeslagen. Zeg 'start' of druk op de startknop om de sessie te beginnen." |
 
### 2. Before the session
 
The patient can ask a few things, then starts the session. Before the exercise begins the robot takes a first tension score (1 to 10).
Numbers can be said as digits or words ("7" or "zeven").
 
| Patient | Robot |
|---------|-------|
| "Hoeveel opdrachten heb ik?" | "Je hebt momenteel 3 opdrachten openstaan." |
| "Ik ben er klaar voor" *(or the start button)* | "Voordat we beginnen: op een schaal van 1 tot 10, hoe hoog is je spanningsniveau op dit moment?" |
| "Een 7" | "Genoteerd, een 7. Laten we beginnen met de sessie. Succes!" |
 
### 3. During the session
 
The siren plays while the exercise is running. The patient can ask for a break at any time.
While the session is paused the siren stays off.
 
| Patient | Robot |
|---------|-------|
| "Ik vind het moeilijk" | "Het is heel normaal dat dit moeilijk of zwaar aanvoelt. Je doet het hartstikke goed door toch door te zetten. Neem even de tijd als je dat nodig hebt." |
| "Kunnen we even pauze nemen?" *(or the pause button)* | "Ja, dat kunnen we doen! Neem gerust een pauze en vergeet niet je ademhalingsoefeningen te doen. Over 5 minuten gaan we weer door. Druk op de start- of pauzeknop, of zeg 'verder' als je eerder klaar bent." |
| "Verder" *(or the start/pause button)* | "Welkom terug! We gaan weer verder met de oefening." |
| "Ik wil stoppen" | "Je hebt het heel goed gedaan! Voordat we afsluiten: op een schaal van 1 tot 10, hoe hoog is je spanningsniveau nu?" |
 
### 4. After the session
 
The robot takes a second tension score and asks what the patient is proud of.
 
| Patient | Robot |
|---------|-------|
| "Een 4" | "Genoteerd, een 4. Kan je me in 1 zin vertellen waar je trots op bent van wat je tijdens deze sessie hebt bereikt?" |
| "Ik ben trots dat ik de oefening heb volgehouden" | "Dat is inderdaad iets om heel trots op te zijn. Goed gedaan! Zullen we de sessie voor nu afsluiten?" |
| "Ja" | "Oke. De sessie is nu gestopt. Je hebt het heel goed gedaan! Nu is het tijd om je hoofd even leeg te maken. Zet je favoriete podcast op en maak een lekkere wandeling." |
 
The results of the session (date, name, both tension scores, how long the exercise took and what the patient was proud of) are saved in `user/session_results.csv`.
The robot is now back in the `Before` state, ready for the next session.
 
### The flow in short
 
```
Onboarding (first use only)
        |
        v
     Before  <-----------------------------+
        | "start" / start button           |
        v                                  |
  Before scoring (tension 1-10)            |
        |                                  |
        v                                  |
     During  <--> Paused                   |
        | "ik wil stoppen"                 |
        v                                  |
  After scoring (tension 1-10)             |
        |                                  |
        v                                  |
      After (pride question) --- "ja" -----+
```
 