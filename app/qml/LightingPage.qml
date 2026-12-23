import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

Sheet {
    id: page
    title: "Keyboard lighting"
    banner: true
    widest: 1160
    Card {
        color: app.deep
        visible: app.kbdLight.available
        Line {
            name: "Keyboard light"
            about: "The same as KDE's keyboard brightness."
            Pick {
                id: kbdLevel
                objectName: "kbdLevel"
                model: ["Off", "Low", "Medium", "High"]
                enabled: app.busy === ""
                currentIndex: app.kbdLight.available ? app.kbdLight.level : 0
                Accessible.name: "Keyboard light"
                onActivated: function (i) { app.change("kbd_backlight", "kbd-light " + i) }
                Connections {
                    target: app
                    function onTickChanged() { if (!kbdLevel.popup.visible && app.kbdLight.available) kbdLevel.currentIndex = app.kbdLight.level }
                }
            }
        }
    }
    // The looks' editor. Changes go to the keyboard while you make them.
    Card {
        id: editor
        objectName: "lightEditor"
        color: app.deep
        visible: app.sw("keyboard_light").available
        property string key: "auto"
        property string shownFor: ""         // the picked look this was opened for
        property var pending: ({})           // settings not sent yet
        property bool loading: false
        readonly property var now: app.look(key)
        readonly property string effect: effectBox.currentValue || ""
        readonly property var effects: [["wave", "Wave"], ["breathing", "Breathing"], ["rainbow", "Rainbow"],
            ["colorshift", "Color shift"], ["static", "Static"], ["visualizer", "Music visualizer"], ["off", "Off"]]

        function set(name, value) {
            if (loading) return
            var p = pending
            p[name] = value
            pending = p
            sendLater.restart()
        }
        function fill() {
            if (sendLater.running) return
            if (app.light.current !== shownFor) { shownFor = app.light.current; key = shownFor }      // changed elsewhere, such as with Fn+Space
            if (!now) return
            loading = true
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
            if (Object.keys(pending).length || app.busy !== "") return      // the last change to the other look goes first
            key = k
            board.chosen = ({})
            if (k !== "battery" && k !== "game") { shownFor = k; app.change("light", "light " + k) }
            fill()
        }
        function colorKeys(hex) {
            var ids = Object.keys(board.chosen)
            if (ids.length) app.change("light", "light keys " + key + " " + hex + " " + ids.join(" "))
        }
        onVisibleChanged: if (visible) fill()
        Connections { target: app; function onTickChanged() { if (editor.visible) editor.fill() } }
        Timer {
            id: sendLater
            interval: 250
            repeat: true                     // one command at a time
            onTriggered: {
                if (app.busy !== "") return
                stop()
                var args = Object.keys(editor.pending).map(function (k) { return k + "=" + editor.pending[k] })
                editor.pending = ({})
                if (args.length) app.change("light", "light edit " + editor.key + " " + args.join(" "))
            }
        }

        SwitchLine {
            key: "keyboard_light"
            name: "Lighting effects"
            about: app.light.error || app.light.now.error ? "Problem: " + (app.light.error || app.light.now.error)
                   : app.light.now.instead === "game" ? "A game is running, so its own look shows now."
                   : app.light.now.instead === "battery" ? "The laptop is on battery, so that look shows now."
                   : "Fn+Space steps through the looks. When switched off, the last colors stay."
        }
        Flow {
            Layout.fillWidth: true
            spacing: 8
            Repeater {
                model: app.light.looks
                delegate: Pill {
                    required property var modelData
                    text: modelData.label
                    on: editor.key === modelData.key
                    onClicked: editor.choose(modelData.key)
                }
            }
            Pill { text: "New"; icon.name: "list-add-symbolic"; onClicked: { newRow.visible = true; newName.text = ""; newName.forceActiveFocus() } }
            Pill {
                text: "Delete"
                icon.name: "edit-delete-symbolic"
                visible: !!editor.now && editor.now.own
                enabled: app.busy === ""
                onClicked: { var gone = editor.key; editor.key = "auto"; editor.shownFor = "auto"; app.change("light", "light delete " + gone) }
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
            Pill {
                id: create
                text: "Create"
                strong: true
                enabled: newName.text.trim() !== "" && app.busy === ""
                onClicked: {
                    if (!enabled) return
                    var k = newName.text.trim().toLowerCase().split(/\s+/).join("_")
                    app.change("light", "light new " + k + " " + editor.key)
                    editor.key = k; editor.shownFor = k
                    newRow.visible = false
                }
            }
        }
        QQC2.Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            color: app.dim
            text: editor.key === "auto" ? "Used when you haven't picked another look. On battery, “On battery” takes over."
                  : editor.key === "battery" ? "Used on battery while the picked look is Default. A still look uses the least power."
                  : editor.key === "game" ? "Used while a Steam game runs, whatever look is picked."
                  : "The keyboard shows it while you change it."
        }
        Board {
            id: board
            objectName: "board"
            Layout.fillWidth: true
            Layout.maximumWidth: 980
            Layout.alignment: Qt.AlignHCenter
            look: editor.now || ({})
        }
        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: 10
            readonly property int count: Object.keys(board.chosen).length
            QQC2.Label {
                text: parent.count ? parent.count + (parent.count === 1 ? " key chosen" : " keys chosen") : "Click keys, or drag over them, to give them their own color."
                color: app.dim
            }
            Swatch { id: keyColor; visible: parent.count > 0; enabled: app.busy === ""; value: "#ff3000"; Accessible.name: "Color of the chosen keys"; onPicked: function (hex) { editor.colorKeys(hex) } }
            Pill { visible: parent.count > 0; text: "Use this color"; enabled: app.busy === ""; onClicked: editor.colorKeys(String(keyColor.value).slice(-6)) }
            Pill { visible: parent.count > 0; text: "Back to the effect"; enabled: app.busy === ""; onClicked: editor.colorKeys("none") }
            Pill { visible: parent.count > 0; text: "Choose none"; onClicked: board.chosen = ({}) }
        }
        GridLayout {
            columns: 2
            columnSpacing: 24
            rowSpacing: 12
            Layout.fillWidth: true
            Layout.maximumWidth: 620
            Layout.alignment: Qt.AlignHCenter
            QQC2.Label { text: "Effect" }
            Pick {
                id: effectBox
                objectName: "effectBox"
                Layout.fillWidth: true
                textRole: "label"
                valueRole: "key"
                model: editor.effects.map(function (e) { return { key: e[0], label: e[1] } })
                Accessible.name: "Effect"
                onActivated: editor.set("effect", currentValue)
            }
            QQC2.Label { text: "Color"; visible: color1.visible }
            RowLayout {
                visible: color1.visible
                Swatch {
                    id: color1
                    visible: ["wave", "breathing", "static", "visualizer"].indexOf(editor.effect) >= 0
                    Accessible.name: "Color"
                    onPicked: function (hex) { editor.set("color", hex) }
                }
                QQC2.Label { text: "and"; visible: color2.visible }
                Swatch {
                    id: color2
                    visible: editor.effect === "breathing"
                    Accessible.name: "Second color"
                    onPicked: function (hex) { editor.set("color2", hex) }
                }
            }
            QQC2.Label { text: "Speed"; visible: speed.visible }
            QQC2.Slider {
                id: speed
                visible: ["static", "off", "visualizer"].indexOf(editor.effect) < 0
                Layout.fillWidth: true
                from: 0.1; to: 4; stepSize: 0.1
                Accessible.name: "Speed"
                onMoved: editor.set("speed", value.toFixed(2))
            }
            QQC2.Label { text: "Brightness"; visible: bright.visible }
            QQC2.Slider {
                id: bright
                visible: editor.effect !== "off"
                Layout.fillWidth: true
                from: 0.05; to: 1; stepSize: 0.05
                Accessible.name: "Brightness"
                onMoved: editor.set("brightness", value.toFixed(2))
            }
            QQC2.Label { text: "Keys you type" }
            Pick {
                id: typedBox
                Layout.fillWidth: true
                model: ["Nothing", "Light up", "Send out a ripple"]
                Accessible.name: "Keys you type"
                onActivated: function (i) { editor.set("reactive", ["off", "glow", "ripple"][i]) }
            }
            QQC2.Label { text: "Their color"; visible: typedBox.currentIndex > 0 }
            RowLayout {
                visible: typedBox.currentIndex > 0
                Swatch {
                    id: typedColor
                    enabled: !rainbowKeys.checked
                    Accessible.name: "Color of typed keys"
                    onPicked: function (hex) { editor.set("reactive_color", hex) }
                }
                QQC2.CheckBox {
                    id: rainbowKeys
                    text: "Another color each time"
                    onToggled: editor.set("reactive_color", checked ? "rainbow" : String(typedColor.value).slice(-6))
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
                    onMoved: editor.set("fade", value.toFixed(2))
                }
                QQC2.Label { text: fade.value.toFixed(1) + " s" }
            }
        }
    }
}
