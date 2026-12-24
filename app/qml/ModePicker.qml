import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

GridLayout {
    columns: width < 420 ? 2 : 5
    columnSpacing: 8; rowSpacing: 8
    Layout.fillWidth: true
    Repeater {
        model: app.modes
        delegate: Pill {
            id: b
            required property var modelData
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            leftPadding: 6; rightPadding: 6
            visible: (app.st.modes || []).indexOf(modelData.key) >= 0
            enabled: app.busy === "" && !(app.st.blocked || {})[modelData.key]
            on: app.st.mode === modelData.key
            text: modelData.label
            QQC2.ToolTip.text: app.modeTip(modelData)
            QQC2.ToolTip.visible: hovered
            QQC2.ToolTip.delay: 700
            onClicked: if (!on) app.change("mode", "mode " + modelData.key)
            Rectangle {                      // the colour of the power button's light in this mode
                width: 8; height: 8; radius: 4
                anchors { left: parent.left; verticalCenter: parent.verticalCenter; leftMargin: 12 }
                color: b.modelData.dot
                border.width: 1; border.color: "#33000000"
                visible: b.on
            }
        }
    }
    QQC2.Label {                             // why a mode can't be chosen now
        visible: text !== ""
        Layout.columnSpan: parent.columns
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: app.dim
        text: Object.values(app.st.blocked || {}).join(" ")
    }
}
