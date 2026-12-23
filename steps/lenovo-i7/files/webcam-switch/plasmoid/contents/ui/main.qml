import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasma5support as P5Support

// Webcam Switch: click the icon to turn the camera on or off.
// It only runs /usr/local/bin/webcam ("state" to read, "toggle" through sudo to switch).
PlasmoidItem {
    id: root

    property string camState: "unknown"     // on, off, none or unknown
    property string lastError: ""
    property bool busy: false
    readonly property bool isOn: camState === "on"
    readonly property bool isOff: camState === "off"

    readonly property string stateCmd: "/usr/local/bin/webcam state"
    readonly property string toggleCmd: "sudo -n /usr/local/bin/webcam toggle"

    P5Support.DataSource {
        id: exec
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) {
            if (source === root.stateCmd) {
                const s = String(data["stdout"] || "").trim()
                root.camState = (s === "on" || s === "off" || s === "none") ? s : "unknown"
            } else if (source === root.toggleCmd) {
                root.busy = false
                const out = String(data["stdout"] || "").trim()
                console.warn("Webcam Switch: toggle exit", data["exit code"], out, String(data["stderr"] || "").trim())
                if (out !== "") exec.run("notify-send -a 'Webcam Switch' -i camera-web 'Webcam' " + root.q(out))
                root.lastError = data["exit code"] === 0 ? ""
                    : (String(data["stderr"] || "").indexOf("password") >= 0
                       ? "The sudo rule for webcam is missing: run Set up this laptop in Checkup, or install.sh again"
                       : String(data["stderr"] || data["stdout"] || "Switching failed").trim())
                refreshSoon.restart()
            }
            disconnectSource(source)
        }
        function run(cmd) { connectSource(cmd) }
    }

    function q(t) { return "'" + String(t).replace(/'/g, "'\\''") + "'" }

    function toggle() {
        console.warn("Webcam Switch: clicked, state", camState, "busy", busy)
        if (busy || camState === "none") return
        busy = true
        busyReset.restart()
        exec.run(toggleCmd)
    }

    Timer {
        interval: 3000
        running: true; repeat: true; triggeredOnStart: true
        onTriggered: exec.run(root.stateCmd)
    }
    Timer { id: busyReset; interval: 5000; onTriggered: root.busy = false }   // never stay stuck
    Timer { id: refreshSoon; interval: 300; onTriggered: exec.run(root.stateCmd) }

    // Like KDE's own Show Desktop button: the "full" view is the button itself,
    // shown inline in the panel, on the desktop and in plasmawindowed.
    preferredRepresentation: fullRepresentation
    compactRepresentation: fullRepresentation
    Plasmoid.icon: "camera-web"
    Plasmoid.status: PlasmaCore.Types.ActiveStatus
    toolTipMainText: isOn ? "Camera on" : isOff ? "Camera off" : camState === "none" ? "No camera" : "Webcam Switch"
    toolTipSubText: lastError !== "" ? lastError
        : isOn ? "Click to turn the camera off"
        : isOff ? "Click to turn the camera on. Apps can't see it, and it stays off after a reboot."
        : camState === "none" ? "The physical camera switch is off, or the camera isn't connected"
        : "webcam isn't installed in /usr/local/bin"

    fullRepresentation: MouseArea {
        id: area
        // explicit size hints: the panel gives the height, this sets the width
        Layout.minimumWidth: Kirigami.Units.iconSizes.small
        Layout.minimumHeight: Kirigami.Units.iconSizes.small
        Layout.preferredWidth: Math.max(height, Kirigami.Units.iconSizes.smallMedium)
        Layout.preferredHeight: Math.max(width, Kirigami.Units.iconSizes.smallMedium)
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton
        onClicked: root.toggle()

        Kirigami.Icon {
            id: icon
            anchors.fill: parent
            anchors.margins: Math.round(Math.min(parent.width, parent.height) / 10)
            // shipped with the widget, so it shows whatever the icon theme is
            source: Qt.resolvedUrl("../icons/webcam.svg")
            isMask: true
            color: Kirigami.Theme.textColor
            active: area.containsMouse
            opacity: root.isOn ? 1.0 : (root.isOff ? 0.85 : 0.35)
        }
        // red slash when the camera is off
        Rectangle {
            visible: root.isOff
            anchors.centerIn: icon
            width: Math.min(icon.width, icon.height) * 1.15
            height: Math.max(2, Math.round(icon.height / 8))
            radius: height / 2
            rotation: -45
            color: Kirigami.Theme.negativeTextColor
            border.color: Kirigami.Theme.backgroundColor
            border.width: 1
        }
        // green dot when it's on
        Rectangle {
            visible: root.isOn
            width: Math.max(5, icon.width / 3); height: width; radius: width / 2
            anchors.right: icon.right; anchors.bottom: icon.bottom
            color: Kirigami.Theme.positiveTextColor
            border.color: Kirigami.Theme.backgroundColor; border.width: 1
        }
    }
}
