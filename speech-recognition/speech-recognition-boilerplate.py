import os
import tempfile
import speech_recognition as sr
from faster_whisper import WhisperModel

# Load the Whisper model once (reused across calls).
# Model sizes: "tiny", "base", "small", "medium", "large-v3"
# Bigger = more accurate but slower / more RAM & CPU.
# "small" or "medium" is a good balance for Dutch on CPU.
MODEL_SIZE = "medium"
DEVICE = "cpu"          # change to "cuda" if you have a compatible GPU
COMPUTE_TYPE = "int8"   # good default for CPU; use "float16" on GPU

print(f"Loading Whisper model '{MODEL_SIZE}'... (first run will download it)")
model = WhisperModel(MODEL_SIZE, device=DEVICE, compute_type=COMPUTE_TYPE)
print("Model loaded.")


def transcribe_audio(audio: sr.AudioData) -> str | None:
    """
    Write AudioData to a temp WAV file and transcribe it with faster-whisper.
    """
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp_wav:
        tmp_wav.write(audio.get_wav_data())
        tmp_path = tmp_wav.name

    try:
        segments, info = model.transcribe(tmp_path, language="nl")
        text = "".join(segment.text for segment in segments).strip()
        return text if text else None
    finally:
        os.remove(tmp_path)


def log_text(text: str):
    with open("conversation_log.txt", "a", encoding="utf-8") as log_file:
        log_file.write(f"Recognized text: {text}\n")
        log_file.flush()
        os.fsync(log_file.fileno())


def recognize_dutch_speech(timeout=60, phrase_time_limit=20):
    """
    Capture audio from the microphone and transcribe it as Dutch speech, offline.
    """
    recognizer = sr.Recognizer()

    with sr.Microphone() as source:
        print("Adjusting for ambient noise... please wait.")
        recognizer.adjust_for_ambient_noise(source, duration=1)
        print("Listening (speak in Dutch)...")

        try:
            audio = recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_time_limit)
        except sr.WaitTimeoutError:
            print("No speech detected within timeout.")
            return None

    text = transcribe_audio(audio)
    if text:
        print(f"Recognized text: {text}")
        log_text(text)
        return text
    else:
        print("Could not understand audio.")
        return None


def recognize_dutch_from_file(file_path):
    """
    Transcribe Dutch speech from an audio file, offline.
    """
    segments, info = model.transcribe(file_path, language="nl")
    text = "".join(segment.text for segment in segments).strip()
    if text:
        print(f"Recognized text: {text}")
        return text
    else:
        print("Could not understand audio.")
        return None


if __name__ == "__main__":
    # Example 1: Live microphone input
    while True:
        recognize_dutch_speech()

    # Example 2: From an audio file
    # recognize_dutch_from_file("dutch_audio.wav")