import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."
import "../components"

RowLayout {
    id: root
    spacing: 0

    readonly property var disc: backend.discoverState

    // Left: Company Portals & Discovery
    Rectangle {
        Layout.preferredWidth: 310
        Layout.fillHeight: true
        color: Theme.bgSurface

        Rectangle { anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.right: parent.right; width: 1; color: Theme.borderSubtle }

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 14
            spacing: 10

            RowLayout {
                Layout.fillWidth: true
                Text {
                    Layout.fillWidth: true
                    text: "Company Portals"
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                    color: Theme.textPrimary
                }
                StudioButton {
                    compact: true
                    variant: "primary"
                    text: "Scan All"
                    iconName: "refresh"
                    enabled: !backend.busy
                    onClicked: backend.scanAllPortals()
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 6
                StudioTextField {
                    id: discoverComp
                    Layout.fillWidth: true
                    aiEnabled: false
                    placeholder: "Company name to auto-discover…"
                }
                StudioButton {
                    compact: true
                    text: "Find"
                    enabled: !backend.busy && discoverComp.text.trim().length > 1
                    onClicked: {
                        backend.discoverBoard(discoverComp.text)
                        discoverComp.text = ""
                    }
                }
            }

            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true

                ColumnLayout {
                    width: parent.width
                    spacing: 6

                    Repeater {
                        model: root.disc.portals || []
                        delegate: Rectangle {
                            required property var modelData
                            Layout.fillWidth: true
                            height: 44
                            radius: Theme.rMd
                            color: Theme.bgApp
                            border.width: 1
                            border.color: Theme.borderSubtle

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 10
                                anchors.rightMargin: 8
                                Column {
                                    Layout.fillWidth: true
                                    Text { text: modelData.company; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.textPrimary }
                                    Text { text: modelData.ats + " · " + (modelData.board_token || modelData.url); font.pixelSize: 11; color: Theme.textMuted }
                                }
                                StudioButton {
                                    compact: true
                                    variant: "ghost"
                                    iconName: "trash"
                                    onClicked: backend.removePortal(modelData.id)
                                }
                            }
                        }
                    }
                }
            }

            CollapsibleCard {
                Layout.fillWidth: true
                title: "Import LinkedIn Alert Email"
                expanded: false
                StudioTextArea {
                    id: liAlertBox
                    Layout.fillWidth: true
                    aiEnabled: false
                    placeholder: "Paste LinkedIn job alert email text…"
                    minHeight: 70
                }
                StudioButton {
                    compact: true
                    text: "Extract Jobs to Inbox"
                    onClicked: {
                        backend.importLinkedinAlert(liAlertBox.text)
                        liAlertBox.text = ""
                    }
                }
            }
        }
    }

    // Right: Job Inbox Queue & Funded Startups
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
                Text {
                    Layout.fillWidth: true
                    text: "Job Inbox (" + (root.disc.inbox ? root.disc.inbox.length : 0) + ")"
                    font.pixelSize: 17
                    font.weight: Font.DemiBold
                    color: Theme.textPrimary
                }
                StudioButton {
                    compact: true
                    text: "Funded Startups RSS"
                    iconName: "sparkles"
                    enabled: !backend.busy
                    onClicked: backend.loadFundedStartups()
                }
            }

            Rectangle {
                visible: (root.disc.funded || []).length > 0
                Layout.fillWidth: true
                implicitHeight: Math.min(140, fundedCol.implicitHeight + 16)
                radius: Theme.rMd
                color: Theme.bgSurface
                border.width: 1
                border.color: Theme.borderSubtle
                clip: true

                ScrollView {
                    anchors.fill: parent
                    anchors.margins: 8
                    Column {
                        id: fundedCol
                        width: parent.width
                        spacing: 4
                        Repeater {
                            model: root.disc.funded || []
                            delegate: Text {
                                required property var modelData
                                text: "• " + modelData.title + " (" + modelData.published + ")"
                                font.pixelSize: 12
                                color: Theme.textSecondary
                                elide: Text.ElideRight
                                width: parent.width
                            }
                        }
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

                    Text {
                        visible: (root.disc.inbox || []).length === 0
                        text: "No roles in your Inbox yet. Click Scan All on the left or paste a LinkedIn Alert."
                        font.pixelSize: 13
                        color: Theme.textMuted
                    }

                    Repeater {
                        model: root.disc.inbox || []
                        delegate: Rectangle {
                            required property var modelData
                            Layout.fillWidth: true
                            implicitHeight: inRow.implicitHeight + 18
                            radius: Theme.rLg
                            color: Theme.bgSurface
                            border.width: 1
                            border.color: Theme.borderSubtle

                            RowLayout {
                                id: inRow
                                anchors.fill: parent
                                anchors.margins: 9
                                spacing: 10

                                Column {
                                    Layout.fillWidth: true
                                    spacing: 2
                                    Text {
                                        text: modelData.role + " — " + modelData.company
                                        font.pixelSize: 13
                                        font.weight: Font.DemiBold
                                        color: Theme.textPrimary
                                    }
                                    Text {
                                        text: (modelData.location || "Location unstated") + " · " + modelData.source
                                              + (modelData.triage_score ? " · Triage: " + modelData.triage_score.toFixed(1) + "/5 — " + modelData.triage_reason : "")
                                        font.pixelSize: 12
                                        color: Theme.textSecondary
                                        wrapMode: Text.Wrap
                                        width: parent.width
                                    }
                                }

                                StudioButton {
                                    compact: true
                                    text: "Triage"
                                    enabled: !backend.busy
                                    onClicked: backend.triageInboxItem(modelData.id)
                                }
                                StudioButton {
                                    compact: true
                                    variant: "primary"
                                    text: "Open in Studio"
                                    onClicked: backend.openInboxInStudio(modelData.id)
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
