import os
import threading
from dataclasses import dataclass
from pathlib import Path

import av
import numpy as np
import sounddevice as sd


# ---- Settings you can tune -------------------------------------------------
PASS_DURATION = 15.0       # seconds for one pass (left->right or right->left)
PAUSE_DURATION = 5.0      # seconds of silence between passes
NUM_CYCLES = 3            # one cycle = there and back (2 * (pass + pause) = 20s)
FADE_TIME = 0.5           # seconds of fade-in/out at the ends of each pass
PITCH_FACTOR = 1.0        # 1.0 = original pitch of the file

CAR_SPEED = 25.0          # m/s (25 m/s = 90 km/h). Higher = stronger Doppler
PASS_DISTANCE = 8.0       # m, how far from you the car passes (closer = sharper swing)
SPEED_OF_SOUND = 343.0    # m/s

# "Stop in front of the user" mode
STOP_DURATION = 6.0       # seconds the car stands still in front of you (siren keeps going)
APPROACH_DISTANCE = 100.0 # m, where the car starts braking (it brakes evenly to 0 at the stop point)
# ----------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_SIREN = BASE_DIR / "politie_sirene.wav"


@dataclass
class SirenSpec:
    """Describes ONE siren car. Put several of these in a list to get multiple sirens.

    file_path        which sound to use (None = the file given to the player / DEFAULT_SIREN)
    start_delay      seconds before this car shows up (lets cars arrive at different times)
    siren_offset     seconds into the sound file to start from, so two cars with the same
                     file don't sound exactly in sync
    first_direction  +1 = first pass left->right, -1 = right->left
    num_cycles       how many there-and-back cycles this car drives
    speed            m/s
    distance         m, how far from you the road is (and where the car stops, if it stops)
    pitch_factor     1.0 = original pitch
    gain             volume multiplier for this car (1.0 = normal)
    stop_in_front    True: the car brakes, stands still straight in front of you for
                     stop_duration seconds, then drives off again. False: plain drive-by.
    stop_duration    seconds standing still (only used when stop_in_front is True)
    approach_distance m, where braking starts (only used when stop_in_front is True)
    stop_x           m, where the car stops along the road; 0.0 = straight in front of you
    """
    file_path: object = None
    start_delay: float = 0.0
    siren_offset: float = 0.0
    first_direction: int = +1
    num_cycles: int = NUM_CYCLES
    speed: float = CAR_SPEED
    distance: float = PASS_DISTANCE
    pitch_factor: float = PITCH_FACTOR
    gain: float = 1.0
    stop_in_front: bool = False
    stop_duration: float = STOP_DURATION
    approach_distance: float = APPROACH_DISTANCE
    stop_x: float = 0.0


# The sirens that are rendered when you don't pass your own list.
# One plain drive-by = the original behaviour. Examples of other setups:
#
#   SIRENS = [SirenSpec(), SirenSpec(first_direction=-1, start_delay=4, siren_offset=0.7)]
#   SIRENS = [SirenSpec(stop_in_front=True)]
SIRENS = [SirenSpec()]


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


def _resample(mono, from_fs, to_fs):
    """Simple linear resampling, only used when sirens have files with different sample rates."""
    n_out = int(len(mono) * to_fs / from_fs)
    positions = np.arange(n_out) * (from_fs / to_fs)
    return np.interp(positions, np.arange(len(mono)), mono).astype(np.float32)


def _edge_fade(n, fs):
    """0..1 envelope with a short fade-in and fade-out over n samples."""
    fade_n = max(1, int(FADE_TIME * fs))
    ramp = np.clip(np.arange(n) / fade_n, 0, 1)
    return ramp * ramp[::-1]


def _drive_by_pass(spec, direction, fs):
    """One plain pass: the car drives past at constant speed."""
    pass_n = int(PASS_DURATION * fs)
    t = np.linspace(-PASS_DURATION / 2, PASS_DURATION / 2, pass_n, endpoint=False)
    return direction * spec.speed * t, _edge_fade(pass_n, fs)


def _stop_in_front_pass(spec, direction, fs):
    """
    One 'stop in front of you' pass: the car comes from one side, brakes evenly,
    stands still at stop_x for stop_duration seconds, then accelerates away in the
    same direction.

    With constant deceleration from speed v over distance D, braking takes T = 2D / v
    and the distance covered after t seconds is v*t - v*t^2 / (2T). Driving off is
    the mirror image of that.
    """
    v = spec.speed
    D = spec.approach_distance
    T = 2 * D / v
    n_move = max(1, int(T * fs))
    t = np.linspace(0, T, n_move, endpoint=False)

    approach = spec.stop_x - direction * D + direction * (v * t - v * t**2 / (2 * T))
    hold = np.full(int(spec.stop_duration * fs), spec.stop_x, dtype=np.float64)
    leave = spec.stop_x + direction * (v * t**2 / (2 * T))

    x = np.concatenate([approach, hold, leave])
    return x, _edge_fade(len(x), fs)


def _build_car_path(spec, fs):
    """
    Returns, per output sample, for ONE siren car:
      x      - car position along the road in metres (negative = left of you)
      fade   - 0..1 envelope (0 during pauses, short fades at pass edges)
    """
    pause_n = int(PAUSE_DURATION * fs)
    make_pass = _stop_in_front_pass if spec.stop_in_front else _drive_by_pass

    x_parts, fade_parts = [], []
    direction = spec.first_direction
    for _ in range(spec.num_cycles * 2):          # one cycle = there and back
        pass_x, pass_fade = make_pass(spec, direction, fs)
        x_parts.append(pass_x)
        fade_parts.append(pass_fade)

        # Pause: car "parked" far away on the side it just drove to
        x_parts.append(np.full(pause_n, pass_x[-1]))
        fade_parts.append(np.zeros(pause_n))
        direction = -direction

    x = np.concatenate(x_parts)
    fade = np.concatenate(fade_parts)

    # Delay before this car shows up (silent)
    delay_n = int(spec.start_delay * fs)
    if delay_n > 0:
        x = np.concatenate([np.full(delay_n, x[0]), x])
        fade = np.concatenate([np.zeros(delay_n), fade])
    return x, fade


def _render_car(spec, mono, x, fade, fs):
    """Renders one siren car to stereo (samples, 2) with Doppler, panning and distance."""
    total_samples = len(x)
    t = np.arange(total_samples) / fs

    r = np.sqrt(spec.distance**2 + x**2)          # distance to the listener

    # Doppler: the sound heard now was emitted r/c seconds ago.
    # Reading the siren at that retarded time shifts the pitch automatically
    # (this also works while the car brakes, accelerates or stands still).
    t_emit = t - r / SPEED_OF_SOUND + spec.siren_offset
    source_pos = t_emit * fs * spec.pitch_factor  # position in the siren, in samples

    # np.interp with `period` loops the siren seamlessly and interpolates between samples
    siren = np.interp(
        source_pos, np.arange(len(mono)), mono, period=len(mono)
    ).astype(np.float32)

    # Distance attenuation (1/r, normalised so it is 1.0 at the closest point)
    gain = (spec.distance / r) * fade * spec.gain

    # Pan from the angle to the car: 0 = hard left, 0.5 = straight ahead, 1 = hard right
    pan = 0.5 + np.arctan2(x, spec.distance) / np.pi
    left_gain = np.cos(pan * (np.pi / 2))
    right_gain = np.sin(pan * (np.pi / 2))

    out = np.empty((total_samples, 2), dtype=np.float32)
    out[:, 0] = siren * gain * left_gain
    out[:, 1] = siren * gain * right_gain
    return out


def _render_siren(file_path=DEFAULT_SIREN, sirens=None):
    """
    Builds the complete stereo siren mix (all cars, all cycles, with Doppler, panning
    and distance). `sirens` is a list of SirenSpec; None means the module-level SIRENS.
    Returns (output, fs) with output of shape (samples, 2), or None if a file is missing.
    """
    specs = list(sirens) if sirens else list(SIRENS)

    # 1. Load every sound once and downmix to mono (stereo image comes from the panning)
    fs = None
    monos = {}
    for spec in specs:
        path = Path(spec.file_path or file_path)
        if path in monos:
            continue
        if not path.exists():
            print(f"Audio file not found: {path}")
            return None
        audio_data, file_fs = _load_audio(path)
        mono = audio_data.mean(axis=1)
        if fs is None:
            fs = file_fs
        elif file_fs != fs:
            mono = _resample(mono, file_fs, fs)
        monos[path] = mono

    # 2. Car geometry over time, per siren
    cars = []
    for spec in specs:
        x, fade = _build_car_path(spec, fs)
        cars.append((spec, monos[Path(spec.file_path or file_path)], x, fade))

    # 3. Render every car and mix them (shorter ones are padded with silence)
    total_samples = max(len(x) for _, _, x, _ in cars)
    output = np.zeros((total_samples, 2), dtype=np.float32)
    for spec, mono, x, fade in cars:
        car_out = _render_car(spec, mono, x, fade, fs)
        output[:len(car_out)] += car_out

    # 4. Avoid clipping when several sirens add up
    peak = np.max(np.abs(output))
    if peak > 1.0:
        output /= peak

    return output, fs


def play_siren_driving_by(file_path=DEFAULT_SIREN, sirens=None):
    """
    Plays the siren(s): by default one car that drives by left->right, pauses,
    right->left, pauses, and repeats, including the Doppler effect.
    Pass `sirens=[SirenSpec(...), ...]` for multiple cars and/or cars that stop in front of you.
    NOTE: this blocks until all cycles are done. The robot uses SirenPlayer instead.
    """
    print("Playing siren audio...")
    rendered = _render_siren(file_path, sirens)
    if rendered is None:
        return
    output, fs = rendered

    # Play
    sd.play(output, samplerate=fs)
    try:
        sd.wait()
    except KeyboardInterrupt:
        sd.stop()


class SirenPlayer:
    """Plays the siren in the background, so the robot keeps listening to buttons meanwhile.

    SirenPlayer(file_path, sirens)  sirens = optional list of SirenSpec (None = module SIRENS)
    start(on_finished)  plays all cycles; on_finished() is called (from the siren thread)
                        when they are all done. It is NOT called after stop().
    pause() / resume()  freeze / continue the siren at the same place
    stop()              stops the siren for good
    preload()           builds the (large) siren audio ahead of time, so start() has no delay
    """

    def __init__(self, file_path=DEFAULT_SIREN, sirens=None):
        self.file_path = file_path
        self.sirens = sirens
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
                self._audio = _render_siren(self.file_path, self.sirens)
            return self._audio

    def start(self, on_finished=None):
        self.stop()  # never two players at once (multiple sirens are mixed into ONE stream)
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
    # Demo: one car that drives by, and a second one that arrives later and stops in front of you.
    play_siren_driving_by(sirens=[
        SirenSpec(num_cycles=1),
        SirenSpec(num_cycles=1, first_direction=-1, start_delay=3.0,
                  siren_offset=0.7, stop_in_front=True),
    ])