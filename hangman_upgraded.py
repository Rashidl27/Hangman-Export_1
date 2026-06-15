
import random
import tkinter as tk
from tkinter import messagebox
from pathlib import Path

WORD_BANK = {
    "Animals": ["tiger", "rabbit", "dolphin", "zebra", "panda", "hamster", "gorilla", "penguin"],
    "Technology": ["python", "laptop", "keyboard", "coding", "robot", "monitor", "network", "browser"],
    "Food": ["apple", "pizza", "burger", "cookie", "noodle", "sandwich", "popcorn", "waffle"],
    "Places": ["beach", "garden", "school", "market", "museum", "library", "stadium", "village"],
}

LEVELS = {
    "Easy": {"time": 70, "hints": 2},
    "Medium": {"time": 55, "hints": 3},
    "Hard": {"time": 40, "hints": 4},
}

MODES = ["Solo", "Vs AI", "2 Player"]
MAX_WRONG = 6
HIGH_SCORE_FILE = Path("hangman_high_score.txt")


class HangmanApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Hangman Deluxe")
        self.root.configure(bg="#07101d")
        self.root.geometry("1280x860")
        try:
            self.root.state("zoomed")
        except Exception:
            pass

        # State
        self.level = tk.StringVar(value="Medium")
        self.mode = tk.StringVar(value="Solo")
        self.keyboard_layout = tk.StringVar(value="compact")
        self.sound_on = tk.BooleanVar(value=True)
        self.show_shortcuts = tk.BooleanVar(value=True)
        self.fullscreen = False

        self.player1_name_var = tk.StringVar(value="You")
        self.player2_name_var = tk.StringVar(value="Player 2")

        self.word = ""
        self.category = ""
        self.guessed = set()
        self.wrong_guesses = 0
        self.time_left = 0
        self.hints_left = 0
        self.current_turn = 0
        self.player_names = ["You", "-"]
        self.player_scores = [0, 0]
        self.session_score = 0
        self.high_score = self.load_high_score()
        self.round_number = 1

        self.round_active = False
        self.start_screen_visible = True
        self.is_paused = False
        self.awaiting_ai = False
        self.timer_job = None
        self.ai_job = None
        self.settings_window = None
        self.was_running_before_settings = False
        self.was_running_before_keyboard = False
        self.keyboard_panel_open = False
        self.dropdown_height = 0
        self.dropdown_animating = False
        self.dropdown_target_height = 190
        self.header_glow_index = 0

        # Bindings
        self.root.bind_all("<Key>", self.on_key_press)
        self.root.bind("<F11>", self.toggle_fullscreen)
        self.root.bind("<Escape>", self.exit_fullscreen)

        self.build_ui()
        self.show_start_screen()
        self.animate_header()
        self.root.focus_force()

    # ---------------- Persistence ----------------
    def load_high_score(self):
        try:
            if HIGH_SCORE_FILE.exists():
                return int(HIGH_SCORE_FILE.read_text(encoding="utf-8").strip() or "0")
        except Exception:
            pass
        return 0

    def save_high_score(self):
        try:
            HIGH_SCORE_FILE.write_text(str(self.high_score), encoding="utf-8")
        except Exception:
            pass

    # ---------------- Sound ----------------
    def play_sound(self, kind="click"):
        if not self.sound_on.get():
            return
        try:
            import winsound
            freq = {
                "click": 620,
                "correct": 880,
                "wrong": 220,
                "hint": 740,
                "win": 1180,
                "lose": 160,
                "start": 920,
                "ai": 560,
            }.get(kind, 650)
            winsound.Beep(freq, 120)
        except Exception:
            try:
                self.root.bell()
            except Exception:
                pass

    # ---------------- UI Helpers ----------------
    def card(self, parent, text, bg, fg="white"):
        return tk.Label(parent, text=text, font=("Segoe UI", 11, "bold"), bg=bg, fg=fg, padx=14, pady=8)

    def btn(self, parent, text, cmd, bg, fg="white", width=12, height=1, font=("Segoe UI", 10, "bold")):
        return tk.Button(parent, text=text, command=cmd, width=width, height=height, font=font, bg=bg, fg=fg, relief="flat", bd=0, cursor="hand2", activebackground=bg)

    def style_menu(self, menu, width=12, font=("Segoe UI", 11, "bold")):
        menu.config(width=width, bg="#2563EB", fg="white", activebackground="#1D4ED8", relief="flat", bd=0, highlightthickness=0, font=font)
        menu["menu"].config(bg="white", font=font)

    def make_entry(self, parent, var, width=18):
        return tk.Entry(parent, textvariable=var, font=("Segoe UI", 12), width=width, relief="flat", bd=0, bg="#E2E8F0", fg="#0F172A", insertbackground="#0F172A")

    # ---------------- Build UI ----------------
    def build_ui(self):
        self.main = tk.Frame(self.root, bg="#07101d")
        self.main.pack(fill="both", expand=True)

        header = tk.Frame(self.main, bg="#07101d")
        header.pack(fill="x", pady=(10, 4))
        self.title_label = tk.Label(header, text="🪢 Hangman Deluxe", font=("Segoe UI", 30, "bold"), bg="#07101d", fg="#F8FAFC")
        self.title_label.pack()
        tk.Label(header, text="A-Z guess • Space pause/resume • H hint • N new round • F11 fullscreen", font=("Segoe UI", 10), bg="#07101d", fg="#93C5FD").pack()

        controls = tk.Frame(self.main, bg="#07101d")
        controls.pack(pady=6)
        self.btn(controls, "🔄 New Round", self.confirm_new_round, "#16A34A").pack(side="left", padx=4)
        self.btn(controls, "⏸ Pause", self.pause_game, "#F59E0B", fg="#111827").pack(side="left", padx=4)
        self.btn(controls, "▶ Resume", self.resume_game, "#22C55E", fg="#082F49").pack(side="left", padx=4)
        self.btn(controls, "💡 Hint", self.show_hint, "#8B5CF6").pack(side="left", padx=4)
        self.keyboard_toggle_btn = self.btn(controls, "⌨ Keyboard ▼", self.toggle_keyboard_panel, "#374151", width=14)
        self.keyboard_toggle_btn.pack(side="left", padx=4)
        self.btn(controls, "⚙ Settings", self.open_settings, "#334155").pack(side="left", padx=4)
        self.btn(controls, "🏠 Main Menu", self.return_to_menu, "#0EA5E9", fg="#082F49").pack(side="left", padx=4)

        stats = tk.Frame(self.main, bg="#07101d")
        stats.pack(pady=6)
        self.round_card = self.card(stats, "Round: 1", "#111827")
        self.round_card.pack(side="left", padx=5)
        self.mode_card = self.card(stats, "Mode: Solo", "#0F766E")
        self.mode_card.pack(side="left", padx=5)
        self.category_card = self.card(stats, "Category: -", "#1E293B", fg="#FDE68A")
        self.category_card.pack(side="left", padx=5)
        self.timer_card = self.card(stats, "Time: 0s", "#1D4ED8")
        self.timer_card.pack(side="left", padx=5)
        self.hints_card = self.card(stats, "Hints Left: 0", "#B45309")
        self.hints_card.pack(side="left", padx=5)
        self.high_score_card = self.card(stats, f"High Score: {self.high_score}", "#7C3AED")
        self.high_score_card.pack(side="left", padx=5)

        # animated keyboard panel
        self.keyboard_shell = tk.Frame(self.main, bg="#101826", height=0)
        self.keyboard_shell.pack(fill="x", padx=18, pady=(0, 6))
        self.keyboard_shell.pack_propagate(False)
        inner = tk.Frame(self.keyboard_shell, bg="#101826")
        inner.pack(fill="both", expand=True)
        tk.Label(inner, text="Built-in Keyboard", font=("Segoe UI", 11, "bold"), bg="#101826", fg="white").pack(anchor="w", padx=12, pady=(10, 6))
        self.keyboard_frame = tk.Frame(inner, bg="#101826")
        self.keyboard_frame.pack(anchor="center", pady=(0, 10))
        self.letter_buttons = {}
        self.build_keyboard()

        content = tk.Frame(self.main, bg="#07101d")
        content.pack(fill="both", expand=True)

        left = tk.Frame(content, bg="#07101d")
        left.pack(side="left", padx=(20, 12), pady=8)
        self.canvas = tk.Canvas(left, width=500, height=380, bg="#0B1220", highlightthickness=0)
        self.canvas.pack()

        right = tk.Frame(content, bg="#07101d")
        right.pack(side="left", fill="both", expand=True, padx=(8, 24), pady=8)
        self.word_label = tk.Label(right, text="", font=("Consolas", 36, "bold"), bg="#07101d", fg="#F8FAFC")
        self.word_label.pack(anchor="w", pady=(18, 8))

        self.status_wrap = tk.Frame(right, bg="#14213A")
        self.status_wrap.pack(fill="x", pady=8)
        self.status_label = tk.Label(self.status_wrap, text="", font=("Segoe UI", 12), bg="#14213A", fg="#E2E8F0", wraplength=620, justify="left", anchor="nw", padx=16, pady=12)
        self.status_label.pack(fill="x")

        board = tk.Frame(right, bg="#07101d")
        board.pack(anchor="w", pady=6)
        self.turn_card = self.card(board, "Turn: You", "#2563EB")
        self.turn_card.pack(side="left", padx=(0, 8))
        self.player1_card = self.card(board, "You: 0", "#0F766E")
        self.player1_card.pack(side="left", padx=8)
        self.player2_card = self.card(board, "-", "#0F766E")
        self.player2_card.pack(side="left", padx=8)
        self.session_card = self.card(right, "Session Score: 0", "#0F766E")
        self.session_card.pack(anchor="w", pady=(8, 6))
        self.guessed_label = tk.Label(right, text="Guessed: None", font=("Segoe UI", 11), bg="#07101d", fg="#93C5FD")
        self.guessed_label.pack(anchor="w", pady=4)
        self.keyboard_help = tk.Label(right, text="Shortcuts: A-Z guess • Space pause/resume • H hint • N new round", font=("Segoe UI", 10), bg="#07101d", fg="#60A5FA")
        self.keyboard_help.pack(anchor="w", pady=(10, 0))

        # Start overlay
        self.start_overlay = tk.Frame(self.root, bg="#020617")
        tk.Label(self.start_overlay, text="🪢 Hangman Deluxe", font=("Segoe UI", 38, "bold"), bg="#020617", fg="#F8FAFC").pack(pady=(82, 18))
        tk.Label(self.start_overlay, text="Choose level, mode, and player names before starting.", font=("Segoe UI", 14), bg="#020617", fg="#CBD5E1").pack(pady=8)
        setup = tk.Frame(self.start_overlay, bg="#0F172A", padx=22, pady=20)
        setup.pack(pady=16)
        tk.Label(setup, text="Start Level", font=("Segoe UI", 13, "bold"), bg="#0F172A", fg="white").grid(row=0, column=0, padx=12, pady=8, sticky="w")
        tk.Label(setup, text="Game Mode", font=("Segoe UI", 13, "bold"), bg="#0F172A", fg="white").grid(row=0, column=1, padx=12, pady=8, sticky="w")
        tk.Label(setup, text="Player 1 Name", font=("Segoe UI", 13, "bold"), bg="#0F172A", fg="white").grid(row=2, column=0, padx=12, pady=8, sticky="w")
        self.player2_prompt = tk.Label(setup, text="Player 2 Name", font=("Segoe UI", 13, "bold"), bg="#0F172A", fg="white")
        self.start_level_menu = tk.OptionMenu(setup, self.level, *LEVELS.keys())
        self.style_menu(self.start_level_menu, width=12)
        self.start_level_menu.grid(row=1, column=0, padx=12, pady=8, sticky="w")
        self.start_mode_menu = tk.OptionMenu(setup, self.mode, *MODES)
        self.style_menu(self.start_mode_menu, width=14)
        self.start_mode_menu.grid(row=1, column=1, padx=12, pady=8, sticky="w")
        self.player1_entry = self.make_entry(setup, self.player1_name_var)
        self.player1_entry.grid(row=3, column=0, padx=12, pady=8, sticky="w")
        self.player2_entry = self.make_entry(setup, self.player2_name_var)
        self.mode.trace_add("write", self.refresh_start_inputs)
        self.refresh_start_inputs()
        self.btn(self.start_overlay, "▶ Start Game", self.start_game, "#22C55E", fg="#082F49", width=18, height=2, font=("Segoe UI", 14, "bold")).pack(pady=22)
        tk.Label(self.start_overlay, text="Hard mode gives more hints, but each completed round becomes faster.", font=("Segoe UI", 11), bg="#020617", fg="#93C5FD").pack()
        tk.Label(self.start_overlay, text="Type letters on your keyboard or open the built-in keyboard dropdown when needed.", font=("Segoe UI", 11), bg="#020617", fg="#93C5FD", wraplength=620).pack(pady=(6, 0))

        # Result overlay
        self.result_overlay = tk.Frame(self.root, bg="#020617")
        self.result_title = tk.Label(self.result_overlay, text="Round Over", font=("Segoe UI", 34, "bold"), bg="#020617", fg="#F8FAFC")
        self.result_title.pack(pady=(100, 16))
        self.result_text = tk.Label(self.result_overlay, text="", font=("Segoe UI", 14), bg="#020617", fg="#CBD5E1", justify="center", wraplength=700)
        self.result_text.pack(pady=12)
        row = tk.Frame(self.result_overlay, bg="#020617")
        row.pack(pady=18)
        self.btn(row, "🔄 Continue", self.continue_after_round, "#38BDF8", fg="#082F49", width=16, height=2, font=("Segoe UI", 14, "bold")).pack(side="left", padx=10)
        self.btn(row, "🏠 Main Menu", self.return_to_menu, "#22C55E", fg="#082F49", width=16, height=2, font=("Segoe UI", 14, "bold")).pack(side="left", padx=10)

    # ---------------- Specific requested upgraded features ----------------
    def build_keyboard(self):
        for child in self.keyboard_frame.winfo_children():
            child.destroy()
        self.letter_buttons = {}

        if self.keyboard_layout.get() == "compact":
            rows = ["ABCDEFGHIJKLM", "NOPQRSTUVWXYZ"]
            width, padx = 3, 3
        else:
            rows = ["ABCDEFGHIJ", "KLMNOPQRS", "TUVWXYZ"]
            width, padx = 4, 4

        for row_letters in rows:
            row = tk.Frame(self.keyboard_frame, bg="#101826")
            row.pack(pady=3)
            for ch in row_letters:
                btn = tk.Button(
                    row,
                    text=ch,
                    width=width,
                    height=1,
                    font=("Segoe UI", 10, "bold"),
                    bg="#334155",
                    fg="white",
                    activebackground="#475569",
                    relief="flat",
                    bd=0,
                    cursor="hand2",
                    command=lambda c=ch.lower(): self.guess_letter(c),
                )
                btn.pack(side="left", padx=padx)
                self.letter_buttons[ch.lower()] = btn

    def animate_dropdown(self, open_target):
        if self.dropdown_animating:
            return
        self.dropdown_animating = True
        self.keyboard_panel_open = open_target
        self.keyboard_toggle_btn.config(text="⌨ Keyboard ▲" if open_target else "⌨ Keyboard ▼")
        target = self.dropdown_target_height if open_target else 0

        def step():
            if self.dropdown_height < target:
                self.dropdown_height = min(target, self.dropdown_height + 20)
            elif self.dropdown_height > target:
                self.dropdown_height = max(target, self.dropdown_height - 20)
            self.keyboard_shell.configure(height=self.dropdown_height)
            if self.dropdown_height != target:
                self.root.after(15, step)
            else:
                self.dropdown_animating = False
                if open_target and self.was_running_before_keyboard:
                    self.was_running_before_keyboard = False
                    self.resume_game(auto_from_keyboard=True)
                elif not open_target:
                    self.was_running_before_keyboard = False
            self.root.focus_set()
        step()

    def toggle_keyboard_panel(self):
        self.play_sound("click")
        opening = not self.keyboard_panel_open
        if opening and self.round_active and not self.is_paused:
            self.was_running_before_keyboard = True
            self.pause_game(auto_from_keyboard=True)
        self.animate_dropdown(opening)

    def open_settings(self):
        if self.settings_window is not None and self.settings_window.winfo_exists():
            self.settings_window.lift()
            self.settings_window.focus_force()
            return

        self.was_running_before_settings = self.round_active and not self.is_paused
        if self.was_running_before_settings:
            self.pause_game(auto_from_settings=True)

        self.play_sound("click")
        self.settings_window = tk.Toplevel(self.root)
        self.settings_window.title("Settings")
        self.settings_window.configure(bg="#0F172A")
        self.settings_window.resizable(False, False)
        self.settings_window.transient(self.root)
        self.settings_window.grab_set()

        width, height = 460, 420
        x = max(20, (self.root.winfo_screenwidth() - width) // 2)
        y = max(20, (self.root.winfo_screenheight() - height) // 2)
        self.settings_window.geometry(f"{width}x{height}+{x}+{y}")

        tk.Label(self.settings_window, text="Settings", font=("Segoe UI", 20, "bold"), bg="#0F172A", fg="white").pack(pady=(18, 12))
        panel = tk.Frame(self.settings_window, bg="#111827", padx=18, pady=18)
        panel.pack(fill="both", expand=True, padx=16, pady=8)

        tk.Checkbutton(panel, text="Sound effects", variable=self.sound_on, bg="#111827", fg="white", selectcolor="#111827", activebackground="#111827", activeforeground="white", font=("Segoe UI", 11)).pack(anchor="w", pady=6)
        tk.Checkbutton(panel, text="Show keyboard shortcuts text", variable=self.show_shortcuts, bg="#111827", fg="white", selectcolor="#111827", activebackground="#111827", activeforeground="white", font=("Segoe UI", 11), command=self.apply_settings).pack(anchor="w", pady=6)

        row1 = tk.Frame(panel, bg="#111827")
        row1.pack(fill="x", pady=(12, 6))
        tk.Label(row1, text="Keyboard layout", bg="#111827", fg="white", font=("Segoe UI", 11, "bold")).pack(side="left")
        layout_menu = tk.OptionMenu(row1, self.keyboard_layout, "compact", "wide", command=lambda _v: self.apply_settings())
        self.style_menu(layout_menu, width=10)
        layout_menu.pack(side="right")

        row2 = tk.Frame(panel, bg="#111827")
        row2.pack(fill="x", pady=(6, 6))
        tk.Label(row2, text="Built-in keyboard panel", bg="#111827", fg="white", font=("Segoe UI", 11, "bold")).pack(side="left")
        panel_state = tk.StringVar(value="Open" if self.keyboard_panel_open else "Closed")
        panel_menu = tk.OptionMenu(row2, panel_state, "Open", "Closed", command=self.set_keyboard_panel_state)
        self.style_menu(panel_menu, width=10)
        panel_menu.pack(side="right")

        row3 = tk.Frame(panel, bg="#111827")
        row3.pack(fill="x", pady=(6, 6))
        tk.Label(row3, text="Fullscreen", bg="#111827", fg="white", font=("Segoe UI", 11, "bold")).pack(side="left")
        fs = tk.StringVar(value="On" if self.fullscreen else "Off")
        fs_menu = tk.OptionMenu(row3, fs, "On", "Off", command=self.set_fullscreen_from_settings)
        self.style_menu(fs_menu, width=8)
        fs_menu.pack(side="right")

        tk.Label(panel, text="Tip: The timer pauses while Settings is open and resumes when Settings closes.", bg="#111827", fg="#93C5FD", font=("Segoe UI", 10), justify="left", wraplength=360).pack(anchor="w", pady=(14, 0))
        self.btn(self.settings_window, "Close", self.close_settings, "#22C55E", fg="#082F49", width=14).pack(pady=12)
        self.settings_window.focus_force()

    def close_settings(self):
        self.apply_settings()
        if self.settings_window is not None and self.settings_window.winfo_exists():
            self.settings_window.destroy()
        self.settings_window = None
        if self.was_running_before_settings:
            self.was_running_before_settings = False
            self.resume_game()
        else:
            self.root.focus_set()

    def apply_settings(self):
        if self.show_shortcuts.get():
            self.keyboard_help.pack(anchor="w", pady=(10, 0))
        else:
            self.keyboard_help.pack_forget()
        self.build_keyboard()
        self.root.focus_set()

    def set_keyboard_panel_state(self, value):
        target_open = value == "Open"
        if target_open != self.keyboard_panel_open:
            if target_open and self.round_active and not self.is_paused:
                self.was_running_before_keyboard = True
                self.pause_game(auto_from_keyboard=True)
            self.animate_dropdown(target_open)

    def set_fullscreen_from_settings(self, value):
        target = value == "On"
        if target != self.fullscreen:
            self.toggle_fullscreen()
        self.root.focus_set()

    # ---------------- Start screen ----------------
    def refresh_start_inputs(self, *args):
        mode = self.mode.get()
        if mode == "Solo":
            self.player2_prompt.grid_forget()
            self.player2_entry.grid_forget()
            self.player2_name_var.set("-")
        elif mode == "Vs AI":
            self.player2_prompt.config(text="AI Name")
            self.player2_prompt.grid(row=2, column=1, padx=12, pady=8, sticky="w")
            if self.player2_name_var.get() in ("-", "Player 2"):
                self.player2_name_var.set("AI")
            self.player2_entry.grid(row=3, column=1, padx=12, pady=8, sticky="w")
        else:
            self.player2_prompt.config(text="Player 2 Name")
            self.player2_prompt.grid(row=2, column=1, padx=12, pady=8, sticky="w")
            if self.player2_name_var.get() in ("-", "AI"):
                self.player2_name_var.set("Player 2")
            self.player2_entry.grid(row=3, column=1, padx=12, pady=8, sticky="w")

    # ---------------- Gameplay ----------------
    def choose_word(self):
        self.category = random.choice(list(WORD_BANK.keys()))
        self.word = random.choice(WORD_BANK[self.category])

    def compute_round_settings(self):
        base = LEVELS[self.level.get()]
        return max(15, base["time"] - ((self.round_number - 1) * 3)), base["hints"]

    def cancel_jobs(self):
        if self.timer_job is not None:
            self.root.after_cancel(self.timer_job)
            self.timer_job = None
        if self.ai_job is not None:
            self.root.after_cancel(self.ai_job)
            self.ai_job = None

    def show_start_screen(self):
        self.start_overlay.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.result_overlay.place_forget()
        self.start_screen_visible = True
        self.round_active = False
        self.root.focus_set()

    def start_game(self):
        self.play_sound("start")
        p1 = self.player1_name_var.get().strip() or "You"
        if self.mode.get() == "Solo":
            p2 = "-"
        elif self.mode.get() == "Vs AI":
            p2 = self.player2_name_var.get().strip() or "AI"
        else:
            p2 = self.player2_name_var.get().strip() or "Player 2"
        self.player_names = [p1, p2]
        self.player_scores = [0, 0]
        self.session_score = 0
        self.round_number = 1
        self.start_overlay.place_forget()
        self.start_screen_visible = False
        self.new_game(reset_round=False)
        self.root.focus_set()

    def confirm_new_round(self):
        if self.round_active and not self.start_screen_visible:
            ok = messagebox.askyesno("Start New Round?", "This will restart the current round and lose progress in this round. Continue?")
            if not ok:
                self.root.focus_set()
                return
        self.new_game()

    def new_game(self, reset_round=False):
        self.result_overlay.place_forget()
        self.cancel_jobs()
        if reset_round:
            self.round_number = 1
            self.session_score = 0
            self.player_scores = [0, 0]
        self.choose_word()
        self.guessed = set()
        self.wrong_guesses = 0
        self.time_left, self.hints_left = self.compute_round_settings()
        self.is_paused = False
        self.awaiting_ai = False
        self.current_turn = 0
        self.round_active = True
        if self.mode.get() == "Solo":
            self.player_names[1] = "-"
        elif self.mode.get() == "Vs AI":
            self.player_names[1] = self.player_names[1] or "AI"
        else:
            self.player_names[1] = self.player_names[1] or "Player 2"
        for btn in self.letter_buttons.values():
            btn.config(state="normal", bg="#334155")
        self.draw_existing_parts()
        self.update_labels()
        self.status_label.config(text=f"Round {self.round_number} started on {self.level.get()} • {self.mode.get()} mode. Guess the word before time runs out!")
        self.run_timer()
        self.root.focus_set()

    def update_labels(self):
        displayed_word = " ".join(ch.upper() if ch in self.guessed else "_" for ch in self.word)
        self.word_label.config(text=displayed_word)
        self.round_card.config(text=f"Round: {self.round_number}")
        self.mode_card.config(text=f"Mode: {self.mode.get()}")
        self.category_card.config(text=f"Category: {self.category}")
        self.timer_card.config(text=("⏸ Paused" if self.is_paused else f"Time: {self.time_left}s"), bg=("#F59E0B" if self.is_paused else ("#DC2626" if self.time_left <= 10 else "#1D4ED8")))
        self.hints_card.config(text=f"Hints Left: {self.hints_left}")
        self.high_score_card.config(text=f"High Score: {self.high_score}")
        self.turn_card.config(text=f"Turn: {self.player_names[self.current_turn]}")
        self.player1_card.config(text=f"{self.player_names[0]}: {self.player_scores[0]}")
        self.player2_card.config(text=("Solo Run" if self.mode.get() == "Solo" else f"{self.player_names[1]}: {self.player_scores[1]}"))
        self.session_card.config(text=f"Session Score: {self.session_score}")
        guessed_text = " ".join(sorted(ch.upper() for ch in self.guessed)) if self.guessed else "None"
        self.guessed_label.config(text=f"Guessed: {guessed_text}")

    def run_timer(self):
        self.update_labels()
        if self.is_paused or self.start_screen_visible or not self.round_active:
            return
        if self.time_left > 0:
            self.time_left -= 1
            self.timer_job = self.root.after(1000, self.run_timer)
        else:
            self.end_round(False, f"⏰ Time is up! The word was {self.word.upper()}.")

    def pause_game(self, auto_from_settings=False, auto_from_keyboard=False):
        if not self.round_active:
            return
        if not auto_from_settings and not auto_from_keyboard:
            self.play_sound("click")
        self.is_paused = True
        self.cancel_jobs()
        if auto_from_settings:
            self.status_label.config(text="Settings opened. Timer is paused automatically.")
        elif auto_from_keyboard:
            self.status_label.config(text="Opening built-in keyboard. Timer paused automatically.")
        else:
            self.status_label.config(text="Game paused. Press Resume when you are ready.")
        self.update_labels()

    def resume_game(self, auto_from_keyboard=False):
        if self.start_screen_visible or not self.round_active:
            return
        if self.is_paused:
            if not auto_from_keyboard:
                self.play_sound("click")
            self.is_paused = False
            if auto_from_keyboard:
                self.status_label.config(text="Built-in keyboard opened. Timer resumed automatically.")
            else:
                self.status_label.config(text="Game resumed. Keep going!")
            self.run_timer()

    def show_hint(self):
        if not self.round_active or self.start_screen_visible:
            return
        if self.hints_left <= 0:
            self.status_label.config(text="💡 No hints left in this round.")
            return
        hidden = [ch for ch in self.word if ch not in self.guessed]
        if not hidden:
            self.status_label.config(text="No hint needed — the word is already complete!")
            return
        self.play_sound("hint")
        hint_letter = random.choice(hidden)
        self.hints_left -= 1
        self.session_score = max(0, self.session_score - 5)
        self.status_label.config(text=f"💡 Hint: The word contains the letter '{hint_letter.upper()}'. (-5 session score)")
        self.update_labels()

    def best_ai_guess(self):
        pattern = ''.join(ch if ch in self.guessed else '_' for ch in self.word)
        candidates = []
        wrong_letters = {g for g in self.guessed if g not in self.word}
        for words in WORD_BANK.values():
            for candidate in words:
                if len(candidate) != len(self.word):
                    continue
                if any(pattern[i] != '_' and candidate[i] != pattern[i] for i in range(len(candidate))):
                    continue
                if any(w in candidate for w in wrong_letters):
                    continue
                candidates.append(candidate)
        if not candidates:
            candidates = [w for group in WORD_BANK.values() for w in group if len(w) == len(self.word)]
        remaining = [ch for ch in 'abcdefghijklmnopqrstuvwxyz' if ch not in self.guessed]
        if not remaining:
            return None
        best, score = remaining[0], -1
        for ch in remaining:
            count = sum(1 for word in candidates if ch in word)
            if count > score:
                best, score = ch, count
        return best

    def ai_turn(self):
        if not self.round_active or self.is_paused or self.start_screen_visible:
            return
        letter = self.best_ai_guess()
        if letter:
            self.apply_guess(letter, guessed_by_ai=True)

    def apply_guess(self, letter, guessed_by_ai=False):
        if letter in self.guessed:
            return
        self.guessed.add(letter)
        if letter in self.letter_buttons:
            self.letter_buttons[letter].config(state="disabled", bg="#1E293B")
        actor = self.player_names[self.current_turn]
        if letter in self.word:
            hits = self.word.count(letter)
            points = 10 * hits
            self.player_scores[self.current_turn] += points
            self.session_score += points
            self.play_sound("ai" if guessed_by_ai else "correct")
            self.status_label.config(text=f"✅ {'AI' if guessed_by_ai else actor} guessed '{letter.upper()}' correctly. +{points} points.")
        else:
            self.wrong_guesses += 1
            self.session_score = max(0, self.session_score - 3)
            self.play_sound("wrong")
            self.status_label.config(text=f"❌ {'AI' if guessed_by_ai else actor} guessed '{letter.upper()}' wrong. {MAX_WRONG - self.wrong_guesses} drawing steps left.")
        self.draw_existing_parts()
        self.update_labels()
        self.check_game_state()
        if not self.round_active:
            return
        if self.mode.get() == "Vs AI":
            if guessed_by_ai:
                self.current_turn = 0
                self.awaiting_ai = False
                self.enable_remaining_buttons()
                self.status_label.config(text=self.status_label.cget("text") + " Your turn now.")
            else:
                self.current_turn = 1
                self.awaiting_ai = True
                self.disable_all_letters()
                self.status_label.config(text=self.status_label.cget("text") + " AI is thinking...")
                self.ai_job = self.root.after(700, self.ai_turn)
        elif self.mode.get() == "2 Player":
            self.current_turn = 1 - self.current_turn
            self.status_label.config(text=self.status_label.cget("text") + f" Next turn: {self.player_names[self.current_turn]}.")
        else:
            self.current_turn = 0
        self.update_labels()

    def guess_letter(self, letter):
        if not self.round_active or self.is_paused or self.start_screen_visible or self.result_overlay.winfo_ismapped():
            return
        if self.awaiting_ai:
            self.status_label.config(text="AI is taking its turn. Please wait.")
            return
        self.apply_guess(letter)

    def enable_remaining_buttons(self):
        for ch, btn in self.letter_buttons.items():
            if ch not in self.guessed:
                btn.config(state="normal")

    def disable_all_letters(self):
        for btn in self.letter_buttons.values():
            btn.config(state="disabled")

    def check_game_state(self):
        if all(ch in self.guessed for ch in self.word):
            self.end_round(True, f"🎉 The word {self.word.upper()} is complete.")
        elif self.wrong_guesses >= MAX_WRONG:
            self.end_round(False, f"💀 The hangman is complete. The word was {self.word.upper()}.")

    def end_round(self, win, reason):
        self.round_active = False
        self.awaiting_ai = False
        self.cancel_jobs()
        self.disable_all_letters()
        if self.mode.get() == "Solo":
            winner_text = ""
            if win:
                bonus = 50 + self.time_left + (self.hints_left * 5)
                self.session_score += bonus
                self.player_scores[0] += bonus
                winner_text = f"{self.player_names[0]} earned a bonus of {bonus}."
                self.round_number += 1
            else:
                self.round_number = 1
        else:
            if self.player_scores[0] > self.player_scores[1]:
                winner_text = f"Winner: {self.player_names[0]}"
            elif self.player_scores[1] > self.player_scores[0]:
                winner_text = f"Winner: {self.player_names[1]}"
            else:
                winner_text = "Winner: Draw"
            self.round_number = self.round_number + 1 if win else 1
        self.high_score = max(self.high_score, self.session_score)
        self.save_high_score()
        self.update_labels()
        self.play_sound("win" if win else "lose")
        title = "🎉 You Win!" if win and self.mode.get() == "Solo" else ("🏁 Round Complete" if win else "💀 Game Over")
        lines = [reason, winner_text, f"Session Score: {self.session_score}", f"High Score: {self.high_score}"]
        lines.append(f"Next round will be Round {self.round_number} with less time." if win else "Round difficulty resets to Round 1 after a loss.")
        self.result_title.config(text=title)
        self.result_text.config(text="\n".join(line for line in lines if line))
        self.result_overlay.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.root.focus_set()

    def continue_after_round(self):
        self.play_sound("click")
        self.result_overlay.place_forget()
        self.new_game(reset_round=False)
        self.root.focus_set()

    def return_to_menu(self):
        self.play_sound("click")
        self.cancel_jobs()
        self.keyboard_panel_open = False
        self.dropdown_height = 0
        self.keyboard_shell.configure(height=0)
        self.keyboard_toggle_btn.config(text="⌨ Keyboard ▼")
        self.result_overlay.place_forget()
        self.show_start_screen()

    # ---------------- Drawing ----------------
    def draw_gallows(self):
        self.canvas.delete("all")
        self.canvas.create_rectangle(0, 0, 500, 380, fill="#0B1220", outline="#0B1220")
        self.canvas.create_line(65, 330, 245, 330, fill="white", width=4)
        self.canvas.create_line(118, 330, 118, 50, fill="white", width=4)
        self.canvas.create_line(118, 50, 305, 50, fill="white", width=4)
        self.canvas.create_line(305, 50, 305, 90, fill="white", width=4)

    def draw_background_accents(self):
        for x, y, r, color in [(420, 34, 18, "#0EA5E9"), (392, 78, 11, "#8B5CF6"), (68, 30, 13, "#22C55E")]:
            self.canvas.create_oval(x-r, y-r, x+r, y+r, outline=color, width=2)

    def draw_existing_parts(self):
        self.draw_gallows()
        self.draw_background_accents()
        if self.wrong_guesses >= 1:
            self.canvas.create_oval(274, 90, 336, 152, outline="#F8FAFC", width=4)
        if self.wrong_guesses >= 2:
            self.canvas.create_line(305, 152, 305, 236, fill="#F8FAFC", width=4)
        if self.wrong_guesses >= 3:
            self.canvas.create_line(305, 175, 262, 203, fill="#F8FAFC", width=4)
        if self.wrong_guesses >= 4:
            self.canvas.create_line(305, 175, 348, 203, fill="#F8FAFC", width=4)
        if self.wrong_guesses >= 5:
            self.canvas.create_line(305, 236, 269, 294, fill="#F8FAFC", width=4)
        if self.wrong_guesses >= 6:
            self.canvas.create_line(305, 236, 341, 294, fill="#F8FAFC", width=4)

    def animate_header(self):
        palette = ["#F8FAFC", "#93C5FD", "#60A5FA", "#93C5FD"]
        self.title_label.config(fg=palette[self.header_glow_index % len(palette)])
        self.header_glow_index += 1
        self.root.after(650, self.animate_header)

    # ---------------- Window / Key Handling ----------------
    def toggle_fullscreen(self, event=None):
        self.fullscreen = not self.fullscreen
        try:
            self.root.attributes("-fullscreen", self.fullscreen)
        except Exception:
            try:
                self.root.state("zoomed" if self.fullscreen else "normal")
            except Exception:
                pass
        return "break"

    def exit_fullscreen(self, event=None):
        self.fullscreen = False
        try:
            self.root.attributes("-fullscreen", False)
        except Exception:
            try:
                self.root.state("normal")
            except Exception:
                pass
        return "break"

    def on_key_press(self, event):
        focused = self.root.focus_get()
        if focused in {self.player1_entry, self.player2_entry}:
            return
        key = event.keysym
        char = event.char.lower() if event.char else ""
        if key == "F11":
            self.toggle_fullscreen()
            return
        if key == "Escape":
            self.exit_fullscreen()
            return
        if key == "space":
            if self.start_screen_visible:
                self.start_game()
            elif self.is_paused:
                self.resume_game()
            else:
                self.pause_game()
            return
        if char == "h":
            self.show_hint()
            return
        if char == "n":
            self.confirm_new_round()
            return
        if char and char.isalpha() and len(char) == 1:
            self.guess_letter(char)


def main():
    root = tk.Tk()
    HangmanApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
