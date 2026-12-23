import QtQuick

// One of computerctl's on/off settings
Line {
    id: row
    property string key
    readonly property var info: app.sw(key)
    available: info.available
    visible: app.shown(key)
    Toggle {
        id: toggle
        objectName: row.key
        enabled: row.info.available && row.info.on !== null && app.busy === ""
        Accessible.name: row.name
        checked: row.info.on === true
        onToggled: app.change(row.key, "set " + row.key + " " + (checked ? "on" : "off"))
        Connections {
            target: app
            function onTickChanged() { toggle.checked = row.info.on === true }
        }
    }
}
