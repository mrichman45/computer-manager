import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

Sheet {
    title: "Device diagnostics"
    widest: 980
    Card {
        title: "Temperatures"
        note: "The last five minutes, while this window is open. A sleeping graphics card isn't woken to ask, so its line stops."
        Chart { high: 100; unit: "°C"; lines: [{ name: "CPU", color: "#8fb8ff", key: "cpu" }].concat(app.st.rtx ? [{ name: app.gpuName, color: "#ff9f6e", key: "gpu" }] : []) }
    }
    Card {
        title: "Fans"
        visible: (app.sensors.fans || []).length > 0
        Chart { high: 8000; unit: "rpm"; lines: [{ name: "Fan 1", color: "#5fd3a8", key: "fan1" }, { name: "Fan 2", color: "#c59bff", key: "fan2" }] }
    }
    Card {
        title: "Processor load"
        Chart { high: 100; unit: "%"; lines: [{ name: "All cores", color: "#8fb8ff", key: "load" }] }
    }
    Card {
        title: "Hardware tests"
        note: app.hasCheckup ? "Checkup tests the processor, memory, graphics and drives, and keeps the results."
                             : "Checkup does these: memory, processor, graphics and drives. It isn't installed on this laptop."
        Pill { visible: app.hasCheckup; strong: true; text: "Open Checkup"; onClicked: app.query("checkup", function (r) { if (!r.ok) app.error = r.error }) }
    }
}
