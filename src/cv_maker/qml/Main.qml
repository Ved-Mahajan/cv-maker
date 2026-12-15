import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."
import "components"
import "views"
import "sheets"

ApplicationWindow {
    id: win
    width: 1500
    height: 920
    visible: true
    title: "CV Maker — AI Career Studio"
    color: Theme.bgApp

    // Sync singleton Theme with backend.themeMode
    Binding {
        target: Theme
        property: "isDark"
        value: backend.themeMode === "dark"
    }

    Connections {
        target: backend
        function onToastRequested(kind, title, detail) {
            toasts.push(kind, title, detail)
        }
    }

    Shortcut { sequence: "Ctrl+B"; onActivated: backend.toggleSidebar() }
    Shortcut { sequence: "Ctrl+Return"; onActivated: if (backend.workspace === "studio" && !backend.busy) backend.generateFullKit() }
    Shortcut { sequence: "Ctrl+E"; onActivated: if (backend.exportReady) backend.openSheet("export") }
    Shortcut { sequence: "Ctrl+S"; onActivated: if (backend.workspace === "profile") backend.saveProfile() }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // Top Studio Bar (48px)
        Rectangle {
            Layout.fillWidth: true
            height: 50
            color: Theme.bgSurface

            Rectangle { anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right; height: 1; color: Theme.borderSubtle }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 12
                anchors.rightMargin: 12
                spacing: 10

                StudioButton {
                    compact: true
                    variant: "ghost"
                    iconName: "panelLeft"
                    visible: backend.workspace === "studio"
                    onClicked: backend.toggleSidebar()
                }

                Text {
                    text: "CV Maker"
                    font.pixelSize: 15
                    font.weight: Font.Bold
                    color: Theme.textPrimary
                }

                StudioButton {
                    compact: true
                    iconName: backend.aiState.mode === "cloud" ? "cloud" : "cpu"
                    text: backend.aiState.label || "Configure AI"
                    onClicked: backend.openSheet("ai_settings")
                }

                Item { Layout.fillWidth: true }

                SegmentedPill {
                    compact: true
                    items: [
                        {id: "discover", label: "Discover"},
                        {id: "studio", label: "Studio"},
                        {id: "tracker", label: "Tracker", badge: (backend.trackerState.dueFollowups || []).length > 0},
                        {id: "interview", label: "Interview"},
                        {id: "profile", label: "Insights & Profile", badge: !!backend.profileState.dirty}
                    ]
                    currentId: backend.workspace
                    onSelected: function(id) { backend.setWorkspace(id) }
                }

                Item { Layout.fillWidth: true }

                StudioButton {
                    compact: true
                    variant: "ghost"
                    iconName: Theme.isDark ? "sun" : "moon"
                    onClicked: backend.toggleTheme()
                }

                StudioButton {
                    compact: true
                    variant: "ghost"
                    iconName: "folder"
                    onClicked: backend.openDataFolder()
                }

                StudioButton {
                    compact: true
                    variant: "ghost"
                    iconName: "sliders"
                    onClicked: backend.openSheet("onboarding")
                }

                StudioButton {
                    compact: true
                    variant: "primary"
                    text: "Export"
                    iconName: "download"
                    enabled: backend.exportReady
                    onClicked: backend.openSheet("export")
                }
            }
        }

        // Main 5-Workspace Stack
        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: {
                if (backend.workspace === "discover") return 0
                if (backend.workspace === "studio") return 1
                if (backend.workspace === "tracker") return 2
                if (backend.workspace === "interview") return 3
                return 4
            }

            DiscoverView {}
            StudioView {}
            TrackerView {}
            InterviewView {}
            InsightsProfileView {}
        }
    }

    // Modal Sheets
    OnboardingSheet {}
    AISettingsSheet {}
    ExportSheet {}
    AtsInspectorSheet {}
    ConfirmSheet {}

    // Floating Toast Stack
    ToastOverlay { id: toasts }
}
