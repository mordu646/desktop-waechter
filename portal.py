"""Eingaben über das RemoteDesktop-Portal und libei. Ohne gemerkte Freigabe: GNOME fragt jedes Mal selbst."""
import ctypes as C, os, select, threading, time
from gi.repository import Gio, GLib

BUS, OBJ = "org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop"
RD, SC = "org.freedesktop.portal.RemoteDesktop", "org.freedesktop.portal.ScreenCast"
V = GLib.Variant
ABS, KEY, SCROLL, BTN = 2, 4, 16, 32


class Getrennt(RuntimeError): pass


class Portal:
    def __init__(self, app, abbruch):
        self.abbruch, self.n, self.sitzung = abbruch, 0, None
        self.ctx = GLib.MainContext.new(); self.ctx.push_thread_default()
        try:
            adr = Gio.dbus_address_get_for_bus_sync(Gio.BusType.SESSION)
            F = Gio.DBusConnectionFlags
            self.c = Gio.DBusConnection.new_for_address_sync(
                adr, F.AUTHENTICATION_CLIENT | F.MESSAGE_BUS_CONNECTION, None, None)
            self.c.set_exit_on_close(False)
            self.call("org.freedesktop.host.portal.Registry", "Register", V("(sa{sv})", (app, {})))
        finally: self.ctx.pop_thread_default()

    def call(self, iface, m, args): return self.c.call_sync(BUS, OBJ, iface, m, args, None, 0, 10000, None)

    def request(self, iface, m, sig, args, opts, sek=120):
        self.n += 1; tok = f"w{os.getpid()}_{self.n}"; out = []
        path = f"{OBJ}/request/{self.c.get_unique_name()[1:].replace('.', '_')}/{tok}"
        self.ctx.push_thread_default()
        try:
            sub = self.c.signal_subscribe(BUS, "org.freedesktop.portal.Request", "Response", path, None, 0,
                                          lambda *a: out.append(a[5].unpack()))
            self.call(iface, m, V(sig, (*args, {**opts, "handle_token": V("s", tok)})))
            ende = time.monotonic() + sek
            while not out and time.monotonic() < ende and not self.abbruch.is_set():
                if not self.ctx.iteration(False): time.sleep(.01)
            self.c.signal_unsubscribe(sub)
        finally: self.ctx.pop_thread_default()
        if not out: raise Getrennt("GNOME-Freigabe nicht erteilt")
        if out[0][0]: raise Getrennt("GNOME-Freigabe abgelehnt")
        return out[0][1]

    def starten(self):
        s = self.sitzung = self.request(RD, "CreateSession", "(a{sv})", (),
                                        {"session_handle_token": V("s", f"w{os.getpid()}")})["session_handle"]
        # persist_mode fehlt absichtlich: Es soll keine Freigabe auf der Platte liegen.
        self.request(RD, "SelectDevices", "(oa{sv})", (s,), {"types": V("u", 3)})
        # Absolute Mauspositionen brauchen einen geteilten Bildschirm.
        self.request(SC, "SelectSources", "(oa{sv})", (s,), {"types": V("u", 1), "multiple": V("b", True)})
        r = self.request(RD, "Start", "(osa{sv})", (s, ""), {})
        if r.get("devices", 0) & 3 != 3 or not r.get("streams"):
            raise Getrennt("Maus, Tastatur und Bildschirm müssen im GNOME-Dialog erlaubt sein")
        a, fds = self.c.call_with_unix_fd_list_sync(BUS, OBJ, RD, "ConnectToEIS", V("(oa{sv})", (s, {})),
                                                    None, 0, 10000, None, None)
        self.ei = Ei(fds.get(a.unpack()[0]), self.abbruch, [p for _, p in r["streams"]])

    def beenden(self):
        """Trennt die Verbindung. GNOME schließt damit die Sitzung und lässt alle Tasten los."""
        try: self.c.close_sync(None)
        except GLib.Error: pass


class Ei:
    def __init__(self, fd, abbruch, bilder):
        self.bilder, self.maus = bilder, []      # freigegebene Bildschirme, absolute Zeigergeräte (je Bildschirm eines)
        self.abbruch, self.dev, self.bereit, self.seq, self.tab = abbruch, {}, set(), 0, None
        self.gehalten = self.fest = 0
        L = self.L = C.CDLL("libei.so.1"); P = C.c_void_p
        for n, res, a in [
            ("ei_new_sender", P, [P]), ("ei_configure_name", None, [P, C.c_char_p]),
            ("ei_setup_backend_fd", C.c_int, [P, C.c_int]), ("ei_get_fd", C.c_int, [P]),
            ("ei_dispatch", None, [P]), ("ei_get_event", P, [P]), ("ei_event_unref", P, [P]),
            ("ei_event_get_type", C.c_int, [P]), ("ei_event_get_seat", P, [P]),
            ("ei_event_get_device", P, [P]), ("ei_device_ref", P, [P]),
            ("ei_device_has_capability", C.c_bool, [P, C.c_int]), ("ei_now", C.c_uint64, [P]),
            ("ei_device_start_emulating", None, [P, C.c_uint32]), ("ei_device_stop_emulating", None, [P]),
            ("ei_device_frame", None, [P, C.c_uint64]),
            ("ei_device_pointer_motion_absolute", None, [P, C.c_double, C.c_double]),
            ("ei_device_button_button", None, [P, C.c_uint32, C.c_bool]),
            ("ei_device_scroll_discrete", None, [P, C.c_int32, C.c_int32]),
            ("ei_device_keyboard_key", None, [P, C.c_uint32, C.c_bool]),
            ("ei_device_get_region", P, [P, C.c_size_t]), ("ei_region_get_mapping_id", C.c_char_p, [P]),
            *[(f"ei_region_get_{n}", C.c_uint32, [P]) for n in ("x", "y", "width", "height")],
            ("ei_event_keyboard_get_xkb_mods_depressed", C.c_uint32, [P]),
            ("ei_event_keyboard_get_xkb_mods_locked", C.c_uint32, [P]),
            ("ei_device_keyboard_get_keymap", P, [P]), ("ei_keymap_get_fd", C.c_int, [P]),
            ("ei_keymap_get_size", C.c_size_t, [P])]:
            f = getattr(L, n); f.restype, f.argtypes = res, a
        self.ei = L.ei_new_sender(None); L.ei_configure_name(self.ei, b"desktop-waechter")
        if L.ei_setup_backend_fd(self.ei, fd): raise Getrennt("libei: Verbindung fehlgeschlagen")
        ende = time.monotonic() + 5
        while time.monotonic() < ende and not all(self.dev.get(c) in self.bereit for c in (ABS, KEY, SCROLL, BTN)):
            self.pump(.1)
        if any(self.dev.get(c) not in self.bereit for c in (ABS, KEY, SCROLL, BTN)):
            raise Getrennt("GNOME stellt nicht alle Eingabegeräte bereit")
        ende = time.monotonic() + 1     # weitere Bildschirme melden sich kurz danach
        while time.monotonic() < ende and len(self.flaechen()) < len(bilder): self.pump(.05)

    def pump(self, sek=0):
        ende = time.monotonic() + sek
        while True:
            select.select([self.L.ei_get_fd(self.ei)], [], [], max(0, min(.1, ende - time.monotonic())))
            self.L.ei_dispatch(self.ei)
            while e := self.L.ei_get_event(self.ei):
                t = self.L.ei_event_get_type(e)
                if t == 2: raise Getrennt("Die Freigabe wurde beendet")
                if t == 3:
                    self.L.ei_seat_bind_capabilities(C.c_void_p(self.L.ei_event_get_seat(e)),
                                                     *[C.c_int(x) for x in (ABS, KEY, SCROLL, BTN)], C.c_void_p(None))
                elif t in (5, 6, 7, 8):
                    d = self.L.ei_event_get_device(e)
                    if t == 5:
                        d = self.L.ei_device_ref(d)
                        for c in (ABS, KEY, SCROLL, BTN):
                            if self.L.ei_device_has_capability(d, c): self.dev[c] = d
                        if self.L.ei_device_has_capability(d, ABS): self.maus.append(d)
                        self.tab = None
                    elif t == 8: self.bereit.add(d)
                    else:
                        self.bereit.discard(d)
                        if t == 6 and d in self.maus: self.maus.remove(d)
                elif t == 9:
                    self.gehalten = self.L.ei_event_keyboard_get_xkb_mods_depressed(e)
                    self.fest = self.L.ei_event_keyboard_get_xkb_mods_locked(e)
                self.L.ei_event_unref(e)
            if time.monotonic() >= ende: return

    def flaechen(self):
        """(Gerät, Desktop-Rechteck, Verschiebung) je freigegebenem Bildschirm. Mutter zählt jeden Bildschirm ab 0,
        seine Lage auf dem Desktop steht nur beim Bildstrom."""
        aus = []
        for d in self.maus:
            i = 0
            while d in self.bereit and (r := self.L.ei_device_get_region(d, i)):
                i += 1; x, y, b, h = (getattr(self.L, f"ei_region_get_{n}")(r) for n in ("x", "y", "width", "height"))
                m = (self.L.ei_region_get_mapping_id(r) or b"").decode()
                s = next((s for s in self.bilder if m and s.get("mapping_id") == m), self.bilder[0] if len(self.bilder) == 1 else None)
                px, py = s.get("position", (x, y)) if s else (x, y)
                aus.append((d, (px, py, b, h), (x - px, y - py)))
        return aus

    def do(self, cap, *schritte, geraet=None):
        self.pump()
        if self.abbruch.is_set(): raise Getrennt("Not-Aus")
        d = geraet or self.dev.get(cap)
        if d not in self.bereit: raise Getrennt("Eingabegerät nicht bereit")
        self.seq += 1; self.L.ei_device_start_emulating(d, self.seq)
        for s in schritte:
            s(d); self.L.ei_device_frame(d, self.L.ei_now(self.ei)); time.sleep(.008)
        self.L.ei_device_stop_emulating(d); self.L.ei_dispatch(self.ei)

    def move(self, x, y):
        g, vx, vy = self.geteilt(x, y)
        self.do(ABS, lambda d: self.L.ei_device_pointer_motion_absolute(d, x + vx, y + vy), geraet=g); time.sleep(.05)

    def geteilt(self, x, y):
        """Zeigergerät und Verschiebung für diesen Punkt. Liegt er auf keinem geteilten Bildschirm, wird abgelehnt."""
        self.pump()
        for g, (px, py, b, h), (vx, vy) in self.flaechen():
            if px <= x < px + b and py <= y < py + h: return g, vx, vy
        raise ValueError("Der Punkt liegt auf keinem freigegebenen Bildschirm. Der Nutzer müsste im GNOME-Dialog auch diesen Bildschirm teilen.")

    def click(self, taste=0x110):
        self.frei()
        self.do(BTN, *[lambda d, p=p: self.L.ei_device_button_button(d, taste, p) for p in (True, False)])

    def scroll(self, dx, dy): self.do(SCROLL, lambda d: self.L.ei_device_scroll_discrete(d, 120 * dx, 120 * dy))

    def frei(self):
        """Wartet, bis der Nutzer keine Strg-, Alt- oder Super-Taste hält. Sonst würde aus Text ein Tastenkürzel."""
        self.pump(); ende = time.monotonic() + 5
        while self.gehalten and time.monotonic() < ende and not self.abbruch.is_set(): self.pump(.03)
        if self.gehalten: raise RuntimeError("Der Nutzer hält eine Zusatztaste gedrückt, Eingabe abgebrochen")
        if self.fest & 2: raise RuntimeError("Feststelltaste ist an, Eingabe abgebrochen")

    def tasten(self, mods, code):
        self.frei()
        k = lambda c, p: lambda d: self.L.ei_device_keyboard_key(d, c, p)
        self.do(KEY, *[k(m, True) for m in mods], k(code, True), k(code, False), *[k(m, False) for m in reversed(mods)])

    def tabelle(self):
        """Zeichen -> (Tastencode, Zusatztasten) aus der Tastaturbelegung des Desktops."""
        self.pump()
        if self.tab is None:
            km = self.L.ei_device_keyboard_get_keymap(self.dev[KEY])
            if not km: raise RuntimeError("GNOME liefert keine Tastaturbelegung")
            self.tab = tabelle_aus_xkb(os.pread(self.L.ei_keymap_get_fd(km), self.L.ei_keymap_get_size(km), 0).rstrip(b"\0"))
        return self.tab


def tabelle_aus_xkb(roh):
    X = C.CDLL("libxkbcommon.so.0"); P = C.c_void_p; U = C.c_uint32
    for n, res, a in [("xkb_context_new", P, [C.c_int]), ("xkb_context_unref", None, [P]), ("xkb_keymap_unref", None, [P]),
                      ("xkb_keymap_new_from_string", P, [P, C.c_char_p, C.c_int, C.c_int]),
                      ("xkb_keymap_num_levels_for_key", U, [P, U, U]),
                      ("xkb_keymap_key_get_syms_by_level", C.c_int, [P, U, U, U, C.POINTER(C.POINTER(U))]),
                      ("xkb_keysym_to_utf32", U, [U])]:
        f = getattr(X, n); f.restype, f.argtypes = res, a
    ctx = X.xkb_context_new(0); k = X.xkb_keymap_new_from_string(ctx, roh, 1, 0)
    if not k: raise RuntimeError("Tastaturbelegung nicht lesbar")
    tab = {"\n": (28, ()), "\t": (15, ())}
    for lvl, mods in ((0, ()), (1, (42,)), (2, (100,)), (3, (42, 100))):
        for kc in range(9, 100):
            if lvl < X.xkb_keymap_num_levels_for_key(k, kc, 0):
                p = C.POINTER(U)()
                if X.xkb_keymap_key_get_syms_by_level(k, kc, 0, lvl, C.byref(p)) == 1:
                    u = X.xkb_keysym_to_utf32(p[0])
                    if u >= 32 and u != 127: tab.setdefault(chr(u), (kc - 8, mods))
    X.xkb_keymap_unref(k); X.xkb_context_unref(ctx)
    return tab
