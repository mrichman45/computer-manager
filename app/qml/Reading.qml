import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

RowLayout {
    property string name
    property string value
    Layout.fillWidth: true
    QQC2.Label { text: parent.name; color: app.dim; Layout.fillWidth: true; elide: Text.ElideRight }
    QQC2.Label { text: parent.value; font.weight: Font.DemiBold }
}
