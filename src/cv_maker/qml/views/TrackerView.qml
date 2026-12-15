import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."
import "../components"

ColumnLayout {
    id: root
    spacing: 0

    property string viewMode: "table" // "table" | "kanban"
    property string selectedAppId: ""
    readonly property var trk: backend.trackerState
    readonly property var states: ["evaluated", "speculative", "applied", "responded", "assessment", "interview", "offer", "rejected", "discarded", "skip", "hired"]

    function selectedApp() {
        var apps = root.trk.applications || []
        for (var i = 0; i < apps.length; ++i) {
            if (apps[i].id === root.selectedAppId) return apps[i]
        }
        return null
    }

    // Header bar
    Rectangle {
        Layout.fillWidth: true
        height: 52
        color: Theme.bgSurface
        Rectangle { anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right; height: 1; color: Theme.borderSubtle }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 16
            anchors.rightMargin: 16
            spacing: 10

            Text {
                text: "Application Tracker (" + (root.trk.applications ? root.trk.applications.length : 0) + ")"
                font.pixelSize: 16
                font.weight: Font.DemiBold
                color: Theme.textPrimary
            }

            SegmentedPill {
                compact: true
                items: [{id: "table", label: "Table"}, {id: "kanban", label: "Kanban"}]
                currentId: root.viewMode
                onSelected: function(id) { root.viewMode = id }
            }

            Rectangle {
                visible: (root.trk.dueFollowups || []).length > 0
                implicitHeight: 26
                implicitWidth: fuLbl.implicitWidth + 16
                radius: 13
                color: Theme.warningBg
                Text {
                    id: fuLbl
                    anchors.centerIn: parent
                    text: (root.trk.dueFollowups ? root.trk.dueFollowups.length : 0) + " follow-up(s) due"
                    font.pixelSize: 11
                    font.weight: Font.DemiBold
                    color: Theme.warning
                }
            }

            Item { Layout.fillWidth: true }

            StudioButton {
                compact: true
                text: "Export CSV"
                iconName: "download"
                onClicked: backend.exportTrackerCsv()
            }
        }
    }

    RowLayout {
        Layout.fillWidth: true
        Layout.fillHeight: true
        spacing: 0

        // Table / Kanban area
        ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true

            ColumnLayout {
                width: parent.width - 24
                x: 12
                y: 12
                spacing: 8

                Text {
                    visible: (root.trk.applications || []).length === 0
                    text: "No tracked applications yet. Evaluate or generate a CV in Studio to record your first role."
                    font.pixelSize: 13
                    color: Theme.textMuted
                }

                // TABLE VIEW
                Repeater {
                    model: root.viewMode === "table" ? (root.trk.applications || []) : []
                    delegate: Rectangle {
                        required property var modelData
                        Layout.fillWidth: true
                        height: 54
                        radius: Theme.rMd
                        color: root.selectedAppId === modelData.id ? Theme.accentSoft : Theme.bgSurface
                        border.width: 1
                        border.color: root.selectedAppId === modelData.id ? Theme.accent : Theme.borderSubtle

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 12
                            anchors.rightMargin: 12
                            spacing: 10

                            Text { text: "#" + modelData.number; font.pixelSize: 12; color: Theme.textMuted; Layout.preferredWidth: 32 }
                            Column {
                                Layout.fillWidth: true
                                Text { text: modelData.company + " — " + modelData.role; font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.textPrimary; elide: Text.ElideRight; width: parent.width }
                                Text { text: modelData.date + (modelData.via_agency ? " · via " + modelData.via_agency : ""); font.pixelSize: 11; color: Theme.textMuted }
                            }
                            Text { text: modelData.score.toFixed(1) + "/5"; font.pixelSize: 12; font.weight: Font.Bold; color: modelData.score >= 4 ? Theme.success : Theme.textPrimary }
                            ComboBox {
                                model: root.states
                                currentIndex: Math.max(0, root.states.indexOf(modelData.status))
                                implicitWidth: 124
                                implicitHeight: 30
                                onActivated: backend.updateAppStatus(modelData.id, root.states[currentIndex], "")
                            }
                            StudioButton { compact: true; text: "Inspect"; onClicked: root.selectedAppId = modelData.id }
                        }
                    }
                }

                // KANBAN VIEW
                ScrollView {
                    visible: root.viewMode === "kanban"
                    Layout.fillWidth: true
                    implicitHeight: 520
                    contentHeight: 500
                    Row {
                        spacing: 10
                        Repeater {
                            model: ["evaluated", "applied", "responded", "assessment", "interview", "offer", "hired"]
                            delegate: Rectangle {
                                required property string modelData
                                width: 220
                                height: 480
                                radius: Theme.rLg
                                color: Theme.bgSurface
                                border.width: 1
                                border.color: Theme.borderSubtle

                                ColumnLayout {
                                    anchors.fill: parent
                                    anchors.margins: 10
                                    spacing: 8
                                    Text { text: modelData.toUpperCase(); font.pixelSize: 11; font.weight: Font.Bold; color: Theme.textSecondary }
                                    ScrollView {
                                        Layout.fillWidth: true
                                        Layout.fillHeight: true
                                        Column {
                                            width: parent.width
                                            spacing: 6
                                            Repeater {
                                                model: (root.trk.applications || []).filter(function(a) { return a.status === modelData })
                                                delegate: Rectangle {
                                                    required property var modelData
                                                    width: 196
                                                    height: 58
                                                    radius: Theme.rMd
                                                    color: Theme.bgApp
                                                    border.width: 1
                                                    border.color: Theme.borderSubtle
                                                    Column {
                                                        anchors.fill: parent; anchors.margins: 8; spacing: 2
                                                        Text { text: modelData.company; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.textPrimary; elide: Text.ElideRight; width: parent.width }
                                                        Text { text: modelData.role; font.pixelSize: 11; color: Theme.textSecondary; elide: Text.ElideRight; width: parent.width }
                                                    }
                                                    MouseArea { anchors.fill: parent; onClicked: root.selectedAppId = modelData.id }
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        // Right Detail Drawer (Radar, Reply Watch, Follow-up, Salary)
        Rectangle {
            visible: root.selectedApp() !== null
            Layout.preferredWidth: 360
            Layout.fillHeight: true
            color: Theme.bgSurface
            Rectangle { anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; width: 1; color: Theme.borderSubtle }

            ScrollView {
                anchors.fill: parent
                anchors.margins: 14
                contentWidth: availableWidth
                clip: true

                ColumnLayout {
                    width: parent.width
                    spacing: 12
                    property var app: root.selectedApp() || {}

                    RowLayout {
                        Layout.fillWidth: true
                        Text { Layout.fillWidth: true; text: (parent.parent.app.company || "") + " — " + (parent.parent.app.role || ""); font.pixelSize: 14; font.weight: Font.DemiBold; color: Theme.textPrimary; wrapMode: Text.Wrap }
                        StudioButton { compact: true; variant: "ghost"; iconName: "x"; onClicked: root.selectedAppId = "" }
                    }

                    RowLayout {
                        spacing: 6
                        StudioButton { compact: true; text: "Draft Follow-up"; onClicked: backend.draftFollowupForApp(root.selectedAppId) }
                        StudioButton { compact: true; variant: "danger"; iconName: "trash"; onClicked: { backend.deleteApp(root.selectedAppId); root.selectedAppId = "" } }
                    }

                    CollapsibleCard {
                        Layout.fillWidth: true
                        title: "Reply Watch (Classify Email)"
                        expanded: false
                        StudioTextArea { id: replyBox; Layout.fillWidth: true; placeholder: "Paste employer email reply…"; minHeight: 70 }
                        StudioButton { compact: true; text: "Classify & Update Status"; onClicked: { backend.classifyReply(root.selectedAppId, replyBox.text); replyBox.text = "" } }
                    }

                    CollapsibleCard {
                        Layout.fillWidth: true
                        title: "Role Change Radar (Zero-LLM Diff)"
                        StudioTextField { id: radarInput; Layout.fillWidth: true; aiEnabled: false; placeholder: "URL or paste current JD text…" }
                        StudioButton { compact: true; text: "Check for JD Changes"; onClicked: backend.checkRadarForApp(root.selectedAppId, radarInput.text) }
                        Repeater {
                            model: (root.selectedApp() && root.selectedApp().radar_history) ? root.selectedApp().radar_history : []
                            delegate: Text {
                                required property var modelData
                                Layout.fillWidth: true
                                text: modelData.checked_at + ": " + (modelData.changes ? modelData.changes.length : 0) + " diff(s)"
                                font.pixelSize: 11
                                color: Theme.warning
                            }
                        }
                    }

                    CollapsibleCard {
                        Layout.fillWidth: true
                        title: "Salary Observation"
                        expanded: false
                        RowLayout {
                            Layout.fillWidth: true
                            StudioTextField { id: salAmt; Layout.fillWidth: true; aiEnabled: false; placeholder: "Amount (e.g. 95000)" }
                            StudioButton { compact: true; text: "Log Offered"; onClicked: backend.addSalaryObs(root.selectedAppId, "offered", parseFloat(salAmt.text) || 0, "EUR") }
                        }
                    }
                }
            }
        }
    }
}
