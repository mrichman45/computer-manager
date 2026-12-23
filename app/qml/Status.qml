import QtQuick
import QtQuick.Controls.Basic as QQC2

// A result as a colored mark, and in words for whoever can't see the color
Rectangle {
    property string status
    implicitWidth: 22; implicitHeight: 22
    radius: 11
    color: "transparent"
    border { width: 2; color: setup.tones[status] || app.dim }
    Accessible.role: Accessible.StaticText
    Accessible.name: setup.words[status] || ""
    QQC2.Label {
        anchors.centerIn: parent
        text: ({ ok: "✓", warn: "!", fail: "✕", info: "i", skip: "–" })[parent.status] || ""
        color: parent.border.color
        font.bold: true; font.pixelSize: 12
    }
}
