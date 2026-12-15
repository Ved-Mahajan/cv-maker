import QtQuick
import QtQuick.Layouts
import ".."

Column {
    id: root
    anchors.right: parent.right
    anchors.bottom: parent.bottom
    anchors.margins: 20
    width: 340
    spacing: 8
    z: 200

    ListModel { id: toastModel }

    function push(kind, title, detail) {
        toastModel.append({kind: kind || "info", title: title || "", detail: detail || ""})
        if (toastModel.count > 4) toastModel.remove(0)
    }

    Repeater {
        model: toastModel

        delegate: Rectangle {
            required property string kind
            required property string title
            required property string detail
            required property int index

            width: root.width
            implicitHeight: lay.implicitHeight + 20
            radius: Theme.rLg
            color: Theme.bgElevated
            border.width: 1
            border.color: kind === "error" ? Theme.danger : (kind === "warn" ? Theme.warning : Theme.borderSubtle)

            Timer {
                interval: 4200
                running: true
                onTriggered: {
                    if (index >= 0 && index < toastModel.count) toastModel.remove(index)
                }
            }

            RowLayout {
                id: lay
                anchors.fill: parent
                anchors.margins: 10
                spacing: 10

                StudioIcon {
                    name: kind === "error" || kind === "warn" ? "alertTriangle" : (kind === "ok" ? "check" : "info")
                    size: 16
                    color: kind === "error" ? Theme.danger : (kind === "warn" ? Theme.warning : (kind === "ok" ? Theme.success : Theme.accent))
                }

                Column {
                    Layout.fillWidth: true
                    spacing: 2
                    Text {
                        text: title
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                        color: Theme.textPrimary
                        wrapMode: Text.Wrap
                        width: parent.width
                    }
                    Text {
                        visible: detail !== ""
                        text: detail
                        font.pixelSize: 12
                        color: Theme.textSecondary
                        wrapMode: Text.Wrap
                        width: parent.width
                    }
                }

                StudioButton {
                    compact: true
                    variant: "ghost"
                    iconName: "x"
                    onClicked: {
                        if (index >= 0 && index < toastModel.count) toastModel.remove(index)
                    }
                }
            }
        }
    }
}
