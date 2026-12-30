"""Product activity panel for the nanoCAD MCP gateway."""
import ctypes
import json
from pathlib import Path
import socket
import time
import tkinter as tk
from tkinter import ttk
import traceback
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
LOG = ROOT / "runtime/activity/events.jsonl"
ERROR_LOG = ROOT / "runtime/activity/ui-error.log"

BG = "#0b0d11"
SURFACE = "#141922"
SURFACE2 = "#1b2330"
SURFACE3 = "#222c3b"
FG = "#f4f7fb"
MUTED = "#8b97a8"
ACCENT = "#6aa8ff"
ACCENT_DIM = "#1a314d"
OK = "#3dcf8e"
OK_DIM = "#143024"
ERR = "#f07178"
WARN = "#e6b450"
WARN_DIM = "#3a2e16"
LINE = "#2a3444"
INK = "#071018"

WRITE_MARKS = (
    "create", "modify", "delete", "set", "save", "move", "copy", "insert",
    "book.build", "native", "erase", "write", "apply", "rebuild", "restore",
    "mcdi.import", "mcdi.export",
)
HISTORY_BYTES = 1_500_000
HISTORY_ROWS = 280
PLACEHOLDER = "Поиск по журналу"


def describe_tool(name):
    key = name.split("__", 1)[-1].removeprefix("nanocad.").removeprefix("spds.")
    labels = {
        "get_status": "Проверка состояния nanoCAD",
        "get_document": "Чтение чертежа",
        "query_objects": "Поиск объектов",
        "inspect_objects": "Изучение объектов",
        "create_entities": "Создание объектов",
        "modify_entities": "Изменение объектов",
        "get_guidance": "Просмотр доступных операций",
        "create_line": "Создание линии",
        "create_circle": "Создание окружности",
        "get_entity": "Чтение объекта",
        "drawing.object.params": "Чтение параметров СПДС",
        "drawing.object.param.set": "Изменение параметра СПДС",
        "marker.logic": "Чтение логики маркера",
        "table.inspect": "Проверка таблицы СПДС",
        "drawing.table.create": "Создание таблицы СПДС",
        "drawing.table.report.rebuild": "Пересчёт отчёта СПДС",
        "drawing.format.create": "Создание форматки СПДС",
        "native": "Объекты и отчёты СПДС из БД",
        "book.build": "Сборка книги СВП",
        "sheets.list": "Список листов СВП",
        "scheme.preview": "Просмотр схемы СВП",
        "status": "Состояние шлюза",
        "snapshot.catalog": "Каталог JSON-снимков БД СПДС",
        "snapshot.inspect": "Чтение JSON-снимка БД СПДС",
        "snapshot.validate": "Проверка JSON-снимка БД СПДС",
        "snapshot.export": "Экспорт JSON-снимка БД СПДС",
        "snapshot.restore": "Восстановление JSON-снимка БД СПДС",
        "mcdi.import": "Импорт MCDI в БД СПДС",
        "mcdi.export": "Экспорт MCDI из БД СПДС",
    }
    if key in labels:
        return labels[key]
    actions = {
        "create": "Создание", "get": "Чтение", "list": "Просмотр списка",
        "delete": "Удаление", "edit": "Редактирование", "set": "Настройка",
        "move": "Перемещение", "copy": "Копирование", "rotate": "Поворот",
        "insert": "Вставка", "export": "Экспорт", "import": "Импорт",
        "open": "Открытие", "save": "Сохранение", "inspect": "Проверка",
        "analyze": "Анализ", "modify": "Изменение", "trim": "Обрезка",
    }
    subjects = {
        "line": "линия", "circle": "окружность", "arc": "дуга", "text": "текст",
        "table": "таблица", "leader": "выноска", "layer": "слой", "block": "блок",
        "entity": "объект", "entities": "объекты", "dimension": "размер",
        "solid": "тело", "document": "чертёж", "hatch": "штриховка",
        "roughness": "шероховатость", "tolerance": "допуск", "marker": "маркер",
        "geometry": "геометрия", "parameter": "параметр", "objects": "объекты",
        "structure": "структура", "selection": "выборка", "constraints": "ограничения",
    }
    parts = key.replace(".", "_").split("_")
    action = actions.get(parts[0], "Операция")
    topic = " · ".join(subjects[x] for x in parts[1:] if x in subjects)
    return action + (" · " + topic if topic else " с чертежом")


def tool_kind(name):
    key = name.split("__", 1)[-1].lower()
    if any(mark in key for mark in WRITE_MARKS):
        return "write"
    return "read"


def backend_of(name):
    return name.split("__", 1)[0] if "__" in name else "mcp"


def port_open(port):
    sock = socket.socket()
    sock.settimeout(0.25)
    try:
        sock.connect(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        sock.close()


def http_ok(url):
    try:
        with urlopen(Request(url, method="GET"), timeout=0.4) as resp:
            return 200 <= resp.status < 300
    except Exception:
        return False


def read_tail_events(path, max_bytes=HISTORY_BYTES):
    """Read recent complete JSONL events and the file offset after them."""
    path = Path(path)
    if not path.exists():
        return [], 0
    size = path.stat().st_size
    with path.open("rb") as stream:
        if size > max_bytes:
            stream.seek(size - max_bytes)
            stream.readline()
        payload = stream.read()
        offset = stream.tell()
    events = []
    for raw in payload.splitlines():
        if not raw.strip():
            continue
        try:
            events.append(json.loads(raw.decode("utf-8")))
        except (ValueError, UnicodeDecodeError):
            continue
    return events, offset


def row_from_event(event):
    tool = event.get("tool", "")
    kind = event.get("event")
    if kind == "call":
        write = tool_kind(tool) == "write"
        return {
            "time": time.strftime("%H:%M:%S", time.localtime(event.get("time", time.time()))),
            "badge": "ЗАПИСЬ" if write else "ВЫЗОВ",
            "tag": "write" if write else "call",
            "tool": tool,
            "human": describe_tool(tool),
            "status": "call",
            "kind": "write" if write else "read",
            "duration": None,
            "error": False,
        }
    if kind == "finish":
        error = bool(event.get("error", False))
        return {
            "time": time.strftime("%H:%M:%S", time.localtime(event.get("time", time.time()))),
            "badge": "ОШИБКА" if error else "ГОТОВО",
            "tag": "error" if error else "ok",
            "tool": tool,
            "human": describe_tool(tool),
            "status": "error" if error else "ok",
            "kind": tool_kind(tool),
            "duration": event.get("duration", 0),
            "error": error,
        }
    return None


def _write_error(text):
    try:
        ERROR_LOG.parent.mkdir(parents=True, exist_ok=True)
        ERROR_LOG.write_text(text, encoding="utf-8")
    except OSError:
        pass


def _prepare_windows():
    if __import__("os").name != "nt":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def _dark_titlebar(root):
    if __import__("os").name != "nt":
        return
    try:
        root.update_idletasks()
        hwnd = ctypes.windll.user32.FindWindowW(None, root.title())
        if not hwnd:
            frame = root.wm_frame()
            hwnd = int(frame, 16) if frame else ctypes.windll.user32.GetParent(root.winfo_id())
        value = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd, 20, ctypes.byref(value), ctypes.sizeof(value)
        )
        ctypes.windll.user32.SetWindowPos(
            hwnd, 0, 0, 0, 0, 0,
            0x0001 | 0x0002 | 0x0004 | 0x0020,  # NOSIZE | NOMOVE | NOZORDER | FRAMECHANGED
        )
        caption = ctypes.c_int(0x00110D0B)  # COLORREF of BG
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption), ctypes.sizeof(caption))
        text = ctypes.c_int(0x00FBF7F4)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 36, ctypes.byref(text), ctypes.sizeof(text))
    except Exception:
        pass


class SlimScroll(tk.Canvas):
    def __init__(self, parent, command):
        super().__init__(parent, width=10, bg=SURFACE, highlightthickness=0, bd=0)
        self.command = command
        self.first = 0.0
        self.last = 1.0
        self.thumb = self.create_rectangle(2, 0, 8, 36, fill="#3a4a60", outline="", width=0)
        self.bind("<Configure>", lambda _e: self._draw())
        self.bind("<Button-1>", self._jump)
        self.bind("<B1-Motion>", self._jump)
        self.bind("<Enter>", lambda _e: self.itemconfigure(self.thumb, fill="#51627a"))
        self.bind("<Leave>", lambda _e: self.itemconfigure(self.thumb, fill="#3a4a60"))

    def set(self, first, last):
        self.first = float(first)
        self.last = float(last)
        self._draw()

    def _draw(self):
        height = max(self.winfo_height(), 1)
        top = self.first * height
        bottom = max(self.last * height, top + 28)
        if bottom > height:
            shift = bottom - height
            top = max(0, top - shift)
            bottom = height
        self.coords(self.thumb, 2, top + 2, 8, bottom - 2)

    def _jump(self, event):
        height = max(self.winfo_height(), 1)
        span = max(self.last - self.first, 0.05)
        target = (event.y / height) - span / 2
        self.command("moveto", max(0.0, min(1.0, target)))


def main():
    mutex = None
    if __import__("os").name == "nt":
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateMutexW.restype = ctypes.c_void_p
        mutex = kernel.CreateMutexW(None, False, "Local\\NanoCadCombineActivity")
        if ctypes.get_last_error() == 183:
            return

    _prepare_windows()
    root = tk.Tk()
    root.title("nanoCAD MCP")
    root.geometry("980x820")
    root.minsize(520, 560)
    root.configure(bg=BG)
    try:
        root.iconbitmap(default="")
    except tk.TclError:
        pass

    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(
        "Activity.Horizontal.TProgressbar",
        background=ACCENT, troughcolor=SURFACE2, bordercolor=SURFACE2,
        lightcolor=ACCENT, darkcolor=ACCENT, thickness=4,
    )
    style.configure(
        "Log.Vertical.TScrollbar",
        background=SURFACE3, troughcolor=SURFACE, bordercolor=SURFACE,
        arrowcolor=SURFACE, relief="flat", width=10, arrowsize=0,
    )
    style.map("Log.Vertical.TScrollbar", background=[("active", "#3a4a60")])

    def label(parent, text, size, color, bg=BG, bold=False, anchor="w"):
        return tk.Label(
            parent, text=text, bg=bg, fg=color, anchor=anchor,
            font=("Segoe UI", size, "bold" if bold else "normal"),
        )

    def action_button(parent, text, command, accent=False):
        bg = ACCENT if accent else SURFACE2
        fg = INK if accent else FG
        btn = tk.Button(
            parent, text=text, command=command, bg=bg, fg=fg,
            activebackground="#86b8ff" if accent else SURFACE3,
            activeforeground=INK if accent else FG,
            relief="flat", bd=0, padx=12, pady=6, cursor="hand2",
            font=("Segoe UI", 9), highlightthickness=0,
        )
        btn.bind("<Enter>", lambda _e, b=btn, a=accent: b.configure(bg="#86b8ff" if a else SURFACE3))
        btn.bind("<Leave>", lambda _e, b=btn, a=accent: b.configure(bg=ACCENT if a else SURFACE2))
        return btn

    shell = tk.Frame(root, bg=BG)
    shell.pack(fill="both", expand=True, padx=22, pady=18)

    head = tk.Frame(shell, bg=BG)
    head.pack(fill="x")
    brand = tk.Frame(head, bg=BG)
    brand.pack(side="left")
    mark = tk.Canvas(brand, width=32, height=32, bg=BG, highlightthickness=0)
    mark.pack(side="left", padx=(0, 12))
    mark.create_oval(1, 1, 31, 31, fill=ACCENT, outline="")
    mark.create_text(16, 16, text="N", fill=INK, font=("Segoe UI", 12, "bold"))
    titles = tk.Frame(brand, bg=BG)
    titles.pack(side="left")
    label(titles, "nanoCAD MCP", 17, FG, bold=True).pack(anchor="w")
    label(titles, "Панель вызовов шлюза", 9, MUTED).pack(anchor="w")
    state = tk.Label(
        head, text="  Ожидание  ", bg=SURFACE2, fg=MUTED,
        font=("Segoe UI", 9, "bold"), padx=10, pady=5,
    )
    state.pack(side="right")

    ports = tk.Frame(shell, bg=SURFACE, highlightbackground=LINE, highlightthickness=1)
    ports.pack(fill="x", pady=(16, 12))
    chips = {}
    for index, (key, title, hint) in enumerate((
        ("gw", "Шлюз", "8765"),
        ("api", "СПДС API", "8734"),
        ("cad", "CAD-мост", "5080"),
    )):
        if index:
            tk.Frame(ports, bg=LINE, width=1).pack(side="left", fill="y", pady=10)
        cell = tk.Frame(ports, bg=SURFACE)
        cell.pack(side="left", fill="x", expand=True, padx=14, pady=10)
        top = tk.Frame(cell, bg=SURFACE)
        top.pack(anchor="w")
        dot = tk.Label(top, text="●", bg=SURFACE, fg=MUTED, font=("Segoe UI", 9))
        dot.pack(side="left")
        label(top, title, 9, MUTED, SURFACE, True).pack(side="left", padx=(6, 0))
        value = label(cell, "проверка", 12, FG, SURFACE, True)
        value.pack(anchor="w", pady=(2, 0))
        label(cell, "порт " + hint, 8, MUTED, SURFACE).pack(anchor="w")
        chips[key] = (dot, value)

    live = tk.Frame(shell, bg=SURFACE, highlightbackground=LINE, highlightthickness=1)
    live.pack(fill="x", pady=(0, 12))
    live_top = tk.Frame(live, bg=SURFACE)
    live_top.pack(fill="x", padx=16, pady=(10, 0))
    label(live_top, "СЕЙЧАС", 8, MUTED, SURFACE, True).pack(side="left")
    live_badge = tk.Label(
        live_top, text="ПРОСТОЙ", bg=SURFACE2, fg=MUTED,
        font=("Segoe UI", 8, "bold"), padx=8, pady=2,
    )
    live_badge.pack(side="right")
    current = label(live, "Ожидание шлюза", 14, FG, SURFACE, True)
    current.pack(fill="x", padx=16, pady=(4, 0))
    current_tool = label(live, "Инструмент появится при первом вызове", 9, ACCENT, SURFACE)
    current_tool.pack(fill="x", padx=16)
    timer = label(live, "", 9, MUTED, SURFACE)
    timer.pack(fill="x", padx=16, pady=(1, 10))
    bar = ttk.Progressbar(live, style="Activity.Horizontal.TProgressbar", mode="indeterminate")

    journal = tk.Frame(shell, bg=BG)
    journal.pack(fill="x", pady=(0, 8))
    label(journal, "Журнал", 11, FG, bold=True).pack(side="left")
    stats = label(journal, "0 вызовов", 9, MUTED, anchor="e")
    stats.pack(side="right")

    def layout_journal(_event=None):
        width = journal.winfo_width()
        if width > 1:
            stats.configure(wraplength=max(140, width - 90))

    journal.bind("<Configure>", layout_journal)

    filters = tk.Frame(shell, bg=BG)
    filters.pack(fill="x", pady=(0, 8))
    filter_mode = tk.StringVar(value="all")
    filter_btns = {}

    filters.columnconfigure(3, weight=1)
    search_wrap = tk.Frame(filters, bg=SURFACE2, highlightbackground=LINE, highlightthickness=1)
    search_wrap.grid(row=0, column=3, sticky="e")
    search = tk.Entry(
        search_wrap, bg=SURFACE2, fg=MUTED, insertbackground=FG, relief="flat",
        font=("Segoe UI", 9), width=24,
    )
    search.pack(padx=10, pady=6, fill="x", expand=True)
    search.insert(0, PLACEHOLDER)

    footer = tk.Frame(shell, bg=BG)
    footer.pack(side="bottom", fill="x", pady=(12, 0))

    log_wrap = tk.Frame(shell, bg=SURFACE, highlightbackground=LINE, highlightthickness=1)
    log_wrap.pack(fill="both", expand=True)
    log = tk.Text(
        log_wrap, bg=SURFACE, fg=FG, insertbackground=FG, relief="flat", borderwidth=0,
        font=("Segoe UI", 10), wrap="word", state="disabled", padx=14, pady=10, height=12,
        spacing1=3, spacing3=3, highlightthickness=0,
    )
    scroll = SlimScroll(log_wrap, command=log.yview)
    scroll.pack(side="right", fill="y")
    log.configure(yscrollcommand=scroll.set)
    log.pack(side="left", fill="both", expand=True)
    log.tag_configure("time", foreground=MUTED, font=("Consolas", 9))
    log.tag_configure("tool", foreground=FG, font=("Consolas", 9))
    log.tag_configure("human", foreground=MUTED, font=("Segoe UI", 9))
    log.tag_configure("call", foreground=ACCENT, font=("Segoe UI", 8, "bold"))
    log.tag_configure("write", foreground=WARN, font=("Segoe UI", 8, "bold"))
    log.tag_configure("ok", foreground=OK, font=("Segoe UI", 8, "bold"))
    log.tag_configure("error", foreground=ERR, font=("Segoe UI", 8, "bold"))
    log.tag_configure("muted", foreground=MUTED, font=("Segoe UI", 10))
    log.tag_configure("rule", foreground=LINE)

    offset = 0
    online = {}
    busy = False
    active = {}
    last_ports = 0
    follow = tk.BooleanVar(value=True)
    topmost = tk.BooleanVar(value=False)
    counts = {"all": 0, "write": 0, "error": 0}
    rows = []
    dirty = False

    def at_bottom():
        _first, last = log.yview()
        return last >= 0.995

    def on_scroll(*_):
        if not at_bottom():
            follow.set(False)
            follow_btn.configure(text="Автопрокрутка выкл")
            layout_footer()

    def search_query():
        query = search.get().strip()
        if not query or query == PLACEHOLDER:
            return ""
        return query.lower()

    def visible(row):
        mode = filter_mode.get()
        if mode == "write" and row["kind"] != "write":
            return False
        if mode == "error" and not row["error"]:
            return False
        query = search_query()
        if query:
            blob = (row["tool"] + " " + row["human"] + " " + row["status"] + " " + row["badge"]).lower()
            if query not in blob:
                return False
        return True

    def render():
        nonlocal dirty
        log.configure(state="normal")
        log.delete("1.0", "end")
        shown = 0
        for row in rows[-HISTORY_ROWS:]:
            if not visible(row):
                continue
            shown += 1
            log.insert("end", row["time"] + "   ", "time")
            log.insert("end", f"{row['badge']:<7}", row["tag"])
            log.insert("end", "  " + row["tool"], "tool")
            detail = "   ·   " + row["human"]
            if row["duration"] is not None:
                detail += f"   ·   {row['duration']:.2f} с"
            log.insert("end", detail + "\n", "human")
        if shown == 0:
            log.insert("end", "Пока нет записей по текущему фильтру.\n", "muted")
            log.insert("end", "Вызовы шлюза появятся здесь с полным именем инструмента.\n", "muted")
        if follow.get():
            log.see("end")
        log.configure(state="disabled")
        stats.configure(
            text=f"{counts['all']} вызовов   ·   запись {counts['write']}   ·   ошибок {counts['error']}"
        )
        dirty = False

    def add_row(row, count_call=False):
        nonlocal dirty
        if row is None:
            return
        rows.append(row)
        if len(rows) > HISTORY_ROWS + 40:
            del rows[:40]
        if count_call:
            counts["all"] += 1
            if row["kind"] == "write":
                counts["write"] += 1
        if row["error"]:
            counts["error"] += 1
        dirty = True

    def set_filter(mode):
        filter_mode.set(mode)
        for key, btn in filter_btns.items():
            on = key == mode
            btn.configure(bg=ACCENT if on else SURFACE2, fg=INK if on else FG)
        render()

    for column, (key, title) in enumerate((("all", "Все"), ("write", "Запись"), ("error", "Ошибки"))):
        btn = tk.Button(
            filters, text=title, bg=SURFACE2, fg=FG, relief="flat", bd=0,
            padx=12, pady=5, cursor="hand2", font=("Segoe UI", 9),
            highlightthickness=0, command=lambda mode=key: set_filter(mode),
            activebackground=SURFACE3, activeforeground=FG,
        )
        btn.grid(row=0, column=column, sticky="w", padx=(0, 6))
        filter_btns[key] = btn
    set_filter("all")

    filter_layout = {"mode": None}

    def layout_filters(_event=None):
        width = filters.winfo_width()
        if width <= 1:
            return
        chips_w = sum(btn.winfo_reqwidth() + 6 for btn in filter_btns.values())
        search_w = max(search_wrap.winfo_reqwidth(), search.winfo_reqwidth() + 24, 180)
        mode = "row" if chips_w + 24 + search_w <= width else "stack"
        if filter_layout["mode"] == mode:
            return
        filter_layout["mode"] = mode
        if mode == "row":
            search_wrap.grid(row=0, column=3, sticky="e", pady=0)
        else:
            search_wrap.grid(row=1, column=0, columnspan=4, sticky="ew", pady=(6, 0))

    filters.bind("<Configure>", layout_filters)
    root.after(40, layout_filters)

    def search_focus_in(_event):
        if search.get() == PLACEHOLDER:
            search.delete(0, "end")
            search.configure(fg=FG)

    def search_focus_out(_event):
        if not search.get().strip():
            search.insert(0, PLACEHOLDER)
            search.configure(fg=MUTED)

    search.bind("<FocusIn>", search_focus_in)
    search.bind("<FocusOut>", search_focus_out)
    search.bind("<KeyRelease>", lambda _e: render())
    root.bind("<Control-f>", lambda _e: (search.focus_set(), search_focus_in(None)))

    def clear_log():
        rows.clear()
        counts["all"] = counts["write"] = counts["error"] = 0
        render()

    def copy_log():
        root.clipboard_clear()
        root.clipboard_append(log.get("1.0", "end-1c"))
        copy_btn.configure(text="Скопировано")
        layout_footer()
        root.after(1200, lambda: (copy_btn.configure(text="Копировать"), layout_footer()))

    def open_log_dir():
        folder = LOG.parent
        folder.mkdir(parents=True, exist_ok=True)
        __import__("os").startfile(str(folder))

    def toggle_follow():
        follow.set(not follow.get())
        follow_btn.configure(text="Автопрокрутка" if follow.get() else "Автопрокрутка выкл")
        layout_footer()
        if follow.get():
            log.see("end")

    def toggle_top():
        topmost.set(not topmost.get())
        root.attributes("-topmost", bool(topmost.get()))
        top_btn.configure(text="Поверх окон" if topmost.get() else "Поверх окон")
        top_btn.configure(bg=ACCENT if topmost.get() else SURFACE2, fg=INK if topmost.get() else FG)

    def refresh_ports():
        mapping = (
            ("gw", http_ok("http://127.0.0.1:8765/health")),
            ("api", http_ok("http://127.0.0.1:8734/api/ping")),
            ("cad", port_open(5080)),
        )
        for key, ok in mapping:
            dot, value = chips[key]
            dot.configure(fg=OK if ok else ERR)
            value.configure(text="на связи" if ok else "нет связи", fg=OK if ok else ERR)

    follow_btn = action_button(footer, "Автопрокрутка", toggle_follow, accent=True)
    top_btn = action_button(footer, "Поверх окон", toggle_top)
    check_btn = action_button(footer, "Проверить связь", refresh_ports)
    folder_btn = action_button(footer, "Папка журнала", open_log_dir)
    clear_btn = action_button(footer, "Очистить", clear_log)
    copy_btn = action_button(footer, "Копировать", copy_log)
    footer_left = (follow_btn, top_btn, check_btn)
    footer_right = (folder_btn, clear_btn, copy_btn)
    footer_busy = {"on": False}

    def button_span(buttons, gap=6):
        if not buttons:
            return 0
        return sum(btn.winfo_reqwidth() for btn in buttons) + gap * (len(buttons) - 1)

    def place_flow(buttons, width, y, gap=6):
        x = 0
        row_h = 0
        for btn in buttons:
            btn.update_idletasks()
            bw = btn.winfo_reqwidth()
            bh = btn.winfo_reqheight()
            if x > 0 and x + bw > width:
                x = 0
                y += row_h + gap
                row_h = 0
            btn.place(x=x, y=y, width=bw, height=bh)
            x += bw + gap
            row_h = max(row_h, bh)
        return y + row_h

    def layout_footer(_event=None):
        if footer_busy["on"]:
            return
        width = footer.winfo_width()
        if width <= 1:
            return
        footer_busy["on"] = True
        try:
            for btn in footer_left + footer_right:
                btn.place_forget()
            gap = 6
            left_w = button_span(footer_left, gap)
            right_w = button_span(footer_right, gap)
            row_h = max(btn.winfo_reqheight() for btn in footer_left + footer_right)
            if left_w + 16 + right_w <= width:
                x = 0
                for btn in footer_left:
                    bw = btn.winfo_reqwidth()
                    bh = btn.winfo_reqheight()
                    btn.place(x=x, y=0, width=bw, height=bh)
                    x += bw + gap
                x = width
                for btn in reversed(footer_right):
                    bw = btn.winfo_reqwidth()
                    bh = btn.winfo_reqheight()
                    x -= bw
                    btn.place(x=x, y=0, width=bw, height=bh)
                    x -= gap
                height = row_h
            else:
                height = place_flow(footer_left + footer_right, width, 0, gap)
            if int(footer.cget("height") or 0) != height:
                footer.configure(height=height)
        finally:
            footer_busy["on"] = False

    footer.pack_propagate(False)
    footer.configure(height=34)
    footer.bind("<Configure>", layout_footer)
    root.after(30, layout_footer)

    log.bind("<MouseWheel>", lambda e: root.after(10, on_scroll))
    scroll.bind("<ButtonRelease-1>", on_scroll)

    def apply_event(event, live_counts):
        sid = event.get("session", "")
        kind = event.get("event")
        stamp = event.get("time", time.time())
        if kind in ("start", "heartbeat"):
            online[sid] = stamp
        elif kind == "stop":
            online.pop(sid, None)
            for key in [k for k in active if k[0] == sid]:
                active.pop(key, None)
        elif kind == "call":
            online[sid] = stamp
            tool = event.get("tool", "")
            active[(sid, event.get("id"))] = (tool, stamp)
            add_row(row_from_event(event), count_call=live_counts)
            if not live_counts:
                counts["all"] += 1
                if tool_kind(tool) == "write":
                    counts["write"] += 1
        elif kind == "finish":
            active.pop((sid, event.get("id")), None)
            add_row(row_from_event(event), count_call=False)

    def ingest_history():
        nonlocal offset
        events, offset = read_tail_events(LOG)
        for event in events:
            apply_event(event, live_counts=False)
        # History is a recent window; keep counters aligned with shown call rows.
        counts["all"] = sum(1 for row in rows if row["status"] == "call")
        counts["write"] = sum(1 for row in rows if row["status"] == "call" and row["kind"] == "write")
        counts["error"] = sum(1 for row in rows if row["error"])
        render()

    def poll():
        nonlocal offset, busy, last_ports, dirty
        try:
            if LOG.exists():
                with LOG.open("rb") as stream:
                    if LOG.stat().st_size < offset:
                        offset = 0
                    stream.seek(offset)
                    while True:
                        line = stream.readline()
                        if not line or not line.endswith(b"\n"):
                            break
                        offset = stream.tell()
                        try:
                            event = json.loads(line)
                        except (ValueError, UnicodeDecodeError):
                            continue
                        apply_event(event, live_counts=True)
        except OSError:
            pass
        if dirty:
            render()
        for sid, last in list(online.items()):
            if time.time() - last > 20:
                online.pop(sid, None)
                for key in list(active):
                    if key[0] == sid:
                        active.pop(key, None)
        now_busy = bool(active)
        if now_busy != busy:
            if now_busy:
                bar.pack(fill="x", padx=16, pady=(0, 12))
                bar.start(12)
            else:
                bar.stop()
                bar.pack_forget()
            busy = now_busy
        if active:
            tool, started = next(reversed(active.values()))
            current.configure(text=describe_tool(tool)[:80])
            current_tool.configure(text=tool)
            live_badge.configure(
                text="ЗАПИСЬ" if tool_kind(tool) == "write" else "ЧТЕНИЕ",
                bg=WARN_DIM if tool_kind(tool) == "write" else ACCENT_DIM,
                fg=WARN if tool_kind(tool) == "write" else ACCENT,
            )
            timer.configure(
                text=f"{backend_of(tool)}   ·   {max(0, time.time()-started):.1f} с   ·   активных {len(active)}"
            )
        else:
            current.configure(text="Нет активных вызовов" if online else "Ожидание шлюза")
            current_tool.configure(text="Инструмент появится при первом вызове")
            live_badge.configure(text="ПРОСТОЙ", bg=SURFACE2, fg=MUTED)
            timer.configure(text="Готово к вызовам" if online else "Шлюз ещё не подключён")
        if active:
            state.configure(text="  Выполняется  ", bg=ACCENT_DIM, fg=ACCENT)
        elif online:
            state.configure(text="  Подключено  ", bg=OK_DIM, fg=OK)
        else:
            state.configure(text="  Ожидание  ", bg=SURFACE2, fg=MUTED)
        if time.time() - last_ports >= 2:
            refresh_ports()
            last_ports = time.time()
        root.after(250, poll)

    def boot():
        try:
            ingest_history()
            refresh_ports()
            poll()
        except Exception:
            _write_error(traceback.format_exc())
            current.configure(text="Ошибка панели")
            current_tool.configure(text="Подробности в runtime/activity/ui-error.log")

    render()
    root.deiconify()
    root.lift()
    root.attributes("-topmost", True)
    root.after(350, lambda: root.attributes("-topmost", False))
    _dark_titlebar(root)
    root.after(80, lambda: _dark_titlebar(root))
    root.after(400, lambda: _dark_titlebar(root))
    root.after(10, boot)
    root.mainloop()
    if mutex:
        pass


if __name__ == "__main__":
    try:
        main()
    except Exception:
        _write_error(traceback.format_exc())
        raise
