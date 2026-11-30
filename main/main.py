from audio_handler import AudioHandler
from conversation import ConversationManager

# TODO: Add small interaction window with face that uses emotion and the output is displayed in a text bubble
def main():
    print("=== Offline Voice Assistant (Dutch) ===")
    print("Initialiseren van modellen (dit kan even duren)...")
    
    audio_handler = AudioHandler()
    conversation_manager = ConversationManager()
    
    print("\nKlaar! Druk op Enter om te spreken, of typ 'q' om te stoppen.")

    while True:
        cmd = input("\n[Enter]=spreken, [q]=stoppen: ").strip().lower()
        if cmd == "q":
            print("Tot ziens!")
            break

        audio = audio_handler.record_audio()
        question = audio_handler.transcribe(audio)
        print(f"Jij zei: {question}")

        response = conversation_manager.generate_response(question)
        print(f"Assistent: {response}")

        audio_handler.speak(response)

if __name__ == "__main__":
    main()
