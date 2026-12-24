# Desktop-Wächter

[Deutsch](#deutsch) · [English](#english)

> Beta. Inoffizielles Projekt, nicht von Anthropic. / Beta. Unofficial project, not affiliated with Anthropic.

## Deutsch

Lässt Claude Code einzelne Apps auf dem GNOME-Desktop bedienen, aber nur mit deiner Freigabe.

- Du gibst jede App einzeln frei, für 10 Minuten. Danach fragt der Wächter neu. Auch GNOME fragt jedes Mal selbst.
- Terminals, Dateien, Einstellungen, Browser und Passwort-Apps sind fest gesperrt.
- Not-Aus mit **Strg+Super+Escape**, über den roten Knopf in der oberen Leiste oder im Fenster. Er funktioniert ohne Claude. Nach etwa einer Sekunde noch einmal gedrückt, beendet er auch Claude Desktop.
- Protokoll aller Aktionen unter `~/.local/state/desktop-waechter`, bei getipptem Text nur die Zeichenzahl.

### Installieren (Fedora 45, GNOME 51, Wayland)

> Das COPR-Paket gibt es noch nicht, die beiden `dnf`-Befehle funktionieren erst nach der Veröffentlichung. Bis dahin: `packaging/bauen.sh` ausführen und das RPM aus `bau/rpm/RPMS` installieren.

```bash
sudo dnf copr enable mordu/desktop-waechter
sudo dnf install desktop-waechter
desktop-waechter einrichten
```

Danach einmal ab- und wieder anmelden und mit `desktop-waechter doctor` prüfen. Entfernen: `desktop-waechter entfernen`, dann `sudo dnf remove desktop-waechter`.

### Was er nicht kann

**Der Wächter schützt vor Versehen. Er ist kein Käfig.**

- Ein Programm mit Terminalzugriff, auch Claude Code selbst, kann ihn umgehen, die Taste umbelegen oder die Dialoge bestätigen. Erlaube Befehle in Claude Code deshalb nicht pauschal.
- In einer freigegebenen App kann Claude alles tun, auch speichern und löschen.
- Bilder und Texte aus freigegebenen Fenstern gehen zur Auswertung an Anthropic.
- Die Sperrliste arbeitet mit App-Namen. Eine unbekannte Passwort-App kann durchrutschen.
- Einmal ist die GNOME Shell abgestürzt, direkt nachdem eine frühe Version des Wächters hart beendet wurde. Die Ursache ist offen, der Not-Aus arbeitet seitdem anders.
- Nicht getestet: echte zweite Monitore und Flatpak-Apps.

Wer echte Trennung braucht, lässt Claude in einem eigenen Benutzerkonto oder einer virtuellen Maschine laufen.

## English

Lets Claude Code operate single apps on the GNOME desktop, but only with your approval. The interface is in German.

- You approve each app for 10 minutes, then you are asked again. GNOME asks every time as well.
- Terminals, file managers, settings, browsers and password apps are always blocked.
- Emergency stop with **Ctrl+Super+Escape**, the red button in the top bar or in the window. It works without Claude. Pressed again after about a second, it also quits Claude Desktop.
- Every action is logged in `~/.local/state/desktop-waechter`. For typed text only the length is stored.

### Install (Fedora 45, GNOME 51, Wayland)

> The COPR package is not available yet, the two `dnf` commands will work once it is published. Until then, run `packaging/bauen.sh` and install the RPM from `bau/rpm/RPMS`.

```bash
sudo dnf copr enable mordu/desktop-waechter
sudo dnf install desktop-waechter
desktop-waechter einrichten
```

Log out and in once, then check with `desktop-waechter doctor`. To remove it, run `desktop-waechter entfernen`, then `sudo dnf remove desktop-waechter`.

### What it does not do

**It protects against accidents. It is not a sandbox.**

- A program with terminal access, including Claude Code itself, can bypass it, change the shortcut or confirm the dialogs. Do not allow commands in Claude Code across the board.
- Inside an approved app Claude can do anything, including saving and deleting.
- Images and texts from approved windows are sent to Anthropic for processing.
- The block list works by app name. An unknown password app may slip through.
- GNOME Shell crashed once, right after an early version of this tool was killed. The cause is unknown, the emergency stop works differently since then.
- Not tested: physical second monitors and Flatpak apps.

If you need real isolation, run Claude in its own user account or a virtual machine.

## Entwicklung / Development

- `python3 tests/test_regeln.py`: rules, no desktop needed
- `tests/getrennt.sh`: full test in a hidden second GNOME session with two virtual monitors
- `packaging/bauen.sh`: builds the RPM

## Lizenz / License

[MIT](LICENSE) © mordu. Contains [computer-use-linux](https://github.com/agent-sh/computer-use-linux) (MIT, © Avi Fenesh) for window list, window images and its GNOME extension. License texts of all compiled-in packages are part of the RPM.

---
by **mordu** · [wiki.mordulab.bid](https://wiki.mordulab.bid)
