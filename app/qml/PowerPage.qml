import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

Sheet {
    id: page
    title: "Power"
    widest: 820
    readonly property var b: app.st.battery_details || ({})
    Card {
        title: "No battery found"
        visible: !app.hasBattery
        note: "This is a laptop, but Linux sees no battery in it: it's been taken out, or it's broken. The battery's settings come back by themselves when there is one."
    }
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
        visible: app.hasBattery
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
    Card {
        id: cal
        objectName: "calibration"
        readonly property var c: app.st.calibration || null          // null without a battery
        readonly property bool on: !!c && c.running
        readonly property var names: ({ charge: "Charge to 100%", unplug: "Unplug the charger", drain: "Run down to 6%", plug: "Plug the charger in", recharge: "Charge to 100% again" })
        property bool sure: false
        visible: !!c
        title: on ? "Battery calibration: " + c.title.charAt(0).toLowerCase() + c.title.slice(1) : "Battery calibration"
        note: on ? c.text : "Teaches the battery's meter where full and empty are. Worth doing when the percentage jumps or the laptop turns off with charge left, at most every few months: it wears the battery a little, and it doesn't bring back lost capacity."
        Repeater {
            model: cal.on ? cal.c.steps : []
            delegate: RowLayout {
                id: line
                required property string modelData
                required property int index
                readonly property int at: cal.on ? cal.c.steps.indexOf(cal.c.step) : 0
                spacing: 12
                Rectangle {
                    implicitWidth: 22; implicitHeight: 22; radius: 11
                    color: line.index === line.at ? app.accent : "transparent"
                    border { width: 2; color: line.index < line.at ? app.good : line.index === line.at ? app.accent : app.dim }
                    QQC2.Label { anchors.centerIn: parent; text: line.index < line.at ? "✓" : line.index + 1; font.bold: true; font.pixelSize: 12; color: line.index === line.at ? "#10131c" : parent.border.color }
                }
                QQC2.Label { text: cal.names[line.modelData]; color: line.index === line.at ? app.fg : app.dim; font.weight: line.index === line.at ? Font.DemiBold : Font.Normal
                    Accessible.name: text + (line.index < line.at ? ", done" : line.index === line.at ? ", now" : "") }
            }
        }
        QQC2.Label {
            visible: cal.on
            text: "The charge limit is off until it's done. Sleep and restarts only pause it."
            color: app.dim; wrapMode: Text.Wrap; Layout.fillWidth: true
        }
        QQC2.Label {
            visible: cal.sure && !cal.on
            text: (cal.c && cal.c.auto ? "This takes about 6 to 8 hours" : "This takes most of a day") + ". You unplug and plug in when a notice asks for it, and can use the laptop meanwhile. Save your work often while the battery runs down. The charge limit goes off and comes back by itself."
            color: "#ffc36b"; wrapMode: Text.Wrap; Layout.fillWidth: true
        }
        QQC2.Label {
            visible: !cal.on && !!cal.c && !!cal.c.last
            text: cal.c && cal.c.last ? "Last done " + new Date(cal.c.last.when * 1000).toLocaleDateString(Qt.locale(), Locale.ShortFormat) + (cal.c.last.after ? "; capacity then " + cal.c.last.after + "% of new." : ".") : ""
            color: app.dim; wrapMode: Text.Wrap; Layout.fillWidth: true
        }
        Line {
            visible: cal.on || cal.sure
            name: "Run the battery down by itself"
            about: "Once it's unplugged, keeps the processor busy enough to empty a full battery in about 3½ hours. Your own work goes first, and it eases off when the laptop gets hot. Off: just use the laptop."
            Toggle {
                objectName: "calAuto"
                checked: !!cal.c && cal.c.auto === true
                enabled: app.busy === ""
                Accessible.name: "Run the battery down by itself"
                onToggled: app.change("calibration_auto", "calibrate auto " + (checked ? "on" : "off"))
                id: calAuto
                Connections {
                    target: app
                    function onTickChanged() { calAuto.checked = !!cal.c && cal.c.auto === true }
                }
            }
        }
        RowLayout {
            Pill { objectName: "calStart"; visible: !cal.on; strong: cal.sure; enabled: app.busy === ""; text: cal.sure ? "Start now" : "Calibrate the battery"
                onClicked: { if (cal.sure) app.change("calibration", "calibrate start"); cal.sure = !cal.sure } }
            Pill { visible: cal.sure && !cal.on; text: "Cancel"; onClicked: cal.sure = false }
            Pill { objectName: "calStop"; visible: cal.on; enabled: app.busy === ""; text: "Stop"; onClicked: app.change("calibration", "calibrate stop") }
        }
    }
    LiveCard { visible: app.hasBattery }
}
