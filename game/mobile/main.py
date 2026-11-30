#!/usr/bin/env python3
"""Number Rush mobile UI (Flet).

The build script copies this file and game.py into a staging folder, so the
import below works both locally and inside the packaged APK.
"""

from __future__ import annotations

import json
from pathlib import Path
import random
import sys

import flet as ft

try:
    import core as game
except ImportError:  # local development from game/mobile/
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import game


SAVE_KEY = "number_rush_save_v2"
BACKUP_KEY = "number_rush_save_backup_v2"

THEME_COLORS = {
    "Neon": ("#7DF9FF", "#0B1020"),
    "Sunset": ("#FFB86B", "#241326"),
    "Matrix": ("#6CFF8F", "#06160B"),
    "Vapor": ("#FF8BD1", "#180E2B"),
    "Gold": ("#FFD76A", "#231B0B"),
}
BAD = "#FF6B7A"
GOLD = "#FFD76A"
GOOD = "#7CFFB2"
DIM = "#8EA0B5"


def big(text: str, color: str) -> ft.Text:
    return ft.Text(text, size=22, weight=ft.FontWeight.BOLD, color=color)


def label(text: str, color: str = DIM, size: int = 14) -> ft.Text:
    return ft.Text(text, size=size, color=color)


def button(text: str, handler, color: str, bgcolor: str = "#17243A", width=None):
    return ft.Button(
        text,
        on_click=handler,
        color=color,
        bgcolor=bgcolor,
        width=width,
        height=44,
    )


def row(controls, centered: bool = False) -> ft.Row:
    return ft.Row(
        controls=controls,
        alignment=(ft.MainAxisAlignment.CENTER if centered
                   else ft.MainAxisAlignment.START),
        wrap=True,
        spacing=8,
    )


def hud(save: dict, accent: str):
    return row([
        label(f"COINS {save['coins']:,}", GOLD),
        label(f"GEMS {save['gems']}", accent),
        label(f"STREAK {save['streak_days']}d", GOOD),
    ])


async def main(page: ft.Page) -> None:
    async def noop(e=None):
        return

    page.title = "Number Rush"
    page.bgcolor = "#0B1020"
    page.theme_mode = ft.ThemeMode.DARK

    prefs = ft.SharedPreferences()  # registers with the current page
    save = game.default_save()
    state = {
        "screen": "menu",
        "run": None,
        "daily": None,
        "result": None,
        "shop_sub": None,
        "reset_pending": None,
        "message": "",
        "guess_input": None,
    }

    # ListView owns a bounded scroll viewport, so the last button can always be
    # scrolled clear of the Android navigation strip. A Column inside a
    # non-expanding Container does not get a bounded height in Flet 1.1.4.
    root = ft.ListView(
        controls=[],
        expand=True,
        padding=ft.Padding.only(top=24, left=16, right=16, bottom=48),
        spacing=10,
        build_controls_on_demand=False,
    )
    safe_root = ft.SafeArea(
        content=root,
        expand=True,
        minimum_padding=ft.Padding.only(top=8, bottom=24),
        maintain_bottom_view_padding=True,
    )

    def colors():
        return THEME_COLORS.get(save.get("theme"), THEME_COLORS["Neon"])

    async def load() -> None:
        raw = await prefs.get(SAVE_KEY)
        if not isinstance(raw, str):
            return
        try:
            loaded = json.loads(raw)
        except (ValueError, TypeError):
            return
        if not isinstance(loaded, dict):
            return
        for key, value in game.default_save().items():
            if key in loaded:
                save[key] = loaded[key]
        if not isinstance(save.get("owned_themes"), list):
            save["owned_themes"] = ["Neon"]
        if not isinstance(save.get("achievements"), list):
            save["achievements"] = []
        if not isinstance(save.get("top_scores"), list):
            save["top_scores"] = []
        if save.get("theme") not in game.THEMES:
            save["theme"] = "Neon"

    async def persist() -> None:
        await prefs.set(SAVE_KEY, json.dumps(save))

    async def backup() -> None:
        await prefs.set(BACKUP_KEY, json.dumps(save))

    def touch_login() -> None:
        today = game.date.today().isoformat()
        if save.get("last_login") == today:
            return
        streak = 1
        last = save.get("last_login")
        if last:
            try:
                if game.date.fromisoformat(last) == game.date.today() - game.timedelta(days=1):
                    streak = int(save.get("streak_days", 0)) + 1
            except ValueError:
                pass
        save["streak_days"] = streak
        save["last_login"] = today
        reward = 50 + min(streak, 7) * 25
        gems = 0
        if save.get("supporter"):
            reward += 100
            gems += 1
        save["coins"] += reward
        save["gems"] += gems
        state["message"] = f"Day {streak} login +{reward} coins" + (f" +{gems} gem" if gems else "")

    def ensure_daily() -> None:
        today = game.date.today().isoformat()
        if save.get("daily_date") != today:
            save["daily_date"] = today
            save["daily_used"] = 0
            save["daily_best"] = 0

    def check_achievements():
        got = set(save.get("achievements", []))
        newly = []

        def add(key):
            if key not in got:
                got.add(key)
                save["achievements"].append(key)
                newly.append(game.ACHIEVEMENT_MAP[key][0])

        if save["rounds_won"] >= 1:
            add("first_win")
        if save["max_combo"] >= 1.75:
            add("combo3")
        if save["best_level"] >= 5:
            add("level5")
        if save["best_level"] >= 10:
            add("level10")
        if save["best_score"] >= 5000:
            add("score5k")
        if save["perfect_reads"] >= 3:
            add("perfect3")
        if save["streak_days"] >= 3:
            add("daily3")
        if save["coins"] >= 1000:
            add("rich")
        if len(save.get("owned_themes", [])) >= 3:
            add("collector")
        if save.get("supporter"):
            add("supporter")
        return newly

    def add_top_score(score: int, level: int) -> None:
        if score <= 0:
            return
        entry = {"score": score, "level": level, "date": game.date.today().isoformat()}
        scores = [e for e in save.get("top_scores", []) if isinstance(e, dict)]
        scores.append(entry)
        scores.sort(key=lambda e: -int(e.get("score", 0)))
        save["top_scores"] = scores[:5]

    async def go(screen: str) -> None:
        state["screen"] = screen
        await render()

    async def render() -> None:
        accent, bg = colors()
        page.bgcolor = bg
        controls = [
            big("NUMBER RUSH", accent),
            label("Guess smart. Build the streak. Chase your best.", DIM),
            hud(save, accent),
        ]
        if state["message"]:
            controls.append(label(state["message"], GOOD if "+" in state["message"] else GOLD))
            controls.append(label("", DIM, 4))

        screen = state["screen"]
        if screen == "menu":
            controls.extend(menu_controls(accent))
        elif screen == "run":
            controls.extend(run_controls(accent))
        elif screen == "revive":
            controls.extend(revive_controls(accent))
        elif screen == "result":
            controls.extend(result_controls(accent))
        elif screen == "daily":
            controls.extend(daily_controls(accent))
        elif screen == "shop":
            controls.extend(shop_controls(accent))
        elif screen == "stats":
            controls.extend(stats_controls(accent))
        elif screen == "howto":
            controls.extend(howto_controls(accent))
        elif screen == "reset":
            controls.extend(reset_controls(accent))

        controls.append(label("", DIM, 4))
        controls.append(label("v2.0.3 · offline · progress saved on this device", DIM, 11))
        controls.append(ft.Container(height=32))  # clears the Android navigation strip
        root.controls = controls
        page.update()

    def menu_controls(accent: str):
        return [
            button("PLAY  ·  endless run", start_run, accent, "#17243A"),
            button("DAILY CHALLENGE", start_daily, accent, "#17243A"),
            button("SHOP", lambda e: go("shop"), accent, "#17243A"),
            button("STATS & BADGES", lambda e: go("stats"), accent, "#17243A"),
            button("HOW TO PLAY", lambda e: go("howto"), accent, "#17243A"),
            button("RESET PROGRESS", lambda e: go("reset"), BAD, "#321820"),
            label("", DIM, 4),
            label(f"Best {save['best_score']:,}  ·  Level {save['best_level']}", GOLD),
        ]

    # ---------------- run ----------------

    async def start_run(e=None) -> None:
        save["runs"] += 1
        state["run"] = {
            "level": 1,
            "score": 0,
            "lives": game.START_LIVES,
            "combo": 1.0,
            "best_combo": 1.0,
            "wins": 0,
            "perfects": 0,
            "carry": 0,
            "revives_used": 0,
            "milestone_gems": 0,
            "prev_best": save["best_score"],
            "rnd": None,
            "message": "Tap a number or type your guess.",
            "awaiting_next": False,
            "heat": "READY",
            "closeness": 0.0,
        }
        state["message"] = ""
        new_round()
        await go("run")

    def new_round() -> None:
        r = state["run"]
        _, high, base = game.level_config(r["level"])
        r["rnd"] = game.Round(1, high, base + r["carry"])
        r["rnd"].combo = r["combo"]
        r["awaiting_next"] = False
        r["heat"] = "READY"
        r["closeness"] = 0.0

    async def submit_guess(e=None) -> None:
        r = state.get("run")
        if not r:
            return
        field = state.get("guess_input")
        raw = (field.value if field else "").strip()
        rnd = r["rnd"]
        if not raw.isdigit():
            r["message"] = "Enter a whole number."
            await render()
            return
        n = int(raw)
        if not (rnd.low <= n <= rnd.high):
            r["message"] = f"Stay between {rnd.low} and {rnd.high}."
            await render()
            return
        if field:
            field.value = ""

        result = rnd.guess(n)
        save["total_guesses"] += 1
        if result["status"] == "win":
            used = rnd.total - rnd.left
            perfect = used <= rnd.optimal
            gain = int((100 + r["level"] * 30 + rnd.left * 40) * rnd.combo)
            if perfect:
                gain += int(150 * rnd.combo)
            next_combo = min(3.0, rnd.combo + 0.25)
            r["score"] += gain
            r["wins"] += 1
            r["combo"] = next_combo
            r["best_combo"] = max(r["best_combo"], next_combo)
            if perfect:
                r["perfects"] += 1
                r["carry"] = min(2, r["carry"] + 1)
            else:
                r["carry"] = 0
            if r["level"] % 5 == 0:
                save["gems"] += 1
                r["milestone_gems"] += 1
            r["heat"] = "CORRECT"
            r["closeness"] = 1.0
            r["message"] = f"Correct! +{gain:,} pts" + (" · PERFECT READ" if perfect else "")
            r["awaiting_next"] = True
            r["level"] += 1
            await persist()
            await render()
            return

        label_text, closeness, _ = game.heat_info(result["ratio"])
        r["heat"] = label_text
        r["closeness"] = closeness / 10
        r["combo"] = 1.0
        direction = "HIGHER ▲" if result["status"] == "low" else "LOWER ▼"
        r["message"] = f"{n} → {direction} · {label_text} · {rnd.left} guesses left"

        if rnd.left <= 0:
            r["lives"] -= 1
            r["carry"] = 0
            if r["lives"] <= 0:
                if r["revives_used"] < game.MAX_REVIVES_PER_RUN:
                    state["message"] = "Out of lives. Revive or end the run."
                    await persist()
                    await go("revive")
                else:
                    await finish_run()
                return
            r["message"] = f"Out of guesses! {r['lives']} lives left."
            new_round()
        await persist()
        await render()

    async def use_hint(e=None) -> None:
        r = state.get("run")
        if not r:
            return
        rnd = r["rnd"]
        if save.get("hints", 0) > 0:
            save["hints"] -= 1
        elif save["coins"] >= game.HINT_COINS:
            save["coins"] -= game.HINT_COINS
        else:
            r["message"] = f"No hints and under {game.HINT_COINS} coins."
            await render()
            return
        rnd.hint_used = True
        rnd.combo = 1.0
        r["combo"] = 1.0
        r["message"] = game.hint_for(rnd)
        await persist()
        await render()

    async def next_level(e=None) -> None:
        r = state.get("run")
        if not r:
            return
        new_round()
        r["message"] = f"Level {r['level']} · find the number."
        await render()

    async def finish_run() -> None:
        r = state.get("run")
        if not r:
            return
        score = r["score"]
        coins = score // 10
        boosted = save.get("booster", 0) > 0 and score > 0
        if boosted:
            coins *= 2
            save["booster"] = 0
        save["coins"] += coins
        new_best = score > r["prev_best"]
        if new_best:
            save["best_score"] = score
        if r["wins"]:
            save["best_level"] = max(save["best_level"], r["level"])
        save["rounds_won"] += r["wins"]
        save["perfect_reads"] += r["perfects"]
        save["max_combo"] = max(save["max_combo"], r["best_combo"])
        add_top_score(score, r["level"])
        badges = check_achievements()
        state["result"] = {
            "title": "RUN OVER",
            "level": r["level"],
            "wins": r["wins"],
            "perfects": r["perfects"],
            "combo": r["best_combo"],
            "score": score,
            "coins": coins,
            "boosted": boosted,
            "new_best": new_best,
            "gems": r["milestone_gems"],
            "badges": badges,
            "daily": False,
        }
        state["run"] = None
        state["message"] = ""
        await persist()
        await go("result")

    async def revive(kind: str) -> None:
        r = state.get("run")
        if not r:
            return
        if kind == "token":
            if save["revives"] <= 0:
                state["message"] = "No revive tokens."
                await render()
                return
            save["revives"] -= 1
        elif kind == "gems":
            if save["gems"] < game.REVIVE_GEMS:
                state["message"] = "Not enough gems."
                await render()
                return
            save["gems"] -= game.REVIVE_GEMS
        else:
            if save["coins"] < game.REVIVE_COINS:
                state["message"] = "Not enough coins."
                await render()
                return
            save["coins"] -= game.REVIVE_COINS
        r["revives_used"] += 1
        r["lives"] = 1
        r["combo"] = 1.0
        r["carry"] = 0
        state["message"] = "Revived. One life left."
        await persist()
        new_round()
        await go("run")

    def run_controls(accent: str):
        r = state.get("run")
        if not r:
            return [label("No active run.", DIM)]
        rnd = r["rnd"]
        controls = [
            label(f"LEVEL {r['level']}   ·   SCORE {r['score']:,}", accent, 18),
            row([
                label("♥ " * r["lives"], BAD, 18),
                label(f"combo x{r['combo']:.2f}", GOLD),
            ]),
            label(f"Find the number · {rnd.low}-{rnd.high}", accent, 16),
            label(f"Guesses left {rnd.left}/{rnd.total}", DIM),
            ft.ProgressBar(value=r["closeness"], color=accent, bgcolor="#24334A"),
            label(f"{r['heat']}   ·   range {rnd.lo_bound}-{rnd.hi_bound}", GOLD),
            label(r["message"], GOOD, 16),
        ]
        field = ft.TextField(
            value="",
            label="Your guess",
            keyboard_type=ft.KeyboardType.NUMBER,
            input_filter=ft.InputFilter(regex_string=r"[0-9]"),
            on_submit=submit_guess,
            width=220,
            text_size=18,
        )
        state["guess_input"] = field
        controls.append(field)
        if r["awaiting_next"]:
            controls.append(button("NEXT LEVEL", next_level, accent, "#173A2A"))
        else:
            controls.append(row([
                button("GUESS", submit_guess, accent, "#173A2A"),
                button("HINT", use_hint, GOLD, "#3A2E12"),
            ], True))
        controls.append(label("KEYPAD", DIM, 11))
        for digits in ("123", "456", "789"):
            controls.append(row([
                button(d, lambda e, d=d: append_digit(d), accent, "#17243A", 70)
                for d in digits
            ], True))
        controls.append(row([
            button("C", clear_guess, BAD, "#321820", 70),
            button("0", lambda e: append_digit("0"), accent, "#17243A", 70),
            button("⌫", backspace, GOLD, "#3A2E12", 70),
        ], True))
        controls.append(row([
            button("SAVE & MENU", end_run_to_menu, DIM, "#17243A"),
        ], True))
        return controls

    async def append_digit(d: str) -> None:
        field = state.get("guess_input")
        if field:
            field.value = (field.value or "") + d
            page.update()

    async def clear_guess(e=None) -> None:
        field = state.get("guess_input")
        if field:
            field.value = ""
            page.update()

    async def backspace(e=None) -> None:
        field = state.get("guess_input")
        if field:
            field.value = (field.value or "")[:-1]
            page.update()

    async def end_run_to_menu(e=None) -> None:
        if state.get("run"):
            await finish_run()
            state["message"] = "Run banked."
            await go("menu")
        else:
            await go("menu")

    def revive_controls(accent: str):
        return [
            big("OUT OF LIVES", BAD),
            label(f"Score so far {state['run']['score']:,}", GOLD),
            label("Revive up to 2 times per run.", DIM),
            button(f"Use token ({save['revives']})", lambda e: revive("token"), accent),
            button(f"Spend {game.REVIVE_GEMS} gems (have {save['gems']})",
                   lambda e: revive("gems"), accent),
            button(f"Spend {game.REVIVE_COINS:,} coins", lambda e: revive("coins"), accent),
            button("END RUN", finish_run, BAD, "#321820"),
        ]

    def result_controls(accent: str):
        r = state.get("result") or {}
        controls = [
            big(r.get("title", "RUN OVER"), accent),
            label(f"Level {r.get('level', 0)}   ·   rounds won {r.get('wins', 0)}", DIM),
            label(f"Perfect reads {r.get('perfects', 0)}   ·   best combo x{r.get('combo', 1):.2f}", DIM),
            big(f"SCORE {r.get('score', 0):,}", GOLD),
            label(f"Coins +{r.get('coins', 0):,}" + (" (2x booster)" if r.get("boosted") else ""), GOLD),
        ]
        if r.get("new_best"):
            controls.append(label("NEW BEST SCORE!", GOLD, 18))
        if r.get("gems"):
            controls.append(label(f"Milestone gems +{r['gems']}", accent))
        for badge in r.get("badges", []):
            controls.append(label(f"BADGE UNLOCKED · {badge}", GOOD))
        if r.get("daily"):
            controls.extend([
                button("MENU", lambda e: go("menu"), accent),
                button("PLAY AGAIN", start_run, accent, "#173A2A"),
            ])
        else:
            controls.extend([
                button("PLAY AGAIN", start_run, accent, "#173A2A"),
                button("MENU", lambda e: go("menu"), accent),
            ])
        return controls

    # ---------------- daily ----------------

    async def start_daily(e=None) -> None:
        ensure_daily()
        if save["daily_used"] >= 1:
            state["message"] = "Daily already played. Use a gem retry below."
            await go("daily")
            return
        save["daily_used"] += 1
        seed = int(game.date.today().strftime("%Y%m%d"))
        secret = random.Random(seed * 1000 + save["daily_used"]).randint(1, 999)
        state["daily"] = {
            "rnd": game.Round(1, 999, 10, secret=secret),
            "message": "Same number for everyone today.",
            "heat": "READY",
            "closeness": 0.0,
            "counted": 0,
            "failed": False,
        }
        state["message"] = ""
        await persist()
        await go("daily")

    async def daily_guess(e=None) -> None:
        d = state.get("daily")
        if not d or d.get("failed"):
            return
        field = state.get("guess_input")
        raw = (field.value if field else "").strip()
        rnd = d["rnd"]
        if not raw.isdigit() or not (rnd.low <= int(raw) <= rnd.high):
            d["message"] = f"Enter a number from {rnd.low} to {rnd.high}."
            await render()
            return
        n = int(raw)
        if field:
            field.value = ""
        result = rnd.guess(n)
        d["counted"] += 1
        save["total_guesses"] += 1
        if result["status"] == "win":
            reward = 300 + rnd.left * 50
            gems = 0
            if not rnd.hint_used:
                reward += 100
                gems = 1
            save["coins"] += reward
            save["gems"] += gems
            save["rounds_won"] += 1
            save["daily_best"] = max(save["daily_best"], reward)
            badges = check_achievements()
            await persist()
            state["result"] = {
                "title": "DAILY CLEARED",
                "level": 0,
                "wins": 1,
                "perfects": 0,
                "combo": 1.0,
                "score": reward,
                "coins": reward,
                "boosted": False,
                "new_best": False,
                "gems": gems,
                "badges": badges,
                "daily": True,
            }
            state["daily"] = None
            await go("result")
            return

        label_text, closeness, _ = game.heat_info(result["ratio"])
        d["heat"] = label_text
        d["closeness"] = closeness / 10
        direction = "HIGHER ▲" if result["status"] == "low" else "LOWER ▼"
        d["message"] = f"{n} → {direction} · {label_text} · {rnd.left} guesses left"
        if rnd.left <= 0:
            d["failed"] = True
            d["message"] = f"Challenge failed. It was {rnd.secret}."
        await persist()
        await render()

    async def daily_hint(e=None) -> None:
        d = state.get("daily")
        if not d or d.get("failed"):
            return
        if save.get("hints", 0) > 0:
            save["hints"] -= 1
        elif save["coins"] >= game.HINT_COINS:
            save["coins"] -= game.HINT_COINS
        else:
            d["message"] = f"No hints and under {game.HINT_COINS} coins."
            await render()
            return
        d["rnd"].hint_used = True
        d["message"] = game.hint_for(d["rnd"])
        await persist()
        await render()

    async def daily_retry(e=None) -> None:
        if save["gems"] < game.EXTRA_DAILY_GEMS:
            state["message"] = "Not enough gems for a retry."
            await render()
            return
        save["gems"] -= game.EXTRA_DAILY_GEMS
        save["daily_used"] += 1
        seed = int(game.date.today().strftime("%Y%m%d"))
        secret = random.Random(seed * 1000 + save["daily_used"]).randint(1, 999)
        state["daily"] = {
            "rnd": game.Round(1, 999, 10, secret=secret),
            "message": "Extra attempt. Good luck.",
            "heat": "READY",
            "closeness": 0.0,
            "counted": 0,
            "failed": False,
        }
        state["message"] = ""
        await persist()
        await go("daily")

    async def daily_menu(e=None) -> None:
        d = state.get("daily")
        if d and d.get("counted", 0) == 0:
            save["daily_used"] = max(0, save["daily_used"] - 1)
        state["daily"] = None
        await persist()
        await go("menu")

    def daily_controls(accent: str):
        ensure_daily()
        d = state.get("daily")
        if not d:
            used = save["daily_used"] >= 1
            controls = [
                big("DAILY CHALLENGE", accent),
                label(f"Today's best reward {save['daily_best']:,} coins", GOLD),
            ]
            if used:
                controls.append(label("Already played today.", DIM))
                controls.append(button(
                    f"Retry for {game.EXTRA_DAILY_GEMS} gems (have {save['gems']})",
                    daily_retry, accent))
            else:
                controls.append(button("START", start_daily, accent, "#173A2A"))
            controls.append(button("MENU", daily_menu, accent))
            return controls

        if d.get("failed"):
            controls = [
                big("DAILY CHALLENGE", accent),
                label(d["message"], BAD, 16),
                label("Come back tomorrow for a fresh free number.", DIM),
            ]
            controls.append(button(
                f"Retry for {game.EXTRA_DAILY_GEMS} gems (have {save['gems']})",
                daily_retry, accent))
            controls.append(button("MENU", daily_menu, DIM))
            return controls

        rnd = d["rnd"]
        controls = [
            big("DAILY CHALLENGE", accent),
            label(f"Find the number · {rnd.low}-{rnd.high}", accent, 16),
            label(f"Guesses left {rnd.left}/{rnd.total}", DIM),
            ft.ProgressBar(value=d["closeness"], color=accent, bgcolor="#24334A"),
            label(f"{d['heat']} · range {rnd.lo_bound}-{rnd.hi_bound}", GOLD),
            label(d["message"], GOOD, 16),
        ]
        field = ft.TextField(
            label="Your guess",
            keyboard_type=ft.KeyboardType.NUMBER,
            input_filter=ft.InputFilter(regex_string=r"[0-9]"),
            on_submit=daily_guess,
            width=220,
            text_size=18,
        )
        state["guess_input"] = field
        controls.append(field)
        controls.append(row([
            button("GUESS", daily_guess, accent, "#173A2A"),
            button("HINT", daily_hint, GOLD, "#3A2E12"),
        ], True))
        controls.append(button("SAVE & MENU", daily_menu, DIM))
        return controls

    # ---------------- shop ----------------

    async def buy(kind: str) -> None:
        accent, _ = colors()
        if kind == "hints":
            if save["coins"] < game.HINT_PACK_COINS:
                state["message"] = "Not enough coins."
            else:
                save["coins"] -= game.HINT_PACK_COINS
                save["hints"] += 3
                state["message"] = "+3 hints."
        elif kind == "revive":
            if save["gems"] < 2:
                state["message"] = "Not enough gems."
            else:
                save["gems"] -= 2
                save["revives"] += 1
                state["message"] = "+1 revive token."
        elif kind == "booster":
            if save["coins"] < game.BOOSTER_COINS:
                state["message"] = "Not enough coins."
            else:
                save["coins"] -= game.BOOSTER_COINS
                save["booster"] = 1
                state["message"] = "2x booster armed for next run."
        elif kind.startswith("gems:"):
            amount = int(kind.split(":")[1])
            save["gems"] += amount
            state["message"] = f"DEMO · +{amount} gems."
        elif kind == "supporter":
            if save.get("supporter"):
                state["message"] = "Already a supporter."
            else:
                save["supporter"] = True
                save["gems"] += 10
                if "Gold" not in save["owned_themes"]:
                    save["owned_themes"].append("Gold")
                save["theme"] = "Gold"
                state["message"] = "DEMO · supporter pass unlocked."
        check_achievements()
        await persist()
        await render()

    async def buy_theme(name: str) -> None:
        price = game.THEME_PRICES.get(name, 0)
        if name == "Gold" and not save.get("supporter"):
            state["message"] = "Gold comes with the supporter pass."
        elif name in save["owned_themes"]:
            save["theme"] = name
            state["message"] = f"{name} equipped."
        elif save["gems"] >= price:
            save["gems"] -= price
            save["owned_themes"].append(name)
            save["theme"] = name
            state["message"] = f"{name} unlocked."
            check_achievements()
        else:
            state["message"] = f"{name} costs {price} gems."
        await persist()
        await render()

    def shop_controls(accent: str):
        sub = state.get("shop_sub")
        if sub == "themes":
            controls = [big("THEMES", accent)]
            for name in game.THEME_ORDER:
                status = "equipped" if name == save["theme"] else (
                    "owned" if name in save["owned_themes"] else
                    f"{game.THEME_PRICES[name]} gems")
                controls.append(button(
                    f"{name} · {status}", lambda e, n=name: buy_theme(n), accent))
            controls.append(button("BACK", lambda e: set_shop(None), DIM))
            return controls
        if sub == "gems":
            controls = [big("GEM PACKS · DEMO", accent),
                        label("No real money is charged.", DIM)]
            for amount in (10, 30, 75, 200):
                controls.append(button(
                    f"+{amount} gems", lambda e, a=amount: buy(f"gems:{a}"), accent))
            controls.append(button("BACK", lambda e: set_shop(None), DIM))
            return controls

        controls = [
            big("SHOP", accent),
            label("Everything is optional. The game is fully playable for free.", DIM),
            button(f"Hint pack +3 · {game.HINT_PACK_COINS} coins", lambda e: buy("hints"), accent),
            button("Revive token +1 · 2 gems", lambda e: buy("revive"), accent),
            button(f"2x booster · {game.BOOSTER_COINS} coins", lambda e: buy("booster"), accent),
            button("Themes", lambda e: set_shop("themes"), accent),
            button("Gem packs · DEMO", lambda e: set_shop("gems"), accent),
            button("Supporter pass · DEMO", lambda e: buy("supporter"), GOLD, "#3A2E12"),
            button("BACK", lambda e: go("menu"), DIM),
        ]
        return controls

    async def set_shop(sub) -> None:
        state["shop_sub"] = sub
        await render()

    # ---------------- stats / help / reset ----------------

    def stats_controls(accent: str):
        controls = [
            big("STATS & BADGES", accent),
            label(f"Best score {save['best_score']:,} · best level {save['best_level']}", GOLD),
            label(f"Runs {save['runs']} · rounds won {save['rounds_won']}", DIM),
            label(f"Perfect reads {save['perfect_reads']} · max combo x{save['max_combo']:.2f}", DIM),
            label(f"Streak {save['streak_days']}d · coins {save['coins']:,} · gems {save['gems']}", DIM),
            label("", DIM, 4),
        ]
        for key, title, desc in game.ACHIEVEMENTS:
            mark = "✓" if key in save["achievements"] else "·"
            controls.append(label(f"{mark} {title} — {desc}", GOOD if mark == "✓" else DIM))
        controls.append(label("", DIM, 4))
        controls.append(label("LOCAL HALL OF FAME", accent, 16))
        scores = [e for e in save.get("top_scores", []) if isinstance(e, dict)]
        if not scores:
            controls.append(label("No runs yet.", DIM))
        else:
            for i, entry in enumerate(scores[:5], 1):
                controls.append(label(
                    f"{i}. {int(entry.get('score', 0)):,} · level {entry.get('level', 0)}", GOLD))
        controls.append(button("BACK", lambda e: go("menu"), accent))
        return controls

    def howto_controls(accent: str):
        return [
            big("HOW TO PLAY", accent),
            label("1. Find the secret number before your guesses run out.", DIM),
            label("2. HIGHER / LOWER, a heat bar and the range guide you.", DIM),
            label("3. Three lives per run. Hints cost a token or 50 coins.", DIM),
            label("4. Clean streaks raise the combo. Perfect reads bank +1 guess.", DIM),
            label("5. Daily challenge, badges, themes and shop are optional.", DIM),
            label("Payments are demo-only until a real provider is connected.", GOLD),
            button("BACK", lambda e: go("menu"), accent),
        ]

    async def reset(kind: str) -> None:
        pending = state.get("reset_pending")
        if pending != kind:
            state["reset_pending"] = kind
            state["message"] = "Tap the same reset button again to confirm."
            await render()
            return
        await backup()
        fresh = game.default_save()
        if kind == "stats":
            for key in ("best_score", "best_level", "runs", "rounds_played",
                        "rounds_won", "perfect_reads", "total_guesses", "max_combo",
                        "streak_days", "last_login", "daily_date", "daily_used",
                        "daily_best", "achievements", "top_scores"):
                save[key] = fresh[key]
        else:
            save.clear()
            save.update(fresh)
        state["reset_pending"] = None
        state["message"] = "Fresh start ready. Backup saved."
        await persist()
        await go("menu")

    def reset_controls(accent: str):
        pending = state.get("reset_pending")
        return [
            big("RESET PROGRESS", BAD),
            label("Clears scores, badges, streak, daily progress and hall of fame.", DIM),
            label("Keeps coins, gems, items and themes.", DIM),
            button("STATS & BADGES" + (" · TAP AGAIN" if pending == "stats" else ""),
                   lambda e: reset("stats"), GOLD, "#3A2E12"),
            label("", DIM, 4),
            label("FULL RESET wipes everything, including purchases.", BAD),
            button("FACTORY RESET" + (" · TAP AGAIN" if pending == "factory" else ""),
                   lambda e: reset("factory"), BAD, "#321820"),
            button("CANCEL", cancel_reset, DIM),
        ]

    async def cancel_reset(e=None) -> None:
        state["reset_pending"] = None
        state["message"] = ""
        await go("menu")

    # ---------------- boot ----------------

    await load()
    touch_login()
    ensure_daily()
    await persist()
    page.add(safe_root)
    await render()


if __name__ == "__main__":
    ft.run(main)
