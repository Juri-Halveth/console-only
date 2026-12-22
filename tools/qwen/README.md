# Vorhandener HALVETH-Qwen/NOVA-Adapter

Diese Fassung führt die vorhandenen Q7-, SYNC-, Äquivalenz- und Regelprüfungen
in derselben Shell-Datei zusammen. Für echte NOVA-Zugriffe muss
`HALVETH_NOVA_CATALOG` ausdrücklich auf den vorhandenen lokalen Katalog zeigen.
Es gibt keinen persönlichen Standardpfad. Offline-Selbsttests brauchen keinen
Katalog; es wird kein leerer Ersatzspeicher erzeugt. Die Konfiguration gehört nicht in
öffentliche Belege oder eine neue Datenbank.

Der bisherige globale `halveth`-Router ist in diesem Repository nicht enthalten.
Seine tatsächliche lokale Definition muss vor einer Umstellung gelesen werden.
Die versionierte Datei kann bereits ausdrücklich über den vorhandenen Garden-
Prozessweg aufgerufen werden. Modellantworten erhalten dadurch keine Befugnis,
Bash-Befehle auszuführen.

## Forschungsfragen im Terminal

In einer konfigurierten Git Bash kannst du eine Frage stellen und die
Rückfrage im selben Aufruf beantworten.

```bash
halveth ai qwen abruf "Was bringt es mathematisch, wenn ich meinen Standort zweimal kontrolliert verändere?"
halveth ai qwen frage "Wie helfen drei Echoaufnahmen an verschiedenen Positionen bei der Raumrekonstruktion?"
```

`abruf` zeigt die Fundstelle. `frage` verwendet die geprüfte Karte für eine
lokale Modellantwort. Deren Inhalt bleibt ungeprüft. Eindeutige statische
Treffer haben Vorrang. Bei freien Fragen kann das lokal gebundene Qwen
ein Thema vorschlagen. Der Adapter selbst prüft den Katalog und die
festgelegte Revision, Datei, Git-Objektkennung, Funktion und Zeile.
Fünf Forschungsfunktionen sind hinterlegt. Das ist keine allgemeine Suche
über beliebige Repositories.

Bei einer konkreten Rückfrage zu Raumgeometrie oder JSON erscheint
`[Ja/Nein]`. Ein Ja übernimmt die unveränderte Karte. Ein Nein verwirft
den Vorschlag. Die Eingabetaste allein, das Ende der Eingabe oder ein
Zusatz wie „Ja, aber nein“ lassen die Quelle offen. Stelle danach die
präzisierte Frage neu. Es gibt keinen gespeicherten Gesprächsverlauf zwischen
zwei Befehlen. Kopierte Blöcke mit Zeilen wie `Rückfrage:` oder `Antwort:`
führen zur Klärung. Ein Suchtreffer gilt nie als Bestätigung des Vorschlags.

Der Adapter vergleicht den Vorschlag vor der Anzeige und nach der Antwort.
Eine Abweichung liefert `UNBOUND`. Änderungen zwischen den beiden Prüfungen,
die vor der zweiten Prüfung zurückgenommen wurden, sind so nicht erkennbar.
Bei einer offenen Auswahl ist der Exitcode 1, bei einer erfolgreichen
Auswahl 0. Konfigurations- und Ausführungsfehler können Exitcode 2 liefern.

### Betrieb ohne globalen Router

Der lokale Betreiber setzt zusätzlich zu den bisherigen NOVA-Pfaden
`HALVETH_RESEARCH_CATALOG_SHA256` auf den **vorher geprüften** SHA-256
von `komponenten/catalog.json` im eingesetzten Katalog. Diesen Wert getrennt
von der Nutzereingabe festlegen und bei einer Abweichung den Katalog prüfen.
Ohne diese Einstellung bleibt der ursprüngliche NOVA-Abruf aktiv. Ein
gesetzter Review-Kontext nutzt weiterhin den eigenständigen Reviewweg.
Die Modellauswahl ist auf den vorhandenen Loopback-Dienst und das gebundene
lokale Modell beschränkt.

```bash
bash tools/qwen/HALVETH-Qwen-NOVA-v3.sh abruf "observe"
```

Im Terminal fragt der Adapter bei einem konkreten Vorschlag einmal nach.
Ohne Terminal gibt er standardmäßig nur das Ergebnis aus. Für eine
ausdrücklich gewünschte Antwort über die Standardeingabe unterstützt er
`abruf "..." --dialog` und `frage "..." --dialog`. Eine generelle Mehrdeutigkeit
ohne konkrete Quelle erfordert immer eine neue Frage.

## Quellenbindung

`sources.lock.json` bindet die Skriptbytes, den Original-SYNC-Kern und das private
Q7-Archiv. Änderungen am Adapter brauchen eine entsprechend geprüfte Änderung
seines Pins. Der SYNC-Kern bleibt in seinem ursprünglichen Repository gepflegt;
CI liest seine exakten Git-Objektbytes am festgelegten Commit. Ein Checkout mit
anderen Zeilenenden darf nicht unbemerkt als bytegleiche Originalquelle gelten.

## Zwei ausdrücklich verschiedene Prüfungen

Die öffentliche CI benötigt keine GPU, keinen Ollama-Dienst, keine Modellgewichte
und keinen echten NOVA-Speicher. Sie prüft den Original-SYNC-Kern sowie die
vorhandenen Offline-Verträge mit simulierten Modell- und Speicherantworten.

```bash
python -B tools/qwen/check_contract.py --mode public --sync-core "$core" --bash "$native_bash"
```

Der derzeitige Quellstand enthält 67 Tests. Der öffentliche Lauf prüft 62 davon.
Fünf benannte Prüfungen benötigen das private Q7-Archiv und werden dort ausgelassen.
Der Bericht trägt deshalb `complete:false`. Der Wächter akzeptiert keine
zusätzlichen oder unbenannten Auslassungen und keine ausgelassenen SYNC-Tests.
Die erwartete Gesamtzahl wird aus den Testklassen des gepinnten Skripts ermittelt.
Neue Testfälle benötigen keinen künstlich festgeschriebenen Zähler.

Der vollständige lokale Offline-Vertrag verwendet das vorhandene Originalarchiv:

```bash
python -B tools/qwen/check_contract.py --mode full --sync-core "$core" --q7-bundle "$archive" --bash "$native_bash"
```

Dieser Modus verlangt `--require-complete-tests`: keine ausgelassene Prüfung.
Der Volltest verlangt in dieser Fassung 67 bestandene Tests. Das Archiv bleibt
lokal; es wird weder automatisch kopiert noch hochgeladen. Die Variablen `core`
und `archive` bezeichnen vorhandene Dateien. Unter Windows ist `native_bash`
der mit `cygpath -am` ermittelte absolute Pfad der laufenden `bash.exe`.

`--output <neue-Datei.json>` erstellt zusätzlich einen strukturierten Beleg.
Eine bereits vorhandene Ergebnisdatei wird nicht überschrieben. Ohne diese
Option steht der Beleg als `CONTRACT_RESULT:` in der Konsolenausgabe. Originale
v1-Forschungsberichte und vorhandene NOVA-Karten werden durch Selbsttests nicht
verändert. Keiner dieser Offline-Läufe misst neue Qwen-Antworten.

## Freigegebene NOVA-Lernbelege als Kontext

Die bisherige Fragefunktion kann zusätzlich einen vom Betreiber explizit
freigegebenen lokalen Lernbeleg lesen. Dafür sind `HALVETH_NOVA_CATALOG`,
`HALVETH_NOVA_SOURCE` (der Ordner `nova` des exakten NOVA-Commits
`64f26c10343f0a92405760abbbff2ded37c499c5`), `HALVETH_REVIEW_SHA256` und für
Fragen `HALVETH_REVIEW_LOG_DIR` (vorhandener lokaler Ordner) erforderlich.
Alle 50 gebundenen NOVA-Quelldateien werden als Git-Blobbytes geprüft. Die
öffentliche Fassung enthält weder eine konkrete persönliche Lernbeleg-ID
noch den Inhalt oder den Digest einer privaten Lernregel. Keine automatische
Initialisierung, Migration oder Auswahl eines fremden Katalogs.

Die vorhandene NOVA-Quelle muss aktiv sein, das Tag
`halveth-operator-accepted-review-v1`, den Locator
`halveth/review/accepted/<sha256>.json` und das Schema
`halveth.review.accepted-evidence.v1` haben. Die SHA-256-Bindung und der
Rücklesecheck prüfen Inhalt und Herkunft innerhalb dieses lokalen Vertrags;
sie beweisen nicht die Wahrheit beliebiger Aussagen. Nur der Betreiber
entscheidet, welcher Beleg freigegeben wird. Rohantworten werden nicht als
Lernregeln importiert. Die normalen Befehle ohne Review-Konfiguration bleiben
erhalten. Weitere Bedienung: [lokaler Einstieg](../halveth/README.md#nova-review-und-matheurteil).

## Fachliche Ergebnisse getrennt lesen

Ein erfolgreicher Prozess ist zunächst ein vollständig aufgezeichneter Prozess.
Strikter Antwortvergleich, mathematische Äquivalenz, gültiges Schema und gültige
Werkzeugargumente bleiben getrennte Aussagen. Insbesondere macht eine erlaubte
Permutation innerhalb einer Menge keine doppelten Zustände, vertauschten
Zeitschritte oder ungültigen Argumente zulässig.

Neue Modellmessungen verwenden weiter die bestehenden Befehle des Adapters und
den bestehenden Garden-Job. Historische private Messungen bleiben im lokalen Forschungsarchiv.
Die öffentlichen Beispiele und Tests sind kein allgemeiner Nachweis von Lernen
oder einer bestimmten Beschleunigung.

## Stand der Integration · 22.12.2026

Der Adapter, der Vertragswächter und die Beispiele sind versionierter
Bestand dieses Repositorys. Der lokale Einstieg liegt unter
[`tools/halveth/HALVETH-LOKAL.sh`](../halveth/HALVETH-LOKAL.sh);
[Bedienung aus dem öffentlichen Checkout](../halveth/README.md#öffentlicher-checkout).
Er wählt diesen Adapter bevorzugt vor älteren Dateien in Downloads.
`sources.lock.json` bindet die Fassung
`2026-12-22.bound-dialog.1` an ihre exakten Bytes.

Die bestehende private Windows-Arbeitskopie, der globale Router und echte
Modellmessungen werden dadurch nicht automatisch migriert. NOVA wird über
`HALVETH_NOVA_CATALOG` mit dem bereits vorhandenen lokalen Katalog verbunden.
Die Offline-Vertragsprüfungen verändern diese Konfiguration nicht und lösen
weder Commit, Push noch eine Veröffentlichung privater Belege aus.

Die [lokale Sichtfix-Abnahme](../../README.md#sichtfix-und-abnahme) gehört zum
angegebenen Ausgangsbaum. Der tatsächliche Veröffentlichungscommit, seine
GitHub-Prüfungen und die Pages-Auslieferung sind davon getrennt nachzuweisen.
