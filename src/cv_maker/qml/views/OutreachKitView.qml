import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."
import "../components"

ScrollView {
    id: root
    contentWidth: availableWidth
    clip: true

    readonly property var out: backend.outreachState

    ColumnLayout {
        width: parent.width - 24
        x: 12
        y: 12
        spacing: 12

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: topRow.implicitHeight + 20
            radius: Theme.rLg
            color: Theme.bgSurface
            border.width: 1
            border.color: Theme.borderSubtle

            RowLayout {
                id: topRow
                anchors.fill: parent
                anchors.margins: 10
                spacing: 8
                Column {
                    Layout.fillWidth: true
                    spacing: 2
                    Text {
                        text: "Outreach & Human-in-the-Loop Apply Kit"
                        font.pixelSize: 14
                        font.weight: Font.DemiBold
                        color: Theme.textPrimary
                    }
                    Text {
                        text: "Draft-only — CV Maker never auto-submits forms or sends emails."
                        font.pixelSize: 12
                        color: Theme.textSecondary
                    }
                }
                StudioButton {
                    compact: true
                    variant: "primary"
                    text: "Generate Outreach"
                    iconName: "sparkles"
                    enabled: !backend.busy
                    onClicked: backend.generateOutreachKit()
                }
                StudioButton {
                    compact: true
                    visible: backend.jobInput.url !== ""
                    text: "Open Job"
                    iconName: "externalLink"
                    onClicked: backend.openExternalUrl(backend.jobInput.url)
                }
            }
        }

        // Application Form Questions (Copy-by-Field)
        CollapsibleCard {
            Layout.fillWidth: true
            title: "Application Form Answers (Copy-by-Field)"

            StudioTextArea {
                id: qInput
                Layout.fillWidth: true
                label: "Paste ATS application questions (one per line)"
                placeholder: "Why do you want to work here?\nDescribe a production ML system you scaled."
                minHeight: 72
            }

            StudioButton {
                compact: true
                text: "Draft Factual Answers"
                iconName: "sparkles"
                enabled: !backend.busy && qInput.text.trim().length > 0
                onClicked: backend.generateFormAnswers(qInput.text)
            }

            Repeater {
                model: root.out.formAnswers || []
                delegate: Rectangle {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    implicitHeight: ansCol.implicitHeight + 16
                    radius: Theme.rMd
                    color: Theme.bgApp
                    border.width: 1
                    border.color: Theme.borderSubtle

                    ColumnLayout {
                        id: ansCol
                        anchors.fill: parent
                        anchors.margins: 8
                        spacing: 4
                        RowLayout {
                            Layout.fillWidth: true
                            Text {
                                Layout.fillWidth: true
                                text: modelData.question
                                font.pixelSize: 12
                                font.weight: Font.DemiBold
                                color: Theme.textPrimary
                                wrapMode: Text.Wrap
                            }
                            StudioButton {
                                compact: true
                                text: "Copy"
                                iconName: "copy"
                                onClicked: backend.copyToClipboard(modelData.answer)
                            }
                        }
                        StudioTextArea {
                            Layout.fillWidth: true
                            label: "Answer"
                            aiContext: modelData.question
                            text: modelData.answer || ""
                            minHeight: 56
                            onEdited: function(t) {
                                var arr = (root.out.formAnswers || []).slice()
                                arr[index] = Object.assign({}, arr[index], {answer: t})
                                backend.updateOutreachFromQml({formAnswers: arr})
                            }
                        }
                    }
                }
            }
        }

        // Formal Application Email
        CollapsibleCard {
            Layout.fillWidth: true
            title: "Formal Application Email Draft"
            visible: !!(root.out.drafts && root.out.drafts.email_body)

            RowLayout {
                Layout.fillWidth: true
                StudioTextField {
                    Layout.fillWidth: true
                    label: "Subject"
                    text: root.out.drafts ? (root.out.drafts.email_subject || "") : ""
                    onEdited: function(t) { backend.updateOutreachFromQml({drafts: {email_subject: t}}) }
                }
                StudioButton {
                    compact: true
                    text: "Copy Email"
                    iconName: "copy"
                    onClicked: backend.copyToClipboard((root.out.drafts.email_subject || "") + "\n\n" + (root.out.drafts.email_body || ""))
                }
            }

            StudioTextArea {
                Layout.fillWidth: true
                label: "Email Body"
                text: root.out.drafts ? (root.out.drafts.email_body || "") : ""
                minHeight: 110
                onEdited: function(t) { backend.updateOutreachFromQml({drafts: {email_body: t}}) }
            }
        }

        // LinkedIn Notes & Connections.csv matcher
        CollapsibleCard {
            Layout.fillWidth: true
            title: "Contact Personas & LinkedIn Notes (<= 300 chars)"

            StudioButton {
                compact: true
                text: "Match LinkedIn Connections.csv"
                iconName: "upload"
                onClicked: backend.matchLinkedinCsv()
            }

            Repeater {
                model: root.out.linkedinMatches || []
                delegate: Text {
                    required property var modelData
                    Layout.fillWidth: true
                    text: "• " + modelData.name + " — " + modelData.position + " (" + modelData.company + ")"
                    font.pixelSize: 12
                    color: Theme.accent
                }
            }

            Repeater {
                model: (root.out.drafts && root.out.drafts.linkedin_notes) ? root.out.drafts.linkedin_notes : []
                delegate: Rectangle {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    implicitHeight: lnCol.implicitHeight + 14
                    radius: Theme.rMd
                    color: Theme.bgApp
                    border.width: 1
                    border.color: Theme.borderSubtle
                    ColumnLayout {
                        id: lnCol
                        anchors.fill: parent
                        anchors.margins: 7
                        spacing: 3
                        RowLayout {
                            Layout.fillWidth: true
                            Text {
                                Layout.fillWidth: true
                                text: modelData.persona + " (" + (modelData.note || "").length + "/300)"
                                font.pixelSize: 12
                                font.weight: Font.DemiBold
                                color: Theme.textPrimary
                            }
                            StudioButton {
                                compact: true
                                text: "Copy"
                                iconName: "copy"
                                onClicked: backend.copyToClipboard(modelData.note)
                            }
                        }
                        StudioTextArea {
                            Layout.fillWidth: true
                            label: "Note"
                            aiContext: "LinkedIn note for " + modelData.persona
                            text: modelData.note || ""
                            minHeight: 54
                            onEdited: function(t) {
                                var arr = (root.out.drafts.linkedin_notes || []).slice()
                                arr[index] = Object.assign({}, arr[index], {note: t, chars: String(t.length)})
                                backend.updateOutreachFromQml({drafts: {linkedin_notes: arr}})
                            }
                        }
                    }
                }
            }
        }

        // Speculative Gambit Pitch & Freelance Proposal
        CollapsibleCard {
            Layout.fillWidth: true
            title: "Speculative Pitch (Gambit) & Proposal"
            expanded: false
            visible: !!(root.out.drafts && (root.out.drafts.gambit_pitch || root.out.drafts.proposal_markdown))

            StudioTextArea {
                Layout.fillWidth: true
                label: "Pitch / Proposal"
                text: root.out.drafts ? (root.out.drafts.gambit_pitch || root.out.drafts.proposal_markdown || "") : ""
                minHeight: 90
                onEdited: function(t) { backend.updateOutreachFromQml({drafts: {gambit_pitch: t}}) }
            }
            StudioButton {
                compact: true
                text: "Copy Pitch"
                iconName: "copy"
                onClicked: backend.copyToClipboard(root.out.drafts.gambit_pitch || root.out.drafts.proposal_markdown || "")
            }
        }
    }
}
