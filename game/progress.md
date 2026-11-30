# Progress — Number Rush 2.0

Last updated: 2026-11-30

## Status

The upgraded game is complete and tested. `game.py` is the entire game; `README.md`
covers play, monetisation, and tuning. No external dependencies. A standalone Windows
`NumberRush.exe` is included. A Flet-based mobile UI and the Android APK are included.
The repository keeps all tracked files inside this `game/` folder so more game folders
can be added at the root later.

## Files

- `game.py` — full game (config, UI, save, rules, run loop, daily, shop, stats, demo, tests)
- `build_exe.py` — rebuilds the standalone Windows executable with PyInstaller
- `NumberRush.exe` — shareable one-file build; no Python needed on the player's PC
- `NumberRush.apk` — arm64-v8a Android build; installs directly on most modern phones
- `NumberRush.sha256` — checksum for verifying the APK download
- `mobile/main.py` — Flet mobile UI, reuses rules from `game.py`
- `build_apk.py` — stages sources and builds the Android APK with Flet
- `ci/build-apk.yml` — optional GitHub Actions template (copy to root when needed)
- `README.md` — how to run, retention/monetisation notes, tuning guide
- `progress.md` — this progress log
- `.gitignore` — ignores runtime save, backups, build artifacts, caches, virtualenvs
- `number_rush_save.json` — created at runtime; delete to reset (not committed)

## Completed

- [x] Endless run: 3 lives, escalating 1-50 -> 1-1000 levels, guess budgets
- [x] Higher/lower + heat meter + narrowing range + last-guess warning
- [x] Score, combo multiplier, perfect-read bonus guess, run summary, new-best callout
- [x] Revive flow: token / 2 gems / 450 coins, capped at 2 per run
- [x] Daily seeded challenge, one free attempt, paid retries, gem bonus for no hints
- [x] Daily login streak with increasing coin reward, supporter bonus
- [x] Economy: coins from score, gems at level 5/10/15..., hint inventory, booster
- [x] Shop: hints, revive tokens, 2x booster, themes, gem packs, supporter pass
- [x] 10 badges, stats screen, local top-5 hall of fame
- [x] 5 colour themes, `--ascii` and `--no-color` fallbacks
- [x] Robust save/load, input validation, Ctrl+C/EOF handling
- [x] In-run escape commands: `M` main menu, `Q` save + quit (confirmed), `?` help
- [x] Daily attempt refunded if you leave before your first guess
- [x] Reset menu: stats-only reset or full factory reset, confirmed, with backup
- [x] Demo mode (`--demo`) that writes no save
- [x] Self-test (`--selftest`): 1,176 checks passed (binary search, bounds, hints, levels)
- [x] Files organized in the `game/` folder; save lives next to `game.py`
- [x] Repository pushed to GitHub with all tracked files kept inside `game/`
- [x] Frozen-aware save path: beside `game.py` in source mode, beside `NumberRush.exe` in builds
- [x] PyInstaller one-file Windows build (`build_exe.py` -> `NumberRush.exe`)
- [x] Build artifacts (`build/`, `*.spec`, `__pycache__`) ignored by Git
- [x] Flet mobile UI authored: menu, run, keypad, hints, daily, shop, stats, reset
- [x] Mobile save uses Flet `SharedPreferences`; no user-managed file on the phone
- [x] Mobile daily challenge stops after a failed attempt and offers a gem retry
- [x] Mobile guess field submits with the keyboard Enter key
- [x] Mobile UI wrapped in a safe area with top padding so it clears the status bar
- [x] Bottom safe area + scroll spacer added so bottom buttons clear the Android nav strip
- [x] Replaced non-scrolling nested Column/Container with an expanding ListView viewport
      so every screen genuinely scrolls and the last button clears the nav strip
- [x] Endless-run button fixed: async handler now awaits navigation (verified in Flet preview)
- [x] APK version bumped so Android sees a newer build; signing key still changes per CI run
- [x] `mobile_build/` staging folder ignored by Git
- [x] APK CI workflow stored as a game-only template so the tracked tree stays game-only
- [x] Android APK built via GitHub Actions (Ubuntu): arm64-v8a, 26.2 MB
- [x] APK checksum recorded in `NumberRush.sha256`
- [x] Rebuilt APK as 2.0.1 (versionCode 2002) with safe-area spacing and endless-run fix
- [x] Rebuilt APK as 2.0.2 (versionCode 2003) with bottom nav-strip clearance
- [ ] Rebuild APK as 2.0.3 (versionCode 2004) with a real ListView scroll viewport

## Verified

- `python -m py_compile game.py` — OK
- `python game.py --selftest` — 1,176 checks passed
- Demo run, menu, shop purchase, theme purchase, gem demo checkout, supporter flow,
  daily win/loss/retry, revive flow, stats/how-to screens — all exercised without errors
- In-run `M` (menu), `Q` (confirm/decline exit), `?` (help), and daily-leave refund
  were tested from a temporary copy so the live save was untouched
- Reset flow tested on a temporary save: cancel, stats-only reset (keeps purchases),
  factory reset, and `number_rush_save.backup.json` creation
- Repository initialized on `main` and pushed to `origin/main`; root-level README,
  progress log, and ignore file removed so future games get their own folders
- `python build_exe.py` — produced `NumberRush.exe` (~9.1 MB)
- `NumberRush.exe --selftest` — 1,176 checks passed
- Exe menu quit and factory reset tested from a temp folder: save and backup were
  created beside the exe, and the live `game/number_rush_save.json` was untouched
- `python -m py_compile mobile/main.py build_apk.py game.py` — OK
- Local Flet APK build reached Flutter build but stopped on Windows symlink/Developer
  Mode requirement; GitHub Actions (Ubuntu) produced the final APK instead
- CI split-ABI build produced `NumberRush.apk` (26.2 MB, `lib/arm64-v8a` only)
- Final APK: 26.2 MB, package `com.pratikachar.numberrush`, `versionCode=2003`,
  `versionName=2.0.2`, `lib/arm64-v8a` only
- SHA256: `57943a73552bf268025b88638b31f6ed62dc7697f8865983454a1af88ead096e`
- GitHub tree checked after push: 11 blobs, all under `game/`; APK is 27,502,875 bytes
- Flet web preview reproduced the dead PLAY button (`go("run")` coroutine never awaited)
- After the async fix, the preview PLAY tap opened the keypad with no console errors
- First menu button now starts at y=188 in the preview, confirming top safe-area padding
- Bottom navigation fix previewed: BACK button tapped and returned to menu with no errors
- ListView fix previewed: PLAY opens run screen; scrolling moves SAVE & MENU from y=714 to
  y=517 and the button taps back to the menu with no console errors

## Known limitations

- Payments are demo stubs by design (`DEMO_PAYMENTS = True`); no real provider.
- Offline/local only: hall of fame and save are per-machine, no cloud sync or global
  leaderboard.
- No analytics/remote config; balance changes are code constants.
- Windows-first presentation. ANSI/UTF-8 are auto-enabled, with `--ascii` fallback.
- CI APKs use a new debug signing key each run, so a version upgrade requires uninstalling
  the old app and loses app-private progress until a fixed release keystore is configured.

## Next steps (ordered)

1. Share `NumberRush.exe` and `NumberRush.apk`; uninstall the old APK first.
2. Configure a fixed APK release keystore so upgrades keep data and avoid signer warnings.
3. Code-sign `NumberRush.exe` with an Authenticode certificate to avoid Windows
   SmartScreen/antivirus warnings when sharing.
4. Decide target platform and wire a real server-verified payment provider; set
   `DEMO_PAYMENTS = False`.
5. Add telemetry for funnel: run start, level reached, revive prompt shown/accepted,
   shop view, purchase. Use it to tune prices and difficulty.
6. Add cloud save + global daily leaderboard (requires backend).
7. Add a weekly challenge or seasonal badge set for longer retention.
8. Optional: sound effects and richer animations for desktop builds.
9. Playtest difficulty/economy with 5-10 users; tune `level_config()` and coin rates.
