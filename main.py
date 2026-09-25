import pyttsx3


engine = pyttsx3.init()

client_name = 'John'

engine.say(f'Hello {client_name}!'
           f'Are you ready for your first session?')
engine.runAndWait()