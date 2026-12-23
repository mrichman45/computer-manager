import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

// A rounded panel with a title. Its children go below each other.
Rectangle {
    id: card
    property string title
    property string note
    property alias corner: corner.data          // beside the title
    default property alias body: column.data
    Layout.fillWidth: true
    Layout.alignment: Qt.AlignTop
    implicitHeight: column.implicitHeight + 40
    implicitWidth: 300
    radius: 14
    color: app.panel
    ColumnLayout {
        id: column
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 20 }
        spacing: 14
        RowLayout {
            visible: card.title !== ""
            Layout.fillWidth: true
            QQC2.Label { text: card.title; font.bold: true; font.pointSize: 12; Layout.fillWidth: true; elide: Text.ElideRight }
            RowLayout { id: corner }
        }
        QQC2.Label { text: card.note; visible: text !== ""; color: app.dim; wrapMode: Text.Wrap; Layout.fillWidth: true }
    }
}
