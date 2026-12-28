"""Копирование штампованной McFormat из донора в целевой DWG через COM."""
from __future__ import annotations

from pathlib import Path

import pythoncom
import win32com.client


def _doc(app, path: str):
    full = str(Path(path).resolve()).lower()
    for i in range(app.Documents.Count):
        doc = app.Documents.Item(i)
        name = str(doc.FullName or "")
        if name.lower() == full:
            return doc
    return app.Documents.Open(str(Path(path).resolve()))


def _format(doc):
    space = doc.ModelSpace
    for i in range(space.Count):
        ent = space.Item(i)
        if "Format" in str(ent.ObjectName):
            return ent
    raise RuntimeError("в документе нет McFormat: " + str(doc.FullName))


def activate_doc(path: str):
    """Делает документ активным. Копирование штампа открывает донор и может снять активность."""
    pythoncom.CoInitialize()
    app = win32com.client.GetActiveObject("nanoCADx64.Application.26.0")
    doc = _doc(app, path)
    doc.Activate()
    return doc


def place_stamp(target_path: str, donor_path: str, x: float, y: float = 0.0) -> int:
    """Копирует форматку донора в target и сдвигает на (x, y). Возвращает десятичный handle."""
    pythoncom.CoInitialize()
    app = win32com.client.GetActiveObject("nanoCADx64.Application.26.0")
    target = _doc(app, target_path)
    donor = _doc(app, donor_path)
    src = _format(donor)
    objs = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_DISPATCH, [src])
    copied = donor.CopyObjects(objs, target.ModelSpace)
    raw = copied[0][0] if isinstance(copied, tuple) else copied[0]
    ent = win32com.client.Dispatch(raw.QueryInterface(pythoncom.IID_IDispatch))
    if x or y:
        ent.Move((0.0, 0.0, 0.0), (float(x), float(y), 0.0))
    target.Activate()
    return int(str(ent.Handle), 16)
