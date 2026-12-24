# HALVETH direkt aus Git Bash einrichten

Diesen Einstieg innerhalb einer Shell verwenden, in der die vorhandene Funktion `halveth` geladen ist. Er braucht Git, Python ab 3.11 und die Verbindung zu GitHub. Der Browser und eine zuvor gespeicherte Installationsdatei entfallen.

Aus dem geprüften Checkout heraus ausführen.

```bash
source tools/halveth/einrichten.bash --bereit
```

Der Aufruf legt die geprüften Quellen separat in `~/.local/share/halveth/betrieb-20261224-r6` ab. Beim ersten Mal speichert er die lokale Vergleichsbasis, sichert die bisherige `.bashrc` und ergänzt einen markierten Block am Ende. Dieser greift in neuen Sitzungen, wenn die bisherige HALVETH-Funktion bis dahin definiert ist. Beim späteren Shellstart gibt es keinen Netzzugriff.

Eine bestehende erste, zweite, dritte, vierte oder fünfte Ausgabe wird nur bei passendem Startblock umgestellt. Die alten Module, die bisherige Datei `bindings-v1.json` und alle Sicherungen bleiben erhalten. Die Module der sechsten Ausgabe werden mit dem separaten Installationsmanifest verglichen. Der Zugriff auf eine vorher eingebundene Station muss beim Wechsel wieder vorhanden oder explizit konfiguriert sein. Ein Wiederholungsversuch kann eine noch fehlende Station ergänzen. Ein bereits vorhandener, abweichender Stationsstand wird abgelehnt.

## Was die Optionen tun

- `HALVETH_ALBUM_BRANCH` benennt den Zielzweig ohne `origin/`. Ohne diese Angabe liest die Albumprüfung das lokale `origin/HEAD`. Ein fehlender Zielzweig bleibt offen. Die Anzahl eigener Commits auf beiden Seiten setzt vollständige Historie mit gemeinsamer Basis voraus. Die Prüfung verändert keine Git-Referenzen.
- `HALVETH_PROJECTS` bezeichnet den absoluten Projekteordner. `--sichern` sichert dort das lokale Album-Delta.
- `HALVETH_REVIEW_BRANCH` wählt einen lokalen Vergleichszweig. `HALVETH_HISTORY_ARCHIVE` und `HALVETH_HISTORY_TIP` können ein vorhandenes Nachhall-Archiv und einen festen Commit binden. Bei genau einem passenden ZIP im Standardordner kann die automatische Erkennung greifen.
- `--station=Eigentümer/Projekt@Commit` benennt ein vertrauenswürdiges Station-Repository und die vollständige Commit-ID. Der Abruf nutzt einen separaten temporären Git-Ordner. Git oder die bereits konfigurierte GitHub-CLI benötigen Lesezugriff. Die enthaltenen Python-Module werden beim Aufruf der Prüfung ausgeführt. Nur zuvor geprüften Code einbinden. Alternativ kann `HALVETH_STATION_PATH` auf ein bereits geprüftes Stationsverzeichnis zeigen.
- `--arbeit` aktiviert die in [BETRIEB.md](BETRIEB.md) aufgezählten Lastbefehle mit Miner-Pause und fordert einmal das Abschalten der beiden Miner an. Der vorhandene Pi-Controller kann eine lokale SSH-Abfrage auslösen. Diesen Schalter nur für die eigenen Geräte verwenden. Kein automatischer Wiederanlauf. Das bloße Laden der Shell sendet keine Schaltbefehle.
- `--arbeit --pi-konsole` prüft die vorhandene Pi-Sitzung und öffnet bei Bedarf einmal die lokale Konsole vor der Pause. Keine automatische Wiederholung der Anmeldung. Die direkte SSH-Abfrage `--interactive` ist davon getrennt. Eine bestehende Pausenregel aus Ausgabe 4 oder 5 wird beim Upgrade übernommen.
- `--sichten` klassifiziert die letzte verifizierte Album-Sicherung. Die Arbeitskopie bleibt erhalten.
- `--bereit` prüft die lokalen Voraussetzungen. `--online` vergleicht das Labor zusätzlich mit GitHub. `--review` prüft die lokale NOVA-Freigabe durch den vorhandenen Adapter. Beide Optionen schließen die lokale Prüfung ein. Der spätere Aufruf lautet `halveth bereit --online --review`.
- `--labor-ff` erlaubt einen lokalen Fast-Forward des sauberen Labor-Hauptzweigs von `8010d324` auf die festgelegte Revision `a6c07b7c`. Er verlangt die erwartete öffentliche HTTPS-Quelle und eine passende Remote-Spitze. Die Referenzen vor und nach dem Versuch werden lokal dokumentiert. Es gibt keinen Branchwechsel und kein automatisches Zusammenführen experimenteller Zweige. Das Album wird hierbei nicht bearbeitet.
- `--labor-aktuell` oder später `halveth labor aktualisieren` wählt ausdrücklich den aktuellen öffentlichen Hauptzweig des Forschungslabors. Der neue Stand muss von der geprüften Revision `a6c07b7c` abstammen. Das Programm prüft die Git-Abstammung und den lokalen Zustand. Eine inhaltliche Freigabe aller neuen Commits ist damit nicht verbunden. Dieser Modus wird nie beim Start einer Shell oder bei `halveth bereit` aktiviert.
- `--miner-datei` prüft den Inhalt passender lokaler Dateien für den Windows-Miner. Der Prozessbezug muss gesondert durch die Geräteprüfung bestätigt werden. Windows-Zugriffsrechte bleiben unverändert.
- `--full` startet die Geräteprüfung. `--interactive` erlaubt die Schlüsselabfrage von OpenSSH. Fehlender Zugriff auf das Station-Repository lässt bei einer Erstinstallation die Grundfunktionen verfügbar. Der Einstieg versucht dann die vorhandenen lokalen Station- und PC-Statusbefehle und meldet das volle Audit als offen.
- `source tools/halveth/einrichten.bash --remove` entfernt nur den passenden Startblock und stellt die aktuelle Funktion wieder her. Die lokalen Dateien und Sicherungen bleiben erhalten.

Die Erstaufnahme ersetzt keine Versionsfreigabe. Die zugehörigen Quellen und ihre Prüfsummen sind in diesem Einstieg festgeschrieben. Ein erneuter Aufruf verwendet den bestehenden lokalen Stand. Es gibt keinen automatischen Wechsel auf die Spitze von GitHub. Exit 1 bedeutet eine festgestellte Abweichung und hat Vorrang vor offenen Punkten mit Exit 2. Die einzelnen Befunde bleiben getrennt. [Alle Befehle und Prüfumfang](BETRIEB.md)
