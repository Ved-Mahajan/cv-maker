import QtQuick
import QtQuick.Layouts
import ".."

Item {
    id: root
    property bool open: false
    property string title: ""
    property int maxWidth: 640
    property int maxHeight: 620
    default property alias content: bodyCol.data

    signal closed()

    anchors.fill: parent
    visible: opacity > 0.01
    opacity: open ? 1.0 : 0.0
    z: 100

    Behavior on opacity { NumberAnimation { duration: Theme.normal; easing.type: Easing.OutQuad } }

    Keys.onEscapePressed: if (open) closed()

    Rectangle {
        anchors.fill: parent
        color: Theme.scrim
        MouseArea {
            anchors.fill: parent
            onClicked: root.closed()
        }
    }

    Rectangle {
        id: card
        anchors.centerIn: parent
        width: Math.min(root.maxWidth, root.width - 48)
        height: Math.min(root.maxHeight, root.height - 48)
        radius: Theme.rXl
        color: Theme.bgSurface
        border.width: 1
        border.color: Theme.borderSubtle
        scale: root.open ? 1.0 : 0.96
        clip: true

        Behavior on scale { NumberAnimation { duration: Theme.normal; easing.type: Easing.OutCubic } }
        Behavior on color { ColorAnimation { duration: Theme.fast } }

        // Block clicks from falling through to scrim
        MouseArea { anchors.fill: parent; onClicked: {} }

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 20
            spacing: 14

            RowLayout {
                Layout.fillWidth: true
                Text {
                    Layout.fillWidth: true
                    text: root.title
                    font.pixelSize: 17
                    font.weight: Font.DemiBold
                    color: Theme.textPrimary
                }
                StudioButton {
                    compact: true
                    variant: "ghost"
                    iconName: "x"
                    onClicked: root.closed()
                }
            }

            Rectangle { Layout.fillWidth: true; height: 1; color: Theme.borderSubtle }

            ColumnLayout {
                id: bodyCol
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: 12
            }
        }
    }
}
