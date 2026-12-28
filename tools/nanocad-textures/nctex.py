"""Материалы с фото-текстурой в активном чертеже nanoCAD через команду NCTEX.

    from nctex import Job
    job = Job()
    job.material("Кирпич", r"...\\brick.jpg", 2000)        # плитка 2 м, проекция box
    job.layer("Жилые", "Кирпич")
    job.entity(handle, "Кирпич")
    print(job.run(doc))
"""
import re
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
VER = re.search(r"<TexVer>(\w+)</TexVer>", (HERE / "NcTextures.csproj").read_text(encoding="utf-8"))[1]
DLL = HERE / "dist" / f"NcTextures{VER}.dll"
CMD = f"NCTEX{VER}"


class Job:
    def __init__(self):
        self.lines = []

    def material(self, name, image, tile_x, tile_y=None, tile_z=None, projection="box"):
        tile_y = tile_y or tile_x
        tile_z = tile_z or tile_y
        self.lines.append("\t".join(["MAT", name, str(Path(image).resolve()),
                                     f"{tile_x:g}", f"{tile_y:g}", f"{tile_z:g}", projection]))

    def layer(self, layer, material):
        self.lines.append(f"LAYER\t{layer}\t{material}")

    def entity(self, handle, material):
        self.lines.append(f"ENT\t{handle}\t{material}")

    def dump(self, material):
        self.lines.append(f"DUMP\t{material}")

    def visual_style(self, name):
        self.lines.append(f"VSTYLE\t{name}")

    def run(self, doc, path=None, timeout=120):
        path = Path(path or HERE / "last.job").resolve()
        out = Path(str(path) + ".out")
        path.write_text("\n".join([f"DOC\t{doc.Name}"] + self.lines) + "\n", encoding="utf-8")
        out.unlink(missing_ok=True)
        netload(doc)
        doc.SendCommand(f'{CMD}\n"{path}"\n')
        end = time.time() + timeout
        while not out.exists():
            if time.time() > end:
                raise TimeoutError(f"NCTEX не ответил: {out}")
            time.sleep(0.3)
        time.sleep(0.2)
        report = out.read_text(encoding="utf-8")
        if "ERROR" in report:
            raise RuntimeError(report)
        return report


def netload(doc):
    filedia = doc.GetVariable("FILEDIA")
    doc.SetVariable("FILEDIA", 0)
    try:
        doc.SendCommand(f'_NETLOAD\n"{DLL}"\n')
    finally:
        doc.SetVariable("FILEDIA", filedia)
