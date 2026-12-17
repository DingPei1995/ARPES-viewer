"""
loader/beamlines/mylab_generic.py  (template)
==============================================
<Your lab>: <instrument> files, written by <software>.

A template for a lab whose files are neither Scienta SES nor MBS: copy it
to ``arpes_viewer/loader/beamlines/``, rename it, and change the parts
marked ``EDIT``. It reads an invented HDF5 layout, simple on purpose:

    /spectrum     (angle, energy)            -> a cut
                  (deflector, angle, energy) -> a map
    /angle        the analyser's slit angles (deg)
    /energy       kinetic energies (eV)
    /deflector    the deflector angles (deg), a map only
    attributes of the file root: hv, work_function, temperature, sample

What a reader has to do is always the same three things: say whether a
file is yours (``can_open``), list what is in it (``list_entries``), and
return an ``NxsScan`` (``load``). Everything after that -- the Loader
window, the axis options, the trimming of a stopped scan, the viewers,
saving, the AI agent -- is the program's, and needs no change.

Nothing in here imports Qt.
"""
from __future__ import annotations

import os

import h5py
import numpy as np

from arpes_viewer.loader.registry import Loader, register
from arpes_viewer.loader.scan import NxsScan

__all__ = ["MyLabLoader", "load_mylab"]

#: EDIT: something every file of yours has and nobody else's does -- a
#: dataset path, an attribute, a header word.
SIGNATURE = "spectrum"


def _attr(f, key, default=None):
    """A root attribute as a plain number or text (h5py gives numpy
    scalars and bytes)."""
    value = f.attrs.get(key, default)
    if isinstance(value, bytes):
        value = value.decode("utf-8", "replace")
    if isinstance(value, np.generic):
        value = value.item()
    return value


def load_mylab(path: str) -> NxsScan:
    """Read one file as a ``cut`` or a ``map``."""
    with h5py.File(path, "r") as f:
        spectrum = np.asarray(f["spectrum"], dtype=np.float32)   # EDIT
        angle = np.asarray(f["angle"], dtype=float)
        energy = np.asarray(f["energy"], dtype=float)
        deflector = (np.asarray(f["deflector"], dtype=float)
                     if "deflector" in f else None)
        # Metadata: anything in ``info`` shows in Experiment info and is
        # saved with every result. The names below are the ones the
        # program's tools look for (k conversion, core levels, kz).
        info = {
            "facility": "My lab",                                 # EDIT
            "title": _attr(f, "sample") or os.path.basename(path),
            "photon_energy_eV": _attr(f, "hv"),
            "work_function_eV": _attr(f, "work_function", 4.5),
            "SampleTemperature_K": _attr(f, "temperature"),
            "energy_reference": "kinetic",
        }
    info = {k: v for k, v in info.items() if v is not None}

    if spectrum.ndim == 2:
        # A cut: value[angle, energy]; x = angle, y = energy.
        scan = NxsScan(kind="cut")
        scan.x, scan.y = angle, energy
        scan.value = spectrum
        scan.labels = {"x": "Angle (deg)", "y": "Kinetic energy (eV)"}
    elif spectrum.ndim == 3 and deflector is not None:
        # A map: value[deflector, angle, energy]; x, k, z in that order.
        scan = NxsScan(kind="map")
        scan.x, scan.k, scan.z = deflector, angle, energy
        scan.y = scan.k
        scan.value = spectrum
        scan.labels = {"x": "Deflector angle (deg)", "k": "Angle (deg)",
                       "z": "Kinetic energy (eV)"}
        # What the first axis is: "angle" lets the k conversion run;
        # "photon_energy", "temperature", ... (registry.AXIS_ROLES) do not.
        info["axis0.role"] = "angle"
    else:
        raise ValueError(f"{os.path.basename(path)}: a {spectrum.ndim}-D "
                         f"spectrum is not a cut or a map")
    scan.info.update(info)
    return scan


class MyLabLoader(Loader):
    name = "My lab (HDF5)"                                         # EDIT
    description = ("Cuts and deflector maps from <your lab>'s "
                   "<instrument>, as HDF5 files.")
    patterns = ("*.h5", "*.hdf5")                                  # EDIT
    # Detection order, highest first: the program's own files are 100,
    # the beamlines 10-22. Above them only if can_open is strict.
    priority = 30

    def can_open(self, path: str) -> bool:
        """Cheap and strict: open, look, close. Never raise."""
        if not path.lower().endswith((".h5", ".hdf5")):
            return False
        try:
            with h5py.File(path, "r") as f:
                return SIGNATURE in f and "energy" in f and "angle" in f
        except Exception:
            return False

    def list_entries(self, path: str) -> list:
        """One dict per dataset in the file -- here, one per file. Read
        the shape only, never the data: this runs for every file the user
        picks, before anything is opened."""
        try:
            with h5py.File(path, "r") as f:
                ndim = f["spectrum"].ndim
                title = _attr(f, "sample")
        except Exception:
            return []
        return [{
            "entry": "spectrum",
            "kind": "Cut" if ndim == 2 else "Map",
            "name": os.path.splitext(os.path.basename(path))[0],
            "title": title,
            "start_time": None,
        }]

    def load(self, path: str, entry: str = None, progress=None):
        return load_mylab(path)


register(MyLabLoader())
