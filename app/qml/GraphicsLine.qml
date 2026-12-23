import QtQuick

Line {
    visible: app.graphics.available
    name: "Graphics mode"
    about: app.graphics.pending
           ? "Restart to switch to " + (app.graphics.pending === "discrete" ? "RTX only." : "hybrid.")
           : app.graphics.mode === "discrete" ? "The RTX drives the screen and never sleeps."
           : "Intel drives the screen; the RTX sleeps when nothing uses it."
    Pick {
        id: box
        readonly property int now: (app.graphics.pending || app.graphics.mode) === "discrete" ? 1 : 0
        model: ["Hybrid", "RTX only"]
        implicitWidth: 120
        enabled: app.busy === ""
        currentIndex: now
        Accessible.name: "Graphics mode"
        onActivated: function (i) {
            if (i !== now) app.askGraphics(i ? "discrete" : "hybrid")
            currentIndex = now
        }
        Connections {
            target: app
            function onTickChanged() { if (!box.popup.visible) box.currentIndex = box.now }
        }
    }
}
