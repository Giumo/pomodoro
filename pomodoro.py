# -*- coding: utf-8 -*-
import tkinter as tk
import time
import threading
import datetime
import json
import os
import winsound

# ---------------------------------------------------------------------------
# Costanti
# ---------------------------------------------------------------------------
DEFAULT_FOCUS       = 25
DEFAULT_SHORT_BREAK = 5
DEFAULT_LONG_BREAK  = 20
POMODOROS_BEFORE_LONG = 4

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pomodoro_data.json")
ICON_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tomato_icon.ppm")

STATE_FOCUS = "focus"
STATE_SHORT = "short_break"
STATE_LONG  = "long_break"

COLORS = {
    STATE_FOCUS: {"bg": "#1a1a2e", "accent": "#e94560", "text": "#eaeaea"},
    STATE_SHORT: {"bg": "#0f3460", "accent": "#1a6ea8", "text": "#eaeaea"},
    STATE_LONG:  {"bg": "#16213e", "accent": "#0f3460", "text": "#eaeaea"},
}
ALERT_COLOR = "#ff6b00"   # arancio lampeggiante alla fine del focus

LABELS = {
    STATE_FOCUS: "Focus",
    STATE_SHORT: "Pausa corta",
    STATE_LONG:  "Pausa lunga",
}

# ---------------------------------------------------------------------------
# Icona pomodoro (PPM generata a runtime, nessuna dipendenza esterna)
# ---------------------------------------------------------------------------

def _generate_tomato_ppm(size=48):
    cx, cy = size // 2, size // 2 + 3
    r      = size // 2 - 4

    def in_circle(x, y, ox, oy, rad):
        return (x - ox) ** 2 + (y - oy) ** 2 <= rad ** 2

    lines = []
    for y in range(size):
        row = []
        for x in range(size):
            # Gambo
            if size // 2 - 3 <= x <= size // 2 + 2 and 2 <= y <= size // 2 - 2:
                row.append("34 139 34")
            # Foglie
            elif in_circle(x, y, cx - 7, cy - r + 2, 6) or \
                 in_circle(x, y, cx + 7, cy - r + 2, 6):
                row.append("45 160 45")
            # Corpo pomodoro
            elif in_circle(x, y, cx, cy, r):
                # Riflesso chiaro in alto a sinistra
                if in_circle(x, y, cx - r // 3, cy - r // 3, r // 4):
                    row.append("255 100 100")
                else:
                    row.append("210 40 40")
            else:
                row.append("26 26 46")   # sfondo app
        lines.append(" ".join(row))

    return f"P3\n{size} {size}\n255\n" + "\n".join(lines)


def create_icon_file():
    ppm = _generate_tomato_ppm(48)
    with open(ICON_FILE, "w") as f:
        f.write(ppm)


# ---------------------------------------------------------------------------
# Persistenza dati giornalieri
# ---------------------------------------------------------------------------

def _today_key():
    return datetime.date.today().isoformat()

def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f)

def get_today_stats(data):
    return data.get(_today_key(), {"pomodoros": 0, "minutes": 0})

def increment_pomodoro(data, minutes):
    key = _today_key()
    if key not in data:
        data[key] = {"pomodoros": 0, "minutes": 0}
    data[key]["pomodoros"] += 1
    data[key]["minutes"]   += minutes
    save_data(data)

def reset_today(data):
    data[_today_key()] = {"pomodoros": 0, "minutes": 0}
    save_data(data)

# ---------------------------------------------------------------------------
# Applicazione
# ---------------------------------------------------------------------------

class PomodoroApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Pomodoro")
        self.root.resizable(False, False)

        # Stato
        self.state          = STATE_FOCUS
        self.focus_minutes  = tk.IntVar(value=DEFAULT_FOCUS)
        self.running        = False
        self.remaining_sec  = DEFAULT_FOCUS * 60
        self.pomodoros_done = 0
        self.beep_enabled   = tk.BooleanVar(value=True)
        self._after_id      = None
        self._blink_id      = None
        self._alert_id      = None

        self.data = load_data()

        self._build_ui()
        self._apply_colors()
        self._update_display()
        self._update_stats()
        self._set_icon()

    # ------------------------------------------------------------------
    # Icona
    # ------------------------------------------------------------------

    def _set_icon(self):
        ico = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tomato.ico")
        try:
            # .ico: icona nitida per finestra e taskbar
            self.root.iconbitmap(ico)
        except Exception:
            # fallback: PPM tramite iconphoto
            try:
                create_icon_file()
                photo = tk.PhotoImage(file=ICON_FILE)
                self.root.iconphoto(True, photo)
                self._icon_photo = photo
            except Exception:
                pass
        self.root.title("Pomodoro")

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------

    def _build_ui(self):
        root = self.root
        root.configure(padx=32, pady=20)

        # Stato corrente
        self.lbl_state = tk.Label(root, text="", font=("Segoe UI", 12, "bold"),
                                  bd=0, relief="flat")
        self.lbl_state.pack(pady=(0, 2))

        # Timer grande
        self.lbl_timer = tk.Label(root, text="00:00",
                                  font=("Segoe UI Mono", 64, "bold"),
                                  bd=0, relief="flat")
        self.lbl_timer.pack()

        # Pulsanti principali: Start + Reset
        btn_frame = tk.Frame(root)
        btn_frame.pack(pady=(14, 6))

        self.btn_start = tk.Button(btn_frame, text="▶  Start", width=10,
                                   font=("Segoe UI", 11), relief="flat",
                                   cursor="hand2", command=self._toggle)
        self.btn_start.grid(row=0, column=0, padx=6)

        btn_reset = tk.Button(btn_frame, text="↺  Reset", width=10,
                              font=("Segoe UI", 11), relief="flat",
                              cursor="hand2", command=self._reset)
        btn_reset.grid(row=0, column=1, padx=6)

        self._sep = tk.Frame(root, height=1)
        self._sep.pack(fill="x", pady=10)

        # Configurazione focus + pulsante Default
        cfg_frame = tk.Frame(root)
        cfg_frame.pack()

        tk.Label(cfg_frame, text="Focus:", font=("Segoe UI", 10)).grid(
            row=0, column=0, sticky="w", padx=(0, 6))

        self.spin_focus = tk.Spinbox(cfg_frame, from_=1, to=99, width=4,
                                     textvariable=self.focus_minutes,
                                     font=("Segoe UI", 11), relief="flat", bd=1,
                                     command=self._on_focus_change)
        self.spin_focus.bind("<FocusOut>", lambda e: self._on_focus_change())
        self.spin_focus.bind("<Return>",   lambda e: self._on_focus_change())
        self.spin_focus.grid(row=0, column=1)

        tk.Label(cfg_frame, text="min", font=("Segoe UI", 10)).grid(
            row=0, column=2, padx=(4, 16))

        btn_default = tk.Button(cfg_frame, text="Default", font=("Segoe UI", 9),
                                relief="flat", cursor="hand2",
                                command=self._set_defaults)
        btn_default.grid(row=0, column=3)

        # Beep toggle
        beep_frame = tk.Frame(root)
        beep_frame.pack(pady=(8, 0))

        self.chk_beep = tk.Checkbutton(beep_frame, text="Suono alla scadenza",
                                        variable=self.beep_enabled,
                                        font=("Segoe UI", 10), relief="flat",
                                        bd=0, cursor="hand2")
        self.chk_beep.pack()

        self._sep2 = tk.Frame(root, height=1)
        self._sep2.pack(fill="x", pady=10)

        # Statistiche + pulsante reset
        stats_frame = tk.Frame(root)
        stats_frame.pack()

        self.lbl_stats = tk.Label(stats_frame, text="", font=("Segoe UI", 10),
                                   justify="center")
        self.lbl_stats.grid(row=0, column=0, padx=(0, 10))

        btn_reset_stats = tk.Button(stats_frame, text="Azzera", font=("Segoe UI", 9),
                                    relief="flat", cursor="hand2",
                                    command=self._reset_stats)
        btn_reset_stats.grid(row=0, column=1)

        # Pomodori di sessione
        self.lbl_session = tk.Label(root, text="", font=("Segoe UI", 9))
        self.lbl_session.pack(pady=(6, 0))

        # Raccolta widget per colorazione
        self._bg_widgets    = [root, cfg_frame, btn_frame, beep_frame,
                               stats_frame]
        self._label_widgets = [self.lbl_state, self.lbl_timer,
                               self.lbl_stats, self.lbl_session,
                               self.chk_beep]
        self._label_widgets += [w for w in cfg_frame.winfo_children()
                                if isinstance(w, tk.Label)]
        self._accent_buttons = [self.btn_start]
        self._plain_buttons  = [btn_reset, btn_default, btn_reset_stats]
        self._seps           = [self._sep, self._sep2]

    # ------------------------------------------------------------------
    # Colori
    # ------------------------------------------------------------------

    def _apply_colors(self, override_bg=None):
        c  = COLORS[self.state]
        bg = override_bg or c["bg"]
        acc, fg = c["accent"], c["text"]

        self.root.configure(bg=bg)
        for w in self._bg_widgets:
            try:
                w.configure(bg=bg)
            except Exception:
                pass
        for w in self._label_widgets:
            try:
                w.configure(bg=bg, fg=fg)
            except Exception:
                pass
        for w in self._accent_buttons:
            w.configure(bg=acc, fg=fg, activebackground=acc, activeforeground=fg)
        for w in self._plain_buttons:
            w.configure(bg="#2a2a4a", fg=fg, activebackground="#3a3a5a",
                        activeforeground=fg)
        for s in self._seps:
            s.configure(bg=acc)
        self.spin_focus.configure(bg="#2a2a4a", fg=fg,
                                  insertbackground=fg, buttonbackground="#3a3a5a")
        self.chk_beep.configure(bg=bg, fg=fg, selectcolor=acc,
                                 activebackground=bg, activeforeground=fg)

    # ------------------------------------------------------------------
    # Timer
    # ------------------------------------------------------------------

    def _toggle(self):
        if self.running:
            self._pause()
        else:
            self._start()

    def _start(self):
        self.running = True
        self.btn_start.configure(text="⏸  Pausa")
        self._tick()

    def _pause(self):
        self.running = False
        self.btn_start.configure(text="▶  Start")
        if self._after_id:
            self.root.after_cancel(self._after_id)

    def _reset(self):
        self._stop_alert()
        self._pause()
        self.state = STATE_FOCUS
        self.remaining_sec = self.focus_minutes.get() * 60
        self.btn_start.configure(text="▶  Start")
        self._apply_colors()
        self._update_display()

    def _tick(self):
        if not self.running:
            return
        if self.remaining_sec > 0:
            self.remaining_sec -= 1
            self._update_display()
            self._after_id = self.root.after(1000, self._tick)
        else:
            self._on_timer_end()

    def _on_timer_end(self):
        self.running = False
        self.btn_start.configure(text="▶  Start")

        if self.beep_enabled.get():
            self._play_beep()

        if self.state == STATE_FOCUS:
            self.pomodoros_done += 1
            increment_pomodoro(self.data, self.focus_minutes.get())
            self._update_stats()
            self._start_alert()          # lampeggio visivo + taskbar

            if self.pomodoros_done % POMODOROS_BEFORE_LONG == 0:
                self.state = STATE_LONG
                self.remaining_sec = DEFAULT_LONG_BREAK * 60
            else:
                self.state = STATE_SHORT
                self.remaining_sec = DEFAULT_SHORT_BREAK * 60
        else:
            self._stop_alert()
            self.state = STATE_FOCUS
            self.remaining_sec = self.focus_minutes.get() * 60

        self._apply_colors()
        self._update_display()
        self._update_session_label()

    # ------------------------------------------------------------------
    # Allerta visiva (lampeggio interno + taskbar)
    # ------------------------------------------------------------------

    def _start_alert(self):
        self._alert_phase = 0
        self._flash_taskbar(start=True)
        self._alert_blink()

    def _alert_blink(self):
        self._alert_phase += 1
        use_alert = (self._alert_phase % 2 == 1)
        self._apply_colors(override_bg=ALERT_COLOR if use_alert else None)
        # Aggiorna anche il titolo
        self.root.title("⏰ PAUSA!" if use_alert else "Pomodoro")
        self._alert_id = self.root.after(500, self._alert_blink)

    def _stop_alert(self):
        if self._alert_id:
            self.root.after_cancel(self._alert_id)
            self._alert_id = None
        self.root.title("Pomodoro")
        self._flash_taskbar(start=False)

    def _flash_taskbar(self, start: bool):
        try:
            import ctypes, ctypes.wintypes

            class FLASHWINFO(ctypes.Structure):
                _fields_ = [
                    ("cbSize",    ctypes.c_uint),
                    ("hwnd",      ctypes.wintypes.HWND),
                    ("dwFlags",   ctypes.c_uint),
                    ("uCount",    ctypes.c_uint),
                    ("dwTimeout", ctypes.c_uint),
                ]

            FLASHW_STOP  = 0
            FLASHW_ALL   = 0x3
            FLASHW_TIMER = 0x4

            hwnd = self.root.winfo_id()
            fi = FLASHWINFO(
                cbSize    = ctypes.sizeof(FLASHWINFO),
                hwnd      = hwnd,
                dwFlags   = (FLASHW_ALL | FLASHW_TIMER) if start else FLASHW_STOP,
                uCount    = 0,
                dwTimeout = 500,
            )
            ctypes.windll.user32.FlashWindowEx(ctypes.byref(fi))
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Beep (thread separato)
    # ------------------------------------------------------------------

    def _play_beep(self):
        is_focus_end = (self.state == STATE_FOCUS)

        def _beep():
            try:
                if is_focus_end:
                    for _ in range(3):
                        winsound.Beep(880, 300)
                        time.sleep(0.15)
                else:
                    winsound.Beep(660, 800)
            except Exception:
                pass

        threading.Thread(target=_beep, daemon=True).start()

    # ------------------------------------------------------------------
    # Display
    # ------------------------------------------------------------------

    def _update_display(self):
        mins, secs = divmod(self.remaining_sec, 60)
        self.lbl_timer.configure(text=f"{mins:02d}:{secs:02d}")
        self.lbl_state.configure(text=LABELS[self.state])
        self._update_session_label()

    def _update_stats(self):
        stats = get_today_stats(self.data)
        self.lbl_stats.configure(
            text=f"Oggi: {stats['pomodoros']} pomodori  •  {stats['minutes']} min"
        )

    def _update_session_label(self):
        if self.pomodoros_done > 0:
            dots = "🍅" * self.pomodoros_done
            nxt  = POMODOROS_BEFORE_LONG - (self.pomodoros_done % POMODOROS_BEFORE_LONG)
            suffix = f"  (pausa lunga tra {nxt})" if nxt < POMODOROS_BEFORE_LONG else ""
            self.lbl_session.configure(text=dots + suffix)
        else:
            self.lbl_session.configure(text="")

    # ------------------------------------------------------------------
    # Azioni pulsanti
    # ------------------------------------------------------------------

    def _set_defaults(self):
        """Ripristina focus a 25 min e resetta il timer se non in corso."""
        self.focus_minutes.set(DEFAULT_FOCUS)
        if not self.running and self.state == STATE_FOCUS:
            self.remaining_sec = DEFAULT_FOCUS * 60
            self._update_display()

    def _reset_stats(self):
        reset_today(self.data)
        self._update_stats()

    def _on_focus_change(self):
        if not self.running and self.state == STATE_FOCUS:
            try:
                val = max(1, min(99, int(self.focus_minutes.get())))
                self.focus_minutes.set(val)
                self.remaining_sec = val * 60
                self._update_display()
            except (ValueError, tk.TclError):
                pass


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    root = tk.Tk()
    root.geometry("360x430")
    PomodoroApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
