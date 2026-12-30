import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as QQC2
import QtQuick.Dialogs as Dialogs
import org.kde.plasma.plasma5support as P5Support

// Computer Manager: the settings app. It only runs `computerctl`. It asks for the status every 2 s while its window is
// showing, and not at all while it's minimised or closed. The other files here use this window as `app`.
QQC2.ApplicationWindow {
    id: app
    title: "Computer Manager"
    width: 1280
    height: 860
    minimumWidth: 620
    minimumHeight: 480
    visible: true
    color: "#111214"

    // ---------- colors ----------
    readonly property color panel: "#24262b"
    readonly property color deep: "#1c2438"          // cards on the pages with a colour band
    readonly property color raised: "#383b45"
    readonly property color accent: "#a9c7ff"
    readonly property color selected: "#3a4070"
    readonly property color fg: "#f1f3f8"
    readonly property color dim: "#b0b4c0"
    readonly property color good: "#35d39c"
    readonly property color bad: "#ff7a70"
    palette {
        window: "#24262b"; windowText: app.fg; base: "#1a1b1f"; alternateBase: "#24262b"; text: app.fg
        button: app.raised; buttonText: app.fg; brightText: "#ffffff"; highlight: app.accent; highlightedText: "#10131c"
        light: "#565963"; midlight: "#474a55"; mid: "#6b6f7b"; dark: "#c9d6f5"; shadow: "#000000"
        toolTipBase: "#383b45"; toolTipText: app.fg; placeholderText: "#9095a3"; link: app.accent
    }

    // ---------- what the laptop says ----------
    property var st: ({ service: "starting" })
    property int tick: 0                 // goes up with every answer, so switches show what the laptop says
    property string busy: ""             // the setting being changed
    property string error: ""
    readonly property bool running: st.service === "running"
    readonly property bool isMsi: running && st.msi === true
    readonly property var kbdLight: st.kbd_backlight || ({ available: false })
    readonly property bool isLegion: running && st.laptop.legion === true
    // a Legion explains what its driver is missing; other laptops only show what they have
    function shown(key) { return isLegion || sw(key).available }
    readonly property var switches: st.switches || ({})
    readonly property var limits: sw("power_limits")
    readonly property var graphics: st.graphics || ({ available: false })
    readonly property var sensors: st.sensors || ({ fans: [] })
    readonly property var battery: st.battery || ({})
    readonly property bool isLaptop: running && st.laptop.kind === "laptop"
    readonly property bool hasBattery: battery.percent !== null && battery.percent !== undefined
    readonly property var cpu: st.cpu || ({})
    readonly property var memory: st.memory || ({ used: 0, total: 0 })
    property var drives: []              // these three are only replaced when they change, so lists aren't rebuilt every 2 s
    property var device: []
    readonly property var noLight: ({ looks: [], current: "auto", now: {}, error: "" })
    property var light: noLight
    property real load: 0                // of the processor, 0 to 1
    property var history: []             // for the charts
    readonly property int historyMax: 150
    readonly property var pickable: light.looks.filter(function (l) { return l.key !== "battery" && l.key !== "game" })
    function look(key) { return light.looks.filter(function (l) { return l.key === key })[0] || null }
    readonly property string gpuName: isMsi ? "NVIDIA" : "RTX"
    readonly property string gpuText: st.rtx === "suspended" ? "Asleep" : st.rtx === "off" ? "Off" : sensors.gpu_temp ? sensors.gpu_temp + " °C" : "Awake"
    readonly property string timeLeft: {
        var b = st.battery_details
        if (!b || !b.minutes) return ""
        var h = Math.floor(b.minutes / 60), m = b.minutes % 60
        return (h ? h + " h " : "") + m + " min " + (b.state === "Charging" ? "until full" : "left")
    }
    readonly property var modes: [
        { key: "quiet", label: "Quiet", dot: "#1e88e5", tip: "Blue light. Lowest noise and speed." },
        { key: "balanced", label: "Balanced", dot: "#ffffff", tip: "White light. For everyday use." },
        { key: "performance", label: "Performance", dot: "#e53935", tip: "Red light. Full speed." },
        { key: "custom", label: "Custom", dot: "#8e24aa", tip: "Purple light. Uses your own limits from the Tuning page." },
        { key: "turbo", label: "Turbo", dot: "#fb8c00", tip: "" }
    ]
    function modeTip(m) {
        return m.key === "turbo" ? "MSI's fastest mode. Hotter and louder than Performance."
               : !limits.available && !isMsi ? m.tip
               : m.key === "quiet" ? "Lowest noise and speed." : m.key === "performance" ? "Full speed." : "For everyday use."
    }
    function sw(key) { return switches[key] || { available: false, on: null } }
    function size(n, binary) {
        if (!n) return "–"
        if (binary) return (n / 1073741824).toFixed(1) + " GB"
        return n >= 1e12 ? (n / 1e12).toFixed(2) + " TB" : Math.round(n / 1e9) + " GB"
    }

    // ---------- commands ----------
    property var waiting: ({})           // answers that go to one page
    function change(what, args) {
        busy = what
        error = ""
        exec.connectSource("computerctl " + args + " --json")
    }
    function query(args, done) {
        var w = waiting, cmd = "computerctl " + args + " --json"
        w[cmd] = done
        waiting = w
        exec.connectSource(cmd)
    }
    function refresh() { exec.connectSource(statusCmd) }
    readonly property string statusCmd: "computerctl status --json"
    function same(a, b) { return JSON.stringify(a) === JSON.stringify(b) }
    function took(r) {
        var old = st.cpu
        st = r || { service: "not running", error: "computerctl didn't answer" }
        if (old && st.cpu && st.cpu.total > old.total) load = (st.cpu.busy - old.busy) / (st.cpu.total - old.total)
        if (!same(st.light || noLight, light)) light = st.light || noLight
        if (!same(st.drives || [], drives)) drives = st.drives || []
        if (running) {
            var fans = sensors.fans || []
            history = history.concat([{ cpu: sensors.cpu_temp, gpu: sensors.gpu_temp, fan1: fans[0] ? fans[0].rpm : null, fan2: fans[1] ? fans[1].rpm : null,
                                        load: old ? load * 100 : null, battery: st.battery_details ? st.battery_details.percent : null }]).slice(-historyMax)
            if (!device.length) query("info", function (i) { if (i.ok) { app.device = i.device } })
        }
        tick++
    }
    P5Support.DataSource {
        id: exec
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) {
            disconnectSource(source)
            var r = null
            try { r = JSON.parse(data["stdout"]) } catch (e) { }
            if (source === app.statusCmd) { app.took(r); return }
            var done = app.waiting[source]
            if (done) {
                delete app.waiting[source]
                done(r || { ok: false, error: "computerctl didn't answer" })
                return
            }
            app.busy = ""
            if (!r || !r.ok) app.error = "Not changed: " + (r && r.error ? r.error : "computerctl didn't answer")
            app.refresh()
        }
    }
    Timer {
        interval: 2000
        repeat: true; triggeredOnStart: true
        running: app.visible && app.visibility !== Window.Minimized
        onTriggered: if (app.busy === "") app.refresh()
    }
    TextEdit { id: clip; visible: false }
    function openGuide(anchor) { page = "guide"; guidePage.jump(anchor) }
    function copy(text) { clip.text = text; clip.selectAll(); clip.copy() }

    // ---------- pages ----------
    property string page: "home"
    readonly property bool alone: ["setup", "test", "guide"].indexOf(page) >= 0      // these work without the service
    readonly property var pages: [
        { key: "home", label: "Home", icon: "go-home-symbolic", show: true, find: "" },
        { key: "performance", label: "Performance", icon: "speedometer", show: true, find: "power mode quiet balanced custom turbo fans full speed cooler boost graphics hybrid discrete rtx overdrive auto close cpu memory power limits" },
        { key: "tuning", label: "Tuning", icon: "configure", show: isLegion && st.laptop.tuned !== false && !!st.driver && st.driver.legion === true, find: "overclock fan curve power limit watts pl1 pl2 tau temperature limit gpu clocks core memory tgp dynamic boost" },
        { key: "power", label: "Power", icon: "battery-full-symbolic", group: "Device", show: hasBattery || isLaptop || sw("charge_limit").available || sw("usb_charging").available, find: "battery calibration calibrate health cycles charge limit conservation rapid charging usb charging temperature" },
        { key: "display", label: "Display", icon: "computer-laptop-symbolic", show: true, find: "screen refresh rate hz adaptive vrr g-sync overdrive" },
        { key: "sound", label: "Sound and camera", icon: "audio-volume-high-symbolic", show: sw("camera").available || sw("rtx_audio").available || sw("speaker_tuning").available, find: "webcam hdmi speaker tuning" },
        { key: "input", label: "Input", icon: "input-keyboard-symbolic", show: true, find: "fn lock windows key touchpad keyboard filter double letters lenovo keys caps lock num lock" },
        { key: "light", label: "Lighting", icon: "draw-brush-symbolic", group: "Keyboard", show: sw("keyboard_light").available || kbdLight.available, find: "keyboard rgb color look effect rainbow wave backlight per key" },
        { key: "macro", label: "Macro keys", icon: "media-record-symbolic", show: !!st.macros, find: "macro number pad record" },
        { key: "setup", label: "My setup", icon: "run-build", group: "This computer", show: true, find: "checkup guide fixes set up reinstall scan checks apps found" },
        { key: "test", label: "Stability test", icon: "system-run-symbolic", show: true, find: "checkup stress hardware processor memory ram graphics drives smart temperature" },
        { key: "guide", label: "Guide", icon: "help-contents-symbolic", show: true, find: "checkup fix log github sync notes how to" },
        { key: "updates", label: "System update", icon: "view-refresh-symbolic", group: "System", show: true, find: "updates drivers history firmware bios computer manager laptop control version leftovers orphans cache" },
        { key: "diagnostics", label: "Diagnostics", icon: "view-statistics", show: true, find: "temperature monitor fans chart cpustat live clock speed cores throttle battery watch" },
        { key: "automation", label: "Automation", icon: "system-run-symbolic", show: sw("legion_power").available || sw("legion_session").available, find: "legion-system legion-session headset services speed cap fan boost battery saving steam" },
        { key: "details", label: "Device details", icon: "help-about-symbolic", show: true, find: "serial number bios model processor memory kernel version" }
    ]
    readonly property bool slim: width < 900 || folded
    property bool folded: false

    Setup { id: setup; onJobEnded: leaving.close() }
    onClosing: function (close) {
        if (!setup.busy || setup.job.kind === "check" || leaving.sure) { setup.leave(); return }
        close.accepted = false
        leaving.open()
    }

    // ---------- questions ----------
    QQC2.Dialog {
        id: leaving
        property bool sure: false
        readonly property bool testing: !!setup.job && setup.job.kind === "test"
        parent: QQC2.Overlay.overlay
        anchors.centerIn: parent
        width: Math.min(app.width - 80, 480)
        padding: 20
        modal: true
        title: testing ? "Stop the test and close?" : "Close while this is running?"
        QQC2.Label { width: leaving.availableWidth; wrapMode: Text.Wrap; text: leaving.testing ? "The stability test is still running." : setup.job ? setup.job.title + " goes on without this window until it's done." : "" }
        footer: Item {
            implicitHeight: 62
            RowLayout {
                anchors { right: parent.right; rightMargin: 20; verticalCenter: parent.verticalCenter }
                Pill { text: "Keep open"; onClicked: leaving.close() }
                Pill { strong: true; text: leaving.testing ? "Stop and close" : "Close"; onClicked: { leaving.sure = true; app.close() } }
            }
        }
    }
    PlanDialog { id: planDialog }
    property var colorDone: null
    function askColor(now, done) { colorDone = done; colorDialog.selectedColor = now; colorDialog.open() }
    Dialogs.ColorDialog { id: colorDialog; onAccepted: app.colorDone(selectedColor) }
    function askGraphics(mode) { graphicsDialog.wanted = mode; graphicsDialog.open() }
    QQC2.Dialog {
        id: graphicsDialog
        property string wanted
        parent: QQC2.Overlay.overlay
        anchors.centerIn: parent
        width: Math.min(app.width - 80, 520)
        padding: 20
        modal: true
        title: wanted === "discrete" ? "Switch to RTX only?" : "Switch to hybrid graphics?"
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        onAccepted: app.change("graphics", "graphics " + wanted)
        QQC2.Label {
            width: graphicsDialog.availableWidth
            wrapMode: Text.Wrap
            text: (graphicsDialog.wanted === "discrete"
                   ? "The RTX will drive the built-in screen and never sleep, so the battery lasts much less."
                   : "The Intel graphics will drive the built-in screen, and the RTX can sleep when nothing uses it.")
                  + "\n\nIt takes effect after a restart. If the screen stays black after that, change it back in the BIOS setup (F2 while starting)."
        }
    }

    component Notice: Rectangle {
        property string text
        property color tone: app.bad
        Layout.fillWidth: true
        Layout.leftMargin: 24; Layout.rightMargin: 24; Layout.topMargin: 10
        implicitHeight: said.implicitHeight + 24
        radius: 8
        color: "#000000"
        Rectangle { width: 4; height: parent.height; radius: 2; color: parent.tone }
        QQC2.Label { id: said; text: parent.text; wrapMode: Text.Wrap; anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 18 } }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0
        Rectangle {                      // the sidebar
            Layout.fillHeight: true
            implicitWidth: app.slim ? 60 : 224
            color: "#16171a"
            QQC2.ScrollView {
                id: side
                anchors { fill: parent; margins: 8 }
                contentWidth: availableWidth
                QQC2.ScrollBar.horizontal.policy: QQC2.ScrollBar.AlwaysOff
                ColumnLayout {
                    width: side.availableWidth
                    spacing: 4
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 48
                        QQC2.ToolButton {
                            icon { name: app.isLaptop ? "computer-laptop" : "computer"; width: 26; height: 26; color: app.accent }
                            Accessible.name: "Fold the sidebar"
                            background: Rectangle { radius: 8; color: parent.hovered ? "#26282e" : "transparent"; border.width: parent.visualFocus ? 2 : 0; border.color: app.accent }
                            onClicked: app.folded = !app.folded
                        }
                        QQC2.Label { visible: !app.slim; text: "Computer Manager"; font.bold: true; font.pointSize: 11 }
                    }
                    Repeater {
                        model: app.pages
                        delegate: ColumnLayout {
                            id: entry
                            required property var modelData
                            visible: modelData.show
                            Layout.fillWidth: true
                            spacing: 4
                            QQC2.Label { visible: !!entry.modelData.group && !app.slim; text: entry.modelData.group || ""; color: app.dim; font.pointSize: 8; Layout.topMargin: 14; Layout.leftMargin: 12 }
                            QQC2.ItemDelegate {
                                id: item
                                objectName: "page-" + entry.modelData.key
                                Layout.fillWidth: true
                                implicitHeight: 42
                                text: entry.modelData.label
                                display: app.slim ? QQC2.AbstractButton.IconOnly : QQC2.AbstractButton.TextBesideIcon
                                spacing: 14
                                font.weight: Font.DemiBold
                                icon { name: entry.modelData.icon; width: 20; height: 20; color: app.page === entry.modelData.key ? app.accent : app.fg }
                                Accessible.name: text
                                QQC2.ToolTip.text: text
                                QQC2.ToolTip.visible: app.slim && hovered
                                onClicked: app.page = entry.modelData.key
                                background: Rectangle {
                                    radius: 8
                                    color: app.page === entry.modelData.key ? app.selected : item.hovered ? "#26282e" : "transparent"
                                    border.width: item.visualFocus ? 2 : 0; border.color: app.accent
                                    Rectangle { visible: app.page === entry.modelData.key; width: 3; height: parent.height - 12; y: 6; radius: 2; color: app.accent }
                                }
                            }
                        }
                    }
                }
            }
        }
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0
            QQC2.TextField {             // search
                id: search
                objectName: "search"
                Layout.alignment: Qt.AlignHCenter
                Layout.topMargin: 10; Layout.bottomMargin: 10
                Layout.preferredWidth: Math.min(460, app.width - 140)
                leftPadding: 18
                placeholderText: "Search settings"
                Accessible.name: "Search settings"
                readonly property var found: text.trim() === "" ? [] : app.pages.filter(function (p) {
                    return p.show && text.toLowerCase().trim().split(/\s+/).every(function (w) { return (p.label.toLowerCase() + " " + p.find).indexOf(w) >= 0 })
                })
                function go(p) { app.page = p.key; text = ""; focus = false }
                onAccepted: if (found.length) go(found[0])
                Keys.onEscapePressed: text = ""
                background: Rectangle { implicitHeight: 34; radius: 17; color: "transparent"; border.width: search.activeFocus ? 2 : 1; border.color: search.activeFocus ? app.accent : "#6b6f7b" }
                QQC2.Popup {
                    y: search.height + 4
                    width: search.width
                    visible: search.activeFocus && search.text.trim() !== ""
                    closePolicy: QQC2.Popup.NoAutoClose
                    ColumnLayout {
                        width: parent.width
                        QQC2.Label { visible: !search.found.length; text: "Nothing found"; color: app.dim }
                        Repeater {
                            model: search.found
                            delegate: QQC2.ItemDelegate { required property var modelData; Layout.fillWidth: true; text: modelData.label; onClicked: search.go(modelData) }
                        }
                    }
                }
            }
            Notice { visible: !app.running && app.st.service !== "starting"; text: "Can't reach the Computer Manager service, so only My setup, Stability test and Guide work: " + (app.st.error || "") }
            Notice { visible: app.isLegion && !app.st.driver.legion; tone: "#ffc36b"
                text: "The Legion driver isn't loaded, so most settings are missing. In a terminal: sudo modprobe legion_laptop" }
            Notice { visible: app.isMsi && !app.st.driver.msi; tone: "#ffc36b"
                text: "The MSI driver isn't running, so most settings are missing. On My setup, apply “MSI fan, power and battery driver”, then restart." }
            Notice { visible: app.running && app.st.vantage === true; tone: "#ffc36b"
                text: "The old Lenovo Vantage is still installed. In a terminal: sudo computerctl remove-vantage" }
            Notice { visible: app.error !== ""; text: app.error }

            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true
                visible: app.running || app.alone
                HomePage { anchors.fill: parent; visible: app.page === "home" }
                PerformancePage { anchors.fill: parent; visible: app.page === "performance" }
                TuningPage { anchors.fill: parent; visible: app.page === "tuning" }
                PowerPage { anchors.fill: parent; visible: app.page === "power" }
                DisplayPage { anchors.fill: parent; visible: app.page === "display" }
                SoundPage { anchors.fill: parent; visible: app.page === "sound" }
                InputPage { anchors.fill: parent; visible: app.page === "input" }
                LightingPage { anchors.fill: parent; visible: app.page === "light" }
                MacroPage { anchors.fill: parent; visible: app.page === "macro" }
                SetupPage { anchors.fill: parent; visible: app.page === "setup" }
                TestPage { anchors.fill: parent; visible: app.page === "test" }
                GuidePage { id: guidePage; anchors.fill: parent; visible: app.page === "guide" }
                UpdatesPage { anchors.fill: parent; visible: app.page === "updates" }
                DiagnosticsPage { anchors.fill: parent; visible: app.page === "diagnostics" }
                AutomationPage { anchors.fill: parent; visible: app.page === "automation" }
                DetailsPage { anchors.fill: parent; visible: app.page === "details" }
            }
            Item { Layout.fillHeight: true; visible: !app.running && !app.alone }
        }
    }
}
