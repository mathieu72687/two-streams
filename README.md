<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/hero-dark.svg">
  <img src="docs/img/hero-light.svg" width="100%" alt="two-streams. One camera, two streams. Large 2560 by 1440 frames go straight to a disk and are never decoded. Small 640 by 360 frames go to an eye, which looks at each one.">
</picture>

# two-streams

An old small computer was decoding full-size camera video only to shrink it for an object detector that wants a small
picture. Most cameras already send a small one. `two-streams` reads a [Frigate](https://frigate.video) config, finds the
cameras that waste this work, and prints what to change. It never writes to a file or to a server.

## Four kinds of numbers

| | |
|---|---|
| **Measured on a real installation**, before this code existed | GPU load from about 45 % to between 3 and 35 %, total CPU from about 36 % to about 28 % |
| **Measured by this repository** | on one arm64 laptop, decoding and shrinking the small stream costs 17 times less processor time than the large one ([chart](#what-it-costs)) |
| **Only estimated** | the "decoded pixels per second" the tool prints: width × height × frame rate, nothing more |
| **Not tested** | the tool on a real installation. It was written afterwards, its 71 tests use invented configs, and no Frigate was run |

The first line needs care. Only some of the cameras were moved to their second stream, and several other settings
changed in the same session, so the streams don't explain every point. The readings were short. The 3 % is a single
one.

## What it costs

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/cost-dark.svg">
  <img src="docs/img/cost-light.svg" width="100%" alt="Processor time per second of video. One stream for both jobs: 80.0 ms. Two streams: 4.9 ms. Recording is only 0.25 ms of each, because it copies the bytes without decoding them.">
</picture>

<sub>From `python3 bench/bench.py --save`: a test pattern made by ffmpeg, H.264, 2560 × 1440 at 25 frames per second and
640 × 360 at 10. Software decoding, one thread, median of 7 runs, start-up time removed. Your machine will give other
numbers, and a GPU very different ones.</sub>

- **Recording is almost free.** The compressed bytes are copied to the disk and nobody opens them.
- **Looking is not.** Video frames are stored as differences from each other, so the decoder has to rebuild all of them,
  at full size, even if the detector keeps 5 a second.
- **Counting pixels exaggerates.** It predicts 40 times less work here, and the measurement says 17. The estimate is good
  for ranking cameras, not for promising a load.

## The hard part: a mask that moves

Moving the detector to the small stream changes the size of its picture. Older configs, and
[an example in Frigate's own guide](https://docs.frigate.video/guides/getting_started), write masks in pixels, and those
pixels belong to one size:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/mask-dark.svg">
  <img src="docs/img/mask-light.svg" width="100%" alt="A mask drawn over a tree covers 13 % of a 1280 by 720 picture. With the same numbers at 640 by 360 it covers 50 % and hides the walker too. Written as fractions, it covers the tree again, 13 %.">
</picture>

<sub>The mask of `cam_a` in [`examples/frigate.yml`](examples/frigate.yml), converted by
[`twostreams/pixels.py`](twostreams/pixels.py). The three pictures are at the same scale. Drawn by
[`docs/img/draw.py`](docs/img/draw.py).</sub>

The config is still valid, so nothing warns you: movement in half of the picture simply stops waking the detector. So the tool converts masks, zones and
object areas to fractions, using the **old** size. If a mask already goes outside the picture, it was drawn for another
size: the tool says so and doesn't guess.

## Try it

Python 3.10 or later. The example cameras are invented.

```console
$ pip install -e ".[test]"
$ two-streams examples/frigate.yml --streams examples/streams.yml
cam_a
  main    the detector decodes the main stream
  pixels  motion.mask.tree.coordinates is in pixels: right only for 1280x720
  decoded 92.2 -> 2.3 million pixels per second (estimate)

cam_b
  ratio   detect is 1280x720 but its stream is 2048x1536: the detector sees a distorted picture
  main    the detector decodes the main stream
  pixels  objects.filters.person.min_area is in pixels: right only for 1280x720
  decoded 62.9 -> 4.8 million pixels per second (estimate)
...
$ pytest
$ python3 bench/bench.py      # about 20 seconds, needs ffmpeg with libx264
```

After that comes the proposed change, as YAML to merge by hand. One test applies it to the examples and checks that the
tool then finds nothing.

A Frigate config doesn't say how large each stream is, so you write that in a second file, like
[`examples/streams.yml`](examples/streams.yml). The camera's settings page has the numbers, and so does
`ffprobe -v error -select_streams v:0 -show_entries stream=width,height,avg_frame_rate <address>`. Without that file the
tool still finds shared streams and pixel masks. It returns 0 if all is well, 1 if it found something, 2 if it can't
read a file.

## What it looks for

| Finding | How it is decided |
|---|---|
| `main` | the input with the `detect` role opens the stream that is recorded, even through another address: Frigate's local restream is followed back to the camera |
| `ratio` | `detect.width` / `detect.height` is more than 3 % away from the shape of the stream |
| `pixels` | a mask or zone has a number above 1, or `min_area` / `max_area` is a number of pixels |
| `config` | no `detect` input, half a detect size, a polygon that can't be read |

## Code

| Path | Role |
|---|---|
| `twostreams/config.py` | reads the two files, follows restreams, hides passwords |
| `twostreams/pixels.py` | finds pixel coordinates and converts them |
| `twostreams/check.py` | decides what is wrong and what to propose |
| `bench/bench.py` | makes its own video, then measures |

**Stack:** Python · PyYAML · ffmpeg · `pytest` on GitHub Actions

## Known weak points

- **A small picture has less detail.** If a camera must recognise something far away, keep the main stream, or use a
  middle one if the camera has it. The tool doesn't know what you need to see.
- The two streams of a camera may not show exactly the same view. Compare them before trusting a mask.
- It only knows what the config says. Video that go2rtc converts, or hardware decoding settings, are not looked at.
- The benchmark uses a drawn pattern with noise, not a real scene, and doesn't measure a GPU.
- Setting names were checked against Frigate's documentation, not against a running version.

Personal project, not affiliated with Frigate. MIT licence.
