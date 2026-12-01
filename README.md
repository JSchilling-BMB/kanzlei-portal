# Kanzlei-Portal

Eine Startseite für alle Kanzleiprogramme. Lokale Web-App: Der Server lauscht nur auf `127.0.0.1:8100`,
bedient wird im Browser. Nur Python-Standardbibliothek, nichts zu installieren.

## Neuer Mitarbeiter

1. Einmalig installieren: [Python 3.12](https://www.python.org/downloads/) (Haken bei „py launcher“) und
   [Git für Windows](https://git-scm.com/download/win), jeweils mit den Standardeinstellungen.
2. Portal holen: [ZIP herunterladen](https://github.com/JSchilling-BMB/kanzlei-portal/archive/refs/heads/main.zip),
   entpacken, z. B. nach `Dokumente\Kanzlei-Portal`.
3. Doppelklick auf `start.pyw`. Die Seite öffnet sich im Browser.
4. Programme mit Schloss: daraufklicken → „Zugang anfragen“ → Mail abschicken. Nach der Einladung von GitHub
   diese annehmen, im Portal „Zugang prüfen“, dann das Programm laden.

## Start

Doppelklick auf **Kanzlei-Portal** auf dem Desktop (oder `start.pyw`). Ein zweiter Doppelklick öffnet nur die
Seite erneut. „Beenden“ beendet nur das Portal, die Programme laufen weiter.

## Wo die Programme liegen

Alle Programme sind fest hinterlegt in `Documents\Kanzlei-Programme\<Repo-Name>`. Das Portal startet nur von
dort, unabhängig davon, wo entwickelt wird. Fehlt ein Programm, holt **Laden** es von GitHub (`git clone`).
**Von GitHub aktualisieren** (Menü ···) holt den neuesten Stand (`git pull --ff-only`). Daten der Programme
(z. B. Mandanten von PSP → DATEV) bleiben dabei erhalten.

## Zugang für Mitarbeiter

Die Repos sind privat. Das Portal prüft beim Start still (ohne Anmeldefenster), ob der Rechner Zugriff hat.
Fehlt er, zeigt das Symbol „Kein Zugang“. Ein Klick darauf (oder das Schlüssel-Symbol oben rechts, oder
`http://127.0.0.1:8100/#zugang`) öffnet „Zugang anfragen“: Name, GitHub-Benutzername, Programme ankreuzen →
das Mailprogramm öffnet eine fertige E-Mail an die Adresse aus `programme.json` → `zugang.email`. Die Mail
enthält für die Freigabe die Links zu Settings → Collaborators der Repos. Nach der Einladung: Einladung von
GitHub annehmen, im Portal „Zugang prüfen“.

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
