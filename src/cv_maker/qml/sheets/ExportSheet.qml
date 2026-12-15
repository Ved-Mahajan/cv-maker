import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."
import "../components"

ModalSheet {
    id: root
    title: "Export Documents"
    open: backend.activeSheet === "export"
    maxWidth: 540
    maxHeight: 420
    onClosed: backend.closeSheet()

    property string folder: ""
    property bool incCv: true
    property bool incLetter: true
    property bool incTypst: false
    property bool incMarkdown: true

    RowLayout {
        Layout.fillWidth: true; spacing: 8
        StudioTextField { id: dirField; Layout.fillWidth: true; aiEnabled: false; label: "Destination folder"; text: root.folder; placeholder: "~/Documents"; onEdited: function(t) { root.folder = t } }
        StudioButton { compact: true; text: "Choose…"; onClicked: root.folder = backend.chooseExportFolder(root.folder) }
    }

    CheckBox { text: "Tailored CV (PDF)"; checked: root.incCv; onToggled: root.incCv = checked }
    CheckBox { text: "Cover Letter (PDF)"; checked: root.incLetter; onToggled: root.incLetter = checked }
    CheckBox { text: "Clean ATS Markdown (.md)"; checked: root.incMarkdown; onToggled: root.incMarkdown = checked }
    CheckBox { text: "Editable Typst sources (.typ + data.json)"; checked: root.incTypst; onToggled: root.incTypst = checked }

    Item { Layout.fillHeight: true }

    RowLayout {
        Layout.fillWidth: true
        Item { Layout.fillWidth: true }
        StudioButton { text: "Cancel"; onClicked: backend.closeSheet() }
        StudioButton {
            variant: "primary"
            text: "Export"
            iconName: "download"
            onClicked: backend.exportDocuments({folder: root.folder, cv: root.incCv, letter: root.incLetter, markdown: root.incMarkdown, sources: root.incTypst, openFolder: true})
        }
    }
}
