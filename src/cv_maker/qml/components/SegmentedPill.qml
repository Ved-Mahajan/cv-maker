import QtQuick
import ".."

Rectangle {
    id: root
    property var items: [] // [{id: "...", label: "...", badge: false}]
    property string currentId: ""
    property bool compact: false

    signal selected(string itemId)

    implicitHeight: compact ? 32 : 36
    implicitWidth: row.implicitWidth + 6
    radius: Theme.rMd
    color: Theme.bgTrack
    border.width: 1
    border.color: Theme.borderSubtle

    Behavior on color { ColorAnimation { duration: Theme.fast } }
    Behavior on border.color { ColorAnimation { duration: Theme.fast } }

    property int currentIndex: {
        for (var i = 0; i < items.length; ++i) {
            if (items[i].id === currentId) return i
        }
        return 0
    }

    Rectangle {
        id: indicator
        y: 3
        height: root.height - 6
        radius: Theme.rSm
        color: Theme.bgSurface
        border.width: 1
        border.color: Theme.borderSubtle
        visible: rep.count > 0 && root.currentIndex >= 0
        x: {
            var it = rep.itemAt(root.currentIndex)
            return it ? it.x + 3 : 3
        }
        width: {
            var it = rep.itemAt(root.currentIndex)
            return it ? it.width : 0
        }

        Behavior on x { NumberAnimation { duration: Theme.normal; easing.type: Easing.OutCubic } }
        Behavior on width { NumberAnimation { duration: Theme.normal; easing.type: Easing.OutCubic } }
        Behavior on color { ColorAnimation { duration: Theme.fast } }
    }

    Row {
        id: row
        anchors.centerIn: parent
        spacing: 2

        Repeater {
            id: rep
            model: root.items

            delegate: Item {
                required property var modelData
                required property int index
                height: root.height - 6
                width: lbl.implicitWidth + (modelData.badge ? 28 : 20)

                Row {
                    anchors.centerIn: parent
                    spacing: 5
                    Text {
                        id: lbl
                        text: modelData.label
                        font.pixelSize: root.compact ? 12 : 13
                        font.weight: root.currentId === modelData.id ? Font.DemiBold : Font.Medium
                        color: root.currentId === modelData.id ? Theme.textPrimary : Theme.textSecondary
                        Behavior on color { ColorAnimation { duration: Theme.fast } }
                    }
                    Rectangle {
                        visible: !!modelData.badge
                        width: 6
                        height: 6
                        radius: 3
                        anchors.verticalCenter: parent.verticalCenter
                        color: Theme.accent
                    }
                }

                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.selected(modelData.id)
                }
            }
        }
    }
}
