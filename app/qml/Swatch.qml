import QtQuick
import QtQuick.Controls.Basic as QQC2

// A button that shows a color and lets you pick another one
QQC2.AbstractButton {
    id: s
    property color value: "white"
    signal picked(string hex)
    implicitWidth: 64; implicitHeight: 32
    opacity: enabled ? 1 : 0.35
    contentItem: Rectangle { radius: 8; color: s.value; border.width: s.visualFocus ? 3 : 1; border.color: s.visualFocus ? app.fg : "#7c808c" }
    onClicked: app.askColor(s.value, function (c) { s.value = c; s.picked(String(c).slice(-6)) })
}
