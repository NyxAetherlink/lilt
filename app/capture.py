"""PipeWire capture with bounded, memory-only storage."""
import subprocess, threading, math, array, time, os, select, json
from gi.repository import GLib


class InputError(Exception):
    pass


def inputs():
    try:
        graph = json.loads(subprocess.check_output(["pw-dump"], timeout=2))
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise InputError("Cannot read PipeWire inputs. Check the audio service.") from exc
    devices = {}
    defaults = {}
    for obj in graph:
        if obj["type"] == "PipeWire:Interface:Metadata" and obj["props"].get("metadata.name") == "default":
            for entry in obj.get("metadata", []):
                value = entry.get("value")
                if entry["subject"] == 0 and isinstance(value, dict):
                    defaults[entry["key"]] = value.get("name")
        if obj["type"] != "PipeWire:Interface:Node":
            continue
        info = obj["info"]
        props = info["props"]
        if props.get("media.class") not in ("Audio/Source", "Audio/Source/Virtual"):
            continue
        name = props.get("node.name")
        serial = props.get("object.serial")
        if not name or serial is None:
            continue
        muted = any(p.get("mute") or p.get("softMute") or
                    not any(p.get("channelVolumes") or [1])
                    for p in info.get("params", {}).get("Props", []))
        devices[name] = (props.get("node.description") or name, str(serial), muted)
    return devices, defaults


def target(devices, defaults, selected):
    if selected and selected not in devices:
        raise InputError("Selected microphone disconnected. Reconnect it or choose another in Preferences.")
    if not selected:
        for key in ("default.audio.source", "default.configured.audio.source"):
            if defaults.get(key) in devices:
                selected = defaults[key]
                break
        else:
            if not devices:
                raise InputError("No microphone available. Connect one and try again.")
            raise InputError("No valid default microphone. Choose one in Preferences.")
    label, serial, muted = devices[selected]
    if muted:
        raise InputError(f"{label} is muted or at zero volume. Check Sound → Input.")
    return serial


class Capture:
    def __init__(self, finish, source=None, *, microphone=""):
        self.finish=finish
        self.audio=bytearray()
        self.level=0.0
        self.stop_event=threading.Event()
        self.start=time.monotonic()
        self.source=source
        self.microphone=microphone
        threading.Thread(target=self.run,daemon=True).start()

    def stop(self):
        self.stop_event.set()

    def run(self):
        proc=None
        buf=self.audio
        last=time.monotonic()
        error=None
        loud=0
        try:
            command=self.source
            if command is None:
                serial=target(*inputs(), self.microphone)
                if self.stop_event.is_set():return
                command=["pw-record","--target",serial,
                         "-P","{ node.dont-fallback = true node.dont-reconnect = true }",
                         "--rate=16000","--channels=1","--format=s16","--raw","--latency=40ms","-"]
            proc=subprocess.Popen(command,stdout=subprocess.PIPE,
                                  stdin=subprocess.DEVNULL,bufsize=0)
            while not self.stop_event.is_set() and len(buf)<19200000:
                if time.monotonic()-last>5: raise OSError()
                if not select.select([proc.stdout],[],[],0.075)[0]:continue
                chunk=os.read(proc.stdout.fileno(),min(2048,19200000-len(buf)))
                if not chunk:
                    if not self.stop_event.is_set(): raise OSError()
                    break
                last=time.monotonic()
                buf.extend(chunk)
                x=array.array('h',chunk[:len(chunk)//2*2])
                rms=math.sqrt(sum(v*v for v in x)/max(1,len(x)))/32768
                self.level=min(1,math.sqrt(rms*7))
                if rms>.003:loud+=len(x)
            if loud<1450:error="No voice detected. Check the input in GNOME Sound."
        except InputError as exc:
            error=str(exc)
        except OSError:
            error="Microphone stream unavailable or disconnected. Check Sound → Input and retry."
        finally:
            if proc:
                if proc.poll() is None:
                    proc.terminate()
                    try:proc.wait(timeout=1)
                    except subprocess.TimeoutExpired:proc.kill();proc.wait()
                proc.stdout.close()
            GLib.idle_add(self.finish,self,bytes(buf),error)
