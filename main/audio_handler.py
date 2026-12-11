import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel
from piper import PiperVoice


class AudioHandler:
    def __init__(self):
        self.PIPER_MODEL_PATH = "./piper-voices/nl_NL-pim-medium.onnx"
        self.WHISPER_MODEL_SIZE = "medium"
        self.SAMPLE_RATE = 16000  # Whisper expects 16000 Hz

        print("Loading Whisper model...")
        self.whisper_model = WhisperModel(self.WHISPER_MODEL_SIZE, device="cpu", compute_type="int8")

        print("Loading Piper voice...")
        self.piper_voice = PiperVoice.load(str(self.PIPER_MODEL_PATH))

    def record_audio(self):
        print("Listening...")
        audio_data = []

        # Callback function to collect audio chunks continuously
        def callback(indata, frames, time, status):
            audio_data.append(indata.copy())

        # Open an InputStream that records until Enter is pressed
        with sd.InputStream(samplerate=self.SAMPLE_RATE, channels=1, dtype="int16", callback=callback):
            input("Druk op enter om antwoord op te sturen")

        if audio_data:
            # Combine all recorded chunks (kept in memory, nothing is written to disk)
            return np.concatenate(audio_data).flatten()
        return np.array([], dtype="int16")

    def transcribe(self, audio):
        audio_float = audio.astype(np.float32) / 32768.0
        segments, info = self.whisper_model.transcribe(audio_float, language="nl")
        text = " ".join(segment.text.strip() for segment in segments)
        print(f"Detected language: {info.language} (confidence {info.language_probability:.2f})")
        return text.strip()

    def speak(self, text: str):
        # Piper gives the speech as chunks of raw 16-bit audio: play them straight from memory
        chunks = list(self.piper_voice.synthesize(text))
        if not chunks:
            return
        data = np.frombuffer(b"".join(chunk.audio_int16_bytes for chunk in chunks), dtype=np.int16)
        sd.play(data, chunks[0].sample_rate)
        sd.wait()