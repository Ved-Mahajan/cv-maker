import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."

Row {
    id: root
    property string fieldLabel: ""
    property string currentText: ""
    property bool multiline: true
    property bool compactIconOnly: false

    signal applied(string newText)

    readonly property string reqId: "ai_" + Math.floor(Math.random() * 1000000000)
    property bool loading: false
    property string errorMsg: ""
    property string undoText: ""
    property bool hasUndo: false

    spacing: 4

    function submitPrompt(overrideInstr) {
        var instr = (overrideInstr !== undefined ? overrideInstr : promptInput.text).trim()
        if (!instr) instr = "Improve clarity, impact, and relevance."
        root.errorMsg = ""
        root.loading = true
        backend.rewriteField(root.reqId, root.fieldLabel || "Field", root.currentText || "", instr, root.multiline)
    }

    Connections {
        target: backend
        function onFieldRewriteFinished(rid, newText, errMsg) {
            if (rid !== root.reqId) return
            root.loading = false
            if (errMsg && errMsg.length > 0) {
                root.errorMsg = errMsg
                return
            }
            root.undoText = root.currentText
            root.hasUndo = true
            root.applied(newText)
            promptPopup.close()
        }
    }

    Rectangle {
        id: undoPill
        visible: root.hasUndo && !root.loading
        height: 22
        width: undoTxt.implicitWidth + 12
        radius: 11
        color: undoMa.containsMouse ? Theme.bgHover : Theme.bgTrack
        border.width: 1
        border.color: Theme.borderSubtle

        Text {
            id: undoTxt
            anchors.centerIn: parent
            text: "Undo"
            font.pixelSize: 10
            font.weight: Font.Medium
            color: Theme.textSecondary
        }

        MouseArea {
            id: undoMa
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: {
                var prev = root.undoText
                root.hasUndo = false
                root.applied(prev)
            }
        }
    }

    Rectangle {
        id: aiPill
        height: 22
        width: root.compactIconOnly ? 24 : (aiRow.implicitWidth + 12)
        radius: 11
        color: (promptPopup.opened || root.loading || aiMa.containsMouse) ? Theme.accentSoft : Theme.bgTrack
        border.width: 1
        border.color: (promptPopup.opened || root.loading) ? Theme.accent : Theme.borderSubtle
        Behavior on color { ColorAnimation { duration: Theme.fast } }
        Behavior on border.color { ColorAnimation { duration: Theme.fast } }

        Row {
            id: aiRow
            anchors.centerIn: parent
            spacing: 4
            StudioIcon {
                anchors.verticalCenter: parent.verticalCenter
                name: "sparkles"
                size: 11
                color: (promptPopup.opened || root.loading || aiMa.containsMouse) ? Theme.accent : Theme.textSecondary
            }
            Text {
                visible: !root.compactIconOnly
                anchors.verticalCenter: parent.verticalCenter
                text: root.loading ? "…" : "AI"
                font.pixelSize: 10
                font.weight: Font.DemiBold
                color: (promptPopup.opened || root.loading || aiMa.containsMouse) ? Theme.accent : Theme.textSecondary
            }
        }

        MouseArea {
            id: aiMa
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: {
                root.errorMsg = ""
                if (promptPopup.opened) {
                    promptPopup.close()
                } else {
                    promptPopup.open()
                    promptInput.forceActiveFocus()
                }
            }
        }
    }

    Popup {
        id: promptPopup
        parent: aiPill
        x: Math.max(-300, -320 + aiPill.width)
        y: aiPill.height + 6
        width: 330
        padding: 12
        modal: false
        focus: true
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside

        background: Rectangle {
            radius: Theme.rLg
            color: Theme.bgElevated
            border.width: 1
            border.color: Theme.borderStrong
        }

        contentItem: ColumnLayout {
            spacing: 8

            RowLayout {
                Layout.fillWidth: true
                spacing: 6
                StudioIcon { name: "sparkles"; size: 13; color: Theme.accent }
                Text {
                    Layout.fillWidth: true
                    text: "AI Edit" + (root.fieldLabel ? " · " + root.fieldLabel : "")
                    font.pixelSize: 12
                    font.weight: Font.DemiBold
                    color: Theme.textPrimary
                    elide: Text.ElideRight
                }
                StudioButton {
                    compact: true
                    variant: "ghost"
                    iconName: "x"
                    onClicked: promptPopup.close()
                }
            }

            Rectangle {
                Layout.fillWidth: true
                height: 34
                radius: Theme.rMd
                color: Theme.bgSurface
                border.width: promptInput.activeFocus ? 1.5 : 1
                border.color: promptInput.activeFocus ? Theme.accent : Theme.borderStrong

                TextField {
                    id: promptInput
                    anchors.fill: parent
                    anchors.leftMargin: 8
                    anchors.rightMargin: 8
                    placeholderText: "What should AI change in this field?"
                    placeholderTextColor: Theme.textMuted
                    color: Theme.textPrimary
                    font.pixelSize: 12
                    verticalAlignment: TextInput.AlignVCenter
                    background: Item {}
                    enabled: !root.loading
                    onAccepted: root.submitPrompt()
                }
            }

            Flow {
                Layout.fillWidth: true
                width: parent.width
                spacing: 5
                Repeater {
                    model: ["Shorter", "More impactful", "Tailor to JD", "Fix grammar"]
                    delegate: Rectangle {
                        required property string modelData
                        implicitHeight: 22
                        implicitWidth: chipLbl.implicitWidth + 12
                        width: implicitWidth
                        height: implicitHeight
                        radius: 11
                        color: chipMa.containsMouse ? Theme.accentSoft : Theme.bgTrack
                        border.width: 1
                        border.color: Theme.borderSubtle
                        Text {
                            id: chipLbl
                            anchors.centerIn: parent
                            text: modelData
                            font.pixelSize: 10
                            color: chipMa.containsMouse ? Theme.accent : Theme.textSecondary
                        }
                        MouseArea {
                            id: chipMa
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            enabled: !root.loading
                            onClicked: {
                                promptInput.text = modelData
                                root.submitPrompt(modelData)
                            }
                        }
                    }
                }
            }

            RowLayout {
                visible: root.errorMsg !== ""
                Layout.fillWidth: true
                spacing: 6
                Text {
                    Layout.fillWidth: true
                    text: root.errorMsg
                    font.pixelSize: 11
                    color: Theme.danger
                    wrapMode: Text.Wrap
                }
                StudioButton {
                    visible: root.errorMsg.indexOf("Settings") >= 0
                    compact: true
                    text: "Configure AI"
                    onClicked: {
                        promptPopup.close()
                        backend.openSheet("ai_settings")
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 6
                Text {
                    Layout.fillWidth: true
                    text: root.loading ? "Updating this field…" : "Updates only this field."
                    font.pixelSize: 11
                    color: root.loading ? Theme.accent : Theme.textMuted
                }
                StudioButton {
                    visible: root.loading
                    compact: true
                    text: "Cancel"
                    onClicked: {
                        backend.cancelFieldRewrite()
                        root.loading = false
                    }
                }
                StudioButton {
                    visible: !root.loading
                    compact: true
                    variant: "primary"
                    text: "Apply"
                    iconName: "sparkles"
                    onClicked: root.submitPrompt()
                }
            }
        }
    }
}
