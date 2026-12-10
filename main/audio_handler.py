import wave
import numpy as np
import sounddevice as sd
from pathlib import Path
from faster_whisper import WhisperModel
from piper import PiperVoice
import datetime


class AudioHandler:
    def __init__(self):
        self.SCRIPT_DIR = Path(__file__).resolve().parent
        self.PIPER_MODEL_PATH = "./piper-voices/nl_NL-pim-medium.onnx"
        self.WHISPER_MODEL_SIZE = "medium"
        self.SAMPLE_RATE = 16000  # Whisper expects 16000 Hz

        # Create a directory to save the test recordings
        self.recordings_dir = self.SCRIPT_DIR / "recordings"
        self.recordings_dir.mkdir(exist_ok=True)

        print("Loading Whisper model...")
        self.whisper_model = WhisperModel(self.WHISPER_MODEL_SIZE, device="cpu", compute_type="int8")

        print("Loading Piper voice...")
        self.piper_voice = PiperVoice.load(str(self.PIPER_MODEL_PATH))

    def record_audio(self):
        print(f"Listening...")
        audio_data = []

        # Callback function to collect audio chunks continuously
        def callback(indata, frames, time, status):
            audio_data.append(indata.copy())

        # Open an InputStream that records until Enter is pressed
        with sd.InputStream(samplerate=self.SAMPLE_RATE, channels=1, dtype="int16", callback=callback):
            input("Druk op enter om antwoord op te sturen")

        if audio_data:
            # Combine all recorded chunks
            audio = np.concatenate(audio_data)
            audio_flat = audio.flatten()

            # Save the user's recording to a WAV file
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            filepath = self.recordings_dir / f"user_{timestamp}.wav"
            self._save_wav(filepath, audio_flat, self.SAMPLE_RATE)
            print(f"[Debug] Opgeslagen opname van gebruiker: {filepath}")

            return audio_flat
        else:
            return np.array([], dtype="int16")

    def transcribe(self, audio):
        audio_float = audio.astype(np.float32) / 32768.0
        segments, info = self.whisper_model.transcribe(audio_float, language="nl")
        text = " ".join(segment.text.strip() for segment in segments)
        print(f"Detected language: {info.language} (confidence {info.language_probability:.2f})")
        return text.strip()

    def speak(self, text: str, output_path: Path = None):
        if output_path is None:
            # Save the assistant's response with a timestamp
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = self.recordings_dir / f"response_{timestamp}.wav"

        chunks = list(self.piper_voice.synthesize(text))
        with wave.open(str(output_path), "wb") as wav_file:
            wav_file.setnchannels(chunks[0].sample_channels)
            wav_file.setsampwidth(chunks[0].sample_width)
            wav_file.setframerate(chunks[0].sample_rate)
            for chunk in chunks:
                wav_file.writeframes(chunk.audio_int16_bytes)

        print(f"[Debug] Opgeslagen opname van assistent: {output_path}")
        data, samplerate = self._read_wav(output_path)
        sd.play(data, samplerate)
        sd.wait()

    def _save_wav(self, path: Path, data: np.ndarray, samplerate: int):
        """Helper method to save numpy arrays as WAV files."""
        with wave.open(str(path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)  # 2 bytes for int16
            wf.setframerate(samplerate)
            wf.writeframes(data.tobytes())

    def _read_wav(self, path: Path):
        with wave.open(str(path), "rb") as wf:
            samplerate = wf.getframerate()
            frames = wf.readframes(wf.getnframes())
            data = np.frombuffer(frames, dtype=np.int16)
        return data, samplerate
