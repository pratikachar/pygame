#!/usr/bin/env python3
"""
NUMBER RUSH 2.0  --  a polished, single-file number guessing game.

Run:      python game.py
Demo:     python game.py --demo
Tests:    python game.py --selftest
Build EXE:python build_exe.py   (Windows, single-file NumberRush.exe)
Options:  --ascii  --no-color

Retention loop
  * 3 lives, escalating levels, combo multiplier, "perfect read" bonus guesses
  * daily seeded challenge, login streak, badges, local hall of fame
  * instant HIGHER/LOWER + heat feedback and a narrowing range

Monetisation (optional, never pay-to-win)
  * soft coins from score, gems at milestones/daily wins
  * hints, revive tokens, 2x booster, themes, supporter pass, gem packs
  * checkout() is a DEMO stub. Connect a server-verified provider before
    charging real money. Everything is playable without paying.

Everything is offline and dependency-free.
"""

from __future__ import annotations

import json
import math
import os
import random
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

# --------------------------------------------------------------------------
# Config
# --------------------------------------------------------------------------

APP_NAME = "NUMBER RUSH"
VERSION = "2.0"


def _save_path() -> Path:
    """Save beside the Python file, or beside the .exe in a PyInstaller build."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "number_rush_save.json"
    return Path(__file__).resolve().with_name("number_rush_save.json")


SAVE_PATH = _save_path()

CURRENCY = "\u20b9"          # INR. Change to "$" if you prefer.
DEMO_PAYMENTS = True         # False once a real payment provider is wired in.

HINT_COINS = 50              # cost of one hint when you have no hint tokens
HINT_PACK_COINS = 120        # 3 hints
REVIVE_GEMS = 2
REVIVE_COINS = 450
EXTRA_DAILY_GEMS = 2
BOOSTER_COINS = 150

START_COINS = 150
START_GEMS = 5
START_HINTS = 2
START_REVIVES = 1
START_LIVES = 3
MAX_REVIVES_PER_RUN = 2

COLOR = True
UNICODE = True
DEMO = False

COIN = "\u25c9"
GEM = "\u25c6"
STREAK = "\u2726"
HEART = "\u2665"
ARROW_UP = "\u25b2"
ARROW_DOWN = "\u25bc"
CHECK = "\u2713"
CROSS = "\u2717"
STAR = "\u2605"

# --------------------------------------------------------------------------
# Theme + colour
# --------------------------------------------------------------------------

THEMES = {
    "Neon":   {"primary": "96", "accent": "95", "good": "92",
               "warn": "93", "bad": "91", "dim": "90", "gold": "93"},
    "Sunset": {"primary": "93", "accent": "91", "good": "92",
               "warn": "95", "bad": "91", "dim": "90", "gold": "93"},
    "Matrix": {"primary": "92", "accent": "96", "good": "92",
               "warn": "93", "bad": "91", "dim": "90", "gold": "93"},
    "Vapor":  {"primary": "95", "accent": "96", "good": "96",
               "warn": "93", "bad": "91", "dim": "90", "gold": "93"},
    "Gold":   {"primary": "93", "accent": "97", "good": "92",
               "warn": "93", "bad": "91", "dim": "90", "gold": "93"},
}

THEME_ORDER = ["Neon", "Sunset", "Matrix", "Vapor", "Gold"]
THEME_PRICES = {"Neon": 0, "Sunset": 3, "Matrix": 3, "Vapor": 4, "Gold": 0}
THEME_BLURB = {
    "Neon": "Cyan + magenta. The default.",
    "Sunset": "Amber + coral. Warm and calm.",
    "Matrix": "Terminal green. Classic hacker.",
    "Vapor": "Pink + aqua. Late-night arcade.",
    "Gold": "Supporter exclusive. All gold everything.",
}


class Palette:
    """Named ANSI styles for the active theme."""

    def __init__(self, name: str = "Neon"):
        self.codes = dict(THEMES.get(name, THEMES["Neon"]))

    def __call__(self, text: str, role: str = "primary", bold: bool = False) -> str:
        if not COLOR:
            return text
        code = self.codes.get(role, "0")
        prefix = "1;" if bold else ""
        return "\x1b[" + prefix + code + "m" + text + "\x1b[0m"


PAL = Palette("Neon")
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def vlen(text: str) -> int:
    return len(ANSI_RE.sub("", text))


def pad(text: str, width: int) -> str:
    gap = width - vlen(text)
    return text + " " * gap if gap > 0 else text


def term_width() -> int:
    try:
        cols = os.get_terminal_size().columns
    except OSError:
        cols = 68
    return max(50, min(74, cols - 2))


def rule(char: str = "\u2500") -> str:
    if not UNICODE:
        char = "-"
    return PAL(char * term_width(), "dim")


def enable_ansi() -> None:
    """Turn on ANSI escape handling in older Windows consoles."""
    if os.name != "nt":
        return
    try:
        import ctypes
        kernel = ctypes.windll.kernel32
        handle = kernel.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        if kernel.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel.SetConsoleMode(handle, mode.value | 0x0004)
    except Exception:
        pass


def enable_utf8() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def set_theme(name: str) -> None:
    global PAL
    PAL = Palette(name)


def clear() -> None:
    if COLOR and not DEMO and sys.stdout.isatty():
        print("\x1b[2J\x1b[H", end="")


def configure(argv) -> None:
    global COLOR, UNICODE
    enable_ansi()
    enable_utf8()
    if "--no-color" in argv or os.environ.get("NO_COLOR"):
        COLOR = False
    if "--ascii" in argv:
        UNICODE = False
    if not UNICODE:
        globals().update(COIN="o", GEM="*", STREAK="^", HEART="#",
                         ARROW_UP="^", ARROW_DOWN="v", CHECK="+",
                         CROSS="x", STAR="*")


# --------------------------------------------------------------------------
# Small UI helpers
# --------------------------------------------------------------------------

def bar(value: int, total: int, width: int = 16, role: str = "good") -> str:
    total = max(1, total)
    value = max(0, min(value, total))
    filled = int(round(width * value / total))
    fill = "\u2588" if UNICODE else "#"
    empty = "\u2591" if UNICODE else "."
    return PAL(fill * filled, role) + PAL(empty * (width - filled), "dim")


def heat_info(ratio: float):
    """Distance ratio -> (label, 1-10 closeness, colour role)."""
    if ratio <= 0.01:
        return "SCORCHING", 10, "bad"
    if ratio <= 0.03:
        return "BLAZING", 9, "bad"
    if ratio <= 0.06:
        return "HOT", 8, "warn"
    if ratio <= 0.11:
        return "WARM", 6, "warn"
    if ratio <= 0.20:
        return "COOL", 4, "primary"
    if ratio <= 0.40:
        return "CHILLY", 2, "dim"
    return "FREEZING", 1, "dim"


def heat_bar(closeness: int, role: str) -> str:
    fill = "\u2588" if UNICODE else "#"
    empty = "\u2591" if UNICODE else "."
    return PAL(fill * closeness, role) + PAL(empty * (10 - closeness), "dim")


def fmt_duration(seconds: int) -> str:
    seconds = max(0, int(seconds))
    hours, minutes = seconds // 3600, (seconds % 3600) // 60
    if hours:
        return f"{hours}h {minutes}m"
    return f"{minutes}m"


def seconds_until_midnight() -> int:
    now = datetime.now()
    tomorrow = datetime.combine(now.date() + timedelta(days=1), datetime.min.time())
    return int((tomorrow - now).total_seconds())


def ask(prompt: str) -> str:
    try:
        return input(prompt).strip()
    except KeyboardInterrupt:
        print()
        return "q"
    except EOFError:
        return "q"


# --------------------------------------------------------------------------
# Save data
# --------------------------------------------------------------------------

def default_save() -> dict:
    return {
        "version": 2,
        "coins": START_COINS,
        "gems": START_GEMS,
        "hints": START_HINTS,
        "revives": START_REVIVES,
        "booster": 0,
        "best_score": 0,
        "best_level": 0,
        "runs": 0,
        "rounds_played": 0,
        "rounds_won": 0,
        "perfect_reads": 0,
        "total_guesses": 0,
        "max_combo": 1.0,
        "streak_days": 0,
        "last_login": None,
        "daily_date": None,
        "daily_used": 0,
        "daily_best": 0,
        "theme": "Neon",
        "owned_themes": ["Neon"],
        "achievements": [],
        "supporter": False,
        "top_scores": [],
    }


def load_save() -> dict:
    data = default_save()
    try:
        if SAVE_PATH.exists():
            raw = json.loads(SAVE_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                for key in data:
                    if key in raw:
                        data[key] = raw[key]
    except Exception:
        pass
    if not isinstance(data.get("owned_themes"), list):
        data["owned_themes"] = ["Neon"]
    if not isinstance(data.get("achievements"), list):
        data["achievements"] = []
    if not isinstance(data.get("top_scores"), list):
        data["top_scores"] = []
    if data.get("theme") not in THEMES:
        data["theme"] = "Neon"
    return data


def save_game(data: dict) -> None:
    if DEMO:
        return
    try:
        SAVE_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except OSError:
        pass


# --------------------------------------------------------------------------
# Core rules
# --------------------------------------------------------------------------

class Round:
    """One secret number, a guess budget, and pure feedback logic."""

    def __init__(self, low: int, high: int, guesses: int, secret=None):
        self.low = low
        self.high = high
        self.size = high - low + 1
        self.total = max(1, guesses)
        self.left = self.total
        self.secret = secret if secret is not None else random.randint(low, high)
        self.optimal = max(1, math.ceil(math.log2(self.size)))
        self.lo_bound = low
        self.hi_bound = high
        self.combo = 1.0
        self.hint_used = False
        self.history = []

    def guess(self, n: int) -> dict:
        self.left -= 1
        self.history.append(n)
        if n == self.secret:
            return {"status": "win", "ratio": 0.0, "distance": 0}
        if n < self.secret:
            self.lo_bound = max(self.lo_bound, n + 1)
            status = "low"
        else:
            self.hi_bound = min(self.hi_bound, n - 1)
            status = "high"
        distance = abs(n - self.secret)
        return {"status": status, "ratio": distance / self.size, "distance": distance}


def level_config(level: int):
    """(low, high, base guesses) for an endless-run level."""
    size = min(50 * (2 ** (level - 1)), 1000)
    base = max(4, math.ceil(math.log2(size)))
    if level <= 2:
        base += 1                     # gentle tutorial levels
    pressure = max(0, level - 6)      # tighten the budget at higher levels
    guesses = max(5, base - pressure)
    return 1, size, guesses


def hint_for(rnd: Round) -> str:
    lo, hi = rnd.lo_bound, rnd.hi_bound
    secret = rnd.secret
    options = []
    mid = (lo + hi) // 2
    if lo < hi:
        half = "lower" if secret <= mid else "upper"
        options.append(f"It sits in the {half} half: {lo}-{mid} or {mid + 1}-{hi}.")
    options.append(f"The number is {'even' if secret % 2 == 0 else 'odd'}.")
    digit_sum = sum(int(d) for d in str(secret))
    options.append(f"Its digits add up to {digit_sum}.")
    if secret % 5 != 0:
        options.append("It is not a multiple of 5.")
    if secret > lo:
        options.append(f"It is greater than {lo}.")
    return random.choice(options)


# --------------------------------------------------------------------------
# Achievements
# --------------------------------------------------------------------------

ACHIEVEMENTS = [
    ("first_win", "First Steps", "Win your first round"),
    ("combo3", "On Fire", "Reach a x1.75 combo"),
    ("level5", "Climber", "Reach level 5"),
    ("level10", "Summit", "Reach level 10"),
    ("score5k", "High Roller", "Score 5,000 in one run"),
    ("perfect3", "Sharpshooter", "Land 3 perfect reads"),
    ("daily3", "Ritual", "Keep a 3-day login streak"),
    ("rich", "Coin Stack", "Hold 1,000 coins at once"),
    ("collector", "Collector", "Own 3 themes"),
    ("supporter", "Patron", "Buy the Supporter Pass"),
]
ACHIEVEMENT_MAP = {key: (title, desc) for key, title, desc in ACHIEVEMENTS}

# --------------------------------------------------------------------------
# Game
# --------------------------------------------------------------------------

class Game:
    def __init__(self, demo: bool = False):
        self.demo = demo
        self.save = default_save() if demo else load_save()
        set_theme(self.save["theme"])
        self.login_msg = None if demo else self.touch_login()
        self.ensure_daily()
        self.auto = None
        self.exit_requested = False

    # ---------- daily bookkeeping ----------

    def touch_login(self):
        s = self.save
        today = date.today().isoformat()
        if s.get("last_login") == today:
            return None
        streak = 1
        last = s.get("last_login")
        if last:
            try:
                if date.fromisoformat(last) == date.today() - timedelta(days=1):
                    streak = int(s.get("streak_days", 0)) + 1
            except ValueError:
                pass
        s["streak_days"] = streak
        s["last_login"] = today
        reward = 50 + min(streak, 7) * 25
        gems = 0
        if s.get("supporter"):
            reward += 100
            gems += 1
        s["coins"] += reward
        s["gems"] += gems
        msg = f"Day {streak} login · +{reward} coins"
        if gems:
            msg += f" · +{gems} gem"
        return msg

    def ensure_daily(self):
        s = self.save
        today = date.today().isoformat()
        if s.get("daily_date") != today:
            s["daily_date"] = today
            s["daily_used"] = 0
            s["daily_best"] = 0

    # ---------- chrome ----------

    def hud(self, right: str = "") -> None:
        s = self.save
        print()
        line = "  " + PAL("NUMBER RUSH", "primary", True)
        if right:
            line += "   " + PAL(right, "accent", True)
        print(line)
        parts = [
            PAL(f"{COIN} {s['coins']:,}", "gold"),
            PAL(f"{GEM} {s['gems']}", "accent"),
            PAL(f"{STREAK} {s['streak_days']}d", "warn"),
        ]
        print("  " + "   ".join(parts))
        print("  " + rule())

    def banner(self) -> None:
        print()
        print("  " + PAL("N U M B E R   R U S H", "primary", True) +
              "   " + PAL("v" + VERSION, "dim"))
        print("  " + PAL("Guess smart. Build the streak. Chase your best.", "dim"))

    def menu_screen(self) -> None:
        s = self.save
        self.hud()
        if s.get("booster"):
            print("  " + PAL(f"{STREAK} 2x coin booster active for your next run", "gold"))
        print()
        rows = [
            ("1", "PLAY", "Endless run · 3 lives"),
            ("2", "DAILY CHALLENGE",
             "Ready · 1 free try" if s["daily_used"] == 0
             else "Done · resets in " + fmt_duration(seconds_until_midnight())),
            ("3", "SHOP", "Hints, revives, themes, gems"),
            ("4", "HOW TO PLAY", "30-second refresher"),
            ("5", "STATS & BADGES", f"{len(s['achievements'])}/{len(ACHIEVEMENTS)} unlocked"),
            ("6", "RESET PROGRESS", "Fresh start · backup kept"),
            ("Q", "QUIT", ""),
        ]
        for key, label, note in rows:
            left = "  " + PAL(f"[{key}]", "accent", True) + " " + PAL(label.ljust(17), "primary", True)
            print(left + PAL(note, "dim"))
        print()
        best = s["best_score"]
        print("  " + PAL(f"Best score {best:,}   ·   Best level {s['best_level']}", "dim"))
        print("  " + rule())

    def goodbye(self) -> None:
        save_game(self.save)
        print()
        print("  " + PAL(f"{STREAK} Progress saved. See you next run.", "dim"))
        print()

    def backup_save(self):
        if DEMO:
            return None
        try:
            if SAVE_PATH.exists():
                backup = SAVE_PATH.with_name("number_rush_save.backup.json")
                backup.write_text(SAVE_PATH.read_text(encoding="utf-8"), encoding="utf-8")
                return backup
        except OSError:
            return None
        return None

    def reset_progress(self) -> None:
        self.hud("RESET PROGRESS")
        print("  [1] Stats & badges only    keep coins, gems, shop items, themes")
        print("  [2] Full factory reset    wipe everything, including purchases")
        print("  [0] Cancel")
        print()
        choice = ask("  Reset \u203a ").strip().lower()
        if choice in ("0", "", "q", "cancel"):
            return
        if choice not in ("1", "2"):
            print(PAL("  Pick 0-2.", "warn"))
            return

        if choice == "1":
            print()
            print("  Clears best scores, runs, stats, badges, streak and daily progress.")
            print("  " + PAL("Keeps coins, gems, hints, revives, themes and supporter status.",
                             "dim"))
            confirm = ask("  Type RESET to confirm: ").strip().upper()
            if confirm != "RESET":
                print(PAL("  Cancelled. Nothing changed.", "dim"))
                return
            backup = self.backup_save()
            fresh = default_save()
            for key in ("best_score", "best_level", "runs", "rounds_played",
                        "rounds_won", "perfect_reads", "total_guesses", "max_combo",
                        "streak_days", "last_login", "daily_date", "daily_used",
                        "daily_best", "achievements", "top_scores"):
                self.save[key] = fresh[key]
            self.ensure_daily()
        else:
            print()
            print("  " + PAL("FULL RESET", "bad", True) + " wipes:")
            print("  coins, gems, hints, revives, booster, themes, supporter status,")
            print("  badges, best scores, streak and daily progress.")
            confirm = ask("  Type FACTORY to confirm: ").strip().upper()
            if confirm != "FACTORY":
                print(PAL("  Cancelled. Nothing changed.", "dim"))
                return
            backup = self.backup_save()
            self.save = default_save()
            set_theme("Neon")
            self.login_msg = None
            self.exit_requested = False

        save_game(self.save)
        print()
        print("  " + PAL(f"{CHECK} Fresh start ready.", "good", True))
        if backup is not None:
            print("  " + PAL(f"Backup kept at {backup.name}", "dim"))
        print()

    def run(self) -> None:
        self.banner()
        if self.login_msg:
            print()
            print("  " + PAL(f"{STREAK} {self.login_msg}", "gold", True))
            self.login_msg = None
        self.check_achievements()
        while True:
            save_game(self.save)
            self.menu_screen()
            choice = ask("  Select \u203a ").strip().lower()
            if choice in ("1", "play", "p"):
                if self.play_loop() == "exit":
                    self.goodbye()
                    return
            elif choice in ("2", "daily", "d"):
                self.daily()
                if self.exit_requested:
                    self.goodbye()
                    return
            elif choice in ("3", "shop", "s"):
                self.shop()
            elif choice in ("4", "help", "h", "how"):
                self.how_to()
            elif choice in ("5", "stats", "b", "badges"):
                self.stats()
            elif choice in ("6", "reset"):
                self.reset_progress()
            elif choice in ("q", "quit", "0", "exit"):
                self.goodbye()
                return
            else:
                print(PAL("  Pick 1-6 or Q.", "warn"))

    # ---------- endless run ----------

    def play_loop(self) -> str:
        while True:
            status = self.play_run()
            if self.demo:
                return "menu"
            if status in ("menu", "exit"):
                return status
            choice = ask("  [1] Play again   [2] Main menu   [3] Shop   "
                         "[4] Quit game  \u203a ").lower()
            if choice == "1":
                continue
            if choice == "3":
                self.shop()
                return "menu"
            if choice in ("4", "q", "quit"):
                return "exit"
            return "menu"

    def play_run(self) -> None:
        s = self.save
        s["runs"] += 1
        level = 1
        score = 0
        lives = START_LIVES
        combo = 1.0
        best_combo = 1.0
        wins = 0
        perfects = 0
        carry = 0
        revives_used = 0
        milestone_gems = 0
        prev_best = s["best_score"]
        end_reason = "normal"

        clear()
        if s["runs"] <= 2:
            print()
            print(PAL("  Tip: guess the middle. Every miss still cuts the range in half.", "dim"))
        print(PAL("  3 lives. Score multiplies with clean streaks. Good luck.", "dim"))

        while True:
            _, high, base = level_config(level)
            rnd = Round(1, high, base + carry)
            rnd.combo = combo
            outcome = self.play_round(rnd, level, score, lives, mode="run")
            s["total_guesses"] += outcome["used"]
            combo = outcome["combo"]
            best_combo = max(best_combo, combo)

            if outcome["result"] in ("menu", "exit"):
                end_reason = outcome["result"]
                break
            if outcome["result"] == "quit":       # legacy safety
                end_reason = "menu"
                break
            if outcome["result"] == "win":
                wins += 1
                score += outcome["gain"]
                if outcome["perfect"]:
                    perfects += 1
                    carry = min(2, carry + 1)
                else:
                    carry = 0
                if level % 5 == 0:
                    s["gems"] += 1
                    milestone_gems += 1
                    print(PAL(f"  {STAR} Milestone · level {level} · +1 gem", "gold", True))
                level += 1
                continue

            # lost a life
            lives -= 1
            carry = 0
            combo = 1.0
            if lives <= 0:
                if revives_used < MAX_REVIVES_PER_RUN and self.revive_prompt(score, revives_used):
                    revives_used += 1
                    lives = 1
                    combo = 1.0
                    continue
                break
            print(f"  {PAL(HEART * lives, 'bad')} {lives} lives left · new number, same level.")

        self.finish_run(score, level, wins, perfects, best_combo,
                        prev_best, milestone_gems,
                        compact=end_reason in ("menu", "exit") and not self.demo)
        return end_reason

    def revive_prompt(self, score: int, used: int) -> bool:
        s = self.save
        print()
        print("  " + PAL(f"{CROSS} OUT OF LIVES", "bad", True) +
              f"   score kept: {PAL(f'{score:,}', 'gold', True)}")
        print("  " + PAL(f"Revive to keep this run going (max {MAX_REVIVES_PER_RUN} per run).", "dim"))
        print(f"   {PAL('[1]', 'accent')} Use revive token    ({s['revives']} left)")
        print(f"   {PAL('[2]', 'accent')} Revive now          {GEM} {REVIVE_GEMS}  (have {s['gems']})")
        print(f"   {PAL('[3]', 'accent')} Revive now          {COIN} {REVIVE_COINS:,}  (have {s['coins']:,})")
        print(f"   {PAL('[0]', 'accent')} End run")
        while True:
            choice = ask("  Revive? \u203a ").lower()
            if choice in ("0", "n", "no"):
                return False
            if choice == "1":
                if s["revives"] > 0:
                    s["revives"] -= 1
                    print(PAL("  Revive token used.", "good"))
                    return True
                print(PAL("  No revive tokens. Buy one in the Shop.", "warn"))
            elif choice == "2":
                if s["gems"] >= REVIVE_GEMS:
                    s["gems"] -= REVIVE_GEMS
                    print(PAL(f"  {REVIVE_GEMS} gems spent. Back in.", "good"))
                    return True
                print(PAL("  Not enough gems. Try a gem pack or coins.", "warn"))
            elif choice == "3":
                if s["coins"] >= REVIVE_COINS:
                    s["coins"] -= REVIVE_COINS
                    print(PAL(f"  {REVIVE_COINS:,} coins spent. Back in.", "good"))
                    return True
                print(PAL("  Not enough coins.", "warn"))
            else:
                print(PAL("  Choose 0-3.", "warn"))

    def play_round(self, rnd: Round, level: int, score: int, lives, mode: str = "run") -> dict:
        if not self.demo:
            clear()
        self.round_screen(rnd, level, score, lives, mode)
        self.save["rounds_played"] += 1

        while rnd.left > 0:
            if rnd.left == 1 and rnd.total > 1:
                print("  " + PAL("Last guess!", "warn", True))
            if self.auto is not None:
                guess = self.auto(rnd)
                if guess is None:
                    return {"result": "quit", "used": rnd.total - rnd.left,
                            "combo": rnd.combo, "gain": 0, "perfect": False,
                            "hint": rnd.hint_used}
                print(f"  \u25b8 Your guess \u203a {guess}")
                raw = str(guess)
            else:
                raw = ask("  \u25b8 Your guess \u203a ").strip().lower()

            if raw in ("m", "menu"):
                return {"result": "menu", "used": rnd.total - rnd.left,
                        "combo": rnd.combo, "gain": 0, "perfect": False,
                        "hint": rnd.hint_used}
            if raw in ("q", "quit", "exit"):
                print("  " + PAL("Quit the game? Your current run will be banked "
                                 "and saved.", "warn"))
                confirm = "y" if self.demo else ask("  Quit game? [y/N] \u203a ").lower()
                if confirm in ("y", "yes"):
                    return {"result": "exit", "used": rnd.total - rnd.left,
                            "combo": rnd.combo, "gain": 0, "perfect": False,
                            "hint": rnd.hint_used}
                continue
            if raw == "?":
                self.print_commands()
                continue
            if raw in ("h", "hint"):
                if self.acquire_hint(rnd):
                    rnd.hint_used = True
                    rnd.combo = 1.0
                    print("  " + PAL("HINT \u00b7 " + hint_for(rnd), "accent", True))
                    print("  " + PAL(f"Range {rnd.lo_bound}-{rnd.hi_bound}   "
                                    f"Guesses left {rnd.left}   combo reset", "dim"))
                continue
            if not raw.isdigit():
                print(PAL("  Type a number, H for a hint, M for menu, Q to quit.", "warn"))
                continue
            n = int(raw)
            if not (rnd.low <= n <= rnd.high):
                print(PAL(f"  Stay between {rnd.low} and {rnd.high}.", "warn"))
                continue

            res = rnd.guess(n)
            if res["status"] == "win":
                used = rnd.total - rnd.left
                perfect = mode == "run" and used <= rnd.optimal
                gain = int((100 + level * 30 + rnd.left * 40) * rnd.combo)
                if perfect:
                    gain += int(150 * rnd.combo)
                next_combo = min(3.0, rnd.combo + 0.25) if mode == "run" else 1.0
                self.show_win(rnd, gain, perfect, next_combo, mode)
                return {"result": "win", "used": used, "combo": next_combo,
                        "gain": gain, "perfect": perfect, "hint": rnd.hint_used}

            self.render_guess(rnd, n, res)
            if rnd.left == 0:
                self.show_loss(rnd)
                return {"result": "lose", "used": rnd.total, "combo": 1.0,
                        "gain": 0, "perfect": False, "hint": rnd.hint_used}

        return {"result": "lose", "used": rnd.total, "combo": 1.0,
                "gain": 0, "perfect": False, "hint": rnd.hint_used}

    def round_screen(self, rnd: Round, level: int, score: int, lives, mode: str) -> None:
        s = self.save
        tag = "DAILY CHALLENGE" if mode == "daily" else f"LEVEL {level}"
        print()
        print("  " + PAL("NUMBER RUSH", "primary", True) + "   " + PAL(tag, "accent", True))
        parts = [PAL(f"{COIN} {s['coins']:,}", "gold"),
                 PAL(f"{GEM} {s['gems']}", "accent"),
                 PAL(f"{STREAK} {s['streak_days']}d", "warn")]
        if lives is not None:
            parts.append(PAL(HEART * lives, "bad"))
        if score:
            parts.append(PAL(f"SCORE {score:,}", "primary"))
        print("  " + "   ".join(parts))
        print("  " + rule())
        print()
        print(f"  Find the secret number  \u00b7  {PAL(f'{rnd.low}-{rnd.high}', 'accent', True)}")
        if mode == "daily":
            print("  One seeded number for everyone today \u00b7 reward on win")
            print(f"  Guesses {bar(rnd.left, rnd.total, 16)}  {rnd.left}/{rnd.total}")
        else:
            print(f"  Guesses {bar(rnd.left, rnd.total, 16)}  {rnd.left}/{rnd.total}"
                  f"   combo x{rnd.combo:.2f}")
            if rnd.total > level_config(level)[2]:
                print("  " + PAL(f"{STAR} Bonus guess banked from a perfect read", "gold"))
        self.print_commands()
        print()

    def print_commands(self) -> None:
        print("  " + PAL("H hint   \u00b7   M main menu   \u00b7   Q save & quit   "
                         "\u00b7   ? help", "dim"))

    def render_guess(self, rnd: Round, n: int, res: dict) -> None:
        label, closeness, role = heat_info(res["ratio"])
        direction = ("HIGHER " + ARROW_UP) if res["status"] == "low" else ("LOWER " + ARROW_DOWN)
        print()
        print("    " + PAL(f"Guess {n}", "accent", True) +
              ("  ->  " if not UNICODE else "  \u2192  ") + PAL(direction, "warn", True))
        print("    " + PAL(label, role, True) + " " * max(1, 12 - len(label)) +
              heat_bar(closeness, role))
        print("    " + PAL(f"Range {rnd.lo_bound}-{rnd.hi_bound}", "dim") + "   " +
              PAL(f"Guesses left {rnd.left}", "good" if rnd.left > 1 else "bad"))

    def show_win(self, rnd: Round, gain: int, perfect: bool, next_combo: float,
                 mode: str) -> None:
        print()
        print("    " + PAL(f"{CHECK} CORRECT!", "good", True) +
              "  It was " + PAL(str(rnd.secret), "accent", True) + ".")
        if perfect:
            print("    " + PAL(f"{STAR} PERFECT READ", "gold", True) +
                  PAL("  · +1 bonus guess next round", "dim"))
        if mode == "run":
            print("    " + PAL(f"+{gain:,} pts", "good", True) +
                  PAL(f"   combo x{next_combo:.2f}", "dim"))
        else:
            spare = "guess" if rnd.left == 1 else "guesses"
            print("    " + PAL(f"{rnd.left} {spare} to spare", "dim"))
        print()

    def show_loss(self, rnd: Round) -> None:
        distance = abs(rnd.history[-1] - rnd.secret) if rnd.history else 0
        print()
        print("    " + PAL(f"{CROSS} OUT OF GUESSES", "bad", True) +
              "  It was " + PAL(str(rnd.secret), "accent", True) + ".")
        if distance <= 2:
            print("    " + PAL("So close. You were right next to it.", "warn"))
        else:
            print("    " + PAL(f"Your last guess was {distance} away.", "dim"))
        print()

    def acquire_hint(self, rnd: Round) -> bool:
        s = self.save
        if s["hints"] > 0:
            s["hints"] -= 1
            print("  " + PAL(f"-1 hint token  ({s['hints']} left)", "dim"))
            return True
        if s["coins"] >= HINT_COINS:
            s["coins"] -= HINT_COINS
            print("  " + PAL(f"-{HINT_COINS} coins for the hint", "dim"))
            return True
        print(PAL(f"  No hint tokens and under {HINT_COINS} coins. "
                  f"Buy 3 hints for {HINT_PACK_COINS} in the Shop.", "warn"))
        return False

    # ---------- results ----------

    def finish_run(self, score: int, level: int, wins: int, perfects: int,
                   best_combo: float, prev_best: int, milestone_gems: int,
                   compact: bool = False) -> None:
        s = self.save
        coins = score // 10
        boosted = s.get("booster", 0) > 0 and score > 0
        if boosted:
            coins *= 2
            s["booster"] = 0
        s["coins"] += coins
        new_best = score > prev_best
        if new_best:
            s["best_score"] = score
        if wins:
            s["best_level"] = max(s["best_level"], level)
        s["rounds_won"] += wins
        s["perfect_reads"] += perfects
        s["max_combo"] = max(s["max_combo"], best_combo)
        self.add_top_score(score, level)

        if compact:
            points = PAL(f"{score:,}", "gold", True)
            earned = PAL(f"+{coins:,}", "gold", True)
            print("  " + rule())
            print("  " + PAL("RUN ENDED", "accent", True) +
                  f"   Level {level}  \u00b7  Score {points}  \u00b7  Coins {earned}")
            if new_best:
                print("  " + PAL(f"{STAR} New best score!", "gold", True))
            if milestone_gems:
                print("  " + PAL(f"Gems earned +{milestone_gems}", "accent"))
            print()
            self.check_achievements()
            save_game(s)
            return

        print("  " + rule())
        print("  " + PAL("RUN OVER", "accent", True))
        print()
        print(f"  Level reached   {PAL(str(level), 'primary', True)}")
        print(f"  Rounds won      {wins}")
        print(f"  Perfect reads   {perfects}")
        print(f"  Best combo      x{best_combo:.2f}")
        print("  " + rule())
        score_text = PAL(f"{score:,}", "gold", True)
        if new_best:
            score_text += "  " + PAL(f"{STAR} NEW BEST", "gold", True)
        print(f"  Score           {score_text}")
        coin_text = PAL(f"+{coins:,}", "gold", True)
        if boosted:
            coin_text += PAL("  (2x booster)", "dim")
        print(f"  Coins earned    {coin_text}")
        if milestone_gems:
            print(f"  Gems earned     {PAL('+' + str(milestone_gems), 'accent', True)}")
        print("  " + rule())
        print("  " + PAL(f"Best score {s['best_score']:,}   ·   Best level {s['best_level']}", "dim"))
        if not new_best and score and s["best_score"] - score <= max(100, s["best_score"] // 10):
            print("  " + PAL(f"Only {s['best_score'] - score:,} from your best. One more?", "warn"))
        print()
        self.check_achievements()
        save_game(s)

    def add_top_score(self, score: int, level: int) -> None:
        if score <= 0:
            return
        s = self.save
        entry = {"score": score, "level": level, "date": date.today().isoformat()}
        scores = [e for e in s["top_scores"] if isinstance(e, dict)]
        scores.append(entry)
        scores.sort(key=lambda e: -int(e.get("score", 0)))
        s["top_scores"] = scores[:5]

    # ---------- achievements ----------

    def check_achievements(self) -> None:
        s = self.save
        got = set(s.get("achievements", []))
        newly = []

        def add(key: str) -> None:
            if key not in got:
                got.add(key)
                s["achievements"].append(key)
                newly.append(key)

        if s["rounds_won"] >= 1:
            add("first_win")
        if s["max_combo"] >= 1.75:
            add("combo3")
        if s["best_level"] >= 5:
            add("level5")
        if s["best_level"] >= 10:
            add("level10")
        if s["best_score"] >= 5000:
            add("score5k")
        if s["perfect_reads"] >= 3:
            add("perfect3")
        if s["streak_days"] >= 3:
            add("daily3")
        if s["coins"] >= 1000:
            add("rich")
        if len(s.get("owned_themes", [])) >= 3:
            add("collector")
        if s.get("supporter"):
            add("supporter")

        for key in newly:
            title, desc = ACHIEVEMENT_MAP[key]
            print()
            print("  " + PAL(f"{STAR} BADGE UNLOCKED \u00b7 {title}", "gold", True) +
                  "  " + PAL(desc, "dim"))

    # ---------- daily challenge ----------

    def daily(self) -> None:
        self.ensure_daily()
        s = self.save

        if s["daily_used"] >= 1:
            self.hud("DAILY CHALLENGE")
            print("  You already played today's challenge.")
            best_today = PAL(f"{s['daily_best']:,}", "gold")
            print(f"  Today's best reward: {best_today} coins")
            print("  " + PAL("New number in " + fmt_duration(seconds_until_midnight()) +
                             ".", "dim"))
            print()
            if s["gems"] < EXTRA_DAILY_GEMS:
                print(PAL(f"  An extra attempt costs {EXTRA_DAILY_GEMS} gems. "
                          "You don't have enough.", "warn"))
                ask("  [Enter] Back \u203a ")
                return
            choice = ask(f"  Extra attempt costs {EXTRA_DAILY_GEMS} gems. "
                         f"Try again? [y/N] \u203a ").lower()
            if choice not in ("y", "yes"):
                return
            s["gems"] -= EXTRA_DAILY_GEMS

        while True:
            s["daily_used"] += 1
            seed = int(date.today().strftime("%Y%m%d"))
            secret = random.Random(seed * 1000 + s["daily_used"]).randint(1, 999)
            rnd = Round(1, 999, 10, secret=secret)
            outcome = self.play_round(rnd, 0, 0, None, mode="daily")
            s["total_guesses"] += outcome["used"]

            if outcome["result"] in ("quit", "menu", "exit"):
                if outcome.get("used", 0) == 0:
                    s["daily_used"] = max(0, s["daily_used"] - 1)
                save_game(s)
                if outcome["result"] == "exit":
                    self.exit_requested = True
                return

            if outcome["result"] == "win":
                reward = 300 + rnd.left * 50
                gems = 0
                if not rnd.hint_used:
                    reward += 100
                    gems = 1
                s["coins"] += reward
                s["gems"] += gems
                s["rounds_won"] += 1
                s["daily_best"] = max(s["daily_best"], reward)
                self.check_achievements()
                save_game(s)
                print("  " + rule())
                print("  " + PAL(f"{CHECK} DAILY CHALLENGE CLEARED", "good", True))
                print(f"  Guesses left    {rnd.left}")
                print(f"  Reward          {PAL(f'+{reward:,} coins', 'gold', True)}"
                      + (PAL(f"   +{gems} gem", "accent", True) if gems else ""))
                if rnd.hint_used:
                    print("  " + PAL("  (no-hint gem bonus missed)", "dim"))
                print("  " + rule())
                print("  " + PAL("A fresh number arrives at midnight.", "dim"))
                print()
                return

            print("  " + PAL(f"{CROSS} CHALLENGE FAILED", "bad", True))
            print(f"  The number was {PAL(str(secret), 'accent', True)}. "
                  + PAL(f"Today's best: {s['daily_best']:,} coins", "dim"))
            print()
            if s["gems"] < EXTRA_DAILY_GEMS:
                print(PAL("  Come back tomorrow for a free attempt.", "dim"))
                print()
                break
            choice = ask(f"  Try again for {EXTRA_DAILY_GEMS} gems? [y/N] \u203a ").lower()
            if choice not in ("y", "yes"):
                break
            s["gems"] -= EXTRA_DAILY_GEMS
            continue

        save_game(s)

    # ---------- shop ----------

    def shop(self) -> None:
        while True:
            self.shop_screen()
            choice = ask("  Buy \u203a ").strip().lower()
            s = self.save
            if choice in ("0", "q", "back"):
                return
            if choice == "1":
                if s["coins"] < HINT_PACK_COINS:
                    print(PAL("  Not enough coins.", "warn"))
                    continue
                s["coins"] -= HINT_PACK_COINS
                s["hints"] += 3
                save_game(s)
                print(PAL(f"  {CHECK} +3 hint tokens  (now {s['hints']})", "good"))
            elif choice == "2":
                if s["gems"] < 2:
                    print(PAL("  Not enough gems.", "warn"))
                    continue
                s["gems"] -= 2
                s["revives"] += 1
                save_game(s)
                print(PAL(f"  {CHECK} +1 revive token  (now {s['revives']})", "good"))
            elif choice == "3":
                if s.get("booster"):
                    print(PAL("  A booster is already active for your next run.", "warn"))
                    continue
                if s["coins"] < BOOSTER_COINS:
                    print(PAL("  Not enough coins.", "warn"))
                    continue
                s["coins"] -= BOOSTER_COINS
                s["booster"] = 1
                save_game(s)
                print(PAL("  " + CHECK + " 2x coins active for your next run.", "good"))
            elif choice == "4":
                self.theme_menu()
            elif choice == "5":
                self.gem_shop()
            elif choice == "6":
                self.buy_supporter()
            else:
                print(PAL("  Choose 0-6.", "warn"))

    def shop_screen(self) -> None:
        s = self.save
        self.hud("SHOP")
        booster = PAL("ON", "good", True) if s.get("booster") else PAL("off", "dim")
        print(f"  {COIN} {s['coins']:,}   {GEM} {s['gems']}   "
              f"hints {s['hints']}   revives {s['revives']}   booster {booster}")
        print()
        rows = [
            ("1", "Hint pack +3", f"{COIN} {HINT_PACK_COINS}"),
            ("2", "Revive token +1", f"{GEM} 2"),
            ("3", "2x coin booster (next run)", f"{COIN} {BOOSTER_COINS}"),
            ("4", "Themes", f"{GEM} 3-4"),
            ("5", "Gem packs", f"{CURRENCY}49+"),
            ("6", "Supporter Pass", f"{CURRENCY}199"),
            ("0", "Back", ""),
        ]
        for key, label, price in rows:
            print("  " + PAL(f"[{key}]", "accent", True) + " " +
                  PAL(label.ljust(30), "primary") + PAL(price, "gold"))
        print()
        print("  " + PAL("Everything is optional. The full game is playable for free.", "dim"))
        print()

    def theme_menu(self) -> None:
        while True:
            self.theme_screen()
            s = self.save
            choice = ask("  Pick a theme \u203a ").strip().lower()
            if choice in ("0", "q", "back"):
                return
            if not choice.isdigit() or not (1 <= int(choice) <= len(THEME_ORDER)):
                print(PAL("  Pick 1-5 or 0.", "warn"))
                continue
            name = THEME_ORDER[int(choice) - 1]
            price = THEME_PRICES[name]
            if name == "Gold" and not s.get("supporter"):
                print(PAL("  Gold is included with the Supporter Pass.", "warn"))
                continue
            if name in s["owned_themes"]:
                s["theme"] = name
                set_theme(name)
                save_game(s)
                print(PAL(f"  {CHECK} {name} equipped.", "good"))
            elif s["gems"] >= price:
                s["gems"] -= price
                s["owned_themes"].append(name)
                s["theme"] = name
                set_theme(name)
                self.check_achievements()
                save_game(s)
                print(PAL(f"  {CHECK} {name} unlocked and equipped.", "good"))
            else:
                print(PAL(f"  {name} costs {price} gems. You have {s['gems']}.", "warn"))
            print()

    def theme_screen(self) -> None:
        s = self.save
        self.hud("THEMES")
        for i, name in enumerate(THEME_ORDER, 1):
            swatch = Palette(name)("\u2588\u2588\u2588", "primary")
            if name == s["theme"]:
                status = PAL("equipped", "good", True)
            elif name in s["owned_themes"]:
                status = PAL("owned", "dim")
            elif name == "Gold":
                status = PAL("Supporter only", "warn")
            else:
                status = PAL(f"{THEME_PRICES[name]} gems", "gold")
            print(f"  [{i}] {swatch}  " + PAL(name.ljust(8), "primary", True) + status)
            print("      " + PAL(THEME_BLURB[name], "dim"))
        print("  [0] Back")
        print()

    def gem_shop(self) -> None:
        packs = [(10, 49), (30, 129), (75, 249), (200, 599)]
        while True:
            self.hud("GEM PACKS")
            print(f"  {GEM} {self.save['gems']} gems\n")
            for i, (gems, price) in enumerate(packs, 1):
                tag = PAL("  BEST VALUE", "gold", True) if gems == 75 else ""
                print(f"  [{i}] {gems:>3} gems   {CURRENCY}{price}{tag}")
            print("  [0] Back\n")
            choice = ask("  Pick a pack \u203a ").strip().lower()
            if choice in ("0", "q", "back"):
                return
            if not choice.isdigit() or not (1 <= int(choice) <= len(packs)):
                print(PAL("  Pick 1-4 or 0.", "warn"))
                continue
            gems, price = packs[int(choice) - 1]
            if self.checkout(f"{gems} gems", price):
                self.save["gems"] += gems
                save_game(self.save)
                print(PAL(f"  {CHECK} {gems} gems added. Balance: {self.save['gems']}", "good"))
                print()

    def buy_supporter(self) -> None:
        s = self.save
        self.hud("SUPPORTER PASS")
        if s.get("supporter"):
            print("  " + PAL(f"{STAR} You are a supporter. Thank you!", "gold", True))
            print("  Benefits: gold theme, +100 coins and +1 gem on daily login.")
            print()
            ask("  [Enter] Back \u203a ")
            return
        print("  One-time purchase, permanent benefits:")
        print(f"   {CHECK} Gold theme")
        print(f"   {CHECK} +100 coins and +1 gem every daily login")
        print(f"   {CHECK} A shiny Patron badge")
        print()
        if not self.checkout("Supporter Pass", 199):
            print()
            ask("  [Enter] Back \u203a ")
            return
        s["supporter"] = True
        s["gems"] += 10
        for name in ("Gold",):
            if name not in s["owned_themes"]:
                s["owned_themes"].append(name)
        s["theme"] = "Gold"
        set_theme("Gold")
        self.check_achievements()
        save_game(s)
        print()
        print(PAL(f"  {STAR} Welcome, Patron. +10 gems and the Gold theme are yours.", "gold", True))
        print()

    def checkout(self, item: str, price: int) -> bool:
        """DEMO payment gate. Replace with Stripe/Razorpay/Play Billing.

        Real flow: create a server-side order, open the provider's checkout,
        then grant the item from a verified webhook. Never trust the client.
        """
        print()
        print("  " + PAL("DEMO CHECKOUT", "warn", True) +
              f" \u00b7 {item} \u00b7 {CURRENCY}{price}")
        print("  " + PAL("No real money is charged. Payment integration is stubbed.", "dim"))
        if not DEMO_PAYMENTS:
            print(PAL("  Payments are not configured yet.", "bad"))
            return False
        if self.demo:
            print(PAL("  Demo purchase granted.", "good"))
            return True
        confirm = ask("  Confirm demo purchase? [y/N] \u203a ").lower()
        if confirm in ("y", "yes"):
            print(PAL("  Demo purchase granted.", "good"))
            return True
        return False

    # ---------- info screens ----------

    def how_to(self) -> None:
        self.hud("HOW TO PLAY")
        rows = [
            ("Goal", "Find the secret number before you run out of guesses."),
            ("Feedback", "HIGHER / LOWER, a heat meter, and the narrowed range."),
            ("Lives", "3 per run. Lose all 3 and the run ends (or revive)."),
            ("Combo", "Win without hints to raise the score multiplier."),
            ("Perfect", "Solve within the optimal guesses to bank +1 guess."),
            ("Hints", "Costs 1 token, or 50 coins if you have none."),
            ("Controls", "H hint \u00b7 M main menu \u00b7 Q save & quit \u00b7 ? help"),
            ("Daily", "One seeded number per day. Everyone gets the same one."),
            ("Earn", "Coins come from score. Gems at level 5, 10, 15..."),
            ("Spend", "Hints, revives, themes, boosters. All optional."),
        ]
        for label, text in rows:
            print("  " + PAL(label.ljust(10), "accent", True) + text)
        print()
        print("  " + PAL("Payments are demo-only until a provider is connected.", "dim"))
        print()
        ask("  [Enter] Back \u203a ")

    def stats(self) -> None:
        s = self.save
        self.hud("STATS & BADGES")
        rounds = s["rounds_played"]
        win_rate = (100.0 * s["rounds_won"] / rounds) if rounds else 0.0
        avg = (s["total_guesses"] / rounds) if rounds else 0.0
        print(f"  Runs            {s['runs']}")
        print(f"  Rounds played   {rounds}   (won {s['rounds_won']}, {win_rate:.0f}%)")
        print(f"  Avg guesses     {avg:.1f} per round")
        best = PAL(f"{s['best_score']:,}", "gold", True)
        print(f"  Best score      {best}"
              f"   ·   best level {s['best_level']}")
        print(f"  Perfect reads   {s['perfect_reads']}")
        print(f"  Best combo      x{s['max_combo']:.2f}")
        print(f"  Login streak    {s['streak_days']} days")
        print(f"  Daily best      {s['daily_best']:,} coins")
        print("  " + rule())
        print("  " + PAL("BADGES", "accent", True))
        unlocked = set(s["achievements"])
        for key, title, desc in ACHIEVEMENTS:
            mark = PAL(CHECK, "good", True) if key in unlocked else PAL("\u00b7", "dim")
            title_text = PAL(title.ljust(14), "primary") if key in unlocked else PAL(title.ljust(14), "dim")
            print(f"   {mark} {title_text} {PAL(desc, 'dim')}")
        print("  " + rule())
        print("  " + PAL("LOCAL HALL OF FAME", "accent", True))
        scores = s.get("top_scores", [])
        if not scores:
            print(PAL("   No runs yet. Set the first score.", "dim"))
        else:
            for i, entry in enumerate(scores, 1):
                points = PAL(f"{int(entry.get('score', 0)):,}".rjust(7), "gold")
                print(f"   {i}. {points}"
                      f"   level {entry.get('level', 0)}   {PAL(str(entry.get('date', '')), 'dim')}")
        print()
        ask("  [Enter] Back \u203a ")

# --------------------------------------------------------------------------
# Demo + self-test
# --------------------------------------------------------------------------

class AutoSolver:
    """Plays perfect binary search for the demo, then stops."""

    def __init__(self, rounds: int = 3):
        self.max_rounds = rounds
        self.started = 0

    def __call__(self, rnd: Round):
        if rnd.left == rnd.total:
            if self.started >= self.max_rounds:
                return None
            self.started += 1
        return (rnd.lo_bound + rnd.hi_bound) // 2


def demo() -> None:
    global DEMO
    DEMO = True
    game = Game(demo=True)
    game.save.update({
        "coins": 1240, "gems": 12, "hints": 2, "revives": 1,
        "streak_days": 4, "best_score": 2340, "best_level": 8,
        "rounds_played": 21, "rounds_won": 14, "perfect_reads": 2,
        "total_guesses": 92, "max_combo": 1.75,
    })
    game.banner()
    game.menu_screen()
    print()
    print("  " + PAL("--- demo: a 3-round auto-played run ---", "dim"))
    game.auto = AutoSolver(rounds=3)
    game.play_run()
    print("  " + PAL("--- demo: shop ---", "dim"))
    game.shop_screen()
    print("  " + PAL("--- demo: themes ---", "dim"))
    game.theme_screen()
    print("  " + PAL("Demo complete. Run `python game.py` to play for real.", "good", True))
    print()


def selftest() -> None:
    checks = 0
    for size, guesses in ((50, 6), (100, 7), (1000, 10)):
        for secret in range(1, size + 1):
            rnd = Round(1, size, guesses, secret=secret)
            result = {"status": "none"}
            while rnd.left > 0:
                n = (rnd.lo_bound + rnd.hi_bound) // 2
                result = rnd.guess(n)
                if result["status"] == "win":
                    break
            assert result["status"] == "win", (size, secret)
            checks += 1

    previous = 0
    for level in range(1, 15):
        low, high, guesses = level_config(level)
        assert low == 1
        assert high >= previous
        assert guesses >= 5
        previous = high
        checks += 1

    rnd = Round(1, 50, 7, secret=37)
    for _ in range(10):
        assert hint_for(rnd).strip()
        checks += 1

    rnd = Round(1, 50, 7, secret=13)
    first = rnd.guess(40)
    assert first["status"] == "high" and rnd.hi_bound == 39
    second = rnd.guess(5)
    assert second["status"] == "low" and rnd.lo_bound == 6
    checks += 2

    print(f"selftest: {checks} checks passed")


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------

def main() -> None:
    configure(sys.argv[1:])
    if "--selftest" in sys.argv:
        selftest()
        return
    if "--demo" in sys.argv:
        demo()
        return
    game = Game()
    try:
        game.run()
    except KeyboardInterrupt:
        print()
        save_game(game.save)
        print(PAL("  Progress saved. See you next run.", "dim"))


if __name__ == "__main__":
    main()



