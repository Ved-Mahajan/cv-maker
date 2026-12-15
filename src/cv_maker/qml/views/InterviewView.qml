import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."
import "../components"

RowLayout {
    id: root
    spacing: 0

    readonly property var iv: backend.interviewState
    property string selectedAppId: ""

    // Left: Provenance-Checked STAR+R Story Bank
    Rectangle {
        Layout.preferredWidth: 420
        Layout.fillHeight: true
        color: Theme.bgSurface
        Rectangle { anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.right: parent.right; width: 1; color: Theme.borderSubtle }

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 14
            spacing: 10

            Text {
                text: "STAR+R Story Bank (" + (root.iv.stories ? root.iv.stories.length : 0) + ")"
                font.pixelSize: 16
                font.weight: Font.DemiBold
                color: Theme.textPrimary
            }

            CollapsibleCard {
                Layout.fillWidth: true
                title: "Add New STAR+R Story"
                expanded: false
                StudioTextField { id: stTheme; Layout.fillWidth: true; label: "Theme"; placeholder: "Leadership / Scale / Reliability" }
                StudioTextField { id: stTitle; Layout.fillWidth: true; label: "Title"; placeholder: "Short memorable title" }
                StudioTextArea { id: stAct; Layout.fillWidth: true; label: "Action & Result"; minHeight: 60 }
                StudioTextField { id: stRefl; Layout.fillWidth: true; label: "Reflection (lesson learned)" }
                StudioButton {
                    compact: true; variant: "primary"; text: "Save Story"
                    onClicked: {
                        backend.addStory(stTheme.text, stTitle.text, "", "", stAct.text, "", stRefl.text)
                        stTitle.text = ""; stAct.text = ""; stRefl.text = ""
                    }
                }
            }

            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true

                ColumnLayout {
                    width: parent.width
                    spacing: 8

                    Repeater {
                        model: root.iv.stories || []
                        delegate: Rectangle {
                            required property var modelData
                            Layout.fillWidth: true
                            implicitHeight: stCol.implicitHeight + 18
                            radius: Theme.rMd
                            color: Theme.bgApp
                            border.width: 1
                            border.color: Theme.borderSubtle

                            ColumnLayout {
                                id: stCol
                                anchors.fill: parent
                                anchors.margins: 9
                                spacing: 4
                                RowLayout {
                                    Layout.fillWidth: true
                                    Text { Layout.fillWidth: true; text: modelData.title; font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.textPrimary }
                                    Rectangle {
                                        implicitHeight: 20; implicitWidth: provLbl.implicitWidth + 12; radius: 10
                                        color: modelData.provenance === "profile_verified" ? Theme.successBg : Theme.warningBg
                                        Text {
                                            id: provLbl; anchors.centerIn: parent
                                            text: modelData.provenance === "profile_verified" ? "Verified" : "Story-only"
                                            font.pixelSize: 10; font.weight: Font.Bold
                                            color: modelData.provenance === "profile_verified" ? Theme.success : Theme.warning
                                        }
                                    }
                                    StudioButton { compact: true; variant: "ghost"; iconName: "trash"; onClicked: backend.deleteStory(modelData.id) }
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: (modelData.action || "") + (modelData.result ? "\nResult: " + modelData.result : "") + (modelData.reflection ? "\nReflection: " + modelData.reflection : "")
                                    font.pixelSize: 12; color: Theme.textSecondary; wrapMode: Text.Wrap
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    // Right: Prep Brief & Mock Practice
    Rectangle {
        Layout.fillWidth: true
        Layout.fillHeight: true
        color: Theme.bgApp

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 16
            spacing: 12

            RowLayout {
                Layout.fillWidth: true
                Text { text: "Interview Prep & Mock Practice"; font.pixelSize: 16; font.weight: Font.DemiBold; color: Theme.textPrimary; Layout.fillWidth: true }
                ComboBox {
                    id: appPick
                    model: root.iv.applications || []
                    textRole: "label"
                    implicitWidth: 260
                    implicitHeight: 34
                    onActivated: root.selectedAppId = (root.iv.applications[currentIndex] || {}).id || ""
                }
                StudioButton {
                    compact: true; text: "Generate Prep"; iconName: "sparkles"
                    enabled: !backend.busy && ((root.iv.applications || []).length > 0)
                    onClicked: {
                        var aid = root.selectedAppId || ((root.iv.applications[0] || {}).id || "")
                        if (aid) backend.generatePrepForApp(aid)
                    }
                }
            }

            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true

                ColumnLayout {
                    width: parent.width
                    spacing: 10

                    Text {
                        visible: root.iv.practiceFeedback !== ""
                        Layout.fillWidth: true
                        text: "Feedback: " + root.iv.practiceFeedback
                        font.pixelSize: 12
                        color: Theme.accent
                        wrapMode: Text.Wrap
                    }

                    Repeater {
                        model: root.iv.practiceHistory || []
                        delegate: Rectangle {
                            required property var modelData
                            Layout.fillWidth: true
                            implicitHeight: msgTxt.implicitHeight + 16
                            radius: Theme.rMd
                            color: modelData.role === "interviewer" ? Theme.bgSurface : Theme.accentSoft
                            border.width: 1
                            border.color: Theme.borderSubtle
                            Text {
                                id: msgTxt
                                anchors.fill: parent; anchors.margins: 8
                                text: (modelData.role === "interviewer" ? "Interviewer: " : "You: ") + modelData.text
                                font.pixelSize: 12; color: Theme.textPrimary; wrapMode: Text.Wrap
                            }
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                StudioTextField { id: ansBox; Layout.fillWidth: true; placeholder: "Type your answer (or leave empty to start practice)…" }
                StudioButton {
                    variant: "primary"
                    text: "Send"
                    enabled: !backend.busy && ((root.iv.applications || []).length > 0)
                    onClicked: {
                        var aid = root.selectedAppId || ((root.iv.applications[0] || {}).id || "")
                        if (aid) { backend.practiceTurnForApp(aid, ansBox.text); ansBox.text = "" }
                    }
                }
            }
        }
    }
}
