"""Kanzlei-Portal: eine Startseite für alle Kanzleiprogramme.

Alle Programme liegen fest in einem Ordner (programme.json → "ablage"), je
Programm ein Unterordner mit dem Namen des GitHub-Repos. Fehlt eins, holt das
Portal es von GitHub. Lokaler Webserver nur auf 127.0.0.1, nur Standardbibliothek.
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import threading
import time
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen

PORT = 8100
WURZEL = Path(__file__).resolve().parent.parent
KATALOG = WURZEL / "programme.json"
SEITE = Path(__file__).resolve().parent / "seite.html"
DATEN = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Kanzlei-Portal"
ERLAUBTE_HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}

NEUE_KONSOLE = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
OHNE_FENSTER = getattr(subprocess, "CREATE_NO_WINDOW", 0)
LOSGELOEST = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)

BROWSER = {
    "chrome": ("Chrome", Path(os.environ.get("LOCALAPPDATA", "")) / "Google" / "Chrome" / "User Data", "chrome", "chrome://extensions"),
    "edge": ("Edge", Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Edge" / "User Data", "msedge", "edge://extensions"),
}


def protokoll(text: str) -> None:
    try:
        DATEN.mkdir(parents=True, exist_ok=True)
        with open(DATEN / "portal.log", "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + text.rstrip() + "\n")
    except OSError:
        pass


def pfad(text: str) -> Path:
    return Path(os.path.expandvars(os.path.expanduser(text)))


def katalog() -> dict:
    # utf-8-sig: verträgt auch Dateien, die der Windows-Editor mit BOM speichert.
    return json.loads(KATALOG.read_text(encoding="utf-8-sig"))


def ablage(kat: dict) -> Path:
    return pfad(kat.get("ablage", "~/Documents/Kanzlei-Programme"))


def ordner_von(prog: dict, kat: dict) -> Path | None:
    p = ablage(kat) / prog["repo"]
    return p if p.is_dir() and any(p.iterdir()) else None


def github(kat: dict, repo: str) -> dict:
    basis = f"https://github.com/{kat.get('github_konto', '')}/{repo}"
    # HEAD = Standardzweig auf GitHub.
    return {"github": basis, "zip": f"{basis}/archive/HEAD.zip", "klonen": basis + ".git"}


def port_offen(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.3):
            return True
    except OSError:
        return False


# ---------------------------------------------------------------- Zugang zu GitHub

# Ohne Rückfrage prüfen: kein Anmeldefenster, keine Eingabeaufforderung.
STILL = {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "GIT_ASKPASS": "", "SSH_ASKPASS": ""}
_ZUGANG: dict[str, str] = {}
_ZUGANG_SPERRE = threading.Lock()


def zugang_pruefen(url: str) -> str:
    """ok | kein_zugang | offline | kein_git"""
    env = {**os.environ, **STILL}
    env.pop("NoDefaultCurrentDirectoryInExePath", None)
    try:
        r = subprocess.run(["git", "ls-remote", "--heads", url], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=25, env=env,
                           stdin=subprocess.DEVNULL, creationflags=OHNE_FENSTER)
    except FileNotFoundError:
        return "kein_git"
    except subprocess.TimeoutExpired:
        return "offline"
    if r.returncode == 0:
        return "ok"
    text = r.stderr.lower()
    if "could not resolve host" in text or "failed to connect" in text or "timed out" in text:
        return "offline"
    return "kein_zugang"


def zugang_alle_pruefen() -> None:
    kat = katalog()
    for prog in kat["programme"]:
        if ordner_von(prog, kat):
            continue  # schon hinterlegt, Zugang spielt erst beim Aktualisieren eine Rolle
        ergebnis = zugang_pruefen(github(kat, prog["repo"])["klonen"])
        with _ZUGANG_SPERRE:
            _ZUGANG[prog["repo"]] = ergebnis


def zugang_im_hintergrund() -> None:
    threading.Thread(target=zugang_alle_pruefen, daemon=True).start()


# ---------------------------------------------------------------- Stand (letzter Commit)

_STAND: dict[str, tuple[str, dict]] = {}


def kopf_sha(ordner: Path) -> str | None:
    git = ordner / ".git"
    try:
        kopf = (git / "HEAD").read_text(encoding="utf-8").strip()
        if not kopf.startswith("ref: "):
            return kopf
        ref = kopf[5:]
        datei = git / ref
        if datei.exists():
            return datei.read_text(encoding="utf-8").strip()
        for zeile in (git / "packed-refs").read_text(encoding="utf-8").splitlines():
            if zeile.endswith(" " + ref):
                return zeile.split(" ")[0]
    except OSError:
        pass
    return None


def stand(ordner: Path) -> dict | None:
    sha = kopf_sha(ordner)
    if not sha:
        return None
    zwischen = _STAND.get(str(ordner))
    if zwischen and zwischen[0] == sha:
        return zwischen[1]
    try:
        r = subprocess.run(["git", "-C", str(ordner), "log", "-1", "--format=%cd%x1f%s", "--date=format:%d.%m.%Y"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=10, creationflags=OHNE_FENSTER)
        datum, _, betreff = r.stdout.strip().partition("\x1f")
        ergebnis = {"datum": datum, "betreff": betreff}
    except (OSError, subprocess.TimeoutExpired):
        return None
    _STAND[str(ordner)] = (sha, ergebnis)
    return ergebnis


# ---------------------------------------------------------------- Browser-Erweiterung

def manifest_version(ordner: Path) -> str | None:
    try:
        return json.loads((ordner / "manifest.json").read_text(encoding="utf-8-sig")).get("version")
    except (OSError, ValueError):
        return None


def gleicher_pfad(a: Path, b: Path) -> bool:
    try:
        return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))
    except OSError:
        return False


def erweiterung_status(erw: dict) -> dict:
    """Liest aus den Browserprofilen, ob und von wo die Erweiterung geladen ist."""
    soll = pfad(erw["ordner"])
    ergebnis = {"name": erw.get("name", "Erweiterung"), "ordner": str(soll),
                "version_eingerichtet": manifest_version(soll), "browser": []}
    for schluessel, (name, daten, _, _) in BROWSER.items():
        if not daten.is_dir():
            continue
        eintrag = {"id": schluessel, "name": name, "geladen": False}
        try:
            profile = [p for p in daten.iterdir() if p.is_dir() and (p.name == "Default" or p.name.startswith("Profile "))]
        except OSError:
            profile = []
        for prof in sorted(profile, key=lambda p: (p.name != "Default", p.name)):
            for datei in ("Secure Preferences", "Preferences"):
                try:
                    einst = json.loads((prof / datei).read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                e = einst.get("extensions", {}).get("settings", {}).get(erw["id"])
                if not e or not e.get("path"):
                    continue
                geladen_aus = Path(e["path"])
                eintrag.update({
                    "geladen": True,
                    "profil": None if prof.name == "Default" else prof.name.replace("Profile ", "Profil "),
                    "pfad": str(geladen_aus),
                    "version": manifest_version(geladen_aus) or (e.get("manifest") or {}).get("version"),
                    "aus": bool(e.get("disable_reasons")) or e.get("state") == 0,
                    "fester_ordner": gleicher_pfad(geladen_aus, soll),
                    "ordner_fehlt": not geladen_aus.is_dir(),
                })
                break
            if eintrag["geladen"]:
                break
        ergebnis["browser"].append(eintrag)
    return ergebnis


# ---------------------------------------------------------------- Übersicht

def uebersicht() -> dict:
    kat = katalog()
    programme = []
    for prog in kat["programme"]:
        ordner = ordner_von(prog, kat)
        installiert = True
        if ordner and prog.get("installiert_wenn"):
            installiert = (ordner / prog["installiert_wenn"]).exists()
        if prog.get("eingerichtet_wenn"):
            installiert = pfad(prog["eingerichtet_wenn"]).exists()
        programme.append({
            "id": prog["id"],
            "name": prog["name"],
            "untertitel": prog.get("untertitel", ""),
            "beschreibung": prog.get("beschreibung", ""),
            "symbol": prog.get("symbol", "app"),
            "farben": prog.get("farben", ["#8e8e93", "#aeaeb2"]),
            "repo": prog["repo"],
            "ordner": str(ordner) if ordner else None,
            "hinterlegt": ordner is not None,
            # Ein eingerichteter Dienst (Wächter aus dem Installationspaket) läuft auch ohne Kopie.
            "nutzbar": ordner is not None or bool(prog.get("eingerichtet_wenn") and installiert),
            "installiert": installiert,
            "kann_installieren": bool(prog.get("installieren")),
            "laeuft": port_offen(prog["port"]) if prog.get("port") else None,
            "url": prog.get("url"),
            "url_text": prog.get("url_text"),
            "hintergrund": bool(prog.get("hintergrund")),
            "oeffnet_selbst": bool(prog.get("oeffnet_selbst")),
            "stand": stand(ordner) if ordner else None,
            "zugang": None if ordner else _ZUGANG.get(prog["repo"], "pruefe"),
            "erweiterung": erweiterung_status(prog["erweiterung"]) if prog.get("erweiterung") else None,
            **github(kat, prog["repo"]),
        })
    zugang = kat.get("zugang", {})
    return {
        "programme": programme,
        "ablage": str(ablage(kat)),
        "konto": kat.get("github_konto", ""),
        "zugang_email": zugang.get("email", ""),
        # Für die Zugangsanfrage: damit klar ist, von welchem Rechner sie kommt.
        "rechner": os.environ.get("COMPUTERNAME", ""),
        "windows_benutzer": os.environ.get("USERNAME", ""),
    }


# ---------------------------------------------------------------- Aktionen

def programm(pid: str) -> dict:
    for prog in katalog()["programme"]:
        if prog["id"] == pid:
            return prog
    raise KeyError(f"Unbekanntes Programm: {pid}")


def ausfuehren(befehl: list[str] | str, ordner: Path, fenster: bool, umgebung: dict | None = None) -> None:
    env = os.environ.copy()
    # Sonst findet cmd Skripte im Programmordner nicht (manche Umgebungen setzen das).
    env.pop("NoDefaultCurrentDirectoryInExePath", None)
    for k, v in (umgebung or {}).items():
        wert = v.replace("{ordner}", str(ordner))
        if Path(wert).exists():
            env[k] = str(Path(wert))
    if isinstance(befehl, str):
        # Befehlszeile: im eigenen Fenster, bei Fehler offen lassen.
        befehl = ["cmd", "/c", f"{befehl} && (echo. & echo Fertig. & timeout /t 5) || pause"]
    else:
        # Skripte immer mit vollem Pfad: "start.cmd" allein hält cmd für seinen Befehl "start".
        erstes = ordner / befehl[0]
        if erstes.is_file():
            befehl = [str(erstes), *befehl[1:]]
        if befehl[0].lower().endswith((".cmd", ".bat")):
            befehl = ["cmd", "/c", "call", *befehl]
        elif befehl[0].lower().endswith(".ps1"):
            befehl = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", *befehl]
    flags = NEUE_KONSOLE if fenster else LOSGELOEST
    subprocess.Popen(befehl, cwd=str(ordner), env=env, creationflags=flags, close_fds=True)


def git_pull(ordner: Path) -> dict:
    try:
        r = subprocess.run(["git", "-C", str(ordner), "pull", "--ff-only"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=120, creationflags=OHNE_FENSTER)
    except subprocess.TimeoutExpired:
        return {"ok": False, "meldung": "GitHub antwortet nicht (Zeitüberschreitung)."}
    text = (r.stdout + r.stderr).strip() or "(keine Ausgabe)"
    if r.returncode == 0:
        if "Already up to date" in text or "Bereits aktuell" in text:
            return {"ok": True, "meldung": "Schon auf dem neuesten Stand."}
        return {"ok": True, "meldung": "Aktualisiert. Läuft das Programm, bitte einmal neu starten."}
    return {"ok": False, "meldung": "Nicht aktualisiert:\n\n" + text}


def aktion(daten: dict) -> dict:
    was = daten.get("aktion")
    kat = katalog()
    if was == "ordner_ablage":
        ablage(kat).mkdir(parents=True, exist_ok=True)
        os.startfile(ablage(kat))
        return {"ok": True}
    if was == "zugang_pruefen":
        zugang_alle_pruefen()
        offen = [p["name"] for p in kat["programme"]
                 if not ordner_von(p, kat) and _ZUGANG.get(p["repo"]) != "ok"]
        if not offen:
            return {"ok": True, "meldung": "Zugang ist da. Die Programme lassen sich jetzt laden."}
        return {"ok": True, "meldung": "Noch kein Zugang zu: " + ", ".join(offen)}
    prog = programm(daten.get("id", ""))
    ordner = ordner_von(prog, kat)

    if was == "holen":
        if ordner:
            return {"ok": False, "meldung": f"Schon hinterlegt: {ordner}"}
        ziel = ablage(kat)
        ziel.mkdir(parents=True, exist_ok=True)
        url = github(kat, prog["repo"])["klonen"]
        # Eigenes Fenster, damit eine GitHub-Anmeldung sichtbar ist.
        subprocess.Popen(
            ["cmd", "/c", f"echo {prog['repo']} wird von GitHub geholt ... & git clone {url} {prog['repo']} "
                          f"&& (echo. & echo Fertig. & timeout /t 5) || pause"],
            cwd=str(ziel), creationflags=NEUE_KONSOLE,
        )
        return {"ok": True, "meldung": "Wird von GitHub geholt. Ein Fenster zeigt den Fortschritt."}

    if was == "erweiterung_laden":
        erw = prog.get("erweiterung")
        browser = BROWSER.get(daten.get("browser", ""))
        if not erw or not browser:
            return {"ok": False, "meldung": "Unbekannte Erweiterung oder unbekannter Browser."}
        ziel = pfad(erw["ordner"])
        if not (ziel / "manifest.json").exists():
            return {"ok": False, "meldung": "Die Erweiterung ist noch nicht eingerichtet. Erst den Wächter einrichten."}
        subprocess.run(["powershell", "-NoProfile", "-Command", "Set-Clipboard -Value $env:PORTAL_PFAD"],
                       env={**os.environ, "PORTAL_PFAD": str(ziel)}, creationflags=OHNE_FENSTER, timeout=15)
        _, _, exe, seite = browser
        subprocess.Popen(["cmd", "/c", "start", "", exe, seite], creationflags=OHNE_FENSTER)
        return {"ok": True, "ordner": str(ziel)}

    if was == "starten" and prog.get("port") and port_offen(prog["port"]):
        return {"ok": True, "laeuft_schon": True}

    if was == "starten" and not ordner and prog.get("starten_eingerichtet") and prog.get("eingerichtet_wenn") \
            and pfad(prog["eingerichtet_wenn"]).exists():
        befehl = [str(pfad(t)) if ("%" in t or "~" in t) else t for t in prog["starten_eingerichtet"]]
        if not Path(befehl[0]).exists():
            befehl[0] = "pythonw"
        subprocess.Popen(befehl, creationflags=LOSGELOEST, close_fds=True)
        return {"ok": True}

    if not ordner:
        return {"ok": False, "meldung": "Noch nicht hinterlegt. Erst „Laden“."}

    if was == "ordner":
        os.startfile(ordner)
        return {"ok": True}
    if was == "installieren":
        if not prog.get("installieren"):
            return {"ok": False, "meldung": "Für dieses Programm ist kein Installationsschritt hinterlegt."}
        ausfuehren(prog["installieren"], ordner, True, prog.get("umgebung"))
        return {"ok": True, "meldung": "Installation läuft im eigenen Fenster."}
    if was == "starten":
        ausfuehren(prog["starten"], ordner, bool(prog.get("fenster")), prog.get("umgebung"))
        return {"ok": True, "oeffnet_selbst": bool(prog.get("oeffnet_selbst"))}
    if was == "aktualisieren":
        return git_pull(ordner)
    return {"ok": False, "meldung": f"Unbekannte Aktion: {was}"}


# ---------------------------------------------------------------- HTTP

class Anfrage(BaseHTTPRequestHandler):
    server_version = "KanzleiPortal"

    def log_message(self, *args) -> None:  # pythonw hat kein stderr
        pass

    def _host_ok(self) -> bool:
        return self.headers.get("Host", "") in ERLAUBTE_HOSTS

    def _senden(self, code: int, inhalt: bytes, typ: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(inhalt)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(inhalt)

    def _json(self, daten: dict, code: int = 200) -> None:
        self._senden(code, json.dumps(daten, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self) -> None:
        if not self._host_ok():
            return self._senden(403, b"", "text/plain")
        try:
            if self.path in ("/", "/index.html"):
                self._senden(200, SEITE.read_bytes(), "text/html; charset=utf-8")
            elif self.path == "/api/uebersicht":
                self._json(uebersicht())
            elif self.path == "/api/kennung":
                self._json({"portal": True})
            else:
                self._senden(404, b"", "text/plain")
        except Exception:
            protokoll(traceback.format_exc())
            self._json({"ok": False, "meldung": "Interner Fehler, siehe portal.log"}, 500)

    def do_POST(self) -> None:
        # Eigener Header erzwingt bei fremden Webseiten einen CORS-Preflight, den wir nie erlauben.
        if not self._host_ok() or self.headers.get("X-Portal") != "1":
            return self._senden(403, b"", "text/plain")
        try:
            laenge = int(self.headers.get("Content-Length", "0"))
            daten = json.loads(self.rfile.read(laenge) or b"{}")
            if self.path == "/api/aktion":
                self._json(aktion(daten))
            elif self.path == "/api/beenden":
                self._json({"ok": True})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
            else:
                self._senden(404, b"", "text/plain")
        except KeyError as e:
            self._json({"ok": False, "meldung": str(e)}, 400)
        except Exception:
            protokoll(traceback.format_exc())
            self._json({"ok": False, "meldung": "Interner Fehler, siehe portal.log"}, 500)


def laeuft_schon() -> bool:
    try:
        with urlopen(f"http://127.0.0.1:{PORT}/api/kennung", timeout=1) as r:
            return json.load(r).get("portal") is True
    except Exception:
        return False


def main() -> None:
    adresse = f"http://127.0.0.1:{PORT}/"
    if laeuft_schon():
        webbrowser.open(adresse)
        return
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Anfrage)
    except OSError:
        protokoll(f"Port {PORT} ist von einem anderen Programm belegt.")
        sys.exit(1)
    zugang_im_hintergrund()
    if "--ohne-browser" not in sys.argv:
        threading.Timer(0.4, webbrowser.open, args=[adresse]).start()
    protokoll("Portal gestartet")
    server.serve_forever()


if __name__ == "__main__":
    main()
