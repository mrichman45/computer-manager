import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

// Name and explanation on the left, the control on the right
RowLayout {
    id: line
    property string name
    property string about
    property bool available: true
    default property alias control: slot.data
    Layout.fillWidth: true
    spacing: 16
    ColumnLayout {
        Layout.fillWidth: true
        spacing: 2
        opacity: line.available ? 1 : 0.6
        QQC2.Label { text: line.name; font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
        QQC2.Label {
            text: line.available ? line.about : "The driver on this laptop doesn't offer this."
            visible: text !== ""
            color: app.dim
            Layout.fillWidth: true; wrapMode: Text.Wrap
        }
    }
    RowLayout { id: slot; Layout.alignment: Qt.AlignVCenter }
}
