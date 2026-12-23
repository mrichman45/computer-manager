import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

// The Legion's power limits, fan curve and RTX clocks. Changes wait in `draft` until Apply.
Sheet {
    id: page
    title: "Tuning"
    banner: true
    widest: 1240
    readonly property bool wide: width > 940
    property var now: ({ available: false, limits: {}, curve: { available: false }, clocks: {}, settings: { values: {}, clocks: {} } })
    property var draft: null
    property string problem: ""
    property bool working: false
    property var cpuKeys: []
    property var cardKeys: []
    readonly property var s: draft || now.settings
    readonly property bool changed: draft !== null && JSON.stringify(draft) !== JSON.stringify(now.settings)
    readonly property var names: ({
        cpu_long: ["Long-term power", "What the CPU may use all the time. The setting that matters most in long games."],
        cpu_short: ["Short bursts", "For the first moments of heavy work. At least the long-term power."],
        cpu_both: ["While the RTX works too", "The CPU's share when both are busy."],
        cpu_tau: ["Length of a burst", ""],
        cpu_temp: ["Temperature limit", "The CPU slows down from here. Lower is cooler and a bit slower."],
        gpu_base: ["Base power", ""],
        gpu_boost: ["Extra power while the CPU is quiet", "Dynamic Boost."],
        gpu_temp: ["Temperature limit", "The RTX slows down from here."]
    })
    function took(r) {
        working = false
        if (!r.ok) { problem = r.error; return }
        problem = ""
        if (JSON.stringify(r) !== JSON.stringify(now)) now = r
        var cpu = limitKeys(false), card = limitKeys(true)      // only when they change: a new list would rebuild a slider being dragged
        if (JSON.stringify(cpu) !== JSON.stringify(cpuKeys)) cpuKeys = cpu
        if (JSON.stringify(card) !== JSON.stringify(cardKeys)) cardKeys = card
    }
    function look() { if (!working) app.query("tuning", took) }
    function edit(change) { var d = JSON.parse(JSON.stringify(s)); change(d); draft = d }
    function setLimit(key, v) { edit(function (d) { if (v === null) delete d.values[key]; else { d.values[key] = Math.round(v); d.on = true } }) }
    function apply() {
        working = true
        app.query("tuning set '" + JSON.stringify(s) + "'", function (r) { page.took(r); if (r.ok) page.draft = null; app.refresh() })
    }
    function limitKeys(card) { return Object.keys(names).filter(function (k) { return now.limits[k] && (k.indexOf("gpu") === 0) === card }) }
    function noteOf(key) {
        var l = now.limits[key]
        if (!l || s.values[key] === undefined || changed) return ""
        return l.problem !== "" ? l.problem.charAt(0).toUpperCase() + l.problem.slice(1) + "." : l.waits ? "Waits until the RTX wakes up." : ""
    }
    onVisibleChanged: if (visible) look()
    Timer { interval: 3000; repeat: true; running: page.visible && app.visible && app.visibility !== Window.Minimized; onTriggered: page.look() }

    readonly property bool isFull: !!now.full && Object.keys(now.full).every(function (k) { return page.s.values[k] === now.full[k] })
    component Limits: Card {
        id: limits
        property var keys: []
        property bool offersFull: false
        visible: keys.length > 0
        Pill {
            visible: limits.offersFull && !page.isFull
            objectName: "tune-full"
            text: "Full power"
            onClicked: page.edit(function (d) { for (var k in page.now.full) d.values[k] = page.now.full[k]; d.on = true })
        }
        Repeater {
            model: limits.keys
            delegate: TuneSlider {
                required property string modelData
                readonly property var info: page.now.limits[modelData] || ({ now: null, unit: "", low: 0, high: 1 })
                objectName: "tune-" + modelData
                name: page.names[modelData][0]
                about: (page.names[modelData][1] + (info.now !== null && info.now !== undefined ? " Now " + info.now + " " + info.unit + "." : "")).trim()
                unit: info.unit
                low: info.low; high: info.high
                start: info.now || info.high
                value: page.s.values[modelData] === undefined ? null : page.s.values[modelData]
                note: page.noteOf(modelData)
                onPicked: function (v) { page.setLimit(modelData, v) }
            }
        }
    }

    Card {
        title: "Custom mode"
        note: page.problem !== "" ? page.problem
              : !page.now.settings.on ? "Power limits and the fan curve only apply in Custom mode. The other modes follow the Automation page."
              : page.now.custom ? "In use now." + (page.now.cpu_watts ? " The CPU may use " + page.now.cpu_watts + " W." : "")
              : "Ready. They apply when you switch to Custom."
        corner: Toggle {
            Accessible.name: "Use these settings in Custom mode"
            checked: page.s.on === true
            onToggled: { var on = checked; page.edit(function (d) { d.on = on }); checked = Qt.binding(function () { return page.s.on === true }) }
        }
        Flow {
            Layout.fillWidth: true
            spacing: 8
            Pill { text: page.working ? "Working…" : "Apply"; objectName: "tune-apply"; strong: page.changed; enabled: page.changed && !page.working; onClicked: page.apply() }
            Pill { text: "Undo"; objectName: "tune-undo"; enabled: page.changed && !page.working; onClicked: page.draft = null }
            Pill { text: "All back to Lenovo's"; enabled: !page.working; onClicked: page.edit(function (d) { d.values = {}; d.curve = null; d.on = false; d.clocks_on = false }) }
            Pill { visible: page.now.custom === false; text: "Switch to Custom"; enabled: app.busy === ""; onClicked: app.change("mode", "mode custom") }
        }
    }
    GridLayout {
        Layout.fillWidth: true
        columns: page.wide ? 2 : 1
        columnSpacing: 20; rowSpacing: 20
        uniformCellWidths: true
        Limits { title: "CPU power"; keys: page.cpuKeys }
        ColumnLayout {
            Layout.alignment: Qt.AlignTop
            Layout.fillWidth: true
            spacing: 20
            Limits { title: "RTX power"; keys: page.cardKeys; offersFull: true
                note: page.isFull ? "Full power. Games run faster, warmer and louder." : "Lenovo's Custom mode gives the RTX only about half its power." }
            Card {
                title: "RTX overclock"
                note: page.now.settings.stopped ? "The laptop stopped unexpectedly while the RTX was overclocked, so this was switched off. Try lower numbers."
                      : page.now.clocks.error ? "Not set: " + page.now.clocks.error
                      : "Works in every mode. Go up in small steps and play for a while in between: too much makes games crash or the screen freeze. If the laptop crashes, this is off after the restart."
                corner: Toggle {
                    Accessible.name: "RTX overclock"
                    checked: page.s.clocks_on === true
                    onToggled: { var on = checked; page.edit(function (d) { d.clocks_on = on }); checked = Qt.binding(function () { return page.s.clocks_on === true }) }
                }
                Repeater {
                    model: [["core", "Core", 15], ["mem", "Memory", 50]]
                    delegate: TuneSlider {
                        required property var modelData
                        readonly property var got: page.now.clocks[modelData[0]]
                        optional: false
                        name: modelData[1]
                        unit: "MHz extra"
                        step: modelData[2]
                        high: page.now.clocks.high ? page.now.clocks.high[modelData[0]] : 100
                        value: page.s.clocks[modelData[0]] || 0
                        note: page.changed || !page.now.settings.clocks_on ? "" : !page.now.rtx_awake ? "Waits until the RTX wakes up."
                              : got && got.now !== value ? "The NVIDIA driver made it " + got.now + " MHz." : ""
                        onPicked: function (v) { page.edit(function (d) { d.clocks[modelData[0]] = Math.round(v) }) }
                    }
                }
            }
        }
    }
    Card {
        id: fans
        readonly property var levels: page.s.curve || page.now.curve.normal || []
        title: "Fan curve"
        note: !page.now.curve.available ? "Not possible: " + (page.now.curve.why || "") + ". In Custom the fans stay quiet while the laptop is cool and speed up when it's hot; set both temperatures on the Automation page."
              : page.now.curve.problem ? "The laptop: " + page.now.curve.problem + "."
              : "How fast both fans run at each of ten temperature steps, from cool to hot. The laptop decides which temperature belongs to each step. The hottest steps can't be made quiet."
        corner: Toggle {
            visible: page.now.curve.available === true
            Accessible.name: "Use a fan curve"
            checked: !!page.s.curve
            onToggled: { var on = checked; page.edit(function (d) { d.curve = on ? page.now.curve.normal.slice() : null; if (on) d.on = true }); checked = Qt.binding(function () { return !!page.s.curve }) }
        }
        RowLayout {
            visible: page.now.curve.available === true
            opacity: page.s.curve ? 1 : 0.45
            Layout.fillWidth: true
            spacing: 4
            Repeater {
                model: 10
                delegate: ColumnLayout {
                    id: point
                    required property int index
                    readonly property int level: fans.levels[index] || 1
                    Layout.fillWidth: true
                    Layout.preferredWidth: (fans.width - 76) / 10
                    spacing: 4
                    QQC2.Label { Layout.alignment: Qt.AlignHCenter; text: point.level; font.bold: true }
                    QQC2.Slider {
                        Layout.alignment: Qt.AlignHCenter
                        orientation: Qt.Vertical
                        implicitHeight: 170
                        enabled: !!page.s.curve
                        from: 1; to: 10; stepSize: 1
                        snapMode: QQC2.Slider.SnapAlways
                        value: point.level
                        Accessible.name: "Step " + (point.index + 1)
                        onMoved: {
                            var i = point.index, v = Math.max(Math.round(value), page.now.curve.low[i])
                            page.edit(function (d) {     // the others follow, so the fans never get slower as it gets hotter
                                for (var n = 0; n < 10; n++) d.curve[n] = n < i ? Math.min(d.curve[n], v) : n > i ? Math.max(d.curve[n], v) : v
                            })
                            value = Qt.binding(function () { return point.level })
                        }
                    }
                    QQC2.Label { Layout.alignment: Qt.AlignHCenter; color: app.dim; font.pointSize: 8
                        text: page.now.curve.rpm && page.now.curve.rpm.length ? page.now.curve.rpm[point.level - 1] : "" }
                    QQC2.Label { Layout.alignment: Qt.AlignHCenter; color: app.dim; font.pointSize: 8; text: point.index === 0 ? "cool" : point.index === 9 ? "hot" : "" }
                }
            }
        }
    }
}
