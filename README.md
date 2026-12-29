# two-streams

A small Python tool for security cameras recorded by [Frigate](https://frigate.video). It reads the Frigate
configuration and finds the cameras whose person detector is decoding full-size video when a small one would do.

<picture>
  <source media="(prefers-reduced-motion: reduce) and (prefers-color-scheme: dark)" srcset="docs/img/device-dark-still.webp">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/img/device-light-still.webp">
  <source type="image/avif" media="(prefers-color-scheme: dark)" srcset="docs/img/device-dark.avif">
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/device-dark.webp">
  <source type="image/avif" srcset="docs/img/device-light.avif">
  <img src="docs/img/device-light.webp" width="100%" alt="3D animation. A security camera on a brick wall sends video to a small open computer with a hard disk, a processor under a fan, and a monitor. First, every large 2560 by 1440 frame goes to the disk and also to the detector, which shrinks it. The processor glows orange and the monitor shows 80.0 ms of processor time per second of video. Then the large frames go to the disk only, small 640 by 360 frames go to the detector, the fan slows down and the monitor shows 4.9 ms. A person is still found in the picture.">
</picture>

<sub>Slowed down, with the two frame sizes to scale. The scene is drawn. The two times come from this repository's
benchmark, run on a laptop with a test pattern, not from a computer like this one.</sub>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/stack-dark.svg">
  <img src="docs/img/stack-light.svg" width="100%" alt="Main tools: Frigate, Python, FFmpeg, YAML">
</picture>

## Where the work goes

Frigate does two jobs with each camera. It records the video, and it looks for people or objects in it. Recording is
cheap because the compressed bytes are copied to the disk as they are. Looking means decoding, and since most video frames
only store what changed since another frame, the decoder has to rebuild all of them, even if the detector keeps 5 a second.

Most cameras can send a second, smaller stream at the same time. If the detector isn't told to use it, the computer
decodes the large picture and then throws most of it away.

I look after an installation where an old small computer was doing this. Some of its cameras were moved to their small
stream. The tool came afterwards, to find the same mistake from the configuration alone.

## What it tells you

For each camera, the tool checks which stream the detector really opens, even when the address goes through Frigate's
local relay. It also notices a detection size that distorts the picture. Then it prints the lines to change, and you merge
them by hand: it never writes to a file or connects to anything.

One detail is easy to miss. Older configurations write masks (the areas to ignore) in pixels. Give the detector a smaller
picture, and the same numbers cover a different area:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/mask-dark.svg">
  <img src="docs/img/mask-light.svg" width="100%" alt="A mask drawn over a tree covers 13 % of a 1280 by 720 picture. With the same numbers at 640 by 360 it covers 50 % and hides the walker too. Written as fractions, it covers the tree again, 13 %.">
</picture>

Frigate still accepts the file, so half the picture would quietly stop waking the detector. The tool rewrites
masks, zones and object areas as fractions of the old size. When a mask already sticks out of the picture, it asks you to
draw it again.

## Try it

You need Python 3.10 or later. The cameras in the example are invented.

```console
$ pip install -e ".[test]"
$ two-streams examples/frigate.yml --streams examples/streams.yml
cam_a
  main    the detector decodes the main stream
  pixels  motion.mask.tree.coordinates is in pixels: right only for 1280x720
  decoded 92.2 -> 2.3 million pixels per second (estimate)
...
$ pytest
$ python3 bench/bench.py      # the measurement, needs ffmpeg with libx264
```

A Frigate configuration doesn't say how large each stream is, so you list the sizes in a second file like
[`examples/streams.yml`](examples/streams.yml). They're on the camera's settings page.

## How much it saves

In the benchmark, one second of video costs 80.0 ms of processor time with one stream and 4.9 ms with two. That is software
decoding of H.264 on one thread. The pixel count alone would predict 40 times less decoding work; I measured 17, so use the
tool's estimate to rank cameras, not to promise a load.

On the real installation, the GPU went from about 45 % to between 3 and 35 %, and the processor from about 36 % to about
28 %. Those were short readings, and several other settings changed at the same time, so I can't say how much came from the
streams.

## Limits

- The tool has never run on a real installation. Its tests use invented configurations, and the setting names come from
  Frigate's documentation.
- A small picture has less detail. If a camera must recognise something far away, keep the large stream.
- The two streams may not show exactly the same view, so look at both before trusting a mask.
- The benchmark doesn't measure a GPU, and the tool ignores hardware decoding settings.

This is a personal project, not affiliated with Frigate. MIT licence.
