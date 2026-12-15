import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."
import "../components"

ModalSheet {
    id: root
    title: "AI Settings"
    open: backend.activeSheet === "ai_settings"
    maxWidth: 640
    maxHeight: 540
    onClosed: backend.closeSheet()

    readonly property var ai: backend.aiState
    property string mode: ai.mode || "local"
    property string provider: ai.provider || "openai"
    property string apiKey: ai.apiKey || ""
    property string baseUrl: ai.baseUrl || ""
    property string modelName: ai.model || ""
    property bool useG1Credits: !!ai.useG1Credits

    onOpenChanged: if (open) {
        mode = ai.mode || "local"
        provider = (ai.provider === "ollama" || ai.provider === "antigravity") ? "openai" : (ai.provider || "openai")
        apiKey = ai.apiKey || ""
        baseUrl = ai.baseUrl || ""
        modelName = ai.model || ""
        useG1Credits = !!ai.useG1Credits
    }

    SegmentedPill {
        items: [
            {id: "local", label: "Local (Ollama)"},
            {id: "antigravity", label: "Antigravity (Gemini 4)"},
            {id: "cloud", label: "Cloud API"}
        ]
        currentId: root.mode
        onSelected: function(id) {
            root.mode = id
            if (id === "antigravity" && (!root.modelName || root.modelName.indexOf("gemini-4") === -1)) {
                root.modelName = (root.ai.agyModels && root.ai.agyModels.length > 0) ? root.ai.agyModels[0].id : "gemini-4-carbon-high"
            }
        }
    }

    ColumnLayout {
        visible: root.mode === "local"
        Layout.fillWidth: true; spacing: 10
        Text { Layout.fillWidth: true; text: root.ai.ollamaStatus; font.pixelSize: 12; color: Theme.textSecondary; wrapMode: Text.Wrap }
        RowLayout {
            Layout.fillWidth: true; spacing: 8
            ComboBox {
                Layout.fillWidth: true
                model: root.ai.ollamaModels
                editable: true
                editText: root.modelName
                onEditTextChanged: root.modelName = editText
                onActivated: root.modelName = currentText
            }
            StudioButton { compact: true; text: "Refresh"; iconName: "refresh"; onClicked: backend.refreshOllama(root.baseUrl) }
        }
        StudioTextField { Layout.fillWidth: true; aiEnabled: false; label: "Ollama URL"; text: root.baseUrl; placeholder: "http://localhost:11434"; onEdited: function(t) { root.baseUrl = t } }
    }

    ColumnLayout {
        visible: root.mode === "antigravity"
        Layout.fillWidth: true; spacing: 10
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: agyInfoCol.implicitHeight + 16
            radius: 8
            color: Theme.bgElevated
            border.color: Theme.borderSubtle
            ColumnLayout {
                id: agyInfoCol
                anchors { left: parent.left; right: parent.right; top: parent.top; margins: 8 }
                spacing: 4
                Text { Layout.fillWidth: true; text: root.ai.agyStatus; font.pixelSize: 12; font.weight: Font.Medium; color: Theme.textPrimary; wrapMode: Text.Wrap }
                Text { visible: !!root.ai.agyUsage; Layout.fillWidth: true; text: root.ai.agyUsage; font.pixelSize: 12; color: Theme.accent; wrapMode: Text.Wrap }
            }
        }
        RowLayout {
            Layout.fillWidth: true; spacing: 8
            ComboBox {
                Layout.fillWidth: true
                model: root.ai.agyModels
                textRole: "name"
                editable: true
                editText: root.modelName
                onEditTextChanged: root.modelName = editText
                onActivated: {
                    var m = root.ai.agyModels[currentIndex]
                    if (m) root.modelName = m.id
                }
            }
            StudioButton { compact: true; text: "Refresh"; iconName: "refresh"; onClicked: backend.refreshAntigravity(root.baseUrl) }
        }
        CheckBox {
            text: "Use Google AI Pro credits when plan quota runs out"
            checked: root.useG1Credits
            onToggled: root.useG1Credits = checked
        }
        StudioTextField {
            Layout.fillWidth: true
            aiEnabled: false
            label: "Antigravity CLI Path (optional)"
            text: root.baseUrl
            placeholder: "Auto-detected (~/.local/bin/agy)"
            onEdited: function(t) { root.baseUrl = t }
        }
    }

    ColumnLayout {
        visible: root.mode === "cloud"
        Layout.fillWidth: true; spacing: 10
        ComboBox {
            Layout.fillWidth: true
            model: root.ai.providers
            textRole: "name"
            onActivated: {
                var p = root.ai.providers[currentIndex]
                if (p) root.provider = p.id
            }
        }
        StudioTextField { Layout.fillWidth: true; label: "API Key"; password: true; text: root.apiKey; onEdited: function(t) { root.apiKey = t } }
        StudioTextField { visible: root.provider === "custom"; aiEnabled: false; Layout.fillWidth: true; label: "Base URL"; text: root.baseUrl; placeholder: "https://my-server/v1"; onEdited: function(t) { root.baseUrl = t } }
        RowLayout {
            Layout.fillWidth: true; spacing: 8
            ComboBox {
                Layout.fillWidth: true
                model: root.ai.cloudModels
                editable: true
                editText: root.modelName
                onEditTextChanged: root.modelName = editText
                onActivated: root.modelName = currentText
            }
            StudioButton { compact: true; text: "List my models"; enabled: !root.ai.aiBusy; onClicked: backend.fetchCloudModels(root.provider, root.apiKey, root.baseUrl) }
        }
    }

    RowLayout {
        Layout.fillWidth: true; spacing: 10
        StudioButton {
            text: "Test connection"
            enabled: !root.ai.aiBusy
            onClicked: backend.testAiConnection({mode: root.mode, provider: root.provider, model: root.modelName, apiKey: root.apiKey, baseUrl: root.baseUrl, useG1Credits: root.useG1Credits})
        }
        Text { Layout.fillWidth: true; text: root.ai.testStatus; font.pixelSize: 12; color: Theme.textSecondary; wrapMode: Text.Wrap }
    }

    Item { Layout.fillHeight: true }

    RowLayout {
        Layout.fillWidth: true
        Item { Layout.fillWidth: true }
        StudioButton { text: "Cancel"; onClicked: backend.closeSheet() }
        StudioButton {
            variant: "primary"
            text: "Save"
            onClicked: backend.saveAiSettings({mode: root.mode, provider: root.provider, model: root.modelName, apiKey: root.apiKey, baseUrl: root.baseUrl, useG1Credits: root.useG1Credits})
        }
    }
}
