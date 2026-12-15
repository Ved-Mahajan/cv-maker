import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."
import "../components"

RowLayout {
    id: root
    spacing: 0

    // Collapsible Job Advert Sidebar
    JobInputSidebar {
        Layout.fillHeight: true
        Layout.preferredWidth: backend.sidebarCollapsed ? 0 : 330
        visible: Layout.preferredWidth > 2
        Behavior on Layout.preferredWidth { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
    }

    // Center Editors + Right Live Preview
    SplitView {
        Layout.fillWidth: true
        Layout.fillHeight: true
        orientation: Qt.Horizontal

        handle: Rectangle {
            implicitWidth: 5
            color: SplitHandle.pressed ? Theme.accent : Theme.borderSubtle
            Behavior on color { ColorAnimation { duration: Theme.fast } }
        }

        // Center Workspace
        Rectangle {
            SplitView.preferredWidth: 560
            SplitView.minimumWidth: 380
            color: Theme.bgApp

            ColumnLayout {
                anchors.fill: parent
                spacing: 0

                Rectangle {
                    Layout.fillWidth: true
                    height: 46
                    color: Theme.bgApp
                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 12
                        anchors.rightMargin: 12
                        SegmentedPill {
                            compact: true
                            items: [
                                {id: "evaluate", label: "Evaluate (A–H)", badge: backend.evaluationState.hasReport},
                                {id: "cv", label: "CV"},
                                {id: "letter", label: "Cover Letter"},
                                {id: "outreach", label: "Outreach & Apply"}
                            ]
                            currentId: backend.studioTab
                            onSelected: function(id) { backend.setStudioTab(id) }
                        }
                        Item { Layout.fillWidth: true }
                    }
                }

                StackLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    currentIndex: {
                        if (backend.studioTab === "evaluate") return 0
                        if (backend.studioTab === "cv") return 1
                        if (backend.studioTab === "letter") return 2
                        return 3
                    }

                    EvaluationView {}
                    CvEditorView {}
                    LetterEditorView {}
                    OutreachKitView {}
                }
            }
        }

        // Right Live Preview Canvas
        PreviewCanvas {
            SplitView.fillWidth: true
            SplitView.minimumWidth: 380
        }
    }
}
