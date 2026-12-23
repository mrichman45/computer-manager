import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

Sheet {
    id: page
    title: "Power"
    widest: 820
    readonly property var b: app.st.battery_details || ({})
    Card {
        title: "Battery health"
        visible: !!page.b.full
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: 14; radius: 7; color: "#cdd3e2"; clip: true
            Rectangle { width: parent.width * page.b.full / (page.b.design || page.b.full); height: parent.height; radius: 7; color: app.good }
            Rectangle { width: parent.width * page.b.now / (page.b.design || page.b.full); height: parent.height; radius: 7; color: "#15876a" }
        }
        Flow {
            Layout.fillWidth: true
            spacing: 18
            Repeater {
                model: [["#15876a", "Charge now", page.b.now], [app.good, "Full charge", page.b.full], ["#cdd3e2", "When new", page.b.design]]
                delegate: Row {
                    required property var modelData
                    spacing: 6
                    Rectangle { width: 12; height: 12; radius: 6; color: parent.modelData[0]; anchors.verticalCenter: parent.verticalCenter }
                    QQC2.Label { text: parent.modelData[1] + ": " + (parent.modelData[2] !== null && parent.modelData[2] !== undefined ? parent.modelData[2] + " Wh" : "–") }
                }
            }
        }
    }
    Card {
        title: "At a glance"
        Reading { name: "Charge"; value: (app.battery.percent || 0) + "%" + (app.battery.state ? ", " + app.battery.state.toLowerCase() : "") }
        Reading { name: "Time"; value: app.timeLeft; visible: app.timeLeft !== "" }
        Reading { name: "Capacity left"; value: (app.battery.health || "–") + "% of new"; visible: !!app.battery.health }
        Reading { name: "Charge cycles"; value: page.b.cycles || ""; visible: !!page.b.cycles }
        Reading { name: "Power in or out"; value: page.b.watts + " W"; visible: page.b.watts > 0 }
        Reading { name: "Temperature"; value: page.b.temp + " °C"; visible: !!page.b.temp }
        Reading { name: "Type"; value: page.b.chemistry || ""; visible: !!page.b.chemistry }
        Reading { name: "Charger"; value: app.battery.charger ? "Plugged in" : "Not plugged in" }
    }
    Card {
        title: "Charging"
        visible: app.shown("charge_limit") || app.shown("rapid_charge") || app.shown("usb_charging")
        SwitchLine {
            key: "charge_limit"
            name: "Charge limit"
            about: info.level ? (info.on ? "Stops at " + info.level + "% so the battery lasts more years. Turn it off before a trip."
                                         : "Off, so it charges to 100%. A limit makes the battery last more years.")
                   : app.isLegion ? "Starts charging at 75% and stops at 80%, so the battery lasts more years. Turn it off before a trip."
                   : "Stops charging early so the battery lasts more years. The laptop decides the level; turn it off before a trip."
        }
        Line {
            visible: !!app.sw("charge_limit").level && app.sw("charge_limit").on === true
            name: "Stop charging at"
            about: "60% is best while it's nearly always plugged in."
            Pick {
                id: chargeLevel
                objectName: "chargeLevel"
                readonly property var levels: [60, 80]
                readonly property int now: levels.indexOf(app.sw("charge_limit").level)
                implicitWidth: 100
                model: ["60%", "80%"]
                enabled: app.busy === ""
                currentIndex: now
                displayText: currentIndex >= 0 ? currentText : (app.sw("charge_limit").level || "") + "%"
                Accessible.name: "Stop charging at"
                onActivated: function (i) { app.change("charge_level", "charge-level " + levels[i]) }
                Connections {
                    target: app
                    function onTickChanged() { if (!chargeLevel.popup.visible) chargeLevel.currentIndex = chargeLevel.now }
                }
            }
        }
        SwitchLine { key: "rapid_charge"; name: "Rapid charging"; about: "Charges faster, but wears the battery more. Turning it on turns the charge limit off." }
        SwitchLine { key: "usb_charging"; name: "USB charging while off"; about: "The always-on USB port keeps charging your phone when the laptop is off or asleep." }
    }
}
