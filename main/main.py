import queue
import threading

from audio_handler import AudioHandler
from conversation import ConversationManager
from hardware.physical_buttons import KnobListener

# Keyboard fallback so you can test without the Arduino
# (Enter = mic button, s = start, p = pause, q = off)
KEYBOARD_MAP = {"": "mic_on", "s": "start", "p": "pause", "q": "off"}


def keyboard_listener(events: queue.Queue):
    while True:
        try:
            cmd = input().strip().lower()
        except EOFError:
            return
        event = KEYBOARD_MAP.get(cmd)
        if event:
            events.put(event)
        else:
            print("[Enter]=spreken, [s]=start, [p]=pauze, [q]=uit")


# TODO: Add small interaction window with flashing lights like a siren
def main():
    print("=== Offline Voice Assistant (Dutch) ===")
    print("Initialiseren van modellen (dit kan even duren)...")

    audio_handler = AudioHandler()

    # The physical buttons, the keyboard and the siren all put events on the same queue
    events = queue.Queue()
    conversation_manager = ConversationManager(on_siren_finished=lambda: events.put("siren_done"))
    knob = KnobListener(events)
    knob.start()
    threading.Thread(target=keyboard_listener, args=(events,), daemon=True).start()

    def say(text: str):
        print(f"Assistent: {text}")
        audio_handler.speak(text)
        conversation_manager.on_response_spoken()  # starts the siren after the robot has finished speaking

    print("\nKlaar! Mic-knop/Enter=spreken, start=s, pauze=p, uit=q.")

    # The robot introduces itself when the program starts
    say(conversation_manager.get_introduction())

    try:
        while True:
            event = events.get()

            if event == "off":
                conversation_manager.shutdown()  # stops the siren and saves the session
                say("Tot ziens!")
                break

            if event == "siren_done":
                # All siren cycles are over: end the exercise and ask for the second score
                response = conversation_manager.handle_siren_finished()
                if response:
                    say(response)

            elif event == "mic_on":
                audio = audio_handler.record_audio()
                question = audio_handler.transcribe(audio)
                print(f"Jij zei: {question}")
                say(conversation_manager.generate_response(question))

            elif event in ("start", "pause"):
                response = conversation_manager.handle_button(event)
                if response:
                    say(response)
    finally:
        conversation_manager.shutdown()  # saves the session results if the robot is turned off mid-session
        knob.stop()


if __name__ == "__main__":
    main()