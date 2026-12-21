#!/bin/bash
set -eu
export work="$PWD"
export HOME=$(mktemp -d)
export XDG_RUNTIME_DIR="$HOME" XDG_DATA_HOME="$HOME/data" XDG_CACHE_HOME="$HOME/cache" XDG_CONFIG_HOME="$HOME/config" XDG_STATE_HOME="$HOME/state" XDG_CURRENT_DESKTOP=GNOME GDK_BACKEND=wayland GSK_RENDERER=cairo LIBGL_ALWAYS_SOFTWARE=1 GTK_A11Y=none GIO_USE_VFS=local
unset WAYLAND_DISPLAY GNOME_KEYRING_CONTROL DBUS_SESSION_BUS_ADDRESS DISPLAY XAUTHORITY SESSION_MANAGER
mkdir -p "$HOME/.local/bin"
printf '#!/bin/sh
exec /usr/bin/python3 -Es "%s/app/lilt.py" "$@"
' "$work" > "$HOME/.local/bin/lilt"
chmod +x "$HOME/.local/bin/lilt"
mkdir -p "$XDG_DATA_HOME/gnome-shell/extensions"
cp -r "$work/extension" "$XDG_DATA_HOME/gnome-shell/extensions/lilt@nyxaetherlink.github.io"
ext="$XDG_DATA_HOME/gnome-shell/extensions/lilt@nyxaetherlink.github.io/extension.js"
sed -i '/_pulse(sender,state,model,level,sec,digest,paste) {/a\        if (state==="probe") {Main.overview.hide();} if(["probe","begin","done"].includes(state)) console.log("Lilt debug",state,global.display.focus_window?.get_title(),!!global.stage.get_key_focus(),Main.overview.visible,paste);
s/} catch {/} catch(e) { console.log("Lilt debug", e.message);/
 /_message(s) {/a\        console.log("Lilt status",s);
' "$ext"
sed -i '/this._seq = 0;/a\        this._keys=Clutter.get_default_backend().get_default_seat().create_virtual_device(Clutter.InputDeviceType.KEYBOARD_DEVICE);
 /this._ready(owner),/a\        GLib.timeout_add(GLib.PRIORITY_DEFAULT,5200,()=>{ console.log("Lilt key", this._action); this._keys.notify_key(GLib.get_monotonic_time(),100,Clutter.KeyState.PRESSED); this._keys.notify_key(GLib.get_monotonic_time(),100,Clutter.KeyState.RELEASED); return GLib.SOURCE_REMOVE; }); GLib.timeout_add(GLib.PRIORITY_DEFAULT,9200,()=>{this._keys.notify_key(GLib.get_monotonic_time(),100,Clutter.KeyState.PRESSED);this._keys.notify_key(GLib.get_monotonic_time(),100,Clutter.KeyState.RELEASED);return GLib.SOURCE_REMOVE;});
/this._phrase=params/a\                console.log("Lilt preview",this._phrase);
' "$ext"
export XDG_SESSION_TYPE=wayland WAYLAND_DISPLAY=lilt-test
timeout 42 dbus-run-session -- bash -eu <<'TEST' >checks/nest.log 2>&1 || true
gsettings set org.gnome.shell welcome-dialog-last-shown-version "99.0"
gsettings set org.gnome.shell enabled-extensions "['lilt@nyxaetherlink.github.io']"
gsettings set org.gnome.shell disable-user-extensions false
gsettings set org.gnome.desktop.interface enable-animations false
gsettings set org.gnome.desktop.input-sources xkb-options "['korean:ralt_hanja']"
gnome-shell --headless --wayland --no-x11 --sm-disable --wayland-display=lilt-test --virtual-monitor=1200x800 > checks/shell.log 2>&1 &
pid=$!
trap 'kill "$pid" || true' EXIT
export WAYLAND_DISPLAY=lilt-test
for i in {1..30}; do test -S "$XDG_RUNTIME_DIR/lilt-test" && break; sleep .25; done
sleep 3
gnome-extensions info lilt@nyxaetherlink.github.io || true
if test -f checks/way.py; then timeout 18 /usr/bin/python3 checks/way.py; fi
TEST
grep -Ev 'dbus-daemon|portal|GVFS' checks/nest.log | tail -24; grep -E -i 'lilt|JS ERROR|critical|typeerror|exception' checks/shell.log | tail -20 || true
