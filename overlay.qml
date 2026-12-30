import QtQuick
import QtQuick.Window
import org.kde.layershell 1.0 as LayerShell

Window {
    id: win
    property string amps: "waiting for data"
    property string summary: ""
    property string alarmText: ""
    property bool alarm: false
    property bool stale: false
    property bool underGames: false
    property real backgroundOpacity: 0.45
    property bool flash: false
    // Distance from the screen edges, changed by dragging
    property int posTop: 8
    property int posRight: 8
    signal dropped(real x, real y, real grabX, real grabY)
    property bool redraw: false

    function moveTo(top, right) {
        // The bottom margin keeps it reachable when a panel takes up space
        posTop = Math.max(0, Math.min(top, Screen.height - height - 60))
        posRight = Math.max(0, Math.min(right, Screen.width - width))
        redraw = !redraw // a new frame applies the margins now, not at the next data refresh
    }

    visible: true
    width: box.width
    height: box.height
    color: "transparent"
    flags: Qt.FramelessWindowHint

    // "Top" stays below fullscreen windows, "Overlay" is above them.
    LayerShell.Window.layer: underGames && !alarm ? LayerShell.Window.LayerTop
                                                  : LayerShell.Window.LayerOverlay
    LayerShell.Window.anchors: LayerShell.Window.AnchorTop | LayerShell.Window.AnchorRight
    LayerShell.Window.margins.top: posTop
    LayerShell.Window.margins.right: posRight
    LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityNone
    LayerShell.Window.scope: "ampinel-overlay"

    Timer {
        interval: 300
        repeat: true
        running: win.alarm
        onTriggered: win.flash = !win.flash
        onRunningChanged: win.flash = running
    }

    Rectangle {
        id: box
        width: column.width + 16
        height: column.height + 10
        radius: 6
        color: win.flash ? Qt.rgba(0.85, 0, 0, 0.9)
                         : Qt.rgba(0, 0, 0, win.backgroundOpacity)

        Rectangle { // invisible pixel, repainted on every move
            width: 1
            height: 1
            color: win.redraw ? "#01000000" : "#02000000"
        }

        MouseArea {
            anchors.fill: parent
            cursorShape: Qt.SizeAllCursor
            property real grabX
            property real grabY
            onPressed: mouse => { grabX = mouse.x; grabY = mouse.y }
            // The window follows the pointer, so each step is relative to the grab point
            onPositionChanged: mouse => win.moveTo(win.posTop + mouse.y - grabY,
                                                   win.posRight - (mouse.x - grabX))
            // The pointer may now be over another monitor; the program handles that
            onReleased: mouse => win.dropped(mouse.x, mouse.y, grabX, grabY)
        }

        Column {
            id: column
            anchors.centerIn: parent

            Text {
                anchors.right: parent.right
                text: win.amps
                color: win.stale ? "#ffb000" : "white"
                font { family: "monospace"; pixelSize: 13 }
            }
            Text {
                anchors.right: parent.right
                visible: text !== ""
                text: win.alarm ? win.alarmText : win.summary
                color: "white"
                font { family: "monospace"; pixelSize: 13; bold: win.alarm }
            }
        }
    }
}
