import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."
import "../components"

ColumnLayout {
    id: root
    spacing: 0

    property string subTab: "profile" // "profile" | "insights"
    readonly property var ins: backend.insightsState

    Rectangle {
        Layout.fillWidth: true
        height: 48
        color: Theme.bgSurface
        Rectangle { anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right; height: 1; color: Theme.borderSubtle }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 16
            anchors.rightMargin: 16
            SegmentedPill {
                compact: true
                items: [{id: "profile", label: "Master Profile (18 Sections)"}, {id: "insights", label: "Funnel & Skill-Gap Insights"}]
                currentId: root.subTab
                onSelected: function(id) { root.subTab = id }
            }
            Item { Layout.fillWidth: true }
            Text {
                visible: root.subTab === "insights"
                text: root.ins.digest || ""
                font.pixelSize: 12
                color: Theme.textSecondary
            }
        }
    }

    StackLayout {
        Layout.fillWidth: true
        Layout.fillHeight: true
        currentIndex: root.subTab === "profile" ? 0 : 1

        ProfileWorkspace {}

        ScrollView {
            contentWidth: availableWidth
            clip: true

            ColumnLayout {
                width: Math.min(920, parent.width - 32)
                x: 16; y: 16; spacing: 14

                // Funnel KPIs
                RowLayout {
                    Layout.fillWidth: true; spacing: 10
                    Repeater {
                        model: root.ins.funnel ? root.ins.funnel.stages : []
                        delegate: Rectangle {
                            required property var modelData
                            Layout.fillWidth: true; height: 76; radius: Theme.rLg; color: Theme.bgSurface; border.width: 1; border.color: Theme.borderSubtle
                            Column {
                                anchors.centerIn: parent; spacing: 2
                                Text { anchors.horizontalCenter: parent.horizontalCenter; text: "" + modelData.count; font.pixelSize: 22; font.weight: Font.Bold; color: Theme.accent }
                                Text { anchors.horizontalCenter: parent.horizontalCenter; text: modelData.label; font.pixelSize: 12; color: Theme.textSecondary }
                            }
                        }
                    }
                }

                // Score Calibration
                CollapsibleCard {
                    Layout.fillWidth: true
                    title: "Score Calibration (1–5 Fit Score vs. Callbacks)"
                    Repeater {
                        model: root.ins.calibration || []
                        delegate: RowLayout {
                            required property var modelData
                            Layout.fillWidth: true
                            Text { text: modelData.band; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.textPrimary; Layout.preferredWidth: 80 }
                            Rectangle {
                                Layout.fillWidth: true; height: 10; radius: 5; color: Theme.bgTrack
                                Rectangle {
                                    width: parent.width * Math.min(1, (modelData.advanceRate || 0) / 100.0)
                                    height: parent.height; radius: 5; color: Theme.accent
                                    Behavior on width { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
                                }
                            }
                            Text { text: modelData.advanceRate + "% (" + modelData.advanced + "/" + modelData.count + ")"; font.pixelSize: 12; color: Theme.textSecondary }
                        }
                    }
                }

                // Skill-Gap Aggregator & Upskill Advisor
                CollapsibleCard {
                    Layout.fillWidth: true
                    title: "Cross-JD Skill Gaps & Upskill Ideas"
                    StudioButton {
                        compact: true; variant: "primary"; text: "Suggest Projects & Certs"; iconName: "sparkles"
                        enabled: !backend.busy
                        onClicked: backend.generateUpskillIdeas()
                    }
                    Repeater {
                        model: root.ins.skillGaps || []
                        delegate: Text {
                            required property var modelData
                            Layout.fillWidth: true
                            text: "• " + modelData.skill + " (" + modelData.count + "x) — " + (modelData.mitigation || "")
                            font.pixelSize: 12; color: Theme.textPrimary; wrapMode: Text.Wrap
                        }
                    }
                }
            }
        }
    }
}
