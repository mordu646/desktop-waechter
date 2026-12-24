import sys, unittest; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); import regeln as r

class T(unittest.TestCase):
    def test_gesperrt(self):
        for a in ("org.gnome.Ptyxis.desktop", "org.gnome.Nautilus", "org.gnome.Settings", "org.mozilla.firefox", "google-chrome",
                  "com.bitwarden.desktop", "org.keepassxc.KeePassXC", "com.anthropic.Claude", "bid.mordulab.DesktopWaechter", "", None):
            self.assertIsNotNone(r.sperrgrund(a), a)
            with self.assertRaises(PermissionError): r.Freigaben().erteilen(a)
    def test_frei(self):
        for a in ("org.gnome.TextEditor", "org.gnome.Calculator", "org.libreoffice.LibreOffice.writer", "org.gimp.GIMP"): self.assertIsNone(r.sperrgrund(a), a)
    def test_ablauf(self):
        t = [0]; f = r.Freigaben(600, lambda: t[0]); a = "org.gnome.TextEditor"
        self.assertEqual(f.status(a), "fehlt"); f.erteilen(a + ".desktop"); self.assertEqual(f.status(a), "ok")
        t[0] = 600; self.assertEqual(f.status(a), "abgelaufen"); f.erteilen(a); self.assertEqual(f.status(a), "ok")
        f.alle_entziehen(); self.assertEqual(f.status(a), "fehlt")
    def test_tasten(self):
        self.assertEqual(r.kombination("ctrl+s"), ([29], "s")); self.assertEqual(r.kombination("shift+End"), ([42], 107))
        self.assertEqual(r.kombination("alt+F4"), ([56], 62)); self.assertEqual(r.kombination("+"), ([], "+"))
        for k in ("super+a", "meta+l", "alt+tab", "alt+F2", "ctrl+alt+Delete", "ctrl+alt+t", "alt+Escape", "super+ctrl+Escape", "alt+shift+tab", "alt+space"):
            with self.assertRaises(PermissionError, msg=k): r.kombination(k)
        for k in ("", "ctrl+", "ctrl+quatsch"):
            with self.assertRaises(ValueError, msg=k): r.kombination(k)
    def test_punkt(self):
        b = dict(x=432, y=243, width=1057, height=632)
        x, y = r.bild_zu_desktop(0, 0, (1400, 837), b); self.assertTrue(432 <= x < 433 and 243 <= y < 244)
        with self.assertRaises(ValueError): r.bild_zu_desktop(1400, 5, (1400, 837), b)
    def test_rahmen(self):
        b = dict(x=10, y=10, width=100, height=50); self.assertTrue(r.im_rahmen(10, 10, b)); self.assertTrue(r.im_rahmen(8, 20, b)); self.assertFalse(r.im_rahmen(120, 20, b))
unittest.main()
