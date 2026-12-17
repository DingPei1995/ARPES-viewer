"""
loader/beamlines/mylab_mbs.py  (template)
==========================================
<Your lab>: an MBS A-1 analyser (MBS A1Soft), with a helium lamp.

``.krx`` (binary) and ``.txt`` (its text export) are read by
:mod:`loader.beamlines.cassiopee_spin` -- cuts, deflector maps and spin
EDCs, told apart by the header. MBS files record no photon energy, so a
lab reader's real job is to add what the lab knows: the lamp's line,
the work function, the lab's name.

Copy to ``arpes_viewer/loader/beamlines/``, change the parts marked
``EDIT``, add the module's name to ``_install_default_loaders()`` in
``loader/registry.py``.

Nothing in here imports Qt.
"""
from __future__ import annotations

from arpes_viewer.loader.beamlines.cassiopee_spin import (
    CassiopeeSpinLoader, load_mbs, read_krx, read_mbs_text)
from arpes_viewer.loader.registry import register

__all__ = ["MyLabMBSLoader"]

PHOTON_ENERGY_EV = 21.2182     # EDIT: He I alpha; He II alpha is 40.8133
WORK_FUNCTION_EV = 4.35        # EDIT: your analyser's, from a gold E_F


def _header(path: str) -> dict:
    """The first image's header, as ``key: text``."""
    frames = read_krx(path) if path.lower().endswith(".krx") \
        else read_mbs_text(path)
    return frames[0][0]


class MyLabMBSLoader(CassiopeeSpinLoader):
    name = "My lab (MBS)"                                          # EDIT
    description = ("MBS A-1 files from <your lab>: .krx or .txt cuts and "
                   "deflector maps, He lamp.")
    patterns = ("*.krx", "*.txt")
    # Above CASSIOPEE's MBS reader (21): an MBS file is taken by this one
    # first -- if claims() says it is yours.
    priority = 25

    def claims(self, header: dict) -> bool:
        """EDIT: which MBS files are yours. MBS writes no location; use a
        field your set-up always fills in its own way -- the software
        version, a lens mode, a region-name habit. ``return True`` takes
        every MBS file (fine if CASSIOPEE's never reach your computer)."""
        return header.get("MBS A1Soft", "").startswith("LV 2016")

    def can_open(self, path: str) -> bool:
        if not super().can_open(path):        # is it an MBS file at all?
            return False
        try:
            return self.claims(_header(path))
        except Exception:
            return False

    def load(self, path: str, entry: str = None, progress=None):
        scan = load_mbs(path, progress=progress)
        # What the lab knows and the file does not. The names are the
        # ones the k conversion, the core-level check and the Fermi tools
        # read. The energy axis stays kinetic: the Fermi edge fit refers
        # it to E_F from the data.
        scan.info.update({
            "facility": "My lab",                                  # EDIT
            "photon_energy_eV": PHOTON_ENERGY_EV,
            "work_function_eV": WORK_FUNCTION_EV,
            "light_source": "He I alpha",                          # EDIT
        })
        return scan


register(MyLabMBSLoader())
