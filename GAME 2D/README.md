# THE LAST KNIGHT

A 2D action game built with Python and Pygame, playable on desktop and mobile browsers (via [pygbag](https://pygame-web.github.io/)).

## Play online

**https://sadiquecodes.github.io/GAME-2D/**

## Controls

### Desktop
| Action | Keys |
| --- | --- |
| Move | `A` / `D` or `←` / `→` |
| Attack | `J` or `Z` |
| Dash | `K` or `Shift` |
| Jump | `W`, `↑`, or `Space` |
| Pause | `P` or `Esc` |

### Mobile (touch)
| Action | Gesture |
| --- | --- |
| Move | Hold the left or right half of the screen |
| Slash | Swipe left or right (direction of the swipe) |
| Dash | Double tap |
| Jump | Swipe up |
| Pause / Reset | Tap the `||` or `RESET` buttons in the HUD |

Rotate your phone to landscape and use fullscreen for the best experience.

## Run locally

```bash
pip install pygame
python main.py
```

## Build for the web

```bash
pip install pygbag
python -m pygbag --build --template web_template.tmpl .
```

The ready-to-host site is generated in `build/web/` (fully self-contained: includes the pygbag WASM runtime in `cdn/`).

## Credits

- **Top-Down Heroes** by Pixelwright Studio (characters, animations, and character sounds)
- Background art and additional sound effects as included in `background/`
