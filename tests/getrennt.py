"""Läuft nur in der getrennten Sitzung von getrennt.sh. Spielt dort auch die Rolle des Nutzers und bestätigt die Dialoge."""
import json, os, subprocess, sys, threading, time, warnings; from pathlib import Path
warnings.filterwarnings("ignore")
if "waechter-test." not in os.environ.get("XDG_RUNTIME_DIR", ""): sys.exit("Nur über tests/getrennt.sh starten")
sys.path.insert(0, str(Path(__file__).resolve().parent)); from client import Client
import gi; gi.require_version("Atspi", "2.0"); from gi.repository import Atspi, Gio
bus = Gio.bus_get_sync(Gio.BusType.SESSION)
def ev(js):
    ok, r = bus.call_sync("org.gnome.Shell", "/org/gnome/Shell", "org.gnome.Shell", "Eval", __import__("gi.repository.GLib", fromlist=["GLib"]).Variant("(s)", (js,)), None, 0, 5000, None).unpack(); return r
def baum(a, t=0):
    yield a, t
    for i in range(a.get_child_count()):
        k = a.get_child_at_index(i)
        if k and t < 40: yield from baum(k, t + 1)
def finden(app, rolle, name):
    d = Atspi.get_desktop(0)
    for i in range(d.get_child_count()):
        a = d.get_child_at_index(i)
        if a and app in (a.get_name() or ""):
            for x, _ in baum(a):
                if rolle in x.get_role_name() and x.get_name() == name and x.get_action_iface(): yield x
ERG, MENSCH = [], {"ja": True, "schirme": 2, "fragen": []}
def pruef(was, ok, info=""): ERG.append(bool(ok)); print("ok    " if ok else "FEHLER", was, "" if ok else str(info)[:300], flush=True)
def mausklick(titel, x):
    """Klick mit einer virtuellen Maus der Shell. GTK meldet Elemente im Dialog um dessen Innenabstand (24, 32) versetzt."""
    e = x.get_component_iface().get_extents(Atspi.CoordType.WINDOW)
    ev(f"""(() => {{ const {{Clutter, GLib}} = imports.gi; const r = global.get_window_actors().map(a=>a.meta_window).find(w=>w.get_title()=='{titel}').get_frame_rect(), t = GLib.get_monotonic_time();
        globalThis._maus ??= global.stage.context.get_backend().get_default_seat().create_virtual_device(Clutter.InputDeviceType.POINTER_DEVICE);
        _maus.notify_absolute_motion(t, r.x + {e.x + 24 + 10}, r.y + {e.y + 32 + 14}); _maus.notify_button(t + 1000, 1, 1); _maus.notify_button(t + 2000, 1, 0); }})()""")
def mensch():
    """Rolle des Nutzers: Dialoge des Wächters und von GNOME beantworten."""
    while True:
        time.sleep(.25)
        try:
            if MENSCH["ja"]:
                if MENSCH.get("haken", True):
                    for x in finden("", "check box", "Ich kenne diese App und will das"):
                        if not x.get_state_set().contains(Atspi.StateType.CHECKED): mausklick("Desktop-Wächter", x); time.sleep(.5)
                for x in finden("", "button", "10 Minuten erlauben"): MENSCH["fragen"].append(time.monotonic()); x.get_action_iface().do_action(0); time.sleep(.5)
            z = [x for x in finden("xdg-desktop-portal-gnome", "switch", "Fernzugriff zulassen")]
            if z:
                z[-1].get_action_iface().do_action(0)
                for x in list(finden("xdg-desktop-portal-gnome", "toggle button", "MetaVendor"))[:MENSCH["schirme"]]: x.get_action_iface().do_action(0); time.sleep(.2)
                for x in finden("xdg-desktop-portal-gnome", "button", "Freigeben"): x.get_action_iface().do_action(0)
                time.sleep(1.5)
        except Exception: pass
Atspi.init(); threading.Thread(target=mensch, daemon=True).start()
print("Bildschirme", ev("JSON.stringify(Main.layoutManager.monitors.map(m=>[m.x,m.y,m.width,m.height]))"))
m = json.loads(json.loads(ev("JSON.stringify(Main.layoutManager.monitors.map(m=>[m.x,m.y,m.width,m.height]))")))
# Wächter an den Rand des ersten Bildschirms, Rechner frei daneben
def schieben(klasse, x, y): ev(f"global.get_window_actors().map(a=>a.meta_window).filter(w=>w.get_wm_class().includes('{klasse}')).forEach(w=>w.move_frame(true,{int(x)},{int(y)}))"); time.sleep(.6)
c = Client(); schieben("DesktopWaechter", 0, 40)
ok, t = c("launch_app", app="org.gnome.Calculator"); pruef("App starten", ok, t); w = json.loads(t)["window_id"]
def elemente():
    ok, t = c("read_elements", window_id=w)
    if not ok: raise SystemExit("read_elements: " + t)
    return json.loads(t)
def druecken(*namen):
    for n in namen:
        r = next(e["ref"] for e in elemente() if e["name"] == n and "button" in e["role"]); ok, t = c("click_element", window_id=w, ref=r)
        if not ok: return t
    return ""
def anzeige(): return " ".join(e.get("text", "") for e in elemente() if e["role"] == "text")
for i in (1, 0):
    schieben("Calculator", m[i][0] + 520, m[i][1] + 60); f = druecken("C", "7", "×", "8", "=") if i else druecken("C", "9", "×", "6", "=")
    pruef(f"Bildschirm {i + 1}: Knöpfe über Bedienelemente", not f and ("56" if i else "54") in anzeige(), f or anzeige())
    ok, b = c("screenshot", window_id=w)
    import base64, io; from PIL import Image
    g = Image.open(io.BytesIO(base64.b64decode(b))).size if ok else (0, 0); e = [x for x in elemente() if x["name"] == "C"]
    # Taste C liegt bei (56, 402) von 360x616
    ok, t = c("click", window_id=w, x=int(56 / 360 * g[0]), y=int(402 / 616 * g[1])); time.sleep(.4); pruef(f"Bildschirm {i + 1}: Klick nach Bild {g}", ok and not anzeige().strip(), t + anzeige())
    ok, t = c("type_text", window_id=w, text="3*5"); c("press_key", window_id=w, key="Return"); time.sleep(.4); pruef(f"Bildschirm {i + 1}: Tippen", ok and "15" in anzeige(), t + anzeige())
ok, t = c("click_element", window_id=w, ref="0.0.9"); pruef("Unbekanntes Element abgelehnt", not ok, t)
schieben("Calculator", 20, 60); c("screenshot", window_id=w); ok, t = c("click", window_id=w, x=60, y=300); pruef("Klick auf den Wächter abgelehnt", not ok and "Wächter" in t, t)
schieben("Calculator", 600, 60)
L = json.loads(c("list_windows")[1]); wid = next(x["window_id"] for x in L if "Waechter" in x["app"]); ok, t = c("read_elements", window_id=wid); pruef("Wächter nicht lesbar", not ok and "gesperrt" in t, t)
# Ablauf der Freigabe
n = len(MENSCH["fragen"]); time.sleep(max(0, 21 - (time.monotonic() - MENSCH["fragen"][-1]))); ok, t = c("press_key", window_id=w, key="Escape"); pruef("Nach Ablauf wird neu gefragt", ok and len(MENSCH["fragen"]) == n + 1, (t, n, len(MENSCH["fragen"])))
# Ende der Aufgabe
def zustand(): return json.loads(c("status")[1])
ok, t = c("end_control"); z = zustand(); pruef("end_control trennt alles", ok and not z["freigaben_restsekunden"] and not z["eingabe_verbunden"], z)
n = len(MENSCH["fragen"]); ok, t = c("press_key", window_id=w, key="Escape"); pruef("Danach wird neu gefragt", ok and len(MENSCH["fragen"]) == n + 1 and zustand()["eingabe_verbunden"], t)
for x in finden("", "button", "Entziehen"): x.get_action_iface().do_action(0)
time.sleep(.6); z = zustand(); pruef("Letzte Freigabe entzogen trennt auch GNOME", not z["freigaben_restsekunden"] and not z["eingabe_verbunden"], z)
c.zu(); time.sleep(.5)
# Nur ein Bildschirm geteilt
MENSCH["schirme"] = 1; c = Client(); ok, t = c("request_app", app="org.gnome.Calculator"); schieben("Calculator", m[0][0] + 600, 60); f1 = druecken("C")
schieben("Calculator", m[1][0] + 520, 60); f2 = druecken("C"); pruef("Nur ein Bildschirm geteilt: der andere wird abgelehnt", ("" in (f1, f2)) and "keinem freigegebenen" in f1 + f2, (f1, f2))
# Passwortfeld
code = "import gi;gi.require_version('Gtk','4.0');from gi.repository import Gtk;a=Gtk.Application(application_id='x.y.P')\ndef f(a):\n w=Gtk.ApplicationWindow(application=a,title='P');b=Gtk.Box(orientation=1);w.set_child(b);p=Gtk.PasswordEntry();p.set_text('geheim123');b.append(p);b.append(Gtk.Button(label='Ok'));w.present()\na.connect('activate',f);a.run([])"
p = subprocess.Popen([sys.executable, "-c", code]); time.sleep(1.5); q = json.loads(ev("JSON.stringify(global.get_window_actors().map(a=>a.meta_window).filter(w=>w.get_title()=='P').map(w=>[w.get_frame_rect().width,w.get_frame_rect().height]))")); q = json.loads(q)[0]
r = subprocess.run([sys.executable, Path(__file__).parent.parent / "elemente.py", str(p.pid), "P", str(q[0]), str(q[1])], capture_output=True, text=True).stdout; pruef("Passwort steht nicht in den Elementen", "Ok" in r and "geheim" not in r, r); p.kill()
# Not-Aus
A = Path(__file__).parent.parent; t0 = time.monotonic(); subprocess.run(["sh", A / "notaus.sh"]); d = time.monotonic() - t0
ok, t = c("press_key", window_id=w, key="Escape"); pruef(f"Not-Aus sperrt ({d:.2f} s)", d < .5 and not ok, t); c.zu()
print("ALLES OK" if all(ERG) else "FEHLER"); sys.exit(not all(ERG))
