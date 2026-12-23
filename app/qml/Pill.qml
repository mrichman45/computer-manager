import QtQuick
import QtQuick.Controls.Basic as QQC2

QQC2.Button {
    id: b
    property bool strong: false              // the page's main action
    property bool on: false
    padding: 8; leftPadding: 16; rightPadding: 16
    icon.width: 16; icon.height: 16
    icon.color: ink
    readonly property color ink: strong || on ? "#10131c" : app.fg
    contentItem.opacity: enabled ? 1 : 0.4
    palette.buttonText: ink
    background: Rectangle {
        implicitHeight: 34
        radius: height / 2
        color: b.strong || b.on ? app.accent : b.down ? "#4a4d58" : b.hovered ? "#42454f" : app.raised
        opacity: b.enabled ? 1 : 0.5
        border.width: b.visualFocus ? 2 : 0
        border.color: app.fg
    }
}
