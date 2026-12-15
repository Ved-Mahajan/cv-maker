import QtQuick
import QtQuick.Controls.Basic
import ".."

Column {
    id: root
    property string label: ""
    property string text: ""
    property string placeholder: ""
    property string flag: "" // "" | "uncertain" | "missing"
    property bool password: false
    property bool readOnly: false

    signal edited(string newText)

    spacing: 4

    Row {
        visible: root.label !== "" || root.flag !== ""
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
            anchors.fill: parent
            anchors.leftMargin: 10
            anchors.rightMargin: 10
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
                root.text = text
                root.edited(text)
            }
        }
    }
}
