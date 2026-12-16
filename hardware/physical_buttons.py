import queue
import re  # Find text patterns
import threading

import serial  # Connects python code to arduino

# Button events the Arduino sends as a line of text:
# 'start'  -> start button pressed
# 'off'    -> off button pressed
# 'pause'  -> pause button pressed
# 'mic_on' -> mic button pressed (same as pressing Enter to talk)
BUTTON_EVENTS = {"start", "off", "pause", "mic_on"}

# Repeats of these are ignored until a different button is received.
# (pause and mic_on are not filtered: pressing them twice in a row is a normal use)
REPEAT_FILTERED_EVENTS = {"start", "off"}

# When you press the encoder button the absolute position will be 0
# SW=5, DT=4, CLK=3
PORT = "/dev/ttyUSB0"       # The COM-port UNO
BAUDRATE = 9600     # Communication speed is equal to the arduino code


class KnobListener:
    """Reads the Arduino in a background thread.

    Button presses are put on `events` (a queue.Queue of strings), so the
    main program can wait for them without blocking on the serial port.
    The latest knob direction/position are kept in `self.direction` / `self.position`.
    """

    def __init__(self, events: queue.Queue, port: str = PORT, baudrate: int = BAUDRATE):
        self.events = events
        self.port = port
        self.baudrate = baudrate
        self.arduino = None
        self.direction = None
        self.position = 0
        self._last_button = None  # last button event that was passed on (used to ignore repeated start/off)
        self._stop = threading.Event()
        self._thread = None

    def start(self) -> bool:
        """Opens the serial connection. Returns False if the Arduino isn't available."""
        try:
            self.arduino = serial.Serial(self.port, self.baudrate, timeout=1)  # waits max 1 second on new data
        except serial.SerialException as e:
            print(f"Kon {self.port} niet openen ({e}). Alleen toetsenbord beschikbaar.")
            return False

        print(f"Verbonden met {self.port}.")
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        return True

    def stop(self):
        self._stop.set()
        if self.arduino and self.arduino.is_open:
            self.arduino.close()  # Closes conn with arduino

    def _run(self):
        while not self._stop.is_set():
            try:
                # Reads one line of the arduino and turns bytes into text
                regel = self.arduino.readline().decode("utf-8", errors="replace").strip()
            except (serial.SerialException, OSError):
                if not self._stop.is_set():
                    print("Verbinding met Arduino verloren.")
                break

            if not regel:
                continue

            # Physical buttons
            if regel.lower() in BUTTON_EVENTS:
                event = regel.lower()
                # start/off: if the same signal is already "on", ignore it until a different button comes in
                if event in REPEAT_FILTERED_EVENTS and event == self._last_button:
                    continue
                self._last_button = event
                self.events.put(event)
                continue

            # Rotary encoder
            richting_match = re.search(r"Rotated:\s*(clockwise|counterclockwise)", regel, re.IGNORECASE)
            positie_match = re.search(r"Encoder Position:\s*(-?\d+)", regel)

            if richting_match:
                self.direction = richting_match.group(1).lower()
            if positie_match:
                self.position = int(positie_match.group(1))


if __name__ == "__main__":
    # Stand-alone test: print every button press. Stop with Ctrl+C
    test_events = queue.Queue()
    listener = KnobListener(test_events)
    if listener.start():
        try:
            while True:
                print(f"Knop: {test_events.get()} (draairichting={listener.direction}, positie={listener.position})")
        except KeyboardInterrupt:
            print("\nProgramma gestopt.")
        finally:
            listener.stop()