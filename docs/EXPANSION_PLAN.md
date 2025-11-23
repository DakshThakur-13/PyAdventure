# Expansion Plan (Option A)

## Vision
Grow the medieval castle into a richer narrative hub with layered quests, exploration incentives, and environmental storytelling.

## Core Pillars
1. Story Continuation: Resolve the Astronomer's injustice and expose the Guard Captain.
2. Exploration Depth: New wings (Dungeon, Garden, Armory, Chapel) with unique mechanics.
3. Player Progression: Achievements evolve; introduce quest log & reputation.
4. Non-Combat Interactions: Riddles, crafting chains, stealth (Invisibility Potion), light-based secrets.

## New Areas (Phase 1)
- Dungeon: Cells, hidden passage, moral choice.
- Garden: Herbal ingredients, weathered statues with clues.
- Armory: Locked racks, equipment flavor (non-combat buffs).
- Chapel: Lore tablets granting story fragments.

## Quest System
Represented in `data/quests.json`:
Fields: id, title, description, steps[], rewards{ score, achievement?, items? }

## Planned Quests
1. restore_crown: Free the Astronomer.
2. expose_captain: Gather proof from Diary + Guard's confession trigger.
3. light_the_depths: Use crafted torches or mirrors to reveal hidden runes.

## Achievements (Phase 2 Additions)
- justice_served: Complete Astronomer arc.
- archivist: Read 10 lore tablets.
- herbalist: Craft 3 advanced potions.

## Technical Tasks
- Modularize game logic (separate `models/`, `ui/`, `systems/`).
- Implement quest tracking overlay.
- Add save/load (JSON serialization of Player & world state).

## Stretch Goals
- Dynamic ambient sound (toggleable, still silent on popups).
- Mini-map with visited-room shading.

## Implementation Order
1. Quest data + basic loader
2. Quest journal UI tab in Help window
3. New rooms & items
4. Save/load system
5. Mini-map

## Notes
Keep additions incremental to avoid regressions; expand tests alongside features.
