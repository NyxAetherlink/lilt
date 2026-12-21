"""PipeWire capture with bounded, memory-only storage."""
import subprocess, threading, math, array, time, os, select
from gi.repository import GLib
class Capture:
    def __init__(self, finish, source=None):
        self.finish=finish
        self.audio=bytearray()
        self.level=0.0
        self.stop_event=threading.Event()
        self.start=time.monotonic()
        self.source=source or ["pw-record","--rate=16000","--channels=1","--format=s16","--raw","--latency=40ms","-"]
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
            proc=subprocess.Popen(self.source,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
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
        except Exception:
            error="No microphone stream. Check GNOME Sound and try again."
        finally:
            if proc:
                if proc.poll() is None:
                    proc.terminate()
                    try:proc.wait(timeout=1)
                    except subprocess.TimeoutExpired:proc.kill();proc.wait()
                proc.stdout.close()
            GLib.idle_add(self.finish,self,bytes(buf),error)
