import QtQuick
import QtQuick.Controls as QQC2
// stub: Kirigami.ApplicationWindow with a one-page pageStack
QQC2.ApplicationWindow {
    id: w
    property PageStack pageStack: PageStack {
        onInitialPageChanged: if (initialPage) { initialPage.parent = w.contentItem; initialPage.anchors.fill = w.contentItem }
    }
}
