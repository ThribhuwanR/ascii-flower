# The film

A 20.6 second vertical video of the flower, made only of letters. No solid surfaces: the petals hide what is behind them and draw nothing themselves.

- `flower.py` is the choreography, and it is also the code you see on screen. For every frame the film runs those lines and prints the values they produced.
- `render.py` is the camera, the lamp and the letter printing. It runs on the processor, no graphics card needed.
- `letters.py` splits 27 languages into letters without breaking joined scripts.

```
pip install -r requirements.txt
python render.py            # the whole film, needs ffmpeg
python render.py 10.3       # one frame, as a PNG
```

Change `WORDS` in `letters.py` to build it from something else. Fonts are Noto Sans and JetBrains Mono, both under the Open Font License.

The idea of showing the code beside the object comes from [formflux.dev](https://www.instagram.com/reel/DhYUXqHI1-b/). Made with help from Claude.
