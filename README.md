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

Here are some example phrases you can use to interact with the robot (in Dutch). The conversation is divided into three phases: `Before`, `During`, and `After` the session.

### General Commands (Always work)

- "Hallo" or "Hoi" - Greets the robot.
- "Hoe laat is het?" - Asks for the current time.
- "Wie ben je?" or "Stel jezelf voor" - Asks the robot to introduce itself.
- "Bedankt" - Thanks the robot.

### Before the Session

- "Hoeveel opdrachten heb ik?" - Checks open assignments.
- "Wanneer is mijn volgende afspraak?" - Checks the next appointment.
- "Ik ben er klaar voor" or "Kunnen we afronden?" - Starts the therapy session (moves to the `During` state).

### During the Session

- "Ik wil even pauze" - Requests a 5-minute break.
- "Ik vind het moeilijk" or "Het is zwaar" - The robot will provide encouragement.
- "Ik ben klaar" or "We kunnen stoppen" - Ends the active session (moves to the *After* state).

### After the Session

- "Ik ben trots op..." - Shares what you achieved during the session.
- "Wat is mijn voortgang?" - Asks for a progress update.
- "Ja" or "Sessie afsluiten" - Closes the session completely
