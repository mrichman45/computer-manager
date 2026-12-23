import QtQuick
import QtQuick.Controls.Basic as QQC2

// A ring that fills up, with a value in the middle
Item {
    id: ring
    property real value: 0                   // 0 to 1
    property color fill: app.accent
    property real thick: 14
    property string text
    property string label
    property bool ticks: false               // the processor's dial: little lines instead of a solid ring
    implicitWidth: 150; implicitHeight: 150
    onValueChanged: canvas.requestPaint()
    onFillChanged: canvas.requestPaint()
    Canvas {
        id: canvas
        anchors.fill: parent
        onPaint: {
            var c = getContext("2d"), r = Math.min(width, height) / 2 - ring.thick / 2 - 1
            c.reset()
            c.lineWidth = ring.thick
            var v = Math.max(0, Math.min(1, ring.value))
            if (ring.ticks) {
                for (var i = 0; i < 90; i++) {
                    c.beginPath()
                    c.strokeStyle = i / 90 < v ? ring.fill : "#343947"
                    c.arc(width / 2, height / 2, r, -Math.PI / 2 + i / 90 * 2 * Math.PI, -Math.PI / 2 + (i + 0.55) / 90 * 2 * Math.PI)
                    c.stroke()
                }
                return
            }
            c.strokeStyle = "#565963"
            c.beginPath(); c.arc(width / 2, height / 2, r, 0, 2 * Math.PI); c.stroke()
            if (v <= 0) return
            c.strokeStyle = ring.fill
            c.lineCap = "round"
            c.beginPath(); c.arc(width / 2, height / 2, r, -Math.PI / 2, -Math.PI / 2 + v * 2 * Math.PI); c.stroke()
        }
    }
    Column {
        anchors.centerIn: parent
        spacing: 2
        QQC2.Label { text: ring.text; font.bold: true; font.pointSize: ring.width > 170 ? 22 : 13; anchors.horizontalCenter: parent.horizontalCenter }
        QQC2.Label { text: ring.label; visible: text !== ""; color: app.dim; anchors.horizontalCenter: parent.horizontalCenter }
    }
}
