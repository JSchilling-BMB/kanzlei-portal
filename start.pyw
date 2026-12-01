"""Doppelklick startet das Kanzlei-Portal und öffnet es im Browser, ohne Konsolenfenster."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from portal.server import main

main()
