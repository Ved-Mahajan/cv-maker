import QtQuick
import QtQuick.Layouts
import ".."

Rectangle {
    id: root
    property string title: ""
    property string subtitle: ""
    property bool expanded: true
    property bool checkable: false
    property bool checked: true
    default property alias content: bodyCol.data

    signal toggled(bool isChecked)

    implicitHeight: headerRow.height + (expanded ? bodyWrap.height + 10 : 0) + 16
    radius: Theme.rLg
    color: Theme.bgSurface
    border.width: 1
    border.color: Theme.borderSubtle
    clip: true

    Behavior on color { ColorAnimation { duration: Theme.fast } }
    Behavior on border.color { ColorAnimation { duration: Theme.fast } }

    RowLayout {
        id: headerRow
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: 12
        height: 26
        spacing: 8

        Rectangle {
            visible: root.checkable
            width: 18
            height: 18
            radius: 5
            color: root.checked ? Theme.accent : Theme.bgSurface
            border.width: 1.5
            border.color: root.checked ? Theme.accent : Theme.borderStrong
            Behavior on color { ColorAnimation { duration: Theme.fast } }

            StudioIcon {
                anchors.centerIn: parent
                visible: root.checked
                name: "check"
                size: 12
                color: "#ffffff"
            }

            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: {
                    root.checked = !root.checked
                    root.expanded = root.checked
                    root.toggled(root.checked)
                }
            }
        }

        Column {
            Layout.fillWidth: true
            spacing: 1
            Text {
                text: root.title
                font.pixelSize: 13
                font.weight: Font.DemiBold
                color: Theme.textPrimary
                elide: Text.ElideRight
                width: parent.width
            }
            Text {
                visible: root.subtitle !== ""
                text: root.subtitle
                font.pixelSize: 11
                color: Theme.textMuted
                elide: Text.ElideRight
                width: parent.width
            }
        }

        Item {
            width: 24
            height: 24
            StudioIcon {
                anchors.centerIn: parent
                name: "chevronDown"
                size: 15
                color: Theme.textSecondary
                rotation: root.expanded ? 0 : -90
                Behavior on rotation { NumberAnimation { duration: Theme.normal; easing.type: Easing.OutCubic } }
            }
            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: root.expanded = !root.expanded
            }
        }
    }

    Item {
        id: bodyWrap
        anchors.top: headerRow.bottom
        anchors.topMargin: 8
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.leftMargin: 12
        anchors.rightMargin: 12
        height: root.expanded ? bodyCol.implicitHeight : 0
        opacity: root.expanded ? 1.0 : 0.0
        clip: true

        Behavior on height { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
        Behavior on opacity { NumberAnimation { duration: 160 } }

        ColumnLayout {
            id: bodyCol
            width: parent.width
            spacing: 8
        }
    }
}
