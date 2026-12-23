import QtQuick
import QtQuick.Controls.Basic as QQC2

QQC2.ToolButton {
    property string what
    display: QQC2.AbstractButton.IconOnly
    icon { name: "edit-copy-symbolic"; width: 16; height: 16; color: app.fg }
    implicitWidth: 28; implicitHeight: 28
    background: Rectangle { radius: 6; color: parent.hovered ? app.raised : "transparent"; border.width: parent.visualFocus ? 2 : 0; border.color: app.accent }
    Accessible.name: "Copy " + what
    QQC2.ToolTip.text: "Copy"
    QQC2.ToolTip.visible: hovered
    QQC2.ToolTip.delay: 700
    onClicked: app.copy(text)
}
