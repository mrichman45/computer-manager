import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

// The owner's `cpustat`, live: the battery's way down and what the processor is doing. Also `computerctl cpustat` in a terminal.
Card {
    id: live
    readonly property var cpu: app.cpu || ({})
    readonly property var b: app.st.battery_details || null
    readonly property var cal: app.st.calibration && app.st.calibration.running ? app.st.calibration : null
    readonly property var cores: cpu.cores || []
    readonly property int sum: cores.reduce(function (a, v) { return a + v }, 0)
    property bool open: false
    property var first: null                 // when this card was first seen: {percent, throttle, at}
    onBChanged: note1()
    onVisibleChanged: note1()
    function note1() { if (!first && visible && app.running) first = { percent: b ? b.percent : null, throttle: cpu.throttle, at: Date.now() } }
    function change() {
        if (!first || first.percent === null || !b) return ""
        var d = b.percent - first.percent, m = Math.floor((Date.now() - first.at) / 60000)
        return (d > 0 ? "+" : d < 0 ? "−" : "") + Math.abs(d).toFixed(1) + "% in " + m + " min"
    }
    title: "Live"
    RowLayout {
        visible: !!live.b
        Layout.fillWidth: true
        spacing: 14
        QQC2.Label { objectName: "livePercent"; text: live.b ? Number(live.b.percent).toFixed(1) + "%" : ""; font.bold: true; font.pointSize: 24 }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 6
            Bar { value: live.b ? live.b.percent / 100 : 0; implicitHeight: 14; radius: 7; fill: live.b && live.b.percent <= 10 ? app.bad : app.good }
            QQC2.Label {
                Layout.fillWidth: true
                color: app.dim; elide: Text.ElideRight
                text: !live.b ? "" : [live.b.state === "Discharging" ? "Going down" : live.b.state, live.b.watts > 0 ? live.b.watts + " W" + (live.b.state === "Discharging" ? " out" : " in") : "",
                                       live.b.now !== null ? live.b.now + " of " + live.b.full + " Wh" : "", app.timeLeft].filter(function (s) { return !!s }).join("   ·   ")
            }
        }
    }
    Chart {
        visible: !!live.b
        high: 100; unit: "%"
        source: live.cal ? live.cal.trace.map(function (p) { return { battery: p[0] } }).concat([{ battery: live.b ? live.b.percent : null }]) : app.history
        span: live.cal ? Math.max(30, source.length) : app.historyMax
        lines: [{ name: live.cal ? "Battery since the calibration started" : "Battery, the last five minutes", color: "#34d399", key: "battery" }]
    }
    Reading { name: "Since you opened this"; value: { app.tick; return live.change() } visible: value !== "" }
    Reading { name: "Processor"; value: [app.sensors.cpu_temp ? app.sensors.cpu_temp + " °C" : "", Math.round(app.load * 100) + "% busy"].filter(function (s) { return !!s }).join(", ") }
    Reading { name: "Fans"; visible: value !== ""; value: (app.sensors.fans || []).map(function (f) { return f.rpm + (app.isMsi ? "%" : " rpm") }).join(", ") }
    Reading { name: "Clock speed"; visible: live.cores.length > 0; value: live.cores.length ? "average " + Math.round(live.sum / live.cores.length) + " MHz, lowest " + Math.min.apply(null, live.cores) + ", highest " + Math.max.apply(null, live.cores) : "" }
    Reading { name: "Slowed down by heat"; visible: live.cpu.throttle !== null && live.cpu.throttle !== undefined
        value: live.cpu.throttle + " times since startup" + (live.first && live.first.throttle !== undefined && live.first.throttle !== null ? " (+" + (live.cpu.throttle - live.first.throttle) + " since you opened this)" : "") }
    Pill { visible: live.cores.length > 0; text: live.open ? "Hide the cores" : "Show every core"; onClicked: live.open = !live.open }
    GridLayout {
        visible: live.open
        columns: 8
        columnSpacing: 8; rowSpacing: 6
        Repeater {
            model: live.open ? live.cores.length : 0
            delegate: Rectangle {
                id: core
                required property int index
                readonly property int mhz: live.cores[index] || 0
                Layout.fillWidth: true
                implicitHeight: 38; radius: 6; color: "#33363f"; clip: true
                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: parent.height * Math.min(1, core.mhz / 1000 / (live.cpu.max_ghz || 5)); color: "#3f4a73" }
                QQC2.Label { anchors.centerIn: parent; text: core.mhz; font.pixelSize: 12 }
                Accessible.role: Accessible.StaticText
                Accessible.name: "Core " + index + ": " + mhz + " MHz"
            }
        }
    }
}
