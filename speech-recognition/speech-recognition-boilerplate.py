import speech_recognition as sr

def recognize_dutch_speech(timeout=60, phrase_time_limit=10):
    """
    Capture audio from the microphone and transcribe it as Dutch speech.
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

    try:
        # Google Web Speech API, language code for Dutch (Netherlands)
        text = recognizer.recognize_google(audio, language="nl-NL")
        print(f"Recognized text: {text}")

        # Save conversation log to text file
        with open("../conversation_log.txt", "a", encoding="utf-8") as log_file:
            log_file.write(f"Recognized text: {text}\n")
            log_file.flush()
            import os
            os.fsync(log_file.fileno())

        return text
    except sr.UnknownValueError:
        print("Could not understand audio.")
    except sr.RequestError as e:
        print(f"Could not request results from the speech recognition service; {e}")

    return None


def recognize_dutch_from_file(file_path):
    """
    Transcribe Dutch speech from an audio file (WAV format recommended).
    """
    recognizer = sr.Recognizer()

    with sr.AudioFile(file_path) as source:
        audio = recognizer.record(source)

    try:
        text = recognizer.recognize_google(audio, language="nl-NL")
        print(f"Recognized text: {text}")
        return text
    except sr.UnknownValueError:
        print("Could not understand audio.")
    except sr.RequestError as e:
        print(f"Could not request results from the speech recognition service; {e}")

    return None


if __name__ == "__main__":
    # Example 1: Live microphone input
    while True:
        recognize_dutch_speech()

    # Example 2: From an audio file
    # recognize_dutch_from_file("dutch_audio.wav")