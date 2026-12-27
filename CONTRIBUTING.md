# Contributing

🇩🇪 [Deutsch](#mithelfen)

Thanks for wanting to help with Desktop-Wächter! English and German are both fine.

- **Found a bug or have an idea?** Open an [issue](https://github.com/mordu646/desktop-waechter/issues/new/choose). The form asks for everything I need.
- **Security problem?** Please report it privately, see [SECURITY.md](SECURITY.md).
- **Want to change something?** Small fixes can go straight into a pull request. For anything bigger, please open an issue first, so you don't work for nothing.

## Pull requests

- One topic per pull request, with a sentence on what changes and why.
- Run `python3 tests/test_regeln.py` before you open a pull request; it needs no desktop, and GitHub runs it too. `tests/getrennt.sh` runs the full test in a hidden second GNOME session.
- If the usage changes, update both `README.md` and `README.de.md`.
- If users will notice the change, add a line under "Unreleased" at the top of [CHANGELOG.md](CHANGELOG.md). Create that section if it is missing.

Your contribution is published under the license of this project ([MIT](LICENSE)).

## Mithelfen

Schön, dass du bei Desktop-Wächter mithelfen willst! Deutsch und Englisch sind beide in Ordnung.

- **Fehler gefunden oder eine Idee?** Öffne ein [Issue](https://github.com/mordu646/desktop-waechter/issues/new/choose). Das Formular fragt alles Nötige ab.
- **Sicherheitslücke?** Bitte vertraulich melden, siehe [SECURITY.md](SECURITY.md).
- **Du willst etwas ändern?** Kleine Korrekturen gern direkt als Pull Request. Bei Größerem bitte zuerst ein Issue öffnen, damit du dir keine Arbeit umsonst machst.

### Pull Requests

- Ein Thema pro Pull Request, mit einem Satz dazu, was sich ändert und warum.
- Vor einem Pull Request bitte `python3 tests/test_regeln.py` ausführen. Das braucht keinen Desktop, und GitHub führt es ebenfalls aus. `tests/getrennt.sh` macht den vollen Test in einer versteckten zweiten GNOME-Sitzung.
- Ändert sich die Bedienung, bitte `README.md` und `README.de.md` anpassen.
- Merken Nutzer etwas von der Änderung, bitte oben in [CHANGELOG.md](CHANGELOG.md) eine Zeile unter „Unreleased“ ergänzen. Fehlt der Abschnitt, leg ihn an.

Dein Beitrag erscheint unter der Lizenz dieses Projekts ([MIT](LICENSE)).
