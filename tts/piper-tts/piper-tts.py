from piper import PiperVoice
import wave


model_voice = "piper-voices/nl_NL-pim-medium.onnx"
voice = PiperVoice.load(model_voice)

message = ("Hallo Wereld! "
          "Ik ben de stem van de toekomstige therapie robot die nederlandse politieagenten moet helpen met het maken van blootstellingstherapie huiswerk. " # Space after the `.` is needed for the voice not to say 'dot'
          "Ik ben er klaar voor om de wereld een betere plek te maken samen met team calmstep! ")

chunks = list(voice.synthesize(message))

# Inspect what the chunk actually reports
print("sample_rate:", chunks[0].sample_rate)
print("sample_width:", chunks[0].sample_width)
print("sample_channels:", chunks[0].sample_channels)

for chunk in voice.synthesize(message):
    print(chunk.phonemes)
    break

with wave.open("output.wav", "wb") as wav_file:
    wav_file.setnchannels(chunks[0].sample_channels)
    wav_file.setsampwidth(chunks[0].sample_width)
    wav_file.setframerate(chunks[0].sample_rate)

    for chunk in chunks:
        wav_file.writeframes(chunk.audio_int16_bytes)
