import QtQuick
import QtQuick.Controls.Basic as QQC2

Sheet {
    title: "Input"
    widest: 820
    Card {
        title: "Keyboard"
        SwitchLine { key: "fn_lock"; name: "Fn lock"; about: "F1 to F12 work without holding Fn. Fn+Esc also switches it." }
        SwitchLine { key: "fn_left"; visible: info.available; name: "Fn key on the left"; about: "Swaps the Fn and Windows keys: on, Fn is the left one of the two." }
        SwitchLine { key: "win_lock"; name: "Windows key lock"; about: "The Windows key does nothing, so a game never loses the screen by accident." }
        SwitchLine { key: "lenovo_keys"; visible: info.available; name: "Lenovo keys"
            about: "What Fn+R, Fn+N, Fn+PrtSc and the others do, and the pop-ups for them, Caps Lock and Num Lock." }
        SwitchLine { key: "keyboard_filter"; visible: info.available; name: "Keyboard filter"; about: "Stops worn keys from typing letters twice, on keyboards you connect." }
        Line {
            visible: app.sw("keyboard_filter").on === true
            name: "Filter time"
            about: "A repeat faster than this counts as a worn key. 45 ms is normal."
            QQC2.SpinBox {
                id: ms
                from: 20; to: 100; stepSize: 5
                enabled: app.busy === ""
                value: app.sw("keyboard_filter").ms || 45
                textFromValue: function (v) { return v + " ms" }
                valueFromText: function (t) { return parseInt(t) || 45 }
                Accessible.name: "Filter time"
                onValueModified: send.restart()
                Timer { id: send; interval: 700; onTriggered: app.change("filter_ms", "filter-ms " + ms.value) }
                Connections {
                    target: app
                    function onTickChanged() { if (!send.running && !ms.activeFocus) ms.value = app.sw("keyboard_filter").ms || 45 }
                }
            }
        }
    }
    Card {
        title: "Touchpad"
        visible: app.shown("touchpad")
        SwitchLine { key: "touchpad"; name: "Touchpad"; about: "The same as Fn+F10 and KDE's own switch." }
    }
}
