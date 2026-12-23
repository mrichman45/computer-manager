import QtQuick
import QtQuick.Controls.Basic as QQC2

QQC2.ComboBox {
    id: c
    implicitWidth: 170
    background: Rectangle {
        implicitHeight: 34
        radius: 8
        color: c.hovered ? "#42454f" : app.raised
        opacity: c.enabled ? 1 : 0.5
        border.width: c.visualFocus ? 2 : 0
        border.color: app.accent
    }
}
