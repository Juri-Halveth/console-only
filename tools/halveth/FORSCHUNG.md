# Welche Prüfung läuft?

Die vorhandene Git-Bash-Funktion `halveth` übergibt den lokalen Stamm, den V5-Archivordner und den Pfad zur bestehenden Ubuntu-Garden-Installation an `forschung.sh`. Der Dispatcher gehört in die aktive Console-Kopie. Ein zusätzliches globales Programm ist nicht erforderlich.

Zunächst `halveth forschung version` ausführen. `halveth forschung status` trennt den SAT-Status vom Rang-3-Auftrag. Die bisherigen SAT-Felder von `status --json` bleiben erhalten, `rang3` enthält den zusätzlichen Beleg. `halveth forschung v5 status` bleibt der eigene V5-Status.

## Reproduktion

- `halveth forschung 79 pruefen` liest den historischen Zusatz. Die vollständige historische Expansion hat den Aufruf `halveth forschung 79 pruefen --voll`.
- `halveth forschung rang3 pruefen --json` prüft die positiven Zeugen und die Protokolle neu. Der native Ausschluss erhält einen separaten Status.
- `halveth forschung rang3 start --messung 0` startet fünf gebundene Abschnitte im Vordergrund. Dieselbe Nummer erlaubt geprüfte Wiederverwendung. Eine andere, unbenutzte Nummer erzeugt neue Messungen.
- `halveth forschung rang3 status --json` liefert Auftrags-IDs und Abschnittsbelege. Eine Pause aus einer zweiten Shell erfolgt mit `halveth forschung rang3 pause`. `halveth forschung rang3 weiter` setzt den Auftrag fort. Der unterbrochene Abschnitt wird in einem neuen Versuch begonnen.
- `halveth forschung pruefen` führt die historische Prüfung und das neue Replay aus. Ohne fünf gültige Garden-Belege meldet die Sammelprüfung einen Fehler. `halveth forschung pruefen --voll` fordert zusätzlich die historische Vollprüfung und eine neue native Messnummer an.

Die Integration erwartet im Labor `mathematikraum/sat/struktur/rang3/pruefstand.py`, im vorhandenen Nachweisordner `evidence/HALVETH-RANG3-EXAKT.zip` und im bisherigen Ausgabeordner `HALVETH-Funktionsrekonstruktion-V5.zip`. Andere Archive und geänderte Bytes werden abgelehnt. Die privaten Pakete und die lokale Bash-Konfiguration sind keine Bestandteile des Console-Commits.

Der lokale Router liest für `halveth fusion` den aktuellen Hilfetext aus `fusion-aktuell.md`. `halveth fusion archiv` zeigt den historischen Einstieg. Die damalige Paketprüfung und die Verfügbarkeit historischer Medien sind eigenständige Fragen.
