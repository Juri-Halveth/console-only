# KORRIDOT: COSMOS FIELD V1, Phase 0/1

## Ausgangspunkt

Basis ist Commit `91febcb2eb102b5c3ec89f90031a73156d9cf386`.
Der bisherige, uncommittete FLOW-Versuch wird archiviert, nicht weiter dekoriert.
Die Architektur stammt aus dem bereitgestellten Dossier
„KORRIDOT: Vom poetischen Raumgefühl zur überprüfbaren Echtzeit-Szene“,
insbesondere Seiten 3–4, 10–14. Diese Datei ist eine Umsetzungsspezifikation,
kein Nachweis einer fertigen Grafikengine.

## Leitbild und Konsequenzen

Der Betrachter soll nicht einen Schweif hinter einem Leuchtpunkt verfolgen.
Er soll eine Umgebung durchqueren, die bereits vor seiner Ankunft vorhanden ist
und nach seiner Abreise dieselbe räumliche Identität behält. Der Blick ist eine
Frage an den Raum, kein Befehl, die Welt neu zu würfeln. Daraus folgt:
`material = f(worldXYZ, visualSeed)`, ohne Kamera- oder Uhrzeit als Weltursprung.

Ein naher Nebelbereich muss bei einer seitlichen Fahrt stärker über das Blickfeld
ziehen als ein mittlerer und ein ferner Bereich. Alle drei benutzen denselben
Beobachter und dieselbe Projektion. Die erste numerische Referenz verwendet
12, 60 und 240 Modell-Einheiten Entfernung; diese Werte sind Testfälle, keine
astronomischen Maße und noch keine gerenderten Schichten.

Leere ist keine vergessene Textur. Sie ist ein Teil des Feldes. Große Dichteformen,
mittlere Faltungen und kleine Details sollen später gemeinsam sichtbar werden.
Daher liefert der Feldkern drei räumliche Frequenzen und eine dünn besetzte,
kontinuierliche Dichtefunktion. Die spätere visuelle Qualität folgt NICHT schon
aus dem Bestehen dieser mathematischen Tests.

Eine Chunk-Grenze ist eine Speicherentscheidung, keine Wand im Kosmos. Der Kern
berechnet Dichte aus globalen Koordinaten; er startet das Noise nicht an jeder
Chunk-Grenze neu. `supportWeight` liefert zusätzlich einen weichen Auslauf für
einen späteren Impostor. Chunk-Streaming und Impostor-Komposition sind noch
nicht implementiert.

## Jetzt implementiert

- `src/cosmos_field.mjs`: reines synthetisches Dichte-/Materialfeld, Chunk-Adresse,
  weiche Reichweitenmaske und KORRIDOT-kompatible Referenzprojektion.
- `tests/cosmos_field.test.mjs`: 21 numerische und strukturelle Gegenproben.
- Weltbereich ausdrücklich begrenzt auf ±1.000.000 Modell-Einheiten. Kein
  vorgetäuschter unendlicher Präzisionsraum.
- Keine Änderungen an Renderer, Bedienung, Server, Preview-Generator oder Belegen.
- Keine neuen Imports dieses Moduls im Browser. Daher noch kein neuer visueller
  Effekt und kein zusätzlicher Laufzeit-Renderingaufwand durch den Feldkern.

## Was ein grüner Test noch NICHT beweist

Ein Parallaxentest auf drei Referenzpunkten beweist die Projektionsbeziehung,
nicht das Raumgefühl eines gerenderten Nebels. Ein Dichtetest an Chunk-Grenzen
beweist numerische Kontinuität an den getesteten Positionen, nicht das Fehlen
aller denkbaren Pop-in-Artefakte. Ein 2π-Test ist kein 360°-Browser-Sichttest.

## Zeit- und Datengrenzen

`T_evidence`: gespeicherte Garden-/Quellereignisse; bleibt unverändert.
`τ_simulation`: veränderliche Modellzeit anderer Module; kein Seed-Eingang.
`t_camera`: Animation und Eingabe; verändert die Projektion, nicht das Feld.
BTC-Headerzeit bleibt gesondert. Das Feld importiert keine Garden-/BTC-Dateien.
Kein Netzwerk, keine Schreibrechte im Modul, kein `Date.now()`, kein `Math.random()`.

## Nächster Render-Schritt nach diesem Gate

1. Drei bis fünf weltverankerte, zwischengespeicherte Nebel-Impostor-Ebenen als
   ausdrücklich bezeichnete 2.5D-Referenz IN der vorhandenen KORRIDOT-Stage.
2. Keine neuen Strokes als Atmosphäre. Dünne Belegverbindungen bleiben semantische
   Beziehungen; die dekorativen Filamente werden standardmäßig ausgeblendet.
3. Gemeinsamer Seed und gemeinsame Kamera für lokalen Betrieb und synthetische
   öffentliche Demo. Fehlende Modulfreigaben und Preview-Kopierwege explizit testen.
4. Fixierte Kamerazustände: still, seitlich, zurück zum Ursprung, Orbit, ×8-WARP.
5. Erst bei überzeugender Tiefenstaffelung: niedrig aufgelöster WebGL2-Dichtepass
   hinter dem bestehenden Canvas2D. Noch keine temporale Reprojektion.
6. Tatsächliche Framezeiten messen. Die GPU-Budgets im Dossier sind Projektziele,
   keine zugesicherte Leistung auf Juris Windows-Rechner.
7. Screenshots und Bedienung abnehmen; dann Commit, Push, PR, Merge, Pages-Abruf.

## Abnahme-Matrix

| Eigenschaft | Dieses Paket | Spätere Browser-Abnahme |
|---|---|---|
| Gleiche XYZ + Seed → gleiches Material | numerisch geprüft | Bild-Roundtrip offen |
| Nah > Mittel > Fern | Referenzprojektion geprüft | echte Nebelparallaxe offen |
| Kontinuität an Zellgrenzen | numerische Stichproben | Streaming-Pop-in offen |
| 360°-Rückkehr | Projektion numerisch geprüft | Orbit-Bildvergleich offen |
| Keine Veränderung privater Belege | Installer vergleicht Dateien | erneut nach Renderer-Patch |
| Bildqualität zur Konzeptgrafik | keine Behauptung | menschliches A/B-Gate offen |
| CPU/GPU-Budget | kein Benchmarkversprechen | Zielrechner messen |

## Ergänzende Primärdokumentation

- Git stash: https://git-scm.com/docs/git-stash
- Git switch: https://git-scm.com/docs/git-switch
- Canvas-Puffer/Caching: https://developer.mozilla.org/en-US/docs/Web/API/Canvas_API/Tutorial/Optimizing_canvas
- Node-VM-Imports: https://nodejs.org/api/vm.html

## Nachtrag 10.12.2026: gemeinsamer Projektions- und Linsenvertrag

Dieser Nachtrag betrifft die zusammengeführte Console-Basis, nicht den älteren
Phase-0-Quellstand. Die ursprüngliche Feldspezifikation und ihre Grenzen bleiben
als Entwicklungsgeschichte erhalten.

- `cosmos_field.projectPoint` ist eine unabhängige Referenz ohne Optikeffekte.
  Beide Projektions-APIs verwenden standardmäßig den radialen Abstand für
  `near`/`far` (Grenzen inklusive). `clipMode: 'cameraDepth'` wählt ausdrücklich
  die voroptische Z-Tiefe. Die sichtbare Richtung muss nach den jeweiligen
  Transformationen vor der Kamera liegen. Radiale Ausblendung im Sternshader
  ist eine separate Darstellungsregel, kein exakter Ersatz für CPU-Clipping.
- `space_optics.projectPointImages` erhält beide regulären Bildzweige und ihre
  gemeinsame Quellenidentität. `projectPoint` gibt wie bisher das erste
  sichtbare Bild zurück. `sourceKind: 'sky'` kennzeichnet einen richtungsgebundenen
  Proxy; `distance` bleibt sein geometrischer Abstand, `sourceDistance` ist
  für die Linsenrechnung ausdrücklich `Infinity`. Bei endlichen Quellen sind
  beide Abstände identisch. `Infinity` ist ein JS-Wert, kein JSON-Zahlenwert.
- `worldRayFromPixel` braucht bei aktiver Linse einen bekannten positiven
  endlichen Abstand oder ausdrücklich `distance: Infinity` für eine
  Himmelsabfrage. Ohne Abstand oder bei ungültigem Abstand liefert es `null`.
  Optional kann `branch: 'primary'|'secondary'` die Bildzuordnung bestätigen.
  Ohne Linse bleibt der Aufruf ohne Abstand zulässig. Ein Strahl ist eine
  Richtung, keine eindeutige räumliche Position.
- Für den vorgegebenen Winkelansatz gilt `theta² - b*theta - r² = 0`.
  Der negative Bildwinkel wird stabil als `-r²/theta_primary` berechnet;
  die Umkehrung verwendet `b = theta - r²/theta` ohne künstlichen Nennerboden.
  Das Vorzeichen von b legt im Umkehrbild die Azimutseite fest. Das Modell
  wird auf reguläre Winkel eingeschränkt: Quelle und Bild müssen mehr als
  `1e-5` Radiant von beiden Polen entfernt sein. Eine primäre Wurzel jenseits
  des zulässigen Winkelbereichs wird nicht um den Gegenpol gewickelt. Ein
  reguläres Sekundärbild kann dort weiterhin existieren. Ring und Pole werden
  im diskreten Punktmodell nicht durch einen erfundenen Azimut dargestellt.
  `lensForwardDirection`/`lensInverseDirection` geben außerhalb ihres
  Vertrags `null`, `lensImageDirections` gibt die verbleibenden Bilder bzw.
  `[]` zurück. Das ist keine globale Invertierbarkeit der alten Abbildung.
- Die GPU benutzt dieselbe Winkelgrenze, dieselben Wurzeln und explizite
  Nullvektor-Sentinels. Der Sternpass verwirft ungültige Bilder, der
  Himmelsfragmentpass zeichnet bei ungültiger Rückrichtung neutralen
  Hintergrund. Ferne Richtungssterne erhalten denselben Unendlichkeitsradius
  wie der Himmel. Quadratische Ausdrücke mit möglichem negativem Argument
  werden durch Multiplikation statt undefiniertem GLSL `pow` berechnet.
- `tests/optics_contract.test.mjs` prüft die ursprünglichen Grenzfälle,
  unbekannte Entfernung, winzige Sekundärbilder, Pol-/Ring-/Faltungsfälle,
  beide Bildzweige, feste Zufallsstichproben und die erzeugten Preview-Dateien.

Dies ist ein begrenztes synthetisches Winkelmodell, keine physikalische
Gravitationslinsen-Simulation. Die exakte Darstellung eines Einsteinrings,
verallgemeinerte Strahlverfolgung, GPU-Leistung auf dem Zielrechner und die
Anbindung des Dichtefelds an einen volumetrischen Renderer sind nicht Teil
dieser Korrektur. Numerische Grenzfälle nahe der Ausschlussgrenze können
auf Float32-Hardware anders gerundet werden als in JS-Doppelpräzision.

## Nachtrag: gemeinsame Kugelkontur und kameragebundene Verdeckung

Die opake Modellkugel besitzt die Weltkoordinaten ihres Mittelpunkts und einen
festen Radius. Für eine äußere Kamera ist ihre Silhouette der Tangentenkegel
mit `sin(alpha)=radius/distance`. Die Projektion auf die Bildebene ist im
Allgemeinen eine Ellipse, nicht ein Kreis um den projizierten Mittelpunkt.
Aberration und die vorhandene synthetische Himmelsbiegung transformieren die
sphärische Kappe analytisch; die distanzabhängige Punktlinse ist ausdrücklich
nicht Teil dieser opaken Vordergrundschicht. Die Punktlinse beschreibt keine
vollständigen Strahlwege durch ein Volumen. Bei einem den Kamerahorizont
schneidenden Kegel werden die exakten horizontalen Intervalle pro sichtbarer
CSS-Pixelzeile abgetastet. Die Kontur hat keine willkürliche Größenbegrenzung.
Im Inneren der Navigationskugel gilt weiter das vorhandene Innenraummodell.

Die Verdeckungsentscheidung für projizierte Modellpunkte vergleicht den
Quellabstand mit dem ersten positiven Strahl-Kugel-Schnittpunkt. Ein Punkt
zwischen Oberfläche und Mittelpunkt darf nicht davor gezeichnet werden.
Belegsymbole werden pro sichtbarem Bildzweig, Belegkurven pro projiziertem
Segment anhand der aktuellen scheinbaren Kameratiefe von hinten nach vorn
geordnet. Das frühere Welt-Z-Sortieren und die einseitige Z-Ausblendung der
Belegbögen entfallen. Der gleiche Horizont-Zeichenpfad gilt im Horizontflug
für Desktop und Mobilgeräte. Dekorative Ränder und Sensormarkierungen sind
nicht die mathematische Maskengrenze.

**Grenzen:** Dies ist eine opake Kugel im synthetischen Modell, keine
Schwarzschild-/Kerr-Simulation. Die Kugelschicht deckt die Hintergrundsterne
ab; die getrennten GPU/Canvas-Schichten besitzen noch keinen gemeinsamen
pixelgenauen Tiefenpuffer für alle endlichen Quellen. Die Zuordnung von
Glyphen (einschließlich Materialstäben, Flugobjekten und Beschriftungen) zur
Vorder-/Hintergrundschicht erfolgt an Ankerpunkten bzw. Segmenten; bei einem
verfehlten Strahl ist die Mittelpunktsdistanz eine Zeichenheuristik. Das ist
kein Schnitt eines ganzen Meshes und keine vollständige optische Verdeckung
bei aktiver Punktlinse. Die vorhandenen Astronaut-/Burger-Sprites, dekorativen
Größenbegrenzungen und die Dichtefeld-Anbindung werden hier nicht als echte
Körpergeometrie ausgegeben und sind nicht Bestandteil dieser Korrektur.

`tests/geometry_occlusion.test.mjs` prüft die historischen seitlichen
Tangenten und die 180-Grad-Gegenprobe, den ersten Oberflächentreffer,
Kameraebenen-Grenzfälle, die Beobachtertransformationen und die tatsächlichen
Zeichenfunktionen. `garden flugtor --pruefen` führt diese Tests mit aus.


## Sichtbefund: Navigationsfokus ist kein leuchtender Körper

Der gewöhnliche Horizontflug benutzt die vorhandene synthetische
Winkelabbildung ohne aufgemalte Horizontmaske und ohne orange Kontur.
`?horizonMask=1` aktiviert ausschließlich die geometrische, nichtleuchtende
Kugel-Gegenprobe; die Statuszeile kennzeichnet den Modus. Die Kugelrechnung
und die Tiefenordnung bleiben erhalten. Die Innenraum-Navigation ist ein
Modellzustand, keine beobachtbare relativistische Innenraumlösung.
Das Winkelmodell berechnet weder die Nullgeodäten einer Schwarzschild- oder
Kerr-Metrik noch den Strahlungstransport eines Akkretionsplasmas. Daher ist
auch das maskenfreie Bild keine Vorhersage des Aussehens eines realen
Schwarzen Lochs. Materialmodell, Belegansicht und Sprite-Grafik bleiben
separate Modell- und Darstellungsebenen.
