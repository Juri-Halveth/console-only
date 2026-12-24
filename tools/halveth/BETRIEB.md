# Vorhandene HALVETH-Befehle prüfen

Die Erweiterung setzt eine vorhandene Bash-Funktion `halveth`, Git und Python ab 3.11 voraus. Sie ergänzt diese Funktion in der laufenden Shell. Es gibt keinen Hintergrunddienst. Beim Laden wird keine Verbindung aufgebaut. Eine neue Sitzung lädt wieder die bisherige Definition, solange die Erweiterung nicht in der eigenen Startdatei eingetragen ist.

## Aktivierung aus dem Checkout

Im Projektstamm in derselben Bash ausführen, in der `halveth` bereits funktioniert. `HALVETH_PROJECTS` kann auf den absoluten Projektordner zeigen, der das Album und die Forschung enthält. Auf Windows native Pfade verwenden, zum Beispiel die Ausgabe von `cygpath -am`. Optional bezeichnet `HALVETH_LAB_PATH` direkt das Forschungslabor und `HALVETH_REVIEW_BRANCH` den lokalen Vergleichszweig. Ein nicht eindeutig gefundenes Projekt bleibt offen.

```bash
source tools/halveth/runtime.bash &&
_halveth_audit_check init &&
halveth status --bindings
```

Der erste Lauf erfasst die lokale Vergleichsbasis in `~/.halveth-local-runs/bindings-v1.json`. Die Basis enthält lokale Pfade und Hashwerte. Sie ist eine Erstbeobachtung. Wiederholtes Initialisieren überschreibt sie nicht. Für einen unabhängigen Vergleich eine neue, private Basis außerhalb eines Git-Projekts über `HALVETH_LOCAL_STATE` auswählen. Die bisherige Basis zum Vergleich aufbewahren. Die Originalfunktion bleibt in der aktuellen Shell verfügbar. `halveth status --ohne-erweiterung` stellt sie in dieser Sitzung wieder her.

## Umfang

| Aufruf | Prüfergebnis |
|---|---|
| `halveth bereit` | Werkzeuge, Belegordner, Routen, AI-Voraussetzungen, Publisher und Projekte. Alte Messungen sind mit Alter gekennzeichnet. |
| `halveth bereit --online` | Zusätzlich öffentlicher GitHub-Stand des Forschungslabors im Vergleich zum lokalen HEAD. Kein Schreibzugriff. |
| `halveth labor aktualisieren` | Ausschließlich auf ausdrücklichen Aufruf das saubere lokale Labor auf den aktuellen öffentlichen Hauptzweig vorziehen. Die Git-Abstammung wird vorab geprüft. Keine inhaltliche Freigabe fremder Commits. |
| `halveth bereit --review` | Nach lokaler Bindungsprüfung das bisherige `halveth ai review-status` aufrufen und dessen NOVA-Ergebnis mit dem freigegebenen Hash vergleichen. |
| `halveth status` | Zusätzliche Bindungen und bisherige Statusanzeige. Die alte Prüfung sieht ihre ursprüngliche Funktionsdefinition. |
| `halveth status --bindings` | Nur die Übersicht. Kein Start der Ziele, kein Download. |
| `halveth pruefen --bindings` | Strenger Vergleich. 1 bei Abweichung, 2 bei unvollständiger Prüfung oder ausstehender Git-Klärung. |
| `halveth pruefen` | Führt zusätzlich die bisherigen Konsolen- und Qwen-Tests aus. Deren Fehler bleiben sichtbar. |
| `halveth status --historie` | Lokales `git cherry` und Dateistand der letzten zwei eigenen Commits gegen lokales `main`. |
| `halveth ai ...` | Profil, Katalog, Revision und Adapter vor dem bisherigen Aufruf auf stderr. Eingaben an den Assistenten werden nicht protokolliert. |
| `halveth studio --quelle` | Gemessener Einstieg und lokaler Git-Zustand. `halveth studio pruefen` ergänzt die bisherige Studio-Prüfung. |
| `halveth vier-filme sichern` | Neue Sicherung des lokalen Deltas mit anschließender erneuter Prüfung. |
| `halveth studio --receipt-demo` | Deterministische Testszene, Digest, Identitäten und JSON-Größen. |
| `halveth studio --benchmark` | Statischer Bildvergleich mit und ohne gemeinsame Zeichenaufrufe. |
| `halveth quantus audit --web` | Station, Webstand, Upstream, Veröffentlichungsvorprüfung und getrennte Beobachtungen. |
| `halveth quantus audit --full` | Ergänzt Geräte, externen Knoten und einen getrennten RTX-Messpunkt. |
| `halveth quantus audit --miner-datei` | Prüft lesbare Windows-Minerdateien unter `50_RUNTIME/QUANTUS_MAINNET` getrennt vom Prozess. Optional den absoluten Dateipfad anfügen. Kein SSH und kein Start des Miners. |

## Welche Quelle gilt?

Die Erkennung wertet literale Ziele im äußeren Bash-Dispatcher und die erkannten Zuweisungen aus. Dynamische Ausdrücke werden nicht ausgeführt. Der Hash des Zweigs schützt die beobachtete Definition gegen unbemerkte Änderungen beim Vergleich. Eingebundene Bibliotheken und alle indirekten Aufrufe werden damit nicht vollständig erfasst. Eine lokal geänderte Vergleichsbasis wäre keine unabhängige Vertrauensquelle.

`PINNED_HISTORICAL` steht für gleiche Bytes wie bei der Erstbeobachtung. `CURRENT` bezieht sich bei Git allein auf den lokalen Vergleich mit dem erwarteten Branch und der lokalen Tracking-Referenz. `DIRTY`, `AHEAD`, `BEHIND`, `DIVERGED`, `MISSING` und `UNKNOWN` bleiben getrennt. Es gibt kein automatisches Fetch, Pull, Checkout oder Zurücksetzen. Die eigentliche Herkunft des Studio-Manifests wird erst nach gesonderter Zuordnung bekannt.

Ein NOVA-Freigabewert gehört zum geprüften Review-Objekt. Der Forschungskatalog ist für diese Prüfung entbehrlich. Die statische Anzeige prüft die Voraussetzungen und meldet das Ergebnis des Rücklesens weiterhin als offen. `halveth bereit --online --review` zeigt den aktuellen Rücklesetest separat. Ein offener Review kann den strengen Gesamtstatus 2 auslösen. Eine nachgewiesene Abweichung verhindert den regulären KI-Aufruf. Die lesende Review-Abfrage bleibt verfügbar.

Die direkte Einrichtung verwendet ab der zweiten Ausgabe ein separates Installationsmanifest für die neuen Module. Die erste lokale Beobachtung der ursprünglichen HALVETH-Routen und Dateien bleibt erhalten. Ein neuer Prüfstand schreibt die lokale Erstbeobachtung nicht um. Der Vergleich dient zum Erkennen lokaler Änderungen. Für den Nachweis der Herkunft des Installationsskripts vor dem Laden dessen unabhängige Prüfsumme abgleichen.

## Lokale Arbeitsstände

Falls `HALVETH_HISTORY_ARCHIVE` auf das vorhandene Nachhall-ZIP zeigt, prüft die Historienansicht die vier benannten Dateien gegen den lokalen Commit. `HALVETH_HISTORY_TIP` kann dessen vollständige ID fixieren. Das Programm liest Git-Objekte, zählt Python-Deklarationen und vergleicht Begriffe. Es startet keine Versuche aus dem ZIP. Gleiche Dateibytes und funktionale Ablösung sind zwei verschiedene Befunde.

Die Album-Sicherung enthält beide Git-Differenzen, Status, Objekte von HEAD, Index und Arbeitsverzeichnis sowie nicht ignorierte neue Dateien. Verzeichnisinhalte werden einzeln gezählt. Ignorierte Dateien, andere Repos und die vollständige Historie gehören nicht dazu. Ein abgebrochener Lauf ohne korrektes Manifest gilt als unvollständig. Die Spalten `index`, `worktree` und `xy` beschreiben die technische Änderung. Die fachliche Begründung bleibt zur Sichtung offen. Die Sicherung kann vertrauliche Arbeitsdaten enthalten. Außerhalb aller Repositories und ohne öffentliche Synchronisierung ablegen. Es erfolgt kein Upload.

## Station und Herkunft

Bei getrennten Checkouts `HALVETH_STATION_PATH` auf das geprüfte Verzeichnis `station` mit `audit.py` und dem zugehörigen Studio und Kandidaten im übergeordneten Projekt setzen. `HALVETH_FEGEFEUER` bezeichnet das geprüfte Verzeichnis `branches/fegefeuer-provenance-transducer` des Forschungslabors. Ohne Vorgaben werden die Unterordner `station` und `fegefeuer` neben dieser Datei verwendet. Diese Verzeichnisse enthalten ausführbaren Python-Code und müssen aus vertrauenswürdigen Quellen stammen.

`--full` braucht die eingerichtete SSH-Verbindung, Node.js mit WebSocket und die lokalen RPCs. Die optionale Ergänzung `--interactive` erlaubt die Schlüsselabfrage im Terminal. Standardmäßig gibt es keine Passwortabfrage. `--json` trennt das Stationsprotokoll vom Ergebnis der Integration. Der Webplan ist eine reine Vorprüfung. Ein anderer historischer Publisher wird dadurch nicht gesperrt. Kein Schlüssel oder Zugang ist für die Webprüfung nötig.

Die getrennten Belege `audit.json` und `occurrences.json` bilden Messwerte sowie deren Herkunft ab. Gleichheit eines Hashwerts spart in diesem Modell lediglich die erneute Speicherung des 32-Byte-Wertes. Sie belegt weder unabhängige Herkunft noch Freigabe. Der RTX-Messpunkt wird vor der Netzabfrage erhoben und hat einen eigenen Zeitpunkt. Eine tatsächlich aktuelle Arbeitsvorlage oder eine Auszahlung folgt daraus nicht.

## Szenen und Tests

Die Szene umfasst 16 Instanzen mit drei Geometrien. Der Test zeichnet das gleiche statische Bild zweimal auf 160 × 160 Pixel und prüft belegte Zellen und Pixelgleichheit. Gezählt werden Zeichenaufrufe und Bytes der Geometrie-, Index- und Verschiebungspuffer je Verfahren. Gesamt-VRAM und GPU-Zeit bleiben offen. Ohne passendes ModernGL oder lokales Linux-EGL endet der optionale Versuch mit `UNAVAILABLE`. Der reguläre Studio-Renderer bleibt unverändert.

```bash
python -I -B -m unittest discover -s tools/halveth -v
```

Die bestehende Testsuite startet diese Gegenproben in einem getrennten Prozess. Sie verwendet temporäre Git-Projekte und eine synthetische Shell. Die Live-Station bleibt außen vor.
