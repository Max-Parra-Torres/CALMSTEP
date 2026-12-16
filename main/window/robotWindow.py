"""A window for the robot: a dog that shows emotions, siren lights that flash while the siren plays,
and a box to type to the robot instead of talking. Uses tkinter (standard library; on Manjaro: sudo pacman -S tk).

tkinter is not thread safe, so the window runs in the main thread (window.run) and the robot logic
in a worker thread. The worker never touches tkinter: it only sets plain attributes
(set_mode, set_emotion, show_text, show_user_text) that the window reads while it redraws.
What the patient does in the window (typing, buttons, F-keys) goes to the robot through the on_input callback.
If tkinter or a display is missing, create_window() gives a NullWindow and the robot runs without a window."""
import math
import random
import threading
import time

try:
    import tkinter as tk
except ImportError:  # pragma: no cover
    tk = None

# ---- look ------------------------------------------------------------------
# Everything is drawn in a 360x340 "design" space and then scaled and centred in the window,
# so the dog and the lights stay in the middle whatever the size of the window is.
DESIGN_W, DESIGN_H = 360, 340
FPS_DELAY_MS = 40

FUR = "#d9a066"
FUR_DARK = "#8a5a2b"
MUZZLE = "#f1d3a5"
DARK = "#2b1d14"
TONGUE = "#e8707f"
BACKGROUND = "#f4efe6"

# eyes: open | happy | closed    smile: -1 (frown) .. 1 (big smile)    ears: -1 (perked) .. 1 (drooping)
EMOTIONS = {
    "happy":     dict(eyes="happy",  smile=1.0,  ears=-0.2, brows=None),
    "calm":      dict(eyes="open",   smile=0.5,  ears=0.0,  brows=None),
    "curious":   dict(eyes="open",   smile=0.2,  ears=-1.0, brows="raised"),
    "concerned": dict(eyes="open",   smile=-0.6, ears=0.9,  brows="worried"),
    "sleepy":    dict(eyes="closed", smile=0.3,  ears=0.6,  brows=None),
}

STATUS_TEXT = {"idle": "", "listening": "Ik luister...", "thinking": "Ik denk na", "speaking": ""}

# What the buttons / F-keys send. They are the same inputs as in the terminal:
# "" (Enter) = speak, s = start, p = pause, q = off.
BUTTONS = [("Spreken (F1)", "", "<F1>"), ("Start (F2)", "s", "<F2>"),
           ("Pauze (F3)", "p", "<F3>"), ("Uit (F4)", "q", "<F4>")]


class NullWindow:
    """Same interface as RobotWindow, does nothing. Used when there is no screen."""
    def set_mode(self, mode): pass
    def set_emotion(self, emotion): pass
    def show_text(self, text): pass
    def show_user_text(self, text): pass
    def close(self): pass

    def run(self, target):
        target()


class _Scene:
    """Draws in design coordinates; scales and centres everything in the canvas."""

    def __init__(self, canvas, width, height):
        self.canvas = canvas
        self.s = max(0.3, min(width / DESIGN_W, height / DESIGN_H))
        self.ox = (width - DESIGN_W * self.s) / 2
        self.oy = (height - DESIGN_H * self.s) / 2

    def _xy(self, coords):
        return [(self.ox if i % 2 == 0 else self.oy) + v * self.s for i, v in enumerate(coords)]

    def _kw(self, kw):
        if "width" in kw:
            kw["width"] = max(1, kw["width"] * self.s)
        return kw

    def oval(self, x1, y1, x2, y2, **kw):
        self.canvas.create_oval(*self._xy((x1, y1, x2, y2)), **self._kw(kw))

    def rect(self, x1, y1, x2, y2, **kw):
        self.canvas.create_rectangle(*self._xy((x1, y1, x2, y2)), **self._kw(kw))

    def arc(self, x1, y1, x2, y2, **kw):
        self.canvas.create_arc(*self._xy((x1, y1, x2, y2)), **self._kw(kw))

    def line(self, *coords, **kw):
        self.canvas.create_line(*self._xy(coords), **self._kw(kw))

    def text(self, x, y, size, **kw):
        px, py = self._xy((x, y))
        self.canvas.create_text(px, py, font=("Sans", max(6, int(size * self.s)), "bold"), **kw)


class RobotWindow:
    def __init__(self, siren_active, on_close, on_input):
        """siren_active: function that returns True while the siren is audibly playing.
        on_close: called when the window is closed (X).
        on_input: called with a line of text when the patient presses Enter in the typing box, or uses a
                  button / F-key (those send "", "s", "p" or "q", like the terminal does)."""
        self.siren_active = siren_active
        self.on_close = on_close
        self.on_input = on_input

        # Set from the robot thread, read by the window:
        self.mode = "idle"            # idle | listening | thinking | speaking
        self.emotion = "happy"
        self.caption = ""             # what the robot said
        self.user_caption = ""        # what the patient said or typed
        self._closing = False

        self._next_blink = time.time() + 3
        self._blink_until = 0.0
        self._wrap = 0

        self.root = tk.Tk()           # raises tk.TclError when there is no display
        self.root.title("Calmstep")
        self.root.configure(bg=BACKGROUND)
        self.root.minsize(380, 580)

        self.canvas = tk.Canvas(self.root, width=DESIGN_W, height=DESIGN_H, bg=BACKGROUND, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        self.status_label = tk.Label(self.root, text="", font=("Sans", 12, "bold"), bg=BACKGROUND, fg=FUR_DARK)
        self.status_label.pack(fill="x")
        self.user_label = tk.Label(self.root, text="", font=("Sans", 10, "italic"), bg=BACKGROUND, fg="#6b6b6b",
                                   height=2, justify="center")
        self.user_label.pack(fill="x", padx=15)
        self.caption_label = tk.Label(self.root, text="", font=("Sans", 11), bg=BACKGROUND, fg=DARK,
                                      height=4, justify="center")
        self.caption_label.pack(fill="x", padx=15)

        self.entry = tk.Entry(self.root, font=("Sans", 12))
        self.entry.pack(fill="x", padx=15, pady=(4, 2))
        self.entry.bind("<Return>", self._entry_submitted)
        tk.Label(self.root, text="Typ een zin + Enter, of laat leeg + Enter om te praten",
                 font=("Sans", 9), bg=BACKGROUND, fg="#8a8a8a").pack()

        buttons = tk.Frame(self.root, bg=BACKGROUND)
        buttons.pack(fill="x", padx=15, pady=(4, 12))
        for column, (label, command, key) in enumerate(BUTTONS):
            buttons.columnconfigure(column, weight=1, uniform="buttons")
            tk.Button(buttons, text=label, command=lambda c=command: self._press(c)).grid(
                row=0, column=column, sticky="ew", padx=2)
            self.root.bind(key, lambda event, c=command: self._press(c))

        self.root.protocol("WM_DELETE_WINDOW", self._window_closed)
        self.entry.focus_set()

    # ---- called from the robot thread ---------------------------------
    def set_mode(self, mode: str):
        self.mode = mode

    def set_emotion(self, emotion: str):
        if emotion in EMOTIONS:
            self.emotion = emotion

    def show_text(self, text: str):
        self.caption = text

    def show_user_text(self, text: str):
        self.user_caption = f"Jij: {text}" if text else ""

    def close(self):
        self._closing = True

    # ---- window thread ---------------------------------------------------
    def run(self, target):
        """Runs target (the robot loop) in a thread and keeps the window alive until it is closed."""
        worker = threading.Thread(target=target, daemon=True)
        worker.start()
        self.root.after(FPS_DELAY_MS, self._tick)
        self.root.mainloop()
        worker.join(timeout=10)       # lets the robot save its session if the window was closed

    def _entry_submitted(self, event=None):
        text = self.entry.get()
        self.entry.delete(0, "end")
        self.on_input(text)

    def _press(self, command: str):
        self.on_input(command)
        self.entry.focus_set()

    def _window_closed(self):
        """The X was clicked: tell the robot to shut down properly, and force-close if that takes too long."""
        self.caption = "Even geduld, ik sluit af..."
        self.on_close()
        self.root.after(8000, self.root.destroy)

    def _tick(self):
        if self._closing:
            self.root.destroy()
            return
        self._draw()
        self.status_label.config(text=self._status_text())

        wrap = max(200, self.root.winfo_width() - 40)
        if wrap != self._wrap:
            self._wrap = wrap
            self.user_label.config(wraplength=wrap)
            self.caption_label.config(wraplength=wrap)
        if self.user_label.cget("text") != self.user_caption:
            self.user_label.config(text=self.user_caption)
        if self.caption_label.cget("text") != self.caption:
            self.caption_label.config(text=self.caption)

        self.root.after(FPS_DELAY_MS, self._tick)

    def _status_text(self) -> str:
        text = STATUS_TEXT.get(self.mode, "")
        if self.mode == "thinking":
            text += "." * (int(time.time() * 2) % 3 + 1)
        return text

    # ---- drawing -----------------------------------------------------------
    def _draw(self):
        self.canvas.delete("all")
        width = max(self.canvas.winfo_width(), 50)
        height = max(self.canvas.winfo_height(), 50)
        scene = _Scene(self.canvas, width, height)
        now = time.time()
        look = EMOTIONS[self.emotion]

        eyes, smile, ears, brows = look["eyes"], look["smile"], look["ears"], look["brows"]
        pupil_offset = (0, 0)

        # The mode changes how the dog looks, on top of the emotion
        if self.mode == "listening":
            ears, brows = -1.0, "raised"
            eyes = "open" if eyes == "closed" else eyes
        elif self.mode == "thinking":
            pupil_offset = (6, -7)                      # looks up and away
            eyes = "open" if eyes == "closed" else eyes
        speaking = self.mode == "speaking"

        self._draw_lights(scene, now)
        self._draw_dog(scene, now, eyes, smile, ears, brows, pupil_offset, self._is_blinking(now), speaking)
        if self.mode == "thinking":
            scene.text(180, 100, 28, text="." * (int(now * 2) % 3 + 1) + " ", fill=FUR_DARK)

    def _is_blinking(self, now: float) -> bool:
        if now >= self._next_blink:
            self._blink_until = now + 0.15
            self._next_blink = now + random.uniform(3, 5.5)
        return now < self._blink_until

    def _draw_lights(self, c, now):
        """A light bar above the dog with two lamps that flash red and blue in turns while the siren plays.
        The bar and the lamps are symmetric around x=180, the middle of the dog."""
        c.rect(40, 8, 320, 62, fill="#1c1c24", outline="#000000", width=2)
        active = self.siren_active()
        phase = int(now * 4) % 2
        lamps = [(95, "#ff2d2d", "#4a1414", "#8c2222"), (265, "#2d6bff", "#14224a", "#22408c")]
        for i, (x, on, off, glow) in enumerate(lamps):
            lit = active and phase == i
            if lit:
                c.oval(x - 34, 1, x + 34, 69, fill=glow, outline="")
            c.oval(x - 22, 13, x + 22, 57, fill=on if lit else off, outline="#000000", width=2)

    def _draw_dog(self, c, now, eyes, smile, ears, brows, pupil_offset, blink, speaking):
        # Ears (behind the head): perked ears move up, drooping ears move down and outward
        dy = ears * 28
        dx = max(0, ears) * 10
        c.oval(62 - dx, 118 + dy, 122 - dx, 215 + dy, fill=FUR_DARK, outline=DARK, width=2)
        c.oval(238 + dx, 118 + dy, 298 + dx, 215 + dy, fill=FUR_DARK, outline=DARK, width=2)

        # Head, muzzle, nose
        c.oval(75, 125, 285, 315, fill=FUR, outline=DARK, width=2)
        c.oval(125, 225, 235, 305, fill=MUZZLE, outline="")
        c.oval(162, 224, 198, 246, fill=DARK, outline="")
        c.oval(170, 227, 180, 233, fill="#6b5546", outline="")
        c.line(180, 246, 180, 262, fill=DARK, width=3)

        # Eyes and brows
        for cx in (140, 220):
            self._draw_eye(c, cx, 190, eyes, blink, pupil_offset)
        if brows == "worried":          # inner ends up
            c.line(118, 170, 158, 156, fill=DARK, width=4, capstyle="round")
            c.line(202, 156, 242, 170, fill=DARK, width=4, capstyle="round")
        elif brows == "raised":
            c.line(120, 158, 158, 154, fill=DARK, width=4, capstyle="round")
            c.line(202, 154, 240, 158, fill=DARK, width=4, capstyle="round")

        self._draw_mouth(c, now, smile, speaking)

    def _draw_eye(self, c, cx, cy, style, blink, pupil_offset):
        if style == "happy":
            c.arc(cx - 17, cy - 12, cx + 17, cy + 16, start=0, extent=180, style="arc", width=5, outline=DARK)
        elif style == "closed" or blink:
            c.line(cx - 16, cy + 2, cx + 16, cy + 2, width=5, fill=DARK, capstyle="round")
        else:
            c.oval(cx - 17, cy - 19, cx + 17, cy + 19, fill="white", outline=DARK, width=2)
            px, py = cx + pupil_offset[0], cy + pupil_offset[1]
            c.oval(px - 9, py - 9, px + 9, py + 9, fill=DARK, outline="")
            c.oval(px - 4, py - 6, px + 1, py - 1, fill="white", outline="")

    def _draw_mouth(self, c, now, smile, speaking):
        y = 270
        if speaking:                     # the mouth opens and closes while the robot talks; the tongue is inside it
            h = 6 + abs(math.sin(now * 11)) * 18
            c.oval(160, y - 2, 200, y - 2 + h, fill="#5a1f1f", outline=DARK, width=2)
            if h > 14:
                c.oval(168, y - 2 + h * 0.5, 192, y - 2 + h, fill=TONGUE, outline="")
            return
        curve = smile * 24 if smile >= 0 else smile * 44     # a frown needs a bigger bend to be visible
        c.line(148, y, 180, y + curve, 212, y, smooth=True, width=4, fill=DARK, capstyle="round")


def create_window(siren_active, on_close, on_input):
    """A RobotWindow if tkinter and a display are available, otherwise a NullWindow."""
    if tk is None:
        print("[Geen venster: tkinter is niet geïnstalleerd (Manjaro: sudo pacman -S tk)]")
        return NullWindow()
    try:
        return RobotWindow(siren_active, on_close, on_input)
    except tk.TclError as e:
        print(f"[Geen venster: {e}]")
        return NullWindow()