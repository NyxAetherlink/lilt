"""Run python3 packaging/build.py from a clean checkout on Debian 13."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

src = Path(__file__).resolve().parents[1]
version = "1.0.0~beta1"
app_id = "io.github.nyxaetherlink.Lilt"
output = src / "dist" / "lilt_1.0.0-beta.1_all.deb"
output.parent.mkdir(exist_ok=True)


def put(name, text, executable=False):
    file = root / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text)
    file.chmod(0o755 if executable else 0o644)


def packaged(name):
    code = (src / "app" / name).read_text()
    data = 'Path.home()/".local/share/lilt-deb"'
    if name == "models.py":
        code = code.replace("Path(__file__).resolve().parent.parent", data)
    if name == "offline.py":
        code = code.replace("Path(__file__).resolve().parent.parent", data)
    if name == "engine.py":
        code = code.replace('BASE/"models"', data+'/"models"')
    if name == "lilt.py":
        code = code.replace('version="1.0"', 'version="1.0.0-beta.1"')
    if name == "integrate.py":
        # Reuse the shortcut conflict checks and ownership marker. dpkg owns
        # all desktop files, so no per-user copies or symlinks are needed.
        code = code[:code.index("base=")] + '''base=home/".local/share/lilt-deb"
launcher=Path("/usr/bin/lilt")
''' + code[code.index("uuid="):]
        code = code[:code.index("desktop=")] + code[code.index("root="):]
        code = code[:code.index("    for link,target")] + '''
def install():
    check_right_alt()
    if (home/".local/share/gnome-shell/extensions"/uuid).exists():
        sys.exit("Remove the previous per-user Lilt extension before enabling the packaged shortcut.")
''' + code[code.index("    # GNOME needs"):]
    compile(code, name, "exec")
    return code


with TemporaryDirectory() as folder:
    root = Path(folder) / "pkg"
    put("usr/bin/lilt", (src / "packaging/lilt").read_text(), True)
    for name in ("lilt", "engine", "offline", "models", "prefs", "integrate",
                 "capture", "indicator", "typing_output"):
        put(f"usr/share/lilt/app/{name}.py", packaged(name + ".py"))
    put("usr/share/lilt/app/style.css", (src / "app/style.css").read_text())
    put(f"usr/share/icons/hicolor/scalable/apps/{app_id}.svg", (src / "app/Lilt.svg").read_text())
    desktop = (src / "app/Lilt.desktop").read_text().replace("@BIN@", "/usr/bin/lilt")
    desktop = desktop.replace("Toggle;Preferences;", "Toggle;Preferences;Setup;")
    desktop += "\n[Desktop Action Setup]\nName=Set up Right Alt\nExec=/usr/bin/lilt --setup\n"
    put(f"usr/share/applications/{app_id}.desktop", desktop)
    for name in ("extension.js", "stylesheet.css", "metadata.json"):
        text = (src / "extension" / name).read_text()
        if name == "extension.js":
            old = "GLib.build_filenamev([GLib.get_home_dir(), '.local', 'bin', 'lilt'])"
            assert old in text
            text = text.replace(old, "'/usr/bin/lilt'")
        put("usr/share/gnome-shell/extensions/lilt@nyxaetherlink.github.io/" + name, text)
    put("usr/share/doc/lilt/README.md", (src / "README.md").read_text())
    put("DEBIAN/control", f"""Package: lilt
Version: {version}
Section: utils
Priority: optional
Architecture: all
Maintainer: NyxAetherlink <NyxAetherlink@users.noreply.github.com>
Homepage: https://nickkronner.com/lilt
Depends: python3 (>= 3.11), python3-gi, python3-gi-cairo, python3-cairo, python3-requests, python3-pip, gir1.2-gtk-4.0, gir1.2-gtk-3.0, gir1.2-adw-1 (>= 1.5), gir1.2-secret-1, gir1.2-ibus-1.0, pipewire-bin, ibus, zenity, gnome-shell (>= 46), gnome-settings-daemon
Recommends: espeak-ng, ffmpeg, gnome-keyring
Description: Voice dictation for GNOME
 Dictate at the cursor with local Whisper or a cloud provider.
 Right Alt integration requires GNOME 48. Models are downloaded separately.
""")
    for item in root.rglob("*"):
        if item.is_dir():
            item.chmod(0o755)
    root.chmod(0o755)
    env = dict(os.environ, SOURCE_DATE_EPOCH="1767225600")
    subprocess.run(["dpkg-deb", "--root-owner-group", "--build", root, output], env=env, check=True)
