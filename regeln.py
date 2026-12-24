"""Regeln des Wächters: welche App, wie lange, welche Tasten. Reine Logik ohne GTK, daher gut testbar."""
import re, time

VERSION = "0.2.3"
WIKI = "https://wiki.mordulab.bid"
REPO = "https://github.com/mordu646/desktop-waechter"

FREIGABE_SEKUNDEN = 600      # danach fragt der Wächter nach, ob es weitergehen soll
MAX_TEXT = 5000

# Diese Apps gibt der Wächter nie frei, auch nicht auf Nachfrage.
GESPERRT = [
    (r"ptyxis|gnome-?terminal|org\.gnome\.console|kgx|konsole|xterm|alacritty|kitty|ghostty|wezterm|tilix|foot|blackbox|terminal", "Terminal"),
    (r"nautilus|dolphin|thunar|nemo|pcmanfm|org\.gnome\.files", "Dateiverwaltung"),
    (r"org\.gnome\.settings|gnome-control-center|systemsettings|tweaks|dconf|extension", "Einstellungen"),
    (r"firefox|chrom|brave|vivaldi|opera|epiphany|org\.gnome\.epiphany|librewolf|zen[-_.]?browser|edge|falkon|tor-?browser", "Browser"),
    (r"password|passwor|keepass|bitwarden|1password|secrets|seahorse|proton.?pass|enpass|authenticator|kwallet", "Passwort-App"),
    (r"software|discover|anaconda|polkit|gparted|disks|virt-manager|boxes", "Systemwerkzeug"),
    (r"claude|desktopwaechter|desktopsteuerung", "Claude oder Wächter selbst"),
    (r"portal", "Freigabe-Dialog"),
]


def app_id(roh):
    """Einheitliche App-ID ohne .desktop."""
    return re.sub(r"\.desktop$", "", (roh or "").strip())


def sperrgrund(app):
    a = app_id(app)
    if not a: return "unbekannte App"
    return next((g for muster, g in GESPERRT if re.search(muster, a, re.I)), None)


class Freigaben:
    def __init__(self, sekunden=FREIGABE_SEKUNDEN, uhr=time.monotonic):
        self.sekunden, self.uhr, self.bis = sekunden, uhr, {}

    def erteilen(self, app):
        g = sperrgrund(app)
        if g: raise PermissionError(f"{app} ist gesperrt ({g})")
        self.bis[app_id(app)] = self.uhr() + self.sekunden

    def status(self, app):
        """'gesperrt', 'fehlt', 'abgelaufen' oder 'ok'"""
        if sperrgrund(app): return "gesperrt"
        b = self.bis.get(app_id(app))
        return "fehlt" if b is None else "ok" if self.uhr() < b else "abgelaufen"

    def rest(self): return {a: max(0, int(b - self.uhr())) for a, b in self.bis.items()}
    def entziehen(self, app): self.bis.pop(app_id(app), None)
    def alle_entziehen(self): self.bis.clear()


MODS = {"ctrl": 29, "strg": 29, "shift": 42, "umschalt": 42, "alt": 56}
TASTEN = {"enter": 28, "return": 28, "tab": 15, "escape": 1, "esc": 1, "backspace": 14, "delete": 111, "entf": 111,
          "home": 102, "pos1": 102, "end": 107, "ende": 107, "pageup": 104, "pagedown": 109, "up": 103, "down": 108,
          "left": 105, "right": 106, "space": 57, "insert": 110,
          **{f"f{i}": 58 + i for i in range(1, 11)}, "f11": 87, "f12": 88}


def kombination(s):
    """'ctrl+s' -> ([Modifier-Codes], Taste). Taste ist ein Code (int) oder ein einzelnes Zeichen (str).

    Verboten ist alles, was aus der App hinausführt: Super, Alt+Tab, Alt+F1/F2, Strg+Alt+..."""
    teile = [t.strip().lower() for t in s.split("+")] if s != "+" else ["+"]
    *mods, taste = teile
    if not taste: raise ValueError(f"Ungültige Taste: {s}")
    for m in mods:
        if m not in MODS: raise PermissionError(f"Zusatztaste nicht erlaubt: {m}")
    codes = list(dict.fromkeys(MODS[m] for m in mods))
    if 56 in codes and (29 in codes or taste in ("tab", "escape", "esc", "space", "f1", "f2", "enter", "return")
                        or taste in TASTEN and taste.startswith("f") and taste != "f4"):
        raise PermissionError(f"Kombination nicht erlaubt: {s}")
    if taste in TASTEN: return codes, TASTEN[taste]
    if len(taste) == 1: return codes, taste
    raise ValueError(f"Unbekannte Taste: {taste}")


def bild_zu_desktop(x, y, bild, rahmen):
    """Bildpunkt im Fensterbild -> logische Desktop-Koordinate."""
    if not (0 <= x < bild[0] and 0 <= y < bild[1]): raise ValueError("Punkt liegt außerhalb des Fensterbilds")
    return rahmen["x"] + (x + .5) * rahmen["width"] / bild[0], rahmen["y"] + (y + .5) * rahmen["height"] / bild[1]


def im_rahmen(x, y, r, rand=4):
    return r["x"] - rand <= x < r["x"] + r["width"] + rand and r["y"] - rand <= y < r["y"] + r["height"] + rand
