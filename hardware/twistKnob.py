import re # Find text patterns
import serial # Connects python code to arduino

# 'start' als start gedrukt is
# 'off' als off gedrukt is
# 'pause" op pauze
# 'mic_on' for mic button


# When you press a button the absolute position will be 0
# SW=5, DT=4, CLK=3
PORT = "COM6"       # The COM-port UNO
BAUDRATE = 9600     # Communication speed is equal to the arduino code

arduino = serial.Serial(PORT, BAUDRATE, timeout=1)  # Opens serial connection and waits 1 second on new data
print(f"Verbonden met {PORT}. Stoppen: Ctrl+C")

try:
    while True:
        regel = arduino.readline().decode("utf-8", errors="replace").strip() # Reads one line of the arduino and turns bytes into text

        if not regel:
            continue

        richting_match = re.search(r"Rotated:\s*(clockwise|counterclockwise)", regel, re.IGNORECASE) # Search line clockwise/couterclockwise
        positie_match = re.search(r"Encoder Position:\s*(-?\d+)", regel) # Search line of encoder position

        if richting_match:
            richting = richting_match.group(1).lower() # Fetches found direction string out of instruction

        if positie_match:
            positie = int(positie_match.group(1)) # Fetches found direction string out of instruction
            print(f"Resultaat: {richting}, positie = {positie}")

except KeyboardInterrupt:
    print("\nProgramma gestopt.")
finally:
    arduino.close() # Closes conn with arduino
