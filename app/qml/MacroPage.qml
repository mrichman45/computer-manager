import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

Sheet {
    id: page
    objectName: "macroPage"
    title: "Macro keys"
    banner: true
    property string key: "0"
    property bool recording: false
    property var events: []                  // [[code, down, ms since the one before]]
    property real last: 0
    readonly property var macros: app.st.macros || ({ when: "off", keys: {} })
    readonly property var now: macros.keys[key] || null
    readonly property var names: ({ 1: "Esc", 14: "Backspace", 15: "Tab", 28: "Enter", 29: "Ctrl", 42: "Shift", 54: "Shift", 56: "Alt", 57: "Space", 58: "Caps Lock",
        97: "Ctrl", 100: "Alt", 125: "Windows", 103: "↑", 108: "↓", 105: "←", 106: "→", 111: "Del", 110: "Ins", 102: "Home", 107: "End", 104: "PgUp", 109: "PgDn",
        12: "-", 13: "=", 26: "[", 27: "]", 39: ";", 40: "'", 41: "`", 43: "\\", 51: ",", 52: ".", 53: "/", 87: "F11", 88: "F12", 96: "Enter", 11: "0" })
    function nameOf(c) {
        if (names[c]) return names[c]
        if (c >= 2 && c <= 10) return String(c - 1)
        if (c >= 59 && c <= 68) return "F" + (c - 58)
        var rows = [[16, "QWERTYUIOP"], [30, "ASDFGHJKL"], [44, "ZXCVBNM"]]
        for (var i = 0; i < rows.length; i++) if (c >= rows[i][0] && c < rows[i][0] + rows[i][1].length) return rows[i][1][c - rows[i][0]]
        return "key " + c
    }
    function start() { events = []; last = 0; recording = true; catcher.forceActiveFocus() }
    function add(code, down, time) {
        if (!recording || code < 1 || code > 247 || events.length >= 398) return
        var held = events.filter(function (e) { return e[0] === code }).slice(-1)[0]
        if ((held ? held[1] : 0) === down) return          // a repeat, or let go of a key pressed before the start
        events = events.concat([[code, down, last ? Math.min(10000, Math.round(time - last)) : 0]])
        last = time
    }
    function stop(keep) {
        recording = false
        var down = {}
        events.forEach(function (e) { down[e[0]] = e[1] })
        var all = events.concat(Object.keys(down).filter(function (c) { return down[c] }).map(function (c) { return [Number(c), 0, 20] }))
        if (keep && all.length) send(all, now ? now.repeat : 1, now ? now.waits : true)
        events = []
    }
    function send(ev, repeat, waits) {
        app.change("macros", "macro set " + key + " " + ev.map(function (e) { return e.join(":") }).join(",") + " " + repeat + (waits ? "" : " nowaits"))
    }
    onVisibleChanged: if (!visible) stop(false)

    Card {
        color: app.deep
        Line {
            name: "When the macro keys work"
            about: "A key with a macro doesn't type its number while macros are on."
            Pick {
                id: whenBox
                readonly property var keys: ["off", "always", "game"]
                readonly property int now: keys.indexOf(page.macros.when)
                implicitWidth: 210
                model: ["Off", "Always", "While a Steam game runs"]
                enabled: app.busy === ""
                currentIndex: now
                Accessible.name: "When the macro keys work"
                onActivated: function (i) { app.change("macros", "macro " + keys[i]) }
                Connections { target: app; function onTickChanged() { if (!whenBox.popup.visible) whenBox.currentIndex = whenBox.now } }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 24
            GridLayout {
                columns: 3
                rowSpacing: 8; columnSpacing: 8
                Layout.alignment: Qt.AlignTop
                Repeater {
                    model: ["7", "8", "9", "4", "5", "6", "1", "2", "3", "", "0", ""]
                    delegate: QQC2.AbstractButton {
                        id: cap
                        required property string modelData
                        implicitWidth: 52; implicitHeight: 52
                        opacity: modelData === "" ? 0 : 1
                        enabled: modelData !== "" && !page.recording
                        Accessible.name: "Number pad " + modelData + (page.macros.keys[modelData] ? ", has a macro" : "")
                        onClicked: page.key = modelData
                        contentItem: QQC2.Label { text: cap.modelData; font.bold: true; font.pointSize: 14; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                            color: page.key === cap.modelData ? "#10131c" : app.fg }
                        background: Rectangle {
                            radius: 8
                            color: page.key === cap.modelData ? app.accent : cap.hovered ? "#42454f" : app.raised
                            border.width: cap.visualFocus ? 2 : 0; border.color: app.fg
                            Rectangle { visible: !!page.macros.keys[cap.modelData]; width: 8; height: 8; radius: 4; color: app.good; anchors { right: parent.right; top: parent.top; margins: 5 } }
                        }
                    }
                }
            }
            Rectangle {
                Layout.fillWidth: true
                implicitHeight: Math.max(300, inside.implicitHeight + 48)
                radius: 12
                color: "#0d1220"
                border.width: page.recording ? 2 : 0
                border.color: app.bad
                Item {
                    id: catcher
                    Keys.onShortcutOverride: function (e) { if (page.recording) e.accepted = true }
                    // Wayland and X11 count keys from 8; the kernel's codes are 8 lower
                    Keys.onPressed: function (e) { if (page.recording) { e.accepted = true; if (!e.isAutoRepeat) page.add(e.nativeScanCode - 8, 1, Date.now()) } }
                    Keys.onReleased: function (e) { if (page.recording) { e.accepted = true; if (!e.isAutoRepeat) page.add(e.nativeScanCode - 8, 0, Date.now()) } }
                    onActiveFocusChanged: if (!activeFocus && page.recording && !stopButton.activeFocus) page.stop(true)
                }
                ColumnLayout {
                    id: inside
                    anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 24 }
                    spacing: 16
                    QQC2.Label {
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                        font.pointSize: 14
                        wrapMode: Text.Wrap
                        text: page.recording ? "Type the keys for number " + page.key : page.now ? "Number " + page.key + " plays" : "Create a macro for number " + page.key
                    }
                    Flow {
                        Layout.fillWidth: true
                        spacing: 6
                        Repeater {
                            model: (page.recording ? page.events : page.now ? page.now.events : []).filter(function (e) { return e[1] === 1 }).slice(0, 80)
                            delegate: Rectangle {
                                required property var modelData
                                width: name.implicitWidth + 18; height: 30; radius: 6; color: app.raised
                                QQC2.Label { id: name; anchors.centerIn: parent; text: page.nameOf(parent.modelData[0]) }
                            }
                        }
                    }
                    QQC2.Label {
                        visible: !page.now && !page.recording
                        Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; color: app.dim; wrapMode: Text.Wrap
                        text: "Press Start recording, type the keys, then press Stop. Only this window hears them. Don't record passwords: macros are saved as plain text."
                    }
                    RowLayout {
                        visible: !!page.now && !page.recording
                        Layout.alignment: Qt.AlignHCenter
                        spacing: 16
                        QQC2.Label { text: "Repeat" }
                        QQC2.SpinBox {
                            from: 1; to: 20
                            enabled: app.busy === ""
                            value: page.now ? page.now.repeat : 1
                            Accessible.name: "Repeat"
                            onValueModified: page.send(page.now.events, value, page.now.waits)
                        }
                        QQC2.CheckBox {
                            text: "Keep the pauses"
                            enabled: app.busy === ""
                            checked: !!page.now && page.now.waits
                            onToggled: page.send(page.now.events, page.now.repeat, checked)
                        }
                    }
                    RowLayout {
                        Layout.alignment: Qt.AlignHCenter
                        Pill { visible: !page.recording; strong: true; enabled: app.busy === ""; text: page.now ? "Record again" : "Start recording"; icon.name: "media-record-symbolic"; onClicked: page.start() }
                        Pill { id: stopButton; visible: page.recording; strong: true; focusPolicy: Qt.NoFocus; text: "Stop"; icon.name: "media-playback-stop-symbolic"; onClicked: page.stop(true) }
                        Pill { visible: !!page.now && !page.recording; enabled: app.busy === ""; text: "Delete"; icon.name: "edit-delete-symbolic"; onClicked: app.change("macros", "macro delete " + page.key) }
                    }
                }
            }
        }
        QQC2.Label { Layout.fillWidth: true; wrapMode: Text.Wrap; color: app.dim; text: "Pressing a macro key while one plays stops it. Some online games ban macros, so check their rules first." }
    }
}
