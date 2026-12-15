import QtQuick
import QtQuick.Layouts
import ".."

Rectangle {
    id: root
    property string text: ""
    property string variant: "secondary" // "primary" | "secondary" | "ghost" | "danger"
    property string iconName: ""
    property int iconSize: 15
    property bool compact: false
    property alias hovered: ma.containsMouse

    signal clicked()

    implicitHeight: compact ? 30 : 36
    implicitWidth: Math.max(compact ? 30 : 40, contentRow.implicitWidth + (compact ? 18 : 26))
    radius: Theme.rMd
    opacity: enabled ? 1.0 : 0.48
    scale: ma.pressed && enabled ? 0.98 : 1.0

    color: {
        if (variant === "primary") {
            return ma.containsMouse && enabled ? Theme.accentHover : Theme.accent
        }
        if (variant === "danger") {
            return ma.containsMouse && enabled ? Theme.dangerBg : Theme.bgSurface
        }
        if (variant === "ghost") {
            return ma.containsMouse && enabled ? Theme.bgHover : "transparent"
        }
        return ma.containsMouse && enabled ? Theme.bgHover : Theme.bgSurface
    }

    border.width: variant === "ghost" || variant === "primary" ? 0 : 1
    border.color: variant === "danger" ? Theme.danger : (ma.containsMouse && enabled ? Theme.borderStrong : Theme.borderSubtle)

    Behavior on color { ColorAnimation { duration: Theme.fast; easing.type: Easing.OutQuad } }
    Behavior on border.color { ColorAnimation { duration: Theme.fast; easing.type: Easing.OutQuad } }
    Behavior on scale { NumberAnimation { duration: 100; easing.type: Easing.OutCubic } }
    Behavior on opacity { NumberAnimation { duration: Theme.fast } }

    RowLayout {
        id: contentRow
        anchors.centerIn: parent
        spacing: 6

        StudioIcon {
            visible: root.iconName !== ""
            name: root.iconName
            size: root.iconSize
            color: root.variant === "primary" ? "#ffffff" : (root.variant === "danger" ? Theme.danger : Theme.textPrimary)
        }

        Text {
            visible: root.text !== ""
            text: root.text
            font.pixelSize: root.compact ? 12 : 13
            font.weight: root.variant === "primary" ? Font.DemiBold : Font.Medium
            color: root.variant === "primary" ? "#ffffff" : (root.variant === "danger" ? Theme.danger : Theme.textPrimary)
        }
    }

    MouseArea {
        id: ma
        anchors.fill: parent
        hoverEnabled: true
        enabled: root.enabled
        cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
        onClicked: root.clicked()
    }
}
