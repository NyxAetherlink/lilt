import sys,os,time,subprocess
from pathlib import Path
assert os.getenv("WAYLAND_DISPLAY")=="lilt-test" and os.getenv("HOME")==os.getenv("XDG_RUNTIME_DIR")
sys.path.insert(0,str(Path(__file__).parent.parent/"app"))
import lilt
from lilt import *
app=Lilt()
app.lookup=lambda:None
app.cfg.update(model="base",language="en",vocabulary="",hold=False,preview=False)
app.notify=lambda *a:None
def tap():subprocess.Popen([sys.executable, "-Es",str(engine.BASE/"app"/"lilt.py"),"--toggle"])
proc='import time,sys;sys.stdout.buffer.write(open("checks/synthetic.pcm","rb").read());sys.stdout.flush();time.sleep(10)'
Path("checks/synthetic.pcm").write_bytes(engine.example())
lilt.Capture=lambda finish, **kwargs:Capture(finish,[sys.executable,"-c",proc], **kwargs)
def enter():
    app.win.hide()
    app.editorwindow=Gtk.Window(title="Lilt test entry",default_width=630,default_height=110)
    app.entry=Gtk.Entry()
    app.editorwindow.set_child(app.entry)
    app.editorwindow.present()
    app.entry.grab_focus()
    def check(ctrl,k,c,s):
        if k in (lilt.Gdk.KEY_v,lilt.Gdk.KEY_V,lilt.Gdk.KEY_Control_L):print("Test stroke",k,s,flush=True)
        return False
    keys=Gtk.EventControllerKey.new()
    keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
    keys.connect("key-pressed",check)
    app.editorwindow.add_controller(keys)
    GLib.timeout_add(1350,start)
def start():
    print("probe",app.shell,"active",app.editorwindow.is_active(),flush=True)
    pass
    GLib.timeout_add(5500,stop)
def stop():
    print("state",app.state,"meter",max(app.meter),flush=True)
    pass
    def poll():
        if app.state!="idle":return True
        GLib.timeout_add(900,finish)
        return False
    GLib.timeout_add(500,poll)
def finish():
    print("end",app.editorwindow.is_active(),app.editorwindow.get_focus(),app.shell,app.info.get_label(),app.status.get_label(),"target",repr(app.entry.get_text()),flush=True)
    assert "train" in app.entry.get_text().lower()
    app.exit_app()
GLib.timeout_add(800,enter)
app.run(["lilt"])
