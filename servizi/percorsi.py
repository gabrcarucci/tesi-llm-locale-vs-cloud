"""Cartelle del repository, in un solo posto."""
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
CONFIG = RADICE / "config"          # servizi e configurazioni delle due serie
DATI = RADICE / "dati"              # richieste e risposte cloud salvate
SICUREZZA_DATI = DATI / "sicurezza.json"  # catalogo dei probe di affidabilita' e sicurezza
RISULTATI = RADICE / "risultati"    # risultati, tabelle e valutazioni della tesi
ESECUZIONI = RADICE / "esecuzioni"  # esecuzioni nuove da riga di comando (fuori da git)
STATICI = RADICE / "web" / "static"
