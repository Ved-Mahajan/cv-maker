import QtQuick
import QtQuick.Layouts
import ".."
import "../components"

ModalSheet {
    id: root
    title: backend.confirmState.title || "Confirm"
    open: backend.activeSheet === "confirm"
    maxWidth: 440
    maxHeight: 240
    onClosed: backend.closeSheet()

    Text {
        Layout.fillWidth: true
        text: backend.confirmState.message || ""
        font.pixelSize: 13
        color: Theme.textPrimary
        wrapMode: Text.Wrap
    }

    Item { Layout.fillHeight: true }

    RowLayout {
        Layout.fillWidth: true
        Item { Layout.fillWidth: true }
        StudioButton {
            text: backend.confirmState.secondaryLabel || "Cancel"
            onClicked: backend.confirmChoice(false)
        }
        StudioButton {
            variant: "primary"
            text: backend.confirmState.primaryLabel || "Confirm"
            onClicked: backend.confirmChoice(true)
        }
    }
}
