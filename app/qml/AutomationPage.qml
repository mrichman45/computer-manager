import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

// What the Legion does by itself, and its settings
Sheet {
    id: page
    title: "Automation"
    widest: 820
    property var settings: []
    property string problem: ""
    property string working: ""
    function took(r) { working = ""; problem = r.ok ? "" : r.error; if (r.ok) settings = r.settings; else look(true) }
    function look(quiet) { app.query("automation", function (r) { if (r.ok) page.settings = r.settings; else if (!quiet) page.problem = r.error }) }
    function set(x, word) { working = x.name; app.query("automation " + x.name + " " + word, took) }
    function of(group) { return settings.filter(function (x) { return x.group === group }) }
    onVisibleChanged: if (visible) look()
    component Settings: Repeater {
        property string group
        model: page.of(group)
        delegate: ColumnLayout {
            id: row
            required property var modelData
            readonly property bool isSwitch: modelData.kind === "yes"
            Layout.fillWidth: true
            Line {
                visible: row.isSwitch
                name: row.modelData.label
                about: row.modelData.about
                Toggle {
                    enabled: page.working === ""
                    Accessible.name: row.modelData.label
                    checked: row.modelData.value === true
                    onToggled: page.set(row.modelData, checked ? "on" : "off")
                }
            }
            TuneSlider {
                visible: !row.isSwitch
                enabled: page.working === ""
                optional: false
                name: row.modelData.label
                about: row.modelData.about
                unit: row.isSwitch ? "" : row.modelData.kind
                low: row.isSwitch ? 0 : row.modelData.low; high: row.isSwitch ? 1 : row.modelData.high
                step: row.modelData.kind === "GHz" ? 0.1 : 1
                value: row.isSwitch ? 0 : row.modelData.value
                onPicked: function (v) { page.set(row.modelData, step < 1 ? v.toFixed(1) : Math.round(v)) }
            }
        }
    }
    QQC2.Label { visible: page.problem !== ""; text: "Not changed: " + page.problem; color: app.bad; wrapMode: Text.Wrap; Layout.fillWidth: true }
    Card {
        visible: app.sw("legion_power").available        // only the 16IRX8H
        title: "Power modes"
        SwitchLine { key: "legion_power"; name: "Power automation"; about: "Sets the CPU's speed and power, the fans and the RTX for each power mode, on the charger and on battery." }
        Settings { group: "modes" }
    }
    Card {
        visible: app.sw("legion_power").available
        title: "On battery"
        note: "Used while “Save power on battery” is on."
        Settings { group: "battery" }
    }
    Card {
        title: "Sound, Steam and reminders"
        SwitchLine { key: "legion_session"; name: "Session automation"; about: "Switches sound to a headset when it connects, keeps Steam on the right GPU and reminds you of updates." }
        Settings { group: "session" }
    }
}
