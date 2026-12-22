import QtQuick
// stub: Plasma5Support's executable DataSource; answers from the harness's fake outputs
Item {
    property string engine
    property var connectedSources: []
    signal newData(string source, var data)
    function connectSource(cmd) {
        harness.ran(cmd)
        Qt.callLater(function () { newData(cmd, { "stdout": harness.answer(cmd), "stderr": "", "exit code": 0 }) })
    }
    function disconnectSource(cmd) { }
}
