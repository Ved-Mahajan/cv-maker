import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."

ColumnLayout {
    id: root
    property var bullets: [] // [{text: "...", priority: 2}]
    property bool showPriority: true
    property bool aiEnabled: true
    property string sectionContext: "Bullet"

    signal changed(var newBullets)

    spacing: 6

    function updateAt(idx, patch) {
        var copy = []
        for (var i = 0; i < bullets.length; ++i) {
            copy.push({text: bullets[i].text, priority: bullets[i].priority || 2})
        }
        if (patch.text !== undefined) copy[idx].text = patch.text
        if (patch.priority !== undefined) copy[idx].priority = patch.priority
        bullets = copy
        changed(copy)
    }

    function moveItem(idx, delta) {
        var target = idx + delta
        if (target < 0 || target >= bullets.length) return
        var copy = bullets.slice()
        var tmp = copy[idx]
        copy[idx] = copy[target]
        copy[target] = tmp
        bullets = copy
        changed(copy)
    }

    function removeAt(idx) {
        var copy = bullets.slice()
        copy.splice(idx, 1)
        bullets = copy
        changed(copy)
    }

    function addEmpty() {
        var copy = bullets.slice()
        copy.push({text: "", priority: 2})
        bullets = copy
        changed(copy)
    }

    Repeater {
        model: root.bullets

        delegate: Rectangle {
            required property var modelData
            required property int index
            Layout.fillWidth: true
            implicitHeight: Math.max(40, rowLay.implicitHeight + 12)
            radius: Theme.rMd
            color: Theme.bgApp
            border.width: 1
            border.color: Theme.borderSubtle

            RowLayout {
                id: rowLay
                anchors.fill: parent
                anchors.margins: 6
                spacing: 6

                TextArea {
                    Layout.fillWidth: true
                    text: modelData.text || ""
                    placeholderText: "Achievement or responsibility…"
                    placeholderTextColor: Theme.textMuted
                    color: Theme.textPrimary
                    font.pixelSize: 12
                    wrapMode: TextEdit.Wrap
                    background: Item {}
                    onTextChanged: {
                        if (text !== (modelData.text || "")) {
                            root.updateAt(index, {text: text})
                        }
                    }
                }

                Rectangle {
                    visible: root.showPriority
                    implicitWidth: 48
                    implicitHeight: 24
                    radius: 12
                    color: {
                        var p = modelData.priority || 2
                        if (p === 1) return Theme.accentSoft
                        if (p === 3) return Theme.bgTrack
                        return Theme.bgSurface
                    }
                    border.width: 1
                    border.color: Theme.borderSubtle
                    Text {
                        anchors.centerIn: parent
                        text: "P" + (modelData.priority || 2)
                        font.pixelSize: 11
                        font.weight: Font.DemiBold
                        color: (modelData.priority || 2) === 1 ? Theme.accent : Theme.textSecondary
                    }
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            var next = ((modelData.priority || 2) % 3) + 1
                            root.updateAt(index, {priority: next})
                        }
                    }
                }

                AiFieldButton {
                    visible: root.aiEnabled
                    compactIconOnly: true
                    fieldLabel: root.sectionContext + " #" + (index + 1)
                    currentText: modelData.text || ""
                    multiline: true
                    onApplied: function(t) { root.updateAt(index, {text: t}) }
                }
                StudioButton { compact: true; iconName: "arrowUp"; enabled: index > 0; onClicked: root.moveItem(index, -1) }
                StudioButton { compact: true; iconName: "arrowDown"; enabled: index < root.bullets.length - 1; onClicked: root.moveItem(index, 1) }
                StudioButton { compact: true; variant: "ghost"; iconName: "trash"; onClicked: root.removeAt(index) }
            }
        }
    }

    StudioButton {
        compact: true
        text: "Add bullet"
        iconName: "plus"
        onClicked: root.addEmpty()
    }
}
