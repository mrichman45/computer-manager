import QtQuick
import QtQuick.Layouts

// How full something is
Rectangle {
    property real value: 0                   // 0 to 1
    property color fill: app.accent
    Layout.fillWidth: true
    implicitHeight: 8
    radius: 4
    color: "#474a55"
    Rectangle {
        width: parent.width * Math.max(0, Math.min(1, parent.value)); height: parent.height; radius: parent.radius
        color: parent.fill
    }
}
