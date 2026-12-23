import QtQuick

// My setup, Stability test and Guide ask one background process (app/checkup/engine.py); this keeps what it says.
Item {
    id: setup
    property var machine: ({ id: "", display: "", label: "", name: "", how: "" })
    property var profiles: []
    property var job: null
    readonly property bool busy: !!job && job.running
    property var results: []
    property var notes: []
    property int found: 0
    property real checked: 0
    property var test: ({ missing: [], known: false })
    property bool admin: false
    property string log: ""
    property string error: ""
    property bool used: false
    property int rev: -1
    property real logEnd: 0
    property bool asking: false
    signal jobEnded(var job)

    function ask(what, more, done) {
        used = true
        var q = more || {}
        q.ask = what
        app.query("engine '" + JSON.stringify(q).replace(/'/g, "'\\''") + "'", function (r) {
            if (!r.ok && !done) setup.error = r.error
            if (done) done(r)
        })
    }
    function act(what, more) {                           // something that changes what the pages show
        error = ""
        ask(what, more, function (r) { if (!r.ok) setup.error = r.error; setup.look() })
    }
    function look() {
        if (asking) { again = true; return }
        asking = true
        ask("state", { rev: rev, log: logEnd }, took)
    }
    property bool again: false
    function took(r) {
        asking = false
        if (r.ok) {
            var ended = busy && !r.job.running
            if (logEnd > r.log_end) { log = ""; rev = -1; again = true }   // a new process: start over
            if (!app.same(machine, r.machine)) machine = r.machine
            if (r.log) {
                var lines = log === "" || r.log_from > logEnd ? r.log : log.split("\n").concat(r.log)
                log = lines.slice(-2000).join("\n")
            }
            logEnd = r.log_end
            if (r.results) { results = r.results; notes = r.notes; found = r.found }
            rev = r.rev
            checked = r.checked
            admin = r.admin
            if (!app.same(test, r.test)) test = r.test
            job = r.job
            if (ended) jobEnded(job)
        } else error = r.error
        if (again) { again = false; look() }
    }
    function open() {                                    // a page of it is shown
        look()
        if (!profiles.length) ask("profiles", {}, function (r) { if (r.ok) setup.profiles = r.profiles })
    }
    function plan(what, more) {                          // shown first, applied only from there
        error = ""
        ask(what, more, function (r) { r.ok ? planDialog.show(r.plan) : setup.error = r.error })
    }
    function apply(number) { log = ""; act("apply", { number: number }) }
    function leave() { if (used) ask("quit", {}, function () { }) }
    Timer { interval: 1000; repeat: true; running: setup.busy; onTriggered: setup.look() }     // also while minimised: a test nobody watches stops
    Timer { interval: 45000; repeat: true; running: setup.used && !setup.busy; onTriggered: setup.look() }
    readonly property var tones: ({ ok: app.good, warn: "#ffc36b", fail: app.bad, info: app.accent, skip: app.dim })
    readonly property var words: ({ ok: "Fine", warn: "Look at this", fail: "Not done", info: "For your information", skip: "Skipped" })
}
