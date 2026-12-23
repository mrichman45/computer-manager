import QtQuick

Sheet {
    title: "Automation"
    widest: 820
    Card {
        SwitchLine { key: "legion_power"; name: "Power automation"; about: "Sets the CPU's speed and power cap, the fans and the RTX for each power mode, on the charger and on battery." }
        SwitchLine { key: "legion_session"; name: "Session automation"; about: "Switches sound to a headset when it connects, keeps Steam on the right GPU and reminds you of updates every week." }
    }
}
