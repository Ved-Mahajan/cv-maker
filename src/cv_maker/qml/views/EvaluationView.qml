import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."
import "../components"

ScrollView {
    id: root
    contentWidth: availableWidth
    clip: true

    readonly property var rep: backend.evaluationState

    ColumnLayout {
        width: parent.width - 24
        x: 12
        y: 12
        spacing: 14

        // Empty state
        Rectangle {
            visible: !root.rep.hasReport
            Layout.fillWidth: true
            implicitHeight: 220
            radius: Theme.rLg
            color: Theme.bgSurface
            border.width: 1
            border.color: Theme.borderSubtle

            Column {
                anchors.centerIn: parent
                spacing: 10
                width: Math.min(360, parent.width - 32)
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: "A–H Fit & Legitimacy Evaluation"
                    font.pixelSize: 16
                    font.weight: Font.DemiBold
                    color: Theme.textPrimary
                }
                Text {
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    text: "Paste a job advert or fetch a URL on the left, then click Evaluate (A–H) to get a 1–5 fit score, requirement match matrix, comp reliability, and ghost-job signals."
                    font.pixelSize: 13
                    color: Theme.textSecondary
                    wrapMode: Text.Wrap
                }
            }
        }

        // Report Header & Verdict Card
        Rectangle {
            visible: !!root.rep.hasReport
            Layout.fillWidth: true
            implicitHeight: headerCol.implicitHeight + 28
            radius: Theme.rLg
            color: Theme.bgSurface
            border.width: 1
            border.color: Theme.borderSubtle

            ColumnLayout {
                id: headerCol
                anchors.fill: parent
                anchors.margins: 14
                spacing: 10

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 14

                    ScoreRing {
                        score: root.rep.global_score || 0
                        size: 62
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 3
                        Text {
                            text: (root.rep.company || "Company") + " — " + (root.rep.role || "Role")
                            font.pixelSize: 16
                            font.weight: Font.DemiBold
                            color: Theme.textPrimary
                            wrapMode: Text.Wrap
                            Layout.fillWidth: true
                        }
                        Text {
                            text: (root.rep.archetype || "Role") + " · " + (root.rep.seniority || "") + " · " + (root.rep.remote || "")
                            font.pixelSize: 12
                            color: Theme.textSecondary
                        }
                    }

                    Rectangle {
                        implicitHeight: 28
                        implicitWidth: decLbl.implicitWidth + 20
                        radius: 14
                        color: root.rep.decision === "Apply" ? Theme.successBg : (root.rep.decision === "Skip" ? Theme.dangerBg : Theme.warningBg)
                        Text {
                            id: decLbl
                            anchors.centerIn: parent
                            text: root.rep.decision || ""
                            font.pixelSize: 12
                            font.weight: Font.Bold
                            color: root.rep.decision === "Apply" ? Theme.success : (root.rep.decision === "Skip" ? Theme.danger : Theme.warning)
                        }
                    }
                }

                Text {
                    Layout.fillWidth: true
                    text: root.rep.verdict_lead || ""
                    font.pixelSize: 13
                    font.weight: Font.Medium
                    color: Theme.textPrimary
                    wrapMode: Text.Wrap
                }

                // Geo-mismatch or sponsorship warning
                Rectangle {
                    visible: !!(root.rep.geo_mismatch_warning || root.rep.work_auth_status === "no_sponsorship")
                    Layout.fillWidth: true
                    implicitHeight: warnTxt.implicitHeight + 16
                    radius: Theme.rMd
                    color: Theme.dangerBg
                    border.width: 1
                    border.color: Theme.danger
                    Text {
                        id: warnTxt
                        anchors.fill: parent
                        anchors.margins: 8
                        text: (root.rep.geo_mismatch_warning ? "Geo-mismatch: " + root.rep.geo_mismatch_warning + "\n" : "")
                              + (root.rep.work_auth_status === "no_sponsorship" ? "No sponsorship: " + (root.rep.work_auth_quote || "Hard blocker") : "")
                        font.pixelSize: 12
                        color: Theme.danger
                        wrapMode: Text.Wrap
                    }
                }

                RowLayout {
                    spacing: 8
                    StudioButton {
                        compact: true
                        variant: "primary"
                        text: "Tailor CV & Letter"
                        iconName: "sparkles"
                        onClicked: backend.generateFullKit()
                    }
                    StudioButton {
                        compact: true
                        text: "Deep Company Brief"
                        onClicked: backend.runDeepBrief()
                    }
                }
            }
        }

        // Block B: Requirement Match Matrix
        CollapsibleCard {
            visible: !!(root.rep.hasReport && root.rep.requirements && root.rep.requirements.length > 0)
            Layout.fillWidth: true
            title: "Block B — Requirement Match Matrix"
            subtitle: (root.rep.requirements ? root.rep.requirements.length : 0) + " requirements (Pass-1 JD importance)"

            Repeater {
                model: root.rep.requirements || []
                delegate: Rectangle {
                    required property var modelData
                    Layout.fillWidth: true
                    implicitHeight: reqCol.implicitHeight + 16
                    radius: Theme.rMd
                    color: Theme.bgApp
                    border.width: 1
                    border.color: Theme.borderSubtle

                    ColumnLayout {
                        id: reqCol
                        anchors.fill: parent
                        anchors.margins: 8
                        spacing: 4

                        RowLayout {
                            Layout.fillWidth: true
                            Text {
                                Layout.fillWidth: true
                                text: modelData.requirement
                                font.pixelSize: 12
                                font.weight: Font.DemiBold
                                color: Theme.textPrimary
                                wrapMode: Text.Wrap
                            }
                            Text {
                                text: modelData.importance + " (" + modelData.evidence_tier + ")"
                                font.pixelSize: 11
                                color: Theme.textMuted
                            }
                            Rectangle {
                                implicitHeight: 20
                                implicitWidth: mLbl.implicitWidth + 12
                                radius: 10
                                color: modelData.match === "strong" ? Theme.successBg : (modelData.match === "missing" ? Theme.dangerBg : Theme.warningBg)
                                Text {
                                    id: mLbl
                                    anchors.centerIn: parent
                                    text: modelData.match.toUpperCase()
                                    font.pixelSize: 10
                                    font.weight: Font.Bold
                                    color: modelData.match === "strong" ? Theme.success : (modelData.match === "missing" ? Theme.danger : Theme.warning)
                                }
                            }
                        }
                        Text {
                            Layout.fillWidth: true
                            text: modelData.evidence_or_gap || ""
                            font.pixelSize: 12
                            color: Theme.textSecondary
                            wrapMode: Text.Wrap
                        }
                        Text {
                            visible: !!(modelData.mitigation && modelData.mitigation !== "")
                            Layout.fillWidth: true
                            text: "Mitigation: " + modelData.mitigation
                            font.pixelSize: 11
                            color: Theme.accent
                            wrapMode: Text.Wrap
                        }
                    }
                }
            }
        }

        // Block D & G: Comp & Posting Legitimacy
        CollapsibleCard {
            visible: !!root.rep.hasReport
            Layout.fillWidth: true
            title: "Blocks D & G — Comp Reliability & Legitimacy"
            subtitle: (root.rep.legitimacy_tier || "") + " · Comp reliability: " + (root.rep.comp ? root.rep.comp.reliability : "Unknown")

            Text {
                Layout.fillWidth: true
                text: "Company type: " + (root.rep.comp ? root.rep.comp.company_type : "Unknown")
                      + (root.rep.comp && root.rep.comp.advertised_range ? " · Advertised: " + root.rep.comp.advertised_range : "")
                font.pixelSize: 12
                color: Theme.textPrimary
                wrapMode: Text.Wrap
            }

            Repeater {
                model: root.rep.risk_summary || []
                delegate: RowLayout {
                    required property var modelData
                    Layout.fillWidth: true
                    spacing: 8
                    StudioIcon {
                        name: modelData.status === "warning" ? "alertTriangle" : "check"
                        size: 13
                        color: modelData.status === "warning" ? Theme.warning : Theme.success
                    }
                    Text {
                        text: modelData.signal + ":"
                        font.pixelSize: 12
                        font.weight: Font.DemiBold
                        color: Theme.textPrimary
                    }
                    Text {
                        Layout.fillWidth: true
                        text: modelData.detail
                        font.pixelSize: 12
                        color: Theme.textSecondary
                        wrapMode: Text.Wrap
                    }
                }
            }
        }

        // Deep Company Brief (if generated)
        CollapsibleCard {
            visible: !!(root.rep.deepBrief && root.rep.deepBrief.strategy_summary)
            Layout.fillWidth: true
            title: "Deep Company Research Brief"
            Text {
                Layout.fillWidth: true
                text: (root.rep.deepBrief ? root.rep.deepBrief.strategy_summary + "\n\nAngle: " + root.rep.deepBrief.recommended_angle : "")
                font.pixelSize: 12
                color: Theme.textPrimary
                wrapMode: Text.Wrap
            }
        }
    }
}
