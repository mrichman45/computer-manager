import QtQuick
import QtQuick.Controls as QQC2
QQC2.Frame {
    id: m
    property int type: 0
    property string text
    property list<QtObject> actions
    QQC2.Label { text: m.text; wrapMode: Text.Wrap; width: m.availableWidth }
}
