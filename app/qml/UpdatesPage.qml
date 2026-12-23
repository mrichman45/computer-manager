import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

Sheet {
    id: page
    title: "System update"
    widest: 820
    property var found: null                 // null = not asked yet
    property var history: []
    property string state_: ""
    onVisibleChanged: if (visible && !history.length) app.query("updates history", function (r) { if (r.ok) page.history = r.history })
    Card {
        title: page.found === null ? "Look for updates" : page.found.length ? page.found.length + " updates are waiting" : "Everything is up to date"
        note: page.state_ !== "" ? page.state_ : "Drivers, the system and your apps all come from the same place on CachyOS."
        RowLayout {
            Pill {
                text: "Check for updates"
                strong: page.found === null
                enabled: page.state_ !== "Asking the package servers…"
                onClicked: {
                    page.state_ = "Asking the package servers…"
                    app.query("updates", function (r) {
                        page.state_ = r.ok ? "" : r.error
                        if (r.ok) { page.found = r.updates; page.history = r.history }
                    })
                }
            }
            Pill {
                visible: page.found !== null && page.found.length > 0
                strong: true
                text: "Install them"
                onClicked: app.query("update", function (r) { page.state_ = r.ok ? "Installing in Konsole. Check again when it's done." : r.error })
            }
        }
        Repeater {
            model: (page.found || []).slice(0, 60)
            delegate: Reading { required property var modelData; name: modelData.name; value: modelData.old + " → " + modelData.new }
        }
    }
    Card {
        title: "Update history"
        visible: page.history.length > 0
        Repeater {
            model: page.history
            delegate: Line {
                required property var modelData
                name: modelData.date
                about: modelData.names.join(", ") + (modelData.count > modelData.names.length ? "…" : "")
                QQC2.Label { text: modelData.count + (modelData.count === 1 ? " package" : " packages") }
            }
        }
    }
}
