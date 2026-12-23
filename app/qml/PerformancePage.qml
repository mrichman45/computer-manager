import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

Sheet {
    id: page
    title: "Performance"
    banner: true
    widest: 1240
    readonly property bool wide: width > 940
    property var apps: []
    function loadApps() { app.query("autoclose", function (r) { if (r.ok) page.apps = r.apps }) }
    onVisibleChanged: if (visible) loadApps()
    GridLayout {
        Layout.fillWidth: true
        columns: page.wide ? 2 : 1
        columnSpacing: 20; rowSpacing: 20
        ColumnLayout {
            Layout.alignment: Qt.AlignTop
            Layout.preferredWidth: 3
            Layout.fillWidth: true
            spacing: 20
            Card {
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 24
                    Ring {
                        implicitWidth: 230; implicitHeight: 230
                        ticks: true; thick: 22
                        value: app.load
                        text: "CPU"
                        label: app.cpu.ghz ? app.cpu.ghz.toFixed(2) + " / " + app.cpu.max_ghz.toFixed(2) + " GHz" : ""
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 12
                        Reading { name: "CPU load"; value: Math.round(app.load * 100) + "%" }
                        Reading { name: "CPU temperature"; value: app.sensors.cpu_temp ? app.sensors.cpu_temp + " °C" : "–" }
                        Reading { visible: app.limits.available && !!app.limits.watts; name: "CPU power limit"; value: app.limits.watts + " W" }
                        Reading { visible: !!app.st.rtx; name: app.gpuName; value: app.gpuText }
                        Repeater {
                            model: (app.sensors.fans || []).slice(0, 2)
                            delegate: Reading {
                                required property var modelData
                                required property int index
                                name: app.isMsi ? modelData.name : "Fan " + (index + 1)
                                value: modelData.rpm + " rpm"
                            }
                        }
                        Reading { name: "Memory"; value: app.size(app.memory.used, true) + " / " + app.size(app.memory.total, true); }
                        Bar { value: app.memory.total ? app.memory.used / app.memory.total : 0 }
                    }
                }
            }
            Card {
                title: "Drives"
                Repeater { model: app.drives; delegate: DriveLine { } }
            }
        }
        ColumnLayout {
            Layout.alignment: Qt.AlignTop
            Layout.preferredWidth: 2
            Layout.fillWidth: true
            spacing: 20
            Card {
                title: "Power mode"
                visible: (app.st.modes || []).length > 0
                ModePicker { }
                SwitchLine {
                    key: "power_limits"
                    visible: info.available
                    name: "Lenovo's power limits"
                    about: info.problem ? "Not in use: " + info.problem
                           : !info.on ? "Off, so the modes barely change the CPU's speed."
                           : info.range ? "This mode allows up to " + info.range[1] + " W, and as little as " + info.range[0] + " W when the laptop gets warm."
                           : "Each mode gets the CPU power Lenovo set for it."
                }
                SwitchLine {
                    key: "fan_full"
                    name: "Fans at full speed"
                    about: app.isMsi ? "MSI's Cooler Boost. Loud, but it cools the fastest. Works in every mode."
                           : info.on && info.returns_to && info.returns_to !== "custom"
                           ? "On, in Custom mode. Switching it off goes back to " + info.returns_to + " mode."
                           : "Loud. Only works in Custom mode, so it switches to that and back again afterwards. Fn+Q also ends it."
                }
                GraphicsLine { }
                SwitchLine { key: "overdrive"; name: "Display overdrive"; about: "Faster pixels, for less blur in games. Can leave light trails." }
                SwitchLine { key: "touchpad"; name: "Touchpad"; about: "Off while you play with a mouse." }
            }
            Card {
                title: "Auto close"
                note: "Closes the apps you tick when a Steam game starts, to free memory. They close as if you logged out, so save your work first."
                corner: SwitchLine { key: "auto_close"; name: ""; Layout.fillWidth: false }
                Repeater {
                    model: page.apps
                    delegate: QQC2.CheckBox {
                        required property var modelData
                        Layout.fillWidth: true
                        text: modelData.label + (modelData.running ? "" : " (not running)")
                        checked: modelData.on
                        onToggled: app.query("autoclose '" + modelData.key.replace(/'/g, "") + "' " + (checked ? "on" : "off"), function (r) { if (!r.ok) app.error = r.error; page.loadApps() })
                    }
                }
                Pill { text: "Look for running apps"; icon.name: "view-refresh-symbolic"; onClicked: page.loadApps() }
            }
        }
    }
}
