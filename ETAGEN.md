# Etagen · Wo wissen wir genug, um weiterzufragen?

[Interaktive Offline-Datei zum Herunterladen](docs/etagen.html) · [Eingabe](src/etagen-demo.json)

Lade die HTML-Datei über „Download raw file“ herunter und öffne sie lokal im
Browser. Die Datei enthält die Beispielspur und den Bearbeitungsmodus.

Ein Studio meldet einen fertigen Export. Kurz darauf sendet ein Dienst Daten.
Ging die Datei nach draußen? Springe in der Karte zu **02** und **03**. Die beiden
Quellen teilen eine Sekunde. Eine gemeinsame Auftragsnummer fehlt. Bei **05**
fehlt sogar ein Teil der Aufzeichnung. **07** zeigt, wie viel eines späteren
Rahmens sich aufteilen lässt. Bei **08** bleibt die Frage nach dem Inhalt offen.

Die Demo ist vollständig erfunden. Die Fahrbahnen stehen für Quellen und
die Schnittfläche für einen Zeitpunkt. Sie simulieren keinen Datenverkehr.
Ziehe zum Drehen, wechsle mit den Pfeiltasten den Wartepunkt oder stelle auf
„Frontal“. Schalte „Echte Zeitabstände“ ein, um kurze und lange Abstände zu
vergleichen. Bei eng benachbarten Punkten bleiben die Nummerntasten unter der
Karte einzeln anwählbar. Lesereihenfolge und Ereigniszeit sind getrennt.

## Pulsar · vor der Entscheidung

1. Wähle einen Punkt und öffne **Pulsar · Korrektur entwerfen**. Das Original bleibt links oder auf kleinen Bildschirmen oben stehen.
2. Korrigiere deine Lesart, die Grenze oder die Bedingung für die nächste Prüfung. Ergänze einen Änderungsgrund. Jedes Feld enthält eine Textzeile mit höchstens 320 Zeichen.
3. **Entwurf vormerken** fügt eine Fassung im aktuellen Tab hinzu. **Zur Prüfung markieren** erzeugt ebenfalls eine Fassung. Beide sind weiter bearbeitbar. Bei einer neuen Änderung zeigt das Fenster wieder „In Arbeit“.
4. **Datei speichern** lädt die Fassungen dieses Punkts als JSON herunter. Bearbeitest du mehrere Punkte, speichere jeden separat. Beim Neuladen oder Schließen des Tabs gehen ungesicherte Entwürfe verloren. Die Dateien enthalten Klartext.
5. In derselben Ausgangskarte kannst du über **Datei öffnen** fortsetzen. Wähle eine ältere Fassung, ändere sie und merke die neue am Ende vor. Bei konkurrierenden Verläufen öffne die Karte zum Vergleich in einem zweiten Tab.

Die Bearbeitungszeit kommt von der Geräteuhr. Sie bleibt getrennt von der
Ereigniszeit. Jede Fassung bindet den Eingabedigest, Punkt und Vorgänger.
Die Prüfsummen helfen, abweichende Stände zu erkennen. Wer alle Werte neu
berechnet, kann eine andere formal gültige Historie erzeugen. Verwahre
deshalb den letzten vertrauten Stand separat. Der Verlauf belegt weder
Urheberschaft noch fachliche Richtigkeit. „Prüfbereit“ erteilt keine
Freigabe. Die Karte hat keinen automatischen Übernahmepfad.

Pro Punkt gelten bis zu 48 Fassungen und 1 MiB pro Datei. Der Browser
erwartet das unveränderte kompakte Exportformat. Die CLI prüft die
eingelesenen Werte und gibt den Vorschlag neben dem Original aus.

```bash
bash garden etagen --pulsar "/privat/Pulsar-ende-v2.json" --json
```

Bei eigenen Notizen zusätzlich `--input` mit der ursprünglichen JSON-Datei angeben.

Der optionale Browsertest `node tests/etagen-browser.cjs` benötigt Playwright
und Chromium. Bei getrennten Installationen lassen sich die bestehenden
Variablen `HALVETH_PLAYWRIGHT` und `HALVETH_BROWSER` setzen. Der Test arbeitet
offline mit der öffentlichen Beispielspur.

## Wenn die Untersuchung stockt

Wähle die kleinste Frage, bei der zwei Erklärungen unterschiedliche Spuren
hinterlassen würden. Beginne auf der Etage, auf der ihr eine gemeinsame
Beobachtung belegen könnt. Bleibt die Zuordnung offen, legt dort einen
Wartepunkt an und arbeitet auf den anderen Etagen weiter.

| Etage | Was liegt tatsächlich vor? | Was würde die Zuordnung verbessern? |
| --- | --- | --- |
| Anzeige | Rückmeldung, Bildschirmzustand, Zeit des Eingangs | Separater Beleg für die tatsächliche Bedienung |
| Bericht | Zeile aus einem unterstützten Export | Eindeutige Auftrags-ID, Originalzeile und deren Zeitauflösung |
| Prozess | Start, Instanz und Ende | Protokoll des Auslösers mit passender Zielinstanz |
| Verbindung | Lokaler Dienst und Sitzung zur Messzeit | Zuordnung der Sitzung zum Auftrag |
| Paket | Erfasste Länge und Grenzen eines Rahmens | Passende Quelle für die Nachrichtenkennung |
| Inhalt | Belegter Anwendungsvorgang oder offene Frage | Passender Anwendungsdatensatz mit geprüfter Zuordnung |

Ein Wartepunkt kann auch **innerhalb** einer Etage liegen. Zwei Berichte
mit unterschiedlichen Dateiprüfsummen können dieselbe Meldung enthalten.
Vergleiche erst die Ereigniszeilen, dann die übrigen Zeilen. Zwei Leser
derselben Datei helfen beim Gegenprüfen der Auswertung. Ihre gemeinsame
Quelle bleibt dieselbe.

Die Methode passt auch zum Rendern. Ist ein Bild zu spät sichtbar, trenne
Auftragseingang, Renderbeginn, fertiges Bild und tatsächliche Ausgabe auf
dem Monitor. Ein gemeinsamer Frame-Index kann zwei Messungen verbinden.
Fehlt die Ausgabezeit, bleibt die Frage nach der sichtbaren Verzögerung offen.

## Lokale Arbeit mit GARDEN

Aus dem Repository mit Bash und Python ab 3.11 ausführbar. Keine Installation
von Python-Paketen nötig. Das Werkzeug liest eine von Hand vorbereitete
Spur. Es startet keine Messung und hat keinen Modell- oder Netzwerkzugriff.

```bash
bash garden etagen
bash garden etagen --punkt ende --json
bash garden etagen --vorlage
python -B tools/build_preview.py --check
python -B -m unittest discover -s tests -p test_etagen.py
```

Für eigene Notizen ein neues privates Verzeichnis außerhalb von Git wählen.
Die folgenden Befehle verwenden eine frische temporäre Ablage. Das Beispiel
ist für eine lokale Erprobung gedacht. Das HTML enthält sämtliche Eingabefelder.

```bash
ordner="$(mktemp -d)" || exit 1
bash garden etagen --vorlage > "$ordner/spur.json"
bash garden etagen --input "$ordner/spur.json" --html "$ordner/ansicht.html"
bash garden etagen --input "$ordner/spur.json" --punkt ende --json
```

Die Textausgabe enthält den SHA-256 der gesamten Eingabedatei. Für eine
Fortsetzung verwende dieselben Eingabedaten mit `--punkt ende --stand HASH`.
Eine geänderte Datei bekommt einen eigenen Stand. Eine neue HTML-Datei braucht
einen freien Namen. Eine Karte öffnet sich auch direkt am Punkt über
`etagen.html#paket`.

## Eingabevertrag

- `halveth.etagen.v1`, UTF-8 ohne BOM, höchstens 128 KiB, 1 bis 48 Punkte. JSON-Vorlage über `--vorlage`. Doppelte Schlüssel und zusätzliche Felder werden abgewiesen.
- `question` formuliert die gemeinsame Frage. `clock` benennt Tag, Zeitbasis und Grenzen. Eine Spur umfasst einen Kalendertag ohne Zeitumstellung in der gewählten Zeitbasis. Bei Bedarf UTC wählen und getrennte Tage separat ablegen.
- `id` ist der dauerhafte Anker, `layer` die Etage 0 bis 5 in Tabellenreihenfolge. `at` zählt ganze Millisekunden ab Mitternacht. Bei fehlender Zeit gilt `null`. Unterschiede der Auflösung in der Notiz benennen. Eine Lücke benötigt `end` größer als `at`.
- `state` ist die eingetragene Einstufung `OBSERVED`, `USER_REPORTED`, `OBSERVATION_GAP` oder `UNKNOWN`. `source` nennt den Beleg, `cluster` den gemeinsamen Ursprung. `title`, `fact`, `limit` und `trigger` halten Erkenntnis, Grenze und konkrete Bedingung für die Wiederaufnahme fest.
- Optionaler `frame` nur für die vereinfachte Paketansicht. Ein Ethernet-II-Rahmen ohne VLAN und FCS, IPv4 und TCP ohne Optionen, ein vollständiger geschützter TLS-Datensatz. Für diesen Sonderfall gilt `total = 14 + 20 + 20 + 5 + encrypted`. Keine allgemeine Paketregel. Diese Ansicht prüft die Längensumme, liest keine Paketdateien und ermittelt keine TLS-Version.
- Status, Quellen und Zuordnung stammen aus den Notizen. Der Digest bindet die Eingabebytes. Für eine belastbare Aussage prüfe die Originale, die Uhr und die Abdeckung getrennt. Das Programm führt keine Inhalte als Befehle aus.

## Technische Bezugspunkte

Das [Windows-Prozessereignis](https://learn.microsoft.com/en-us/windows/win32/etw/process-typegroup1)
beschreibt Felder wie Prozesskennung und Exitstatus. Die [ETW-Übersicht](https://learn.microsoft.com/en-us/windows/win32/etw/about-event-tracing)
ordnet Anbieter, Sitzungen und Auswertung ein. [RFC 8446 Abschnitt 5.2](https://www.rfc-editor.org/rfc/rfc8446#section-5.2)
unterscheidet bei TLS 1.3 äußere Felder und geschützten Inhalt. Diese Quellen
erläutern die Begriffe. Die Zahlen in der Demo sind gewählte Beispielwerte.
