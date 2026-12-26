#!/usr/bin/env python3
"""Desktop-Wächter: hält die Freigabe für die Desktop-Steuerung. Claude redet nur über einen Socket mit ihm."""
import base64, io, json, os, signal, socket, struct, subprocess, sys, threading, time
from pathlib import Path
os.environ.setdefault("GSK_RENDERER", "gl")
import gi
gi.require_version("Gtk", "4.0"); gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk
from PIL import Image, ImageDraw
sys.path.insert(0, str(Path(__file__).resolve().parent))
import regeln
from fenster import Fenster
from portal import Getrennt, Portal

ELEMENTE = Path(__file__).resolve().parent / "elemente.py"
APP = "bid.mordulab.DesktopWaechter"
HIER = Path(__file__).resolve().parent
PAKET = Path("/usr/libexec/desktop-waechter/computer-use-linux")      # aus dem RPM, sonst selbst gebaut
CUL = os.environ.get("WAECHTER_CUL", str(PAKET if HIER.is_relative_to("/usr") else HIER / "bau/cul/computer-use-linux"))
STATE = Path(GLib.get_user_state_dir()) / "desktop-waechter"
AUS = STATE / "AUS"
SOCKET = Path(GLib.get_user_runtime_dir()) / "desktop-waechter.sock"
ZU = SOCKET.with_suffix(".zu")   # Quittung für notaus.sh: Steuerung ist getrennt
ABWESEND = 60        # Sekunden ohne Eingabe, dann gilt der Nutzer als abwesend
KULANZ = 60          # Sekunden nach Ablauf, dann wird die GNOME-Freigabe geschlossen


def protokoll(was, **mehr):
    d = STATE / "protokoll"; d.mkdir(mode=0o700, parents=True, exist_ok=True)
    z = {"zeit": time.strftime("%F %T"), "was": was, **mehr}
    fd = os.open(d / time.strftime("%F.jsonl"), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    with os.fdopen(fd, "w") as f: f.write(json.dumps(z, ensure_ascii=False) + "\n")
    return z


def app_info(app):
    """Angaben aus der .desktop-Datei, auch von Flatpaks. None, wenn es keine gibt."""
    try: i = Gio.DesktopAppInfo.new(app + ".desktop")
    except TypeError: return None      # so meldet PyGObject eine fehlende Datei
    p = i.get_filename() or ""; daheim = str(Path.home()) + "/"
    return {"name": i.get_display_name() or app, "kategorien": [k for k in (i.get_categories() or "").split(";") if k],
            "worte": list(i.get_keywords() or []) + [i.get_generic_name() or "", i.get_description() or ""],
            "web": "x-scheme-handler/https" in (i.get_supported_types() or []),
            "quelle": "Flatpak" if "/flatpak/" in p else "Benutzerordner" if p.startswith((daheim, GLib.get_user_data_dir())) else "System"}


class Steuerung:
    """Führt Aufrufe aus. Läuft im Thread der Verbindung, immer nur eine Verbindung zugleich."""
    def __init__(self, ui):
        self.ui, self.frei, self.stopp = ui, regeln.Freigaben(info=app_info), threading.Event()
        self.portal = self.fenster = None; self.bilder = {}; self.refs = {}; self.zuletzt = 0.0
        self.bestaetigt = set()      # unbekannte Apps, vor denen der Wächter seit seinem Start schon gewarnt hat
        self.herkunft = None         # (Fenster des Nutzers, Arbeitsfläche der App) vor dem ersten Wechsel

    def schliessen(self):
        self.stopp.set(); self.frei.alle_entziehen()
        p, f, self.portal, self.fenster = self.portal, self.fenster, None, None
        if p: p.beenden()
        if f: f.beenden()

    def ruhen(self):
        """Trennt die Eingabe und nimmt alle Freigaben zurück. Die Sitzung bleibt, die nächste Aktion fragt neu."""
        self.frei.alle_entziehen(); self.bilder.clear(); self.refs.clear()
        p, self.portal = self.portal, None
        if p: p.beenden()
        self._zurueck()

    def _zurueck(self):
        """Bringt den Nutzer nach der Aufgabe auf seine Arbeitsfläche zurück, wenn er noch auf der von Claude ist."""
        h, self.herkunft = self.herkunft, None
        if not h or self.fenster is None: return
        try:
            L = self.fenster.liste(); v = next((w for w in L if w["focused"]), None)
            if v and v["workspace"] == h[1] and any(w["window_id"] == h[0] for w in L): self.fenster.aktivieren(h[0])
        except Exception as e: print("Zurückwechseln:", e, file=sys.stderr)

    def neu(self): self.stopp = threading.Event(); self.bilder.clear(); self.refs.clear()

    # --- Prüfungen ---
    def _pruefen(self):
        if AUS.exists() or self.stopp.is_set(): raise PermissionError("Not-Aus ist aktiv. Nur der Nutzer kann im Desktop-Wächter wieder einschalten.")

    def _liste(self):
        if self.fenster is None: self.fenster = Fenster(CUL)
        return regeln.mit_arbeitsflaeche(self.fenster.liste(), APP)

    def _erlaubnis(self, app, grund="", klasse=""):
        app = regeln.app_id(app); st = self.frei.status(app)
        # Fenster ohne .desktop-Datei verraten sich oft nur über ihre Fensterklasse.
        g = self.frei.sperrgrund(app) or klasse and regeln.sperrgrund(klasse)
        if g: raise PermissionError(f"{app} ist gesperrt: {g}")
        if st == "ok": return
        info = app_info(app); warnen = not regeln.bekannt(app, info) and app not in self.bestaetigt
        ja = self.ui.fragen(app, weiter=st == "abgelaufen", grund=grund, stopp=self.stopp, info=info, warnen=warnen, klasse=klasse)
        protokoll("freigabe", app=app, erteilt=ja, verlaengerung=st == "abgelaufen", **({"warnung": True} if warnen else {})); self._pruefen()
        if ja and warnen: self.bestaetigt.add(app)
        if not ja:
            self.frei.entziehen(app); raise PermissionError(f"Der Nutzer hat {app} nicht freigegeben. Nicht sofort erneut fragen.")
        self.frei.erteilen(app)

    def _fenster(self, wid):
        w = next((w for w in self._liste() if w["window_id"] == wid), None)
        if not w: raise ValueError("Dieses Fenster gibt es nicht (mehr)")
        return w

    def _nic_ruht(self, ruhe=1.5, sek=30):
        """Nimmt dem Nutzer nicht mitten im Tippen den Fokus weg: wartet auf eine kurze Pause bei Maus und Tastatur."""
        ende = time.monotonic() + sek
        while True:
            self._pruefen()
            idle = self.ui.idle(); seit = time.monotonic() - self.zuletzt
            # Aktivität, die jünger ist als unsere letzte eigene Eingabe, kommt vom Nutzer.
            if idle >= ruhe or idle >= seit - .2: return
            if time.monotonic() > ende: raise RuntimeError("Der Nutzer benutzt gerade Maus oder Tastatur. Später erneut versuchen.")
            time.sleep(.2)

    def _vorn(self, wid):
        """Holt das freigegebene Fenster nach vorn und prüft, dass es wirklich den Fokus hat."""
        w = self._fenster(wid); self._erlaubnis(w["app_id"], klasse=w["wm_class"] or "")
        if not w["focused"]:
            if not w["on_active_workspace"]: self._wechseln(w)
            fern = not w["on_active_workspace"]; self._nic_ruht(); self.fenster.aktivieren(wid)
            for _ in range(20):
                time.sleep(.05); w = self._fenster(wid)
                if w["focused"]: break
            else: raise RuntimeError("Fenster bekam den Fokus nicht, nichts gesendet")
            if fern: time.sleep(.5); w = self._fenster(wid)      # GNOME schluckt Tasten, solange die Arbeitsfläche hereingleitet
        return w

    def _wechseln(self, w):
        """Die App liegt auf einer anderen Arbeitsfläche. Der Nutzer wird nicht ungefragt dorthin gezogen."""
        v = next((x["window_id"] for x in self._liste() if x["focused"] and regeln.app_id(x["app_id"]) != APP), None)
        if self.ui.idle() < ABWESEND:
            n = w["workspace"] + 1; ja = self.ui.wechsel_fragen(regeln.app_id(w["app_id"]), n, self.stopp)
            protokoll("arbeitsfläche", app=regeln.app_id(w["app_id"]), nach=n, erlaubt=ja); self._pruefen()
            if not ja: raise RuntimeError("Der Nutzer arbeitet auf einer anderen Arbeitsfläche und möchte jetzt nicht wechseln. Später erneut versuchen.")
        if v and not self.herkunft: self.herkunft = (v, w["workspace"])

    def _eingabe(self):
        if self.portal is None:
            p = Portal(APP, self.stopp)
            self.portal = p
            try: p.starten()
            except Exception:
                self.portal = None; p.beenden(); raise
            time.sleep(.6)      # GNOME verschiebt nach dem Schließen seines Dialogs noch einmal den Fokus
        self._pruefen(); return self.portal.ei

    def _noch_vorn(self, wid):
        self._pruefen(); w = self._fenster(wid); ende = time.monotonic() + 1
        # Bei Animationen und nach Dialogen hat kurz gar kein Fenster den Fokus. Hat ein anderes ihn, wird sofort abgebrochen.
        while not w["focused"] and time.monotonic() < ende and not any(x["focused"] for x in self._liste()):
            time.sleep(.1); self._pruefen(); w = self._fenster(wid)
        if not w["focused"]:
            v = next((regeln.app_id(x["app_id"]) for x in self._liste() if x["focused"]), "kein Fenster")
            raise RuntimeError(f"Ein anderes Fenster hat den Fokus ({v}), Eingabe abgebrochen")
        if self.frei.status(w["app_id"]) != "ok": self._erlaubnis(w["app_id"], klasse=w["wm_class"] or ""); w = self._vorn(wid)
        return w

    def _punkt(self, wid, x, y):
        if wid not in self.bilder: raise ValueError("Erst ein Bild dieses Fensters machen, die Koordinaten gelten im Bild")
        return self._frei_dort(wid, *regeln.bild_zu_desktop(x, y, self.bilder[wid], self._noch_vorn(wid)["bounds"]))

    def _elemente(self, w, *mehr):
        b = w["bounds"]
        try:
            r = subprocess.run([sys.executable, ELEMENTE, str(w["pid"]), w["title"] or "", str(b["width"]), str(b["height"]), *mehr],
                               capture_output=True, text=True, timeout=10)
            r = json.loads(r.stdout)
        except (subprocess.TimeoutExpired, ValueError): raise RuntimeError("Die App antwortet nicht. Mit screenshot und click weitermachen.")
        if "fehler" in r: raise RuntimeError(r["fehler"])
        return r

    def _frei_dort(self, wid, px, py):
        # Der Wächter liegt immer oben. Ein Klick dort würde die Knöpfe des Nutzers treffen.
        L = self._liste()
        for w in L:
            if regeln.app_id(w["app_id"]) == APP and not w["hidden"] and regeln.im_rahmen(px, py, w.get("buffer_bounds") or w["bounds"]):
                raise PermissionError("An dieser Stelle liegt der Desktop-Wächter. Anderen Punkt wählen oder den Nutzer bitten, ihn zu verschieben.")
        # Andere Fenster können trotz Fokus darüber liegen, etwa Bild im Bild oder „Immer im Vordergrund“.
        v = regeln.verdeckt_von(L, wid, px, py)
        if v: raise PermissionError(f"An dieser Stelle liegt ein anderes Fenster ({regeln.app_id(v['app_id'])}). Anderen Punkt wählen.")
        return px, py

    # --- Werkzeuge ---
    def aufruf(self, name, a):
        self._pruefen()
        f = getattr(self, "t_" + name, None)
        if not f: raise ValueError(f"Unbekanntes Werkzeug: {name}")
        log = {k: v for k, v in a.items() if k not in ("text", "reason")}
        if "text" in a: log["zeichen"] = len(str(a["text"]))
        try:
            r = f(**a); protokoll(name, ok=True, **log)
            if name in ("click", "click_element", "scroll", "press_key", "type_text"): self.zuletzt = time.monotonic()
            return r
        except Getrennt as e:
            p, self.portal = self.portal, None
            if p: p.beenden()
            self.frei.alle_entziehen(); protokoll(name, ok=False, fehler=str(e), **log); raise
        except Exception as e: protokoll(name, ok=False, fehler=str(e), **log); raise

    def t_status(self):
        return {"freigaben_restsekunden": self.frei.rest(), "eingabe_verbunden": self.portal is not None}

    def t_end_control(self): self.ruhen(); return "Steuerung beendet"

    def t_list_windows(self):
        aus = []
        for w in self._liste():
            app = regeln.app_id(w["app_id"]); st = "gesperrt" if regeln.sperrgrund(w["wm_class"] or "x") else self.frei.status(app)
            aus.append({"window_id": w["window_id"], "app": app, "status": st, "focused": w["focused"],
                        **({"title": w["title"]} if st == "ok" else {})})
        return aus

    def t_request_app(self, app, reason=""):
        self._erlaubnis(app, str(reason)[:200]); return f"{regeln.app_id(app)} ist freigegeben"

    def t_launch_app(self, app, reason=""):
        app = regeln.app_id(app)
        if not app_info(app): raise ValueError(f"App nicht gefunden: {app}")
        self._erlaubnis(app, str(reason)[:200])
        vorher = {w["window_id"] for w in self._liste()}
        # Eigene Einheit, damit der Not-Aus die App mit offenen Dokumenten nicht mitbeendet.
        subprocess.run(["systemd-run", "--user", "--quiet", "--collect", "--slice=app.slice", "-p", "ExitType=cgroup",
                        "gtk-launch", app], check=True, timeout=10)
        ende = time.monotonic() + 10
        while time.monotonic() < ende:
            time.sleep(.2); self._pruefen()
            n = [w for w in self._liste() if w["window_id"] not in vorher and regeln.app_id(w["app_id"]) == app]
            if n: return {"window_id": n[0]["window_id"], "title": n[0]["title"]}
        return "Gestartet, aber kein neues Fenster gesehen. list_windows prüfen."

    def t_screenshot(self, window_id):
        w = self._vorn(window_id); b = self.fenster.bild(window_id); g = Image.open(io.BytesIO(b)); self.bilder[window_id] = g.size
        # Was über dem Fenster liegt, gehört dem Nutzer und wird abgedeckt.
        L = self._liste(); i = next((i for i, x in enumerate(L) if x["window_id"] == window_id), None); r = w["bounds"]
        if i is None: raise ValueError("Dieses Fenster gibt es nicht (mehr)")
        oben = [x["bounds"] for x in L[i + 1:] if regeln.sichtbar(x) and self.frei.status(x["app_id"]) != "ok"]
        if oben:
            g = g.convert("RGB"); z = ImageDraw.Draw(g); fx, fy = g.size[0] / r["width"], g.size[1] / r["height"]
            for o in oben:
                k = [(o["x"] - r["x"]) * fx, (o["y"] - r["y"]) * fy, (o["x"] + o["width"] - r["x"]) * fx, (o["y"] + o["height"] - r["y"]) * fy]
                if k[2] > 0 and k[3] > 0 and k[0] < g.size[0] and k[1] < g.size[1]: z.rectangle(k, fill="#808080")
            p = io.BytesIO(); g.save(p, "PNG"); b = p.getvalue()
        return {"bild": base64.b64encode(b).decode(), "groesse": self.bilder[window_id]}

    def t_read_elements(self, window_id):
        w = self._vorn(window_id); r = self._elemente(w)
        self.refs[window_id] = {e["ref"]: (e["role"], e["name"]) for e in r["elemente"]}
        for e in r["elemente"]: del e["punkt"]
        return r["elemente"] + ([{"hinweis": "Liste gekürzt"}] if r["gekuerzt"] else [])

    def t_click_element(self, window_id, ref, button="left", double=False):
        if ref not in self.refs.get(window_id, {}): raise ValueError("Unbekanntes Element. Erst read_elements aufrufen.")
        code = {"left": 0x110, "right": 0x111, "middle": 0x112}[button]
        self._vorn(window_id); ei = self._eingabe(); w = self._vorn(window_id)
        b = w["bounds"]; ei.geteilt(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2)
        # Lage erst jetzt lesen, das Fenster kann sich inzwischen verändert haben.
        e = self._elemente(w, ref, *self.refs[window_id][ref], *(["tun"] if button == "left" and not double else []))["element"]
        if e.get("getan"): time.sleep(.2); return "Geklickt"      # die App reagiert erst danach
        x, y = e["punkt"]
        w = self._noch_vorn(window_id); ei.move(*self._frei_dort(window_id, w["bounds"]["x"] + x, w["bounds"]["y"] + y)); self._noch_vorn(window_id)
        for _ in range(2 if double else 1): ei.click(code)
        return "Geklickt"

    def t_click(self, window_id, x, y, button="left", double=False):
        self._vorn(window_id); ei = self._eingabe(); self._vorn(window_id)
        ei.move(*self._punkt(window_id, x, y)); self._noch_vorn(window_id)
        code = {"left": 0x110, "right": 0x111, "middle": 0x112}[button]
        for _ in range(2 if double else 1): ei.click(code)
        return "Geklickt"

    def t_scroll(self, window_id, x, y, dy=0, dx=0):
        if abs(dy) > 50 or abs(dx) > 50: raise ValueError("Höchstens 50 Schritte")
        self._vorn(window_id); ei = self._eingabe(); self._vorn(window_id)
        ei.move(*self._punkt(window_id, x, y)); self._noch_vorn(window_id); ei.scroll(int(dx), int(dy))
        return "Gescrollt"

    def t_press_key(self, window_id, key):
        mods, t = regeln.kombination(key)
        self._vorn(window_id); ei = self._eingabe(); self._vorn(window_id)
        if isinstance(t, str):
            if t not in ei.tabelle(): raise ValueError(f"Taste {t} gibt es in der Tastaturbelegung nicht")
            t, extra = ei.tabelle()[t]; mods = list(dict.fromkeys([*mods, *extra]))
        self._noch_vorn(window_id); ei.tasten(mods, t); return "Gedrückt"

    def t_type_text(self, window_id, text):
        if len(text) > regeln.MAX_TEXT: raise ValueError(f"Höchstens {regeln.MAX_TEXT} Zeichen auf einmal")
        self._vorn(window_id); ei = self._eingabe(); tab = ei.tabelle()
        fehlt = sorted({c for c in text if c not in tab})
        if fehlt: raise ValueError(f"Nichts getippt, diese Zeichen fehlen in der Tastaturbelegung: {' '.join(fehlt)}")
        self._vorn(window_id)
        for i, c in enumerate(text):
            self._noch_vorn(window_id)      # vor jedem Zeichen, der Nutzer kann jederzeit die Arbeitsfläche wechseln
            code, mods = tab[c]; ei.tasten(mods, code)
        return f"{len(text)} Zeichen getippt"


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP); self.w = None; self.besetzt = threading.Lock()

    def im_ui(self, f):
        aus, ev = [], threading.Event()
        def lauf():
            try: aus.append((True, f()))
            except Exception as e: aus.append((False, e))
            ev.set(); return False
        GLib.idle_add(lauf); ev.wait(15)
        if not aus: raise RuntimeError("Wächter antwortet nicht")
        if not aus[0][0]: raise aus[0][1]
        return aus[0][1]

    def idle(self):
        """Sekunden seit der letzten Eingabe auf dem Desktop."""
        r = Gio.bus_get_sync(Gio.BusType.SESSION).call_sync("org.gnome.Mutter.IdleMonitor", "/org/gnome/Mutter/IdleMonitor/Core",
            "org.gnome.Mutter.IdleMonitor", "GetIdletime", None, None, 0, 2000, None)
        return r.unpack()[0] / 1000

    def do_activate(self):
        if self.w: self.w.present(); return
        STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.st = Steuerung(self); self.abgelaufen_seit = None
        self.w = Adw.ApplicationWindow(application=self, title="Desktop-Wächter", default_width=400, default_height=420)
        self.w.connect("close-request", self.beenden)
        Gtk.IconTheme.get_for_display(self.w.get_display()).add_search_path(str(HIER / "data"))   # ohne Paket, aus dem Projektordner
        b = Gtk.Box(orientation=1, spacing=14, margin_top=18, margin_bottom=18, margin_start=18, margin_end=18)
        self.lage = Gtk.Label(css_classes=["title-2"], wrap=True)
        self.apps = Adw.PreferencesGroup(title="Freigaben"); self.zeilen = {}
        self.not_aus = Gtk.Button(label="NOT-AUS", css_classes=["destructive-action", "pill", "title-1"], height_request=72)
        self.not_aus.connect("clicked", lambda *_: self.aus())
        self.ein = Gtk.Button(label="Wieder einschalten", css_classes=["pill"]); self.ein.connect("clicked", lambda *_: self.an())
        tipp = Gtk.Label(wrap=True, justify=2, css_classes=["dim-label"], label=(
            "Not-Aus geht auch mit Strg+Super+Escape. Nach einer Sekunde noch einmal gedrückt, beendet es auch Claude Desktop."))
        # Das Fenster liegt immer oben, deshalb bleibt der Verlauf eingeklappt.
        self.verlauf = Gtk.Label(xalign=0, wrap=True, wrap_mode=2, css_classes=["monospace", "caption"], margin_top=8, margin_bottom=8, margin_start=12, margin_end=12)
        v = Adw.ExpanderRow(title="Letzte Aktionen"); v.add_row(Gtk.ListBoxRow(child=self.verlauf, activatable=False))
        g = Adw.PreferencesGroup(); g.add(v)
        for x in (self.lage, self.not_aus, self.ein, tipp, self.apps, g): b.append(x)
        m = Gio.Menu()
        for text, name, f in (("Protokoll öffnen", "log", self.log_oeffnen), ("Alles entfernen …", "weg", self.entfernen_fragen), ("wiki.mordulab.bid", "wiki", lambda: Gio.AppInfo.launch_default_for_uri(regeln.WIKI, None)), ("Info", "info", self.info)):
            a = Gio.SimpleAction.new(name, None); a.connect("activate", lambda *_, f=f: f()); self.add_action(a); m.append(text, "app." + name)
        k = Adw.HeaderBar(); k.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=m, tooltip_text="Menü"))
        t = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=b, hscrollbar_policy=2)); t.add_top_bar(k); self.w.set_content(t)
        self.takt(); GLib.timeout_add(1000, self.takt); self.w.present()
        GLib.unix_signal_add(0, signal.SIGTERM, lambda: self.beenden())
        threading.Thread(target=self.aus_beobachten, daemon=True).start()
        threading.Thread(target=self.lauschen, daemon=True).start(); protokoll("wächter gestartet")

    def takt(self):
        aus = AUS.exists(); r = self.st.frei.rest()
        self.lage.set_label("Aus. Claude kann nichts steuern." if aus else
                            "Claude steuert gerade mit" if self.st.portal else "Bereit. Keine Steuerung aktiv.")
        self.apps.set_visible(not aus and bool(r))
        for a in [a for a in self.zeilen if a not in r]: self.apps.remove(self.zeilen.pop(a))
        for a, s in r.items():
            if a not in self.zeilen:
                i = app_info(a); z = self.zeilen[a] = Adw.ActionRow(title=GLib.markup_escape_text(i["name"] if i else a))
                k = Gtk.Button(label="Entziehen", valign=3); k.connect("clicked", lambda _, a=a: self.entziehen(a)); z.add_suffix(k); self.apps.add(z)
            self.zeilen[a].set_subtitle(f"noch {s // 60}:{s % 60:02d}" if s else "abgelaufen, wird neu gefragt")
        self.not_aus.set_visible(not aus); self.ein.set_visible(aus)
        f = STATE / "protokoll" / time.strftime("%F.jsonl")
        if f.exists():
            z = [json.loads(x) for x in f.read_text().splitlines()[-8:]]
            self.verlauf.set_label("\n".join(f"{x['zeit'][11:]} {x['was']} {x.get('app', '')}{' ✗ ' + x.get('fehler', '') if x.get('ok') is False else ''}" for x in reversed(z)))
        # Niemand hat verlängert: GNOME-Freigabe schließen, statt sie offen liegen zu lassen.
        if r and not any(r.values()):
            self.abgelaufen_seit = self.abgelaufen_seit or time.monotonic()
            if time.monotonic() - self.abgelaufen_seit > KULANZ and self.st.portal:
                p, self.st.portal = self.st.portal, None; p.beenden(); self.st.frei.alle_entziehen(); protokoll("freigabe abgelaufen, geschlossen")
        else: self.abgelaufen_seit = None
        return True

    def aus_beobachten(self):
        """Reagiert auf den Not-Aus von außen, auch wenn das Fenster hängt. Die App läuft dabei weiter:
        Direkt nach ihrem harten Beenden ist einmal die GNOME Shell abgestürzt."""
        while True:
            try:
                if AUS.exists() and not ZU.exists(): self.st.schliessen(); ZU.touch(mode=0o600)
            except Exception as e: print("Not-Aus:", e, file=sys.stderr)   # keine Quittung, dann beendet notaus.sh hart
            time.sleep(.04)

    def entziehen(self, app):
        self.st.frei.entziehen(app); protokoll("freigabe entzogen", app=app)
        if not self.st.frei.rest(): self.st.ruhen()      # letzte Freigabe weg, dann auch die von GNOME
        self.takt()

    def aus(self):
        AUS.touch(mode=0o600); self.st.schliessen(); protokoll("NOT-AUS über Fenster"); self.takt()

    def an(self): AUS.unlink(missing_ok=True); self.st.neu(); protokoll("wieder eingeschaltet"); self.takt()

    def beenden(self, *_):
        self.st.schliessen(); protokoll("wächter beendet"); SOCKET.unlink(missing_ok=True); self.quit(); return False

    def info(self):
        d = Adw.AboutDialog(application_name="Desktop-Wächter", application_icon="bid.mordulab.DesktopWaechter", version=regeln.VERSION, developer_name="mordu",
            comments="Freigabe und Not-Aus, wenn Claude Code einzelne Apps auf dem GNOME-Desktop bedient.\n\nInoffizielles Projekt, nicht von Anthropic. Der Wächter schützt vor Versehen, er ist kein Käfig.",
            website=regeln.WIKI, issue_url=regeln.REPO + "/issues", copyright="© 2026 mordu", license_type=Gtk.License.MIT_X11)
        d.add_link("Quellcode und Anleitung (GitHub)", regeln.REPO)
        d.add_legal_section("computer-use-linux", "© 2026 Avi Fenesh\nhttps://github.com/agent-sh/computer-use-linux", Gtk.License.MIT_X11, None)
        d.present(None)      # eigenes Fenster, im kleinen Wächter wäre es abgeschnitten und läge über dem Not-Aus
        if isinstance(d.get_root(), Gtk.Window): d.get_root().set_transient_for(self.w)

    def log_oeffnen(self): Gio.AppInfo.launch_default_for_uri((STATE / "protokoll").as_uri(), None)

    def entfernen_fragen(self):
        d = Adw.AlertDialog(heading="Alles entfernen?", body="Entfernt Wächter, Taste, GNOME-Erweiterung, Einträge und Protokoll. Der Projektordner bleibt.")
        d.add_response("nein", "Abbrechen"); d.add_response("ja", "Entfernen"); d.set_response_appearance("ja", 2)
        d.set_default_response("nein"); d.set_close_response("nein")
        d.connect("response", lambda _, r: r == "ja" and subprocess.Popen(
            ["systemd-run", "--user", "--quiet", "--collect", str(HIER / "desktop-waechter"), "entfernen"]))
        d.present(self.w)

    def fragen(self, app, weiter, grund, stopp, info=None, warnen=False, klasse=""):
        name = info["name"] if info else klasse or app; m = regeln.FREIGABE_SEKUNDEN // 60
        text = f"App: {app}\nGilt {m} Minuten für alle Fenster dieser App, danach frage ich wieder."
        if warnen:
            herkunft = {"Flatpak": "Flatpak", "System": "im System installiert", "Benutzerordner": "aus deinem Benutzerordner"}[info["quelle"]] if info else "unbekannt, sie ist nicht richtig installiert"
            text = (f"Der Wächter kennt diese App nicht und kann nicht einschätzen, was Claude darin anrichten kann.\n\nApp: {app}\nHerkunft: {herkunft}" +
                    "".join(f"\nAchtung: {t}" for t in regeln.risiken(info)) + "\n\nIst es ein Browser, ein Terminal oder eine Passwort-App, dann lehne ab.")
        if grund: text += f"\n\nClaude nennt als Grund: „{grund}“"
        return self.dialog_fragen(f"Unbekannte App: {name}" if warnen else f"Darf Claude {name} weiter steuern?" if weiter else f"Darf Claude {name} steuern?",
                                  text, "Nein", f"{m} Minuten erlauben", stopp, f"Darf Claude {name} steuern?", "Ich kenne diese App und will das" if warnen else None)

    def wechsel_fragen(self, app, nummer, stopp):
        i = app_info(app); name = i["name"] if i else app
        return self.dialog_fragen(f"Zu {name} wechseln?", f"Claude möchte in {name} auf Arbeitsfläche {nummer} weitermachen. Bis du zustimmst, passiert dort nichts.",
                                  "Nicht jetzt", "Wechseln", stopp, f"Claude möchte zu Arbeitsfläche {nummer} wechseln")

    def dialog_fragen(self, titel, text, nein, ja, stopp, meldung, haken=None, sek=120):
        """Fragt den Nutzer. Ohne Antwort gilt Nein. Mit haken geht Ja erst, wenn das Kästchen angekreuzt ist."""
        ev, aus = threading.Event(), []
        def zeigen():
            d = Adw.AlertDialog(heading=titel, body=text)
            d.add_response("nein", nein); d.add_response("ja", ja)
            d.set_default_response("nein"); d.set_close_response("nein")
            if haken:
                k = Gtk.CheckButton(label=haken, halign=3); k.connect("toggled", lambda k: d.set_response_enabled("ja", k.get_active()))
                d.set_extra_child(k); d.set_response_enabled("ja", False); d.set_response_appearance("ja", 2)
            d.connect("response", lambda _, r: (aus.append(r == "ja"), ev.set()))
            # Im kleinen Fenster müsste man bis zum Kästchen scrollen.
            alt = self.w.get_default_size()
            if haken and alt[1] < 680: self.w.set_default_size(max(alt[0], 420), 680); d.connect("closed", lambda _: self.w.set_default_size(*alt))
            self.w.present(); d.present(self.w); self.dialog = d
            n = Gio.Notification.new("Desktop-Wächter fragt"); n.set_body(meldung); self.send_notification("frage", n)
        self.im_ui(zeigen); ende = time.monotonic() + sek
        while not ev.wait(.1) and time.monotonic() < ende and not stopp.is_set(): pass
        self.im_ui(lambda: (self.withdraw_notification("frage"), None if aus else self.dialog.force_close()))
        return bool(aus and aus[0])

    # --- Socket ---
    def lauschen(self):
        SOCKET.unlink(missing_ok=True); s = socket.socket(socket.AF_UNIX); alt = os.umask(0o177)
        s.bind(str(SOCKET)); os.umask(alt); s.listen(4)
        while True:
            c, _ = s.accept(); uid = struct.unpack("3i", c.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[1]
            if uid != os.getuid(): c.close(); continue
            if not self.besetzt.acquire(blocking=False):
                c.sendall(b'{"ok": false, "text": "Eine andere Sitzung steuert schon. Es geht nur eine zugleich."}\n'); c.close(); continue
            threading.Thread(target=self.verbindung, args=(c,), daemon=True).start()

    def verbindung(self, c):
        try:
            with c, c.makefile("rw") as f:
                f.write('{"ok": true}\n'); f.flush()
                for z in f:
                    try: d = json.loads(z); r = {"ok": True, "wert": self.st.aufruf(d["tool"], d["args"])}
                    except Exception as e: r = {"ok": False, "text": str(e) or type(e).__name__}
                    f.write(json.dumps(r, ensure_ascii=False) + "\n"); f.flush()
        except OSError: pass
        finally:
            self.st.schliessen()
            if not AUS.exists(): self.st.neu()
            self.besetzt.release(); protokoll("sitzung beendet")


if __name__ == "__main__": sys.exit(App().run([]))
