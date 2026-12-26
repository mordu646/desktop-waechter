#!/usr/bin/env python3
"""Liest die Bedienelemente eines einzelnen Fensters über AT-SPI. Läuft als eigener Prozess, damit eine hängende App
nur diesen Prozess aufhält. Aufruf: elemente.py PID TITEL BREITE HÖHE [REF ROLLE NAME [tun]]. Gibt JSON aus."""
import json, sys, warnings
warnings.filterwarnings("ignore")
import gi
gi.require_version("Atspi", "2.0")
from gi.repository import Atspi

HOECHSTENS, KNOTEN, TIEFE = 250, 4000, 60
S = Atspi.StateType
BEDIENBAR = {"button", "push button", "toggle button", "check box", "radio button", "switch", "combo box", "link", "menu item",
             "check menu item", "radio menu item", "menu", "page tab", "list item", "tree item", "table cell", "slider",
             "spin button", "text", "entry", "password text", "terminal", "document text", "tool bar item", "icon"}
LESBAR = {"label", "heading", "static", "paragraph", "status bar", "notification", "alert", "image", "progress bar"}


def kinder(a):
    for i in range(min(a.get_child_count(), 1000)):
        k = a.get_child_at_index(i)
        if k is not None: yield i, k


def lage(a):
    c = a.get_component_iface()
    if not c: return None
    e = c.get_extents(Atspi.CoordType.WINDOW); return (e.x, e.y, e.width, e.height)


def flatpak(pid):
    """Nummer der laufenden Flatpak-Instanz oder None. Flatpaks melden sich über einen Vermittler mit eigener PID,
    der dieselbe Nummer trägt."""
    try: z = open(f"/proc/{pid}/root/.flatpak-info").read()
    except OSError: return None
    return next((x[12:].strip() for x in z.splitlines() if x.startswith("instance-id=")), None)


def rahmen(pid, titel, b, h):
    """Das AT-SPI-Fenster, das zum GNOME-Fenster passt. Nur Fenster genau dieses Prozesses oder Flatpaks."""
    d, passt, nummer = Atspi.get_desktop(0), [], flatpak(pid)
    for _, app in kinder(d):
        try:
            p = app.get_process_id()
            if p != pid and not (nummer and flatpak(p) == nummer): continue
            for _, f in kinder(app):
                l = lage(f)
                if l and (f.get_name() or "") == titel and abs(l[2] - b) <= 2 and abs(l[3] - h) <= 2: passt.append(f)
        except Exception: continue
    if not passt: raise LookupError("Diese App meldet für das Fenster keine Bedienelemente. Mit screenshot und click weitermachen.")
    if len(passt) > 1:
        aktiv = [f for f in passt if f.get_state_set().contains(S.ACTIVE)]
        if len(aktiv) != 1: raise LookupError("Mehrere gleiche Fenster, Bedienelemente nicht eindeutig. Mit screenshot und click weitermachen.")
        passt = aktiv
    return passt[0]


def beschreiben(a, ref, b, h):
    rolle = a.get_role_name() or ""; z = a.get_state_set(); l = lage(a)
    if not l or l[2] < 2 or l[3] < 2 or not z.contains(S.SHOWING): return None
    # Mitte des sichtbaren Teils, damit ein Klick nie außerhalb des Fensters landet.
    x0, y0, x1, y1 = max(0, l[0]), max(0, l[1]), min(b, l[0] + l[2]), min(h, l[1] + l[3])
    if x1 - x0 < 2 or y1 - y0 < 2: return None
    editierbar = z.contains(S.EDITABLE); bedienbar = rolle in BEDIENBAR or editierbar
    if not bedienbar and rolle not in LESBAR: return None
    e = {"ref": ref, "role": rolle, "name": (a.get_name() or "")[:120], "punkt": [(x0 + x1) / 2, (y0 + y1) / 2]}
    t = a.get_text_iface()
    if t and rolle != "password text":
        s = Atspi.Text.get_text(t, 0, min(200, Atspi.Text.get_character_count(t)))
        if s and s != e["name"]: e["text"] = s
    st = [n for n, s in (("focused", S.FOCUSED), ("checked", S.CHECKED), ("pressed", S.PRESSED), ("selected", S.SELECTED), ("expanded", S.EXPANDED)) if z.contains(s)]
    if bedienbar and not z.contains(S.SENSITIVE): st.append("disabled")
    if editierbar: st.append("editable")
    if st: e["states"] = st
    if not bedienbar and not e["name"] and "text" not in e: return None
    e["_b"] = bedienbar; return e


def alle(f, b, h):
    aus, zahl = [], 0
    stapel = [(f, "", None, 0)]
    while stapel and len(aus) < HOECHSTENS and zahl < KNOTEN:
        a, ref, oben, t = stapel.pop(); zahl += 1
        try:
            e = beschreiben(a, ref, b, h) if ref else None
            # Die Beschriftung eines Knopfs steht schon in seinem Namen.
            if e and not e["_b"] and oben and oben["name"] == e["name"]: e = None
            if e: aus.append(e)
            if t < TIEFE:
                stapel += reversed([(k, f"{ref}.{i}" if ref else str(i), e if e and e["_b"] else oben, t + 1) for i, k in kinder(a)])
        except Exception: continue
    for e in aus: del e["_b"]
    return aus, bool(stapel)


def gtk4(f):
    a = f.get_application(); return bool(a) and a.get_toolkit_name() == "GTK" and (a.get_toolkit_version() or "").startswith("4")


def ausloesen(a, e, b, h):
    """GTK 4 lässt bei der Lage die Innenabstände weg, in Dialogen läge ein Klick bis zu einem Knopf daneben.
    Deshalb löst das Element seine Aktion selbst aus. Nach Lage geklickt wird nur, was so groß ist, dass es trotzdem sicher trifft."""
    i = a.get_action_iface()
    if e["role"] != "label" and i and i.get_n_actions() and (i.get_action_name(0) or "").lower() in ("click", "activate", "press", "toggle"):
        return i.do_action(0)
    l = lage(a)
    if l[2] < 160 or l[3] < 200: unklar()
    return False


def unklar(): raise LookupError("Die Lage dieses Elements ist nicht sicher. Mit screenshot und click weitermachen.")


def eines(f, ref, rolle, name, b, h, tun=""):
    a = f
    for i in ref.split("."):
        a = a.get_child_at_index(int(i)) if a else None
    e = beschreiben(a, ref, b, h) if a else None
    if not e or e["role"] != rolle or e["name"] != name: raise LookupError("Das Element ist nicht mehr da. read_elements erneut aufrufen.")
    if "disabled" in e.get("states", []): raise LookupError("Das Element ist ausgegraut")
    if gtk4(f):
        if not tun: unklar()
        e["getan"] = ausloesen(a, e, b, h)
    del e["_b"]; return e


if __name__ == "__main__":
    try:
        Atspi.init(); pid, titel, b, h = int(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
        f = rahmen(pid, titel, b, h)
        if len(sys.argv) > 5: r = {"element": eines(f, *sys.argv[5:8], b, h, *sys.argv[8:9])}
        else: l, mehr = alle(f, b, h); r = {"elemente": l, "gekuerzt": mehr}
    except Exception as e: r = {"fehler": str(e) or type(e).__name__}
    print(json.dumps(r, ensure_ascii=False))
