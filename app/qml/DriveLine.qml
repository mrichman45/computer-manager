import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

ColumnLayout {
    id: d
    required property var modelData
    readonly property real part: modelData.used / modelData.total
    Layout.fillWidth: true
    spacing: 4
    RowLayout {
        QQC2.Label { text: d.modelData.where === "/" ? "System" : d.modelData.where.split("/").pop(); font.weight: Font.DemiBold; Layout.fillWidth: true; elide: Text.ElideMiddle }
        QQC2.Label { text: Math.round(d.part * 100) + "%"; color: d.part > 0.9 ? app.bad : app.fg }
    }
    Bar { value: d.part; fill: d.part > 0.9 ? app.bad : app.accent }
    QQC2.Label {
        text: app.size(d.modelData.used) + " of " + app.size(d.modelData.total) + (d.modelData.model ? " · " + d.modelData.model : "")
        color: app.dim; Layout.fillWidth: true; elide: Text.ElideRight
    }
}
