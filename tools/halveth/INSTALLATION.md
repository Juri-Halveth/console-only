# HALVETH direkt aus Git Bash einrichten

Diesen Einstieg innerhalb einer Shell verwenden, in der die vorhandene Funktion `halveth` geladen ist. Er braucht Git, Python ab 3.11 und die Verbindung zu GitHub. Der Browser und eine zuvor gespeicherte Installationsdatei entfallen.

Aus dem geprüften Checkout heraus ausführen.

```bash
source tools/halveth/einrichten.bash
```

Der Aufruf legt die geprüften Quellen separat in `~/.local/share/halveth/betrieb-20261224` ab. Beim ersten Mal speichert er die lokale Vergleichsbasis, sichert die bisherige `.bashrc` und ergänzt einen markierten Block am Ende. Dieser greift in neuen Sitzungen, wenn die bisherige HALVETH-Funktion bis dahin definiert ist. Beim späteren Shellstart gibt es keinen Netzzugriff.

- `HALVETH_PROJECTS` bezeichnet den absoluten Projekteordner. `--sichern` sichert dort das lokale Album-Delta.
- `HALVETH_REVIEW_BRANCH` wählt einen lokalen Vergleichszweig. `HALVETH_HISTORY_ARCHIVE` und `HALVETH_HISTORY_TIP` können ein vorhandenes Nachhall-Archiv und einen festen Commit binden. Bei genau einem passenden ZIP im Standardordner kann die automatische Erkennung greifen.
- Optional beim ersten Aufruf mit `--station=Eigentümer/Projekt@Commit` das vertrauenswürdige Station-Repository und die vollständige Commit-ID angeben. Der Abruf nutzt einen separaten temporären Git-Ordner. Git oder die bereits konfigurierte GitHub-CLI benötigen Lesezugriff. Die enthaltenen Python-Module werden beim Aufruf der Prüfung ausgeführt. Nur zuvor geprüften Code einbinden.
- `--full` startet die Geräteprüfung. `--interactive` erlaubt dabei die Schlüsselabfrage von OpenSSH. Fehlender Zugriff auf das Station-Repository lässt die Grundfunktionen verfügbar. Der Einstieg versucht dann die vorhandenen lokalen Station- und PC-Statusbefehle und meldet das volle Audit als offen.
- `source tools/halveth/einrichten.bash --remove` entfernt nur den passenden Startblock und stellt die aktuelle Funktion wieder her. Die lokalen Dateien und Sicherungen bleiben erhalten.

Die Erstaufnahme ersetzt keine Versionsfreigabe. Die zugehörigen Quellen und ihre Prüfsummen sind in diesem Einstieg festgeschrieben. Ein erneuter Aufruf verwendet den bestehenden lokalen Stand. Es gibt keinen automatischen Wechsel auf die Spitze von GitHub. [Alle Befehle und Prüfumfang](BETRIEB.md)
