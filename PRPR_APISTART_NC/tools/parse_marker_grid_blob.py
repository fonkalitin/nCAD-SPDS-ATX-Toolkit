# Parse the packed attribute grid already dumped from the open SPDS dialog.
import pathlib
import re

blob = pathlib.Path(__file__).resolve().parents[2] / "runtime" / "marker_grid_blob.bin"
b = blob.read_bytes()


def read_string(pos):
    """Return (text, kind, next_pos) or None. kind is 'A' or 'U'."""
    if pos + 4 >= len(b) or b[pos] != 0x09:
        return None
    width = b[pos + 1]
    if width == 0x02:
        sz = b[pos + 2]
        payload_at = pos + 3
    elif width == 0x03 and pos + 5 < len(b):
        sz = b[pos + 2] | (b[pos + 3] << 8)
        payload_at = pos + 4
    else:
        return None
    if sz < 3 or payload_at + sz > len(b):
        return None
    payload = b[payload_at : payload_at + sz]
    kind_b = payload[0]
    len_code = payload[1]
    if kind_b not in (0xEE, 0xDD):
        return None
    if len_code == 0x02:
        n = payload[2]
        data_at = 3
    elif len_code == 0x03 and len(payload) >= 4:
        n = payload[2] | (payload[3] << 8)
        data_at = 4
    else:
        return None
    nbytes = n if kind_b == 0xEE else n * 2
    if data_at + nbytes > len(payload):
        return None
    raw = payload[data_at : data_at + nbytes]
    text = raw.decode("latin1" if kind_b == 0xEE else "utf-16-le", errors="replace")
    return text, ("A" if kind_b == 0xEE else "U"), payload_at + sz


strings = []
pos = 0
while pos < len(b) - 4:
    got = read_string(pos)
    if got:
        text, kind, nxt = got
        strings.append((pos, kind, text))
        pos = nxt
    else:
        pos += 1

ident = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def is_name(idx):
    _, kind, s = strings[idx]
    if kind != "A" or not ident.match(s) or not (1 < len(s) <= 64):
        return False
    if idx + 1 >= len(strings):
        return False
    nk, ns = strings[idx + 1][1], strings[idx + 1][2]
    if nk == "U":
        return True
    return ns.startswith("AutoCalc") or ns.startswith("Custom") or ns.startswith("*")


rows = []
i = 0
while i < len(strings):
    if not is_name(i):
        i += 1
        continue
    name = strings[i][2]
    desc = strings[i + 1][2]
    parts = []
    j = i + 2
    while j < len(strings) and not is_name(j):
        parts.append(strings[j][2])
        j += 1
    formulas = [p for p in parts if "{" in p or p.startswith("iff")]
    plain = [p for p in parts if p not in formulas]
    value = formulas[-1] if formulas else (plain[-1] if plain else "")
    extra = " | ".join(p for p in parts if p != value)
    rows.append((name, desc, value, extra))
    i = j

out = pathlib.Path(r"<локальный путь>\source\repos\nCAD_Base\PRPR_APISTART_NC\dist\marker_grid_rows.tsv")
lines = ["name\tdescription\tvalue\textra"]
for row in rows:
    lines.append("\t".join(row))
out.write_text("\n".join(lines) + "\n", encoding="utf-8")

log = pathlib.Path(r"<локальный путь>\source\repos\nCAD_Base\PRPR_APISTART_NC\dist\marker_grid_strings.txt")
log.write_text(
    "\n".join(f"{n:03d} {p:06X} {k} {s.replace(chr(10), ' ')[:400]}" for n, (p, k, s) in enumerate(strings))
    + "\n",
    encoding="utf-8",
)
print("strings", len(strings), "rows", len(rows))
print("names", ", ".join(r[0] for r in rows))
