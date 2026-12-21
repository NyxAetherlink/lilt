import Clutter from 'gi://Clutter';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as Util from 'resource:///org/gnome/shell/misc/util.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

const APP = 'io.github.nyxaetherlink.Lilt';
const PATH = '/io/github/nyxaetherlink/Lilt';
const RUN = GLib.build_filenamev([GLib.get_home_dir(), '.local', 'bin', 'lilt']);
const launch = (...opts) => Util.spawn([RUN,...opts]);

export default class LiltIndicator extends Extension {
    enable() {
        this._seq = 0;
        this._timer = 0;
        this._button = new PanelMenu.Button(0.5, 'Lilt dictation');
        this._icon = new St.Icon({icon_name:'audio-input-microphone-symbolic',style_class:'system-status-icon'});
        this._button.add_child(this._icon);
        this._toggle = this._button.menu.addAction('Start dictation', () => launch('--toggle'));
        this._cancel = this._button.menu.addAction('Discard recording', () => launch('--cancel'));
        this._cancel.hide();
        this._button.menu.addAction('Open Lilt', () => launch());
        this._button.menu.addAction('Preferences', () => launch('--preferences'));
        Main.panel.addToStatusArea(this.uuid,this._button);
        this._hud = new St.BoxLayout({reactive:false,vertical:true,style_class:'lilt-hud'});
        this._word = new St.Label({text:'Lilt',y_align:Clutter.ActorAlign.CENTER});
        this._hud.add_child(this._word);
        this._bars=[];
        this._levels=[];
        const waves = new St.BoxLayout({style:'spacing: 3px;',height:22,x_align:Clutter.ActorAlign.CENTER});
        for (let i=0;i<21;i++) {
            const color = ['#88ccff','#b297ff','#e899ff','#ffa1b6','#ffbd96'][Math.floor(i/5)];
            const bar=new St.Widget({style:'background-color:'+color+';border-radius:2px;',width:3,height:4,y_align:Clutter.ActorAlign.CENTER});
            waves.add_child(bar);
            this._bars.push(bar);
            this._levels.push(0);
        }
        this._hud.add_child(waves);
        this._time=new St.Label({y_align:Clutter.ActorAlign.CENTER});
        this._hud.add_child(this._time);
        this._hud.hide();
        Main.layoutManager.addChrome(this._hud,{affectsInputRegion:false});
        this._sub=Gio.DBus.session.signal_subscribe(APP,APP,'Pulse',PATH,null,Gio.DBusSignalFlags.NONE,
            (_bus,sender,_path,_iface,_signal,params) => {
                if (params.get_type_string() !== '(ssdusb)') return;
                this._pulse(sender,...params.deepUnpack());
            });
        this._insert=Gio.DBus.session.signal_subscribe(APP,APP,'Insert',PATH,null,Gio.DBusSignalFlags.NONE,
            (_bus,_sender,_path,_iface,_signal,params)=>this._type(params.deepUnpack()[0]));
        this._preview=Gio.DBus.session.signal_subscribe(APP,APP,'Preview',PATH,null,Gio.DBusSignalFlags.NONE,
            (_bus,_sender,_path,_iface,_signal,params)=>{
                if (!this._listening || Main.sessionMode.isLocked) return;
                this._phrase=params.deepUnpack()[0];
                this._word.set_width(Math.min(460,Main.layoutManager.primaryMonitor.width-80));
                this._word.clutter_text.ellipsize=1;
                this._word.text=this._phrase;
                this._word.show();
                this._place();
            });
        const shortcut=Gio.Settings.new_with_path('org.gnome.settings-daemon.plugins.media-keys.custom-keybinding',
            '/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/lilt/');
        if (shortcut.get_string('binding')==='Hangul_Hanja' && shortcut.get_string('command')===RUN+' --toggle')
            shortcut.set_string('binding','');
        this._grabTimer=GLib.timeout_add(GLib.PRIORITY_DEFAULT,500,()=>{
            this._grabTimer=0;
            this._bind();
            return GLib.SOURCE_REMOVE;
        });
        this._owner=Gio.bus_watch_name(Gio.BusType.SESSION,APP,Gio.BusNameWatcherFlags.NONE,
            (_bus,_name,owner)=>this._ready(owner),()=>this._reset());
    }
    _bind() {
        this._action=global.display.grab_accelerator('Hangul_Hanja',Meta.KeyBindingFlags.IGNORE_AUTOREPEAT | Meta.KeyBindingFlags.TRIGGER_RELEASE);
        if (this._action) {
            Main.wm.allowKeybinding(Meta.external_binding_name_for_action(this._action),Shell.ActionMode.NORMAL);
            this._press=global.display.connect('accelerator-activated',(_display,id)=>{
                if (id!==this._action || this._down || Main.sessionMode.isLocked || Main.overview.visible) return;
                this._down=true;
                launch('--press');
            });
            this._release=global.display.connect('accelerator-deactivated',(_display,id)=>{
                if (id!==this._action || !this._down) return;
                this._down=false;
                launch('--release');
            });
        }
    }
    _ready(owner) {
        Gio.DBus.session.emit_signal(owner,PATH,APP,'ShellReady',new GLib.Variant('()',[]));
    }
    _reset() {
        this._seq++;
        this._listening=false;
        this._phrase='';
        this._word?.set_width(-1);
        this._focus=null;
        this._word?.show();
        this._time?.show();
        this._target=null;
        this._hud?.hide();
        if (this._timer) {GLib.Source.remove(this._timer);this._timer=0;}
        if (this._button) {
            this._toggle.label.text='Start dictation';
            this._cancel.hide();
            this._icon.icon_name='audio-input-microphone-symbolic';
        }
    }
    _place() {
        const m=Main.layoutManager.currentMonitor ?? Main.layoutManager.primaryMonitor;
        if (!m) return;
        const [,w]=this._hud.get_preferred_width(-1);
        const [,h]=this._hud.get_preferred_height(w);
        this._hud.set_position(Math.round(m.x+(m.width-w)/2),Math.round(m.y+m.height-h-38));
        this._hud.show();
    }
    _message(s) {
        if (!this._hud) return;
        this._word.text=s;this._time.text='';
        for (const b of this._bars) b.height=3;
        this._place();
        if(this._timer)GLib.Source.remove(this._timer);
        this._timer=GLib.timeout_add(GLib.PRIORITY_DEFAULT,1600,()=>{
            this._hud?.hide();this._timer=0;return GLib.SOURCE_REMOVE;
        });
    }
    _pulse(sender,state,model,level,sec,digest,paste) {
        if (state==='probe') {this._ready(sender);return;}
        if (state==='clear') {this._reset();return;}
        if (state==='begin') {
            this._reset();
            const [compact,style,color]=JSON.parse(digest);
            this._compact=compact;
            this._dots=style==='Dots';
            const colors={Mint:'#66efc4',Amber:'#ffc15c',White:'#ffffff'};
            this._bars.forEach((bar,i)=>{
                const tint=colors[color] || ['#78eaff','#98ceff','#b5aaff','#cb96ff','#db92ff'][Math.floor(i/5)];
                bar.style='background-color:'+tint+';border-radius:2px;';
            });
            this._listening=true;
            this._time.visible=!this._compact;
            this._word.visible=!this._compact;
            this._levels.fill(0);
            this._target=global.display.focus_window;
            this._focus=Main.inputMethod.currentFocus;
            this._toggle.label.text='Finish dictation';
            this._cancel.show();
            this._icon.icon_name='media-record-symbolic';
        }
        if (state==='busy' || state==='stop') this._listening=false;
        this._word.text=this._phrase || (state==='busy'?'Transcribing':(model.startsWith('Groq')?'Groq':'Local'));
        this._time.text=Math.floor(sec/60)+':'+String(sec%60).padStart(2,'0');
        this._levels.shift();
        this._levels.push(state==='busy'?0.28+0.22*Math.sin(GLib.get_monotonic_time()/140000):level);
        this._bars.forEach((bar,i)=>{const height=Math.min(18,26*this._levels[i]);
            bar.height=this._dots?3:Math.round(3+height);
            bar.translation_y=this._dots?(i%2?1:-1)*height*.4:0;});
        if(!this._hud.visible || this._lastWord!==this._word.text)this._place();
        this._lastWord=this._word.text;
    }
    _type(text) {
        const target=this._target;
        if (!target || global.display.focus_window!==target || Main.sessionMode.isLocked ||
            Main.overview.visible || global.stage.get_key_focus() || !this._focus ||
            this._focus!==Main.inputMethod.currentFocus ||
            /keepass|bitwarden|1password/i.test(target.get_wm_class() || '')) {
            this._message('Transcript in Lilt');
            return;
        }
        Main.inputMethod.commit(text);
    }
    disable() {
        Gio.DBus.session.signal_unsubscribe(this._insert);
        if (this._grabTimer) GLib.Source.remove(this._grabTimer);
        this._grabTimer=0;
        if (this._action) {
            global.display.disconnect(this._press);
            global.display.disconnect(this._release);
            global.display.ungrab_accelerator(this._action);
            if (this._down) launch('--cancel');
            this._down=false;
        }
        Gio.DBus.session.signal_unsubscribe(this._preview);
        Gio.DBus.session.signal_unsubscribe(this._sub);
        Gio.bus_unwatch_name(this._owner);
        this._reset();
        Main.layoutManager.removeChrome(this._hud);
        this._hud.destroy();this._button.destroy();
        this._hud=null;this._button=null;
        this._toggle=null;this._cancel=null;this._icon=null;
        this._bars=[];this._word=null;this._time=null;
    }
}
