from piper import PiperVoice
import wave
import os

voice_dir = os.path.expanduser("~/.local/share/piper-voices")
model_path = os.path.join(voice_dir, "nl_NL-pim-medium.onnx")

voice = PiperVoice.load(model_path)

chunks = list(voice.synthesize("Hallo, dit is een test."))

# Inspect what the chunk actually reports
print("sample_rate:", chunks[0].sample_rate)
print("sample_width:", chunks[0].sample_width)
print("sample_channels:", chunks[0].sample_channels)

for chunk in voice.synthesize("Hallo, dit is een test."):
    print(chunk.phonemes)
    break

with wave.open("output.wav", "wb") as wav_file:
    wav_file.setnchannels(chunks[0].sample_channels)
    wav_file.setsampwidth(chunks[0].sample_width)
    wav_file.setframerate(chunks[0].sample_rate)

    for chunk in chunks:
        wav_file.writeframes(chunk.audio_int16_bytes)