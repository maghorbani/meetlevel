# Usage guide

## Overview

MeetLevel creates a virtual audio sink. When you route an app's playback to that sink, audio is leveled before it reaches your speakers or headphones.

## Basic workflow

### 1. Turn on MeetLevel

Click **Turn on** in the app. Status should show that the filter is active between apps and your speakers.

You can confirm in a terminal:

```bash
wpctl status | grep -i meetlevel
```

You should see a sink named **MeetLevel**.

### 2. Play meeting or test audio

Open Zoom, Google Meet, Teams, Discord, a browser tab, VLC, or any app that plays audio you want leveled.

### 3. Route the stream

**Option A — Auto-connect (recommended)**

Enable **Auto-connect meeting/browser apps**. The app periodically moves matching streams to the MeetLevel sink.

**Option B — Manual connect**

In **Active audio outputs**, find your app's stream and click **Connect**.

### 4. Set the output loudness window

Use the horizontal **output loudness window** below the live spectra:

- Drag the **left / right handles** to set quiet and loud limits
- Drag the **middle grip** to shift the whole window
- Input loudness is compressed/limited into that window

Named presets (Soft → Max) snap the window to useful defaults.

Live **Input** and **Output** spectra appear when MeetLevel is on.

Enable **RNNoise before leveling** so fan/mic hiss is removed before quiet speech is boosted. Install the plugin with `./scripts/fetch-rnnoise.sh` if the toggle is disabled.

### 5. Turn off when done

Click **Turn off** to stop the filter and restore streams to your normal output device.

> **Note:** Closing the window leaves the filter running. Use **Turn off** for a full shutdown.

## Audio path

```
Application playback
        ↓
meetlevel_sink  (virtual sink)
        ↓
  Preamp (+10 … +24 dB depending on preset)
        ↓
  SC4 compressor
        ↓
  Fast lookahead limiter
        ↓
  Default hardware sink (speakers / headphones)
```

## Supported auto-route apps

Auto-connect matches stream names against patterns including:

- Zoom, Teams, Discord, Skype, Webex, Slack
- Chrome, Chromium, Firefox, Brave, Edge
- Telegram, Element, Signal, WhatsApp
- Jitsi, Meet, Whereby

If your app is not detected, use manual **Connect**.

## Tips

- **VLC / local files:** Connect the VLC stream manually; auto-connect may not match it.
- **Browser meetings:** Auto-connect usually works when the tab is playing audio.
- **System sounds:** Leave them disconnected unless you want notification sounds leveled too.
- **Latency:** The limiter adds a few milliseconds of delay; usually negligible for voice.

## Changing default output device

MeetLevel does not replace your system default sink. It inserts processing **before** your hardware output. Volume keys and system volume still control the final output.

## Logs and runtime files

| Path | Purpose |
|------|---------|
| `~/.cache/meetlevel/filter-chain.conf` | Generated PipeWire config |
| `~/.cache/meetlevel/filter-chain.log` | Filter process log |
| `~/.cache/meetlevel/filter-chain.pid` | Filter PID |
| `~/.cache/meetlevel/state.json` | Preset and auto-route preference |

## Offline preset testing

Developers can analyze presets locally using files in the `analysis/` directory (gitignored). See [analysis/README.md](../analysis/README.md).

Never commit personal recordings to the repository.
