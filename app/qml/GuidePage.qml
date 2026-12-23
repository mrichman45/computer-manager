import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

// This computer's guide, cut at its headings: a list of them beside the text
Item {
    id: page
    objectName: "guidePage"
    property var sections: []
    property string path: ""
    property bool shared: false
    property string wanted: ""
    readonly property bool wide: width > 860
    property string problem: ""
    onVisibleChanged: if (visible) { setup.open(); look() }
    Connections { target: setup; function onJobEnded(job) { if (page.visible) page.look() } function onMachineChanged() { if (page.visible) page.look() } }
    function look() {
        setup.ask("guide", {}, function (r) {
            page.problem = r.ok ? "" : r.error
            if (!r.ok) return
            page.path = r.path
            page.shared = r.shared
            if (!app.same(page.sections, r.sections)) page.sections = r.sections
            if (page.wanted !== "") page.jump(page.wanted)
        })
    }
    function jump(anchor) {
        wanted = anchor
        for (var i = 0; i < sections.length; i++) {
            if (sections[i].anchors.indexOf(anchor) >= 0) { text.positionViewAtIndex(i, ListView.Beginning); wanted = ""; return }
        }
        if (sections.length && visible) { problem = "The guide has no section for that yet."; wanted = "" }
    }
    function link(url) { url.charAt(0) === "#" ? jump(url.slice(1)) : Qt.openUrlExternally(url) }
    ColumnLayout {
        anchors { fill: parent; margins: 24 }
        spacing: 14
        RowLayout {
            Layout.fillWidth: true
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                QQC2.Label { text: "Guide"; font.bold: true; font.pointSize: 18 }
                QQC2.Label { text: page.problem || page.path; color: page.problem ? app.bad : app.dim; elide: Text.ElideMiddle; Layout.fillWidth: true }
            }
            Pill { text: "Edit"; enabled: page.path !== ""; onClicked: Qt.openUrlExternally("file://" + page.path) }
            Pill { visible: page.shared; text: "Share on GitHub"; enabled: !setup.busy; onClicked: setup.plan("plan_sync") }
        }
        JobCard {
            kinds: ["sync"]
            note: mine && !job.running && job.rc ? "If GitHub wants you to sign in, run this once in a terminal: gh auth login" : mine ? job.line : ""
        }
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 20
            ListView {
                id: contents
                visible: page.wide
                Layout.preferredWidth: 250
                Layout.fillHeight: true
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                model: page.sections
                QQC2.ScrollBar.vertical: QQC2.ScrollBar { }
                delegate: QQC2.ItemDelegate {
                    id: entry
                    required property var modelData
                    required property int index
                    readonly property bool listed: modelData.level === 2
                    visible: listed
                    width: contents.width - 10
                    height: listed ? implicitHeight : 0
                    contentItem: QQC2.Label { text: entry.modelData.title.replace(/[*`]/g, ""); wrapMode: Text.Wrap; color: entry.hovered ? app.accent : app.fg }
                    background: Rectangle { radius: 6; color: entry.hovered ? "#26282e" : "transparent"; border.width: entry.visualFocus ? 2 : 0; border.color: app.accent }
                    onClicked: text.positionViewAtIndex(index, ListView.Beginning)
                }
            }
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                radius: 14
                color: app.panel
                ListView {
                    id: text
                    objectName: "guideText"
                    anchors { fill: parent; margins: 20 }
                    clip: true
                    spacing: 16
                    boundsBehavior: Flickable.StopAtBounds
                    cacheBuffer: 2000
                    model: page.sections
                    QQC2.ScrollBar.vertical: QQC2.ScrollBar { }
                    delegate: ColumnLayout {
                        required property var modelData
                        width: text.width - 14
                        spacing: 8
                        QQC2.Label { visible: text !== ""; text: modelData.title.replace(/[*`]/g, ""); font.bold: true; font.pointSize: modelData.level === 1 ? 16 : modelData.level === 2 ? 14 : 11; wrapMode: Text.Wrap; Layout.fillWidth: true }
                        TextEdit {
                            visible: modelData.text !== ""
                            Layout.fillWidth: true
                            readOnly: true; selectByMouse: true
                            textFormat: TextEdit.MarkdownText
                            text: modelData.text
                            color: app.fg; selectionColor: app.accent; selectedTextColor: "#10131c"
                            wrapMode: TextEdit.Wrap
                            onLinkActivated: function (url) { page.link(url) }
                            HoverHandler { cursorShape: parent.hoveredLink ? Qt.PointingHandCursor : Qt.IBeamCursor }
                        }
                    }
                }
            }
        }
    }
}
