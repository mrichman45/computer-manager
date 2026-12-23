import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

Sheet {
    id: page
    title: "Home"
    readonly property bool wide: width > 900
    GridLayout {
        Layout.fillWidth: true
        columns: page.wide ? 3 : 1
        columnSpacing: 20; rowSpacing: 20
        Card {
            title: app.running ? app.st.laptop.name : ""
            Layout.fillHeight: true
            Layout.preferredWidth: 2
            Repeater {
                model: app.device.filter(function (d) { return ["Serial number", "Machine type", "BIOS version"].indexOf(d.name) >= 0 })
                delegate: RowLayout {
                    required property var modelData
                    Layout.fillWidth: true
                    QQC2.Label { text: parent.modelData.name; color: app.dim; Layout.fillWidth: true }
                    QQC2.Label { text: parent.modelData.value; font.weight: Font.DemiBold }
                    Copy { text: parent.modelData.value; what: parent.modelData.name }
                }
            }
            Item { Layout.fillHeight: true }
            Pill { text: "Device details"; onClicked: app.page = "details" }
        }
        Card {
            title: "Battery"
            visible: app.hasBattery
            Layout.fillHeight: true
            Layout.preferredWidth: 1
            Ring {
                Layout.alignment: Qt.AlignHCenter
                value: (app.battery.percent || 0) / 100
                text: app.battery.percent !== null && app.battery.percent !== undefined ? app.battery.percent + "%" : "–"
                label: app.battery.charger ? "Plugged in" : ""
            }
            QQC2.Label { text: app.timeLeft; color: app.dim; Layout.alignment: Qt.AlignHCenter; visible: text !== "" }
        }
        Card {
            title: "Drives"
            Layout.fillHeight: true
            Layout.preferredWidth: 1
            Repeater { model: app.drives; delegate: DriveLine { } }
        }
    }
    Card {
        title: "Power mode"
        visible: (app.st.modes || []).length > 0
        ModePicker { }
    }
    GridLayout {
        Layout.fillWidth: true
        columns: page.wide ? 2 : 1
        columnSpacing: 20; rowSpacing: 20
        Card {
            title: "Quick settings"
            visible: ["charge_limit", "camera", "touchpad", "fn_lock"].some(function (k) { return app.sw(k).available }) || app.sw("keyboard_light").on === true
            Layout.preferredWidth: 1
            SwitchLine { key: "charge_limit"; name: "Charge limit"; visible: info.available }
            SwitchLine { key: "camera"; name: "Camera"; visible: info.available }
            SwitchLine { key: "touchpad"; name: "Touchpad"; visible: info.available }
            SwitchLine { key: "fn_lock"; name: "Fn lock"; visible: info.available }
            Line {
                visible: app.sw("keyboard_light").on === true
                name: "Keyboard lighting"
                LookPicker { }
            }
        }
        Card {
            title: "Tools"
            Layout.preferredWidth: 1
            GridLayout {
                Layout.fillWidth: true
                columns: 3
                rowSpacing: 16
                Repeater {
                    model: app.pages.filter(function (p) { return ["light", "macro", "updates", "setup", "test", "diagnostics", "power", "performance"].indexOf(p.key) >= 0 && p.show })
                    delegate: QQC2.AbstractButton {
                        id: tile
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1
                        text: modelData.label
                        onClicked: app.page = modelData.key
                        contentItem: ColumnLayout {
                            spacing: 6
                            Rectangle {
                                Layout.alignment: Qt.AlignHCenter
                                implicitWidth: 52; implicitHeight: 52; radius: 26
                                color: tile.hovered || tile.visualFocus ? app.selected : "transparent"
                                border.width: 2; border.color: app.accent
                                QQC2.Button {
                                    anchors.centerIn: parent
                                    enabled: false; background: null; padding: 0
                                    icon { name: tile.modelData.icon; width: 24; height: 24; color: app.accent }
                                }
                            }
                            QQC2.Label { text: tile.text; Layout.alignment: Qt.AlignHCenter }
                        }
                    }
                }
            }
        }
    }
}
