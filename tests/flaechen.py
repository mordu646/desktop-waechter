"""Zweiter Teil der getrennten Tests: unbekannte Apps, Arbeitsflächen, verdeckte Fenster, Flatpak. Aufruf: PROBE=flaechen tests/getrennt.sh"""
import os; from pathlib import Path
_s = (Path(__file__).parent / "getrennt.py").read_text(); exec(_s[:_s.index("c = Client(); schieben(")])
D = Path(os.environ["D"]); T = Path(__file__).parent
# Kleines Programm mit einem Textfeld, das jeden Stand in eine Datei schreibt
PROG = """import sys, gi; gi.require_version('Gtk', '4.0'); from gi.repository import Gtk
a = Gtk.Application(application_id=sys.argv[1])
def f(a):
    w = Gtk.ApplicationWindow(application=a, title=sys.argv[2], default_width=500, default_height=300); b = Gtk.Box(orientation=1); w.set_child(b)
    t = Gtk.TextView(vexpand=True, wrap_mode=1); u = t.get_buffer()
    u.connect('changed', lambda u: open(sys.argv[3], 'w').write(u.get_text(u.get_start_iter(), u.get_end_iter(), False)))
    k = Gtk.Button(label='Leeren'); k.connect('clicked', lambda _: (u.set_text(''), t.grab_focus())); b.append(k); b.append(t); w.present(); t.grab_focus()
a.connect('activate', f); a.run([])
"""
(D / "prog.py").write_text(PROG); prozesse = []
def start(app, titel): prozesse.append(subprocess.Popen([sys.executable, D / "prog.py", app, titel, D / (titel + ".txt")])); time.sleep(1.5); js(titel, "move_frame(true,100,100)")      # auf dem Hauptbildschirm, auf den anderen gelten Fenster für alle Arbeitsflächen
def inhalt(titel): p = D / (titel + ".txt"); return p.read_text() if p.exists() else ""
F = "global.get_window_actors().map(a=>a.meta_window).find(w=>w.get_title()=='{}')"
def js(titel, was): return ev(F.format(titel) + "." + was)
def aktiv(titel): ev(f"Main.activateWindow({F.format(titel)})"); time.sleep(.6)
def flaeche(): return int(ev("global.workspace_manager.get_active_workspace_index()"))
def fid(titel):
    r = json.loads(ev("JSON.stringify(global.get_window_actors().map(a=>a.meta_window).map(w=>[w.get_title(),w.get_id()]))")); return next(i for t, i in json.loads(r) if t == titel)
def dialog(titel): return any(True for _ in knoepfe(titel))
def knoepfe(name):
    for x, _ in (y for i in range(Atspi.get_desktop(0).get_child_count()) for y in baum(Atspi.get_desktop(0).get_child_at_index(i))):
        if name in (x.get_name() or ""): yield x
def wechsel(antwort):
    """Beantwortet die Frage nach dem Wechsel der Arbeitsfläche."""
    def lauf():
        for _ in range(40):
            time.sleep(.2)
            for x in finden("", "button", antwort): x.get_action_iface().do_action(0); return
    t = threading.Thread(target=lauf, daemon=True); t.start(); return t

schieben("DesktopWaechter", 1400, 40); c = Client()
# 1. Unbekannte Apps
(D / "data/applications/com.example.Konsole9.desktop").write_text("[Desktop Entry]\nType=Application\nName=Nebula\nExec=true\nCategories=System;TerminalEmulator;\n")
(D / "data/applications/com.example.Surf.desktop").write_text("[Desktop Entry]\nType=Application\nName=Surf\nExec=true\nMimeType=x-scheme-handler/https;\n")
time.sleep(.3)
for a in ("com.example.Konsole9", "com.example.Surf"): ok, t = c("request_app", app=a); pruef(f"{a} ohne Eintrag in der Namensliste gesperrt", not ok and "gesperrt" in t, t)
start("com.example.Ziel", "Ziel"); w = fid("Ziel"); MENSCH["haken"] = False; r = []
th = threading.Thread(target=lambda: r.append(c("screenshot", window_id=w))); th.start(); time.sleep(2.5)
pruef("Warnung bei unbekannter App", dialog("Unbekannte App"))
k = [x for x in finden("", "button", "10 Minuten erlauben")]; pruef("Ohne Häkchen kein Ja", not r and k and not k[0].get_state_set().contains(Atspi.StateType.SENSITIVE), r)
MENSCH["haken"] = True; th.join(15); pruef("Mit Häkchen geht es weiter", bool(r) and r[0][0], r and r[0][1][:200])
start("com.example.xterm9", "Tarnung"); ok, t = c("screenshot", window_id=fid("Tarnung")); pruef("Terminal ohne .desktop-Datei gesperrt", not ok and "Terminal" in t, t); prozesse[-1].kill(); time.sleep(.5)
ok, t = c("type_text", window_id=w, text="abc"); time.sleep(.3); pruef("Tippen", ok and inhalt("Ziel") == "abc", (t, inhalt("Ziel")))

# 2. Arbeitsflächen: App auf 1, der Nutzer auf 3
start("com.example.Nutzer", "Nutzer"); js("Nutzer", "change_workspace_by_index(1,true)"); start("com.example.Dritt", "Dritt"); js("Dritt", "change_workspace_by_index(2,true)")
aktiv("Nutzer"); da = flaeche(); pruef("Nutzer ist auf anderer Arbeitsfläche", da > 0, da)
t0 = wechsel("Nicht jetzt"); ok, t = c("type_text", window_id=w, text="falsch"); t0.join(); time.sleep(.3)
pruef("Abgelehnter Wechsel: nichts getippt, Arbeitsfläche bleibt", not ok and flaeche() == da and not inhalt("Nutzer") and inhalt("Ziel") == "abc", (t, flaeche(), inhalt("Nutzer")))
t0 = wechsel("Wechseln"); ok, t = c("type_text", window_id=w, text="def"); t0.join(); time.sleep(.3)
pruef("Erlaubter Wechsel tippt in die App", ok and flaeche() == 0 and inhalt("Ziel") == "abcdef" and not inhalt("Nutzer"), (t, flaeche(), inhalt("Ziel"), inhalt("Nutzer")))
c("end_control"); time.sleep(.6); pruef("Danach zurück auf die Arbeitsfläche des Nutzers", flaeche() == da, flaeche())
# Der Nutzer wechselt mitten im Tippen weg, zehnmal zu verschiedenen Zeiten
aktiv("Ziel"); c("type_text", window_id=w, text="."); verirrt, abgebrochen = 0, 0
for i in range(10):
    aktiv("Ziel"); r = []; th = threading.Thread(target=lambda: r.append(c("type_text", window_id=w, text="x" * 200))); th.start(); time.sleep(.45 + i * .037)
    ev(f"Main.activateWindow({F.format('Nutzer')})"); th.join(20); time.sleep(.15); abgebrochen += not r[0][0]; verirrt = len(inhalt("Nutzer"))
# Zwischen Prüfung und Tastendruck bleiben wenige Millisekunden, mehr als ein Zeichen je Wechsel darf es nie sein.
pruef(f"Wechsel mitten im Tippen bricht ab ({abgebrochen}/10), {verirrt} Zeichen beim Nutzer gelandet", abgebrochen == 10 and verirrt <= 2, (abgebrochen, verirrt, r))

# Mit Tastatur: Solange Super gehalten wird, tippt der Wächter nicht. Dort darf gar nichts durchrutschen.
aktiv("Ziel"); c("type_text", window_id=w, text="."); vor, abgebrochen = len(inhalt("Nutzer")), 0
def super_(an): ev(f"(() => {{ const {{Clutter, GLib}} = imports.gi; globalThis._tast ??= global.stage.context.get_backend().get_default_seat().create_virtual_device(Clutter.InputDeviceType.KEYBOARD_DEVICE); _tast.notify_key(GLib.get_monotonic_time(), 125, {an}); }})()")
for i in range(10):
    aktiv("Ziel"); r = []; th = threading.Thread(target=lambda: r.append(c("type_text", window_id=w, text="x" * 200))); th.start(); time.sleep(.45 + i * .037)
    super_(1); time.sleep(.06); ev(f"Main.activateWindow({F.format('Nutzer')})"); time.sleep(.05); super_(0); th.join(20); time.sleep(.3); abgebrochen += not r[0][0]
    if ev("Main.overview.visible") == "true": ev("Main.overview.hide()"); time.sleep(.5)
pruef("Wechsel per Tastatur: kein Zeichen beim Nutzer", len(inhalt("Nutzer")) == vor, (abgebrochen, len(inhalt("Nutzer")) - vor))

# 3. Fremdes Fenster über der App
aktiv("Ziel"); js("Ziel", "move_frame(true,100,100)"); js("Nutzer", "change_workspace_by_index(0,true)"); js("Nutzer", "make_above()"); js("Nutzer", "move_frame(true,300,200)"); aktiv("Ziel")
ok, b = c("screenshot", window_id=w); import base64, io; from PIL import Image
g = Image.open(io.BytesIO(base64.b64decode(b))).convert("RGB") if ok else None
pruef("Fremdes Fenster im Bild abgedeckt", ok and g.getpixel((int(g.size[0] * .8), int(g.size[1] * .8))) == (128, 128, 128) and g.getpixel((int(g.size[0] * .1), int(g.size[1] * .6))) != (128, 128, 128), ok or b)
if ok:
    ok, t = c("click", window_id=w, x=int(g.size[0] * .8), y=int(g.size[1] * .8)); pruef("Klick auf das fremde Fenster abgelehnt", not ok and "anderes Fenster" in t, t)
    ok, t = c("click", window_id=w, x=int(g.size[0] * .1), y=int(g.size[1] * .6)); pruef("Klick daneben geht", ok, t)
js("Nutzer", "unmake_above()"); aktiv("Ziel"); c("end_control")

# 3b. Elemente in einem Dialog: GTK meldet sie dort versetzt, sie müssen trotzdem genau stimmen
(D / "dlg.py").write_text("""import gi; gi.require_version('Gtk','4.0'); gi.require_version('Adw','1'); from gi.repository import Gtk, Adw
a = Adw.Application(application_id='com.example.Dlg'); aus = lambda *z: open(sys.argv[1], 'a').write(' '.join(map(str, z)) + '|')
import sys
def f(a):
    w = Adw.ApplicationWindow(application=a, title='Dlg', default_width=600, default_height=600); w.set_content(Gtk.Label(label='x')); w.present()
    d = Adw.AlertDialog(heading='Hallo', body='Text', prefer_wide_layout=False); [d.add_response(x, x) for x in ('Eins', 'Zwei', 'Drei')]
    b = Gtk.Box(orientation=1); k = Gtk.CheckButton(label='Kasten', halign=3); k.connect('toggled', lambda k: aus('k', k.get_active())); e = Gtk.Entry(); e.connect('changed', lambda e: aus('e', e.get_text()))
    b.append(k); b.append(e); d.set_extra_child(b); d.connect('response', lambda _, r: aus('r', r)); d.present(w)
a.connect('activate', f); a.run([])
""")
prozesse.append(subprocess.Popen([sys.executable, D / "dlg.py", D / "dlg.txt"])); time.sleep(2); w2 = fid("Dlg"); aktiv("Dlg")
def dlg(rolle, name=None):
    L = json.loads(c("read_elements", window_id=w2)[1]); x = next(e for e in L if e["role"] == rolle and name in (None, e["name"])); return c("click_element", window_id=w2, ref=x["ref"])
ok, t = dlg("check box", "Kasten"); pruef("Kästchen im Dialog: unsichere Lage wird nicht geklickt", not ok and "nicht sicher" in t and not inhalt("dlg"), (t, inhalt("dlg")))
ok, t = dlg("button", "Zwei"); time.sleep(.4); pruef("Richtiger Knopf im Dialog", ok and inhalt("dlg").endswith("r Zwei|"), (t, inhalt("dlg"))); prozesse[-1].kill(); time.sleep(.3)

# 4. Flatpak, gebaut aus der vorhandenen GNOME-Laufzeit, nur im Testordner
if "org.gnome.Platform" in subprocess.run(["flatpak", "list", "--runtime", "--columns=application"], capture_output=True, text=True).stdout:
    env = os.environ | {"HOME": str(D / "home"), "FLATPAK_USER_DIR": str(D / "flatpak")}; (D / "home").mkdir(exist_ok=True); L = []
    def f(*a): r = subprocess.run(["flatpak", *a], env=env, capture_output=True, text=True); L.append((a[0], r.returncode, r.stderr[-300:])); return r
    v = subprocess.run("flatpak list --runtime --columns=application,branch | awk '$1==\"org.gnome.Platform\"{print $2; exit}'", shell=True, capture_output=True, text=True).stdout.strip()
    for app, name, kat in (("com.example.FlatZiel", "FlatZiel", "Utility;"), ("com.example.FlatNetz", "FlatNetz", "Network;WebBrowser;")):
        B = D / ("bau-" + name); f("build-init", str(B), app, "org.gnome.Platform", "org.gnome.Platform", v)
        (B / "files/bin").mkdir(parents=True, exist_ok=True); (B / "files/bin/prog.py").write_text(PROG); (B / "files/share/applications").mkdir(parents=True, exist_ok=True)
        (B / f"files/bin/{name}").write_text(f"#!/bin/sh\nexec python3 /app/bin/prog.py {app} {name} {D}/{name}.txt\n"); (B / f"files/bin/{name}").chmod(0o755)
        (B / f"files/share/applications/{app}.desktop").write_text(f"[Desktop Entry]\nType=Application\nName={name}\nExec={name}\nCategories={kat}\n")
        f("build-finish", str(B), f"--command={name}", "--socket=wayland", "--share=ipc", f"--filesystem={D}"); f("build-export", str(D / "repo"), str(B))
        f("--user", "remote-add", "--if-not-exists", "--no-gpg-verify", "test", str(D / "repo")); f("--user", "install", "-y", "--no-deps", "test", app)
        q = D / f"flatpak/exports/share/applications/{app}.desktop"
        if q.exists(): (D / f"data/applications/{app}.desktop").symlink_to(q)
    time.sleep(6)      # die Shell liest neue Apps erst nach ein paar Sekunden ein
    pruef("Flatpak gebaut", all(x[1] == 0 for x in L), [x for x in L if x[1]])
    ok, t = c("request_app", app="com.example.FlatNetz"); pruef("Flatpak-Browser gesperrt", not ok and "Browser" in t, t)
    p = subprocess.Popen(["flatpak", "--user", "run", "com.example.FlatZiel"], env=env, stderr=open(D / "fp.log", "w")); time.sleep(4)
    try: w = fid("FlatZiel")
    except StopIteration: w = 0; pruef("Flatpak startet", False, (D / "fp.log").read_text())
    if w:
        x = next(x for x in json.loads(c("list_windows")[1]) if x["window_id"] == w); pruef("Flatpak hat die richtige App-Kennung", x["app"] == "com.example.FlatZiel", x)
        ok, t = c("type_text", window_id=w, text="flatpak ok"); time.sleep(.3); pruef("Tippen in Flatpak", ok and inhalt("FlatZiel") == "flatpak ok", (t, inhalt("FlatZiel")))
        ok, b = c("screenshot", window_id=w); pruef("Bild von Flatpak", ok, b[:200])
        ok, t = c("read_elements", window_id=w); pruef("Bedienelemente von Flatpak", ok and "Leeren" in t, t)
        if ok:
            ref = next(e["ref"] for e in json.loads(t) if e["name"] == "Leeren"); ok, t = c("click_element", window_id=w, ref=ref); time.sleep(.3); pruef("Klick auf Element in Flatpak", ok and inhalt("FlatZiel") == "", (t, inhalt("FlatZiel")))
    p.terminate(); f("kill", "com.example.FlatZiel")
else: print("--     Flatpak nicht geprüft, GNOME-Laufzeit fehlt")
for p in prozesse: p.kill()
c.zu(); print("ALLES OK" if all(ERG) else "FEHLER"); sys.exit(not all(ERG))
