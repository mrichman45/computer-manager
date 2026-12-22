import QtQuick
// stub: a plasmoid shown as its full representation (and its compact one beside it)
Item {
    id: p
    property bool expanded: true
    property string toolTipMainText
    property string toolTipSubText
    property Component compactRepresentation
    property Component fullRepresentation
    width: 420; height: 360
    Loader { id: full; sourceComponent: p.fullRepresentation; x: 0; y: 40; width: p.width; height: p.height - 40 }
    Loader { sourceComponent: p.compactRepresentation; x: 4; y: 4; width: 120; height: 28 }
}
