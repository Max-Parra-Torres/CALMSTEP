import pyttsx3


engine = pyttsx3.init() # object creation

# Language

# Find available voices and their languages
print("Available voices:")
voices = engine.getProperty('voices')
for voice in voices:
    print(f"Voice: {voice.name}")

# Set voice to Dutch (if available)
voices = engine.getProperty('voices')
for voice in voices:
    print(voice.id, voice.name, voice.languages)

# RATE
rate = engine.getProperty('rate')   # getting details of current speaking rate
print (rate)                        # printing current voice rate
engine.setProperty('rate', 175)     # setting up new voice rate

# VOLUME
volume = engine.getProperty('volume')   # getting to know current volume level (min=0 and max=1)
print (volume)                          # printing current volume level
engine.setProperty('volume',1.0)        # setting up volume level  between 0 and 1

# VOICE
voices = engine.getProperty('voices')       # getting details of current voice
#engine.setProperty('voice', voices[0].id)  # changing index, changes voices. o for male
engine.setProperty('voice', voices[2].id)   # changing index, changes voices. 1 for female

message_nl = ("Hallo Wereld!"
              "Ik ben de stem van de toekomstige therapie robot die nederlandse politieagenten moet helpen met het maken van blootstellingstherapie huiswerk. " # Space after the `.` is needed for the voice not to say 'dot'
              "Ik ben er klaar voor om de wereld een betere plek te maken samen met team calmstep!")

message_en = ("Hello World!"
              "I'm going to be the voice of the future therapy robot helping dutch police officers with exposure therapy homework. " # Space after the `.` is needed for the voice not to say 'dot'
              "I am ready to make the world a better place together with team CALMSTEP!")

engine.say(message_nl)
engine.say('My current speaking rate is ' + str(rate))

# Saving Voice to a file
# On Linux, make sure that 'espeak-ng' is installed
engine.save_to_file(message_nl, 'recordings/mannelijke-stem-hallo-wereld.mp3')

engine.runAndWait()
engine.stop()