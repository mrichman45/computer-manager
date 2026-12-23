import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

// What's running now, or how the last one ended, with everything it printed
Card {
    id: card
    property var kinds: []
    readonly property var job: setup.job
    readonly property bool mine: !!job && kinds.indexOf(job.kind) >= 0
    property bool open: false
    visible: mine
    title: mine ? job.running ? job.title : job.rc ? job.title + ": it stopped with a problem" : job.title + ": done" : ""
    note: !mine ? "" : job.running ? (job.of ? "Step " + job.step + " of " + job.of + ": " : "") + job.line : job.line
    Bar { visible: card.mine && card.job.running && card.job.of > 0; value: card.mine && card.job.of ? card.job.step / card.job.of : 0 }
    Pill { visible: setup.log !== ""; text: card.open ? "Hide the output" : "Show the output"; onClicked: card.open = !card.open }
    onJobChanged: if (mine && !job.running && job.rc) open = true
    Rectangle {
        visible: card.open && setup.log !== ""
        Layout.fillWidth: true
        implicitHeight: 280
        radius: 8
        color: "#0c0d0f"
        QQC2.ScrollView {
            id: scroll
            anchors { fill: parent; margins: 10 }
            contentWidth: availableWidth
            QQC2.TextArea {
                readOnly: true
                text: setup.log
                wrapMode: TextEdit.WrapAnywhere
                font.family: "monospace"; font.pointSize: 9
                background: null
                Accessible.name: "Output"
                onTextChanged: cursorPosition = length
            }
        }
    }
}
