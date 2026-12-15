import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."
import "../components"

ModalSheet {
    id: root
    title: "Welcome to CV Maker"
    open: backend.activeSheet === "onboarding"
    maxWidth: 680
    maxHeight: 540
    onClosed: backend.closeSheet()

    property int step: 0 // 0=Welcome, 1=AI, 2=Profile Source
    property string aiMode: backend.aiState.mode || "local"
    property string provider: backend.aiState.provider || "openai"
    property string apiKey: backend.aiState.apiKey || ""
    property string selectedModel: backend.aiState.model || ""

    StackLayout {
        Layout.fillWidth: true
        Layout.fillHeight: true
        currentIndex: root.step

        // Step 0: Welcome
        ColumnLayout {
            spacing: 12
            Text {
                Layout.fillWidth: true
                text: "Tailor your CV, cover letter, and job search locally with AI."
                font.pixelSize: 16; font.weight: Font.DemiBold; color: Theme.textPrimary; wrapMode: Text.Wrap
            }
            Text {
                Layout.fillWidth: true
                text: "• Evaluates roles 1–5 against your real profile & checks posting legitimacy.\n"
                      + "• Tailors one-page Typst CVs (Two-Column or Single-Column ATS) without inventing facts.\n"
                      + "• Tracks applications across 11 stages, STAR+R stories, and follow-ups."
                font.pixelSize: 13; color: Theme.textSecondary; wrapMode: Text.Wrap; lineHeight: 1.4
            }
            Item { Layout.fillHeight: true }
        }

        // Step 1: AI Setup
        ColumnLayout {
            spacing: 10
            SegmentedPill {
                items: [
                    {id: "local", label: "Local (Ollama)"},
                    {id: "antigravity", label: "Antigravity (Gemini 4)"},
                    {id: "cloud", label: "Cloud API"}
                ]
                currentId: root.aiMode
                onSelected: function(id) {
                    root.aiMode = id
                    if (id === "antigravity" && (!root.selectedModel || root.selectedModel.indexOf("gemini-4") === -1)) {
                        root.selectedModel = "gemini-4-carbon-high"
                    }
                }
            }
            StudioTextField {
                visible: root.aiMode === "cloud"
                Layout.fillWidth: true; label: "API Key"; password: true
                text: root.apiKey; onEdited: function(t) { root.apiKey = t }
            }
            StudioTextField {
                Layout.fillWidth: true; label: "Model"; aiEnabled: false
                placeholder: root.aiMode === "local" ? "e.g. qwen3:8b" : (root.aiMode === "antigravity" ? "e.g. gemini-4-carbon-high" : "e.g. gpt-5 / gemini-2.5-flash")
                text: root.selectedModel; onEdited: function(t) { root.selectedModel = t }
            }
            Text {
                Layout.fillWidth: true
                text: root.aiMode === "local" ? backend.aiState.ollamaStatus : (root.aiMode === "antigravity" ? backend.aiState.agyStatus : "Your API key is stored in your OS keyring.")
                font.pixelSize: 12; color: Theme.textSecondary; wrapMode: Text.Wrap
            }
            Item { Layout.fillHeight: true }
        }

        // Step 2: Profile Source
        ColumnLayout {
            spacing: 10
            Text { text: "Choose how to start your Master Profile:"; font.pixelSize: 14; font.weight: Font.DemiBold; color: Theme.textPrimary }
            StudioButton {
                Layout.fillWidth: true; text: "Import existing CV (PDF / TXT / MD)…"; iconName: "upload"
                onClicked: { backend.completeOnboarding({mode: root.aiMode, provider: root.provider, model: root.selectedModel, apiKey: root.apiKey}); backend.importProfilePdf() }
            }
            StudioButton {
                Layout.fillWidth: true; text: "Start with Sample Profile (to explore)"; iconName: "sparkles"
                onClicked: { backend.loadSampleProfile(); backend.completeOnboarding({mode: root.aiMode, provider: root.provider, model: root.selectedModel, apiKey: root.apiKey}) }
            }
            StudioButton {
                Layout.fillWidth: true; text: "Enter profile manually"; iconName: "user"
                onClicked: { backend.completeOnboarding({mode: root.aiMode, provider: root.provider, model: root.selectedModel, apiKey: root.apiKey}); backend.setWorkspace("profile") }
            }
            Item { Layout.fillHeight: true }
        }
    }

    RowLayout {
        Layout.fillWidth: true
        StudioButton { visible: root.step > 0; text: "Back"; onClicked: root.step -= 1 }
        Item { Layout.fillWidth: true }
        StudioButton {
            visible: root.step < 2
            variant: "primary"
            text: "Next"
            onClicked: root.step += 1
        }
        StudioButton {
            visible: root.step === 2
            variant: "primary"
            text: "Finish Setup"
            onClicked: backend.completeOnboarding({mode: root.aiMode, provider: root.provider, model: root.selectedModel, apiKey: root.apiKey})
        }
    }
}
