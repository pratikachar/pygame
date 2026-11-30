# Number Rush 2.0

A polished, single-file number guessing game built on the original `game.py` idea.

Every tracked file for this game lives in this folder; the repository root is reserved
for additional game folders.

```powershell
cd game
python game.py            # play
python game.py --demo     # see a scripted 3-round demo (no save written)
python game.py --selftest # 1,176 rule checks
```

From the repository root use `python game\game.py`.
Options: `--no-color`, `--ascii`.
Requirements: Python 3.8+, standard library only. Windows ANSI/UTF-8 are enabled automatically.

## Windows executable

Build a standalone `.exe` (no Python needed on the player's computer):

```powershell
python -m pip install pyinstaller
python build_exe.py
```

This creates `NumberRush.exe` in this folder. Share that single file; on first run it
creates `number_rush_save.json` beside itself. Rebuild after changing `game.py`.
The source stays dependency-free; PyInstaller is only needed to make the executable.

## Android APK

Build a shareable APK with the Flet mobile UI:

```powershell
python -m pip install flet
python build_apk.py
```

This creates `NumberRush.apk` in this folder and stages sources under `mobile_build/`.
The mobile UI source is `mobile/main.py`; it reuses the rules from `game.py`.
Progress is stored inside the app's private storage on the phone — users do not need
to manage a save file. Java 17 and the Android SDK are required by the Flutter build;
Flet will prompt to install missing pieces. Rebuild after changing game rules or UI.
On Windows, Flutter may require symlink support (Developer Mode). A ready-to-copy CI
template is in `ci/build-apk.yml` if you prefer building on Ubuntu.

The included `NumberRush.apk` is the arm64-v8a build (most phones from 2017 onward),
version 2.0.3. Verify a downloaded copy with `Get-FileHash NumberRush.apk -Algorithm
SHA256`; the expected value is in `NumberRush.sha256`.

CI builds currently use a fresh Android debug signing key each run, so the signing
certificate changes between APK versions. Uninstall the old app before installing a new
build; app-private progress will be removed. Configure a fixed release keystore before
publishing to players who need upgrades without reinstalling.

## Controls

Inside a run or the daily challenge:

| Key | Action |
| --- | --- |
| a number | make your guess |
| `H` | spend a hint |
| `M` | bank the run and return to the main menu |
| `Q` | confirm, bank the run, save, and quit the game |
| `?` | show the command reminder |

At the main menu, `1-6` navigate and `Q` quits. The same commands are shown under
the guess bar in every round. Leaving the daily challenge with `M` before your first
guess does not consume the attempt.

## Reset / fresh start

Menu option **6 — Reset Progress** offers two levels:

| Option | Clears | Keeps |
| --- | --- | --- |
| 1. Stats & badges | scores, runs, stats, badges, streak, daily progress | coins, gems, hints, revives, themes, supporter |
| 2. Factory reset | everything, back to first-launch defaults | nothing |

Both require typing a confirmation word (`RESET` or `FACTORY`) and keep a copy of the
old save as `number_rush_save.backup.json` before changing anything.


## What changed

The old game was 18 lines: one secret number, unlimited guesses, plain text. It is now a
complete play loop while staying just as easy to understand.

| Old | New |
| --- | --- |
| One random number 1-20 | Endless run: 3 lives, levels 1-50 up to 1-1000 |
| "Too low / too high" | Higher/lower + heat meter + narrowed range |
| Unlimited tries | Guess budget, perfect-read bonus guesses |
| No score | Score, combo multiplier, best score, hall of fame |
| Nothing to return to | Daily seeded challenge + login streak |
| No progression | Coins, gems, badges, themes |
| No shop | Hints, revives, boosters, themes, supporter pass |

## Why it pulls players back

1. **One-more-run loop.** A run is short (3 lives), score is visible, and the result
   screen tells you how close you are to your best.
2. **Skill expression.** Binary search works, and a *perfect read* banks an extra
   guess for the next round, so good play extends the run.
3. **Juicy feedback.** Every guess gives direction, a heat meter, and a shrinking
   range. Wins escalate with a combo multiplier.
4. **Daily ritual.** One seeded number per day (same for every player), a login
   streak, and a daily best.
5. **Visible progress.** Badges, best level, local hall of fame, and themes.

## Monetisation (optional, not pay-to-win)

Coins are earned from score; gems drop at levels 5/10/15 and from clean daily wins.
Nothing is locked behind a mandatory purchase, and no purchase makes the game easier
to *understand*.

| Item | Price | Where |
| --- | --- | --- |
| Hint pack (+3) | 120 coins | Shop |
| Single hint | 50 coins | In-round, when out of tokens |
| Revive token | 2 gems | Shop |
| Revive on the spot | 2 gems or 450 coins | Out-of-lives prompt |
| 2x coin booster | 150 coins | Shop |
| Themes | 3-4 gems | Shop > Themes |
| Supporter Pass | ₹199 | Shop (demo) |
| Gem packs | ₹49 / ₹129 / ₹249 / ₹599 | Shop (demo) |

Prices live at the top of `game.py` (`HINT_PACK_COINS`, `REVIVE_GEMS`, `BOOSTER_COINS`)
and in `gem_shop()`.

> **Payments are demo-only.** `checkout()` grants items after a confirmation prompt and
> charges nothing. Set `DEMO_PAYMENTS = False` before launch. Never grant gems from the
> client: create a server-side order, open Stripe/Razorpay/Google Play Billing, and
> grant the item from a verified webhook.

The supporter pass is the recurring hook (daily coins + gem, gold theme), while hints,
revives, and boosters are the repeat-purchase hooks. Keep them convenience/cosmetic;
selling power is what makes players churn.

## Tuning

- **Difficulty:** `level_config()` controls range growth, guess budget, and the level
  where pressure starts (currently level 6).
- **Score/economy:** the win formula in `play_round()` and `coins = score // 10` in
  `finish_run()`.
- **Retention:** login reward in `touch_login()`, daily reward in `daily()`, badge
  conditions in `check_achievements()`.

## Save data

`number_rush_save.json` is created next to `game.py` on first launch. It stores coins,
gems, inventory, badges, best scores, streak, theme, and the daily state. Delete it to
reset. The demo never writes a save.
