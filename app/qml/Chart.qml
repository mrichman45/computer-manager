import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

// Lines over time: the last five minutes, or a list of its own
ColumnLayout {
    id: chart
    property var lines: []                   // [{name, color, key}]
    property real high: 100
    property string unit
    property var source: app.history
    property int span: app.historyMax
    onSourceChanged: canvas.requestPaint()
    Layout.fillWidth: true
    Row {
        spacing: 16
        Repeater {
            model: chart.lines
            delegate: Row {
                required property var modelData
                spacing: 6
                Rectangle { width: 12; height: 3; radius: 1; color: parent.modelData.color; anchors.verticalCenter: parent.verticalCenter }
                QQC2.Label { text: parent.modelData.name }
            }
        }
    }
    Canvas {
        id: canvas
        Layout.fillWidth: true
        implicitHeight: 170
        onPaint: {
            var c = getContext("2d"), h = chart.source, n = chart.span
            c.reset()
            c.font = "11px sans-serif"
            for (var g = 0; g <= 4; g++) {
                var y = 8 + (height - 16) * g / 4
                c.fillStyle = "#3a3d47"; c.fillRect(56, y, width - 56, 1)
                c.fillStyle = "#a9adba"; c.fillText(Math.round(chart.high * (1 - g / 4)) + " " + chart.unit, 0, y + 4)
            }
            chart.lines.forEach(function (l) {
                c.strokeStyle = l.color; c.lineWidth = 2; c.beginPath()
                var pen = false
                for (var i = 0; i < h.length; i++) {
                    var v = h[i][l.key]
                    if (v === null || v === undefined) { pen = false; continue }
                    var x = 56 + (width - 56) * (n - h.length + i) / (n - 1), yy = 8 + (height - 16) * (1 - Math.min(1, v / chart.high))
                    pen ? c.lineTo(x, yy) : c.moveTo(x, yy)
                    pen = true
                }
                c.stroke()
            })
        }
        onVisibleChanged: if (visible) requestPaint()
        Connections { target: app; function onTickChanged() { if (canvas.visible) canvas.requestPaint() } }
    }
}
