import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."

Column {
    id: root
    property string label: ""
    property var tags: [] // array of strings
    property string placeholder: "Type & press Enter…"
    property bool aiEnabled: true

    signal tagsEdited(var newTags)

    function applyAiTags(raw) {
        var parts = String(raw || "").split(/[,;\n]+/)
        var cleanList = []
        var seen = {}
        for (var i = 0; i < parts.length; ++i) {
            var item = parts[i].trim()
            if (!item) continue
            var low = item.toLowerCase()
            if (!seen[low]) {
                seen[low] = true
                cleanList.push(item)
            }
        }
        root.tags = cleanList
        root.tagsEdited(cleanList)
    }

    spacing: 4

    function addTag(raw) {
        var clean = raw.replace(/,$/, "").trim()
        if (!clean) return
        var copy = root.tags.slice()
        for (var i = 0; i < copy.length; ++i) {
            if (copy[i].toLowerCase() === clean.toLowerCase()) return
        }
        copy.push(clean)
        root.tags = copy
        root.tagsEdited(copy)
    }

    function removeAt(idx) {
        var copy = root.tags.slice()
        copy.splice(idx, 1)
        root.tags = copy
        root.tagsEdited(copy)
    }

    RowLayout {
        visible: root.label !== "" || root.aiEnabled
        width: parent.width
        spacing: 6
        Text {
            visible: root.label !== ""
            text: root.label
            font.pixelSize: 12
            font.weight: Font.Medium
            color: Theme.textSecondary
        }
        Item { Layout.fillWidth: true }
        AiFieldButton {
            visible: root.aiEnabled
            fieldLabel: root.label || "Tags"
            currentText: (root.tags || []).join(", ")
            multiline: false
            onApplied: function(t) { root.applyAiTags(t) }
        }
    }

    Rectangle {
        width: parent.width
        implicitHeight: flow.implicitHeight + 12
        radius: Theme.rMd
        color: Theme.bgSurface
        border.width: input.activeFocus ? 1.5 : 1
        border.color: input.activeFocus ? Theme.accent : Theme.borderStrong
        Behavior on border.color { ColorAnimation { duration: Theme.fast } }

        Flow {
            id: flow
            anchors.fill: parent
            anchors.margins: 6
            spacing: 6

            Repeater {
                model: root.tags
                delegate: Rectangle {
                    required property string modelData
                    required property int index
                    height: 24
                    width: chipRow.implicitWidth + 14
                    radius: 12
                    color: Theme.accentSoft
                    border.width: 1
                    border.color: Theme.borderSubtle

                    Row {
                        id: chipRow
                        anchors.centerIn: parent
                        spacing: 5
                        Text {
                            text: modelData
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            color: Theme.accent
                        }
                        StudioIcon {
                            name: "x"
                            size: 11
                            color: Theme.accent
                            anchors.verticalCenter: parent.verticalCenter
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: root.removeAt(index)
                            }
                        }
                    }
                }
            }

            TextField {
                id: input
                width: Math.max(120, Math.min(200, implicitWidth + 16))
                height: 24
                placeholderText: root.placeholder
                placeholderTextColor: Theme.textMuted
                color: Theme.textPrimary
                font.pixelSize: 12
                verticalAlignment: TextInput.AlignVCenter
                background: Item {}
                onAccepted: {
                    root.addTag(text)
                    text = ""
                }
                onTextChanged: {
                    if (text.endsWith(",")) {
                        root.addTag(text)
                        text = ""
                    }
                }
            }
        }
    }
}
