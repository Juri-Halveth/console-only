# Console Zero Garden · Experiment 01

Ein Keim und seine Äste entstehen ausschließlich durch ausdrückliche Konsolenbefehle.
Jeder Schritt hat eine laufende Nummer, UTC-Zeit und einen verketteten SHA-256-Beleg.
`verify` rekonstruiert den Baum, `render` zeichnet daraus ein lokales HTML-Bild.
Der Renderer lädt keine externen Ressourcen, benutzt kein Modell und schreibt
nur `.zero/garden/`. Es ist eine Visualisierung von eingegebenen Beziehungen,
kein selbst lernendes System und keine reale Außenmessung.

Aus dem Projektordner in Git Bash:

```bash
./garden init
./garden seed 'Konsole'
./garden branch 'Konsole' 'Welten'
./garden branch 'Konsole' 'Quellen'
./garden branch 'Welten' 'Licht'
./garden verify
./garden render
./garden open
```

`./garden open` öffnet die neu gerenderte lokale Datei im Standardbrowser.
Wenn der Browseraufruf scheitert, bleibt `.zero/garden/view.html` erhalten.
Weitere `branch`-Befehle erweitern denselben Baum; danach erneut `open`
ausführen. `./garden status` zeigt die komplette Wachstumsspur.

Version 0.2: Ein Klick auf Knoten oder Listenzeile öffnet die lokale
Wachstumsspur des gewählten Schritts und zoomt optisch auf ihn. Eltern,
direkte Kinder, UTC-Zeit und Beleg sind sichtbar; „Zur Gesamtansicht“
führt zurück. Das funktioniert über lokale Fragmentlinks und CSS ohne
JavaScript oder Internet. Hinter einem Knoten liegt noch kein fremdes
Projekt oder eine frei ausführbare App. Diese Anschlüsse brauchen später
eigene, ausdrücklich gebundene Quellen und Befehle. Zoomen ist eine
begrenzte Ansicht der vorhandenen höchstens 48 Knoten, kein unendlicher
Speicher oder automatisches Wachstum.

Version 0.2.1: Nach dem Öffnen eines Knotens sind ein stets sichtbarer
„Gesamtansicht“-Knopf und die freie Fläche als Rückweg per Maus oder Touch
verfügbar. Beim Rückweg wird nur der optische Zoom zurückgesetzt;
Wachstumsereignisse bleiben erhalten.

Version 0.3: `./garden describe 'Welten' 'Hier entsteht unser erster Raum.'`
ergänzt eine belegte Beschreibung. Der Garten zeigt eine Vorschau und eine
„Tür öffnen“-Verbindung auf eine eigene lokale Seite mit vollständiger Notiz,
direkten Kindern, Elternraum, UTC-Zeit und Rückweg. Die Räume erhalten
unterschiedliche, aus dem Knotenschritt bestimmte Farbwelten. Spätere Beschreibungen bleiben als
Ereignisse erhalten; die jüngste wird gezeigt. Vorhandene v0.1/v0.2-Belege
werden beim Lesen unverändert übernommen. Der Raum zeigt nur ausdrücklich
eingegebenen Text; es wird kein fremder Code, Projekt oder Asset gestartet.
Höchstens 256 Ereignisse, Notizen bis 1200 Zeichen. Ein äußerer Prozess mit
gleichen Dateirechten kann weiterhin Belege und HTML ersetzen.

Version 0.3.1: `./garden portal 'Welten' universum` bindet den vorhandenen
öffentlichen HALVETH-NETZ-Flugraum als bewusst zu öffnenden Link an die Tür.
Der Link führt auf `https://juri-halveth.github.io/universum/` und wird nur
auf der Raumseite angezeigt. Rendern lädt weder die Seite noch ihren Code.
Ein Klick öffnet die externe Website in einem neuen Tab; sie bleibt ein
separates Projekt mit eigener Quellen- und Lizenzkarte. Der Garten übernimmt
keine Modelle, Daten oder Rechte aus diesem Projekt.

Version 0.4: `./garden live` startet eine lokale, lesende Ansicht auf
`127.0.0.1` und öffnet sie im Browser. Solange der Befehl in diesem
Terminal läuft, liest die Seite alle zwei Sekunden frisch geprüfte
Garten- und Ausführungsbelege. Der Zeitregler zeigt die aufgezeichnete
Reihenfolge, Knoten und Ereignispunkte sind anklickbar, Maus oder Touch
können den Raum verschieben; Mausrad und Schaltflächen zoomen. Die Achsen
stellen Zweig, Tiefe und aufgezeichnete Zeit dar. Sie sind keine
physikalische vierte Dimension und kein Blick auf unbeobachtete Prozesse.

In einem zweiten Git-Bash-Terminal kann ein **ausdrücklich gewählter**
lokaler Prozess mit Start, Ausgang, Exit-Code und begrenzter Ausgabe
protokolliert werden:

```bash
cd "$HOME/console-zero"
./garden run 'Welten' -- python -B -c 'print("Hallo aus dem echten Lauf")'
```

`run` startet das angegebene Programm ohne Shell-Interpretation, im
Console-Zero-Ordner und mit geschlossenem Standard-Eingang. Für Bash-Code
ist ausdrücklich `-- bash -lc '...'` möglich. Der Kurzlauf hat 30 Sekunden
Zeitbudget einschließlich der Ausgabe. Der Beleg übernimmt die ersten
4096 Ausgabe-Bytes. Bei Zeitablauf beendet Garden die eigene POSIX-Prozessgruppe
beziehungsweise das Windows-Jobobjekt samt zugehörigen Kindern. Beim Langauftrag
`job` gilt das auch für den ausdrücklichen Abbruch. Ein außerhalb dieser Gruppe
arbeitender Dienst hat einen eigenen Lebenszyklus. Ein reguläres `EXITED` meldet
den Exit-Code des gewählten Programms nach dem Schließen der Ausgabepipe.

Garden reserviert vor dem Start Platz für den Abschlussbeleg. Ein offener
START nach einem Absturz lässt die Wirkung ungeklärt. Auch bis zu einem
TIMEOUT können bereits Dateien geschrieben worden sein. Prüfe den Zustand der
Zieldateien vor einem erneuten Lauf. Eine nicht gestartete oder mit Fehler
beendete Ausführung erhält ihren eigenen Status. Befehlsargumente und
Ausgabe stehen lokal im Beleg und können Geheimnisse enthalten; daher
keine Passwörter oder Schlüssel in diesen Aufruf einfügen. Die Seite
publiziert nichts und liest keine beliebigen fremden Prozesse, Shells,
Repos oder GitHub-Aktionen. Andere Arbeit muss ausdrücklich durch
`./garden run` gestartet werden, um als gemessener Lauf aufzutauchen.
Der lokale Server stoppt mit Strg+C. Sein Browser-Tab zeigt danach den
letzten Stand und meldet den unterbrochenen Kontakt. Die Datei
`.zero/garden/runs.jsonl` ist eine eigene Hash-Kette mit höchstens
128 Start-/Ende-Ereignissen, weiterhin kein Schutz vor jemandem mit
denselben lokalen Schreibrechten.

Grenzen: höchstens 48 Knoten, ein Keim, genau ein Elternknoten pro Ast.
Keine gleichzeitigen Schreiber; eine Stromunterbrechung mitten im Schreiben
kann eine unvollständige letzte Zeile hinterlassen, die `verify` dann ablehnt.
Die Hash-Kette erkennt gewöhnliche Beschädigung, schützt aber nicht gegen
einen Prozess mit denselben Schreibrechten. Browserdarstellung ist optional:
die Ereignisse bleiben auch ohne Browser vollständig prüfbar.

## Traceback-Observer

`./garden traceback [RUN_ODER_JOB_ID] [--limit 20]` liest die vorhandenen
Hash-gebundenen Kurzlauf- und Langauftragsbelege. Es wird kein Programm gestartet.
Die ID ist vollstaendig oder ein eindeutiges Hex-Praefix (12 bis 32 Zeichen).
Die Ausgabe ist JSON; Python-Tracebacks und typische Node/V8-Stacks werden
als Textmuster erkannt. Meldungstexte, Quelltextzeilen, Verzeichnispfade und
Startargumente werden nicht ausgegeben. Auch Dateinamen und Funktionsnamen
koennen sensible Angaben enthalten; Berichte bleiben lokal.
Unvollstaendige Ausgaben bleiben ungeklaert. Das ist kein Nachweis einer
Schwachstelle, Zustandsaenderung, Quellrevision oder Autorisierung.
Historische Logs und ihre Formate bleiben unveraendert. Keine Netzsuche.

## Windows-Prozessauflösung

`run` und `job` benutzen denselben Prozessstart. Der vorhandene Git-Bash-
Launcher bindet seine tatsächliche `bash.exe` als absoluten Windows-Pfad.
Ein nacktes `bash` oder `bash.exe` startet unter Windows genau diese Datei,
nicht automatisch die gleichnamige WSL-Brücke. Ohne Bindung wird ein
expliziter absoluter Pfad verlangt. `python` bezeichnet unter Windows den
Interpreter, der Garden ausführt. Andere native Programmnamen werden über
absolute lokale Einträge des geerbten Windows-PATH aufgelöst (kein implizites
Arbeitsverzeichnis, keine automatische UNC-Suche). Relative explizite Pfade
werden gegen das Repository aufgelöst; absolute Pfade bleiben ausdrücklich
gewählt. Mehrdeutige laufwerksrelative und wurzelrelative Pfade werden
abgewiesen. Batchdateien (.cmd/.bat) benötigen einen ausdrücklich gewählten
Interpreter; keine automatische Shell. POSIX-Prozessauflösung unverändert.

Die Argumente nach dem Programmnamen werden nicht verändert oder als neuer
Shelltext ausgewertet. Für Shellbefehle ist `bash -c` ausdrücklich zu wählen.
Der Windows-Start gibt den gewählten Programmpfad lokal aus; der bisherige
Belegvertrag bleibt unverändert. Ein fehlender Start ist `SPAWN_ERROR`, ein
wirklich gestarteter Prozess mit Exitcode 127 bleibt `EXITED` / `127`. Die
Garden-CLI meldet wie bisher fehlgeschlagene Läufe mit Status 1; der
ursprüngliche Prozesscode steht im Beleg. Kein automatischer Wiederholversuch,
kein PATH-Umschreiben, keine Änderungen an WSL, Ollama oder anderen Diensten.
Der Resolver prüft Existenz und Auswahl, nicht die Vertrauenswürdigkeit einer
EXE oder die von ihr gestarteten Unterprozesse. Keine Offline-Garantie.

Die Auflösung liegt in `src/garden_process.py` vor dem vorhandenen
Prozessgruppenstart. POSIX-Prozessgruppen und Windows-Jobobjekte bleiben
erhalten, einschließlich Abbruch und Freigabe eigener Kindprozesse.

## Lokale Forschung mit Garden

Die Befehle verwenden den gebundenen Linux-Arbeitsstand. Eine eingerichtete Git-Bash-Funktion kann diese Schnittstelle als `halveth forschung` nach WSL durchreichen. Die benutzerspezifische Zuordnung wird lokal verwaltet.

```bash
bash garden forschung start
bash garden forschung status
bash garden forschung status --json
bash garden forschung pause
bash garden forschung weiter
```

Der Start läuft im Vordergrund. Für Status und Pause eine zweite Shell verwenden. Ein Pausenwunsch bleibt bis zum Fortsetzen bestehen. Ein unterbrochener Löser beginnt nur den offenen Versuch neu. Eine zweite Ausführung desselben Vergleichs prüft die gespeicherten Dateien. Ein vollständig aufgezeichnetes Zeitlimit bleibt als Ergebnis der Messung erhalten. Ein neuer Versuch mit anderen Budgets gehört zu einem neuen Vergleich.

### Lokale Bindungen

Die Begleitdateien liegen unter `.zero/garden/research-v1/`. Das bisherige Garden-Journal behält sein Schema. Der Lauf setzt Linux mit systemd-Benutzerdiensten, Speichercontroller, taskset und Python ab 3.11 voraus. Die Konfiguration in `config.json` ist ausschließlich für vertrauenswürdige lokale Pfade bestimmt.

* `schema` hat den Wert `halveth.garden.local.1`. `lab` enthält den Git-Checkout des Forschungslabors mit dem Verzeichnis `mathematikraum/sat`. `frozen` enthält die vorab erzeugten Fälle und die Datei `plan.json`. `plan_sha256` bindet deren exakte Bytes.
* `original`, `historical`, `proposal` und `gate` benennen die ursprüngliche CNF, das zugehörige Algebra-Zertifikat, den strukturierten Vorschlag und den Bericht der nativen Kontrollläufe. Zu jedem Feld gehört ein Feld mit dem Suffix `_sha256`. `old_augmented` bindet die frühere erweiterte CNF per SHA-256.
* `tools` enthält absolute ausführbare Pfade für `python`, `cms`, `kissat`, `frat`, `drat` und `lrat`. `tool_hashes` enthält die entsprechenden SHA-256-Werte. Die unabhängigen Prüfer drat-trim und lrat-check müssen außerdem im Dienstpfad liegen.
* `status.json` zeigt den letzten Prüfstand. `results.json` enthält die einzelnen Messungen. `evaluation.json` ergänzt eine separat erstellte zyklusgebundene Bewertung. Jobverzeichnisse enthalten die konkreten Eingaben als Referenzen, den Befehl, alle erreichten Phasen, den Abschluss und die Prüfsummen.

### Qwen und NOVA

Der Shell-Adapter unter `tools/qwen` verwendet den ausgewählten vorhandenen NOVA-Katalog und die gepinnte Laufzeit. Lernkarten und die separat zugelassene Review-Quelle können in zwei verschiedenen Katalogen liegen. `pruefstand` liest die im jeweiligen Kontext gebundenen Belege zurück. Lernstudio-Pfad und Inhaltsrevision werden über `HALVETH_LERNSTUDIO` und `HALVETH_LERNSTUDIO_REVISION` gesetzt. `HALVETH_PYTHON` wählt den Interpreter. `HALVETH_OLLAMA` akzeptiert ausschließlich einen lokalen IPv4-Loopback-Endpunkt.

`sat-vorschlag` verwendet nur den Entwicklungsfall in `development.json` unter `HALVETH_SAT_OUTPUT`. Die zulässigen Varianten sind `shortest_first` und `low_pivot`. Nach einem abgebrochenen Modellaufruf verhindert die vorhandene Anforderungsdatei einen unkontrollierten Neuaufruf. Vor einem weiteren Versuch sind der Serverzustand und das bisherige Protokoll zu prüfen. `sat-beleg` nimmt die zugehörige Auswertung aus `outcome.json` über den NOVA-Writer auf. Rohvorschlag und Ergebnis bleiben getrennte, über den Digest verbundene Versuchsbelege. Der Adapter trainiert keine Gewichte.

Im öffentlichen Workflow läuft die vorhandene Vertragsprüfung mit Original-SYNC und fünf ausdrücklich ausgewiesenen privaten Archivtests. Der lokale Volltest erfordert das gepinnte Q7-Archiv und alle 60 Tests. Die Messläufe gehören in die lokale Prüfung.

### V5 und 79er-Nachtrag über die bestehende Git-Bash-Funktion

Die lokale Funktion `halveth` übergibt den Unterbefehl `forschung` an `tools/halveth/forschung.sh`. Sie bindet den vorhandenen Installationsordner als `HALVETH_LOCAL_ROOT`, den Ausgabeordner mit dem privaten PowerShell-Einstieg als `HALVETH_OUTPUTS` und die Linux-Konsole als `HALVETH_GARDEN_WSL`. Diese drei Adressen gehören in die private Installation. Auf GitHub fehlen die lokalen ZIPs, Messungen, Kataloge und NOVA-Zugangspfade absichtlich.

| Ziel | Aufruf |
|---|---|
| Hilfe und tatsächliche Git-Stände | `halveth forschung hilfe` und `halveth forschung version` |
| Vorgeschriebene SAT-Reihe | `halveth forschung start`, `status --json`, `pause` oder `weiter` mit demselben Präfix |
| V5 | `halveth forschung v5 start`, `status --json`, `pause` oder `weiter` mit demselben Präfix |
| Eigene Messnummer | `halveth forschung v5 start --messung N` mit einer ganzen Zahl von 0 bis 1000000000 |
| Nachtrag | `halveth forschung 79 pruefen`, mit `--voll` beide festgelegten Reihenfolgen erneut auswerten |
| Mathematikraum | `halveth forschung pruefen`, mit `--voll` zusätzlich die historischen Prüfer einschließlich der Untergrenze |

Ein Start ohne Messnummer wählt V5-Messung 0. Für einen abgebrochenen Auftrag `weiter` verwenden. Der Versuch beginnt erneut, die alten Versuche bleiben erhalten. Nur vollständige, gültige Belege können wiederverwendet werden. Das Feld `verified_v5` bezeichnet den V5-Nachweis. `verified` zählt SAT-Belege. Der Jobname zeigt den um eins erhöhten Messindex.

SAT-Aufträge enthalten beide Git-Commits, Werkzeug- und Dateidigestwerte. Ihre gebundene Linux-Laufzeit bleibt am Messstand. Die aktuelle V5-Pflegequelle liegt im Mathematikraum und verwendet die zwei fest gebundenen Garden-Module. Bei neuen Revisionen die Belegkette erneut prüfen. Kein Umschreiben alter Auftragsschlüssel. Die gemeinsame Sperre `research.lock` gilt für Starts über die eingerichtete Funktion und ihren V5-Einstieg. Status und Pause bleiben benutzbar. Ein paralleler SAT-Start endet bei gesperrtem Controller mit Code 75.
