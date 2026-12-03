import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: window
    width: 1280
    height: 760
    visible: true
    title: "geovec"
    color: "#1d1f23"
    palette.window: "#1d1f23"
    palette.windowText: "#e6e6e6"
    palette.base: "#26292e"
    palette.text: "#e6e6e6"
    palette.button: "#33373e"
    palette.buttonText: "#e6e6e6"
    palette.highlight: "#4772b3"
    palette.highlightedText: "#ffffff"
    palette.light: "#3d424a"
    palette.mid: "#555b65"
    palette.dark: "#e6e6e6"

    Shortcut {
        sequences: ["Ctrl+Return", "Ctrl+Enter"]
        onActivated: backend.compute(editor.text)
    }

    SplitView {
        anchors.fill: parent
        anchors.margins: 8

        ColumnLayout {
            SplitView.preferredWidth: 360
            SplitView.minimumWidth: 240
            spacing: 8
            ComboBox {
                Layout.fillWidth: true
                model: backend.examples
                onActivated: index => backend.openExample(index)
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                TextArea {
                    id: editor
                    objectName: "editor"
                    text: backend.source
                    font.family: "monospace"
                    font.pixelSize: 14
                    wrapMode: TextArea.Wrap
                    background: Rectangle { color: "#26292e"; radius: 4 }
                }
            }
            Button {
                Layout.fillWidth: true
                text: "Compute  (Ctrl+Enter)"
                onClicked: backend.compute(editor.text)
            }
            Label {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                font.pixelSize: 12
                opacity: 0.7
                textFormat: Text.PlainText
                text: "point A B      free points\n" +
                      "circle A B C   on a circle around O\n" +
                      "M = midpoint(A, B)     also: centroid, foot,\n" +
                      "  intersect, circumcenter, orthocenter,\n" +
                      "  right, left, + - * /\n" +
                      "polygon A B C   segment A M   dashed A M\n" +
                      "show M\n" +
                      "prove collinear(A, B, C)     also: perp,\n" +
                      "  parallel, equal_length, concyclic,\n" +
                      "  concurrent, same"
            }
        }

        ListView {
            id: steps
            objectName: "steps"
            SplitView.preferredWidth: 440
            SplitView.minimumWidth: 260
            clip: true
            spacing: 8
            model: backend.blocks
            ScrollBar.vertical: ScrollBar {}
            header: Label {
                width: steps.width
                visible: backend.error !== ""
                height: visible ? implicitHeight : 0
                text: backend.error
                textFormat: Text.PlainText
                color: "#ff8a80"
                wrapMode: Text.Wrap
                padding: 10
            }
            delegate: Rectangle {
                required property var modelData
                width: steps.width - 12
                height: card.implicitHeight + 20
                radius: 6
                color: "#26292e"
                border.color: modelData.status === "true" ? "#5fb878"
                            : modelData.status === "false" ? "#e5675c" : "#33373e"
                Column {
                    id: card
                    x: 10
                    y: 10
                    width: parent.width - 20
                    spacing: 6
                    Label {
                        width: parent.width
                        text: (modelData.status === "true" ? "✓ " : modelData.status === "false" ? "✗ " : "")
                              + modelData.title
                        textFormat: Text.PlainText
                        font.bold: true
                        font.pixelSize: 15
                        wrapMode: Text.Wrap
                    }
                    TextEdit {
                        width: parent.width
                        text: modelData.text
                        textFormat: TextEdit.PlainText
                        readOnly: true
                        selectByMouse: true
                        color: "#d4d7dc"
                        font.pixelSize: 14
                        wrapMode: TextEdit.Wrap
                    }
                }
            }
        }

        Rectangle {
            SplitView.fillWidth: true
            SplitView.minimumWidth: 300
            color: "#26292e"
            radius: 6

            Canvas {
                id: canvas
                anchors.fill: parent
                property real zoom: 60
                property real cx: 0
                property real cy: 0
                function sx(x) { return width / 2 + (x - cx) * zoom }
                function sy(y) { return height / 2 - (y - cy) * zoom }
                function fit() {
                    const f = backend.figure
                    if (!f.points || f.points.length === 0 || width <= 0) { requestPaint(); return }
                    let xs = f.points.map(p => p.x), ys = f.points.map(p => p.y)
                    for (const c of f.circles) {
                        if (!c.strong) { xs.push(c.x - c.r, c.x + c.r); ys.push(c.y - c.r, c.y + c.r) }
                    }
                    const x0 = Math.min(...xs), x1 = Math.max(...xs)
                    const y0 = Math.min(...ys), y1 = Math.max(...ys)
                    cx = (x0 + x1) / 2
                    cy = (y0 + y1) / 2
                    zoom = 0.75 * Math.min(width / Math.max(x1 - x0, 1), height / Math.max(y1 - y0, 1))
                    requestPaint()
                }
                onWidthChanged: fit()
                onHeightChanged: fit()
                onPaint: {
                    const ctx = getContext("2d")
                    ctx.reset()
                    const f = backend.figure
                    if (!f.points) return
                    for (const s of f.segments) {
                        ctx.strokeStyle = s.strong ? "#f0b449" : "#767d89"
                        ctx.lineWidth = s.strong ? 2 : 1
                        ctx.beginPath()
                        const x = sx(s.x1), y = sy(s.y1)
                        const dx = sx(s.x2) - x, dy = sy(s.y2) - y
                        const length = Math.hypot(dx, dy)
                        // dashes by hand: 8 px of line, 6 px of space
                        const dash = s.dashed ? 8 : length, step = s.dashed ? 14 : length
                        for (let at = 0; at < length; at += step) {
                            const end = Math.min(at + dash, length)
                            ctx.moveTo(x + dx * at / length, y + dy * at / length)
                            ctx.lineTo(x + dx * end / length, y + dy * end / length)
                        }
                        ctx.stroke()
                    }
                    for (const c of f.circles) {
                        ctx.strokeStyle = c.strong ? "#f0b449" : "#555b65"
                        ctx.lineWidth = c.strong ? 2 : 1
                        ctx.beginPath()
                        ctx.arc(sx(c.x), sy(c.y), c.r * zoom, 0, 2 * Math.PI)
                        ctx.stroke()
                    }
                    ctx.font = "15px sans-serif"
                    for (const p of f.points) {
                        ctx.fillStyle = p.movable ? "#6ea8fe" : "#e6e6e6"
                        ctx.beginPath()
                        ctx.arc(sx(p.x), sy(p.y), p.movable ? 6 : 4, 0, 2 * Math.PI)
                        ctx.fill()
                        ctx.fillText(p.name, sx(p.x) + 8, sy(p.y) - 8)
                    }
                }
                Connections {
                    target: backend
                    function onDrawingChanged() { canvas.requestPaint() }
                    function onFitRequested() { canvas.fit() }
                }
                MouseArea {
                    anchors.fill: parent
                    property string held: ""
                    onPressed: mouse => {
                        let best = 18
                        held = ""
                        for (const p of backend.figure.points) {
                            const d = Math.hypot(canvas.sx(p.x) - mouse.x, canvas.sy(p.y) - mouse.y)
                            if (p.movable && d < best) { best = d; held = p.name }
                        }
                    }
                    onPositionChanged: mouse => {
                        if (held !== "")
                            backend.move(held, canvas.cx + (mouse.x - canvas.width / 2) / canvas.zoom,
                                         canvas.cy - (mouse.y - canvas.height / 2) / canvas.zoom)
                    }
                    onReleased: held = ""
                }
            }
            Label {
                anchors.left: parent.left
                anchors.bottom: parent.bottom
                anchors.margins: 8
                opacity: 0.6
                text: "Drag the blue points"
            }
        }
    }
}
