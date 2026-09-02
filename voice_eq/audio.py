"""PipeWire filter-chain + Pulse (pipewire-pulse) routing for MeetLevel."""

from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

import pulsectl

from . import i18n
from .presets import Preset
from .range_map import (
    DEFAULT_CEIL_DB,
    DEFAULT_FLOOR_DB,
    PRESET_RANGES,
    clamp_range,
    preset_from_output_range,
)

SINK_NAME = "meetlevel_sink"

MEETING_PATTERNS = [
    r"zoom",
    r"teams",
    r"discord",
    r"skype",
    r"webex",
    r"slack",
    r"telegram",
    r"element",
    r"signal",
    r"whatsapp",
    r"chrome",
    r"chromium",
    r"firefox",
    r"brave",
    r"msedge",
    r"\bedge\b",
    r"meet",
    r"whereby",
    r"jitsi",
]

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_PATH = PROJECT_ROOT / "config" / "filter-chain.conf.template"
RUNTIME_DIR = Path.home() / ".cache" / "meetlevel"
CONFIG_PATH = RUNTIME_DIR / "filter-chain.conf"
PID_PATH = RUNTIME_DIR / "filter-chain.pid"
LOG_PATH = RUNTIME_DIR / "filter-chain.log"
STATE_PATH = RUNTIME_DIR / "state.json"
DEFAULT_VAD_THRESHOLD = 50.0

RNNOISE_PLUGIN_NAME = "librnnoise_ladspa.so"


def find_rnnoise_plugin() -> Path | None:
    """Locate librnnoise_ladspa.so (user install, package, vendor, system LADSPA)."""
    candidates = [
        Path(os.environ["MEETLEVEL_RNNOISE"]) if os.environ.get("MEETLEVEL_RNNOISE") else None,
        Path.home() / ".local/share/meetlevel/ladspa" / RNNOISE_PLUGIN_NAME,
        Path("/usr/lib/meetlevel/ladspa") / RNNOISE_PLUGIN_NAME,
        PROJECT_ROOT / "vendor" / "ladspa" / RNNOISE_PLUGIN_NAME,
        Path("/usr/lib/ladspa") / RNNOISE_PLUGIN_NAME,
        Path("/usr/lib64/ladspa") / RNNOISE_PLUGIN_NAME,
    ]
    for path in candidates:
        if path is not None and path.is_file():
            return path
    return None


def _rnnoise_plugin_name() -> str:
    """LADSPA library name for PipeWire (not a filesystem path)."""
    return Path(RNNOISE_PLUGIN_NAME).stem


def _ladspa_search_path() -> str | None:
    """LADSPA_PATH entries needed for the RNNoise plugin and system SWH plugins."""
    plugin = find_rnnoise_plugin()
    if plugin is None:
        return None
    dirs: list[str] = [str(plugin.parent)]
    for system_dir in ("/usr/lib/ladspa", "/usr/lib64/ladspa"):
        if Path(system_dir).is_dir() and system_dir not in dirs:
            dirs.append(system_dir)
    existing = os.environ.get("LADSPA_PATH", "")
    for part in existing.split(":"):
        if part and part not in dirs:
            dirs.append(part)
    return ":".join(dirs)


@dataclass
class SinkInput:
    index: int
    name: str
    application: str
    sink: str

    @property
    def is_meeting(self) -> bool:
        blob = f"{self.name} {self.application}".lower()
        return any(re.search(p, blob) for p in MEETING_PATTERNS)

    @property
    def routed(self) -> bool:
        return self.sink == SINK_NAME


class AudioEngine:
    def __init__(self) -> None:
        RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
        self._proc: subprocess.Popen | None = None
        state = self._load_state()
        self._preset_key = state.get("preset", "medium")
        self._auto_route = bool(state.get("auto_route", True))
        self._locale = i18n.init_locale(state.get("locale"))
        floor = float(state.get("range_floor", DEFAULT_FLOOR_DB))
        ceil = float(state.get("range_ceil", DEFAULT_CEIL_DB))
        if self._preset_key in PRESET_RANGES and "range_floor" not in state:
            floor, ceil = PRESET_RANGES[self._preset_key]
        self._range_floor, self._range_ceil = clamp_range(floor, ceil)
        # Denoise defaults on when the RNNoise plugin is available.
        self._denoise = bool(state.get("denoise", True))
        self._vad_threshold = float(state.get("vad_threshold", DEFAULT_VAD_THRESHOLD))
        self._restore_map: dict[int, str] = {}
        self._adopt_existing_pid()

    def _filter_pids(self) -> set[int]:
        pids: set[int] = set()
        if self._proc is not None and self._proc.poll() is None:
            pids.add(self._proc.pid)
        if PID_PATH.exists():
            try:
                pids.add(int(PID_PATH.read_text().strip()))
            except ValueError:
                PID_PATH.unlink(missing_ok=True)
        cfg = str(CONFIG_PATH)
        try:
            out = subprocess.check_output(
                ["pgrep", "-f", f"pipewire -c {cfg}"],
                text=True,
                stderr=subprocess.DEVNULL,
            )
            for line in out.splitlines():
                line = line.strip()
                if line.isdigit():
                    pids.add(int(line))
        except (subprocess.CalledProcessError, OSError):
            pass
        return pids

    def _load_state(self) -> dict:
        if STATE_PATH.exists():
            try:
                return json.loads(STATE_PATH.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                return {}
        return {}

    def _save_state(self) -> None:
        STATE_PATH.write_text(
            json.dumps(
                {
                    "preset": self._preset_key,
                    "auto_route": self._auto_route,
                    "locale": self._locale,
                    "range_floor": self._range_floor,
                    "range_ceil": self._range_ceil,
                    "denoise": self._denoise,
                    "vad_threshold": self._vad_threshold,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    @property
    def locale(self) -> str:
        return self._locale

    def set_locale(self, locale: str) -> None:
        if locale not in i18n.SUPPORTED_LOCALES:
            locale = i18n.DEFAULT_LOCALE
        self._locale = locale
        i18n.set_locale(locale)
        self._save_state()

    @property
    def preset_key(self) -> str:
        return self._preset_key

    @property
    def range_floor(self) -> float:
        return self._range_floor

    @property
    def range_ceil(self) -> float:
        return self._range_ceil

    def output_preset(self):
        return preset_from_output_range(self._range_floor, self._range_ceil)

    @property
    def auto_route(self) -> bool:
        return self._auto_route

    @auto_route.setter
    def auto_route(self, value: bool) -> None:
        self._auto_route = bool(value)
        self._save_state()

    @property
    def denoise(self) -> bool:
        return self._denoise

    @property
    def denoise_available(self) -> bool:
        return find_rnnoise_plugin() is not None

    @property
    def vad_threshold(self) -> float:
        return self._vad_threshold

    def set_denoise(self, enabled: bool, *, restart: bool = True) -> None:
        self._denoise = bool(enabled)
        self._save_state()
        if restart and self.is_running():
            routed = [s.index for s in self.list_sink_inputs() if s.routed]
            self.start()
            for idx in routed:
                try:
                    self.route_to_equalizer(idx)
                except Exception:  # noqa: BLE001
                    pass

    @staticmethod
    def missing_dependencies() -> list[str]:
        missing: list[str] = []
        if subprocess.call(["which", "pipewire"], stdout=subprocess.DEVNULL) != 0:
            missing.append("pipewire")
        if not Path("/usr/lib/ladspa/sc4_1882.so").exists():
            missing.append("swh-plugins (sudo apt install swh-plugins)")
        if not Path("/usr/lib/ladspa/amp_1181.so").exists():
            missing.append("swh-plugins (amp)")
        if not Path("/usr/lib/ladspa/fast_lookahead_limiter_1913.so").exists():
            missing.append("swh-plugins limiter plugin")
        try:
            with pulsectl.Pulse("voice-eq-depcheck"):
                pass
        except Exception as exc:  # noqa: BLE001
            missing.append(f"pipewire-pulse / libpulse ({exc})")
        return missing

    def is_running(self) -> bool:
        if self._proc is not None and self._proc.poll() is None:
            return True
        for pid in self._filter_pids():
            try:
                os.kill(pid, 0)
                return self._sink_exists()
            except OSError:
                continue
        PID_PATH.unlink(missing_ok=True)
        return self._sink_exists()

    def _sink_exists(self) -> bool:
        try:
            with pulsectl.Pulse("voice-eq-sinkcheck") as pulse:
                return any(s.name == SINK_NAME for s in pulse.sink_list())
        except Exception:  # noqa: BLE001
            return False

    def _write_config(self, preset: Preset) -> None:
        template = TEMPLATE_PATH.read_text(encoding="utf-8")
        plugin = find_rnnoise_plugin()
        use_denoise = self._denoise and plugin is not None
        if use_denoise:
            denoise_node = f"""                    {{
                        type   = ladspa
                        name   = rnnoise
                        plugin = "{_rnnoise_plugin_name()}"
                        label  = noise_suppressor_stereo
                        control = {{
                            "VAD Threshold (%)" = {self._vad_threshold}
                            "VAD Grace Period (ms)" = 200
                            "Retroactive VAD Grace (ms)" = 0
                        }}
                    }}"""
            denoise_links = """                    { output = "rnnoise:Output (L)" input = "ampL:Input" }
                    { output = "rnnoise:Output (R)" input = "ampR:Input" }"""
            graph_inputs = '"rnnoise:Input (L)" "rnnoise:Input (R)"'
        else:
            denoise_node = ""
            denoise_links = ""
            graph_inputs = '"ampL:Input" "ampR:Input"'

        filled = (
            template.replace("{{PREAMP_DB}}", f"{preset.preamp_db}")
            .replace("{{RMS_PEAK}}", f"{preset.rms_peak}")
            .replace("{{ATTACK_MS}}", f"{preset.attack_ms}")
            .replace("{{RELEASE_MS}}", f"{preset.release_ms}")
            .replace("{{THRESHOLD_DB}}", f"{preset.threshold_db}")
            .replace("{{RATIO}}", f"{preset.ratio}")
            .replace("{{KNEE_DB}}", f"{preset.knee_db}")
            .replace("{{MAKEUP_DB}}", f"{preset.makeup_db}")
            .replace("{{LIMIT_DB}}", f"{preset.limit_db}")
            .replace("{{DENOISE_NODE}}", denoise_node)
            .replace("{{DENOISE_LINKS}}", denoise_links)
            .replace("{{GRAPH_INPUTS}}", graph_inputs)
        )
        CONFIG_PATH.write_text(filled, encoding="utf-8")

    def _adopt_existing_pid(self) -> None:
        if self._proc is not None:
            return
        if not PID_PATH.exists():
            return
        try:
            pid = int(PID_PATH.read_text().strip())
            os.kill(pid, 0)
        except (OSError, ValueError):
            PID_PATH.unlink(missing_ok=True)

    def start(self, preset_key: str | None = None) -> None:
        missing = self.missing_dependencies()
        if missing:
            raise RuntimeError(
                i18n.t("error_missing_deps", items="\n- ".join(missing))
            )

        if preset_key:
            self._preset_key = preset_key
            if preset_key in PRESET_RANGES:
                self._range_floor, self._range_ceil = PRESET_RANGES[preset_key]
            self._save_state()

        if self.is_running():
            self.stop(restore_streams=False)

        preset = self.output_preset()
        self._write_config(preset)

        env = os.environ.copy()
        ladspa_path = _ladspa_search_path()
        if ladspa_path and self._denoise and find_rnnoise_plugin() is not None:
            env["LADSPA_PATH"] = ladspa_path

        log_f = open(LOG_PATH, "w", encoding="utf-8")
        self._proc = subprocess.Popen(
            ["pipewire", "-c", str(CONFIG_PATH)],
            stdout=log_f,
            stderr=subprocess.STDOUT,
            start_new_session=True,
            env=env,
        )
        PID_PATH.write_text(str(self._proc.pid), encoding="utf-8")

        for _ in range(50):
            if self._sink_exists():
                return
            if self._proc.poll() is not None:
                raise RuntimeError(
                    i18n.t(
                        "error_filter_start",
                        log=LOG_PATH.read_text(encoding="utf-8")[-2000:],
                    )
                )
            time.sleep(0.1)

        raise RuntimeError(
            i18n.t(
                "error_sink_create",
                log=LOG_PATH.read_text(encoding="utf-8")[-2000:],
            )
        )

    def stop(self, restore_streams: bool = True) -> bool:
        """Stop the filter chain. Returns True when the virtual sink is gone."""
        if restore_streams:
            try:
                self.restore_all()
            except Exception:  # noqa: BLE001
                pass

        pids = self._filter_pids()
        for pid in pids:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass

        deadline = time.time() + 2.5
        while time.time() < deadline and pids:
            alive = set()
            for pid in pids:
                try:
                    os.kill(pid, 0)
                    alive.add(pid)
                except OSError:
                    pass
            pids = alive
            if pids:
                time.sleep(0.05)

        for pid in pids:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass

        self._proc = None
        PID_PATH.unlink(missing_ok=True)

        deadline = time.time() + 2.5
        while time.time() < deadline and self._sink_exists():
            time.sleep(0.1)

        return not self._sink_exists()

    def apply_preset(self, preset_key: str) -> None:
        was = self.is_running()
        routed_apps: list[int] = []
        if was:
            routed_apps = [s.index for s in self.list_sink_inputs() if s.routed]
        self._preset_key = preset_key
        if preset_key in PRESET_RANGES:
            self._range_floor, self._range_ceil = PRESET_RANGES[preset_key]
        self._save_state()
        if was:
            self.start()
            for idx in routed_apps:
                try:
                    self.route_to_equalizer(idx)
                except Exception:  # noqa: BLE001
                    pass

    def apply_output_range(self, floor_db: float, ceil_db: float) -> None:
        self._range_floor, self._range_ceil = clamp_range(floor_db, ceil_db)
        self._preset_key = "custom"
        self._save_state()
        if not self.is_running():
            return
        routed_apps = [s.index for s in self.list_sink_inputs() if s.routed]
        self.start()
        for idx in routed_apps:
            try:
                self.route_to_equalizer(idx)
            except Exception:  # noqa: BLE001
                pass

    @staticmethod
    def _is_own_stream(proplist: dict) -> bool:
        """Skip the filter-chain's own playback into the hardware sink."""
        node = (proplist.get("node.name") or "").lower()
        media = (proplist.get("media.name") or "").lower()
        app = (proplist.get("application.name") or "").lower()
        desc = (proplist.get("node.description") or "").lower()
        blob = f"{node} {media} {app} {desc}"
        return (
            "meetlevel" in blob
            or media == "meetlevel"
            or app == "meetlevel"
        )

    def list_sink_inputs(self) -> list[SinkInput]:
        results: list[SinkInput] = []
        with pulsectl.Pulse("voice-eq-list") as pulse:
            sinks = {s.index: s.name for s in pulse.sink_list()}
            for item in pulse.sink_input_list():
                if self._is_own_stream(item.proplist):
                    continue
                app = (
                    item.proplist.get("application.name")
                    or item.proplist.get("application.process.binary")
                    or f"Stream {item.index}"
                )
                media = item.proplist.get("media.name") or ""
                display = app if not media or media == app else f"{app} — {media}"
                results.append(
                    SinkInput(
                        index=item.index,
                        name=display,
                        application=app,
                        sink=sinks.get(item.sink, str(item.sink)),
                    )
                )
        return results

    def default_sink_name(self) -> str:
        with pulsectl.Pulse("voice-eq-default") as pulse:
            return pulse.server_info().default_sink_name or ""

    def _resolve_sink_index(self, pulse: pulsectl.Pulse, name: str) -> int | None:
        for sink in pulse.sink_list():
            if sink.name == name:
                return sink.index
        return None

    def route_to_equalizer(self, sink_input_index: int) -> None:
        if not self.is_running():
            raise RuntimeError(i18n.t("error_turn_on_first"))
        with pulsectl.Pulse("voice-eq-route") as pulse:
            eq_idx = self._resolve_sink_index(pulse, SINK_NAME)
            if eq_idx is None:
                raise RuntimeError(i18n.t("error_sink_not_found"))
            for item in pulse.sink_input_list():
                if item.index == sink_input_index:
                    sinks = {s.index: s.name for s in pulse.sink_list()}
                    current = sinks.get(item.sink, "")
                    if current != SINK_NAME:
                        self._restore_map[sink_input_index] = current
                    break
            pulse.sink_input_move(sink_input_index, eq_idx)

    def route_to_default(self, sink_input_index: int) -> None:
        with pulsectl.Pulse("voice-eq-unroute") as pulse:
            target_name = self._restore_map.pop(sink_input_index, None)
            if not target_name or target_name == SINK_NAME:
                target_name = pulse.server_info().default_sink_name
            if not target_name or target_name == SINK_NAME:
                for sink in pulse.sink_list():
                    if sink.name != SINK_NAME:
                        target_name = sink.name
                        break
            if not target_name:
                return
            target_idx = self._resolve_sink_index(pulse, target_name)
            if target_idx is None:
                return
            try:
                pulse.sink_input_move(sink_input_index, target_idx)
            except pulsectl.PulseOperationFailed:
                pass

    def restore_all(self) -> None:
        for item in self.list_sink_inputs():
            if item.routed:
                self.route_to_default(item.index)

    def auto_route_meetings(self) -> int:
        if not self.is_running() or not self._auto_route:
            return 0
        moved = 0
        for item in self.list_sink_inputs():
            if item.is_meeting and not item.routed:
                try:
                    self.route_to_equalizer(item.index)
                    moved += 1
                except Exception:  # noqa: BLE001
                    pass
        return moved

    def equalizer_sink_name(self) -> str:
        return SINK_NAME
