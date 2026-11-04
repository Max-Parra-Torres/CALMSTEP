import wave
import numpy as np
import sounddevice as sd
from pathlib import Path
from faster_whisper import WhisperModel
from piper import PiperVoice


# --- Config ---
SCRIPT_DIR = Path(__file__).resolve().parent
PIPER_MODEL_PATH = "piper-tts/piper-voices/nl_NL-pim-medium.onnx"
WHISPER_MODEL_SIZE = "medium"   # tiny/base/small/medium/large-v3 — bigger = more accurate, slower
SAMPLE_RATE = 16000            # whisper wants 16kHz mono

# --- Load models once at startup ---
print("Loading Whisper model...")
whisper_model = WhisperModel(WHISPER_MODEL_SIZE, device="cpu", compute_type="int8")

print("Loading Piper voice...")
piper_voice = PiperVoice.load(str(PIPER_MODEL_PATH))


def record_audio(samplerate=SAMPLE_RATE):
    print(f"Listening...")
    audio = sd.rec(samplerate, samplerate=samplerate, channels=1, dtype="int16")

    while True:
        input("Druk op enter om antwoord op te sturen")
        break

    return audio.flatten()


def transcribe(audio, samplerate=SAMPLE_RATE):
    audio_float = audio.astype(np.float32) / 32768.0
    segments, info = whisper_model.transcribe(audio_float, language="nl")
    text = " ".join(segment.text.strip() for segment in segments)
    print(f"Detected language: {info.language} (confidence {info.language_probability:.2f})")
    return text.strip()


def generate_response(question: str) -> str:
    q = question.lower()

    if not q:
        return "Ik heb je niet goed verstaan."
    if "hallo" in q or "hoi" in q:
        return "Hallo! Hoe kan ik je helpen?"
    if "hoe laat" in q:
        import datetime
        now = datetime.datetime.now().strftime("%H:%M")
        return f"Het is nu {now}."
    if "wie ben je" in q or "stel jezelf" in q or "je bent" in q:
        return ("Ik ben de toekomstige therapie robot die nederlandse politieagenten moet helpen met het maken van blootstellingstherapie huiswerk. "
                "Ik ben er klaar voor om de wereld een betere plek te maken samen met team calmstep! ")
    if "dank" in q or "bedankt" in q:
        return "Graag gedaan!"
    if "hoeveel" in q and "opdrachten" in q:
        return "Je hebt momenteel 3 opdrachten openstaan."
    if "pauze" in q:
        if "kan" in q or "kunnen" in q:
            confirmation_text = "Ja, dat kunnen we doen! "
        elif "mag" in q or "mogen" in q:
            confirmation_text = "Ja, dat mag zeker! "
        else:
            confirmation_text = "Oké. "
        return (f"{confirmation_text}"
                "Neem gerust een pauze en vergeet niet je ademhalingsoefeningen te doen. "
                "Over 5 minuten gaan we weer door. ")
    if "vervolg afspraak" in q or "volgende afspraak" in q:
        return "Je volgende afspraak is op 15 juni om 14:00 uur."
    if "voortgang" in q:
        return ("Je voortgang is goed! Je hebt 80% van je opdrachten voltooid. "
                "Denk eraan om je huiswerk regelmatig te maken en je voortgang bij te houden. "
                "Blijf zo doorgaan! ")
    if "klaar" in q or "afgerond" in q or "einde" in q:
        return ("Je hebt het heel goed gedaan! "
                "Vertel in 1 zin waar je trots op bent wat je tijdens deze sessie hebt bereikt.")
    if "trots" in q or "bereikt" in q:
        return "Dat is inderdaad iets om heel trots op te zijn. Goed gedaan! Zullen we de sessie voor nu afsluiten?"
    if "moeilijk" in q or "zwaar" in q or "lastig" in q:
        return ("Het is heel normaal dat dit moeilijk of zwaar aanvoelt. "
                "Je doet het hartstikke goed door toch door te zetten. Neem even de tijd als je dat nodig hebt.")

    return f"Je zei: {question}. Daar heb ik nog geen antwoord op."


def speak(text: str, output_path: Path = SCRIPT_DIR / "response.wav"):
    chunks = list(piper_voice.synthesize(text))
    with wave.open(str(output_path), "wb") as wav_file:
        wav_file.setnchannels(chunks[0].sample_channels)
        wav_file.setsampwidth(chunks[0].sample_width)
        wav_file.setframerate(chunks[0].sample_rate)
        for chunk in chunks:
            wav_file.writeframes(chunk.audio_int16_bytes)

    data, samplerate = _read_wav(output_path)
    sd.play(data, samplerate)
    sd.wait()


def _read_wav(path: Path):
    with wave.open(str(path), "rb") as wf:
        samplerate = wf.getframerate()
        frames = wf.readframes(wf.getnframes())
        data = np.frombuffer(frames, dtype=np.int16)
    return data, samplerate


def main():
    print("=== Offline Voice Assistant (Dutch) ===")
    print("Press Enter to ask a question, or type 'q' to quit.")

    while True:
        cmd = input("\n[Enter]=ask, [q]=quit: ").strip().lower()
        if cmd == "q":
            break

        audio = record_audio()
        question = transcribe(audio)
        print(f"You said: {question}")

        response = generate_response(question)
        print(f"Assistant: {response}")

        speak(response)


if __name__ == "__main__":
    main()