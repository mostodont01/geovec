import ast
import os
import sys
from pathlib import Path

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

from .cli import EXAMPLES
from .engine import GeoError, circumcenter, point_value
from .explain import Report

HERE = Path(__file__).parent


def drawing(figure, positions):
    """What to draw for the current positions: points, segments and circles."""
    points = figure.numeric(positions)
    movable = set(figure.free + figure.on_circle)
    segments, circles, dashed = {}, [], set()

    def line(p, q, strong=False):
        if p is not None and q is not None:
            segments[(p, q)] = segments.get((p, q), False) or strong

    def value(node):
        try:
            return point_value(node, points, float)
        except (GeoError, KeyError, ZeroDivisionError):
            return None

    turning = False
    asked = []  # lines the figure asks for; they decide the final style
    for s in figure.statements:
        node = s.expr
        if s.kind in ("segment", "dashed", "polygon"):
            ends = [points.get(n) for n in s.names]
            if s.kind == "polygon":
                ends.append(ends[0])
            asked += [(p, q, s.kind == "dashed") for p, q in zip(ends, ends[1:])]
        elif s.kind == "define":
            new = points.get(s.names[0])
            if isinstance(node, ast.Call):
                args = [value(a) for a in node.args]
                name = node.func.id
                if name == "midpoint":
                    line(args[0], args[1])
                elif name == "foot":
                    line(args[0], new)
                    line(args[1], args[2])
                elif name == "intersect":
                    line(args[0], args[1])
                    line(args[2], args[3])
            elif isinstance(node, ast.BinOp) and isinstance(node.right, ast.Call) \
                    and node.right.func.id in ("right", "left") \
                    and isinstance(node.right.args[0], ast.BinOp):
                # "walk to X, turn, walk as far again": draw start -> X -> new point
                turning = True
                corner = value(node.left)
                line(value(node.right.args[0].right), corner)
                line(corner, new)
        elif s.kind == "prove":
            name = node.func.id
            p = [value(a) for a in node.args]
            if any(q is None for q in p):
                continue
            if name in ("perp", "parallel", "equal_length", "concurrent"):
                for i in range(0, len(p), 2):
                    line(p[i], p[i + 1], True)
            elif name == "collinear":
                ends = max(((p[0], p[1]), (p[1], p[2]), (p[0], p[2])),
                           key=lambda e: (e[0][0] - e[1][0]) ** 2 + (e[0][1] - e[1][1]) ** 2)
                line(*ends, True)
            elif name == "concyclic":
                try:
                    centre = circumcenter(*p[:3])
                except GeoError:
                    continue
                radius = ((p[0][0] - centre[0]) ** 2 + (p[0][1] - centre[1]) ** 2) ** 0.5
                circles.append({"x": centre[0], "y": centre[1], "r": radius, "strong": True})

    corners = [points[n] for n in figure.free + figure.on_circle]
    own_shape = any(s.kind == "polygon" for s in figure.statements)
    if len(corners) >= 3 and not turning and not own_shape:
        for i, corner in enumerate(corners):
            line(corner, corners[(i + 1) % len(corners)])
    if figure.on_circle:
        circles.append({"x": 0.0, "y": 0.0, "r": 3.0, "strong": False})

    for p, q, dash in asked:
        if p is None or q is None:
            continue
        key = (q, p) if (q, p) in segments else (p, q)
        segments.setdefault(key, False)
        if dash:
            dashed.add(key)
        else:
            dashed.discard(key)

    return {
        "points": [{"name": n, "x": x, "y": y, "movable": n in movable}
                   for n, (x, y) in points.items()],
        "segments": [{"x1": p[0], "y1": p[1], "x2": q[0], "y2": q[1], "strong": s,
                      "dashed": (p, q) in dashed}
                     for (p, q), s in segments.items()],
        "circles": circles,
    }


class Backend(QObject):
    sourceChanged = Signal()
    reportChanged = Signal()
    drawingChanged = Signal()
    fitRequested = Signal()

    def __init__(self, path=None):
        super().__init__()
        self._files = sorted(EXAMPLES.glob("*.geo"))
        self._source, self._error, self._blocks = "", "", []
        self._figure, self._positions = None, {}
        self._drawing = {"points": [], "segments": [], "circles": []}
        self.open(Path(path) if path else self._files[0])

    def open(self, path):
        try:
            self._source = path.read_text(encoding="utf-8")
        except OSError as error:
            self._error = str(error)
            self.reportChanged.emit()
            return
        self.sourceChanged.emit()
        self.compute(self._source)

    source = Property(str, lambda self: self._source, notify=sourceChanged)
    error = Property(str, lambda self: self._error, notify=reportChanged)
    blocks = Property("QVariantList", lambda self: self._blocks, notify=reportChanged)
    figure = Property("QVariantMap", lambda self: self._drawing, notify=drawingChanged)

    @Property("QStringList", constant=True)
    def examples(self):
        return [p.stem.split("-", 1)[1].replace("-", " ") for p in self._files]

    @Slot(int)
    def openExample(self, index):
        self.open(self._files[index])

    @Slot(str)
    def compute(self, source):
        self._source = source
        try:
            report = Report(source)
        except (GeoError, RecursionError) as error:
            self._error, self._blocks = str(error), []
            self._figure = None
            self._drawing = {"points": [], "segments": [], "circles": []}
        else:
            self._error = ""
            self._blocks = [{"title": b.title, "text": "\n".join(b.lines),
                             "status": {True: "true", False: "false", None: ""}[b.status]}
                            for b in report.blocks]
            self._figure, self._positions = report.figure, {}
            self._drawing = drawing(self._figure, self._positions)
        self.reportChanged.emit()
        self.drawingChanged.emit()
        self.fitRequested.emit()

    @Slot(str, float, float)
    def move(self, name, x, y):
        if self._figure and name in self._figure.free + self._figure.on_circle:
            self._positions[name] = (x, y)
            self._drawing = drawing(self._figure, self._positions)
            self.drawingChanged.emit()


def load(backend):
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("backend", backend)
    engine.load(QUrl.fromLocalFile(str(HERE / "qml" / "Main.qml")))
    return engine


def run(path=None):
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    app.setApplicationName("geovec")
    app.setDesktopFileName("geovec")
    app.setWindowIcon(QIcon(str(HERE / "icon.svg")))
    QQuickStyle.setStyle("Basic")
    backend = Backend(path)
    engine = load(backend)
    if not engine.rootObjects():
        return 1
    code = app.exec()
    del engine  # before the backend, so QML never sees it vanish
    return code
