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

Der derzeitige Quellstand enthält 57 Tests. Im öffentlichen Lauf bestehen 52;
fünf benannte Prüfungen des privaten Q7-Archivs werden sichtbar ausgelassen.
Der Bericht trägt deshalb `complete:false`. Der Wächter akzeptiert keine
zusätzlichen oder unbenannten Auslassungen und keine ausgelassenen SYNC-Tests.
Die erwartete Gesamtzahl wird aus den Testklassen des gepinnten Skripts ermittelt.
Neue Testfälle benötigen keinen künstlich festgeschriebenen Zähler.

Der vollständige lokale Offline-Vertrag verwendet das vorhandene Originalarchiv:

```bash
python -B tools/qwen/check_contract.py --mode full --sync-core "$core" --q7-bundle "$archive" --bash "$native_bash"
```

Dieser Modus verlangt `--require-complete-tests`: keine ausgelassene Prüfung.
Der Volltest verlangt in dieser Fassung 57 bestandene Tests. Das Archiv bleibt
lokal; es wird weder automatisch kopiert noch hochgeladen. Die Variablen `core`
und `archive` bezeichnen vorhandene Dateien. Unter Windows ist `native_bash`
der mit `cygpath -am` ermittelte absolute Pfad der laufenden `bash.exe`.

`--output <neue-Datei.json>` erstellt zusätzlich einen strukturierten Beleg.
Eine bereits vorhandene Ergebnisdatei wird nicht überschrieben. Ohne diese
Option steht der Beleg als `CONTRACT_RESULT:` in der Konsolenausgabe. Originale
v1-Forschungsberichte und vorhandene NOVA-Karten werden durch Selbsttests nicht
verändert. Kein dieser Offline-Läufe misst neue Qwen-Antworten.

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

## Stand der Integration

Diese Dateien und die begleitenden Patches sind eine geprüfte Integrationsvorlage.
Die aktuelle private Windows-Arbeitskopie, deren Router, Modellmessungen und
NOVA-Speicher müssen lokal eingebunden werden. Automatisches Committen, Pushen,
Ändern von Branch-Regeln oder Veröffentlichen privater Belege ist nicht Teil
dieser Prüfung. Erforderliche GitHub-Checks sollten nach dem tatsächlichen
erfolgreichen PR-Lauf anhand ihrer angezeigten Namen eingerichtet werden.
