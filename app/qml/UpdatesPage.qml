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
    property var checked: 0                  // when Cachy-Update looked, if the list is its own
    property var installing: 0               // when Install was pressed, until the update ends
    function look() {
        app.query("updates history", function (r) {
            if (!r.ok) return
            page.history = r.history
            if (r.known && (page.found === null || page.checked)) { page.found = r.known.updates; page.checked = r.known.time }
            if (page.installing && r.finished >= page.installing) { page.installing = 0; page.ask() }
        })
    }
    function ask() {
        installing = 0
        state_ = "Asking the package servers…"
        app.query("updates", function (r) {
            page.state_ = r.ok ? "" : r.error
            if (r.ok) { page.found = r.updates; page.history = r.history; page.checked = 0 }
        })
    }
    onVisibleChanged: if (visible) look()
    Timer { interval: 4000; repeat: true; running: page.installing > 0; onTriggered: page.look() }
    Card {
        title: page.found === null ? "Look for updates" : page.found.length ? page.found.length + " updates are waiting" : "Everything is up to date"
        note: page.state_ !== "" ? page.state_ : page.checked ? "Cachy-Update looked " + new Date(page.checked * 1000).toLocaleString(Qt.locale(), "dddd HH:mm") + "." : "Drivers, the system and your apps all come from the same place on CachyOS."
        RowLayout {
            Pill {
                text: "Check for updates"
                strong: page.found === null
                enabled: page.state_ !== "Asking the package servers…"
                onClicked: page.ask()
            }
            Pill {
                visible: page.found !== null && page.found.length > 0
                strong: true
                text: "Install them"
                enabled: !page.installing
                onClicked: {
                    var now = Math.floor(Date.now() / 1000)
                    app.query("update", function (r) {
                        page.state_ = r.ok ? "Installing in Konsole. This page follows when it's done." : r.error
                        if (r.ok) page.installing = now
                    })
                }
            }
        }
        QQC2.Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            color: app.dim
            text: "Updating here also settles CachyOS's own update reminders, so they won't ask again."
        }
        Repeater {
            model: (page.found || []).slice(0, 60)
            delegate: Reading { required property var modelData; name: modelData.name; value: modelData.new ? modelData.old + " → " + modelData.new : "" }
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
