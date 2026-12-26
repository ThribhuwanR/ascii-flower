# ascii-flower

A 3D flower made entirely of the words "I love you" in 27 languages. Every petal, leaf and stem is running text.

**Live: https://thribhuwanr.github.io/ascii-flower/**

| Do this | And this happens |
|---|---|
| Drag a petal | It stretches, pops off, and you can throw it |
| Click | The bloom bursts into words, then re-forms |
| Blow (`B`) | Wind from the side and from underneath lifts the fallen petals |
| Drag the empty space / scroll | Turn / zoom |
| Replay (`R`), hide buttons (`H`) | |

Pull off every petal and the fallen ones dissolve back into words, climb the stem and grow a new bud.

## How it works

One HTML file, raw WebGL2, no libraries and no build step.

- **Text as geometry.** Each phrase is drawn once into a texture. About 22,000 small strips sample from it, laid end to end along each petal and around its edge.
- **Petals are maths, not a model.** A petal is a curve with a width, a cup and a ruffle. The vertex shader bends it from bud to bloom, and the words follow the surface.
- **Loose petals are real bodies.** Each is a thin plate with drag across its face, so it glides when flat and slips when edge-on. They collide with the floor and stay there.
- **Lighting.** Shadow map, light passing through petals, mirrored floor, depth of field and glow. Resolution drops by itself on slow machines.

## Change it

The settings are at the top of the script in `index.html`. `WORDS` is what the flower is made of, so put a name in there. `PETALS`, `TEXT_SIZE` and the timings are next to it.

To run it, open `index.html` in a browser.

## Credit

Inspired by [a reel by hamzaxjourney](https://www.instagram.com/reel/DhYMIaRut4v/). The code here is written from scratch, with help from Claude.
