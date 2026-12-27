# ascii-flower

A soft, full 3D rose woven entirely from the words "I love you" in 27 languages. Every petal, leaf and stem is running text.

https://github.com/user-attachments/assets/00abea14-e351-431a-a203-2634798f06dc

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

## How it evolved

Each step started with something that looked wrong. The old versions still run, so you can open them and compare.

**1. A flower made of text.** [Open it](https://thribhuwanr.github.io/ascii-flower/history/web/v1.html)
Words fly in from the sides and form a bloom. It worked, but it was only a flower: no stage, and not much to do.

![Web version 1](history/images/web1.jpg)

**2. A scene.** [Open it](https://thribhuwanr.github.io/ascii-flower/history/web/v2.html)
A stem, a mirror floor, a scripted camera, pollen, and an opening where the words spiral in and weave the bud. But there were stray words drifting in the background, petals bent under the mouse, and fallen petals vanished.

![Web version 2](history/images/web2.jpg)

**3. Petals you can hold.** [Open it](https://thribhuwanr.github.io/ascii-flower/history/web/v3.html)
The stray words and the mouse effect went, leaving a plain black void. Each petal became a real object: grab it, stretch it, pull it off, throw it. It lands and stays.

![Web version 3](history/images/web3.jpg)

**4. It comes back.** [Open it](https://thribhuwanr.github.io/ascii-flower/history/web/v4.html)
With every petal gone there was nothing left to look at. Now the fallen petals dissolve into words, climb the stem and weave a new bud.

![Web version 4](history/images/web4.jpg)

**5. Wind with a source.** [Open it](https://thribhuwanr.github.io/ascii-flower/)
Blowing used to push from the side only, and the particles came from nowhere. Now air is drawn in along the floor and rises under the flower, and the pollen comes from its heart. This is the current page.

![Web version 5](history/images/web5.jpg)

## See also

- [ascii-bloom](https://github.com/ThribhuwanR/ascii-bloom): a different flower, made of loose letters with nothing solid underneath, for your PC
- [ascii-watch](https://github.com/ThribhuwanR/ascii-watch): a running mechanical watch made of letters

## Credit

Inspired by [a reel by hamzaxjourney](https://www.instagram.com/reel/DhYMIaRut4v/). The code here is written from scratch, with help from Claude.
