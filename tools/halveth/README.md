# HALVETH lokal: Schritt für Schritt ohne ChatGPT im laufenden Betrieb

**Betriebsprüfung der vorhandenen Bash-Funktion** · [Bindungen, Station, Sicherung und Rückweg](BETRIEB.md)

**Stand: 10. Dezember 2026.** Dieser Ablauf benutzt deine vorhandene Bash,
Python, Git, Garden, Ollama/Qwen und NOVA. ChatGPT und eine Cloud-LLM-API sind
keine Laufzeitabhängigkeiten. GitHub wird für ausdrücklich aufgerufene
Remote-Abfragen, Pushes und Pull Requests benötigt. Lokales Git, die
mathematischen Prüfungen und das bereits installierte Qwen können ohne
GitHub-Verbindung arbeiten.

Der Einstieg ist `HALVETH-LOKAL.sh`. Der Python-Teil erledigt die vorhandenen
Datei-, JSON-, Hash- und Prozessaufgaben. Bash bleibt die Bedienoberfläche;
der mathematische Rechenkern wird dadurch nicht in fehleranfällige Shell-
Arithmetik umgeschrieben.

## Öffentlicher Checkout

Aus dem Wurzelverzeichnis dieses bereits geklonten Repositorys:

```bash
bash tools/halveth/HALVETH-LOKAL.sh --repo "$PWD" status
```

Dieser vorhandene Einstieg erkennt den Modus `VERSIONED_ENTRY` und benutzt
den Adapter unter `tools/qwen/`. `status` meldet vorhandene und fehlende
Originale und Modellkonfiguration; es startet keinen Modelllauf.
Ein fehlendes privates Q7-Archiv ist bei einem öffentlichen Clone erwartbar.
Der globale `halveth`-Router wird nicht umgestellt.

Der Eingangstest benötigt Node, Python, Bash und Playwright mit Chromium.
`HALVETH_PLAYWRIGHT` und `HALVETH_BROWSER` erlauben getrennte Installationen.
Der Aufruf prüft die Vorschau ohne sie zu überschreiben.

```bash
bash garden flugtor --pruefen
```

Die lokalen Browseransichten starten weiterhin mit `bash garden flugtor --port 0`
oder `bash garden live`. Der Server läuft im Terminal, bis du ihn mit Strg+C
beendest. Für die öffentlichen Adaptertests und den vollständigen lokalen Test
mit externem Originalarchiv gelten die Befehle in
[Qwen/NOVA-Adapter](../qwen/README.md). Der Volltest benötigt die expliziten
Optionen `--sync-core` und `--q7-bundle`, wenn die Originale außerhalb der
voreingestellten Paketpfade liegen.

## NOVA-Review und Matheurteil

Dieser Quellstand bindet die vorhandenen Qwen-Fragen und Codevorschläge
optional an einen explizit freigegebenen Lernbeleg. Kein privater Standardpfad,
keine fest eingetragene persönliche Quellen-ID. Setze die folgenden Variablen
nur in deiner lokalen Shell; die Beispielwerte sind Platzhalter und müssen
auf vorhandene, von dir geprüfte Quellen zeigen. Unter Windows absolute
native Pfade (z.B. `cygpath -am`) verwenden.

```bash
export HALVETH_NOVA_CATALOG='/lokal/vorhandener/source_catalog'
export HALVETH_NOVA_SOURCE='/lokal/gepruefte/nova'
export HALVETH_REVIEW_SHA256='<sha256-des-freigegebenen-lokalen-belegs>'
export HALVETH_REVIEW_LOG_DIR='/lokal/vorhandene-private-belege'
```

Quelle, Tag, Schema und Bedingungen: [Qwen/NOVA-Adapter](../qwen/README.md#freigegebene-nova-lernbelege-als-kontext).
Mit gesetztem Review-Digest verwendet `frage` den direkt gebundenen Adapter,
ohne einen neuen Garden-Knoten zu erzeugen. Ohne Review-Digest bleibt der
bisherige Garden-Pfad unverändert.

```bash
bash tools/halveth/HALVETH-LOKAL.sh --repo "$PWD" frage 'Welche Annahmen fehlen?'
bash tools/halveth/HALVETH-LOKAL.sh --repo "$PWD" vorschlag --nova-review \
  --auftrag 'Nur einen Kommentar zum bestehenden Test ergänzen.' \
  --datei tests/test_qwen_contract_gate.py
```

Der Vorschlagsweg prüft den NOVA-Kontext erneut nach der Modellantwort,
bindet Anfrage, Modellantwort und Vorschlagsbeleg per Hash und verwendet
weiter den bisherigen Patchvertrag. `PATCH_APPLIES_NOT_TESTED` ist keine
fachliche Freigabe und führt zu keiner automatischen Codeübernahme. Der
globale lokale Router wird nicht durch den öffentlichen Checkout verändert.
Belege und tatsächliche Fragen bleiben außerhalb der Veröffentlichung.

Die deterministische Mathematikprüfung braucht für `--demo`, `--input`
und eine bereits vorliegende `--antwort` weder NOVA noch Ollama. Sie benutzt
die vorhandenen exakten Rechenfunktionen des gebundenen Adapters. Nur
`--qwen` benötigt die explizite NOVA-Konfiguration und den vorhandenen
lokalen gepinnten Modellstand. Der Prüfer unterstützt rationale Polynomwerte
an einem Punkt, begrenzte ganzzahlige Kongruenzen und rationale lineare
Funktionale. Er akzeptiert ausschließlich die strukturierte Eingabe
`halveth.math.judgment.v1`, keine beliebigen Freitextbeweise.

```bash
bash tools/halveth/HALVETH-LOKAL.sh --repo "$PWD" matheurteil --demo
bash tools/halveth/HALVETH-LOKAL.sh --repo "$PWD" matheurteil --demo --qwen
```

Der Prüfer unterscheidet Urteil und strukturierte Belege. Ein Exitcode 1
kann einen korrekt erkannten Modellwiderspruch bezeichnen; der JSON-Beleg
nennt den jeweiligen Status. `AGREES_WITH_REFERENCE` bestätigt nur die
konkreten Angaben im Vertrag. Die Beispieldemo ist kein allgemeiner
Blindtest und kein Nachweis verbesserten Modelllernens. Bei reiner
Berechnung wird NOVA nicht gelesen und sein Zustand nicht bewertet.

## Historischer Lieferpaket-Ablauf vom 9.12.2026

Die folgenden nummerierten Abschnitte bewahren den damaligen lokalen Ablauf.
`forschung-pruefen`, `forschung-tests`, `vorbereiten` und
`integration-fortsetzen` benötigen dessen externe Paketdateien und gebundene
Basis. Sie sind keine Installation oder Aktualisierung eines bereits
veröffentlichten GitHub-Checkouts. Auch der ältere Statushinweis
„pruefen; danach vorbereiten“ bezieht sich auf diesen Lieferpaket-Ablauf.
Die Versions- und Sichtfix-Abnahme dieses Quellstands steht in der
[Haupt-README](../../README.md#sichtfix-und-abnahme).

## 1. Was du für welchen Schritt brauchst

| Schritt | Benötigt |
| --- | --- |
| Paket, Quellinventar, Adaptervertrag | Git Bash, Git, Python ab 3.10; Originale liegen im Paket |
| Mathematische Nachprüfung | Python; keine GPU und kein Modell |
| Originale Forschungstests | Zusätzlich Node und `g++` für die benannten Originalprogramme |
| Gesamte Console-Integration testen | Node zusätzlich zu Python/Git/Bash |
| Qwen fragen oder Codevorschläge | Dein laufender lokaler Ollama-Dienst mit dem bereits vorhandenen, gebundenen `qwen2.5:14b` |
| NOVA-Regeln und historische Berichte lesen | Deine bestehende NOVA-Datenbasis am konfigurierten Pfad |
| GitHub-Status und PR | GitHub CLI `gh`, bestehende Anmeldung und Internetzugang |

Kein Befehl lädt automatisch Modelle oder installiert Abhängigkeiten. Ein
fehlendes Programm wird als fehlend gemeldet. Die frühere Verbindung der
ChatGPT-App mit GitHub ersetzt keine lokale `gh`-Anmeldung.

## 2. Paket in Downloads entpacken

Lade `HALVETH-LOKAL-20261209.zip` nach Downloads. Der folgende Block ist für
das erstmalige Entpacken gedacht. Ein vorhandener gleichnamiger Ordner wird
nicht überschrieben.

```bash
(
  set -euo pipefail
  cd "$HOME/Downloads"
  if [[ -e HALVETH-LOKAL-20261209 ]]; then
    echo 'STOP: Zielordner existiert bereits; vorhandene Fassung zuerst prüfen.'
    exit 1
  fi
  python -B -m zipfile -e HALVETH-LOKAL-20261209.zip .
  bash HALVETH-LOKAL-20261209/HALVETH-LOKAL.sh paket-pruefen
)
```

Das Paket enthält auch private Forschungsquellen und das private Q7-Archiv.
Der vollständige Lieferordner gehört deshalb **nicht** in den öffentlichen
Console-Commit. Die spätere Vorbereitung übernimmt eine ausdrückliche Liste
öffentlicher Quelldateien.

Für die folgenden Befehle im selben Bash-Fenster einmal festlegen:

```bash
halveth_paket="$HOME/Downloads/HALVETH-LOKAL-20261209"
halveth_start="$halveth_paket/HALVETH-LOKAL.sh"
halveth_repo="$HOME/console-only"
```

**Globale Optionen stehen vor dem Unterbefehl.** Beispielsweise:

```bash
bash "$halveth_start" --repo "$halveth_repo" status
```

Dasselbe gilt für `--state`, `--adapter`, `--sync-core` und `--q7-bundle`.
Wenn du einen eigenen Belegordner mit `--state` wählst, verwende ihn bei
allen zusammengehörigen Aufrufen. Die Beispiele benutzen den Standard.

## 3. Tatsächlichen lokalen Zustand lesen

```bash
bash "$halveth_start" --repo "$halveth_repo" status
bash "$halveth_start" --repo "$halveth_repo" scan
```

`status` zeigt den lokalen HEAD und Branch, den gewählten Adapter samt Hash,
die gebundenen Originale, die tatsächliche Bash und den erreichbaren lokalen
Ollama-Dienst. Ein Eintrag `available:false` ist eine konkrete fehlende
Voraussetzung. Der Statusbefehl kann trotzdem erfolgreich enden, weil er
diesen Zustand vollständig beschrieben hat.

`scan` liest alle von Git verfolgten Dateien des ausgewählten Repositorys
und erstellt ein Byteinventar. Es kopiert keine unversionierten privaten
Dateien und fragt kein Modell. Das Inventar ist keine Behauptung, sämtliche
Programme oder alle denkbaren Relationen seien mathematisch bewiesen.

Der globale `halveth`-Router bleibt erhalten. Seine Shell-Aliase oder
Funktionen sind aus diesem Python-Prozess nicht vollständig sichtbar. Der
neue Einstieg erfindet daher keine automatische Routermigration.

## 4. Vollständigen vorhandenen Adaptervertrag ausführen

```bash
bash "$halveth_start" --repo "$halveth_repo" pruefen
```

Die öffentliche Fassung mit expliziter Katalogkonfiguration enthält **67 Tests**.
Erwartet wird `VOLLSTAENDIGER VERTRAG: PASS`, ohne ausgelassene Prüfungen.
Der Original-SYNC-Kern und das Original-Q7-Archiv werden per Hash gebunden.
Der Lauf verwendet simulierte Modell-/NOVA-Antworten; er braucht keine GPU
und ist keine neue Qwen-Leistungsmessung.

Der Einstieg bevorzugt einen bereits versionierten Adapter im ausgewählten
Repository vor der Paketfassung. `status` zeigt die tatsächliche Auswahl.
Um die gelieferte Fassung ausdrücklich zu prüfen:

```bash
bash "$halveth_start" \
  --repo "$halveth_repo" \
  --adapter "$halveth_paket/adapter/HALVETH-Qwen-NOVA-v3.sh" \
  pruefen
```

Die vollständigen Logs und der strukturierte Beleg werden unter dem
ausgegebenen Pfad gespeichert. Ein Exitcode allein ersetzt diese Auswertung
nicht. Bei einem Fehler bleiben die übrigen Originaldateien erhalten.

## 5. Mathematische Aussagen und gebundene Quellen nachrechnen

```bash
bash "$halveth_start" forschung-pruefen
```

Dieser Schritt prüft das Belegpaket und die 271 ausgewählten, mitgelieferten
Originalquellen. Er rechnet die benannten endlichen Modelle einschließlich
des SYNC-Zensus nach. Dazu wird kein Modell befragt. Ergebnisse gelten für
die im Bericht angegebenen Zustandsräume, Randbedingungen und Beobachtungen.

Die ausgewählten Original-Testprogramme lassen sich separat wiederholen:

```bash
node --version
g++ --version
bash "$halveth_start" forschung-tests
```

Die ursprüngliche Sammlung umfasst 217 berichtete Tests sowie ausdrücklich
separate Zusatzrechnungen. Maßgeblich ist der neue Laufbericht: Welche
Programme wurden tatsächlich ausgeführt, was bestand und was blieb wegen
einer fehlenden Laufzeit ungetestet? Eine historische Zahl wird nicht als
frische Prüfung ausgegeben. Ein fehlender Compiler wird nicht durch Qwens
Einschätzung ersetzt.

Diese Befehle benötigen das vollständige Lieferpaket. Ein späterer
öffentlicher Console-Checkout enthält die privaten Forschungsquellen
absichtlich nicht. Bewahre das Paket deshalb zusammen mit deinen privaten
Belegen auf.

## 6. Die Integration in einer getrennten Arbeitskopie vorbereiten

```bash
bash "$halveth_start" --repo "$halveth_repo" vorbereiten
bash "$halveth_start" integration-diff
```

Die Vorbereitung hat eine genaue Basis:

```text
5e1a7e6d39f2666bcf032ee1ece0c69730015ca8
```

Ist dein lokaler HEAD inzwischen ein anderer, stoppt der vorbereitete Plan.
Dann muss der Plan gegen den neueren Quellstand abgeglichen werden. Ein
`reset --hard` auf den alten Stand ist keine vorgesehene Abkürzung.

Bei passender Basis legt der Befehl einen Branch `halveth/local-…` und einen
getrennten Git-Worktree an. Er erhält die Änderungen bereits verfolgter
Dateien als binären Patch und in einem separaten Index. Unversionierte
Dateien des ursprünglichen Arbeitsordners werden nicht pauschal kopiert.
Die öffentlichen Integrationspatches werden geprüft; bekannte identische
Dateien werden akzeptiert. Auf drei funktionale Patches folgt ein vierter,
kleiner Patch für feste LF-Zeilenenden des lokalen Bash-Einstiegs, seiner
Begleitdateien, des Einstiegstests und der Qwen-JSON-Dateien. Damit bleiben
diese Dateien auch bei einem Git-Checkout mit `core.autocrlf=true` lesbar. Bei abweichenden Quellen erfolgt ein
Git-Dreiwege-Abgleich. Ein ungelöster Konflikt bleibt im getrennten
Arbeitsbaum sichtbar und stoppt die automatische Fortsetzung.

Erfolgreich vorbereitet bedeutet:

```text
PREPARED_REQUIRES_TESTS
```

Das bedeutet noch keinen Commit, keinen Push und keine erfolgreiche
fachliche Prüfung. `BLOCKED_PRESERVED` bezeichnet einen erhaltenen,
unvollständigen Integrationsversuch. Belege dürfen nicht durch manuelles
Umbenennen dieses Status in einen Erfolg umgewandelt werden.

### Einen erhaltenen Konflikt nachvollziehbar fortsetzen

Lies den ausgegebenen Integrationsbeleg und den konkreten Patchnamen. Im
angezeigten getrennten Worktree zeigt dieser Befehl die ungelösten Pfade:

```bash
git -C '/ausgegebener/getrennter/worktree' diff --name-only --diff-filter=U
```

Löse die betroffenen Dateien anhand beider ursprünglichen Fassungen und
des beabsichtigten Diffs. Erhalte dabei insbesondere vorhandene lokale
Traceback-Funktionen und die aktuelle Prozessgruppenverwaltung. Markiere
anschließend nur die tatsächlich aufgelösten Dateien mit `git add -- PFAD`
in diesem getrennten Worktree.

Ein erneuter Versuch mit unverändertem Plan ist möglich:

```bash
bash "$halveth_start" integration-fortsetzen
```

Wenn du den ausdrücklich benannten blockierten Patch selbst zusammengeführt
hast, bezeichne genau diesen Patch aus dem Integrationsbeleg:

```bash
bash "$halveth_start" integration-fortsetzen \
  --aufgeloester-patch HALVETH_Garden_Prozessbindung_20261209.patch
```

Der Patchname im Beispiel gilt nur, wenn genau dieser Patch blockiert war.
Der Befehl verlangt den unveränderten Integrationsplan, keine ungelösten
Git-Konflikte und einen weiterhin unveränderten ursprünglichen Arbeitsbaum.
Die manuelle Lösung wird mit ihrem Hash als noch zu prüfende Änderung
festgehalten. Danach folgen die restlichen Patches und gebundenen Kopien.
Eine Fortsetzung ist kein automatisches `PASS`: Anschließend erneut
`integration-diff` und `integration-pruefen` ausführen.

## 7. Die vorbereitete Integration vollständig prüfen

```bash
bash "$halveth_start" integration-pruefen
bash "$halveth_start" integration-diff
```

`integration-pruefen` nimmt automatisch den zuletzt vorbereiteten Worktree
aus dem verwendeten Belegordner. Der angezeigte Arbeitsbaumpfad muss zu
deinem aktuellen Auftrag gehören. Der Aufruf prüft Vorschau, erzeugte
Dateien, Python-Suite, Node-Suite, Browserstart und den vollständigen Adaptervertrag mit
Originalarchiv. Er fragt kein Modell und übernimmt keine Modellbehauptung
als Testergebnis.

Erwartet wird am Ende `ERGEBNIS: PASS` beziehungsweise der Integrationsstatus
`LOCAL_TESTS_PASSED`. Die tatsächlich entdeckten Testzahlen stehen in den
neuen Logs. Die vollständige native Windows-Ausführung dieses gesamten
Lieferpakets wurde hier noch nicht gemessen: Dein Lauf ist diese notwendige
Plattformprüfung.

Ein erfolgreicher Integrationslauf benötigt `FLIGHT_ENTRY_PASSED` mit
Messwerten für alle vereinbarten Einstiege und Fehlerfälle. Ein leerer
Browserbericht, eine fehlende Gegenprobe oder ein einziger vorzeitiger
Messpunkt stoppt die Integration. Bei einem früheren Abbruch steht im
Ergebnis `NOT_RUN`. Der Teiltest `bash garden flugtor --pruefen-ohne-browser`
reicht für die Integration nicht aus. Die GitHub-CI prüft zusätzlich
Animation, Ton, Steuerung und Flugobjekte.

Die getrennte Arbeitskopie kann für die folgenden Befehle automatisch
aus ihrem Beleg gelesen werden:

```bash
halveth_worktree=$(python -B -X utf8 - <<'PY'
import json, os
from pathlib import Path
root = Path(os.environ.get('HALVETH_LOCAL_STATE', str(Path.home()/'.halveth-local-runs')))
items = sorted(root.glob('*-integration-*/integration.json'), reverse=True)
if not items:
    raise SystemExit('STOP: kein Integrationsbeleg')
r = json.loads(items[0].read_text(encoding='utf-8'))
if r.get('status') not in ('PREPARED_REQUIRES_TESTS', 'LOCAL_TESTS_PASSED', 'LOCAL_TESTS_FAILED'):
    raise SystemExit('STOP: Integrationskonflikt zuerst sachlich lösen; Beleg nicht umstempeln')
print(r['worktree'])
PY
)
if command -v cygpath >/dev/null 2>&1; then
  halveth_worktree=$(cygpath -u "$halveth_worktree")
fi
printf 'ARBEITSBAUM: %s\n' "$halveth_worktree"
git -C "$halveth_worktree" status --short --untracked-files=all
```

Der Block verwendet den Standardbelegordner beziehungsweise
`HALVETH_LOCAL_STATE`. Bei einer abweichenden manuellen `--state`-Angabe
nimm stattdessen den tatsächlich ausgegebenen Arbeitsbaumpfad.

## 8. Mit Qwen und dem vorhandenen NOVA arbeiten

Die folgenden Aufrufe laufen über den **bestehenden Garden im ursprünglichen
Console-Ordner**. Dort ist dein Knoten `Konsole` samt bisherigen
Auftragsbelegen vorhanden. Der neue Worktree enthält diese privaten
Garden-Daten nicht automatisch.

Für echte NOVA-Zugriffe muss der vorhandene lokale Katalog ausdrücklich
konfiguriert werden. Der öffentliche Checkout enthält keinen persönlichen
Standardpfad. Beispiel (durch den tatsächlichen Pfad ersetzen):

```bash
export HALVETH_NOVA_CATALOG='/pfad/zum/vorhandenen/source_catalog'
```

Vorhandene Regeln anzeigen und ihre Bedingungen prüfen:

```bash
bash "$halveth_start" --repo "$halveth_repo" regeln
bash "$halveth_start" --repo "$halveth_repo" regelpruefung
```

Eigene strukturierte Eingaben können übergeben werden:

```bash
bash "$halveth_start" --repo "$halveth_repo" \
  regelpruefung --input "$halveth_paket/adapter/regelpruefung-beispiele.json"
```

Eine konkrete Frage an das lokale Qwen:

```bash
bash "$halveth_start" --repo "$halveth_repo" frage \
  'Unter welchen Voraussetzungen darf ich aus mehreren möglichen Ursachen trotzdem eine eindeutige Wirkung bestimmen? Nenne die verwendeten Quellen und offene Voraussetzungen.'
```

Garden zeigt den Auftragsabschluss und eine Zeile `Lokales Protokoll:`.
Die eigentliche Ausgabe von `frage`, `regeln`, `regelpruefung` und den
SYNC-Befehlen liegt im dort genannten Joblog. Übernimm **genau den Pfad
dieses Auftrags** in die Variable und lies ihn:

```bash
halveth_log='hier den vollständigen Pfad hinter Lokales Protokoll einsetzen'
if command -v cygpath >/dev/null 2>&1; then
  halveth_log=$(cygpath -u "$halveth_log")
fi
cat -- "$halveth_log"
```

Ein erfolgreicher Garden-Abschluss allein ist deshalb noch keine angezeigte
oder fachlich bestätigte Antwort. Diese Modellantwort ist zunächst eine Antwort. Ob eine Regel gilt, prüft der
vorhandene deterministische Vertrag unter seinen ausgewiesenen Bedingungen.
Ein begründetes `UNSURE` ist ein zulässiges Ergebnis bei fehlenden Angaben.

Den bereits gespeicherten SYNC-Bericht erneut auswerten:

```bash
bash "$halveth_start" --repo "$halveth_repo" sync-auswertung \
  "$LOKALE_QUELL_ID" \
  --report-sha256 "$LOKALER_BERICHT_SHA256"
```

Die beiden Variablen werden lokal aus dem eigenen Beleg gesetzt.
Dieser Aufruf benötigt den Originalbericht in deiner bestehenden NOVA und
prüft seine Bindung. Er erzeugt keine neue Modellmessung. Für einen neuen
SYNC-Versuch mit dem vorhandenen lokalen Qwen gibt es separat:

```bash
bash "$halveth_start" --repo "$halveth_repo" sync-werkzeug
```

Der neue Versuch läuft als eigener Garden-Auftrag. Vergleiche seine neuen
strikten, mathematischen und Routing-Ergebnisse; alte Ergebnisse bleiben
historische Belege.

## 9. Kleine Codeänderungen durch Qwen vorschlagen lassen

Codearbeit findet im vorbereiteten Worktree statt. Qwen bekommt die
ausdrücklich genannten Dateien oder Zeilenbereiche, keinen behaupteten
vollständigen Überblick über alle Repositories. Pro Anfrage sind bis zu
sechs Auswahlbereiche und insgesamt höchstens 8.000 Zeichen Aufgaben-/
Quellkontext vorgesehen. Größere Aufgaben werden in konkrete Teiländerungen
zerlegt.

Beispiel für einen eng begrenzten, vorhandenen Test:

```bash
bash "$halveth_start" --repo "$halveth_worktree" vorschlag \
  --auftrag 'Ergänze in der bestehenden Testsuite einen Test, der leere und nichttextuelle adapter_version-Werte zurückweist. Ändere ausschließlich die angegebene Datei. Erhalte alle vorhandenen Tests und behaupte keine ausgeführten Tests.' \
  --datei tests/test_qwen_contract_gate.py
```

Für eine größere Datei wird ein konkreter Originalbereich angegeben:

```bash
bash "$halveth_start" --repo "$halveth_worktree" vorschlag \
  --auftrag 'Ergänze im bereitgestellten Bereich einen kurzen Kommentar, warum die Testzähler mit type(value) is int geprüft werden. Keine Verhaltensänderung und keine Änderungen außerhalb des Ausschnitts.' \
  --ausschnitt tools/qwen/check_contract.py:60:105
```

Der Befehl speichert Anfrage, Rohantwort, einen möglichen Patch und seine
Quellbindungen. Er führt keinen vom Modell erzeugten Shelltext aus. Nur
Änderungen an vorhandenen, ausdrücklich vorgelegten Textdateien sind in
diesem Vorschlagsweg zulässig. Keine automatischen neuen Dateien,
Umbenennungen oder endlosen Reparaturschleifen.

`PATCH_APPLIES_NOT_TESTED` bedeutet: Formaler Vertrag und Anwendbarkeit
bestanden. Es bedeutet noch nicht, dass die Änderung fachlich richtig ist.
Bei `REJECTED` bleibt die Rohantwort zur Prüfung erhalten und der Quelltext
unverändert. Teile den Auftrag gegebenenfalls kleiner auf; lockere nicht
einfach die Prüfbedingungen.

Lies zuerst die ausgegebenen Dateien `proposal.json` und `candidate.patch`.
Setze danach `halveth_vorschlag` auf genau den ausgegebenen Vorschlagsordner:

```bash
halveth_vorschlag='/hier/den/ausgegebenen/Vorschlagsordner/eintragen'
bash "$halveth_start" --repo "$halveth_worktree" uebernehmen "$halveth_vorschlag"
bash "$halveth_start" integration-pruefen
git -C "$halveth_worktree" diff HEAD
```

Die Übernahme funktioniert nur im passenden vorbereiteten Branch und bei
unveränderten Quell-/Patchbindungen. Eine erfolgreiche Übernahme meldet
`APPLIED_NOT_TESTED`; erst der anschließende Testlauf bewertet die neue
Fassung. Vom Modell genannte Prüfkommandos bleiben Vorschläge.

## 10. Mit höchstens zwei Bash-Fenstern arbeiten

Fenster 1 führt jeweils **einen** Auftrag aus. Fenster 2 dient bei Bedarf
der Beobachtung:

```bash
cd "$HOME/console-only"
bash garden jobs
ollama ps
nvidia-smi
```

`OFFEN` in Garden bezeichnet zunächst einen Start ohne passenden
Abschlussbeleg. Daraus allein folgt nicht, dass noch ein Prozess rechnet.
Eine leere Ollama-Prozessliste oder momentane GPU-Ruhe ist ebenfalls keine
vollständige Prozessdiagnose. Lies den Abschluss und den gebundenen Logpfad
des konkreten Auftrags.

Neue Paketbelege auflisten:

```bash
bash "$halveth_start" belege --limit 10
```

Der Ablauf startet keine große Menge paralleler Konsolen. Der Fortschritt
liegt in getrennten Dateien, Git-Ständen und prüfbaren Belegen.

## 11. GitHub zunächst nur lesen

```bash
gh auth status
bash "$halveth_start" github-status
```

Das verändert weder lokale Dateien noch GitHub. Eine fehlende `gh`-
Anmeldung blockiert die lokalen mathematischen und Modellschritte nicht.

Vor einer Übernahme den Remote-Stand aktualisieren und ansehen:

```bash
git -C "$halveth_worktree" fetch origin main
git -C "$halveth_worktree" rev-parse origin/main
git -C "$halveth_worktree" diff --stat HEAD
git -C "$halveth_worktree" diff HEAD
```

Ist `origin/main` inzwischen weiterentwickelt, muss die konkrete Integration
gegen diese neue Spitze abgeglichen und erneut geprüft werden. Ein alter
grüner CI-Lauf deckt neue lokale Änderungen nicht ab.

## 12. Öffentliche Änderungen vor dem Commit prüfen

Der historische lokale Integrationsarbeitsbaum kann private Snapshot-Commits
und unversionierte Forschungsdaten enthalten. Er ist **kein Push-Ziel**.
Erstelle einen getrennten Clone des überprüften öffentlichen `main` und
übernimm ausschließlich die ausdrücklich freigegebenen Quell- und Testpfade.
Kein pauschales `git add .`, keine privaten Originalarchive, NOVA-Datenbanken,
Rohberichte, persönlichen Pfade oder lokalen Logs.

Prüfe die exakten vorgemerkten Dateien und den Diff. Führe Preview-Build,
Python-Suite, Node-Suite, öffentlichen Adaptervertrag und vollständigen
lokalen Adaptervertrag auf derselben vorgemerkten Fassung aus. Der vollständige
Vertrag benutzt das externe lokale Originalarchiv, nicht eine Kopie im Clone.
Eine Änderung am Adapter benötigt einen begründeten neuen Pin in
`sources.lock.json`. Prüfe außerdem die tatsächliche Browserdarstellung mit
`bash garden flugtor --port 0`. Ausgelassene Tests und Prüfgrenzen bleiben sichtbar.

## 13. Erst nach Freigabe veröffentlichen

Prüfe vor dem Commit erneut den vorgemerkten Baum, die Quellbytebindung und
den aktuellen öffentlichen `main`-Commit. Prüfe auch die im Adapter verbleibenden
Quellbindungen und festen Referenzwerte vor der Veröffentlichung. Ein bestandener
Offline-Test ist kein Nachweis einer funktionierenden GPU-Darstellung.
Commit, Push auf einen separaten Branch und Draft-PR sind getrennte, ausdrücklich
ausgelöste Schritte. `main` wird nicht direkt geändert. Die GitHub-CI muss auf
exakt dem veröffentlichten Commit erfolgreich laufen, bevor ein Merge erwogen wird.

## 14. So liest du einen Stopp

| Meldung / Zustand | Konsequenz |
| --- | --- |
| Paketdatei verändert oder fehlt | Geliefertes Paket und Hashliste vergleichen; keinen Teilbestand als vollständig ausgeben |
| SYNC-/Q7-Pin stimmt nicht | Originaldatei wählen; keine fremde Variante stillschweigend zulassen |
| Qwen fehlt oder Digest geändert | Tatsächlich installiertes Modell prüfen; der Ablauf lädt kein Ersatzmodell |
| NOVA-Pfad fehlt | Vorhandenen richtigen Katalog binden; keine leere Datenbank als Migration erzeugen |
| Lokaler HEAD weiterentwickelt | Integrationsplan gegen den neuen Stand abgleichen |
| `BLOCKED_PRESERVED` | Quellkonflikt im getrennten Baum prüfen; nach sachlicher Lösung über `integration-fortsetzen` fortsetzen und vollständig testen |
| `REJECTED` bei Qwen-Vorschlag | Rohantwort lesen, Auftrag eingrenzen; keine automatische Codeausführung |
| Öffentlicher Vertrag `complete:false` mit fünf benannten Archivlücken | Erwartete öffentliche Reichweite; vollständigen lokalen Test gesondert ausführen |
| Volltest mit einem Skip oder Fehler | Kein vollständiger erfolgreicher Vertrag |

Die gemeinsame Arbeitsregel bleibt: Frage konkret stellen, Gültigkeitsbereich
angeben, Originalquellen erhalten, Ergebnis deterministisch prüfen und den
tatsächlich ausgeführten Stand festhalten. Ein endlicher Versuch findet die
Relationen seines benannten Suchraums; er setzt keine allgemeine Obergrenze
für alle mathematisch möglichen Relationen.
