import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PlasmaComponents
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasma5support as P5Support

// Computer Manager panel widget: the power mode, and in the popup the four modes, temperatures and fans, and a button
// for the app (app/qml/Main.qml). Closed, it only reads the kernel's power mode; the full status is asked for while
// the popup is open.
PlasmoidItem {
    id: root

    property var st: ({ service: "starting" })
    property string mode: ""
    property string error: ""
    property bool busy: false
    property int tick: 0
    readonly property bool running: st.service === "running"
    readonly property var sensors: st.sensors || ({ fans: [] })
    readonly property var profiles: ({ "low-power": "quiet", "quiet": "quiet", "balanced": "balanced",
        "balanced-performance": "performance", "performance": "performance", "custom": "custom", "max-power": "extreme",
        "eco": "quiet", "comfort": "balanced", "sport": "performance", "turbo": "turbo" })
    readonly property var modes: [
        { key: "quiet", label: "Quiet", color: "#1e88e5" }, { key: "balanced", label: "Balanced", color: "#ffffff" },
        { key: "performance", label: "Performance", color: "#e53935" }, { key: "custom", label: "Custom", color: "#8e24aa" },
        { key: "turbo", label: "Turbo", color: "#fb8c00" }
    ]
    readonly property var modeInfo: modes.filter(function (m) { return m.key === root.mode })[0]
                                    || { label: mode ? mode : "Unknown", color: "#808080" }
    readonly property string summary: {
        if (!running) return ""
        var parts = []
        var gpu = st.msi ? "NVIDIA" : "RTX"
        if (sensors.cpu_temp) parts.push("CPU " + sensors.cpu_temp + " °C")
        if (st.rtx) parts.push(st.rtx === "suspended" ? gpu + " asleep" : st.rtx === "off" ? gpu + " off"
                   : sensors.gpu_temp ? gpu + " " + sensors.gpu_temp + " °C" : gpu + " awake")
        if (sensors.fans.length) parts.push("fans " + sensors.fans.slice(0, 2).map(function (f) { return f.rpm }).join(" / ") + " rpm")
        return parts.join(" · ")
    }
    function openApp() {
        exec.run("(kstart --application computer-manager || computer-manager) >/dev/null 2>&1 &")
        root.expanded = false
    }

    readonly property string statusCmd: "computerctl status --json"
    readonly property string modeCmd: "cat /sys/devices/platform/msi-ec/shift_mode /sys/firmware/acpi/platform_profile 2>/dev/null | head -n 1"
    P5Support.DataSource {
        id: exec
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) {
            disconnectSource(source)
            var out = data["stdout"]
            if (source === root.modeCmd) {
                root.mode = root.profiles[String(out).trim()] || ""
            } else if (source === root.statusCmd) {
                try { root.st = JSON.parse(out) } catch (e) { root.st = { service: "not running", error: "computerctl didn't answer" } }
                if (root.st.mode) root.mode = root.st.mode
                root.tick++
            } else if (source.indexOf("computerctl ") === 0) {
                root.busy = false
                var r = null
                try { r = JSON.parse(out) } catch (e) { }
                root.error = r && r.ok ? "" : "Not changed: " + (r && r.error ? r.error : "computerctl didn't answer")
                exec.run(root.statusCmd)
            }
        }
        function run(cmd) { connectSource(cmd) }
    }
    Timer {
        interval: root.expanded ? 2000 : 5000
        running: true; repeat: true; triggeredOnStart: true
        onTriggered: if (!root.busy) exec.run(root.expanded ? root.statusCmd : root.modeCmd)
    }
    onExpandedChanged: {
        error = ""
        if (expanded) exec.run(statusCmd)
    }

    Plasmoid.icon: "computer-laptop"
    Plasmoid.status: PlasmaCore.Types.ActiveStatus
    toolTipMainText: modeInfo.label + " mode"
    toolTipSubText: "Middle-click to open Computer Manager"

    // --- panel icon: the dot is the power button's colour in this mode
    compactRepresentation: MouseArea {
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton
        onClicked: function (mouse) {
            if (mouse.button === Qt.MiddleButton) root.openApp()
            else root.expanded = !root.expanded
        }
        Kirigami.Icon {
            anchors.centerIn: parent
            width: Math.min(parent.width, parent.height); height: width
            source: "computer-laptop"
            Rectangle {
                width: parent.width / 3; height: width; radius: width / 2
                anchors.right: parent.right; anchors.bottom: parent.bottom
                color: root.modeInfo.color
                border.color: "#404040"; border.width: 1
            }
        }
    }

    fullRepresentation: ColumnLayout {
        Layout.preferredWidth: Kirigami.Units.gridUnit * 22
        Layout.minimumWidth: Kirigami.Units.gridUnit * 18
        spacing: Kirigami.Units.largeSpacing

        Kirigami.Heading { level: 3; text: root.running ? "Power mode" : "Computer Manager isn't running" }
        PlasmaComponents.Label {
            visible: !root.running && !!root.st.error
            Layout.fillWidth: true; wrapMode: Text.Wrap; opacity: 0.8
            text: root.st.error || ""
        }
        GridLayout {
            visible: root.running
            columns: 2
            Layout.fillWidth: true
            Repeater {
                model: root.modes
                delegate: PlasmaComponents.Button {
                    id: modeButton
                    required property var modelData
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    visible: (root.st.modes || []).indexOf(modelData.key) >= 0
                    enabled: !root.busy && !(root.st.blocked || {})[modelData.key]
                    checkable: true
                    checked: root.mode === modelData.key
                    text: modelData.label
                    onClicked: {
                        checked = root.mode === modelData.key
                        if (checked) return
                        root.busy = true
                        root.error = ""
                        exec.run("computerctl mode " + modelData.key + " --json")
                    }
                    Connections {
                        target: root
                        function onTickChanged() { modeButton.checked = root.mode === modeButton.modelData.key }
                    }
                }
            }
        }
        PlasmaComponents.Label {             // why a mode can't be chosen now
            visible: root.running && text !== ""
            Layout.fillWidth: true; wrapMode: Text.Wrap; opacity: 0.8
            text: Object.values(root.st.blocked || {}).join(" ")
        }
        PlasmaComponents.Label {
            visible: text !== ""
            Layout.fillWidth: true; wrapMode: Text.Wrap
            text: root.summary
        }
        PlasmaComponents.Label {
            visible: root.running && root.st.switches.fan_full.on === true
            text: "Fans are set to full speed"
        }
        PlasmaComponents.Button {
            readonly property var cam: root.running && root.st.switches.camera ? root.st.switches.camera : ({ available: false })
            visible: cam.available
            enabled: !root.busy
            Layout.fillWidth: true
            icon.name: cam.on ? "camera-on" : "camera-off"
            text: cam.on ? "Camera is on. Turn it off" : "Camera is off. Turn it on"
            onClicked: {
                root.busy = true
                root.error = ""
                exec.run("computerctl set camera " + (cam.on ? "off" : "on") + " --json")
            }
        }
        PlasmaComponents.Button {
            readonly property var light: root.running && root.st.light ? root.st.light : ({ looks: [], current: "" })
            visible: root.running && !!root.st.switches.keyboard_light && root.st.switches.keyboard_light.on === true && light.looks.length > 0
            enabled: !root.busy
            Layout.fillWidth: true
            icon.name: "input-keyboard"
            text: "Keyboard: " + (light.looks.filter(function (l) { return l.key === light.current }).map(function (l) { return l.label })[0] || light.current) + ". Next look"
            onClicked: {
                root.busy = true
                root.error = ""
                exec.run("computerctl light next --json")
            }
        }
        PlasmaComponents.Label {
            visible: root.error !== ""
            Layout.fillWidth: true; wrapMode: Text.Wrap
            color: Kirigami.Theme.negativeTextColor
            text: root.error
        }
        PlasmaComponents.Button {
            Layout.alignment: Qt.AlignRight
            text: "Open Computer Manager"
            icon.name: "configure"
            onClicked: root.openApp()
        }
        Item { Layout.fillHeight: true }
    }
}
