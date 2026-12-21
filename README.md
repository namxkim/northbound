# Northbound Together (Godot)

A co-op obstacle game for up to 8 players: everyone heads north through a course full of moving hazards, and the first one across the finish wins for the whole team. This is the original version, made with Godot. The game carries on as a Roblox rebuild in [namxkim/northbound-roblox](https://github.com/namxkim/northbound-roblox).

## Play

1. Install [Godot 4.7](https://godotengine.org/download).
2. In Godot, import `project.godot` from this folder and press F5.

- **Move:** WASD or the arrow keys
- **Restart:** R (in co-op, only the host can)
- **Leave:** Esc

For co-op, one player presses **Host a Game** and the others type the address it shows and press **Join**. Everyone needs to be on the same network. Playing over the internet needs port 24680 (UDP) forwarded to the host.

Levels unlock one by one. When the game runs from the Godot editor, they're all open for play-testing.

## Folders

| Folder | For |
|---|---|
| `scenes` | The menu, the player and the hazards |
| `scripts` | The game's code |
| `levels` | The 35 levels, written by `tools/level_generator.py` (don't edit them by hand) |
| `tools` | The level generator, solver and tuner |
| `assets` | 3D models from [Kenney](https://kenney.nl), all CC0 |

[DESIGN.md](DESIGN.md) has the rules, the worlds, how the code is set up and how to run the level tools.
