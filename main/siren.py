import os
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


def play_siren_driving_by(file_path=DEFAULT_SIREN):
    """
    Plays a looping siren that drives by left->right, pauses, right->left,
    pauses, and repeats, including the Doppler effect.
    """
    print("Playing siren audio...")
    file_path = Path(file_path)
    if not file_path.exists():
        print(f"Audio file not found: {file_path}")
        return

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

    # 6. Play
    sd.play(output, samplerate=fs)
    try:
        sd.wait()
    except KeyboardInterrupt:
        sd.stop()


if __name__ == "__main__":
    play_siren_driving_by()