import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2

Sheet {
    id: page
    title: "Display"
    widest: 820
    property var screen: null
    property string problem: ""
    function load() { app.query("screen", function (r) { page.screen = r.ok ? r.screen : null; page.problem = r.ok ? "" : r.error }) }
    function set(what) { app.query("screen " + what, function (r) { app.error = r.ok ? "" : "Not changed: " + r.error; page.load() }) }
    onVisibleChanged: if (visible) load()
    Card {
        title: "Built-in screen"
        note: page.problem
        Reading { visible: !!page.screen; name: "Resolution"; value: page.screen ? page.screen.size : "" }
        Line {
            visible: !!page.screen
            name: "Refresh rate"
            about: "Higher is smoother, lower saves battery." + (app.isLegion ? " Fn+R switches it too." : "")
            Pick {
                objectName: "rates"
                implicitWidth: 120
                model: page.screen ? page.screen.rates.map(function (h) { return h + " Hz" }) : []
                currentIndex: page.screen ? page.screen.rates.indexOf(page.screen.hz) : -1
                Accessible.name: "Refresh rate"
                onActivated: function (i) { page.set("rate " + page.screen.rates[i]) }
            }
        }
        Line {
            visible: !!page.screen && !!page.screen.vrr
            name: "Adaptive refresh rate"
            about: "The screen follows the speed of the game or video, so nothing tears."
            Pick {
                readonly property var keys: ["never", "automatic", "always"]
                model: ["Off", "Automatic", "Always"]
                implicitWidth: 130
                currentIndex: page.screen ? keys.indexOf(page.screen.vrr) : -1
                Accessible.name: "Adaptive refresh rate"
                onActivated: function (i) { page.set("vrr " + keys[i]) }
            }
        }
        SwitchLine { key: "overdrive"; name: "Display overdrive"; about: "Faster pixels, for less blur in games. Can leave light trails behind moving things." }
        GraphicsLine { }
    }
}
