# Local analysis workspace

This directory is for **local development only**. Generated waveforms, loudness reports, and test recordings are **gitignored** and must not be committed.

Use it to compare leveling presets offline, for example:

```bash
ffmpeg -i /path/to/your/test-video.mkv -vn -ac 1 analysis/ref.wav
```

Never add voice recordings or meeting audio to the repository.
