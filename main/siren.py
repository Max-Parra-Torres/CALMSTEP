import os
import threading
from pathlib import Path

import av
import numpy as np
import sounddevice as sd


# TODO: add functionality for multiple sirens
# TODO: add functionality to make the siren 'stop in front of' the user
# ---- Settings you can tune -------------------------------------------------
PASS_DURATION = 15.0       # seconds for one pass (left->right or right->left)
PAUSE_DURATION = 5.0      # seconds of silence between passes
NUM_CYCLES = 3            # one cycle = there and back (2 * (pass + pause) = 20s)
FADE_TIME = 0.5           # seconds of fade-in/out at the ends of each pass
PITCH_FACTOR = 1.0        # 1.0 = original pitch of the file

CAR_SPEED = 25.0          # m/s (25 m/s = 90 km/h). Higher = stronger Doppler
PASS_DISTANCE = 8.0       # m, how far from you the car passes (closer = sharper swing)
SPEED_OF_SOUND = 343.0    # m/s
# ----------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_SIREN = BASE_DIR / "politie_sirene.wav"


def _load_audio(file_path):
    """Decodes a file to a float32 array of shape (samples, channels)."""
    container = av.open(str(file_path))
    audio_stream = container.streams.audio[0]
    sample_rate = audio_stream.rate
    n_channels = audio_stream.channels

    frames = []
    for frame in container.decode(audio_stream):
        arr = frame.to_ndarray()
        if frame.format.is_planar:
            arr = arr.T                          # (channels, samples) -> (samples, channels)
        else:
            arr = arr.reshape(-1, n_channels)    # packed/interleaved
        frames.append(arr)
    container.close()

    audio_data = np.vstack(frames).astype(np.float32)

    max_val = np.max(np.abs(audio_data))
    if max_val > 0:
        audio_data = audio_data / max_val

    return audio_data, sample_rate


def _build_car_path(fs):
    """
    Returns, per output sample:
      x      - car position along the road in metres (negative = left of you)
      fade   - 0..1 envelope (0 during pauses, short fades at pass edges)
    """
    pass_n = int(PASS_DURATION * fs)
    pause_n = int(PAUSE_DURATION * fs)
    half_road = CAR_SPEED * PASS_DURATION / 2

    fade_n = max(1, int(FADE_TIME * fs))
    ramp = np.clip(np.arange(pass_n) / fade_n, 0, 1)
    pass_fade = ramp * ramp[::-1]

    x_parts, fade_parts = [], []
    for _ in range(NUM_CYCLES):
        for direction in (+1, -1):  # +1 = left->right, -1 = right->left
            t = np.linspace(-PASS_DURATION / 2, PASS_DURATION / 2, pass_n, endpoint=False)
            x_parts.append(direction * CAR_SPEED * t)
            fade_parts.append(pass_fade)

            # Pause: car "parked" far away on the side it just drove to
            x_parts.append(np.full(pause_n, direction * half_road))
            fade_parts.append(np.zeros(pause_n))

    return np.concatenate(x_parts), np.concatenate(fade_parts)


def _render_siren(file_path=DEFAULT_SIREN):
    """
    Builds the complete stereo siren (all cycles, with Doppler, panning and distance).
    Returns (output, fs) with output of shape (samples, 2), or None if the file is missing.
    """
    file_path = Path(file_path)
    if not file_path.exists():
        print(f"Audio file not found: {file_path}")
        return None

    # 1. Load and downmix to mono (stereo image is created by the panning)
    audio_data, fs = _load_audio(file_path)
    mono = audio_data.mean(axis=1)

    # 2. Car geometry over time
    x, fade = _build_car_path(fs)
    total_samples = len(x)
    t = np.arange(total_samples) / fs

    r = np.sqrt(PASS_DISTANCE**2 + x**2)         # distance to the listener

    # 3. Doppler: the sound heard now was emitted r/c seconds ago.
    #    Reading the siren at that retarded time shifts the pitch automatically.
    t_emit = t - r / SPEED_OF_SOUND
    source_pos = t_emit * fs * PITCH_FACTOR       # position in the siren, in samples

    # np.interp with `period` loops the siren seamlessly and interpolates between samples
    siren = np.interp(
        source_pos, np.arange(len(mono)), mono, period=len(mono)
    ).astype(np.float32)

    # 4. Distance attenuation (1/r, normalised so it is 1.0 at the closest point)
    gain = (PASS_DISTANCE / r) * fade

    # 5. Pan from the angle to the car: 0 = hard left, 0.5 = straight ahead, 1 = hard right
    pan = 0.5 + np.arctan2(x, PASS_DISTANCE) / np.pi
    left_gain = np.cos(pan * (np.pi / 2))
    right_gain = np.sin(pan * (np.pi / 2))

    output = np.empty((total_samples, 2), dtype=np.float32)
    output[:, 0] = siren * gain * left_gain
    output[:, 1] = siren * gain * right_gain
    return output, fs


def play_siren_driving_by(file_path=DEFAULT_SIREN):
    """
    Plays a looping siren that drives by left->right, pauses, right->left,
    pauses, and repeats, including the Doppler effect.
    NOTE: this blocks until all cycles are done. The robot uses SirenPlayer instead.
    """
    print("Playing siren audio...")
    rendered = _render_siren(file_path)
    if rendered is None:
        return
    output, fs = rendered

    # 6. Play
    sd.play(output, samplerate=fs)
    try:
        sd.wait()
    except KeyboardInterrupt:
        sd.stop()


class SirenPlayer:
    """Plays the siren in the background, so the robot keeps listening to buttons meanwhile.

    start(on_finished)  plays all cycles; on_finished() is called (from the siren thread)
                        when they are all done. It is NOT called after stop().
    pause() / resume()  freeze / continue the siren at the same place
    stop()              stops the siren for good
    preload()           builds the (large) siren audio ahead of time, so start() has no delay
    """

    def __init__(self, file_path=DEFAULT_SIREN):
        self.file_path = file_path
        self.playing = False
        self._audio = None            # cached (output, fs), built once
        self._render_lock = threading.Lock()
        self._pos = 0                 # current sample position in the output
        self._paused = threading.Event()
        self._stop = threading.Event()
        self._thread = None

    def preload(self):
        threading.Thread(target=self._ensure_rendered, daemon=True).start()

    def _ensure_rendered(self):
        with self._render_lock:
            if self._audio is None:
                self._audio = _render_siren(self.file_path)
            return self._audio

    def start(self, on_finished=None):
        self.stop()  # never two sirens at once
        self._stop.clear()
        self._paused.clear()
        self._pos = 0
        self.playing = True
        self._thread = threading.Thread(target=self._run, args=(on_finished,), daemon=True)
        self._thread.start()

    def pause(self):
        self._paused.set()

    def resume(self):
        self._paused.clear()

    def stop(self):
        self._stop.set()
        thread = self._thread
        if thread and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=2)
        self._paused.clear()

    def _run(self, on_finished):
        completed = False
        try:
            rendered = self._ensure_rendered()
            if rendered is None or self._stop.is_set():
                return
            output, fs = rendered
            finished = threading.Event()

            def callback(outdata, frames, time_info, status):
                if self._stop.is_set():
                    raise sd.CallbackAbort
                if self._paused.is_set():
                    outdata.fill(0)          # silence, and the position does not move
                    return
                chunk = output[self._pos:self._pos + frames]
                n = len(chunk)
                outdata[:n] = chunk
                self._pos += n
                if n < frames:               # end of the last cycle
                    outdata[n:] = 0
                    raise sd.CallbackStop

            with sd.OutputStream(samplerate=fs, channels=2, dtype="float32",
                                 callback=callback, finished_callback=finished.set):
                finished.wait()
            completed = not self._stop.is_set()
        except Exception as e:
            print(f"Siren kon niet worden afgespeeld: {e}")
        finally:
            self.playing = False

        if completed and on_finished:
            on_finished()


if __name__ == "__main__":
    play_siren_driving_by()