import QtQuick
import QtQuick.Controls.Basic as QQC2

QQC2.Switch {
    id: t
    padding: 0
    indicator: Rectangle {
        implicitWidth: 42; implicitHeight: 24
        x: t.leftPadding; y: (t.height - height) / 2
        radius: 12
        opacity: t.enabled ? 1 : 0.45
        color: t.checked ? app.accent : "#565963"
        border.width: t.visualFocus ? 2 : 0
        border.color: app.fg
        Rectangle {
            x: t.checked ? parent.width - width - 4 : 4
            anchors.verticalCenter: parent.verticalCenter
            width: 16; height: 16; radius: 8
            color: t.checked ? "#10131c" : "#e8eaf0"
            Behavior on x { NumberAnimation { duration: 90 } }
        }
    }
}
