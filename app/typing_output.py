"""Commit an utterance through the focused IBus context on GNOME."""
import gi
gi.require_version("IBus","1.0")
from gi.repository import IBus, GLib, Gio

NAME="lilt-dictation"

class DictationEngine(IBus.Engine):
    active=None
    def do_focus_in(self):
        DictationEngine.active=self

    def do_focus_out(self):
        if DictationEngine.active is self:
            DictationEngine.active=None

class PhraseOutput:
    def __init__(self):
        IBus.init()
        self.bus=IBus.Bus()
        self.factory=IBus.Factory.new(self.bus.get_connection())
        self.factory.add_engine(NAME,DictationEngine.__gtype__)
        component=IBus.Component.new("org.freedesktop.IBus.Lilt","Lilt","1","","Lilt","","","")
        component.add_engine(IBus.EngineDesc.new(NAME,"Lilt","Dictation","en","","Lilt","","default"))
        self.bus.register_component(component)

    def focus(self):
        return self.bus.current_input_context()

    def insert(self,phrase,original,failed):
        if not original or original!=self.focus():
            failed()
            return
        previous=self.bus.get_global_engine()
        restore=previous.get_name() if previous else None
        if not restore or restore==NAME:
            sources=Gio.Settings.new("org.gnome.desktop.input-sources").get_value("sources").unpack()
            if sources==[("xkb","us")]:
                restore="xkb:us::eng"
        if not restore or not restore.startswith("xkb:"):
            failed()
            return
        def ready(bus,result,*args):
            try:
                if not bus.set_global_engine_async_finish(result):
                    failed()
                    return
                engine=DictationEngine.active
                if engine and self.focus()==original:
                    engine.commit_text(IBus.Text.new_from_string(phrase))
                    engine.get_connection().flush_sync(None)
                else:
                    failed()
            except GLib.Error:
                failed()
            finally:
                bus.set_global_engine_async(restore,2500,None,restored,None)

        def restored(bus,result,*args):
            try:
                if bus.set_global_engine_async_finish(result):
                    return
            except GLib.Error:
                pass
            bus.set_global_engine_async(restore,2500,None,None,None)
        self.bus.set_global_engine_async(NAME,1500,None,ready,None)
