# Medieval Castle Adventure

A keyboard-driven Tkinter/Pillow text+image adventure set in a mysterious medieval castle. Explore rooms, collect items, solve puzzles, craft potions, unlock passages, and uncover the truth behind the Astronomer's fate.

## Features
- Pure keyboard controls (movement, actions, inventory, look around)
- Scrollable, silent popups (no system sounds) for messages & confirmations
- Dynamic room descriptions with lighting & puzzle states
- Achievement tracking (Explorer, Collector, Puzzle Master, Conversationalist)
- Crafting system (combine ingredients in the Alchemist's Laboratory)
- Quiz & environmental puzzle unlocking hidden rooms
- NPC dialogue & story-driven discovery
- Image loading with graceful fallback to text if unavailable
- Color-themed UI centralized via `COLORS`

## Controls (default)
- Arrow Keys / WASD: Move between rooms (including Up/Down for vertical tower levels)
- L: Look around (detailed environmental scan)
- I: Inventory
- P: Pick up item (if available)
- T: Talk (if NPC present)
- C: Craft (in proper location)
- R: Restart game
- Q: Quit game
- H: Help window (multi-tab)

## Quick Start
```bash
python game.py
```
(Windows PowerShell) `python .\game.py`

## Requirements
Listed in `requirements.txt`. Install with:
```bash
pip install -r requirements.txt
```

## Project Structure
```
/README.md
/game.py
/data/map.json
/data/quests.json
/docs/EXPANSION_PLAN.md
/tests/test_basic.py
```

## Expansion Roadmap (Option A Focus)
See `docs/EXPANSION_PLAN.md` for detailed quest, map, and NPC growth plan.

Immediate Next Steps:
1. Implement quest journal system pulling from `data/quests.json`
2. Add additional castle wings (Garden, Dungeon, Armory)
3. Introduce non-combat skill checks (lore, perception)
4. Add mini-map overlay & fog-of-war

## Running Tests
```bash
python -m unittest discover -s tests
```

## License
MIT License (see `LICENSE`).

## Contributing
Open issues or PRs for bug fixes, UI polish, or new narrative content. Please keep new files modular (e.g., `quests.py`, `ui/` for future refactors).

## Troubleshooting
- If images fail to load: network or URL issue; fallback text appears.
- If font sizing or colors look off: verify Tkinter version & platform theme.
- If `map.json` not found: ensure working directory is project root.

Enjoy exploring the castle! 🏰
