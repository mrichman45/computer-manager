import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

Sheet {
    id: page
    title: "Stability test"
    widest: 980
    property bool quick: true
    property var parts: ({ cpu: true, gpu: true, ram: true, disk: true, health: true })
    readonly property var t: setup.test
    readonly property bool testing: setup.busy && setup.job.kind === "test"
    readonly property var names: ({ cpu: "Processor", gpu: "Graphics", ram: "Memory", disk: "Drives", health: "This computer's setup" })
    readonly property var chosen: ["cpu", "gpu", "ram", "disk", "health"].filter(function (k) { return parts[k] && (k !== "health" || t.known) })
    onVisibleChanged: if (visible) setup.open()

    Card {
        title: "Put the hardware to work"
        note: "Works on any computer. Plug a laptop in first, and don't use it for anything else meanwhile: it gets hot and loud. The screen stays on until it's done, and your password is needed for the memory and drives."
        RowLayout {
            Pill { text: "Quick, about 15 minutes"; on: page.quick; enabled: !page.testing; onClicked: page.quick = true }
            Pill { text: "Full, about 45 minutes"; on: !page.quick; enabled: !page.testing; onClicked: page.quick = false }
        }
        Flow {
            Layout.fillWidth: true
            spacing: 14
            Repeater {
                model: ["cpu", "gpu", "ram", "disk", "health"]
                delegate: QQC2.CheckBox {
                    required property string modelData
                    visible: modelData !== "health" || page.t.known
                    text: page.names[modelData]
                    checked: page.parts[modelData]
                    enabled: !page.testing
                    onToggled: { var p = Object.assign({}, page.parts); p[modelData] = checked; page.parts = p }
                }
            }
        }
        QQC2.Label {
            visible: page.parts.health && page.t.known
            text: "“This computer's setup” tests that the guide's fixes still work, which shows what an update broke."
            color: app.dim; wrapMode: Text.Wrap; Layout.fillWidth: true
        }
        Line {
            visible: page.t.missing.length > 0 && !page.testing
            name: "Some test programs aren't installed"
            about: "Skipped without them: " + page.t.missing.map(function (k) { return page.names[k].toLowerCase() }).join(", ") + "."
            Pill { text: "Install them"; enabled: !setup.busy; onClicked: setup.plan("plan_tools") }
        }
        RowLayout {
            Pill { objectName: "testStart"; strong: true; text: "Start"; enabled: !setup.busy && page.chosen.length > 0; onClicked: { setup.act("test", { quick: page.quick, parts: page.chosen }) } }
            Pill { text: "Stop"; enabled: page.testing; onClicked: setup.act("stop") }
            QQC2.Label { visible: setup.busy && !page.testing; text: "Waiting for: " + (setup.job ? setup.job.title : ""); color: app.dim }
        }
        QQC2.Label { visible: setup.error !== ""; text: setup.error; color: app.bad; wrapMode: Text.Wrap; Layout.fillWidth: true }
    }
    JobCard { kinds: ["tools"] }
    Card {
        visible: page.t.stage !== undefined
        title: (page.t.stage || "") + (page.t.total ? ", " + Math.floor(page.t.left / 60) + ":" + ("0" + page.t.left % 60).slice(-2) + " left" : "")
        note: {
            var s = page.t.sample
            if (!s || !page.testing) return ""
            return "Processor " + s.cpu_temp + " °C, " + s.cpu_mhz + " MHz" + (s.gpu_temp !== null ? "   ·   Graphics " + Math.round(s.gpu_temp) + " °C"
                   + (s.gpu_mhz ? ", " + Math.round(s.gpu_mhz) + " MHz" : "") + (s.gpu_w ? ", " + Math.round(s.gpu_w) + " W" : "") : "")
        }
        Bar { visible: page.t.total > 0; value: page.t.total ? 1 - page.t.left / page.t.total : 0 }
        Chart {
            visible: (page.t.history || []).length > 1
            high: 110; unit: "°C"
            source: (page.t.history || []).map(function (h) { return { cpu: h[0], gpu: h[1] } })
            span: Math.max(60, source.length)
            lines: [{ name: "Processor", color: "#8fb8ff", key: "cpu" }, { name: "Graphics", color: "#ff9f6e", key: "gpu" }]
        }
    }
    Card {
        visible: (page.t.results || []).length > 0
        title: page.t.words || "Results so far"
        Repeater {
            model: page.t.results || []
            delegate: RowLayout {
                required property var modelData
                Layout.fillWidth: true
                spacing: 12
                Status { status: parent.modelData.status }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    QQC2.Label { text: modelData.title; font.weight: Font.DemiBold; wrapMode: Text.Wrap; Layout.fillWidth: true }
                    QQC2.Label { text: modelData.detail; color: app.dim; wrapMode: Text.Wrap; Layout.fillWidth: true }
                }
            }
        }
        RowLayout {
            visible: !page.testing
            Pill { visible: page.t.reapply > 0; strong: true; text: "Apply those fixes again"; enabled: !setup.busy; onClicked: { app.page = "setup"; setup.plan("plan_reapply") } }
            Pill { visible: !!page.t.report; text: "Open the report"; onClicked: Qt.openUrlExternally("file://" + page.t.report) }
        }
    }
}
