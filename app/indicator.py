"""Click-through XWayland indicator for logins without the Shell extension."""
import json
import math
import sys
import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk, Gdk, GLib
import cairo

window=Gtk.Window(type=Gtk.WindowType.POPUP)
window.set_accept_focus(False)
window.set_app_paintable(True)
window.set_decorated(False)
window.set_keep_above(True)
screen=window.get_screen()
window.set_visual(screen.get_rgba_visual() or screen.get_system_visual())
window.connect("realize",lambda w:w.get_window().set_pass_through(True))
display=window.get_display()
monitor=display.get_primary_monitor() or display.get_monitor(0)
area=monitor.get_workarea()
levels=[0.0]*17
style,color,compact=sys.argv[1:]
palette={"Aurora":((.38,.89,1),(.82,.57,1)),"Mint":((.26,.86,.70),(.63,1,.8)),
         "Amber":((1,.61,.27),(1,.85,.44)),"White":((1,1,1),(1,1,1))}
first,last=palette.get(color,palette["Aurora"])
box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=2)
box.set_margin_top(5)
box.set_margin_bottom(5)
box.set_margin_start(12)
box.set_margin_end(12)
caption=Gtk.Label()
caption.set_ellipsize(1)
caption.set_size_request(min(440,area.width-64),28)
caption.set_margin_top(4)
caption.set_margin_bottom(3)
caption.set_no_show_all(True)
box.pack_start(caption,False,False,0)
wave=Gtk.DrawingArea()
wave.set_size_request(85,22)
box.pack_start(wave,False,False,0)
window.add(box)

def background(widget,ctx):
    width,height=widget.get_allocated_width(),widget.get_allocated_height()
    ctx.set_operator(cairo.OPERATOR_SOURCE)
    ctx.set_source_rgba(0,0,0,0)
    ctx.paint()
    ctx.set_operator(cairo.OPERATOR_OVER)
    ctx.set_source_rgba(.055,.065,.095,.94)
    ctx.set_line_width(height-2)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(height/2,height/2)
    ctx.line_to(width-height/2,height/2)
    ctx.stroke()
    return False

def draw(widget,ctx):
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for i,level in enumerate(levels):
        t=i/16
        ctx.set_source_rgb(*(a*(1-t)+b*t for a,b in zip(first,last)))
        x=widget.get_allocated_width()/2+(i-8)*5
        h=min(9,level*13)
        ctx.set_line_width(2.8)
        if style=="Dots":
            ctx.arc(x,11+(-1)**i*h*.75,1.45,0,math.tau)
            ctx.fill()
        else:
            ctx.move_to(x,10.7-h)
            ctx.line_to(x,11.3+h)
            ctx.stroke()

def place(widget,allocation):
    window.move(area.x+(area.width-allocation.width)//2,area.y+area.height-allocation.height-38)

def update(source,condition):
    line=sys.stdin.readline()
    if not line:
        Gtk.main_quit()
        return False
    state,level,phrase,seconds=json.loads(line)
    if state!="listen":
        level=.23+.18*math.sin(GLib.get_monotonic_time()/100000)
    levels.append(level)
    levels.pop(0)
    label=phrase or ("" if compact=="1" else f"{seconds//60}:{seconds%60:02}")
    caption.set_markup('<span foreground="white" size="12000">'+GLib.markup_escape_text(label)+'</span>')
    if caption.get_visible()!=bool(label):
        caption.set_visible(bool(label))
        window.resize(min(480,area.width-24) if label else 109,67 if label else 32)
    wave.queue_draw()
    return True

window.connect("draw",background)
window.connect("size-allocate",place)
wave.connect("draw",draw)
GLib.io_add_watch(sys.stdin,GLib.IO_IN|GLib.IO_HUP,update)
window.show_all()
Gtk.main()
