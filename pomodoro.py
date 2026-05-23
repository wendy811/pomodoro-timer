import tkinter as tk
from tkinter import ttk, messagebox
import time
import threading
import json
import os
from datetime import datetime
from plyer import notification
import winsound

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pomodoro_data.json")

POMODORO_MIN = 25
SHORT_BREAK_MIN = 5
LONG_BREAK_MIN = 15
MAX_CYCLES_BEFORE_LONG_BREAK = 4

THEME = {
    "bg": "#1e1e2e",
    "fg": "#cdd6f4",
    "accent": "#f38ba8",
    "accent2": "#a6e3a1",
    "accent3": "#89b4fa",
    "card": "#313244",
    "card_hover": "#45475a",
    "font": ("Segoe UI", 10),
    "font_large": ("Segoe UI", 48, "bold"),
    "font_medium": ("Segoe UI", 14),
    "font_small": ("Segoe UI", 9),
}


def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"tasks": [], "total_pomodoros": 0, "today_pomodoros": 0, "today_date": str(datetime.now().date())}


def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


class PomodoroTimer:
    def __init__(self, root):
        self.root = root
        self.root.title("Pomodoro Timer")
        self.root.geometry("480x640")
        self.root.configure(bg=THEME["bg"])
        self.root.resizable(False, False)

        try:
            self.root.iconbitmap(default="")
        except Exception:
            pass

        self.data = load_data()
        today = str(datetime.now().date())
        if self.data["today_date"] != today:
            self.data["today_date"] = today
            self.data["today_pomodoros"] = 0
            save_data(self.data)

        self.state = "idle"
        self.mode = "pomodoro"
        self.remaining = POMODORO_MIN * 60
        self.paused = False
        self.running = False
        self.cycles_done = 0
        self.timer_id = None

        self.setup_ui()
        self.update_display()

    def setup_ui(self):
        main = tk.Frame(self.root, bg=THEME["bg"])
        main.pack(fill=tk.BOTH, expand=True, padx=24, pady=20)

        header = tk.Frame(main, bg=THEME["bg"])
        header.pack(fill=tk.X, pady=(0, 10))
        tk.Label(header, text="🍅 Pomodoro", font=("Segoe UI", 16, "bold"),
                 fg=THEME["fg"], bg=THEME["bg"]).pack(side=tk.LEFT)

        self.stats_label = tk.Label(header, text="", font=THEME["font_small"],
                                    fg=THEME["accent3"], bg=THEME["bg"])
        self.stats_label.pack(side=tk.RIGHT)
        self.update_stats_label()

        mode_frame = tk.Frame(main, bg=THEME["card"], highlightthickness=0)
        mode_frame.pack(fill=tk.X, pady=(0, 16))

        self.mode_btns = {}
        for mode_id, mode_text in [("pomodoro", "Pomodoro"), ("short_break", "Short Break"), ("long_break", "Long Break")]:
            btn = tk.Label(mode_frame, text=mode_text, font=THEME["font_small"],
                           bg=THEME["card"], fg=THEME["fg"], padx=14, pady=6, cursor="hand2")
            btn.pack(side=tk.LEFT, expand=True, fill=tk.X)
            btn.bind("<Button-1>", lambda e, m=mode_id: self.switch_mode(m))
            btn.bind("<Enter>", lambda e, b=btn: b.configure(bg=THEME["card_hover"]))
            btn.bind("<Leave>", lambda e, b=btn: b.configure(bg=THEME["card"]))
            self.mode_btns[mode_id] = btn

        card = tk.Frame(main, bg=THEME["card"], highlightthickness=0)
        card.pack(fill=tk.BOTH, expand=True, pady=(0, 16))

        self.canvas = tk.Canvas(card, width=220, height=220, bg=THEME["card"],
                                highlightthickness=0)
        self.canvas.pack(pady=(30, 10))

        self.timer_text = self.canvas.create_text(110, 110, text="25:00",
                                                  font=THEME["font_large"],
                                                  fill=THEME["fg"], anchor=tk.CENTER)

        self.status_label = tk.Label(card, text="Ready to focus", font=THEME["font_medium"],
                                     fg=THEME["accent3"], bg=THEME["card"])
        self.status_label.pack(pady=(0, 20))

        btn_frame = tk.Frame(card, bg=THEME["card"])
        btn_frame.pack(pady=(0, 24))

        self.start_btn = self.create_btn(btn_frame, "▶  Start", THEME["accent2"],
                                         self.start_timer, 120)
        self.start_btn.pack(side=tk.LEFT, padx=6)

        self.pause_btn = self.create_btn(btn_frame, "⏸  Pause", THEME["accent3"],
                                         self.pause_timer, 120)
        self.pause_btn.pack(side=tk.LEFT, padx=6)
        self.pause_btn.configure(state=tk.DISABLED)

        reset_btn = self.create_btn(btn_frame, "↺  Reset", THEME["accent"],
                                    self.reset_timer, 120)
        reset_btn.pack(side=tk.LEFT, padx=6)

        section_title = tk.Frame(main, bg=THEME["bg"])
        section_title.pack(fill=tk.X, pady=(0, 8))
        tk.Label(section_title, text="📋 Tasks", font=("Segoe UI", 12, "bold"),
                 fg=THEME["fg"], bg=THEME["bg"]).pack(side=tk.LEFT)

        add_btn = tk.Label(section_title, text="+ Add", font=THEME["font_small"],
                           fg=THEME["accent2"], bg=THEME["bg"], cursor="hand2")
        add_btn.pack(side=tk.RIGHT)
        add_btn.bind("<Button-1>", lambda e: self.add_task())

        self.task_frame = tk.Frame(main, bg=THEME["bg"])
        self.task_frame.pack(fill=tk.BOTH, expand=True)

        self.task_entry_frame = tk.Frame(main, bg=THEME["bg"])
        self.task_entry = tk.Entry(self.task_entry_frame, font=THEME["font"],
                                   bg=THEME["card"], fg=THEME["fg"],
                                   insertbackground=THEME["fg"],
                                   relief=tk.FLAT, bd=8)
        self.task_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=4)
        self.task_entry.bind("<Return>", lambda e: self.confirm_add_task())

        confirm_btn = tk.Label(self.task_entry_frame, text="✓", font=THEME["font_medium"],
                               fg=THEME["accent2"], bg=THEME["bg"], cursor="hand2")
        confirm_btn.pack(side=tk.RIGHT, padx=(6, 0))
        confirm_btn.bind("<Button-1>", lambda e: self.confirm_add_task())

        self.refresh_tasks()

    def create_btn(self, parent, text, color, cmd, width):
        btn = tk.Button(parent, text=text, font=THEME["font_small"],
                        bg=THEME["card"], fg=color, activebackground=THEME["card_hover"],
                        activeforeground=color, relief=tk.FLAT, bd=0,
                        cursor="hand2", padx=0, pady=6, width=width // 10,
                        command=cmd)
        btn.bind("<Enter>", lambda e: btn.configure(bg=THEME["card_hover"]))
        btn.bind("<Leave>", lambda e: btn.configure(bg=THEME["card"]))
        return btn

    def update_stats_label(self):
        self.stats_label.configure(
            text=f"Today: {self.data['today_pomodoros']} 🍅  |  Total: {self.data['total_pomodoros']} 🍅")

    def switch_mode(self, mode):
        if self.running:
            return
        self.mode = mode
        self.state = "idle"
        if mode == "pomodoro":
            self.remaining = POMODORO_MIN * 60
            self.status_label.configure(text="Ready to focus", fg=THEME["accent3"])
        elif mode == "short_break":
            self.remaining = SHORT_BREAK_MIN * 60
            self.status_label.configure(text="Take a short break", fg=THEME["accent2"])
        else:
            self.remaining = LONG_BREAK_MIN * 60
            self.status_label.configure(text="Take a long break", fg=THEME["accent2"])
        self.start_btn.configure(state=tk.NORMAL, text="▶  Start")
        self.pause_btn.configure(state=tk.DISABLED, text="⏸  Pause")
        self.update_mode_indicator()
        self.update_display()

    def update_mode_indicator(self):
        for mid, btn in self.mode_btns.items():
            if mid == self.mode:
                btn.configure(fg=THEME["bg"], bg=THEME["accent"])
            else:
                btn.configure(fg=THEME["fg"], bg=THEME["card"])

    def update_display(self):
        mins, secs = divmod(int(self.remaining), 60)
        self.canvas.itemconfig(self.timer_text, text=f"{mins:02d}:{secs:02d}")
        total = POMODORO_MIN * 60 if self.mode == "pomodoro" else \
                SHORT_BREAK_MIN * 60 if self.mode == "short_break" else LONG_BREAK_MIN * 60
        progress = 1 - (self.remaining / total) if total > 0 else 0
        self.canvas.delete("progress")
        x0, y0, x1, y1 = 10, 10, 210, 210
        self.canvas.create_arc(x0, y0, x1, y1, start=90, extent=360,
                               outline=THEME["card_hover"], width=6, style=tk.ARC, tags="progress")
        self.canvas.create_arc(x0, y0, x1, y1, start=90, extent=360 * progress,
                               outline=THEME["accent"], width=6, style=tk.ARC, tags="progress")

    def start_timer(self):
        if self.paused:
            self.paused = False
            self.running = True
            self.start_btn.configure(state=tk.DISABLED)
            self.pause_btn.configure(state=tk.NORMAL, text="⏸  Pause")
            self.status_label.configure(text="Running..." if self.mode == "pomodoro" else "Break time")
            self.tick()
            return

        if self.state == "idle":
            self.state = "running"
            self.running = True
            self.start_btn.configure(state=tk.DISABLED)
            self.pause_btn.configure(state=tk.NORMAL, text="⏸  Pause")
            if self.mode == "pomodoro":
                self.status_label.configure(text="Focusing...", fg=THEME["accent"])
            else:
                self.status_label.configure(text="Break time", fg=THEME["accent2"])
            self.tick()

    def tick(self):
        if not self.running or self.paused:
            return
        self.remaining -= 1
        self.update_display()
        if self.remaining <= 0:
            self.timer_complete()
            return
        self.timer_id = self.root.after(1000, self.tick)

    def pause_timer(self):
        if self.running and not self.paused:
            self.paused = True
            self.pause_btn.configure(text="▶  Resume")
            if self.timer_id:
                self.root.after_cancel(self.timer_id)
            self.status_label.configure(text="Paused", fg=THEME["accent"])
        elif self.paused:
            self.paused = False
            self.pause_btn.configure(text="⏸  Pause")
            if self.mode == "pomodoro":
                self.status_label.configure(text="Focusing...", fg=THEME["accent"])
            else:
                self.status_label.configure(text="Break time", fg=THEME["accent2"])
            self.tick()

    def reset_timer(self):
        if self.timer_id:
            self.root.after_cancel(self.timer_id)
        self.running = False
        self.paused = False
        self.state = "idle"
        self.switch_mode(self.mode)

    def timer_complete(self):
        self.running = False
        self.state = "idle"
        self.start_btn.configure(state=tk.NORMAL, text="▶  Start")
        self.pause_btn.configure(state=tk.DISABLED, text="⏸  Pause")

        try:
            winsound.PlaySound("SystemExclamation", winsound.SND_ALIAS)
        except Exception:
            pass

        if self.mode == "pomodoro":
            self.data["today_pomodoros"] += 1
            self.data["total_pomodoros"] += 1
            save_data(self.data)
            self.update_stats_label()
            self.cycles_done += 1

            self.show_notification("Pomodoro Complete! 🎉", "Great work! Time for a break.")

            next_mode = "long_break" if self.cycles_done % MAX_CYCLES_BEFORE_LONG_BREAK == 0 else "short_break"
            result = messagebox.askyesno(
                "Pomodoro Complete! 🎉",
                f"Great work! Start {SHORT_BREAK_MIN}-min break?" if next_mode == "short_break"
                else f"Amazing! You completed {MAX_CYCLES_BEFORE_LONG_BREAK} pomodoros! Start {LONG_BREAK_MIN}-min long break?"
            )
            if result:
                self.switch_mode(next_mode)
                self.start_timer()
        else:
            self.show_notification("Break Over! ⏰", "Time to get back to work!")
            result = messagebox.askyesno("Break Over", "Ready for the next Pomodoro?")
            if result:
                self.switch_mode("pomodoro")
                self.start_timer()
            else:
                self.switch_mode("pomodoro")

    def show_notification(self, title, message):
        try:
            notification.notify(title=title, message=message, app_name="Pomodoro Timer", timeout=5)
        except Exception:
            pass

    def add_task(self):
        self.task_entry.delete(0, tk.END)
        self.task_entry_frame.pack(fill=tk.X, pady=(0, 8))
        self.task_entry.focus()

    def confirm_add_task(self):
        text = self.task_entry.get().strip()
        if text:
            self.data["tasks"].append({"text": text, "done": False})
            save_data(self.data)
            self.refresh_tasks()
        self.task_entry_frame.pack_forget()

    def toggle_task(self, idx):
        self.data["tasks"][idx]["done"] = not self.data["tasks"][idx]["done"]
        save_data(self.data)
        self.refresh_tasks()

    def delete_task(self, idx):
        del self.data["tasks"][idx]
        save_data(self.data)
        self.refresh_tasks()

    def refresh_tasks(self):
        for w in self.task_frame.winfo_children():
            w.destroy()

        if not self.data["tasks"]:
            empty = tk.Label(self.task_frame, text="No tasks yet. Click '+ Add' to create one.",
                             font=THEME["font_small"], fg=THEME["card_hover"], bg=THEME["bg"])
            empty.pack(pady=20)
            return

        for i, task in enumerate(self.data["tasks"]):
            row = tk.Frame(self.task_frame, bg=THEME["bg"])
            row.pack(fill=tk.X, pady=2)

            chk_text = "✓" if task["done"] else "○"
            chk = tk.Label(row, text=chk_text, font=("Segoe UI", 14),
                           fg=THEME["accent2"] if task["done"] else THEME["card_hover"],
                           bg=THEME["bg"], cursor="hand2", width=2)
            chk.pack(side=tk.LEFT)
            chk.bind("<Button-1>", lambda e, idx=i: self.toggle_task(idx))

            txt_fg = THEME["card_hover"] if task["done"] else THEME["fg"]
            txt = tk.Label(row, text=task["text"], font=THEME["font"],
                           fg=txt_fg, bg=THEME["bg"], anchor=tk.W, cursor="hand2")
            txt.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 0))
            txt.bind("<Button-1>", lambda e, idx=i: self.toggle_task(idx))
            if task["done"]:
                txt.configure(font=(THEME["font"][0], THEME["font"][1], "overstrike"))

            del_btn = tk.Label(row, text="✕", font=THEME["font_small"],
                               fg=THEME["accent"], bg=THEME["bg"], cursor="hand2")
            del_btn.pack(side=tk.RIGHT)
            del_btn.bind("<Button-1>", lambda e, idx=i: self.delete_task(idx))


if __name__ == "__main__":
    root = tk.Tk()
    app = PomodoroTimer(root)
    root.mainloop()
