# Console Only · Console Zero

**[Etagen · eine Spur durch sechs Ebenen](ETAGEN.md)**

Ging die Datei nach dem Export ins Netz? Drehe die Zeitkarte, vergleiche zwei
Protokolle derselben Sekunde und untersuche ein Beispielpaket. Mit
`bash garden etagen --punkt ende` kannst du eine offene Frage wieder aufnehmen.
Im [Pulsar-Entwurf](ETAGEN.md#pulsar--vor-der-entscheidung) bleiben Korrekturen bis zur Entscheidung bearbeitbar.
[Offline-Datei](docs/etagen.html) · [Anleitung und Grenzen](ETAGEN.md)

Console Zero speichert ausgewählte Quellen auf deinem Rechner. Garden zeichnet die Programmläufe auf, die du über `./garden run` startest. Mit KORRIDOT kannst du gespeicherte Ereignisse räumlich erkunden.

- **[KORRIDOT im Browser öffnen](https://juri-halveth.github.io/console-only/)**. Starte an der Flugschleuse zum Schwarzen Loch. Die [GG24-Zeitspur](https://juri-halveth.github.io/console-only/?spur=gg24) führt direkt zu öffentlichen Förderberichten und Transaktionsbelegen.
- **[Garden lokal ausprobieren](#in-drei-minuten-ausprobieren)**. Lege mit Bash und Python einen Knoten an, zeichne einen eigenen Programmlauf auf und öffne dessen Ergebnis mit `./garden live`.
- **[Materialmodell öffnen](https://juri-halveth.github.io/console-only/?modell=material)**. Beobachte die Bewegung von 960 Zellen und verändere ihre Kopplung in der Werkstatt. Das Modell rechnet mit dimensionslosen Größen.

## Gemeinsamer Entwicklungsstand · 10.12.2026

Dieser Quellstand verbindet die vorhandene GARDEN-Prozessverwaltung und den
Traceback-Observer, den lokalen Qwen/NOVA-Adapter, SYNC/Q7-Vertragsprüfungen,
KORRIDOT-Projektion und Linsenbildzweige sowie den sichtbaren Startschutz.
Der vorhandene lokale Flugtor-Server liefert ES-Module mit korrektem MIME-Typ:

```bash
bash garden flugtor --port 0
```

Die öffentliche Fassung enthält Programmcode, Testfixtures und öffentliche
Beispielszenen. Private Forschungsarchive, reale NOVA-Inhalte, lokale
Protokolle und persönliche Pfade bleiben außerhalb des Repositorys.
Kryptografische Quellbindungen und feste Referenzwerte der Tests verbleiben
im Adapter, damit der vollständige lokale Offline-Vertrag mit dem extern
aufbewahrten Originalarchiv weiterhin geprüft werden kann. Die öffentliche
CI weist die fünf archivabhängigen Auslassungen ausdrücklich aus.
Sie misst weder echte Modellantworten noch die Hardware eines Nutzers.
Für echte NOVA-Zugriffe ist `HALVETH_NOVA_CATALOG` ausdrücklich zu setzen.

### Sichtfix und Abnahme

Der normale Flug verwendet die vorhandene synthetische Winkelabbildung ohne
aufgemalte Horizontmaske oder orange Kontur. `?horizonMask=1` aktiviert nur
die nichtleuchtende Kugel-Gegenprobe; die Statuszeile bezeichnet sie als
Geometrietest. Die korrigierte Tiefenordnung und der sichtbare Startschutz
bleiben erhalten. Das Bild ist keine Vorhersage des Aussehens eines realen
Schwarzen Lochs. [Projektionsvertrag und Grenzen](specs/cosmos_field_v1.md).

Der lokal abgenommene Ausgangsbaum ist
`cdc02ca27cac4d0cc9e060da32afdfeea9c3e449`. Am 10.12.2026 bestanden darauf die
sechs Windows-Prüfstufen Preview, Flugtor, Python, Node, öffentlicher und
vollständiger lokaler Adaptervertrag. Der Nutzer bestätigte anschließend die
visuelle Abnahme. Diese Angaben stammen aus seinem Ausführungsprotokoll und
seiner Sichtprüfung. Sie ersetzen weder GitHub-CI auf dem veröffentlichten
Commit noch eine physikalische Validierung. Die folgende Dokumentationspflege
ändert die abgenommenen Renderdateien nicht.

Der [versionierte lokale Einstieg](tools/halveth/README.md) funktioniert aus
diesem Checkout. Das private Lieferpaket vom 9.12. ist nur für die dort
gekennzeichneten Forschungs- und historischen Integrationsschritte nötig.
Der [Qwen-Vertrag](tools/qwen/README.md) beschreibt öffentliche und vollständige
Offline-Prüfung sowie die ausdrücklich konfigurierte NOVA-Anbindung.
Die lokale [Review- und Mathematik-Gegenprüfung](tools/halveth/README.md#nova-review-und-matheurteil)
bindet freigegebene Lernbelege an Fragen und Vorschläge und vergleicht
strukturierte Modellurteile mit exakter Mathematik. Sie ist keine allgemeine
KI-Vertrauens- oder Beweisinstanz. Persönliche Lernbelege und Modellantworten
bleiben lokal.

## Materialintegration · 17.11.2026

Die [öffentliche Startseite](https://juri-halveth.github.io/console-only/) öffnet die Flugschleuse zum Schwarzen Loch.
Die [Materialansicht](https://juri-halveth.github.io/console-only/?modell=material) zeigt 960 bewegliche Materialzellen mit eigenen
Positionen, Geschwindigkeiten, Orientierungen und Winkelgeschwindigkeiten.
Nachbarkopplung erzeugt Kräfte und Drehmomente aus einem nematischen
Paarpotential. Die ursprünglichen expliziten Kern-/Medium- und Speicherregeln
bleiben erhalten. Die Kernmarkierungen sind zunächst ausgeschaltet.

Vier Hauptaktionen bleiben sichtbar: **Pause/Weiter, Neu starten, Aufnehmen,
Mehr**. Die Werkstatt enthält die alten Modelle, Feld-/Zell-/Orientierungs-
und Flugansicht, Blau/Gold oder drei RGB-Anzeigeklassen, Symbolgröße,
Kamerazoom, JSON-Wiederherstellung und 4K-PNG. Zoom, Farbe und Symbolgröße
verändern keine Masse oder Kräfte. Die RGB-Klassen bezeichnen keine realen
Protonen, Elektronen oder Neutronen. Das Modell ist dimensionslos; es ist
nicht auf atomare Abstände, Temperatur oder spontane Masseerzeugung kalibriert.

`src/material-engine.js`, `src/material-model.js` und `src/material-view.js`
werden bytegleich auch in der Forschungswebsite verwendet. JSON enthält
stabile Material-IDs, tatsächliche θ/ω-Werte, vollständigen Rechenzustand,
Eingaben, Zeitguthaben und Quellenbindungen. Die gespeicherten exakten
IEEE-754-Werte erhalten auch negatives Null. Ein Rechenfehler erhält den
letzten gültigen Zustand und löst keine automatische Wiederholung aus.

Die vorhandene Bedienung bleibt der Einstieg:

```bash
python -B tools/build_preview.py
./garden live
```

Die statische `docs/`-Fassung enthält synthetische Modell- und Beispielszenen
sowie die ausdrücklich ausgewählte GG24-Zeitspur mit öffentlichen
Förderberichten und Transaktionsbelegen. Die
[veröffentlichte Fassung](https://juri-halveth.github.io/console-only/) läuft auf
GitHub Pages. Die Pfadlizenz bleibt [MIT](LICENSE);
externe Projekte behalten ihre jeweiligen Rechte.

Reproduzierbare vorhandene Prüfungen:

```bash
node --experimental-vm-modules --test tests/*.test.mjs
node --test tests/material-kernel.test.cjs
python -B -m unittest discover -s tests -p 'test_*.py'
```

Die aktuelle begrenzte Abnahme steht in `docs/MATERIAL_ACCEPTANCE.json`.
Ergebnisse früherer Abschnitte sind historische Prüfstände.

## HALVETH / KORRIDOT 0.8 · begehbare Ereignisse

**[3D-Demo im Browser öffnen](https://juri-halveth.github.io/console-only/)** · [Programmcode](https://github.com/Juri-Halveth/console-only) · [Projektübersicht](https://juri-halveth.github.io/arbeiten/) · [Netz durchsuchen](https://juri-halveth.github.io/suche/)

Die gemeinsame öffentliche Netzwerksuche erfasst Projektmetadaten,
README-Kurzbeschreibungen und einzeln dokumentierte Einstiege. Sie greift nicht
auf lokale `.zero/`-Dateien zu; diese bleiben in der lokalen Quellensuche.

![KORRIDOT 0.8 Offline-Demo mit Sternenraum und Ereigniszeitspur](docs/og-korridot.png)

KORRIDOT macht **aufgezeichnete Software-Versuche räumlich erkundbar**. Ein 3D-Modellkorridor zeigt Ereignismarkierungen, Zeitpunkte und verknüpfte Belege. Die Standardszene verwendet synthetische Daten; die ausdrücklich gewählte GG24-Zeitspur bindet öffentliche Förderberichte und Transaktionsbelege. Die öffentliche Fassung liest keine lokalen Dateien und startet keine Programme.

**Fliegen:** Rechte Maustaste halten und lenken. Auf dem Touchscreen mit einem Finger wischen, um sich umzusehen. Zwei Finger auseinanderziehen, um vorwärtszufliegen, und zusammenziehen, um rückwärtszufliegen. `W` vorwärts, `S` zurück, `Shift+S` Turbo-Rückflug, `X` bremsen, `Home` zum Eingang; `Leertaste` schaltet den Autopiloten bewusst um. Ein Klick auf Ereignismarkierungen oder auf die Zeitspur zeigt die Details. Sterne sind modellierte 3D-Punkte, keine astronomischen Daten. Für deine eigenen lokalen Belege verwende `./garden live`.

**Architektur:** HALVETH = Projektfamilie; KORRIDOT = räumliche Bedienoberfläche; Console Only / Console Zero = lokaler Baukasten; Garden = ausdrücklich erfasste Knoten und Ausführungsbelege. Keine physikalische Zeitreise, kein autonomer Fremdprozess-Scan und keine Sandbox. Die `.zero/`- und `inbox/`-Daten bleiben lokal und sind von Git ausgeschlossen.

**Aktuelle Prüfung reproduzieren:** `python -B -m unittest discover -s tests -q`, `python -B tools/build_preview.py` und `node --check src/garden_live.js` (Node optional). Die weiter unten erwähnten 33 Tests sind ein **historisches Ergebnis vom 13.11.2026** und kein aktueller Teststand.

---

**Ein lokaler Baukasten, der mit einer Konsole anfängt.** Du setzt einen Keim,
verzweigst ihn mit Befehlen und siehst seine Ereignisse in einer navigierbaren
Zeitansicht. Quellen und Modellgespräche sind eigene, ausdrücklich gestartete
Wege. Das Projekt ist ein Prototyp, kein autonomes KI-System.

![Status: lokaler Prototyp](https://img.shields.io/badge/status-lokaler%20Prototyp-87d4a9)

**[Interaktive HTML-Vorschau öffnen](https://juri-halveth.github.io/console-only/)** ·
Beispieldaten ohne Server, Anmeldung oder lokale Dateien. Die echte Ansicht
deiner eigenen Belege startet mit `./garden live`. Die Vorschau wird aus
`src/garden_live.html` und `src/garden_live.js` mit
`python -B tools/build_preview.py` erzeugt.

## In drei Minuten ausprobieren

Voraussetzung: Python 3 mit `python` im Pfad und Bash (unter Windows z. B.
Git Bash). Es werden keine Pakete installiert. Klone das Repository in einen
neuen Ordner und führe dort aus:

```bash
./zero init
./garden init
./garden seed 'Konsole'
./garden branch 'Konsole' 'Welten'
./garden branch 'Konsole' 'Quellen'
./garden live
```

`./garden live` startet einen lesenden Server auf `127.0.0.1` und druckt
eine URL. Falls der Browser nicht automatisch öffnet, kopiere diese URL in
die Adresszeile. Lass das Terminal laufen. In einem zweiten Terminal:

```bash
cd /pfad/zu/console-only
./garden branch 'Welten' 'Erster Versuch'
./garden describe 'Welten' 'Ein eigener Raum entsteht.'
./garden run 'Welten' -- python -B -c 'print("Hallo aus einem echten Lauf")'
```

Der Browser liest alle zwei Sekunden den lokalen Beleg neu. Klicke auf
Knoten und Ereignispunkte, ziehe den Raum, zoome und bewege den Zeitregler.
`./garden live` endet mit Strg+C. `./garden verify` prüft die gespeicherten
Gartenereignisse; `./garden status` zeigt den Baum. Eine statische Ansicht
ohne laufenden Server gibt es mit `./garden open`.

## Was wirklich geschieht

| Einstieg | Gegenwärtige Wirkung |
| --- | --- |
| `./zero` | Speichert ausdrücklich hinzugefügte UTF-8-Dateien als lokale Quellen mit SHA-256-Belegen; `find` sucht darin. `ask` fragt optional ein schon installiertes Ollama-Modell. |
| `./live` | Lokale Textsitzung mit Ollama, ID, UTC-Zeit und gespeichertem Gespräch. Normale Sätze gehen an das Modell. Nur `! BEFEHL` startet ausdrücklich Bash mit Benutzerrechten. |
| `./garden` | Ein Keim, Äste, Beschreibungen und ein optionaler Link ins öffentliche HALVETH NETZ. `run` startet ein ausdrücklich benanntes Programm und hält Start, Ausgang, Exit-Code und begrenzte Ausgabe fest. |
| `./garden live` | Lokale Raum- und Zeitansicht der **aufgezeichneten** Gartenereignisse und `garden run`-Läufe. Ein Zeitregler spielt die gespeicherte Reihenfolge ab. |

Die Darstellung von Zweig, Tiefe und Zeit ist eine Bedienoberfläche, keine
physikalische 4D-Simulation. Nur Befehle, die durch Console Zero laufen,
erscheinen als solche in seinem Log. Andere Shells, fremde Prozesse, GitHub
und externe Websites werden nicht automatisch beobachtet. Das Portal zu
[HALVETH NETZ](https://juri-halveth.github.io/universum/) öffnet erst nach
einem ausdrücklichen Klick; es importiert dessen Code nicht.

`ask` und die Antworten in `./live` sind ungeprüfte Modellvorschläge.
Gespeicherte Quellen sind keine Garantie, dass eine Modellantwort richtig
ist. Weder `./zero` noch `./garden` laden Modelle selbst herunter.

## Lokale Daten und Grenzen

`.zero/` und `inbox/` bleiben außerhalb von Git. Dort liegen Quellen,
Sitzungstexte, Befehlsargumente und begrenzte Programmausgaben **im
Klartext**. Gib in `garden run` und `./live` keine Geheimnisse ein, die
im lokalen Beleg erscheinen sollen. `! BEFEHL` in `./live` ist keine
Sandbox. `garden run` verwendet keine implizite Shell, aber das von dir
gewählte Programm hat deine normalen Benutzerrechte. Der lokale
Browserdienst ist lesend und nur an Loopback gebunden. Eine Hash-Kette
erkennt gewöhnliche Beschädigungen; sie widersteht keinem Prozess mit
denselben Schreibrechten. Parallele Schreiber sind nicht unterstützt.

Der Garten umfasst höchstens 48 Knoten und 256 Ereignisse; der separate
Ausführungsbeleg höchstens 128 Start-/Ende-Ereignisse. Ein nach START
abgebrochener Prozess bleibt als offener Versuch sichtbar und wird nicht
automatisch wiederholt. Mehr Einzelheiten: [GARDEN.md](GARDEN.md).

## Prüfen

```bash
python -B -m unittest discover -s tests -v
node --check src/garden_live.js  # falls Node vorhanden ist
```

Am 13. November 2026 bestanden 33 lokale Python-Tests. Ein Konsolenlauf
und ein Browsermitschnitt auf Windows zeigten den neuen Ast und die
Laufpunkte. Das ist eine begrenzte Prototypabnahme, kein Produktionstest
und keine GitHub-CI-Aussage.

## Nächste Wachstumsstufen

1. Öffentliche Quellrevisionen **lesend und mit Commitbindung** als eigene
   Ereignisart erfassen. Modellzeit und Commitzeit bleiben getrennt.
2. Wiederholbare Aufträge aus mehreren lokalen Werkzeugen zusammenstellen;
   jeder Schritt hält Eingabe, Wirkung, Ergebnis und offene Fehler fest.
3. Visuelle Räume aus vorhandenen, lizenzgeprüften HALVETH-Bausteinen
   ausdrücklich übernehmen und ihre Herkunft pro Raum anzeigen.
4. Erst danach Beiträge anderer Personen als getrennte, nachvollziehbare
   Zweige mit klaren Zuständigkeiten ermöglichen.

Die Idee von „Beschwörung“ meint hier eine präzise, nachvollziehbare
Aufgabe an lokale Werkzeuge: **Wunsch → gewählter Befehl → beobachtete
Wirkung → Beleg → menschliche Prüfung**. Weniger Handarbeit ist das Ziel;
mehr Fähigkeiten werden erst behauptet, wenn sie tatsächlich angeschlossen
und geprüft sind.

## Lizenz

Der Code dieses Repositories steht unter [MIT](LICENSE). Externe Projekte,
auf die Dokumentation oder Portale verweisen, behalten ihre eigenen Rechte.

## Flugschleuse zum Schwarzen Loch

Mit `bash garden flugtor --pruefen` prüfst du den Arbeitsbaum, in dem du den Befehl ausführst. Er baut die Vorschau zum Vergleich in einem temporären Verzeichnis, prüft alle erzeugten Dateien byteweise und testet Optik, Startlogik und den tatsächlichen HTTP-Einstieg in Chromium. Für den Browserteil brauchst du Playwright mit Chromium. Optional verweist `HALVETH_PLAYWRIGHT` auf das installierte Node-Modul und `HALVETH_BROWSER` auf die Browserdatei. Ohne Browser ist nur der ausdrücklich begrenzte Teiltest `bash garden flugtor --pruefen-ohne-browser` möglich. Der globale Aufruf `halveth flugtor` verwendet die im lokalen Starter festgelegte Arbeitskopie. Vergleiche deren Revision vor der Übernahme mit dem geprüften Stand.

**Was ein bestandener Eingangstest bedeutet**

Beim früheren Kaltstart konnte der Raum schon vor dem Türskript sichtbar sein. Ein nach `opticsReady` gestarteter Test sah die Tür und übersprang genau diese Zeit. Außerdem können die Türflügel schon sichtbar sein, während der Dialog noch keine Eingaben annimmt. Die Messung in `tests/entry-browser.cjs` beginnt deshalb vor den Seitenskripten. Sie hält echte Ressourcen einzeln zurück, prüft Sichtbarkeit und Bedienbarkeit in jedem erfassten Animationszyklus und verlangt nach Freigabe einen sichtbaren Raum. Eine isolierte Gegenprobe macht den Inhalt genau einen Messzyklus sichtbar. Die Prüfung muss diesen Ausschlag erkennen.

Bei jeder neuen Route mit eigener Startbedingung ergänze einen Fall mit angehaltener Pflichtressource und einen erfolgreichen Abschluss. Prüfe bei einem Fehler die gesperrte Szene samt erreichbarem Wiederholungsweg. Lege für die Bedienung den tatsächlichen Zustand des Dialogs zugrunde. Änderungen an `src/` über `python -B tools/build_preview.py` in die Vorschau übernehmen und danach den vollständigen Bash-Test laufen lassen. Die zusätzlichen Interaktions- und Flugtests bleiben in der CI erhalten.

Die Schleuse zum Schwarzen Loch öffnest du in Bash mit `./garden flugtor`. Das startet die mitgelieferte Demo direkt vor dem roten Taster und öffnet sie im Browser. Nach der Warnung übernehmen W/S den Schub, A/D die seitliche Bewegung und die Pfeiltasten den Blick. Auf dem Touchscreen mit einem Finger wischen, um sich umzusehen. Zwei Finger auseinanderziehen, um vorwärtszufliegen, und zusammenziehen, um rückwärtszufliegen. Mit `Home` kommst du zum Eingang des Flugraums zurück. In der bestehenden Ansicht führt „Zum Schwarzen Loch“ zur selben Schleuse.

Im Anflug schweben zwei Sonnen, drei unterschiedliche Planeten, ein Burger und ein Astronaut. Die Modelle besitzen feste Identitäten und zeitabhängige Positionen relativ zum Horizont. Die Oberflächen sind prozedural gezeichnet. Der Flugraum projiziert sie mit derselben entfernungsabhängigen Linse wie die Sterne. Für die kleinen ausgedehnten Motive schätzt er Streckung und Spiegelung aus benachbarten Strahlen. Der sichtbare Radius ist gestalterisch auf sieben Prozent der kürzeren Bildkante begrenzt.

## Doppelacht im Flugraum

Die [veröffentlichte Doppelacht-Szene](https://juri-halveth.github.io/console-only/?modell=doppelacht) öffnet mit der Abfrage `?modell=doppelacht` direkt den 3D-Flugraum. Unter **Mehr** stehen vier Kameras, Zellverfolgung, Kopplung, JSON und 4K bereit. [Modell und Prüftoleranzen](DOPPELACHT.md).

[GG24-Förderberichte im Korridor](https://juri-halveth.github.io/console-only/?spur=gg24) öffnet zwei datierte Berichtsstände und eine anhand von zwei Logs geprüfte Übertragung von 2.000 DAI auf OP Mainnet. Für die jeweilige lokale Vorschau hängt man `?spur=gg24` an die Startadresse an. Die Zeitspur bindet die öffentlichen Quellen und zeigt ihre ausgewiesenen USD-Beträge. [Lichtpunkt und Kamerabedienung](DOPPELACHT.md#lichtpunkt-und-rundumblick).

[Förderberichte, Blöcke und IPFS-Titel selbst nachprüfen](tools/gg24/README.md).
