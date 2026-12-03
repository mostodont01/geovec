import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")

import pytest
from PySide6.QtCore import QObject, qInstallMessageHandler
from PySide6.QtGui import QGuiApplication

from geovec.app import Backend, load


@pytest.fixture(scope="module")
def app():
    return QGuiApplication.instance() or QGuiApplication([])


def point(backend, name):
    return next(p for p in backend.figure["points"] if p["name"] == name)


def test_window_loads_every_example_without_warnings(app):
    messages = []
    qInstallMessageHandler(lambda kind, context, text: messages.append(text))
    try:
        backend = Backend()
        engine = load(backend)
        assert engine.rootObjects()
        for index in range(len(backend.examples)):
            backend.openExample(index)
            app.processEvents()
            assert not backend.error and backend.blocks and backend.figure["points"]
            root = engine.rootObjects()[0]  # keep the wrapper alive
            editor = root.findChild(QObject, "editor")
            assert editor.property("text") == backend.source
        del engine
    finally:
        qInstallMessageHandler(None)
    assert not [m for m in messages if "qml" in m.lower() or "Error" in m]


def test_dragging_the_start_keeps_the_treasure(app):
    backend = Backend()
    before, walk = point(backend, "T"), point(backend, "P")
    backend.move("S", 5.0, 4.0)
    assert point(backend, "T")["x"] == pytest.approx(before["x"])
    assert point(backend, "T")["y"] == pytest.approx(before["y"])
    assert point(backend, "P") != walk


def test_drawing_commands(app):
    backend = Backend()
    backend.compute("point A B C\nM = midpoint(B, C)\npolygon A B C\ndashed A M")
    assert not backend.error
    lines = backend.figure["segments"]
    assert sum(s["dashed"] for s in lines) == 1
    assert len(lines) == 4  # three sides (BC only once) plus AM
    backend.compute("point A B\nsegment A Z")
    assert "'Z' is not defined" in backend.error


def test_error_is_reported_and_recovers(app):
    backend = Backend()
    backend.compute("point A\nB = nope(A)")
    assert "line 2" in backend.error and not backend.blocks
    backend.compute("point A B")
    assert not backend.error
