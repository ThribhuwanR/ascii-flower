# ascii-flower

A 3D flower made entirely of the words "I love you" in 27 languages. Every petal, leaf and stem is running text.

![The flower growing, blooming and dropping its petals](history/images/flower.gif)

There are two of them:

- **In the browser:** https://thribhuwanr.github.io/ascii-flower/
- **On your PC:** a Python program with no solid surfaces at all, only letters. It's in [`desktop/`](desktop).

It took eleven versions and one film to get here. [How it evolved](#how-it-evolved) shows every step.

## The browser version

| Do this | And this happens |
|---|---|
| Drag a petal | It stretches, pops off, and you can throw it |
| Click | The bloom bursts into words, then re-forms |
| Blow (`B`) | Wind from the side and from underneath lifts the fallen petals |
| Drag the empty space / scroll | Turn / zoom |
| Replay (`R`), hide buttons (`H`) | |

Pull off every petal and the fallen ones dissolve back into words, climb the stem and grow a new bud.

### How it works

One HTML file, raw WebGL2, no libraries and no build step.

- **Text as geometry.** Each phrase is drawn once into a texture. About 22,000 small strips sample from it, laid end to end along each petal and around its edge.
- **Petals are maths, not a model.** A petal is a curve with a width, a cup and a ruffle. The vertex shader bends it from bud to bloom, and the words follow the surface.
- **Loose petals are real bodies.** Each is a thin plate with drag across its face, so it glides when flat and slips when edge-on. They collide with the floor and stay there.
- **Lighting.** Shadow map, light passing through petals, mirrored floor, depth of field and glow. Resolution drops by itself on slow machines.

### Change it

The settings are at the top of the script in `index.html`. `WORDS` is what the flower is made of, so put a name in there. `PETALS`, `TEXT_SIZE` and the timings are next to it.

To run it, open `index.html` in a browser.

## The desktop version

On Windows, download the repository and double-click `desktop/Flower.bat`. It needs Python 3; the first run installs three small packages. Anywhere else:

```
pip install -r desktop/requirements.txt
python desktop/flower.py
```

Drag a petal to pull it off, drag empty space to turn, scroll to zoom, click the floor for a ripple. `Space` is wind, `M` changes the reflection, `R` starts again, `F` is full screen.

## How it evolved

Each step started with something that looked wrong. The old web versions still run, so you can open them and compare.

### In the browser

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

### A detour: the film

A web page can lean on soft shading. So the next one was a Python film with a harder rule: **only letters, no surfaces**. The petals hide what is behind them and draw nothing themselves. It also showed its own code running along the top, which turned out to be the worst part, and a film can't be touched. The idea stayed; the film didn't. [code](https://github.com/ThribhuwanR/ascii-flower/tree/073f7db)

<img src="history/images/film.jpg" alt="The film, with its code panel" width="300">

### On the desktop

**1. The film's rule, live.** [code](https://github.com/ThribhuwanR/ascii-flower/tree/d4f6807)
The same letters-only flower as a program you run and play with. In the wind, though, letters appeared out of thin air.

![Desktop version 1](history/images/desktop1.jpg)

**2. Letters come from the leaves.** [code](https://github.com/ThribhuwanR/ascii-flower/tree/77ff324)
They peel off the leaves, turn from green to pink, and a few tiny ones stay in the air after the wind drops.

![Desktop version 2](history/images/desktop2.jpg)

**3. A whole reflection.** [code](https://github.com/ThribhuwanR/ascii-flower/tree/a0be326)
The mirror image was cut short, and zooming drifted towards it. Now it's complete but dimmer, and zoom holds on to the bloom. Zoomed out, the letters still huddled in the middle.

![Desktop version 3](history/images/desktop3.jpg)

**4. Letters fill the view.** [code](https://github.com/ThribhuwanR/ascii-flower/tree/267dbfd)
The cloud stretched to fit whatever you could see. That gave away the trick: the same letters slid in and out with the zoom.

![Desktop version 4](history/images/desktop4.jpg)

**5. Every letter has its own place.** [code](https://github.com/ThribhuwanR/ascii-flower/tree/d34b0f2)
Zooming now moves only the camera. Letters you leave behind fade, and new ones appear. The camera moved up to look into the bloom.

![Desktop version 5](history/images/desktop5.jpg)

**6. Black water.** [code](https://github.com/ThribhuwanR/ascii-flower/tree/994adc3)
The floor became wet black glass. It sways, blurs with height, reflects the drifting letters, and ripples when a petal lands or you click. This is the current version.

![Desktop version 6](history/images/desktop6.jpg)

The same idea, taken further: [ascii-watch](https://github.com/ThribhuwanR/ascii-watch), a running mechanical watch.

## Credit

Inspired by [a reel by hamzaxjourney](https://www.instagram.com/reel/DhYMIaRut4v/). The code here is written from scratch, with help from Claude.

The film and the desktop version were inspired by [this reel](https://www.instagram.com/reel/DhaYlERuhDR/) and by [formflux.dev](https://www.instagram.com/reel/DhYUXqHI1-b/). The letters are drawn from JetBrains Mono and Noto Sans, both under the Open Font License; the licences are in `history/film/fonts`.
