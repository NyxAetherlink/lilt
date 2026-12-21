#!/usr/bin/python3
"""Lilt for GNOME 48."""
import os,sys,threading,time,math,json,subprocess
from pathlib import Path
os.umask(0o077)
import gi,cairo
gi.require_version("Gtk","4.0")
gi.require_version("Adw","1")
from gi.repository import Gio,GLib,Gtk,Gdk,Adw
import prefs,engine,models
from capture import Capture, InputError, inputs

ID="io.github.nyxaetherlink.Lilt"
UUID="lilt@nyxaetherlink.github.io"
BPATH="/io/github/nyxaetherlink/Lilt"
MODELS=list(engine.MODELS)
KEY="Right Alt"
def worker(fn,*args):threading.Thread(target=fn,args=args,daemon=True).start()
def icon(name,tip,fn):
    b=Gtk.Button(icon_name=name,tooltip_text=tip)
    b.add_css_class("flat");b.connect("clicked",lambda *_:fn())
    return b
def pad(obj,n):
    for side in ("top","bottom","start","end"):getattr(obj,"set_margin_"+side)(n)
    return obj
def row(name,subtitle=""):
    a=Adw.ActionRow(title=name,subtitle=subtitle)
    a.set_use_markup(False)
    return a
def col(gap=10):return Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=gap)
def label(s,style):
    x=Gtk.Label(label=s);x.add_css_class(style)
    return x

class Lilt(Adw.Application):
    def __init__(self):
        super().__init__(application_id=ID,flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.cfg=prefs.load()
        self.state="idle"
        self.has_key=False
        self.downloading=False
        self.win=self.record=self.tick_id=None
        self.job=0
        self.input_external=False
        self.auto=False
        self.current=""
        self.clock=0
        self.meter=[0.0]*63
        self.notify_id="capture"
        self.indicator=None
        self.phrase=""
        self.shell=False
        self.keyboard=None
        self.preview_running=False
        self.held=False
        self.locked=False
        self.mic_test=None

    def do_startup(self):
        Adw.Application.do_startup(self)
        css=Gtk.CssProvider()
        css.load_from_path(str(engine.BASE/"app"/"style.css"))
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(),css,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.set_accels_for_action("app.preferences",["<Control>comma"])
        self.set_accels_for_action("app.cancel",["Escape"])
        self.set_accels_for_action("app.quit",["<Control>q"])
        for name,fn in (("preferences",self.preferences),("cancel",self.cancel),("quit",self.exit_app),
                        ("toggle",lambda:self.toggle(True)),("show",self.present_main)):
            action=Gio.SimpleAction.new(name,None)
            action.connect("activate",lambda a,p,f=fn:f())
            self.add_action(action)
        self.bus=self.get_dbus_connection()
        self.bus.signal_subscribe("org.gnome.ScreenSaver","org.gnome.ScreenSaver",
            "ActiveChanged",None,None,Gio.DBusSignalFlags.NONE,self.screen)
        self.bus.signal_subscribe("org.gnome.Shell",ID,"ShellReady",None,None,
            Gio.DBusSignalFlags.NONE,self.on_shell)
        self.hold()
        self.build()
        self.emit_state("probe")
        worker(self.lookup)

    def screen(self,conn,sender,path,iface,name,param):
        self.locked=param.unpack()[0]
        if self.locked:
            self.cancel()
            self.clear_text()
    def on_shell(self,*args):
        self.shell=True
        if self.state=="idle":self.status.set_text("GNOME panel connected")
    def do_command_line(self,command):
        opts=command.get_arguments()[1:]
        if "--toggle" in opts:self.toggle(True)
        elif "--press" in opts:
            if self.cfg["hold"]:
                if self.state=="idle":
                    self.toggle(True)
                    self.held=self.state=="listen"
            else:
                self.toggle(True)
        elif "--release" in opts:
            if self.held and self.state=="listen":
                self.toggle(True)
            self.held=False
        elif "--cancel" in opts:self.cancel()
        elif "--quit" in opts:self.exit_app()
        elif "--preferences" in opts:self.preferences()
        else:self.present_main()
        return 0
    def do_activate(self):self.present_main()
    def present_main(self):
        self.win.present()
    def exit_app(self):
        self.cancel()
        self.quit()
    def build(self):
        self.win=Adw.ApplicationWindow(application=self,title="Lilt",default_width=476,default_height=625)
        self.win.add_css_class("lilt")
        self.win.set_hide_on_close(True)
        self.win.set_icon_name(ID)
        self.win.connect("close-request",self.close_window)
        bar=Adw.HeaderBar()
        bar.set_title_widget(label("Lilt","heading"))
        settings=Gtk.Button(label="Preferences",tooltip_text="Ctrl+,")
        settings.connect("clicked",lambda *_:self.preferences())
        bar.pack_start(settings)
        menu=Gio.Menu()
        for text,act in (("Try a local sample","sample"),("Keyboard shortcuts","shortcuts"),("About Lilt","about"),("Quit","quit")):
            menu.append(text,"app."+act)
        for name,fn in (("sample",self.demo),("shortcuts",self.shortcuts),("about",self.about)):
            a=Gio.SimpleAction.new(name,None);a.connect("activate",lambda a,v,f=fn:f());self.add_action(a)
        bar.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic",menu_model=menu,tooltip_text="Menu"))
        view=Adw.ToolbarView()
        view.add_top_bar(bar)
        scroll=Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        box=col(14);box.set_margin_top(6);box.set_margin_bottom(18)
        clamp=Adw.Clamp(maximum_size=540,tightening_threshold=420,child=box)
        clamp.set_margin_start(20);clamp.set_margin_end(20)
        scroll.set_child(clamp);view.set_content(scroll)
        self.toast=Adw.ToastOverlay(child=view);self.win.set_content(self.toast)
        panel=col(0);panel.add_css_class("hero")
        self.header=label("Ready","head");self.header.set_margin_top(17);panel.append(self.header)
        self.wave=Gtk.DrawingArea(content_height=92,hexpand=True)
        self.wave.set_draw_func(self.draw);panel.append(self.wave)
        controls=Gtk.Box(spacing=8,halign=Gtk.Align.CENTER);controls.set_margin_bottom(12)
        self.button=Gtk.Button();self.button.add_css_class("pill");self.button.add_css_class("mic")
        self.button.connect("clicked",lambda *_:self.toggle(False))
        ctl=Gtk.Box(spacing=7)
        self.mic=Gtk.Image.new_from_icon_name("audio-input-microphone-symbolic")
        self.caption=label("Start dictation","heading")
        ctl.append(self.mic);ctl.append(self.caption);self.button.set_child(ctl)
        controls.append(self.button)
        self.abort=icon("process-stop-symbolic","Discard  ·  Esc",self.cancel)
        self.abort.add_css_class("circular");self.abort.set_visible(False);controls.append(self.abort)
        panel.append(controls)
        self.hint=label(KEY+"   ·   Dictation","hint");self.hint.set_margin_bottom(17)
        panel.append(self.hint);box.append(panel)
        self.group=Adw.PreferencesGroup()
        self.engine=Adw.ComboRow(title="Transcription",model=Gtk.StringList.new(list(engine.LABELS.values())))
        self.engine.set_selected(MODELS.index(self.cfg["model"]))
        self.engine.connect("notify::selected",self.change_model)
        self.group.add(self.engine)
        self.key_row=row("Connect Groq","Offline until you add a key")
        self.key_row.add_prefix(Gtk.Image.new_from_icon_name("dialog-password-symbolic"))
        self.key_row.add_suffix(Gtk.Image.new_from_icon_name("go-next-symbolic"))
        self.key_row.set_activatable(True);self.key_row.connect("activated",lambda *_:self.preferences())
        self.group.add(self.key_row)
        box.append(self.group)
        sheet=col(2);sheet.add_css_class("card")
        cap=Gtk.Box(spacing=2);cap.set_margin_start(16);cap.set_margin_end(6);cap.set_margin_top(6)
        self.info=label("Latest text","heading");self.info.set_hexpand(True);self.info.set_xalign(0)
        cap.append(self.info)
        self.copybtn=icon("edit-copy-symbolic","Copy text",self.copy)
        self.clearbtn=icon("user-trash-symbolic","Clear text",self.clear_text)
        cap.append(self.copybtn);cap.append(self.clearbtn);sheet.append(cap)
        self.editor=Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR,left_margin=16,right_margin=16,
                                  top_margin=5,bottom_margin=14,accepts_tab=False)
        self.editor.add_css_class("result")
        self.editor.get_buffer().connect("changed",self.changed)
        win=Gtk.ScrolledWindow(min_content_height=108,max_content_height=230,propagate_natural_height=True,
                               hscrollbar_policy=Gtk.PolicyType.NEVER,child=self.editor)
        self.placeholder=col(6);self.placeholder.set_valign(Gtk.Align.CENTER)
        self.placeholder.append(label("Your words will appear here.","dim-label"))
        trial=Gtk.Button(label="Try an offline sample",halign=Gtk.Align.CENTER)
        trial.add_css_class("flat");trial.add_css_class("accent")
        trial.connect("clicked",lambda *_:self.demo())
        self.placeholder.append(trial)
        self.stack=Gtk.Stack()
        self.stack.add_named(self.placeholder,"empty")
        self.stack.add_named(win,"text")
        sheet.append(self.stack);box.append(sheet)
        self.status=label("Clipboard ready  ·  No saved history","caption")
        self.status.add_css_class("dim-label");self.status.set_wrap(True);self.status.set_justify(Gtk.Justification.CENTER)
        box.append(self.status)
        self.clear_text();self.update_model()
    def close_window(self,*_):
        if self.state=="listen":
            self.cancel()
        return False
    def draw(self,area,cr,w,h):
        active=self.state in ("listen","busy","stop")
        t=time.monotonic()
        grad=cairo.LinearGradient(12,0,w-12,0)
        for k,r,g,b in [(0,.45,.84,1),(.32,.62,.56,1),(.59,.87,.55,1),(.86,1,.62,.68),(1,1,.8,.52)]:
            grad.add_color_stop_rgb(k,r,g,b)
        cr.set_source(grad);step=(w-52)/len(self.meter)
        cr.set_line_width(max(2,min(4,step*.57)));cr.set_line_cap(cairo.LINE_CAP_ROUND)
        for i,level in enumerate(self.meter):
            x=(i+.5)/len(self.meter)
            def hill(c,s):return math.exp(-((x-c)/s)**2)
            if self.state=="busy":value=.13+.53*math.sin(x*10-t*4)**4
            elif active:value=min(.95,level*1.8)
            else:value=(.36*hill(.21,.075)+.87*hill(.415,.068)+.70*hill(.59,.08)+.38*hill(.77,.052))*(.5+.5*math.cos(i*2.04)**2)
            span=1+value*h*.43;cx=26+step*(i+.5)
            cr.move_to(cx,h/2-span);cr.line_to(cx,h/2+span);cr.stroke()
    def toast_msg(self,s):self.toast.add_toast(Adw.Toast(title=s,timeout=3))
    def about(self):
        Adw.AboutDialog(application_name="Lilt",application_icon=ID,developer_name="Lilt contributors",
            version="1.0",comments="Voice dictation for GNOME\nPowered by Groq and whisper.cpp").present(self.win)
    def shortcuts(self):
        d=Adw.AlertDialog(heading="Keyboard shortcuts",body=KEY+"    Dictate\nEsc    Discard in Lilt\nCtrl + ,    Preferences\nCtrl + Q    Quit Lilt")
        d.add_response("ok","Got it");d.present(self.win)
    def changed(self,buf):
        ok=buf.get_char_count()>0
        self.copybtn.set_sensitive(ok);self.clearbtn.set_sensitive(ok)
        if not ok:self.info.set_label("Latest text")
    def clear_text(self):
        self.editor.get_buffer().set_text("")
        self.changed(self.editor.get_buffer())
        self.stack.set_visible_child_name("empty")
    def copy(self):
        b=self.editor.get_buffer()
        self.put(b.get_text(*b.get_bounds(),True));self.toast_msg("Copied")
    def put(self,text):
        Gdk.Display.get_default().get_clipboard().set(text)
    def lookup(self):
        try: present=bool(prefs.get_key())
        except Exception:present=False
        GLib.idle_add(self.key_changed,present)
    def key_changed(self,present):
        self.has_key=present
        self.update_model()
    def change_model(self,widget,*_):
        self.cfg["model"]=MODELS[widget.get_selected()]
        prefs.save(self.cfg);self.update_model()
    def available_fallback(self):
        if not self.cfg["fallback"] or not models.runtime_ready():
            return None
        for name in ("small","base","base_multi","tiny_en","tiny"):
            if name in ("base","tiny_en") and self.cfg["language"]!="en":
                continue
            if models.ready(name):
                return name
        return None

    def update_model(self):
        name=self.cfg["model"]
        online=name in engine.CLOUD
        self.engine.set_subtitle(("Audio goes to Groq" if self.has_key else "Groq key required") if online else "Audio stays on this device")
        self.key_row.set_title("Connect Groq")
        self.key_row.set_visible(online and not self.has_key)
        fallback=self.available_fallback()
        self.key_row.set_subtitle("Using "+engine.LABELS[fallback] if fallback else "Add a key or download a local model")
        if name=="custom":
            self.key_row.set_visible(True)
            self.key_row.set_title("Configure provider")
            self.key_row.set_subtitle(self.cfg["custom_model"] or "Enter the model and transcription URL")
            self.engine.set_subtitle(self.cfg["endpoint"] or "Provider setup required")
        elif not online:
            missing = not (models.ready(name) and models.runtime_ready())
            self.key_row.set_visible(missing)
            self.key_row.set_title("Download local model")
            self.key_row.set_subtitle("Open Preferences → Local models")
        if self.state=="idle":
            self.header.set_text("Ready to dictate")
            self.wave.queue_draw()
    def add_providers(self,page):
        group=Adw.PreferencesGroup(title="Local models",description="Download from Hugging Face. First use also installs the Whisper runtime from PyPI.")
        page.add(group)
        buttons=[]
        def download(button,name):
            if self.downloading:
                return
            self.downloading=True
            for item in buttons:
                item.set_sensitive(False)
            button.set_label("Starting…")
            def finish(message):
                self.downloading=False
                button.set_label(message)
                for item in buttons:
                    item.set_sensitive(True)
                self.update_model()
            def install():
                try:
                    models.install(name,lambda text:GLib.idle_add(button.set_label,text))
                except Exception:
                    GLib.idle_add(finish,"Retry")
                    GLib.idle_add(self.toast_msg,"Download failed. Check pip, storage and connection.")
                else:
                    GLib.idle_add(finish,"Installed")
            worker(install)
        for name,(label,_,size,_) in models.CATALOG.items():
            row=Adw.ActionRow(title=label,subtitle=f"{size/1e6:.0f} MB")
            installed=models.ready(name) and models.runtime_ready()
            button=Gtk.Button(label="Installed" if installed else "Download",valign=Gtk.Align.CENTER)
            button.connect("clicked",download,name)
            buttons.append(button)
            row.add_suffix(button)
            group.add(row)
        custom=Adw.PreferencesGroup(title="Custom provider",description="OpenAI-compatible transcription. Audio and vocabulary go to the saved URL when Custom is selected. Use a dedicated key.")
        page.add(custom)
        url=Adw.EntryRow(title="Full URL ending in /audio/transcriptions")
        url.set_text(self.cfg["endpoint"])
        model=Adw.EntryRow(title="Model ID")
        model.set_text(self.cfg["custom_model"])
        secret=Adw.PasswordEntryRow(title="API key · leave blank to reuse for this URL")
        save=Gtk.Button(label="Save provider")
        forget=Gtk.Button(label="Forget key for this URL")
        status=Gtk.Label(wrap=True)
        for widget in (url,model,secret,save,forget,status):
            custom.add(widget)
        def configure(button):
            try:
                target=engine.endpoint(url.get_text().strip())
                value=secret.get_text().strip()
                identifier=model.get_text().strip()
                if button==forget:
                    prefs.set_key("",target)
                    secret.set_text("")
                    status.set_text("Key removed")
                    return
                if not identifier:
                    raise engine.Problem("Enter the model ID")
                if value:
                    prefs.set_key(value,target)
                    secret.set_text("")
                self.cfg.update(endpoint=target,custom_model=identifier)
                prefs.save(self.cfg)
                self.update_model()
                status.set_text("Saved. Choose Custom under Transcription.")
            except engine.Problem as error:
                status.set_text(str(error))
            except Exception:
                status.set_text("Could not save. Check the keyring and settings.")
        save.connect("clicked",configure)
        forget.connect("clicked",configure)

    def microphone_group(self,dialog):
        group=Adw.PreferencesGroup(title="Microphone")
        row=Adw.ComboRow(title="Input",sensitive=False)
        group.add(row)
        status=Adw.ActionRow(title="Test microphone",subtitle="Four seconds · not saved or transcribed")
        meter=Gtk.LevelBar(valign=Gtk.Align.CENTER,width_request=80)
        button=Gtk.Button(label="Test",valign=Gtk.Align.CENTER,sensitive=False)
        status.add_suffix(meter);status.add_suffix(button)
        group.add(status)

        def populate(devices,error):
            names=["",*devices]
            labels=["System default",*(item[0] for item in devices.values())]
            selected=self.cfg["microphone"]
            if selected not in names:
                names.append(selected);labels.append("Disconnected microphone")
            row.set_model(Gtk.StringList.new(labels))
            row.set_selected(names.index(selected))
            def choose(widget,*_):
                self.cfg["microphone"]=names[widget.get_selected()]
                prefs.save(self.cfg)
            row.connect("notify::selected",choose)
            row.set_sensitive(True)
            button.set_sensitive(True)
            if error:status.set_subtitle(error)
        def load():
            try:devices,_=inputs()
            except InputError as exc:GLib.idle_add(populate,{},str(exc))
            else:GLib.idle_add(populate,devices,None)
        worker(load)

        def finished(rec,data,error):
            if self.mic_test is not rec:return
            self.mic_test=None
            meter.set_value(0)
            row.set_sensitive(True);button.set_sensitive(True)
            status.set_subtitle(error or "Microphone working")
        def start(*_):
            if self.locked or self.state!="idle" or self.mic_test:
                status.set_subtitle("Finish recording first.");return
            row.set_sensitive(False);button.set_sensitive(False)
            status.set_subtitle("Speak now…")
            rec=Capture(finished,microphone=self.cfg["microphone"])
            self.mic_test=rec
            def tick():
                if self.mic_test is not rec:return False
                meter.set_value(rec.level)
                if time.monotonic()-rec.start<4:return True
                rec.stop()
                return False
            GLib.timeout_add(70,tick)
        def close(*_):
            if self.mic_test:self.mic_test.stop()
        button.connect("clicked",start)
        dialog.connect("closed",close)
        return group

    def preferences(self):
        self.present_main()
        if self.win.get_visible_dialog():return
        dialog=Adw.PreferencesDialog(title="Preferences")
        page=Adw.PreferencesPage(title="Dictation");dialog.add(page)
        page.add(self.microphone_group(dialog))
        acct=Adw.PreferencesGroup(title="Groq",description="Cloud models send recorded audio to Groq. The key stays in GNOME Keyring and is used to authenticate requests.")
        appearance=Adw.PreferencesGroup(title="Recording indicator",description="A small waveform at the bottom of the screen follows your voice.")
        self.add_providers(page)
        page.add(appearance)
        def select(row,pspec,key,choices):
            self.cfg[key]=choices[row.get_selected()]
            prefs.save(self.cfg)
        for key_name,title,choices in (("style","Wave style",["Bars","Dots"]),("color","Color",["Aurora","Mint","Amber","White"])):
            row=Adw.ComboRow(title=title,model=Gtk.StringList.new(choices))
            row.set_selected(choices.index(self.cfg[key_name]) if self.cfg[key_name] in choices else 0)
            row.connect("notify::selected",select,key_name,choices)
            appearance.add(row)
        key=Adw.PasswordEntryRow(title="Replace API key" if self.has_key else "Groq API key")
        acct.add(key)
        actions=Adw.ActionRow()
        save=Gtk.Button(label="Save & check",valign=Gtk.Align.CENTER);save.add_css_class("suggested-action")
        delete=Gtk.Button(label="Forget",valign=Gtk.Align.CENTER);delete.add_css_class("destructive-action")
        delete.set_visible(self.has_key);actions.add_suffix(delete);actions.add_suffix(save)
        actions.set_title("Key saved" if self.has_key else "No saved key")
        acct.add(actions)
        def result(ok,present,note):
            if ok:
                key.set_text("");self.key_changed(present)
                actions.set_title("Key saved" if present else "Key removed")
                actions.set_subtitle(note)
                key.set_title("Replace API key" if present else "Groq API key")
                delete.set_visible(present)
            else:actions.set_title(note or "Unlock GNOME Keyring and retry")
            save.set_sensitive(True);delete.set_sensitive(True)
        def commit(_,remove=False):
            value="" if remove else key.get_text().strip()
            if not remove and (len(value)<12 or not value.isascii() or any(x.isspace() for x in value)):
                actions.set_title("Check the key and try again");return
            save.set_sensitive(False);delete.set_sensitive(False)
            actions.set_title("Checking…" if value else "Removing…")
            actions.set_subtitle("")
            def do():
                note=""
                if value:
                    try:
                        import requests
                        with requests.Session() as session:
                            session.trust_env=False
                            r=session.get("https://api.groq.com/openai/v1/models",
                                headers={"Authorization":"Bearer "+value},
                                timeout=(4,8),allow_redirects=False)
                            if r.status_code in (401,403):
                                GLib.idle_add(result,False,False,"Key rejected by Groq");return
                            if r.status_code==200 and any(m.get("id")=="whisper-large-v3" for m in r.json().get("data",[])):
                                note="Groq connected"
                            else: note="Model access unconfirmed"
                    except Exception:note="Offline · key not verified"
                try:
                    prefs.set_key(value)
                    ok=prefs.get_key()==value
                except Exception:ok=False
                GLib.idle_add(result,ok,bool(value),note if ok else "")
            worker(do)
        save.connect("clicked",commit);delete.connect("clicked",commit,True)
        options=Adw.PreferencesGroup(title="Recognition")
        page.add(options)
        def flip(widget,pspec,k):
            self.cfg[k]=widget.get_active();prefs.save(self.cfg);self.update_model()
        for k,title,sub in (
            ("hold","Hold Right Alt to talk","Release to finish. Turn off to tap once to start and again to finish. Requires the GNOME extension."),
            ("compact","Compact indicator","Show a small waveform without the timer or model name."),
            ("preview","Live words","Preview recent speech locally every few seconds. The final transcript may differ."),
            ("fallback","Offline fallback","Try installed local models after a provider error."),
            ("banners","Desktop notifications","Show listening and transcription banners when the panel is unavailable."),
            ("clipboard","Copy to clipboard","Copy finished dictation instead of typing at the cursor. Leave off to preserve your clipboard.")):
            sw=Adw.SwitchRow(title=title,subtitle=sub,active=self.cfg[k])
            sw.connect("notify::active",flip,k)
            (appearance if k in ("compact","preview","banners") else options).add(sw)
        page.add(acct)
        langs=["en","","es","fr","de","it","pt","ja","ko","zh"]
        lang=Adw.ComboRow(title="Language",subtitle="English-only models ignore language selection",model=Gtk.StringList.new(["English","Detect automatically","Spanish","French","German","Italian","Portuguese","Japanese","Korean","Chinese"]))
        lang.set_selected(langs.index(self.cfg["language"]) if self.cfg["language"] in langs else 0)
        def choose(w,*a):self.cfg.update(language=langs[w.get_selected()]);prefs.save(self.cfg)
        lang.connect("notify::selected",choose);options.add(lang)
        voc=Adw.PreferencesGroup(title="Vocabulary",description="Separate names and technical terms with commas. These hints accompany audio sent to providers.")
        page.add(voc)
        entry=Adw.EntryRow(title="Words and names");entry.set_text(self.cfg["vocabulary"])
        def vocab(w):
            self.cfg["vocabulary"]=w.get_text().strip()[:360];prefs.save(self.cfg)
        entry.connect("changed",vocab);voc.add(entry)
        dialog.present(self.win)

    def emit_state(self,state=None,digest=""):
        level=self.record.level if self.record else 0.0
        self.bus.emit_signal(None,BPATH,ID,"Pulse",GLib.Variant("(ssdusb)",
            (state or self.state,self.current,level,int(self.clock),digest,self.auto)))
    def notify(self,title,body,buttons=False):
        if self.win.is_active() or (buttons and (self.shell or not self.cfg["banners"])):return
        n=Gio.Notification.new(title);n.set_body(body);n.set_default_action("app.show")
        if buttons:
            if self.state=="listen":n.add_button("Finish","app.toggle")
            n.add_button("Discard","app.cancel")
        self.send_notification(self.notify_id,n)
    def preview_words(self,job,audio,language):
        try:
            model="base" if language=="en" else "small"
            words=engine.local(audio,model,"",language)
        except engine.Problem:
            words=""
        GLib.idle_add(self.show_preview,job,words)

    def show_preview(self,job,words):
        self.preview_running=False
        if job!=self.job or self.state!="listen" or not words:
            return
        phrase=" ".join(words.split())[-70:]
        if phrase.upper() in ("[BLANK_AUDIO]","[SILENCE]","[NO_SPEECH]"):
            return
        self.phrase=phrase
        self.header.set_text(phrase)
        if self.shell:
            self.bus.emit_signal("org.gnome.Shell",BPATH,ID,"Preview",GLib.Variant("(s)",(phrase,)))

    def animate(self):
        if self.state=="idle":self.tick_id=None;return False
        if self.record:
            self.clock=time.monotonic()-self.record.start
            self.meter=self.meter[1:]+[self.record.level]
            if self.settings["preview"] and self.state=="listen":
                if self.clock>=self.next_preview and not self.preview_running:
                    self.next_preview=self.clock+2
                    self.preview_running=True
                    worker(self.preview_words,self.job,bytes(self.record.audio[-256000:]),self.settings["language"])
            else:
                self.header.set_text(f"Listening   {int(self.clock)//60:02}:{int(self.clock)%60:02}")
        self.wave.queue_draw()
        if self.indicator:
            message=[self.state,self.record.level if self.record else 0,self.phrase,int(self.clock)]
            try:
                self.indicator.stdin.write(json.dumps(message)+"\n")
                self.indicator.stdin.flush()
            except (BrokenPipeError,OSError):
                self.close_indicator()
        self.emit_state()
        return True
    def close_indicator(self):
        if self.indicator:
            process=self.indicator
            self.indicator=None
            try:
                process.stdin.close()
            except OSError:
                pass
            worker(process.wait)

    def set_state(self,s):
        self.state=s
        self.group.set_sensitive(s=="idle")
        self.abort.set_visible(s!="idle")
        self.button.set_sensitive(s in ("idle","listen"))
        self.caption.set_label({"idle":"Start dictation","listen":"Finish","busy":"Transcribing…","stop":"Finishing…"}[s])
        self.mic.set_from_icon_name("audio-input-microphone-symbolic" if s=="idle" else "media-playback-stop-symbolic")
        if s=="idle":
            self.close_indicator()
            self.withdraw_notification(self.notify_id)
            self.update_model()
            if self.tick_id:GLib.source_remove(self.tick_id);self.tick_id=None
        elif not self.tick_id:self.tick_id=GLib.timeout_add(70,self.animate)
    def toggle(self,external):
        if self.locked or self.mic_test:return
        if self.state=="listen":
            self.set_state("stop");self.record.stop();return
        if self.state!="idle":return
        name=self.cfg["model"]
        if name=="custom" and not (self.cfg["endpoint"] and self.cfg["custom_model"]):
            self.preferences();return
        if name in models.CATALOG and not (models.ready(name) and models.runtime_ready()):
            self.preferences();return
        if name in ("groq","turbo") and not self.has_key and not self.available_fallback():
            self.preferences();return
        self.job+=1
        self.settings=self.cfg.copy()
        self.input_external=external and not self.win.is_active()
        self.auto=self.input_external and not self.cfg["clipboard"]
        self.original_focus=None
        if self.auto and not self.shell:
            try:
                from typing_output import PhraseOutput
                if not self.keyboard:
                    self.keyboard=PhraseOutput()
                self.original_focus=self.keyboard.focus()
            except (ImportError,ValueError,GLib.Error,RuntimeError):
                self.keyboard=None
        self.current=engine.LABELS[self.settings["model"]]
        if not self.has_key and self.settings["model"] in ("groq","turbo"):self.current=engine.LABELS[self.available_fallback() or self.settings["model"]]
        self.meter=[0.0]*63;self.clock=0
        self.next_preview=1.5
        self.phrase=""
        if self.input_external and not self.shell and os.environ.get("DISPLAY"):
            args=[sys.executable,"-Es",str(engine.BASE/"app"/"indicator.py"),
                  self.settings["style"],self.settings["color"],str(int(self.settings["compact"]))]
            try:
                self.indicator=subprocess.Popen(args,stdin=subprocess.PIPE,text=True,env=dict(os.environ,GDK_BACKEND="x11"))
            except OSError:
                self.indicator=None
        self.record=Capture(self.end_capture,microphone=self.settings["microphone"])
        self.header.set_text("Listening   00:00")
        self.set_state("listen");self.emit_state("begin",json.dumps([self.settings["compact"],self.settings["style"],self.settings["color"]]))
        self.notify("Lilt is listening",self.current+"  ·  "+KEY+" to finish",True)
    def end_capture(self,rec,data,error):
        if rec is not self.record:return
        self.record=None
        if error:self.complete(self.job,None,error);return
        self.set_state("busy")
        self.header.set_text("Transcribing…")
        self.notify("Transcribing",self.current,True)
        worker(self.recognize,self.job,data,self.settings)
    def demo(self):
        if self.state!="idle":return
        self.job+=1;self.input_external=self.auto=False
        self.current="On-device sample";self.header.set_text(self.current)
        self.set_state("busy")
        worker(self.recognize,self.job,None,dict(self.cfg,model="base",language="en",fallback=False,vocabulary=""))
    def recognize(self,job,data,cfg):
        sample=data is None
        try:
            if sample:data=engine.example()
            key=""
            if cfg["model"] in engine.CLOUD:
                try:key=prefs.get_key(cfg["endpoint"] if cfg["model"]=="custom" else "groq")
                except Exception:pass
            if self.job!=job:return
            out=engine.transcribe(data,cfg,key,lambda n:GLib.idle_add(self.progress,job,n))
            if sample:out=(out[0],out[1],"Offline sample")
            GLib.idle_add(self.complete,job,out,None,sample)
        except engine.Problem as exc:GLib.idle_add(self.complete,job,None,str(exc))
        except Exception:GLib.idle_add(self.complete,job,None,"Transcription failed. Try a local model.")
    def progress(self,job,name):
        if job==self.job:
            self.current=engine.LABELS[name]
            self.header.set_text(self.current)
    def complete(self,job,result,error=None,sample=False):
        if job!=self.job:return
        self.set_state("idle")
        if error:
            self.emit_state("clear");self.status.set_text(error);self.toast_msg(error)
            self.notify("Lilt",error);return
        text,model,reason=result
        self.editor.get_buffer().set_text(text)
        self.stack.set_visible_child_name("text")
        self.info.set_label(f"{len(text.split())} words  ·  {engine.LABELS[model]}")
        self.status.set_text(reason or "Transcript ready")
        if not sample:
            def failed():
                self.status.set_text("Transcript available in Lilt")
                self.notify("Lilt","Could not type here. Your transcript is in Lilt.")
            if self.settings["clipboard"]:
                self.put(text)
                self.status.set_text("Copied to clipboard")
            if self.shell and self.auto:
                self.bus.emit_signal("org.gnome.Shell",BPATH,ID,"Insert",GLib.Variant("(s)",(text,)))
            elif self.auto and self.keyboard and self.original_focus:
                self.keyboard.insert(text,self.original_focus,failed)
            elif self.auto:
                failed()
            self.emit_state("clear")
        self.auto=False
    def cancel(self):
        if self.mic_test:self.mic_test.stop()
        if self.state=="idle":return
        self.job+=1
        if self.record:self.record.stop();self.record=None
        self.held=False
        self.set_state("idle");self.emit_state("clear");self.status.set_text("Discarded")
if __name__=="__main__":
    GLib.set_application_name("Lilt")
    sys.exit(Lilt().run(sys.argv))
