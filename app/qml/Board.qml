import QtQuick
import QtQuick.Controls.Basic as QQC2

// The Legion's keyboard and front light strip, in the colors of a look. Click keys to choose them, or drag over several.
Item {
    id: board
    property var look: ({})
    property var chosen: ({})
    property real t: 0
    readonly property real u: width / 19.2
    implicitHeight: u * 7.4
    // [light, name, x, y, width, height] in key widths; the lights' names are keyboard-light's
    readonly property var keys: {
        var out = []
        function row(y, x, list) { list.forEach(function (k) { out.push([k[0], k[1], x, y, k[2] || 1, k[3] || 1]); x += k[2] || 1 }) }
        row(0, 0, [["01", "Esc"], ["02", "F1"], ["03", "F2"], ["04", "F3"], ["05", "F4"], ["06", "F5"], ["07", "F6"], ["08", "F7"], ["09", "F8"], ["0a", "F9"], ["0b", "F10"],
            ["0c", "F11"], ["0d", "F12"], ["0e", "Ins"], ["0f", "PrtSc"], ["10", "Del"], ["11", "Home"], ["12", "End"], ["13", "PgUp"], ["14", "PgDn"]].map(function (k) { return [k[0], k[1], 0.95] }))
        row(1, 0, [["16", "`"], ["17", "1"], ["18", "2"], ["19", "3"], ["1a", "4"], ["1b", "5"], ["1c", "6"], ["1d", "7"], ["1e", "8"], ["1f", "9"], ["20", "0"], ["21", "-"], ["22", "="], ["38", "Backspace", 2],
            ["26", "Num"], ["27", "/"], ["28", "*"], ["29", "-"]])
        row(2, 0, [["40", "Tab", 1.5], ["42", "Q"], ["43", "W"], ["44", "E"], ["45", "R"], ["46", "T"], ["47", "Y"], ["48", "U"], ["49", "I"], ["4a", "O"], ["4b", "P"], ["4c", "["], ["4d", "]"], ["4e", "\\", 1.5],
            ["4f", "7"], ["50", "8"], ["51", "9"], ["68", "+", 1, 2]])
        row(3, 0, [["55", "Caps", 1.75], ["6d", "A"], ["6e", "S"], ["58", "D"], ["59", "F"], ["5a", "G"], ["71", "H"], ["72", "J"], ["5b", "K"], ["5c", "L"], ["5d", ";"], ["5f", "'"], ["77", "Enter", 2.25],
            ["79", "4"], ["7b", "5"], ["7c", "6"]])
        row(4, 0, [["6a", "Shift", 2.25], ["82", "Z"], ["83", "X"], ["6f", "C"], ["70", "V"], ["87", "B"], ["88", "N"], ["73", "M"], ["74", ","], ["75", "."], ["76", "/"], ["8d", "Shift", 2.75],
            ["8e", "1"], ["90", "2"], ["92", "3"], ["a7", "Enter", 1, 2]])
        row(5, 0, [["7f", "Ctrl", 1.15], ["80", "Fn"], ["96", "Win"], ["97", "Alt"], ["98", "", 5.1], ["9a", "Alt"], ["9b", "Ctrl"]])
        row(5, 12.85, [["9d", "↑"]])
        row(5, 15, [["a3", "0", 2], ["a5", "."]])
        row(6, 11.85, [["9c", "←"], ["9f", "↓"], ["a1", "→"]])
        row(7.05, 0, ["f5", "f6", "f7", "f8", "f9", "fa", "fb", "fc", "fd", "fe"].map(function (s) { return [s, "", 1.9, 0.3] }))
        return out
    }
    function paint(k) {
        var own = (look.keys || {})[k[0]]
        if (own) return own
        var x = (k[2] + k[4] / 2) / 19, s = look.speed || 1, c = Qt.color(look.color || "#000000")
        function wrap(h) { return h - Math.floor(h) }
        switch (look.effect) {
        case "off": return "#000000"
        case "rainbow": return Qt.hsva(wrap(x * 0.8 - t * s / 4), 1, 1, 1)
        case "colorshift": return Qt.hsva(wrap(t * s / 12), 1, 1, 1)
        case "wave": return Qt.hsva(wrap(Math.max(0, c.hsvHue) + 0.12 * Math.sin((x * 2 - t * s * 0.8) * Math.PI)), c.hsvSaturation, c.hsvValue || 1, 1)
        case "breathing": { var d = Qt.color(look.color2 || "#000000"), m = (Math.sin(t * s * Math.PI / 2) + 1) / 2
            return Qt.rgba(d.r + (c.r - d.r) * m, d.g + (c.g - d.g) * m, d.b + (c.b - d.b) * m, 1) }
        case "visualizer": return Qt.hsva(0.33 * Math.min(1, k[3] / 6), 1, k[3] >= 6 - 5 * Math.abs(Math.sin(x * 9 + 1)) ? 1 : 0.15, 1)
        }
        return c
    }
    function choose(id, on) {
        var c = Object.assign({}, chosen)
        if (on) c[id] = true; else delete c[id]
        chosen = c
    }
    function at(px, py) {
        var x = px / u, y = py / u
        var k = keys.filter(function (k) { return x >= k[2] && x < k[2] + k[4] && y >= k[3] && y < k[3] + k[5] })[0]
        return k ? k[0] : ""
    }
    Timer {
        interval: 80; repeat: true
        running: board.visible && ["rainbow", "colorshift", "wave", "breathing"].indexOf(board.look.effect) >= 0
        onTriggered: board.t += 0.08
    }
    Repeater {
        model: board.keys
        delegate: Rectangle {
            required property var modelData
            readonly property color light: board.paint(modelData)
            readonly property bool on: board.chosen[modelData[0]] === true
            x: modelData[2] * board.u; y: modelData[3] * board.u
            width: modelData[4] * board.u - 4; height: modelData[5] * board.u - 4
            radius: 5
            color: modelData[3] > 7 ? light : on ? "#4b4f66" : Qt.tint("#20232b", Qt.rgba(light.r, light.g, light.b, 0.28))
            border.width: on ? 3 : 1
            border.color: on ? "#ffffff" : Qt.rgba(light.r, light.g, light.b, 0.55)
            QQC2.Label {
                anchors.centerIn: parent
                text: parent.modelData[1]
                font.pixelSize: Math.max(8, board.u * (text.length > 2 ? 0.24 : 0.34))
                font.bold: true
                color: Qt.tint(parent.light, "#73ffffff")      // still readable on a dark blue key
            }
        }
    }
    MouseArea {
        anchors.fill: parent
        property bool adding: true
        Accessible.name: "Keyboard. Click keys to choose them"
        preventStealing: true
        onPressed: function (m) { var k = board.at(m.x, m.y); if (k) { adding = !board.chosen[k]; board.choose(k, adding) } }
        onPositionChanged: function (m) { var k = board.at(m.x, m.y); if (k && !!board.chosen[k] !== adding) board.choose(k, adding) }
    }
}
