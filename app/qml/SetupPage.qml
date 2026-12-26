import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

// This computer against its guide: what's done, what isn't, and the button that does it
Sheet {
    id: page
    objectName: "setupPage"
    title: "My setup"
    widest: 980
    property string open: ""                 // the check whose details show
    property var picked: ({})                // fixes ticked or unticked by hand
    property string shown: "todo"
    property bool choosing: false            // which computer this is
    property var foundItems: null
    property var drop: ({})
    onFoundItemsChanged: foundSearch.clear()
    readonly property var foundShown: {      // the ids that match every word of the search
        var words = foundSearch.text.toLowerCase().split(/\s+/).filter(function (w) { return w })
        return (foundItems || []).filter(function (i) {
            var t = i.text.toLowerCase()
            return words.every(function (w) { return t.indexOf(w) >= 0 })
        }).map(function (i) { return i.id })
    }
    readonly property var m: setup.machine
    readonly property bool known: m.id !== "unknown" && m.id !== ""
    readonly property var fixable: setup.results.filter(function (r) { return r.fix && !r.ignored })
    readonly property var byHand: setup.results.filter(function (r) { return !r.fix && r.manual && r.status !== "ok" && r.status !== "skip" })
    readonly property var todo: setup.results.filter(function (r) { return r.status === "fail" || r.status === "warn" })
    readonly property var chosen: fixable.filter(function (r) { return ticked(r) })
    readonly property var list: shown === "todo" ? todo : setup.results
    function ticked(r) { return picked[r.id] !== undefined ? picked[r.id] : !r.optional }
    function tick(r, on) { var p = Object.assign({}, picked); p[r.id] = on; picked = p }
    function count(s) { return setup.results.filter(function (r) { return r.status === s }).length }
    onVisibleChanged: if (visible) setup.open()

    Card {
        title: page.m.display || "Which computer is this?"
        note: page.known ? (page.m.name ? page.m.label + ". " : "") + (page.m.how ? "Recognised by its " + page.m.how.replace("your choice", "name on your list") + "." : "")
              : page.m.id === "" ? "Looking…" : (page.m.kind === "laptop" ? "A laptop" : "A desktop") + (page.m.cpu && page.m.cpu !== "unknown" ? " with " + page.m.cpu : "") + ". It has no guide of its own, so only the general checks run. "
                + (page.m.maybe ? "It has the same processor as “" + page.m.maybe.label + "”; use that guide only if it really is that computer." : "Use Change if it's one of yours after all.")
        corner: RowLayout {
            Pill { text: "Change"; visible: page.m.id !== ""; enabled: !setup.busy; onClicked: page.choosing = !page.choosing }
        }
        Pill { visible: !!page.m.maybe && !page.m.chosen; enabled: !setup.busy; text: page.m.maybe ? "It's the " + page.m.maybe.label : ""; onClicked: setup.act("machine", { id: page.m.maybe.id }) }
        RowLayout {
            visible: page.choosing
            Layout.fillWidth: true
            Pick {
                id: which
                implicitWidth: 340
                Accessible.name: "Computer"
                textRole: "label"; valueRole: "id"
                model: [{ id: "", label: "Recognise it automatically" }].concat(setup.profiles, [{ id: "none", label: "None of these (general checks only)" }])
            }
            Pill { text: "Use this"; strong: true; onClicked: { page.choosing = false; page.picked = {}; setup.act("machine", { id: which.currentValue }) } }
        }
        RowLayout {
            visible: page.choosing && page.known
            Layout.fillWidth: true
            QQC2.TextField {
                id: nick
                Layout.preferredWidth: 340
                text: page.m.name
                placeholderText: "Your own name for it"
                Accessible.name: "Your own name for this computer"
            }
            Pill { text: "Rename"; onClicked: { page.choosing = false; setup.act("rename", { name: nick.text }) } }
        }
        QQC2.Label { visible: page.choosing && page.known; color: app.dim; wrapMode: Text.Wrap; Layout.fillWidth: true; text: "The name is saved with the guides, so sharing them on GitHub shares it too. That repo is public." }
        Flow {
            Layout.fillWidth: true
            spacing: 8
            Pill { objectName: "check"; text: setup.checked ? "Check again" : "Check this computer"; strong: !setup.checked; enabled: !setup.busy && page.m.id !== ""; onClicked: setup.act("check") }
            Pill { objectName: "setupAll"; visible: page.fixable.length > 0; strong: true; enabled: !setup.busy && page.chosen.length > 0
                text: "Apply " + page.chosen.length + (page.chosen.length === 1 ? " fix" : " fixes")
                onClicked: setup.plan("plan", { ids: page.chosen.map(function (r) { return r.id }) }) }
            Pill { visible: setup.found > 0; text: "Found on this computer"; enabled: !setup.busy
                onClicked: page.foundItems ? page.foundItems = null : setup.ask("found", {}, function (r) { page.drop = {}; if (r.ok) page.foundItems = r.items }) }
        }
        QQC2.Label { visible: !setup.checked && !setup.busy; color: app.dim; wrapMode: Text.Wrap; Layout.fillWidth: true
            text: "Compares this computer with its guide, and adds apps and settings the guide doesn't have yet. It changes nothing on the computer, and may ask for your password." }
        QQC2.Label { visible: setup.error !== ""; text: setup.error; color: app.bad; wrapMode: Text.Wrap; Layout.fillWidth: true }
    }
    JobCard { kinds: ["check", "apply"]; visible: mine && (job.running || job.kind === "apply" || job.rc !== 0) }
    Card {
        visible: !!page.foundItems
        title: "Found on this computer"
        note: "These are in the guide, so setting this computer up again after a reinstall brings them back. Tick what you don't want in it; it won't be added again. Nothing is uninstalled."
        QQC2.TextField {
            id: foundSearch
            objectName: "foundSearch"
            Layout.fillWidth: true
            placeholderText: "Search this list"
            Accessible.name: "Search what was found on this computer"
            Keys.onEscapePressed: clear()
        }
        RowLayout {
            id: foundButtons
            Layout.fillWidth: true
            spacing: 10
            readonly property var gone: Object.keys(page.drop).filter(function (k) { return page.drop[k] })
            Pill { objectName: "foundTake"; strong: true; enabled: parent.gone.length > 0 && !setup.busy; text: "Take " + parent.gone.length + " out of the guide"; onClicked: { setup.act("forget", { ids: parent.gone }); page.foundItems = null } }
            Pill { text: "Close"; onClicked: page.foundItems = null }
            QQC2.Label {
                Layout.fillWidth: true
                color: app.dim
                elide: Text.ElideRight
                text: foundSearch.text.trim() === "" ? (page.foundItems || []).length + " in the list"
                      : page.foundShown.length === 0 ? "Nothing with that name" : page.foundShown.length + " of " + (page.foundItems || []).length
            }
        }
        Repeater {
            model: page.foundItems || []                 // hidden rather than left out, so the search never loses a tick
            delegate: QQC2.CheckBox {
                required property var modelData
                visible: page.foundShown.indexOf(modelData.id) >= 0
                text: modelData.text
                checked: !!page.drop[modelData.id]
                onToggled: { var d = Object.assign({}, page.drop); d[modelData.id] = checked; page.drop = d }
            }
        }
    }
    Card {
        visible: setup.checked > 0
        title: page.todo.length ? page.todo.length + (page.todo.length === 1 ? " thing to look at" : " things to look at") : "Everything from the guide is in place"
        note: setup.notes.concat([page.count("ok") + " fine, checked at " + new Date(setup.checked * 1000).toLocaleTimeString(Qt.locale(), "HH:mm") + "."]).join("\n")
        corner: RowLayout {
            Pill { text: "To do"; on: page.shown === "todo"; onClicked: page.shown = "todo" }
            Pill { text: "All"; on: page.shown === "all"; onClicked: page.shown = "all" }
        }
        Repeater {
            model: page.list
            delegate: ColumnLayout {
                id: row
                required property var modelData
                readonly property bool isOpen: page.open === modelData.id
                Layout.fillWidth: true
                spacing: 8
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    QQC2.CheckBox { readonly property bool offered: !!row.modelData.fix && !row.modelData.ignored; opacity: offered ? 1 : 0; checked: page.ticked(row.modelData); enabled: offered && !setup.busy; onToggled: page.tick(row.modelData, checked)
                        Accessible.name: "Include " + row.modelData.title }
                    Status { status: row.modelData.status }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        QQC2.Label { text: row.modelData.title + (row.modelData.optional ? " (optional)" : ""); font.weight: Font.DemiBold; wrapMode: Text.Wrap; Layout.fillWidth: true; maximumLineCount: row.isOpen ? 20 : 2; elide: Text.ElideRight }
                        QQC2.Label { text: row.modelData.detail; color: app.dim; wrapMode: Text.Wrap; Layout.fillWidth: true; maximumLineCount: row.isOpen ? 40 : 2; elide: Text.ElideRight }
                    }
                    Pill { text: row.isOpen ? "Less" : "More"; Accessible.name: text + " about " + row.modelData.title; onClicked: page.open = row.isOpen ? "" : row.modelData.id }
                }
                ColumnLayout {
                    visible: row.isOpen
                    Layout.fillWidth: true
                    Layout.leftMargin: 34
                    spacing: 8
                    QQC2.Label { visible: text !== ""; text: row.modelData.manual ? "To do by hand: " + row.modelData.manual : ""; wrapMode: Text.Wrap; Layout.fillWidth: true }
                    QQC2.Label { visible: !!row.modelData.fix; text: row.modelData.fix ? "Fix: " + row.modelData.fix.summary + (row.modelData.fix.commands.length ? " (" + row.modelData.fix.commands.length + (row.modelData.fix.commands.length === 1 ? " command)" : " commands)") : "") : ""; wrapMode: Text.Wrap; Layout.fillWidth: true }
                    Flow {
                        Layout.fillWidth: true
                        spacing: 8
                        Pill { visible: !!row.modelData.fix; text: "Apply only this"; enabled: !setup.busy; onClicked: setup.plan("plan", { ids: [row.modelData.id] }) }
                        Pill { text: "Open in guide"; onClicked: app.openGuide(row.modelData.guide) }
                        Pill { text: row.modelData.ignored ? "Check this again" : "Ignore from now on"; enabled: !setup.busy; onClicked: setup.act("ignore", { id: row.modelData.id, on: !row.modelData.ignored }) }
                    }
                }
                Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: "#33363f" }
            }
        }
    }
    Card {
        visible: page.byHand.length > 0
        title: "To do by hand"
        Repeater {
            model: page.byHand
            delegate: Line { required property var modelData; name: modelData.title; about: modelData.manual }
        }
    }
}
