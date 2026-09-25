import pyttsx3

# Full documentation can be found here:
# https://pyttsx3.readthedocs.io/

# Single line usage with speak function:
# Uses default options and does not require engine initialization.
pyttsx3.speak('This is the default one line voice speaking.')

# Engine initialization
engine = pyttsx3.init()

client_name = 'John'

# Usage:
engine.say(f'Hello {client_name}!'
           f'Are you ready for your first session?')

# runAndWait is called by the engine to start an event loop, process all commands in the queue at the start of the loop, and then exit the loop.
engine.runAndWait()

