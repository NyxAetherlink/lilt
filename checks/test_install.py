"""Exercise the installer without changing desktop settings."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class InstallTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        self.env = dict(os.environ, HOME=tmp.name, GSETTINGS_BACKEND="keyfile",
                        XDG_CONFIG_HOME=str(home / ".config"))
        base = home / ".local/share/lilt"
        root = Path(__file__).resolve().parents[1]
        for folder in ("app", "extension"):
            shutil.copytree(root / folder, base / folder)
        self.installer = str(base / "app/integrate.py")
        self.inputs = "org.gnome.desktop.input-sources"
        self.media = "org.gnome.settings-daemon.plugins.media-keys"
        self.entry = self.media + ".custom-keybinding:/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/lilt/"

    def settings(self, *args):
        return subprocess.check_output(["gsettings", *args], env=self.env, text=True).strip()

    def install(self, *args):
        subprocess.run([sys.executable, self.installer, *args], env=self.env,
                       capture_output=True, check=True)

    def test_upgrade_and_remove(self):
        self.settings("set", self.inputs, "xkb-options", "['caps:escape']")
        self.install()
        self.assertEqual(self.settings("get", self.entry, "binding"), "'Hangul_Hanja'")
        self.settings("set", self.entry, "binding", "<Super><Shift>v")
        self.install()
        self.assertEqual(self.settings("get", self.entry, "binding"), "'Hangul_Hanja'")
        self.assertEqual(self.settings("get", self.inputs, "xkb-options").count("ralt_hanja"), 1)
        self.settings("set", self.entry, "binding", "''")
        self.install()
        self.assertEqual(self.settings("get", self.entry, "binding"), "''")
        self.install("--remove")
        self.assertEqual(self.settings("get", self.inputs, "xkb-options"), "['caps:escape']")

    def test_existing_mapping(self):
        self.settings("set", self.inputs, "xkb-options", "['korean:ralt_hanja']")
        self.install()
        self.install("--remove")
        self.assertIn("ralt_hanja", self.settings("get", self.inputs, "xkb-options"))

    def test_conflict(self):
        self.settings("set", self.inputs, "xkb-options", "['compose:ralt']")
        with self.assertRaises(subprocess.CalledProcessError):
            self.install()
        self.assertEqual(self.settings("get", self.inputs, "xkb-options"), "['compose:ralt']")


if __name__ == "__main__":
    unittest.main()
