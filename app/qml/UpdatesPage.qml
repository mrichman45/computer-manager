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
    property string using: ""                // the updater Install runs
    property var updaters: []                // all that are installed
    property var checked: 0                  // when Cachy-Update looked, if the list is its own
    property var installing: 0               // when Install was pressed, until the update ends
    property var questions: []               // what updates left behind
    property var kept: []                    // "Keep" pressed: not asked again until the app is reopened or an update ran
    property string cleaning: ""
    property string cleanProblem: ""
    readonly property var asked: questions.filter(function (q) { return kept.indexOf(q.key) < 0 })
    property var own: null                   // Computer Manager's own version
    property string ownProblem: ""
    property var firmware: null
    property string firmwareState: ""
    function lookOwn() {
        app.query("self", function (r) { page.ownProblem = r.ok ? "" : r.error; if (r.ok) page.own = r })
    }
    function lookFirmware() {
        firmwareState = "Looking…"
        app.query("firmware", function (r) { page.firmwareState = r.ok ? "" : r.error; if (r.ok) page.firmware = r.firmware })
    }
    function lookLeft() { app.query("leftovers", function (r) { if (r.ok) page.questions = r.leftovers }) }
    function clean(q) {
        cleaning = q.key
        cleanProblem = ""
        app.query("clean " + [q.key].concat(q.key === "orphans" ? q.names : []).join(" "), function (r) {
            page.cleaning = ""
            if (!r.ok) page.cleanProblem = r.error
            page.lookLeft()
        })
    }
    function look() {
        app.query("updates history", function (r) {
            if (!r.ok) return
            page.history = r.history
            page.using = r["with"]
            page.updaters = r.updaters
            if (r.known && (page.found === null || page.checked)) { page.found = r.known.updates; page.checked = r.known.time }
            if (page.installing && r.finished >= page.installing) { page.installing = 0; page.kept = []; page.ask(); page.lookLeft() }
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
    onVisibleChanged: if (visible) { look(); if (!own) lookOwn(); if (!installing && !cleaning) lookLeft() }
    Timer { interval: 4000; repeat: true; running: page.installing > 0; onTriggered: page.look() }
    Card {
        title: page.found === null ? "Look for updates" : page.found.length ? page.found.length + " updates are waiting" : "Everything is up to date"
        note: page.state_ !== "" ? page.state_ : page.checked ? page.using + " looked " + new Date(page.checked * 1000).toLocaleString(Qt.locale(), "dddd HH:mm") + "." : "Drivers, the system and your apps all come from the same place on CachyOS."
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
            visible: page.using !== ""
            text: "Installs with " + page.using + ". " + (page.updaters.length > 1 ? "Found on this laptop: " + page.updaters.join(", ") + ". " : "")
                  + "Update reminders look again when you update here"
                  + (page.updaters.indexOf("Pamac") >= 0 ? "; Pamac's icon follows at its own next check." : ".")
        }
        Repeater {
            model: (page.found || []).slice(0, 60)
            delegate: Reading { required property var modelData; name: modelData.name; value: modelData.new ? modelData.old + " → " + modelData.new : "" }
        }
    }
    Card {
        title: "Left over from updates"
        note: page.cleanProblem
        visible: page.asked.length > 0 && !page.installing
        Repeater {
            model: page.asked
            delegate: Line {
                required property var modelData
                name: modelData.ask
                about: modelData.about
                Pill {
                    text: modelData.key === "restart" || modelData.key === "pacnew" ? "Later" : "Keep"
                    enabled: page.cleaning === ""
                    onClicked: page.kept = page.kept.concat([modelData.key])
                }
                Pill {
                    visible: modelData.yes !== ""
                    strong: true
                    text: page.cleaning === modelData.key ? "Working…" : modelData.yes
                    enabled: page.cleaning === ""
                    onClicked: page.clean(modelData)
                }
            }
        }
    }
    Card {
        title: "Computer Manager"
        note: page.ownProblem !== "" ? page.ownProblem : !page.own ? "Looking for a newer version…"
              : page.own.available ? "Version " + page.own.latest + " is ready. You have " + page.own.installed + "." : "Version " + page.own.installed + " is the newest."
        Repeater {
            model: page.own ? page.own.changes : []
            delegate: QQC2.Label { required property string modelData; text: "• " + modelData; color: app.dim; wrapMode: Text.Wrap; Layout.fillWidth: true }
        }
        RowLayout {
            Pill { text: "Check again"; onClicked: { page.own = null; page.lookOwn() } }
            Pill { visible: !!page.own && page.own.available; strong: true; text: "Update Computer Manager"
                onClicked: app.query("self update", function (r) { page.ownProblem = r.ok ? "Updating in Konsole. Reopen Computer Manager when it's done." : r.error }) }
        }
    }
    Card {
        title: "Firmware"
        note: page.firmwareState !== "" ? page.firmwareState : page.firmware === null ? "Looks for BIOS and drive updates that the makers offer for Linux. It only looks." + (app.isLegion ? " It may wake the RTX for a moment." : "")
              : page.firmware.length ? "To install them, on the charger, in a terminal: fwupdmgr update" : "Nothing newer is offered for Linux. The maker's website may still have a newer BIOS."
        Repeater {
            model: page.firmware || []
            delegate: Reading { required property var modelData; name: modelData.name; value: modelData.old + " → " + modelData.new }
        }
        Pill { text: "Look for firmware"; enabled: page.firmwareState !== "Looking…"; onClicked: page.lookFirmware() }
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
