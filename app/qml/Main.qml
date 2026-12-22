import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import QtQuick.Dialogs as Dialogs
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasma5support as P5Support

// Laptop Control: the settings app. It only runs `laptopctl`. It asks for the status every 2 s while its window is
// showing, and not at all while it's minimised or closed.
Kirigami.ApplicationWindow {
    id: root
    title: "Laptop Control"
    width: Kirigami.Units.gridUnit * 38
    height: Kirigami.Units.gridUnit * 44
    minimumWidth: Kirigami.Units.gridUnit * 26
    minimumHeight: Kirigami.Units.gridUnit * 24
    visible: true

    property var st: ({ service: "starting" })
    property int tick: 0                 // goes up with every answer, so switches show what the laptop says
    property string busy: ""             // the setting being changed
    property string error: ""
    readonly property bool running: st.service === "running"
    readonly property bool isMsi: running && st.msi === true
    readonly property var kbdLight: st.kbd_backlight || ({ available: false })
    readonly property bool isLegion: running && st.laptop.legion === true
    // a Legion explains what its driver is missing; other laptops only show what they have
    function shown(key) { return isLegion || sw(key).available }
    readonly property var switches: st.switches || ({})
    readonly property var limits: sw("power_limits")
    readonly property var graphics: st.graphics || ({ available: false })
    readonly property var sensors: st.sensors || ({ fans: [] })
    readonly property var battery: st.battery || ({})
    readonly property var modes: [
        { key: "quiet", label: "Quiet", dot: "#1e88e5", tip: "Blue light. Lowest noise and speed." },
        { key: "balanced", label: "Balanced", dot: "#ffffff", tip: "White light. For everyday use." },
        { key: "performance", label: "Performance", dot: "#e53935", tip: "Red light. Full speed." },
        { key: "custom", label: "Custom", dot: "#8e24aa", tip: "Purple light. Full speed, with the fans' higher speed limit." },
        { key: "turbo", label: "Turbo", dot: "#fb8c00", tip: "" }
    ]

    function sw(key) { return switches[key] || { available: false, on: null } }
    function change(what, args) {
        busy = what
        error = ""
        exec.run("laptopctl " + args + " --json")
    }
    function refresh() { exec.run(statusCmd) }
    // keyboard lighting: the looks, by the key laptopctl knows them by
    readonly property var noLight: ({ looks: [], current: "auto", now: {}, error: "" })
    property var light: noLight          // only replaced when it changes, so open lists aren't disturbed every 2 s
    readonly property var pickable: light.looks.filter(function (l) { return l.key !== "battery" && l.key !== "game" })
    function look(key) { return light.looks.filter(function (l) { return l.key === key })[0] || null }
    readonly property string statusCmd: "laptopctl status --json"

    P5Support.DataSource {
        id: exec
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) {
            disconnectSource(source)
            var r = null
            try { r = JSON.parse(data["stdout"]) } catch (e) { }
            if (source === root.statusCmd) {
                root.st = r || { service: "not running", error: "laptopctl didn't answer" }
                var l = root.st.light || root.noLight
                if (JSON.stringify(l) !== JSON.stringify(root.light)) root.light = l
                root.tick++
                return
            }
            root.busy = ""
            if (!r || !r.ok) root.error = "Not changed: " + (r && r.error ? r.error : "laptopctl didn't answer")
            root.refresh()
        }
        function run(cmd) { connectSource(cmd) }
    }
    Timer {
        interval: 2000
        repeat: true; triggeredOnStart: true
        running: root.visible && root.visibility !== Window.Minimized
        onTriggered: if (root.busy === "") root.refresh()
    }

    component Section: Kirigami.Heading {
        level: 3
        Layout.fillWidth: true
        Layout.topMargin: Kirigami.Units.largeSpacing
    }
    component Row_: RowLayout {          // name and explanation on the left, the control on the right
        id: line
        property string name
        property string about
        property bool available: true
        default property alias control: slot.data
        Layout.fillWidth: true
        spacing: Kirigami.Units.largeSpacing
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 0
            opacity: line.available ? 1 : 0.6
            QQC2.Label { text: line.name; Layout.fillWidth: true; wrapMode: Text.Wrap }
            QQC2.Label {
                text: line.available ? line.about : "The driver on this laptop doesn't offer this."
                visible: text !== ""
                Layout.fillWidth: true; wrapMode: Text.Wrap
                opacity: 0.7
                font.pointSize: Kirigami.Theme.defaultFont.pointSize * 0.9
            }
        }
        RowLayout { id: slot; Layout.alignment: Qt.AlignVCenter }
    }
    component SwitchRow: Row_ {
        id: row
        property string key
        readonly property var info: root.sw(key)
        available: info.available
        visible: root.shown(key)
        QQC2.Switch {
            id: toggle
            objectName: row.key
            enabled: row.info.available && row.info.on !== null && root.busy === ""
            Accessible.name: row.name
            checked: row.info.on === true
            onToggled: root.change(row.key, "set " + row.key + " " + (checked ? "on" : "off"))
            Connections {
                target: root
                function onTickChanged() { toggle.checked = row.info.on === true }
            }
        }
    }
    component ColorButton: QQC2.Button {
        id: colorButton
        property color value: "white"
        signal picked(string hex)
        implicitWidth: Kirigami.Units.gridUnit * 5
        contentItem: Rectangle {
            implicitHeight: Kirigami.Units.gridUnit
            radius: 3
            color: colorButton.value
            opacity: colorButton.enabled ? 1 : 0.3
            border.width: 1
            border.color: Kirigami.Theme.disabledTextColor
        }
        onClicked: {
            colorDialog.target = colorButton
            colorDialog.selectedColor = value
            colorDialog.open()
        }
    }
    component Reading: ColumnLayout {
        property string name
        property string value
        spacing: 0
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        QQC2.Label { text: parent.value; font.bold: true; font.pointSize: Kirigami.Theme.defaultFont.pointSize * 1.2 }
        QQC2.Label { text: parent.name; opacity: 0.7; Layout.fillWidth: true; elide: Text.ElideRight }
    }

    Dialogs.ColorDialog {
        id: colorDialog
        property var target: null
        onAccepted: {
            target.value = selectedColor
            target.picked(String(selectedColor).slice(-6))
        }
    }

    // The looks' editor. Changes go to the keyboard while you make them.
    QQC2.Dialog {
        id: lightDialog
        objectName: "lightDialog"
        property string key: "auto"
        property var pending: ({})       // settings not sent yet
        property bool loading: false
        readonly property var now: root.look(key)
        readonly property string effect: effectBox.currentValue || ""
        readonly property var effects: [["wave", "Wave"], ["breathing", "Breathing"], ["rainbow", "Rainbow"],
            ["colorshift", "Color shift"], ["static", "Static"], ["visualizer", "Music visualizer"], ["off", "Off"]]
        parent: QQC2.Overlay.overlay
        anchors.centerIn: parent
        width: Math.min(root.width - Kirigami.Units.gridUnit * 2, Kirigami.Units.gridUnit * 30)
        modal: true
        title: "Keyboard lighting"
        standardButtons: QQC2.Dialog.Close

        function show() { root.error = ""; key = root.light.current; fill(); open() }
        function set(name, value) {
            if (loading) return
            var p = pending
            p[name] = value
            pending = p
            sendLater.restart()
        }
        function fill() {
            if (!now || sendLater.running) return
            loading = true
            lookBox.currentIndex = root.light.looks.map(function (l) { return l.key }).indexOf(key)
            effectBox.currentIndex = effects.map(function (e) { return e[0] }).indexOf(now.effect)
            color1.value = now.color
            color2.value = now.color2
            if (!speed.pressed) speed.value = now.speed
            if (!bright.pressed) bright.value = now.brightness
            typedBox.currentIndex = ["off", "glow", "ripple"].indexOf(now.reactive)
            rainbowKeys.checked = now.reactive_color === "rainbow"
            if (now.reactive_color !== "rainbow") typedColor.value = now.reactive_color
            if (!fade.pressed) fade.value = now.fade
            loading = false
        }
        function choose(k) {
            if (Object.keys(pending).length) return      // the last change to the other look goes first
            key = k
            fill()
            if (k !== "battery" && k !== "game") root.change("light", "light " + k)
        }
        onClosed: newRow.visible = false
        Connections {
            target: root
            function onTickChanged() { if (lightDialog.visible) lightDialog.fill() }
        }
        Timer {
            id: sendLater
            interval: 250
            repeat: true                                 // one command at a time
            onTriggered: {
                if (root.busy !== "") return
                stop()
                var args = Object.keys(lightDialog.pending).map(function (k) { return k + "=" + lightDialog.pending[k] })
                lightDialog.pending = ({})
                if (args.length) root.change("light", "light edit " + lightDialog.key + " " + args.join(" "))
            }
        }

        ColumnLayout {
            width: lightDialog.availableWidth
            spacing: Kirigami.Units.largeSpacing
            Kirigami.InlineMessage {
                Layout.fillWidth: true
                visible: root.error !== ""
                type: Kirigami.MessageType.Error
                text: root.error
            }
            RowLayout {
                QQC2.ComboBox {
                    id: lookBox
                    Layout.fillWidth: true
                    enabled: !sendLater.running
                    textRole: "label"
                    valueRole: "key"
                    model: root.light.looks
                    onModelChanged: Qt.callLater(lightDialog.fill)
                    Accessible.name: "Look to change"
                    onActivated: lightDialog.choose(currentValue)
                }
                QQC2.Button {
                    text: "New…"
                    icon.name: "list-add"
                    onClicked: { newRow.visible = true; newName.text = ""; newName.forceActiveFocus() }
                }
                QQC2.Button {
                    text: "Delete"
                    icon.name: "edit-delete"
                    visible: !!lightDialog.now && lightDialog.now.own
                    onClicked: {
                        var gone = lightDialog.key
                        lightDialog.key = "auto"
                        root.change("light", "light delete " + gone)
                    }
                }
            }
            RowLayout {
                id: newRow
                visible: false
                QQC2.TextField {
                    id: newName
                    Layout.fillWidth: true
                    placeholderText: "Name of the new look"
                    validator: RegularExpressionValidator { regularExpression: /[A-Za-z0-9_ ]{1,30}/ }
                    onAccepted: create.clicked()
                }
                QQC2.Button {
                    id: create
                    text: "Create"
                    enabled: newName.text.trim() !== "" && root.busy === ""
                    onClicked: {
                        if (!enabled) return
                        var k = newName.text.trim().toLowerCase().split(/\s+/).join("_")
                        root.change("light", "light new " + k + " " + lightDialog.key)
                        lightDialog.key = k
                        newRow.visible = false
                    }
                }
            }
            QQC2.Label {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                opacity: 0.7
                text: lightDialog.key === "auto" ? "Used when you haven't picked another look. On battery, “On battery” takes over."
                      : lightDialog.key === "battery" ? "Used on battery while the picked look is Default. A still look uses the least power."
                      : lightDialog.key === "game" ? "Used while a Steam game runs, whatever look is picked."
                      : "The keyboard shows it while you change it."
            }
            GridLayout {
                columns: 2
                columnSpacing: Kirigami.Units.largeSpacing
                rowSpacing: Kirigami.Units.smallSpacing
                Layout.fillWidth: true
                QQC2.Label { text: "Effect" }
                QQC2.ComboBox {
                    id: effectBox
                    objectName: "effectBox"
                    Layout.fillWidth: true
                    textRole: "label"
                    valueRole: "key"
                    model: lightDialog.effects.map(function (e) { return { key: e[0], label: e[1] } })
                    Accessible.name: "Effect"
                    onActivated: lightDialog.set("effect", currentValue)
                }
                QQC2.Label { text: "Color"; visible: color1.visible }
                RowLayout {
                    ColorButton {
                        id: color1
                        visible: ["wave", "breathing", "static", "visualizer"].indexOf(lightDialog.effect) >= 0
                        Accessible.name: "Color"
                        onPicked: function (hex) { lightDialog.set("color", hex) }
                    }
                    QQC2.Label { text: "and"; visible: color2.visible }
                    ColorButton {
                        id: color2
                        visible: lightDialog.effect === "breathing"
                        Accessible.name: "Second color"
                        onPicked: function (hex) { lightDialog.set("color2", hex) }
                    }
                }
                QQC2.Label { text: "Speed"; visible: speed.visible }
                QQC2.Slider {
                    id: speed
                    visible: ["static", "off", "visualizer"].indexOf(lightDialog.effect) < 0
                    Layout.fillWidth: true
                    from: 0.1; to: 4; stepSize: 0.1
                    Accessible.name: "Speed"
                    onMoved: lightDialog.set("speed", value.toFixed(2))
                }
                QQC2.Label { text: "Brightness"; visible: bright.visible }
                QQC2.Slider {
                    id: bright
                    visible: lightDialog.effect !== "off"
                    Layout.fillWidth: true
                    from: 0.05; to: 1; stepSize: 0.05
                    Accessible.name: "Brightness"
                    onMoved: lightDialog.set("brightness", value.toFixed(2))
                }
                QQC2.Label { text: "Keys you type" }
                QQC2.ComboBox {
                    id: typedBox
                    Layout.fillWidth: true
                    model: ["Nothing", "Light up", "Send out a ripple"]
                    Accessible.name: "Keys you type"
                    onActivated: function (i) { lightDialog.set("reactive", ["off", "glow", "ripple"][i]) }
                }
                QQC2.Label { text: "Their color"; visible: typedBox.currentIndex > 0 }
                RowLayout {
                    visible: typedBox.currentIndex > 0
                    ColorButton {
                        id: typedColor
                        enabled: !rainbowKeys.checked
                        Accessible.name: "Color of typed keys"
                        onPicked: function (hex) { lightDialog.set("reactive_color", hex) }
                    }
                    QQC2.CheckBox {
                        id: rainbowKeys
                        text: "Another color each time"
                        onToggled: lightDialog.set("reactive_color", checked ? "rainbow" : String(typedColor.value).slice(-6))
                    }
                }
                QQC2.Label { text: "Fades out in"; visible: typedBox.currentIndex > 0 }
                RowLayout {
                    visible: typedBox.currentIndex > 0
                    QQC2.Slider {
                        id: fade
                        Layout.fillWidth: true
                        from: 0.1; to: 5; stepSize: 0.1
                        Accessible.name: "Fade time"
                        onMoved: lightDialog.set("fade", value.toFixed(2))
                    }
                    QQC2.Label { text: fade.value.toFixed(1) + " s" }
                }
            }
        }
    }

    QQC2.Dialog {
        id: graphicsDialog
        property string wanted
        parent: QQC2.Overlay.overlay
        anchors.centerIn: parent
        width: Math.min(root.width - Kirigami.Units.gridUnit * 4, Kirigami.Units.gridUnit * 28)
        modal: true
        title: wanted === "discrete" ? "Switch to RTX only?" : "Switch to hybrid graphics?"
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        onAccepted: root.change("graphics", "graphics " + wanted)
        QQC2.Label {
            width: graphicsDialog.availableWidth
            wrapMode: Text.Wrap
            text: (graphicsDialog.wanted === "discrete"
                   ? "The RTX will drive the built-in screen and never sleep, so the battery lasts much less."
                   : "The Intel graphics will drive the built-in screen, and the RTX can sleep when nothing uses it.")
                  + "\n\nIt takes effect after a restart. If the screen stays black after that, change it back in the BIOS setup (F2 while starting)."
        }
    }

    pageStack.initialPage: Kirigami.Page {
        title: "Laptop Control"
        padding: 0
        QQC2.ScrollView {
            id: scroll
            anchors.fill: parent
            contentWidth: availableWidth
            QQC2.ScrollBar.horizontal.policy: QQC2.ScrollBar.AlwaysOff
            ColumnLayout {
                x: Kirigami.Units.gridUnit
                width: scroll.availableWidth - Kirigami.Units.gridUnit * 2
                spacing: Kirigami.Units.largeSpacing

                Item { Layout.preferredHeight: Kirigami.Units.smallSpacing }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    visible: !root.running && root.st.service !== "starting"
                    type: Kirigami.MessageType.Error
                    text: "Can't reach the Laptop Control service: " + (root.st.error || "")
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    visible: root.isLegion && !root.st.driver.legion
                    type: Kirigami.MessageType.Warning
                    text: "The Legion driver isn't loaded, so most settings are missing. In a terminal: sudo modprobe legion_laptop"
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    visible: root.isMsi && !root.st.driver.msi
                    type: Kirigami.MessageType.Warning
                    text: "The MSI driver isn't running, so most settings are missing. In Checkup, apply “MSI fan, power and battery driver”, then restart."
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    visible: root.running && root.st.vantage === true
                    type: Kirigami.MessageType.Warning
                    text: "The old Lenovo Vantage is still installed. In a terminal: sudo laptopctl remove-vantage"
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    visible: root.error !== ""
                    type: Kirigami.MessageType.Error
                    text: root.error
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    visible: root.running
                    spacing: Kirigami.Units.largeSpacing

                    Section { text: "Power mode"; Layout.topMargin: 0 }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.smallSpacing
                        Repeater {
                            model: root.modes
                            delegate: QQC2.Button {
                                id: modeButton
                                required property var modelData
                                Layout.fillWidth: true
                                Layout.preferredWidth: 1
                                visible: (root.st.modes || []).indexOf(modelData.key) >= 0
                                enabled: root.busy === ""
                                checkable: true
                                autoExclusive: false
                                checked: root.st.mode === modelData.key
                                text: modelData.label
                                QQC2.ToolTip.text: modelData.key === "turbo" ? "MSI's fastest mode. Hotter and louder than Performance."
                                                   : !root.limits.available && !root.isMsi ? modelData.tip
                                                   : modelData.key === "quiet" ? "Lowest noise and speed."
                                                   : modelData.key === "performance" ? "Full speed."
                                                   : "For everyday use."
                                QQC2.ToolTip.visible: hovered
                                QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
                                onClicked: {
                                    checked = root.st.mode === modelData.key
                                    if (!checked) root.change("mode", "mode " + modelData.key)
                                }
                                Connections {
                                    target: root
                                    function onTickChanged() { modeButton.checked = root.st.mode === modeButton.modelData.key }
                                }
                                Rectangle {     // the colour of the power button's light in this mode
                                    anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 3 }
                                    height: 3; radius: 1.5
                                    color: modeButton.modelData.dot
                                    border.width: modeButton.modelData.key === "balanced" ? 1 : 0
                                    border.color: Kirigami.Theme.disabledTextColor
                                    visible: modeButton.checked
                                }
                            }
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.largeSpacing
                        Reading { name: "CPU"; value: root.sensors.cpu_temp ? root.sensors.cpu_temp + " °C" : "–" }
                        Reading {
                            visible: root.limits.available && !!root.limits.watts
                            name: "CPU power limit"
                            value: root.limits.watts + " W"
                        }
                        Reading {
                            visible: !!root.st.rtx
                            name: root.isMsi ? "NVIDIA" : "RTX"
                            value: root.st.rtx === "suspended" ? "Asleep" : root.st.rtx === "off" ? "Off"
                                   : root.sensors.gpu_temp ? root.sensors.gpu_temp + " °C" : "Awake"
                        }
                        Repeater {
                            model: root.sensors.fans.slice(0, 2)
                            delegate: Reading {
                                required property var modelData
                                required property int index
                                name: (root.isMsi ? modelData.name : "Fan " + (index + 1)) + " (rpm)"
                                value: modelData.rpm
                            }
                        }
                        Reading {
                            name: root.battery.charger ? "Battery, plugged in" : "Battery"
                            value: root.battery.percent !== null && root.battery.percent !== undefined ? root.battery.percent + "%" : "–"
                        }
                    }
                    SwitchRow {
                        key: "power_limits"
                        visible: info.available
                        name: "Lenovo's power limits"
                        about: info.problem ? "Not in use: " + info.problem
                               : !info.on ? "Off, so the modes barely change the CPU's speed."
                               : info.range ? "This mode allows up to " + info.range[1] + " W, and as little as " + info.range[0] + " W when the laptop gets warm."
                               : "Each mode gets the CPU power Lenovo set for it."
                    }
                    SwitchRow {
                        key: "fan_full"
                        name: "Fans at full speed"
                        about: root.isMsi ? "MSI's Cooler Boost. Loud, but it cools the fastest. Works in every mode."
                               : info.on && info.returns_to && info.returns_to !== "custom"
                               ? "On, in Custom mode. Switching it off goes back to " + info.returns_to + " mode."
                               : "Loud. This laptop only allows it in Custom mode, so it switches to that and back again afterwards. Fn+Q also ends it."
                    }

                    Section { text: "Battery and charging"; visible: root.shown("charge_limit") || root.shown("rapid_charge") || root.shown("usb_charging") }
                    SwitchRow {
                        key: "charge_limit"
                        name: "Charge limit"
                        about: info.level ? (info.on ? "Stops at " + info.level + "% so the battery lasts more years. Turn it off before a trip."
                                                     : "Off, so it charges to 100%. A limit makes the battery last more years.")
                               : "Stops charging early so the battery lasts more years. The laptop decides the level; turn it off before a trip."
                    }
                    Row_ {
                        visible: !!root.sw("charge_limit").level && root.sw("charge_limit").on === true
                        name: "Stop charging at"
                        about: "60% is best while it's nearly always plugged in."
                        QQC2.ComboBox {
                            id: chargeLevel
                            objectName: "chargeLevel"
                            readonly property var levels: [60, 80]
                            readonly property int now: levels.indexOf(root.sw("charge_limit").level)
                            model: ["60%", "80%"]
                            enabled: root.busy === ""
                            currentIndex: now
                            displayText: currentIndex >= 0 ? currentText : (root.sw("charge_limit").level || "") + "%"
                            Accessible.name: "Stop charging at"
                            onActivated: function (i) { root.change("charge_level", "charge-level " + levels[i]) }
                            Connections {
                                target: root
                                function onTickChanged() { if (!chargeLevel.popup.visible) chargeLevel.currentIndex = chargeLevel.now }
                            }
                        }
                    }
                    SwitchRow {
                        key: "rapid_charge"
                        name: "Rapid charging"
                        about: "Charges faster, but wears the battery more. Turning it on turns the charge limit off."
                    }
                    SwitchRow {
                        key: "usb_charging"
                        name: "USB charging while off"
                        about: "The always-on USB port keeps charging your phone when the laptop is off or asleep."
                    }

                    Section { text: "Screen and graphics"; visible: root.shown("overdrive") || root.graphics.available }
                    SwitchRow {
                        key: "overdrive"
                        name: "Display overdrive"
                        about: "Faster pixels, for less blur in games. Can leave light trails behind moving things."
                    }
                    Row_ {
                        name: "Graphics mode"
                        visible: root.isLegion || root.graphics.available
                        available: root.graphics.available
                        about: root.graphics.pending
                               ? "Restart to switch to " + (root.graphics.pending === "discrete" ? "RTX only." : "hybrid.")
                               : root.graphics.mode === "discrete" ? "The RTX drives the screen and never sleeps."
                               : "Intel drives the screen; the RTX sleeps when nothing uses it."
                        QQC2.ComboBox {
                            id: graphicsBox
                            readonly property var keys: ["hybrid", "discrete"]
                            readonly property int now: keys.indexOf(root.graphics.pending || root.graphics.mode)
                            model: ["Hybrid", "RTX only"]
                            enabled: root.graphics.available && root.busy === ""
                            currentIndex: now
                            Accessible.name: "Graphics mode"
                            onActivated: function (i) {
                                currentIndex = now
                                if (i !== now) { graphicsDialog.wanted = keys[i]; graphicsDialog.open() }
                            }
                            Connections {
                                target: root
                                function onTickChanged() { if (!graphicsBox.popup.visible) graphicsBox.currentIndex = graphicsBox.now }
                            }
                        }
                    }

                    Section { text: "Camera and sound"; visible: root.sw("camera").available || root.sw("rtx_audio").available || root.sw("speaker_tuning").available }
                    SwitchRow {
                        key: "camera"
                        visible: info.available
                        name: "Camera"
                        about: root.isMsi ? (info.on ? "Apps can use the camera. Fn+F6 also switches it." : "Off. While it's blocked here, Fn+F6 can't bring it back.")
                               : info.on ? "Apps can use the camera, unless the switch on the laptop's side is off."
                                       : "Off, as if it were unplugged. It stays off after a restart."
                    }
                    SwitchRow {
                        key: "rtx_audio"
                        visible: info.available
                        name: "RTX HDMI audio"
                        about: "Sound through a monitor or TV on the HDMI port. While it's on, the RTX stays awake and uses more battery."
                    }

                    SwitchRow {
                        key: "speaker_tuning"
                        visible: info.available
                        name: "Speaker tuning"
                        about: "MSI's correction for the built-in speakers: less boom and harshness, clearer treble. Headphones are left alone."
                    }

                    Section { text: "Automation"; visible: root.sw("legion_power").available }
                    SwitchRow {
                        key: "legion_power"
                        visible: info.available
                        name: "Power automation"
                        about: "Sets the CPU's speed and power cap, the fans and the RTX for each power mode, on the charger and on battery."
                    }
                    SwitchRow {
                        key: "legion_session"
                        visible: info.available
                        name: "Session automation"
                        about: "Switches sound to headsets and TVs, keeps Steam on the right GPU and reminds you to update."
                    }

                    Section { text: "Keyboard lighting"; visible: root.sw("keyboard_light").available || root.kbdLight.available }
                    Row_ {
                        visible: root.kbdLight.available
                        name: "Keyboard light"
                        about: "The same as KDE's keyboard brightness."
                        QQC2.ComboBox {
                            id: kbdLevel
                            objectName: "kbdLevel"
                            model: ["Off", "Low", "Medium", "High"]
                            enabled: root.busy === ""
                            currentIndex: root.kbdLight.available ? root.kbdLight.level : 0
                            Accessible.name: "Keyboard light"
                            onActivated: function (i) { root.change("kbd_backlight", "kbd-light " + i) }
                            Connections {
                                target: root
                                function onTickChanged() { if (!kbdLevel.popup.visible && root.kbdLight.available) kbdLevel.currentIndex = root.kbdLight.level }
                            }
                        }
                    }
                    SwitchRow {
                        key: "keyboard_light"
                        visible: info.available
                        name: "Lighting effects"
                        about: "Colors and effects for each key and the front light strip. Fn+Space steps through the looks. When switched off, the last colors stay."
                    }
                    Row_ {
                        visible: root.sw("keyboard_light").available && root.sw("keyboard_light").on === true
                        name: "Look"
                        about: root.light.error || root.light.now.error ? "Problem: " + (root.light.error || root.light.now.error)
                               : root.light.now.instead === "game" ? "A game is running, so its own look shows now."
                               : root.light.now.instead === "battery" ? "The laptop is on battery, so that look shows now." : ""
                        QQC2.ComboBox {
                            id: lookPicker
                            objectName: "lookPicker"
                            readonly property int now: root.pickable.map(function (l) { return l.key }).indexOf(root.light.current)
                            textRole: "label"
                            valueRole: "key"
                            model: root.pickable
                            enabled: root.busy === "" && root.pickable.length > 0
                            currentIndex: now
                            Accessible.name: "Look"
                            onActivated: root.change("light", "light " + currentValue)
                            Connections {
                                target: root
                                function onTickChanged() { if (!lookPicker.popup.visible) lookPicker.currentIndex = lookPicker.now }
                            }
                        }
                        QQC2.Button {
                            objectName: "editLooks"
                            text: "Change…"
                            enabled: root.light.looks.length > 0
                            onClicked: lightDialog.show()
                        }
                    }

                    Section { text: "Keyboard and touchpad"; visible: root.shown("fn_lock") || root.shown("win_lock") || root.shown("touchpad") || root.sw("fn_left").available }
                    SwitchRow {
                        key: "fn_left"
                        visible: info.available
                        name: "Fn key on the left"
                        about: "Swaps the Fn and Windows keys: on, Fn is the left one of the two."
                    }
                    SwitchRow {
                        key: "fn_lock"
                        name: "Fn lock"
                        about: "Same as Fn+Esc. Swaps what F1 to F12 do with and without Fn."
                    }
                    SwitchRow {
                        key: "win_lock"
                        name: "Windows key lock"
                        about: "The Windows key does nothing, so it can't interrupt a game."
                    }
                    SwitchRow {
                        key: "touchpad"
                        name: "Touchpad"
                        about: "Same as Fn+F10, which also brings it back."
                    }
                    SwitchRow {
                        key: "lenovo_keys"
                        visible: info.available
                        name: "Lenovo keys"
                        about: "Fn+R changes the refresh rate, Fn+N shows the laptop's details, and the Fn keys get pop-ups as on Windows."
                    }
                    SwitchRow {
                        key: "keyboard_filter"
                        visible: info.available
                        name: "Keyboard filter"
                        about: "Stops worn keys on connected keyboards from typing a letter twice. The laptop's own keyboard isn't filtered."
                    }
                    Row_ {
                        visible: root.sw("keyboard_filter").available && root.sw("keyboard_filter").on === true
                        name: "Filter time"
                        about: "A key that comes back faster than this counts as a bounce. Raise it if letters still double."
                        QQC2.SpinBox {
                            id: filterMs
                            objectName: "filterMs"
                            from: 20; to: 100; stepSize: 5
                            enabled: root.busy === ""
                            value: root.sw("keyboard_filter").ms || 45
                            textFromValue: function (v) { return v + " ms" }
                            valueFromText: function (t) { return parseInt(t) || 45 }
                            Accessible.name: "Filter time"
                            onValueModified: filterLater.restart()
                            Timer { id: filterLater; interval: 800; onTriggered: root.change("filter_ms", "filter-ms " + filterMs.value) }
                            Connections {
                                target: root
                                function onTickChanged() { if (!filterLater.running) filterMs.value = root.sw("keyboard_filter").ms || 45 }
                            }
                        }
                    }

                    QQC2.Label {
                        Layout.fillWidth: true
                        Layout.topMargin: Kirigami.Units.largeSpacing
                        wrapMode: Text.Wrap
                        opacity: 0.6
                        text: root.running ? root.st.laptop.name + " · " + root.st.laptop.type + " · BIOS " + root.st.laptop.bios
                              + (root.battery.health ? " · battery health " + root.battery.health + "%" : "")
                              + " · Laptop Control " + root.st.version : ""
                    }
                }
                Item { Layout.preferredHeight: Kirigami.Units.largeSpacing }
            }
        }
    }
}
