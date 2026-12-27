<p align="center">
  <img src="data/bid.mordulab.DesktopWaechter.svg" width="96" alt="Symbol des Desktop-Wächters">
</p>

# Desktop-Wächter für Fedora

Der **Desktop-Wächter** lässt Claude Code einzelne Apps auf dem GNOME-Desktop bedienen, aber nur mit deiner Freigabe. Ein Not-Aus nimmt Claude jederzeit das Steuer ab, auch ohne dass Claude dabei mithilft.

🇬🇧 [English version](README.md) · 📖 [Wiki](https://wiki.mordulab.bid) · 📦 [COPR](https://copr.fedorainfracloud.org/coprs/mordu/desktop-waechter/)

[![Geschrieben in: Python](https://raw.githubusercontent.com/mordu646/mordu646/main/assets/badges/python-de.svg)](https://github.com/mordu646/desktop-waechter)
[![Lizenz: MIT](https://raw.githubusercontent.com/mordu646/mordu646/main/assets/badges/mit-de.svg)](LICENSE)
[![Buy Me a Coffee: mordu](https://raw.githubusercontent.com/mordu646/mordu646/main/assets/badges/buy-me-a-coffee.svg)](https://buymeacoffee.com/mordu)

> **Beta. Inoffizielles Community-Projekt**, nicht von Anthropic. Claude ist eine Marke von Anthropic.
> **Der Wächter schützt vor Versehen. Er ist kein Käfig.** Lies bitte zuerst, [was er nicht kann](#was-er-nicht-kann).

<p align="center">
  <img src="docs/screenshots/approval.png" width="320" alt="Desktop-Wächter fragt, ob Claude den Taschenrechner 10 Minuten steuern darf">
  <img src="docs/screenshots/main.png" width="320" alt="Desktop-Wächter, während Claude den Taschenrechner bedienen darf, mit dem Knopf NOT-AUS">
</p>

## Installation

Für Fedora 45 (x86_64) mit GNOME 51 unter Wayland. Außerdem brauchst du Claude Code.

```bash
sudo dnf copr enable mordu/desktop-waechter
sudo dnf install desktop-waechter
```

Danach richtest du ihn ein:

```bash
desktop-waechter einrichten
```

Melde dich einmal ab und wieder an und prüfe dann mit `desktop-waechter doctor`, ob alles passt.

## Benutzung

Du gibst jede App einzeln frei, für 10 Minuten. Danach fragt der Wächter neu. Auch GNOME fragt jedes Mal selbst. Terminals, Dateiverwaltung, Einstellungen, Browser und Passwort-Apps sind fest gesperrt.

Bei Apps, die der Wächter nicht kennt, warnt er zuerst deutlich. Erlauben kannst du sie erst, wenn du ein Kästchen angekreuzt hast.

Liegt die App auf einer anderen Arbeitsfläche, fragt der Wächter, bevor Claude dorthin wechselt. Nach der Aufgabe landest du wieder auf deiner.

| Not-Aus | Was passiert |
|---|---|
| <kbd>Strg</kbd>+<kbd>Super</kbd>+<kbd>Escape</kbd> | Nimmt Claude sofort das Steuer ab |
| Roter Knopf in der oberen Leiste | Dasselbe |
| Knopf **NOT-AUS** im Fenster | Dasselbe |
| <kbd>Strg</kbd>+<kbd>Super</kbd>+<kbd>Escape</kbd> nach etwa einer Sekunde noch einmal | Beendet zusätzlich Claude Desktop |

Danach bleibt die Steuerung gesperrt, bis du im Fenster auf **Wieder einschalten** klickst.

### Protokoll

Alle Aktionen stehen unter `~/.local/state/desktop-waechter`. Bei getipptem Text wird nur die Zeichenzahl gespeichert.

### Im Terminal

```bash
desktop-waechter oeffnen      # Fenster öffnen
desktop-waechter doctor       # Einrichtung prüfen
desktop-waechter einrichten   # einrichten
desktop-waechter entfernen    # Einrichtung zurücknehmen
```

## Was er nicht kann

- **Terminalzugriff hebelt ihn aus.** Ein Programm mit Terminalzugriff, auch Claude Code selbst, kann ihn umgehen, die Taste umbelegen oder die Dialoge bestätigen. Erlaube Befehle in Claude Code deshalb nicht pauschal.
- **Freigegeben heißt freigegeben.** In einer freigegebenen App kann Claude alles tun, auch speichern und löschen.
- **Bilder und Texte verlassen den Rechner.** Inhalte aus freigegebenen Fenstern gehen zur Auswertung an Anthropic.
- **Die Sperrliste hat Grenzen.** Sie prüft den Namen einer App und was die App über sich selbst angibt. Ein Programm, das sich tarnt, löst nur die Warnung aus.
- **Ein Zeichen kann verrutschen.** Wechselst du mit Maus oder Geste das Fenster, während Claude tippt, kann ein einzelnes Zeichen bei dir landen. Danach bricht das Tippen ab. Solange du Super, Strg oder Alt hältst, tippt Claude nicht.
- **Mitteilungen sind nicht abgedeckt.** Eine Mitteilung über einem freigegebenen Fenster kann im Bild erscheinen oder einen Klick abbekommen.
- **Ein Absturz ist ungeklärt.** Die GNOME Shell ist einmal abgestürzt, direkt nachdem eine frühe Version des Wächters hart beendet wurde, und zwar beim Entfernen seines Symbols aus dem Dash. Dabei lief eine Dock-Erweiterung, die diesen Teil von GNOME verändert. Dass sie die Ursache war, ist nicht belegt. Der Not-Aus arbeitet seitdem anders.
- **Nicht getestet:** echte zweite Monitore. Flatpak ist nur mit einer kleinen Test-App geprüft.

Wer echte Trennung braucht, lässt Claude in einem eigenen Benutzerkonto oder einer virtuellen Maschine laufen.

## Entfernen

```bash
desktop-waechter entfernen
sudo dnf remove desktop-waechter
```

Der erste Befehl löscht auch das Protokoll.

## Hilfe bei Problemen

**Etwas funktioniert nicht.** Starte `desktop-waechter doctor`. Der Befehl prüft Pakete, Desktop und Einrichtung und nennt zu jedem Problem eine Lösung.

**Etwas anderes?** Melde es gern als [Issue](https://github.com/mordu646/desktop-waechter/issues), am besten mit der Ausgabe von `desktop-waechter doctor`.

<details>
<summary><b>Für Entwickler</b></summary>

- `python3 tests/test_regeln.py`: prüft die Regeln, ohne Desktop
- `tests/getrennt.sh`: kompletter Test in einer versteckten zweiten GNOME-Sitzung mit zwei virtuellen Monitoren, mit `PROBE=flaechen` für unbekannte Apps, Arbeitsflächen und Flatpak
- `packaging/bauen.sh`: baut Quellpaket und RPM in `bau/rpm`. Braucht `git rpm-build cargo rust gcc desktop-file-utils`

</details>

## Lizenz

[MIT](LICENSE) © mordu. Enthält [computer-use-linux](https://github.com/agent-sh/computer-use-linux) (MIT, © Avi Fenesh) für Fensterliste, Fensterbilder und dessen GNOME-Erweiterung. Die Lizenztexte aller einkompilierten Pakete liegen dem RPM bei.

---
by **mordu** · [wiki.mordulab.bid](https://wiki.mordulab.bid)
