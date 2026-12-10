import os
import av
import numpy as np
import sounddevice as sd


# ---- Settings you can tune -------------------------------------------------
PASS_DURATION = 15.0    # seconds for one pass (left->right or right->left)
PAUSE_DURATION = 4.0   # seconds of silence between passes
NUM_CYCLES = 3         # one cycle = there and back (2 * (pass + pause) = 20s)
MIN_DISTANCE_GAIN = 0.15  # how quiet the siren is when far away (0..1)
PITCH_FACTOR = 1.0        # 1.0 = original pitch, 1.5 = higher/faster, etc.
# ----------------------------------------------------------------------------


def _build_pass(num_samples, left_to_right=True):
    """
    Returns (pan_position, gain) arrays for a single drive-by.
    pan_position: 0 = fully left, 1 = fully right
    gain: distance volume (quiet far away, loud when passing the middle)
    """
    x = np.linspace(0, 1, num_samples)

    # Smoothstep: slow at the edges, fastest at the middle (like a real pass-by)
    pan = x * x * (3 - 2 * x)
    if not left_to_right:
        pan = 1 - pan

    # Loudest in the middle, quiet at the edges
    distance = MIN_DISTANCE_GAIN + (1 - MIN_DISTANCE_GAIN) * np.exp(
        -((x - 0.5) ** 2) / (2 * 0.2**2)
    )

    # Short fade-in/out so the siren never starts or stops abruptly
    edge_fade = np.clip(x / 0.1, 0, 1) * np.clip((1 - x) / 0.1, 0, 1)

    return pan, distance * edge_fade


def _load_audio(file_path):
    """Decodes a file to a float32 array of shape (samples, channels)."""
    container = av.open(file_path)
    audio_stream = container.streams.audio[0]
    sample_rate = audio_stream.rate
    n_channels = audio_stream.channels

    frames = []
    for frame in container.decode(audio_stream):
        arr = frame.to_ndarray()
        if frame.format.is_planar:
            # (channels, samples) -> (samples, channels)
            arr = arr.T
        else:
            # Packed/interleaved: (1, samples * channels) -> (samples, channels)
            arr = arr.reshape(-1, n_channels)
        frames.append(arr)
    container.close()

    audio_data = np.vstack(frames).astype(np.float32)

    # Normalize to -1.0 .. 1.0
    max_val = np.max(np.abs(audio_data))
    if max_val > 0:
        audio_data = audio_data / max_val

    return audio_data, sample_rate


def play_siren_driving_by(file_path="politie_sirene.wav"):
    """
    Loops a siren and makes it drive by from left to right, pause,
    then right to left, pause, and repeat.
    """
    if not os.path.exists(file_path):
        print(f"Audio file not found: {file_path}")
        return

    # 1. Load the file
    audio_data, sample_rate = _load_audio(file_path)

    # 2. Downmix to mono; we create the stereo image ourselves via panning
    mono = audio_data.mean(axis=1)

    # Playing back at a higher rate raises the pitch (and shortens the sound).
    # All timings below use this rate, so the passes keep their real duration.
    playback_rate = int(sample_rate * PITCH_FACTOR)

    # 3. Build the timeline: pass L->R, pause, pass R->L, pause (x NUM_CYCLES)
    pass_samples = int(PASS_DURATION * playback_rate)
    pause_samples = int(PAUSE_DURATION * playback_rate)

    pan_parts, gain_parts = [], []
    for _ in range(NUM_CYCLES):
        # Left -> Right
        pan, gain = _build_pass(pass_samples, left_to_right=True)
        pan_parts.append(pan)
        gain_parts.append(gain)

        # Pause (silent, parked on the right)
        pan_parts.append(np.full(pause_samples, 1.0))
        gain_parts.append(np.zeros(pause_samples))

        # Right -> Left
        pan, gain = _build_pass(pass_samples, left_to_right=False)
        pan_parts.append(pan)
        gain_parts.append(gain)

        # Pause (silent, parked on the left)
        pan_parts.append(np.full(pause_samples, 0.0))
        gain_parts.append(np.zeros(pause_samples))

    pan_position = np.concatenate(pan_parts)
    distance_gain = np.concatenate(gain_parts)
    total_samples = len(pan_position)

    # 4. Loop the siren so it covers the whole timeline
    repeats = int(np.ceil(total_samples / len(mono)))
    siren = np.tile(mono, repeats)[:total_samples]

    # 5. Constant-power panning + distance volume
    left_gain = np.cos(pan_position * (np.pi / 2))
    right_gain = np.sin(pan_position * (np.pi / 2))

    output = np.empty((total_samples, 2), dtype=np.float32)
    output[:, 0] = siren * left_gain * distance_gain
    output[:, 1] = siren * right_gain * distance_gain

    # 6. Play the audio using sounddevice
    sd.play(output, samplerate=playback_rate)
    try:
        sd.wait()
    except KeyboardInterrupt:
        sd.stop()


if __name__ == "__main__":
    play_siren_driving_by()