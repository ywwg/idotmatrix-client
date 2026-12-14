# iDotMatrix Christmas

An advent-calendar Christmas scene for 64x64 iDotMatrix LED displays. Dec 1 starts calm: a few small flakes, a bare tree and two sleeping huskies. Every day adds a little more snow, wind and drift, more lights on the tree and more presents underneath, and the captions get more excited as the countdown runs down. Santa flies over on the 24th, and Christmas Day is the quiet morning after.

This is a fork of [idotmatrix-client](https://github.com/srsholmes/idotmatrix-client) focused on the Christmas scene. The full CLI, desktop app and mobile app are still here (see [iDotMatrix Client](#idotmatrix-client) below).

<img src="./docs/christmas-month.png" alt="Grid of 25 frames of the Christmas scene, one for each of Dec 1 to Dec 25, getting busier each day" width="600">

<img src="./docs/christmas-frame.jpg" alt="Photo of a 64x64 iDotMatrix display showing an earlier version of the scene: a Christmas tree with falling snow, MERRY CHRISTMAS across the top and 24 DAYS TO GO along the bottom" width="400">

## Christmas countdown

### Get it on your display

From a fresh clone (needs Rust and Python 3):

```bash
# 1. Build the CLI and install Pillow (used to write the GIF)
cd rust-cli && cargo build --release && cd ..
pip install pillow

# 2. Make today's GIF
python3 scripts/stream-christmas.py --gif xmas.gif

# 3. Find your display. This takes the first one the scan finds.
export IDOTMATRIX_ADDRESS=$(./rust-cli/target/release/idm --json scan --timeout 15000 \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["devices"][0]["address"])')
echo "$IDOTMATRIX_ADDRESS"    # e.g. IDM-2E8006; empty means no display was found

# 4. Upload it. The display plays it on its own, so you can disconnect.
./rust-cli/target/release/idm gif upload xmas.gif
```

If you have more than one display, run `./rust-cli/target/release/idm scan --timeout 15000` and set `IDOTMATRIX_ADDRESS` to the one you want.

### Every morning

The day's scene is baked into the GIF when it's made, so regenerate and upload it each day:

```bash
python3 scripts/stream-christmas.py --gif xmas.gif && ./rust-cli/target/release/idm gif upload xmas.gif
```

To stream it live instead and leave it running (it rolls over to the next day at midnight):

```bash
python3 scripts/stream-christmas.py | ./rust-cli/target/release/idm stream --batch 20
```

### Previewing other days

```bash
python3 scripts/stream-christmas.py --month-sheet month.png           # all of Dec 1-25 in one image
python3 scripts/stream-christmas.py --gif xmas.gif --date 2026-12-24  # Christmas Eve, with Santa
python3 scripts/stream-christmas.py --gif xmas.gif --date 2026-12-25  # Christmas Day: "IT'S TODAY!"
python3 scripts/stream-christmas.py --gif tree.gif --no-text          # plain tree, no captions
```

To retune the month (when lights start, when presents appear, when the dogs wake up), edit `MILESTONES` and `PRESENT_DAYS` near the top of `scripts/stream-christmas.py`. Run the tests with `python3 -m pytest scripts/tests`.

If the GIF won't play, it may be too big for the display's memory. Use a shorter loop: `--loop 64` halves the size and `--loop 32` quarters it, e.g. `--gif xmas.gif --loop 64`.

### Options

| Option | Default | Description |
|---|---|---|
| `--gif PATH` | | Write a looping GIF instead of streaming |
| `--loop 32\|64\|128` | `128` for `--gif`, `64` streaming | Frames per loop. 128 is the smoothest (about 84 KB on Dec 24, so a slower upload). 64 (8 fps) moves at the same speed in a smaller GIF. 32 (8 fps) is smallest and loops in 4 seconds, so everything moves twice as fast |
| `--fps N` | `16` with `--gif`, `8` with `--gif --loop 64` or `32`, `5` streaming | Frame rate. A streamed frame costs about 6 packets (~135ms); the heaviest costs 9 (~195ms), so going above 5 can make the stream lag |
| `--flakes N` | grows from 8 to 60 through December | Number of snowflakes |
| `--no-text` | | Plain tree with no captions |
| `--static-text` | | Captions keep one color (red title, green countdown) instead of flashing. Cheaper to stream |
| `--date YYYY-MM-DD` | today | Pretend it's another day (e.g. `2026-12-25` shows "IT'S TODAY!") |
| `--seconds N` / `--frames N` | forever | Stop streaming after N seconds / frames |
| `--png-dir DIR` | | Also save each frame as an upscaled PNG for previewing |
| `--month-sheet PATH` | | Write a PNG with one frame of each of Dec 1-25 and exit |

The GIFs in `examples/gifs/` show the plain tree with no captions, so they never go out of date. Upload them as-is.

## iDotMatrix Client

Control iDotMatrix programmable pixel art LED displays (16x16, 32x32, 64x64) over Bluetooth Low Energy.

Includes a **Rust CLI** for direct terminal use, a **Tauri desktop app** with a full GUI, and a **React Native app** for Android phones and tablets (see [Mobile App](#mobile-app-react-native)).

![iDotMatrix Client - Desktop app with 64x64 LED display](./docs/demo.jpg)

## Rust CLI

A standalone ~3MB binary with no runtime dependencies.

### Build

```bash
cd rust-cli
cargo build --release
# Binary at rust-cli/target/release/idm
```

### Quick Start

```bash
# Scan for nearby devices
idm scan

# Set device address for all commands
export IDOTMATRIX_ADDRESS=IDM-2E8006
# Or pass it explicitly: idm --address IDM-2E8006 <command>

# Upload an image (auto-resized, supports files and URLs)
idm image upload photo.jpg --size 64
idm image upload https://example.com/pic.jpg --size 32

# Preview resized image locally without uploading
idm image preview photo.jpg --size 64 --output preview.png

# Upload animated GIF
idm gif upload animation.gif --size 64

# Create animated carousel from multiple images
idm carousel upload img1.jpg img2.jpg img3.jpg --size 64 --delay 3000
```

### All Commands

**Screen**
```bash
idm screen on                    # Turn display on
idm screen off                   # Turn display off
idm screen brightness 80         # Set brightness (5-100%)
idm screen flip on               # Flip display 180 degrees
idm screen freeze                # Toggle freeze
```

**Display**
```bash
idm color ff0000                 # Fill screen with solid color
idm pixel 10 20 00ff00           # Set single pixel at (x, y)
idm effect --style 3 ff0000 00ff00 0000ff  # Visual effect with colors
idm speed 128                    # Set animation speed (0-255)
```

**Streaming** (stays connected, reads stdin, sends only changed pixels)
```bash
echo "px 10 20 00ff00 11 20 00ff00" | idm stream    # Text commands: px, fill, clear, frame, raw, sleep
python3 scripts/stream-flurry.py | idm stream        # Sparkles + bouncing comet demo
python3 scripts/stream-christmas.py | idm stream --batch 20   # Christmas tree + countdown, builds through December
./scripts/stream-video.sh clip.mp4 8                 # Video via ffmpeg (--rawvideo mode)
idm stream --batch 50 --delay-ms 20                  # Tune throughput: pixels per packet, delay
```

**Example GIFs** (in `examples/gifs/`, generated by `scripts/stream-christmas.py --gif`)
```bash
idm gif upload examples/gifs/christmas-tree.gif        # 64x64, 64-frame seamless loop
idm gif upload examples/gifs/christmas-tree-small.gif  # 32 frames, smaller upload
```

**Clock & Timers**
```bash
idm clock set --style 3 --color ff0000   # Set clock mode
idm clock set --12h --no-date            # 12-hour format, no date
idm clock sync                           # Sync device time
idm countdown start -m 5 -s 30          # Start countdown (5m 30s)
idm countdown pause                      # Pause countdown
idm chronograph start                    # Start stopwatch
idm chronograph pause                    # Pause stopwatch
idm scoreboard 42 17                     # Display scoreboard
idm time-indicator on                    # Toggle time indicator
```

**Text**
```bash
idm text "Hello World"                              # Scrolling text
idm text "Alert!" --mode 5 --color ff0000           # Blinking red text
idm text "Smooth" --mode 1 --speed 50 --font-size 24  # Custom scroll
```

Text modes: 0=replace, 1=marquee, 2=reversed, 3=rise, 4=lower, 5=blink, 6=fade, 7=tetris, 8=fill

**Settings**
```bash
idm password 1234                # Set device password
idm reset                        # Reset device to defaults
```

**Flags**
```bash
idm --json scan                  # JSON output (for programmatic use)
idm --verbose screen on          # Debug logging
```

### JSON Mode

Pass `--json` for machine-readable output. Used by the Tauri desktop app.

```bash
idm --json scan
# {"devices":[{"address":"IDM-2E8006","name":"IDM-2E8006","rssi":-57}]}

idm --json --address IDM-2E8006 color ff0000
# {"success":true,"message":"Color set to #ff0000"}

idm --json image preview photo.jpg --size 64
# {"preview":"R0lGODlh...","width":64,"height":64,"bytes":2797,"format":"gif"}
```

## Scripts

Helper scripts in `scripts/`. The stream scripts pipe into `idm stream`, which stays connected and sends only the pixels that change between frames. The examples assume `IDOTMATRIX_ADDRESS` is set (or add `-a IDM-XXXXXX`).

| Script | What it does | Needs |
|---|---|---|
| `build-sidecar.sh` | Builds the Rust CLI and copies it to `src-tauri/binaries/` for the desktop app | Rust |
| `stream-flurry.py` | Demo: random sparkles, then a bouncing rainbow comet | Python 3 |
| `stream-christmas.py` | Christmas tree with falling snow, twinkling lights, two huskies, "MERRY CHRISTMAS" and a countdown. Calm on Dec 1, a snowstorm with Santa on the 24th. Streams live or writes a looping GIF | Python 3 (Pillow for `--gif` / `--png-dir`) |
| `stream-video.sh` | Plays a video file by streaming frames through ffmpeg | ffmpeg |

### stream-flurry.py

```bash
python3 scripts/stream-flurry.py | idm stream
python3 scripts/stream-flurry.py --seconds 10 --fps 15 | idm stream --batch 20
```

Options: `--seconds` (length of each phase, default 20), `--fps` (default 10), `--size` (default 64).

### stream-christmas.py

See [Christmas countdown](#christmas-countdown) at the top of this README.

### stream-video.sh

```bash
./scripts/stream-video.sh VIDEO [FPS] [idm stream args...]
./scripts/stream-video.sh clip.mp4 8
```

ffmpeg reads the video in real time, letterboxes it to 64x64 (set `IDM_SIZE=32` for 32x32 displays) and pipes raw rgb24 frames to `idm stream --rawvideo`. Frames are dropped when Bluetooth can't keep up, and `idm` logs how many pixels and milliseconds each frame took. Video with a still camera and flat colours streams best. For a short clip, converting it to a GIF and running `idm gif upload` gives smoother playback.

### Tuning `idm stream`

- `--batch N` (1-250, default 50): max pixels per packet. Pixels of the same color are grouped into one packet (one color, then many X Y pairs). Concatenating separate single-pixel packets in one write does not work: the display only draws the first.
- `--delay-ms N` (default 20): pause after each write. Writes closer than about 20ms apart were dropped at random on a Linux/BlueZ test. Raise it if pixels go missing.
- `--no-diy`: don't switch the display into DIY drawing mode on connect.

## Desktop App (Tauri)

A native desktop GUI built with Tauri v2, React, and Tailwind CSS. The Rust CLI runs as a sidecar binary.

### Prerequisites

- [Bun](https://bun.sh)
- [Rust](https://rustup.rs) (1.88+)

### Setup

```bash
bun install

# Build the sidecar binary
./scripts/build-sidecar.sh
```

### Development

```bash
bun run tauri dev
```

### Build

```bash
bun run tauri build
# Output: macOS .dmg in src-tauri/target/release/bundle/
```

### Features

- Scan and connect to devices
- Screen controls (on/off, brightness, flip, freeze)
- Fullscreen color picker
- Image upload with pixelated preview at device resolution
- Animated GIF upload with preview
- Multi-image carousel with configurable delay
- Pixel art canvas editor (16x16, 32x32, 64x64 grids)
- Clock mode with style, color, and format options
- Countdown timer and stopwatch
- Scoreboard display
- Visual effects with multiple color stops
- Scrolling text with 9 animation modes
- Speed control
- Device reset and password management

## Mobile App (React Native)

Send pictures and GIFs to the display from an Android phone or tablet. It talks to the display directly over Bluetooth, with no account and no cloud. Only the optional GIF search goes online, to GIPHY. It lives in `mobile/`, its own Bun workspace, and shares no code with the desktop app.

| Create | Adjust and send | Slideshow |
|---|---|---|
| <img src="./docs/mobile/screenshots/create.png" alt="Create screen: Search GIFs, Photos, Files, Christmas countdown, Draw, Slideshow and recently sent pictures" width="240"> | <img src="./docs/mobile/screenshots/adjust.png" alt="Adjust screen: a rocket GIF previewed as LEDs, with fit and scaling options" width="240"> | <img src="./docs/mobile/screenshots/slideshow.png" alt="A saved slideshow called Kitchen, changing every 30 seconds" width="240"> |
| **Modes** | **Clock** | **Display settings** |
| <img src="./docs/mobile/screenshots/modes.png" alt="Modes screen: clock, effects, colour, countdown, stopwatch and scoreboard" width="240"> | <img src="./docs/mobile/screenshots/clock.png" alt="Clock screen: style, colour and date options" width="240"> | <img src="./docs/mobile/screenshots/display.png" alt="Display screen: power, brightness, panel size, flip, freeze and speed" width="240"> |

On a tablet, the preview and the controls sit side by side:

<img src="./docs/mobile/screenshots/draw.png" alt="Pixel editor with a robin, tools, colours and three animation frames" width="240">

<img src="./docs/mobile/screenshots/tablet-draw.png" alt="Pixel editor on a tablet, tools on the left and colours on the right" width="720">

<img src="./docs/mobile/screenshots/tablet-slideshow.png" alt="Slideshow on a tablet, preview on the left and settings on the right" width="720">

### What it does

- **Photos and Files**: pick a PNG, JPG or GIF, see it as LEDs, then fit, fill or crop it. Smooth or pixel-art scaling, brightness, contrast, saturation and dithering.
- **GIF search** (with your own free GIPHY key): GIFs and stickers, rated G. They go straight from GIPHY to the phone and aren't saved in the app, so they don't appear under Recent. A slideshow remembers which GIFs you picked and fetches them again after the app restarts.
- **Draw**: a pixel editor with pencil, eraser, fill, colour picker, mirror, undo and animation frames. One finger draws, two fingers zoom. Start empty or from a photo or GIF. Drawings are saved as you go and can be added to a slideshow.
- **Slideshows**: make several, name them, and change and send them again later. Each holds up to 12 pictures and GIFs with a delay from 5 seconds to 5 minutes. Sending one replaces everything saved in the display's 12 slots. If your display doesn't change pictures by itself, choose "One long GIF".
- **Christmas countdown**: today's tree and "N DAYS TO GO!". Send it again each day.
- **Modes**: clock, effects, colour, countdown, stopwatch and scoreboard.
- **Display**: power, brightness, panel size (16, 32 or 64), flip, freeze, speed, time and reset.
- **Virtual display**: try the app without any hardware.

Not built yet: scrolling text and the display password. So far it has been tested mostly on an Android emulator. Uploads and slideshow cycling have been confirmed on one real 64x64 display. The iOS project settings are there, but the app has never been built for iPhone.

### Build and install (Android)

There is no APK to download, and git ignores APK files. You build your own:

You need:

- [Bun](https://bun.sh)
- JDK 17, with `JAVA_HOME` pointing to it
- The Android SDK (it comes with [Android Studio](https://developer.android.com/studio)), with `ANDROID_HOME` pointing to it, for example `~/Library/Android/sdk` on a Mac
- A phone with USB debugging on, or an emulator

```bash
cd mobile
bun install

# Generate the Android project and build the APK
cd apps/mobile
bunx expo prebuild --platform android --no-install
cd android
./gradlew assembleRelease -PreactNativeArchitectures=arm64-v8a

# Install it on the connected phone
"$ANDROID_HOME/platform-tools/adb" install -r app/build/outputs/apk/release/app-release.apk
```

`arm64-v8a` suits almost every recent phone. Leave the `-P` option out to build for all of them, including Intel emulators. You can also copy the APK to the phone and open it there.

Then open the app, tap **No display yet** at the top, and allow Bluetooth. The display takes one connection at a time, so close the official iDotMatrix app first. If your panel isn't 64x64, set its size under **Display**.

The APK is signed with React Native's standard debug key, which is public. That is fine for your own devices, but use your own key before sharing builds with anyone.

### GIPHY key (optional)

Needed for GIF search only. Without a key the app hides the search box and everything else works.

1. Create a free key at [developers.giphy.com](https://developers.giphy.com/).
2. Put it in a new file, `mobile/apps/mobile/.env`, which git ignores:

   ```
   EXPO_PUBLIC_GIPHY_API_KEY=your_key_here
   ```

3. Build the APK again. The key is read at build time.

A new key allows 100 calls an hour. Each search, each tab change and each further page of results is one call.

The key ends up inside the APK, where anyone who has the file can read it. Don't share an APK built with your key.

### In-app updates (optional)

If you change the app often, it can update itself from your own computer instead of being installed by cable. Skip this if you don't need it: an app built with the steps above never looks for updates.

| File | What it does |
|---|---|
| `mobile/scripts/release-apk.sh` | Builds the APK with a version number higher than the last one, then puts it in `mobile/apps/server/data/` for the update server. `--no-publish` only builds it |
| `mobile/apps/server/server.ts` | A small server on port 8792 that offers the newest APK and nothing else |
| `mobile/apps/server/install-launchd.sh` | macOS: starts the server at login and keeps it running |

```bash
cd mobile
bun apps/server/server.ts        # leave this running, or use install-launchd.sh
./scripts/release-apk.sh         # in another terminal, for each new version
```

Install the first build by hand. After that the app checks when you open it and shows **Update ready** when there is a newer build. Android asks you to allow installs from the app the first time, and to confirm each update.

- `release-apk.sh` is written for macOS. It builds your computer's home network address (and Tailscale address, if you have one) into the APK. Set `IDM_UPDATE_URLS=http://192.168.1.20:8792` to choose the address yourself.
- Updates use plain HTTP and the public debug key, so only run the server on a network you trust. Don't publish these APKs, because they contain your addresses.

### Development

```bash
cd mobile
bun run test         # protocol, GIF and slideshow tests
bun run typecheck
bun fmt
```

`mobile/packages/core` holds the display protocol and the GIF code, ported from the Rust CLI. `mobile/apps/mobile` is the Expo app. The plan and the original designs are in `docs/mobile/`.

## Project Structure

```
rust-cli/           Rust CLI + sidecar binary
  src/
    cli/            Command definitions (clap)
    protocol/       BLE protocol encoding (pure functions)
    transport/      BLE transport layer (btleplug)
    imaging/        Image/GIF resize + quantization
    output.rs       JSON output types
src/                React frontend (Tauri app)
  components/
    layout/         Sidebar, Header, MainContent
    commands/       18 command panel components
    shared/         Reusable widgets
  hooks/            useDevice, useSidecar
  lib/              Sidecar wrapper, types, constants
src-tauri/          Tauri backend
mobile/             React Native app (own Bun workspace)
  apps/mobile/      Expo app
  apps/server/      Optional update server
  packages/core/    Display protocol, GIF and slideshow code
scripts/            Sidecar build + pixel streaming scripts (see Scripts)
examples/gifs/      Ready-to-upload example GIFs
```

## Credits

Protocol reverse-engineered by [derkalle4/python3-idotmatrix-client](https://github.com/derkalle4/python3-idotmatrix-client).
