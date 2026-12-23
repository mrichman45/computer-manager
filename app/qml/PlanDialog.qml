import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

// Every command, before anything runs
QQC2.Dialog {
    id: dialog
    property var plan: ({ commands: [], edits: [], dangers: [], after: [], previews: [] })
    function show(p) { plan = p; open() }
    parent: QQC2.Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(app.width - 60, 720)
    height: Math.min(app.height - 60, column.implicitHeight + 160)
    padding: 20
    modal: true
    title: plan.count > 1 ? "Apply " + plan.count + " fixes?" : (plan.title || "") + "?"
    QQC2.ScrollView {
        id: view
        anchors.fill: parent
        contentWidth: availableWidth
        ColumnLayout {
            id: column
            width: view.availableWidth
            spacing: 12
            Repeater {
                model: dialog.plan.dangers
                delegate: QQC2.Label { required property string modelData; text: "Please read: " + modelData; color: "#ffc36b"; wrapMode: Text.Wrap; Layout.fillWidth: true }
            }
            QQC2.Label { visible: dialog.plan.edits.length > 0; text: "Files that are edited for you, with a backup first:\n" + dialog.plan.edits.map(function (e) { return "• " + e }).join("\n"); wrapMode: Text.Wrap; Layout.fillWidth: true }
            QQC2.Label { visible: dialog.plan.commands.length > 0; text: "These commands run, in this order:" }
            Rectangle {
                visible: dialog.plan.commands.length > 0
                Layout.fillWidth: true
                implicitHeight: commands.implicitHeight + 20
                radius: 8
                color: "#0c0d0f"
                TextEdit {
                    id: commands
                    anchors { left: parent.left; right: parent.right; top: parent.top; margins: 10 }
                    readOnly: true; selectByMouse: true
                    text: dialog.plan.commands.map(function (c) { return "$ " + c }).join("\n")
                    color: app.fg; selectionColor: app.accent; selectedTextColor: "#10131c"
                    font.family: "monospace"; font.pointSize: 9
                    wrapMode: TextEdit.Wrap
                }
            }
            QQC2.Label { visible: dialog.plan.previews.length > 0; text: dialog.plan.previews.join("\n\n"); color: app.dim; wrapMode: Text.Wrap; Layout.fillWidth: true }
            QQC2.Label { visible: dialog.plan.after.length > 0; text: "Afterwards: " + dialog.plan.after.join(" "); wrapMode: Text.Wrap; Layout.fillWidth: true }
            QQC2.Label { visible: !!dialog.plan.password; text: "You'll be asked for your password once."; color: app.dim; wrapMode: Text.Wrap; Layout.fillWidth: true }
        }
    }
    footer: Item {
        implicitHeight: 62
        RowLayout {
            anchors { right: parent.right; rightMargin: 20; verticalCenter: parent.verticalCenter }
            Pill { text: "Cancel"; onClicked: dialog.close() }
            Pill { objectName: "planApply"; strong: true; text: "Apply"; onClicked: { dialog.close(); setup.apply(dialog.plan.number) } }
        }
    }
}
