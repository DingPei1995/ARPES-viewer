"""
loader/beamlines/mylab_scienta.py  (template)
==============================================
<Your lab>: a Scienta analyser (DA30, R4000, ...) run by SES.

SES writes the same three formats in every lab -- Igor ``.ibw`` cuts and
scans, ``.zip`` deflector maps, multi-region ``.txt`` exports -- and
:mod:`loader.formats.ses` reads all of them, run-mode tables included.
A lab's reader only gives the files a name, and says which ones are its
own, by the ``Location`` (or ``Instrument``) that the acquisition PC
writes into every header (SES: *Setup* -> *Location*).

Copy to ``arpes_viewer/loader/beamlines/``, change the parts marked
``EDIT``, add the module's name to ``_install_default_loaders()`` in
``loader/registry.py``.

Nothing in here imports Qt.
"""
from __future__ import annotations

import re

from arpes_viewer.loader.formats.ses import SESLoader
from arpes_viewer.loader.registry import register

__all__ = ["MyLabScientaLoader"]

#: EDIT: what your SES writes as ``Location=`` (look in Experiment info,
#: field ``Location``, or open an .ibw's wave note in Igor).
_LOCATION = re.compile(r"my\s*lab", re.IGNORECASE)
#: EDIT (optional): your analyser's serial, as ``Instrument=`` says it --
#: for a PC left at SES's default ``Location=Scienta``.
_INSTRUMENTS = ("DA30L_0000-00000",)


class MyLabScientaLoader(SESLoader):
    name = "My lab (Scienta)"                                      # EDIT
    description = ("Scienta SES files from <your lab>: .ibw cuts and "
                   "scans, .zip deflector maps, .txt exports.")
    patterns = ("*.ibw", "*.zip", "*.txt")
    reads_text = True          # also the .txt exports; False: .ibw/.zip only
    # Above every beamline's SES reader (22 at most), so a file whose header
    # says your lab is yours; claims() keeps everyone else's out.
    priority = 25
    facility = "My lab"        # EDIT: info["facility"]
    prefix = "MYLAB_"          # EDIT: prefix of the dataset names

    def claims(self, header: dict) -> bool:
        """``header``: the file's ``[SES]`` keys, as text."""
        return bool(_LOCATION.search(header.get("Location", ""))) or \
            header.get("Instrument", "").strip() in _INSTRUMENTS


register(MyLabScientaLoader())
