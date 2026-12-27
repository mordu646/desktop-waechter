<p align="center">
  <img src="data/bid.mordulab.DesktopWaechter.svg" width="96" alt="Desktop-Wächter icon">
</p>

# Desktop-Wächter for Fedora

**Desktop-Wächter** ("desktop guard") lets Claude Code operate single apps on the GNOME desktop, but only with your approval. An emergency stop takes control away at any time, even without Claude's help.

🇩🇪 [Deutsche Version](README.de.md) · 📖 [Wiki](https://wiki.mordulab.bid) · 📦 [COPR](https://copr.fedorainfracloud.org/coprs/mordu/desktop-waechter/)

[![Written in: Python](https://raw.githubusercontent.com/mordu646/mordu646/main/assets/badges/python-en.svg)](https://github.com/mordu646/desktop-waechter)
[![License: MIT](https://raw.githubusercontent.com/mordu646/mordu646/main/assets/badges/mit-en.svg)](LICENSE)
[![Buy Me a Coffee: mordu](https://raw.githubusercontent.com/mordu646/mordu646/main/assets/badges/buy-me-a-coffee.svg)](https://buymeacoffee.com/mordu)

> **Beta. Unofficial community project**, not affiliated with or endorsed by Anthropic. Claude is a trademark of Anthropic.
> **It protects against accidents. It is not a sandbox.** Please read [what it does not do](#what-it-does-not-do) first.

<p align="center">
  <img src="docs/screenshots/approval.png" width="320" alt="Desktop-Wächter asking whether Claude may control the calculator for 10 minutes">
  <img src="docs/screenshots/main.png" width="320" alt="Desktop-Wächter while Claude is allowed to use the calculator, with the emergency stop button">
</p>

## Install

For Fedora 45 (x86_64) with GNOME 51 on Wayland. You also need Claude Code.

```bash
sudo dnf copr enable mordu/desktop-waechter
sudo dnf install desktop-waechter
```

Then set it up:

```bash
desktop-waechter einrichten
```

Log out and in once, then check that everything works with `desktop-waechter doctor`.

## Usage

The interface is in German only.

You approve each app for 10 minutes, then you are asked again. GNOME asks every time as well. Terminals, file managers, settings, browsers and password apps are always blocked.

For apps it does not know, the window shows a clear warning first, and you have to tick a box before you can allow them.

If the app is on another workspace, you are asked before Claude switches there. When the task is done, you are taken back.

| Emergency stop | What it does |
|---|---|
| <kbd>Ctrl</kbd>+<kbd>Super</kbd>+<kbd>Escape</kbd> | Takes control away from Claude immediately |
| Red button in the top bar | Same |
| **NOT-AUS** button in the window | Same |
| <kbd>Ctrl</kbd>+<kbd>Super</kbd>+<kbd>Escape</kbd> again after about a second | Also quits Claude Desktop |

Control stays blocked afterwards until you click **Wieder einschalten** (Turn back on) in the window.

### Log

Every action is logged in `~/.local/state/desktop-waechter`. For typed text only the length is stored.

### In the terminal

```bash
desktop-waechter oeffnen      # open the window
desktop-waechter doctor       # check the setup
desktop-waechter einrichten   # set up
desktop-waechter entfernen    # undo the setup
```

## What it does not do

- **Terminal access defeats it.** A program with terminal access, including Claude Code itself, can bypass it, change the shortcut or confirm the dialogs. Do not allow commands in Claude Code across the board.
- **Approved means approved.** Inside an approved app Claude can do anything, including saving and deleting.
- **Images and texts leave your computer.** Content from approved windows is sent to Anthropic for processing.
- **The block list has limits.** It checks the name of an app and what the app says about itself. A program that hides what it is only triggers the warning.
- **One character can slip.** If you switch windows with the mouse or a gesture while Claude is typing, a single character may land in your window. Then typing stops. While you hold Super, Ctrl or Alt, Claude does not type.
- **Notifications are not covered.** A notification on top of an approved window can show up in the image or catch a click.
- **One crash is unexplained.** GNOME Shell crashed once, right after an early version of this tool was killed, while the dash was removing its icon. A dock extension was active that changes this part of GNOME, but it is not proven to be the cause. The emergency stop has worked differently since then.
- **Not tested:** physical second monitors. Flatpak apps were tested with a small test app only.

If you need real isolation, run Claude in its own user account or a virtual machine.

## Remove

```bash
desktop-waechter entfernen
sudo dnf remove desktop-waechter
```

The first command also deletes the log.

## Troubleshooting

**Something doesn't work.** Run `desktop-waechter doctor`. It checks packages, desktop and setup and names a fix for each problem (in German).

**Something else?** Please open an [issue](https://github.com/mordu646/desktop-waechter/issues), ideally with the output of `desktop-waechter doctor`.

<details>
<summary><b>For developers</b></summary>

- `python3 tests/test_regeln.py`: tests the rules, no desktop needed
- `tests/getrennt.sh`: full test in a hidden second GNOME session with two virtual monitors, with `PROBE=flaechen` for unknown apps, workspaces and Flatpak
- `packaging/bauen.sh`: builds the source package and the RPM in `bau/rpm`. Needs `git rpm-build cargo rust gcc desktop-file-utils`

</details>

## License

[MIT](LICENSE) © mordu. Contains [computer-use-linux](https://github.com/agent-sh/computer-use-linux) (MIT, © Avi Fenesh) for the window list, window images and its GNOME extension. The license texts of all compiled-in packages are part of the RPM.

---
by **mordu** · [wiki.mordulab.bid](https://wiki.mordulab.bid)
