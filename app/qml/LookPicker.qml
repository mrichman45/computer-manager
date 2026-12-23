import QtQuick

Pick {
    id: box
    readonly property int now: app.pickable.map(function (l) { return l.key }).indexOf(app.light.current)
    textRole: "label"
    valueRole: "key"
    model: app.pickable
    enabled: app.busy === "" && app.pickable.length > 0
    currentIndex: now
    Accessible.name: "Look"
    onActivated: app.change("light", "light " + currentValue)
    Connections {
        target: app
        function onTickChanged() { if (!box.popup.visible) box.currentIndex = box.now }
    }
}
