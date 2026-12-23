import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

// One page: a title and cards, scrolling
Flickable {
    id: sheet
    property string title
    property bool banner: false              // the performance pages' band of colour
    property real widest: 1100
    default property alias cards: column.data
    contentHeight: column.implicitHeight + column.y + 40
    contentWidth: width
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    QQC2.ScrollBar.vertical: QQC2.ScrollBar { }
    Rectangle {
        visible: sheet.banner
        width: sheet.width; height: 130
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "#2f6fd0" }
            GradientStop { position: 1; color: "#4fb8a8" }
        }
    }
    ColumnLayout {
        id: column
        width: Math.min(sheet.width - 48, sheet.widest)
        x: (sheet.width - width) / 2
        y: 24
        spacing: 20
        QQC2.Label { text: sheet.title; font.bold: true; font.pointSize: 18; Layout.fillWidth: true }
    }
}
