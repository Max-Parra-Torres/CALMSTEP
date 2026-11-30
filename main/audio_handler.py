import wave
import numpy as np
import sounddevice as sd
from pathlib import Path
from faster_whisper import WhisperModel
from piper import PiperVoice

class AudioHandler:
    def __init__(self):
        self.SCRIPT_DIR = Path(__file__).resolve().parent
        self.PIPER_MODEL_PATH = "../depricated/piper-tts/piper-voices/nl_NL-pim-medium.onnx"
        self.WHISPER_MODEL_SIZE = "medium"
        self.SAMPLE_RATE = 16000

        print("Loading Whisper model...")
        self.whisper_model = WhisperModel(self.WHISPER_MODEL_SIZE, device="cpu", compute_type="int8")

        print("Loading Piper voice...")
        self.piper_voice = PiperVoice.load(str(self.PIPER_MODEL_PATH))

    def record_audio(self):
        print(f"Listening...")
        audio = sd.rec(self.SAMPLE_RATE, samplerate=self.SAMPLE_RATE, channels=1, dtype="int16")

        while True:
            input("Druk op enter om antwoord op te sturen")
            break

        return audio.flatten()

    def transcribe(self, audio):
        audio_float = audio.astype(np.float32) / 32768.0
        segments, info = self.whisper_model.transcribe(audio_float, language="nl")
        text = " ".join(segment.text.strip() for segment in segments)
        print(f"Detected language: {info.language} (confidence {info.language_probability:.2f})")
        return text.strip()

    def speak(self, text: str, output_path: Path = None):
        if output_path is None:
            output_path = self.SCRIPT_DIR / "response.wav"
            
        chunks = list(self.piper_voice.synthesize(text))
        with wave.open(str(output_path), "wb") as wav_file:
            wav_file.setnchannels(chunks[0].sample_channels)
            wav_file.setsampwidth(chunks[0].sample_width)
            wav_file.setframerate(chunks[0].sample_rate)
            for chunk in chunks:
                wav_file.writeframes(chunk.audio_int16_bytes)

        data, samplerate = self._read_wav(output_path)
        sd.play(data, samplerate)
        sd.wait()

    def _read_wav(self, path: Path):
        with wave.open(str(path), "rb") as wf:
            samplerate = wf.getframerate()
            frames = wf.readframes(wf.getnframes())
            data = np.frombuffer(frames, dtype=np.int16)
        return data, samplerate
