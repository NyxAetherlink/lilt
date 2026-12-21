import time,sys,os,ctypes as ct
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent.parent/"app"))
from lilt import *
app=Lilt()
app.lookup=lambda:None
def snap(w,out):
    lib=ct.CDLL("libgtk-4.so.1")
    ptr=ct.c_void_p
    def f(name,res,types,*args):
        fun=getattr(lib,name);fun.argtypes=types;fun.restype=res;return fun(*args)
    width=w.get_width();height=w.get_height()
    print("Window",width,height,flush=True)
    p=f("gtk_widget_paintable_new",ptr,[ptr],hash(w))
    s=f("gtk_snapshot_new",ptr,[])
    f("gdk_paintable_snapshot",None,[ptr,ptr,ct.c_double,ct.c_double],p,s,width,height)
    node=f("gtk_snapshot_free_to_node",ptr,[ptr],s)
    assert node
    r=f("gtk_native_get_renderer",ptr,[ptr],hash(w))
    tex=f("gsk_renderer_render_texture",ptr,[ptr,ptr,ptr],r,node,None)
    assert tex
    assert f("gdk_texture_save_to_png",ct.c_int,[ptr,ct.c_char_p],tex,out.encode())
def steps():
    snap(app.win,"checks/preview.png")
    app.preferences()
    assert app.win.get_visible_dialog()
    app.win.get_visible_dialog().force_close()
    app.demo()
    def wait():
        if app.state!="idle":return True
        print("demo",app.info.get_label(),app.status.get_label(),flush=True)
        app.copy()
        print("clipboard OK",flush=True)
        app.exit_app()
        return False
    GLib.timeout_add(250,wait)
    return False
GLib.timeout_add(1500,steps)
app.run(["lilt"])
