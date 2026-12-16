import queue
import threading

from audio_handler import AudioHandler
from conversation.conversationManager import ConversationManager
from window.robotEmotions import emotion_for_conversation
from hardware.physical_buttons import KnobListener
from window.robotWindow import create_window

# Keyboard fallback so you can test without the Arduino. The same input works in the terminal and in the window.
# (Enter = mic button, s = start, p = pause, q = off; anything else you type is sent to the robot as text)
KEYBOARD_MAP = {"": "mic_on", "s": "start", "p": "pause", "q": "off"}


def input_to_event(line: str):
    """A line typed in the terminal or in the window: a command, or text for the robot ("text", sentence)."""
    line = line.strip()
    return KEYBOARD_MAP.get(line.lower()) or ("text", line)


def keyboard_listener(events: queue.Queue):
    while True:
        try:
            line = input()
        except EOFError:
            return
        events.put(input_to_event(line))


def robot_loop(audio_handler, conversation_manager, events, knob, window):
    """The event loop of the robot. Runs in a worker thread when there is a window (the window needs the main thread)."""

    def say(text: str, emotion: str | None = None):
        print(f"Assistent: {text}")
        window.show_text(text)
        window.set_emotion(emotion or emotion_for_conversation(conversation_manager))
        window.set_mode("speaking")
        audio_handler.speak(text)
        window.set_mode("idle")
        conversation_manager.on_response_spoken()  # starts the siren after the robot has finished speaking

    print("\nKlaar! Mic-knop/Enter=spreken, start=s, pauze=p, uit=q. Typ een zin + Enter om te typen.")

    # The robot introduces itself when the program starts
    say(conversation_manager.get_introduction())

    try:
        while True:
            event = events.get()

            if event == "off":
                conversation_manager.shutdown()  # stops the siren and saves the session
                say("Tot ziens!", emotion="happy")
                window.set_emotion("sleepy")
                break

            if event == "siren_done":
                # All siren cycles are over: end the exercise and ask for the second score
                response = conversation_manager.handle_siren_finished()
                if response:
                    say(response)

            elif isinstance(event, tuple) and event[0] == "text":
                # The patient typed instead of talking
                question = event[1]
                print(f"Jij typte: {question}")
                window.show_user_text(question)
                window.set_mode("thinking")
                say(conversation_manager.generate_response(question))

            elif event == "mic_on":
                window.set_mode("listening")
                audio = audio_handler.record_audio()

                # The recording is over (second press of the mic button / Enter): confirm that it is being processed
                window.set_mode("thinking")
                print("Verwerken... (ik ben aan het uitzoeken wat je zei)")
                question = audio_handler.transcribe(audio)

                print(f"Jij zei: {question}")
                window.show_user_text(question)
                say(conversation_manager.generate_response(question))

            elif event in ("start", "pause"):
                response = conversation_manager.handle_button(event)
                if response:
                    say(response)
    finally:
        conversation_manager.shutdown()  # saves the session results if the robot is turned off mid-session
        knob.stop()
        window.close()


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

    # Window with the dog and the siren lights. The lights flash while the siren plays (and is not paused).
    # Closing the window turns the robot off like the off button does.
    window = create_window(
        siren_active=lambda: conversation_manager.siren.playing and not conversation_manager.paused,
        on_close=lambda: events.put("off"),
        on_input=lambda line: events.put(input_to_event(line)),
    )
    window.run(lambda: robot_loop(audio_handler, conversation_manager, events, knob, window))


if __name__ == "__main__":
    main()