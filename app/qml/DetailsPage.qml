import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

Sheet {
    title: "Device details"
    widest: 820
    Card {
        Repeater {
            model: app.device
            delegate: RowLayout {
                required property var modelData
                Layout.fillWidth: true
                QQC2.Label { text: parent.modelData.name; color: app.dim; Layout.preferredWidth: 170 }
                QQC2.Label { text: parent.modelData.value; font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
                Copy { text: parent.modelData.value; what: parent.modelData.name }
            }
        }
        Pill {
            Layout.alignment: Qt.AlignRight
            strong: true
            text: "Copy all"
            onClicked: app.copy(app.device.map(function (d) { return d.name + ": " + d.value }).join("\n"))
        }
    }
    QQC2.Label { text: "Computer Manager " + (app.st.version || ""); color: app.dim }
}
