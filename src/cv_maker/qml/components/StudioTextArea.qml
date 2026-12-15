import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."

Column {
    id: root
    property string label: ""
    property string text: ""
    property string placeholder: ""
    property int minHeight: 72
    property int maxHeight: 240
    property bool autoGrow: true
    property bool aiEnabled: true
    property string aiContext: ""

    signal edited(string newText)

    function applyExternalEdit(newText) {
        ta.text = newText
        root.edited(newText)
    }

    spacing: 4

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
            fieldLabel: root.aiContext || root.label || root.placeholder || "Text"
            currentText: ta.text
            multiline: true
            onApplied: function(t) { root.applyExternalEdit(t) }
        }
    }

    Rectangle {
        width: parent.width
        height: root.autoGrow
            ? Math.max(root.minHeight, Math.min(root.maxHeight, ta.contentHeight + 18))
            : root.minHeight
        radius: Theme.rMd
        color: Theme.bgSurface
        border.width: ta.activeFocus ? 1.5 : 1
        border.color: ta.activeFocus ? Theme.accent : Theme.borderStrong

        Behavior on border.color { ColorAnimation { duration: Theme.fast } }
        Behavior on color { ColorAnimation { duration: Theme.fast } }

        ScrollView {
            anchors.fill: parent
            anchors.margins: 4
            clip: true

            TextArea {
                id: ta
                text: root.text
                placeholderText: root.placeholder
                placeholderTextColor: Theme.textMuted
                color: Theme.textPrimary
                font.pixelSize: 13
                wrapMode: TextEdit.Wrap
                background: Item {}
                onTextChanged: {
                    if (text !== root.text) {
                        root.edited(text)
                    }
                }
            }
        }
    }
}
