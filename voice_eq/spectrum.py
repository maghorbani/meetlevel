"""Live input/output spectrum via GStreamer (Pulse/PipeWire taps)."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

BANDS = 40

try:
    import gi

    gi.require_version("Gst", "1.0")
    gi.require_version("GLib", "2.0")
    from gi.repository import GLib, Gst  # noqa: E402

    Gst.init(None)
    GST_OK = Gst.ElementFactory.find("spectrum") is not None
except (ValueError, ImportError):
    Gst = None  # type: ignore[assignment]
    GLib = None  # type: ignore[assignment]
    GST_OK = False

_MAG_RE = re.compile(r"magnitude=\(float\)\{([^}]+)\}")


def _parse_magnitude(struct: Any) -> list[float]:
    """Extract band magnitudes from a GStreamer spectrum message.

    PyGObject cannot convert GstValueList to Python, so we parse the
    structure string (``magnitude=(float){ ... }``) instead.
    """
    try:
        raw = struct.to_string()
    except Exception:  # noqa: BLE001
        return []
    match = _MAG_RE.search(raw)
    if not match:
        return []
    out: list[float] = []
    for part in match.group(1).split(","):
        part = part.strip()
        if part:
            try:
                out.append(float(part))
            except ValueError:
                continue
    return out


class SpectrumTap:
    """Capture a Pulse/PipeWire source and emit spectrum + RMS callbacks on the GTK loop."""

    def __init__(
        self,
        on_spectrum: Callable[[list[float], float], None],
        *,
        pulse_device: str | None = None,
        pipewire_target: str | None = None,
        client_name: str = "MeetLevel Meter",
    ) -> None:
        self._on_spectrum = on_spectrum
        self._pulse_device = pulse_device
        self._pipewire_target = pipewire_target
        self._client_name = client_name
        self._pipeline: Any = None
        self._deliver_scheduled = False
        self._pending: tuple[list[float], float] | None = None

    def start(self) -> bool:
        self.stop()
        if not GST_OK or Gst is None:
            return False
        pipeline = None
        for desc in self._candidates():
            try:
                pipeline = Gst.parse_launch(desc)
                break
            except Exception:  # noqa: BLE001
                pipeline = None
        if pipeline is None:
            return False
        bus = pipeline.get_bus()
        bus.add_signal_watch()
        bus.connect("message", self._on_message)
        pipeline.set_state(Gst.State.PLAYING)
        self._pipeline = pipeline
        return True

    def _candidates(self) -> list[str]:
        tail = (
            "audioconvert ! audioresample ! "
            "audio/x-raw,rate=48000,channels=1 ! "
            f"spectrum name=spec bands={BANDS} interval=40000000 "
            "threshold=-90 post-messages=true ! "
            "fakesink sync=false"
        )
        out: list[str] = []
        if self._pulse_device:
            out.append(
                f'pulsesrc device="{self._pulse_device}" '
                f'client-name="{self._client_name}" ! {tail}'
            )
        if self._pipewire_target:
            out.append(
                f'pipewiresrc target-object="{self._pipewire_target}" '
                f'client-name="{self._client_name}" ! {tail}'
            )
        return out

    def stop(self) -> None:
        if self._pipeline is None or Gst is None:
            return
        bus = self._pipeline.get_bus()
        try:
            bus.remove_signal_watch()
        except Exception:  # noqa: BLE001
            pass
        self._pipeline.set_state(Gst.State.NULL)
        self._pipeline = None

    def _on_message(self, _bus, message) -> None:
        if Gst is None or message.type != Gst.MessageType.ELEMENT:
            return
        struct = message.get_structure()
        if struct is None or struct.get_name() != "spectrum":
            return
        mags = _parse_magnitude(struct)
        if not mags:
            return
        speech = mags[len(mags) // 6 : len(mags) * 4 // 5] or mags
        rms = sum(speech) / len(speech)
        if GLib is not None:
            self._pending = (mags, rms)
            if not self._deliver_scheduled:
                self._deliver_scheduled = True
                GLib.idle_add(self._flush_deliver)
        else:
            self._on_spectrum(mags, rms)

    def _flush_deliver(self) -> bool:
        self._deliver_scheduled = False
        if self._pending is not None:
            mags, rms = self._pending
            self._pending = None
            self._on_spectrum(mags, rms)
        return False
