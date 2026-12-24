import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import St from 'gi://St';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';

const APP = 'bid.mordulab.DesktopWaechter';
const NOTAUS = '@NOTAUS@';

export default class Waechter extends Extension {
    enable() {
        this._knopf = new PanelMenu.Button(0.5, 'Desktop-Wächter Not-Aus', true);
        this._knopf.add_child(new St.Label({
            text: 'NOT-AUS', y_align: Clutter.ActorAlign.CENTER,
            style: 'background-color: #c01c28; color: #ffffff; font-weight: bold; border-radius: 8px; padding: 2px 10px;',
        }));
        this._knopf.connect('button-press-event', () => this._notaus());
        this._knopf.connect('touch-event', (_a, e) =>
            e.type() === Clutter.EventType.TOUCH_BEGIN ? this._notaus() : Clutter.EVENT_PROPAGATE);
        this._knopf.visible = false;
        Main.panel.addToStatusArea('desktop-waechter', this._knopf, 0, 'right');
        // Sichtbar, solange der Wächter läuft.
        this._watch = Gio.bus_watch_name(Gio.BusType.SESSION, APP, Gio.BusNameWatcherFlags.NONE,
            () => { this._knopf.visible = true; }, () => { this._knopf.visible = false; });
        this._neu = global.display.connect('window-created', (_d, w) => this._pruefen(w));
        for (const a of global.get_window_actors())
            this._pruefen(a.meta_window);
    }

    _notaus() {
        try { Gio.Subprocess.new(['/bin/sh', NOTAUS], Gio.SubprocessFlags.NONE); } catch (e) { logError(e, 'Not-Aus'); }
        return Clutter.EVENT_STOP;
    }

    // Die App-Kennung steht beim Anlegen des Fensters oft noch nicht fest.
    _pruefen(w) {
        const vorn = () => {
            if (w.get_wm_class() !== APP)
                return false;
            w.make_above();
            w.stick();
            return true;
        };
        if (!vorn())
            w.connectObject('notify::wm-class', vorn, this);
    }

    disable() {
        for (const a of global.get_window_actors()) {
            a.meta_window.disconnectObject(this);
            if (a.meta_window.get_wm_class() === APP)
                a.meta_window.unmake_above();
        }
        global.display.disconnect(this._neu);
        Gio.bus_unwatch_name(this._watch);
        this._knopf.destroy();
        this._knopf = null;
    }
}
