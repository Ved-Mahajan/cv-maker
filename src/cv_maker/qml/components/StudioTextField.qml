import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."

Column {
    id: root
    property string label: ""
    property string text: ""
    property string placeholder: ""
    property string flag: "" // "" | "uncertain" | "missing"
    property bool password: false
    property bool readOnly: false
    property bool aiEnabled: !password && !readOnly
    property string aiContext: ""

    signal edited(string newText)

    function applyExternalEdit(newText) {
        tf.text = newText
        root.edited(newText)
    }

    spacing: 4

    RowLayout {
        visible: root.label !== "" || root.flag !== "" || root.aiEnabled
        width: parent.width
        spacing: 6
        Text {
            visible: root.label !== ""
            text: root.label
            font.pixelSize: 12
            font.weight: Font.Medium
            color: Theme.textSecondary
        }
        Text {
            visible: root.flag === "uncertain"
            text: "Verify"
            font.pixelSize: 11
            font.weight: Font.DemiBold
            color: Theme.warning
        }
        Text {
            visible: root.flag === "missing"
            text: "Required"
            font.pixelSize: 11
            font.weight: Font.DemiBold
            color: Theme.danger
        }
        Item { Layout.fillWidth: true }
        AiFieldButton {
            visible: root.aiEnabled && root.label !== ""
            fieldLabel: root.aiContext || root.label
            currentText: tf.text
            multiline: false
            onApplied: function(t) { root.applyExternalEdit(t) }
        }
    }

    Rectangle {
        width: parent.width
        height: 36
        radius: Theme.rMd
        color: {
            if (root.flag === "missing") return Theme.dangerBg
            if (root.flag === "uncertain") return Theme.warningBg
            return Theme.bgSurface
        }
        border.width: tf.activeFocus ? 1.5 : 1
        border.color: {
            if (root.flag === "missing") return Theme.danger
            if (root.flag === "uncertain") return Theme.warning
            return tf.activeFocus ? Theme.accent : Theme.borderStrong
        }

        Behavior on border.color { ColorAnimation { duration: Theme.fast } }
        Behavior on color { ColorAnimation { duration: Theme.fast } }

        TextField {
            id: tf
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.left: parent.left
            anchors.right: inlineAi.visible ? inlineAi.left : parent.right
            anchors.leftMargin: 10
            anchors.rightMargin: inlineAi.visible ? 4 : 10
            text: root.text
            placeholderText: root.placeholder
            placeholderTextColor: Theme.textMuted
            color: Theme.textPrimary
            font.pixelSize: 13
            echoMode: root.password ? TextInput.Password : TextInput.Normal
            readOnly: root.readOnly
            verticalAlignment: TextInput.AlignVCenter
            background: Item {}
            onTextEdited: {
                root.edited(text)
            }
        }

        AiFieldButton {
            id: inlineAi
            visible: root.aiEnabled && root.label === ""
            compactIconOnly: true
            anchors.right: parent.right
            anchors.rightMargin: 6
            anchors.verticalCenter: parent.verticalCenter
            fieldLabel: root.aiContext || root.placeholder || "Text field"
            currentText: tf.text
            multiline: false
            onApplied: function(t) { root.applyExternalEdit(t) }
        }
    }
}
