import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

// One number to set, or to leave as the laptop has it
ColumnLayout {
    id: t
    property string name
    property string about
    property string unit
    property string note                     // what the laptop made of it
    property real low: 0
    property real high: 100
    property real step: 1
    property var value: null                 // null = left alone
    property real start: low                 // where the slider begins when it's switched on
    property bool optional: true
    signal picked(var v)
    Layout.fillWidth: true
    spacing: 2
    function text(v) { return (step < 1 ? v.toFixed(1) : Math.round(v)) + " " + unit }
    Line {
        name: t.name
        about: t.about
        QQC2.Label { text: t.value === null ? "Lenovo's" : t.text(slider.pressed ? slider.value : t.value); font.weight: Font.DemiBold; color: t.value === null ? app.dim : app.fg }
        Toggle {
            visible: t.optional
            id: use
            objectName: t.objectName + "-use"
            Accessible.name: t.name
            checked: t.value !== null
            onToggled: {
                t.picked(checked ? Math.max(t.low, Math.min(t.high, t.start)) : null)
                checked = Qt.binding(function () { return t.value !== null })      // a click ends a binding; Undo needs it
            }
        }
    }
    function done() {
        if (slider.value !== t.value) t.picked(slider.value)
        slider.value = Qt.binding(function () { return t.value === null ? t.low : t.value })
    }
    QQC2.Slider {
        id: slider
        objectName: t.objectName + "-slider"
        visible: t.value !== null
        Layout.fillWidth: true
        from: t.low; to: t.high; stepSize: t.step
        snapMode: QQC2.Slider.SnapAlways
        value: t.value === null ? t.low : t.value
        Accessible.name: t.name
        onPressedChanged: if (!pressed) t.done()
        onMoved: if (!pressed) t.done()          // the arrow keys
    }
    QQC2.Label { visible: t.note !== ""; text: t.note; color: "#ffc36b"; wrapMode: Text.Wrap; Layout.fillWidth: true }
}
