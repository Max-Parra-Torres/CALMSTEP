from piper import PiperVoice
import wave


# Change this to the path where you have the voices installed
voice = PiperVoice.load("nl_NL-mls-medium.onnx")

with wave.open("output.wav", "wb") as wav_file:
    voice.synthesize("Hallo, dit is een test.", wav_file)