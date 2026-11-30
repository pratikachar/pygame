# Progress — Python workspace

Last updated: 2026-11-30

## Status

The repository is initialized on `main` and pushed to
`https://github.com/pratikachar/pygame.git`. The Number Rush 2.0 game is complete,
tested, and committed.

## File map

- `README.md` — repository overview and quick start
- `.gitignore` — excludes save files, backups, caches, and virtualenvs
- `game/game.py` — complete CLI game (rules, UI, save, daily, shop, stats, demo, tests)
- `game/README.md` — controls, monetisation notes, tuning guide
- `game/progress.md` — detailed game-level progress log
- `game/number_rush_save.json` — runtime save (ignored by Git; preserved locally)

## Completed

- [x] Upgraded the original guessing game into “Number Rush 2.0”
- [x] Endless run: 3 lives, escalating levels, combo scoring, perfect-read bonus guesses
- [x] Heat meter, range narrowing, daily challenge, streaks, badges, themes, shop
- [x] In-run controls: `H` hint, `M` main menu, `Q` save + quit, `?` help
- [x] Main menu reset with stats-only and factory reset modes plus backup
- [x] Save file follows `game.py` after the folder move
- [x] Verified: compile OK, 1,176 self-test checks passed, demo and interactive flows exercised
- [x] Initial commit `d974162` pushed to `origin/main`

## Active bugs / errors

- None known.

## Next steps

1. Verify the pushed repository on GitHub.
2. Optionally extend with additional mini-games or online leaderboards.
3. Keep `game/number_rush_save.json` out of version control.
