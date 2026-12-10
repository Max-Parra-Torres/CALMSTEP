import os
import av
import numpy as np
import sounddevice as sd


def play_siren_driving_by(file_path="main/recordings/politie_sirene.mp3"):
    """
    Plays an audio file and pans it from left to right to simulate driving by.
    """
    if not os.path.exists(file_path):
        print(f"Audio file not found: {file_path}")
        return

    # 1. Open the audio file using PyAV
    container = av.open(file_path)
    audio_stream = container.streams.audio[0]

    frames = []
    for frame in container.decode(audio_stream):
        # to_ndarray returns (channels, samples), we transpose to (samples, channels)
        frames.append(frame.to_ndarray().T)

    # 2. Combine all frames into a single numpy array
    audio_data = np.vstack(frames).astype(np.float32)

    # Normalize audio to -1.0 to 1.0 to prevent clipping
    max_val = np.max(np.abs(audio_data))
    if max_val > 0:
        audio_data = audio_data / max_val

    # 3. If the audio is mono, convert it to stereo by duplicating the channel
    if audio_data.shape[1] == 1:
        audio_data = np.repeat(audio_data, 2, axis=1)

    num_samples = audio_data.shape[0]

    # 4. Create a panning effect from Left (0) to Right (1)
    pan_progress = np.linspace(0, 1, num_samples)

    # Apply constant-power panning for a natural sound transition
    # Left channel fades out: cos(0) -> cos(pi/2)
    # Right channel fades in: sin(0) -> sin(pi/2)
    left_gain = np.cos(pan_progress * (np.pi / 2))
    right_gain = np.sin(pan_progress * (np.pi / 2))

    # Apply the gains to the respective channels
    audio_data[:, 0] *= left_gain
    audio_data[:, 1] *= right_gain

    # 5. Play the audio using sounddevice
    sd.play(audio_data, samplerate=audio_stream.rate)

    # Optional: Uncomment the line below if you want the program to wait until the sound finishes playing
    # sd.wait()
