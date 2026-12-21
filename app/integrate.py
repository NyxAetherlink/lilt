"""Per-user setup. Preserve other desktop shortcuts and extensions."""
import sys
from pathlib import Path
from gi.repository import Gio
home=Path.home()
base=home/".local/share/lilt"
if Path(__file__).resolve().parent.parent != base:
    sys.exit("Run the installed copy under ~/.local/share/lilt/app.")
app=base/"app"
launcher=home/".local/bin/lilt"
identifier="io.github.nyxaetherlink.Lilt"
uuid="lilt@nyxaetherlink.github.io"
desktop=home/".local/share/applications"/(identifier+".desktop")
icon=home/".local/share/icons/hicolor/scalable/apps"/(identifier+".svg")
ext=home/".local/share/gnome-shell/extensions"/uuid
root="org.gnome.settings-daemon.plugins.media-keys"
media=Gio.Settings.new(root)
key="custom-keybindings"
entry="/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/lilt/"
binding=Gio.Settings.new_with_path(root+".custom-keybinding",entry)
shell=Gio.Settings.new("org.gnome.shell")
enabled="enabled-extensions"
inputs = Gio.Settings.new("org.gnome.desktop.input-sources")
option = "korean:ralt_hanja"
accelerator = "Hangul_Hanja"
owned_option = base / ".right-alt-added"
command = str(launcher) + " --toggle"


def check_right_alt():
    for value in inputs.get_strv("xkb-options"):
        if value != option and ("ralt" in value or value.startswith(("altwin:", "grp:alt_"))):
            sys.exit(f"Right Alt already has a keyboard mapping ({value}).")
    if binding.get_string("command") not in ("", command):
        sys.exit("Another command owns the Lilt shortcut entry.")
    for path in media.get_strv(key):
        if path == entry:
            continue
        other = Gio.Settings.new_with_path(root + ".custom-keybinding", path)
        if other.get_string("binding").lower() in ("hangul_hanja", "alt_r"):
            sys.exit("Right Alt is already assigned to another shortcut.")


def change(settings,name,value,add):
    old=list(settings.get_strv(name))
    if (value in old)==add:return
    if add:old.append(value)
    else:old.remove(value)
    if not settings.set_strv(name,old):raise RuntimeError(name)
def remove():
    if binding.get_string("command")==str(launcher)+" --toggle":
        change(media,key,entry,False)
        for k in ["name","command","binding"]:binding.reset(k)
    change(shell,enabled,uuid,False)
    if owned_option.exists():
        change(inputs, "xkb-options", option, False)
        owned_option.unlink()
    for link,target in [(ext,base/"extension"),(icon,app/"Lilt.svg"),(launcher,app/"launcher")]:
        if link.is_symlink() and link.resolve()==target.resolve():link.unlink()
    if desktop.exists() and "Exec="+str(launcher)+"\n" in desktop.read_text():desktop.unlink()
def install():
    for link,target in [(ext,base/"extension"),(icon,app/"Lilt.svg"),(launcher,app/"launcher")]:
        if (link.is_symlink() or link.exists()) and link.resolve()!=target.resolve():
            raise RuntimeError("Already occupied: "+str(link))
    if desktop.exists() and "Exec="+str(launcher)+"\n" not in desktop.read_text():
        raise RuntimeError("Different .desktop already present")
    check_right_alt()
    for path in [desktop,icon,launcher,ext]:path.parent.mkdir(parents=True,exist_ok=True)
    (app/"launcher").chmod(0o755)
    for link,target in [(ext,base/"extension"),(icon,app/"Lilt.svg"),(launcher,app/"launcher")]:
        if not link.is_symlink():link.symlink_to(target)
    desktop.write_text((app/"Lilt.desktop").read_text().replace("@BIN@",str(launcher)))
    # GNOME needs a non-modifier symbol for a standalone Right Alt shortcut.
    if option not in inputs.get_strv("xkb-options"):
        owned_option.touch(mode=0o600)
        change(inputs, "xkb-options", option, True)

    # The running Shell extension clears the fallback when it takes the grab.
    managed = (entry in media.get_strv(key) and binding.get_string("command") == command
               and not binding.get_string("binding") and uuid in shell.get_strv(enabled))
    if not managed:
        binding.delay()
        for name, value in [("name", "Lilt dictation"), ("command", command),
                            ("binding", accelerator)]:
            if not binding.set_string(name, value):
                binding.revert()
                raise RuntimeError(name)
        binding.apply()
    change(media, key, entry, True)
    change(shell, enabled, uuid, True)
    print("Shortcut: Right Alt")
    print("Extension enabled for session startup:",uuid in shell.get_strv(enabled))
if __name__=="__main__":
    if "--remove" in sys.argv:remove()
    else:install()
    Gio.Settings.sync()
