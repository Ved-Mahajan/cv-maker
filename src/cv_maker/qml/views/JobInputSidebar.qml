import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."
import "../components"

Rectangle {
    id: root
    color: Theme.bgSurface
    clip: true

    Behavior on color { ColorAnimation { duration: Theme.fast } }

    Rectangle {
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.right: parent.right
        width: 1
        color: Theme.borderSubtle
    }

    ScrollView {
        anchors.fill: parent
        anchors.margins: 14
        contentWidth: availableWidth
        clip: true

        ColumnLayout {
            width: parent.width
            spacing: 10

            RowLayout {
                Layout.fillWidth: true
                Text {
                    Layout.fillWidth: true
                    text: "Job Advert"
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                    color: Theme.textPrimary
                }
                Rectangle {
                    visible: backend.jobInput.liveness.status !== "unknown"
                    implicitHeight: 22
                    implicitWidth: liveLbl.implicitWidth + 14
                    radius: 11
                    color: {
                        var s = backend.jobInput.liveness.status
                        if (s === "active") return Theme.successBg
                        if (s === "closed") return Theme.dangerBg
                        return Theme.warningBg
                    }
                    Text {
                        id: liveLbl
                        anchors.centerIn: parent
                        text: backend.jobInput.liveness.status.toUpperCase()
                        font.pixelSize: 10
                        font.weight: Font.Bold
                        color: {
                            var s = backend.jobInput.liveness.status
                            if (s === "active") return Theme.success
                            if (s === "closed") return Theme.danger
                            return Theme.warning
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 6
                StudioTextField {
                    id: urlField
                    Layout.fillWidth: true
                    aiEnabled: false
                    text: backend.jobInput.url
                    placeholder: "https://… job posting URL"
                    onEdited: function(t) { backend.updateJobInput({url: t}) }
                }
                StudioButton {
                    text: urlField.text.trim().length > 8 ? "Fetch" : "Summarize"
                    compact: true
                    enabled: !backend.busy && (urlField.text.trim().length > 8 || backend.jobInput.advert.trim().length >= 60)
                    onClicked: backend.fetchJobUrl(urlField.text)
                }
            }

            // Fetched / Summarized Job Advert Card
            CollapsibleCard {
                id: summaryCard
                Layout.fillWidth: true
                visible: !!(backend.jobInput.summary && backend.jobInput.summary.hasSummary)
                title: (backend.jobInput.summary && backend.jobInput.summary.role)
                       ? backend.jobInput.summary.role
                       : "Fetched Job Summary"
                subtitle: {
                    var s = backend.jobInput.summary || {}
                    var parts = []
                    if (s.company) parts.push(s.company)
                    if (s.summarizing) parts.push("Refining with AI…")
                    else if (s.source === "ai") parts.push("AI Summary")
                    else parts.push("Quick Extract")
                    return parts.join(" · ")
                }
                expanded: true

                Flow {
                    Layout.fillWidth: true
                    width: parent.width
                    spacing: 6

                    Repeater {
                        model: {
                            var s = backend.jobInput.summary || {}
                            var pills = []
                            if (s.location) pills.push(s.location)
                            if (s.workMode) pills.push(s.workMode)
                            if (s.language) pills.push(s.language)
                            if (s.salaryHint) pills.push(s.salaryHint)
                            if (s.wordCount) pills.push(s.wordCount + " words")
                            return pills
                        }
                        delegate: Rectangle {
                            required property string modelData
                            implicitHeight: 22
                            implicitWidth: pillTxt.implicitWidth + 14
                            width: implicitWidth
                            height: implicitHeight
                            radius: 11
                            color: Theme.accentSoft
                            Text {
                                id: pillTxt
                                anchors.centerIn: parent
                                text: modelData
                                font.pixelSize: 11
                                font.weight: Font.Medium
                                color: Theme.accent
                            }
                        }
                    }
                }

                Text {
                    visible: !!(backend.jobInput.summary && backend.jobInput.summary.summary)
                    Layout.fillWidth: true
                    text: (backend.jobInput.summary && backend.jobInput.summary.summary) ? backend.jobInput.summary.summary : ""
                    font.pixelSize: 12
                    color: Theme.textPrimary
                    wrapMode: Text.Wrap
                }

                Text {
                    visible: !!(backend.jobInput.summary && backend.jobInput.summary.requirements && backend.jobInput.summary.requirements.length > 0)
                    text: "Key requirements"
                    font.pixelSize: 11
                    font.weight: Font.DemiBold
                    color: Theme.textSecondary
                }

                Repeater {
                    model: (backend.jobInput.summary && backend.jobInput.summary.requirements) ? backend.jobInput.summary.requirements.slice(0, 5) : []
                    delegate: Text {
                        required property string modelData
                        Layout.fillWidth: true
                        text: "• " + modelData
                        font.pixelSize: 11
                        color: Theme.textSecondary
                        wrapMode: Text.Wrap
                    }
                }

                Flow {
                    visible: !!(backend.jobInput.summary && backend.jobInput.summary.keywords && backend.jobInput.summary.keywords.length > 0)
                    Layout.fillWidth: true
                    width: parent.width
                    spacing: 5
                    Repeater {
                        model: (backend.jobInput.summary && backend.jobInput.summary.keywords) ? backend.jobInput.summary.keywords.slice(0, 10) : []
                        delegate: Rectangle {
                            required property string modelData
                            implicitHeight: 20
                            implicitWidth: kwTxt.implicitWidth + 12
                            width: implicitWidth
                            height: implicitHeight
                            radius: 10
                            color: Theme.bgTrack
                            Text {
                                id: kwTxt
                                anchors.centerIn: parent
                                text: modelData
                                font.pixelSize: 10
                                color: Theme.textSecondary
                            }
                        }
                    }
                }
            }

            CollapsibleCard {
                Layout.fillWidth: true
                title: "Raw job advert text"
                subtitle: backend.jobInput.advert ? (backend.jobInput.advert.length + " chars") : "Paste advert or URL"
                expanded: !(backend.jobInput.summary && backend.jobInput.summary.hasSummary)

                StudioTextArea {
                    Layout.fillWidth: true
                    aiEnabled: false
                    minHeight: 150
                    maxHeight: 260
                    autoGrow: false
                    text: backend.jobInput.advert
                    placeholder: "Paste the complete job advert (or URL) here…"
                    onEdited: function(t) { backend.updateJobInput({advert: t}) }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                SegmentedPill {
                    compact: true
                    items: [{id: "en", label: "English"}, {id: "de", label: "Deutsch"}]
                    currentId: backend.language
                    onSelected: function(id) { backend.setLanguage(id) }
                }
                SegmentedPill {
                    compact: true
                    items: [{id: "dach", label: "DACH"}, {id: "international", label: "US/UK"}]
                    currentId: backend.marketPreset
                    onSelected: function(id) { backend.setMarketPreset(id) }
                }
            }

            CollapsibleCard {
                Layout.fillWidth: true
                title: "Extra details & letter angles"
                expanded: false
                checkable: true
                checked: backend.jobInput.extraEnabled
                onToggled: function(c) { backend.updateJobInput({extraEnabled: c}) }

                StudioTextField {
                    Layout.fillWidth: true
                    label: "Salary expectation"
                    text: backend.jobInput.extraSalary
                    onEdited: function(t) { backend.updateJobInput({extraSalary: t}) }
                }
                StudioTextField {
                    Layout.fillWidth: true
                    label: "Earliest start / notice"
                    text: backend.jobInput.extraStart
                    onEdited: function(t) { backend.updateJobInput({extraStart: t}) }
                }
                StudioTextField {
                    Layout.fillWidth: true
                    label: "Why this company (angle)"
                    text: backend.jobInput.angleWhy
                    onEdited: function(t) { backend.updateJobInput({angleWhy: t}) }
                }
                StudioTextField {
                    Layout.fillWidth: true
                    label: "Note / referral"
                    text: backend.jobInput.extraNote
                    onEdited: function(t) { backend.updateJobInput({extraNote: t}) }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 6
                StudioButton {
                    Layout.fillWidth: true
                    variant: "secondary"
                    text: "Evaluate (A–H)"
                    iconName: "shield"
                    enabled: !backend.busy
                    onClicked: backend.evaluateJob()
                }
                StudioButton {
                    Layout.fillWidth: true
                    variant: "primary"
                    text: "Generate Kit"
                    iconName: "sparkles"
                    enabled: !backend.busy
                    onClicked: backend.generateFullKit()
                }
            }

            StudioButton {
                Layout.fillWidth: true
                visible: backend.busy
                variant: "danger"
                text: "Cancel"
                onClicked: backend.cancelTask()
            }

            ProgressBar {
                Layout.fillWidth: true
                visible: backend.busy
                indeterminate: true
            }

            Text {
                visible: backend.statusText !== ""
                Layout.fillWidth: true
                text: backend.statusText
                font.pixelSize: 12
                color: Theme.textSecondary
                wrapMode: Text.Wrap
            }

            Text {
                visible: backend.notesList.length > 0
                text: "Checks & changes"
                font.pixelSize: 13
                font.weight: Font.DemiBold
                color: Theme.textPrimary
            }

            Repeater {
                model: backend.notesList
                delegate: Rectangle {
                    required property var modelData
                    Layout.fillWidth: true
                    implicitHeight: noteLay.implicitHeight + 14
                    radius: Theme.rMd
                    color: Theme.bgApp
                    border.width: 1
                    border.color: Theme.borderSubtle

                    RowLayout {
                        id: noteLay
                        anchors.fill: parent
                        anchors.margins: 7
                        spacing: 7
                        StudioIcon {
                            name: modelData.kind === "warn" ? "alertTriangle" : (modelData.kind === "cut" ? "scissors" : (modelData.kind === "ok" ? "check" : "info"))
                            size: 13
                            color: modelData.kind === "warn" ? Theme.warning : (modelData.kind === "ok" ? Theme.success : Theme.accent)
                        }
                        Text {
                            Layout.fillWidth: true
                            text: modelData.text
                            font.pixelSize: 11
                            color: Theme.textPrimary
                            wrapMode: Text.Wrap
                        }
                    }
                }
            }
        }
    }
}
