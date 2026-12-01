# Kanzlei-Portal

Eine Startseite für alle Kanzleiprogramme. Lokale Web-App: Der Server lauscht nur auf `127.0.0.1:8100`,
bedient wird im Browser. Nur Python-Standardbibliothek, nichts zu installieren.

## Start

Doppelklick auf **Kanzlei-Portal** auf dem Desktop (oder `start.pyw`). Ein zweiter Doppelklick öffnet nur die
Seite erneut. „Beenden“ beendet nur das Portal, die Programme laufen weiter.

## Wo die Programme liegen

Alle Programme sind fest hinterlegt in `Documents\Kanzlei-Programme\<Repo-Name>`. Das Portal startet nur von
dort, unabhängig davon, wo entwickelt wird. Fehlt ein Programm, holt **Laden** es von GitHub (`git clone`).
**Von GitHub aktualisieren** (Menü ···) holt den neuesten Stand (`git pull --ff-only`). Daten der Programme
(z. B. Mandanten von PSP → DATEV) bleiben dabei erhalten.

## Wächter

Die Leiste „Schutz“ zeigt Schleuse und Browser-Erweiterung (Chrome, Edge): geladen, Version, aus welchem Ordner.
**Laden / Neu laden** öffnet die Erweiterungsseite des Browsers, kopiert den Pfad des eingerichteten Ordners in
die Zwischenablage und erklärt die Schritte.

## Programm hinzufügen

Eintrag in `programme.json`: `repo` (Name auf GitHub), `name`, `untertitel`, `symbol` (pfeile, lampe, dokument,
schild), `farben`, `port`, `url`, `starten` (Befehl relativ zum Programmordner), optional `installieren`.

## Sicherheit

Nur `127.0.0.1`. Andere Webseiten im Browser können keine Aktionen auslösen (Host-Prüfung, eigener
Anfrage-Header). Gestartet werden nur die Befehle aus `programme.json`. Protokoll:
`%LOCALAPPDATA%\Kanzlei-Portal\portal.log`.
