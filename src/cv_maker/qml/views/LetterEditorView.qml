import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."
import "../components"

ScrollView {
    id: root
    contentWidth: availableWidth
    clip: true

    readonly property var ltr: backend.letterState

    ColumnLayout {
        width: parent.width - 24
        x: 12
        y: 12
        spacing: 12

        CollapsibleCard {
            Layout.fillWidth: true
            title: "Recipient & Address"

            StudioTextField {
                Layout.fillWidth: true
                label: "Company"
                text: root.ltr.company || ""
                onEdited: function(t) { backend.updateLetterFromQml({company: t}) }
            }
            StudioTextArea {
                Layout.fillWidth: true
                label: "Recipient lines"
                text: (root.ltr.recipient_lines || []).join("\n")
                minHeight: 62
                onEdited: function(t) {
                    backend.updateLetterFromQml({recipient_lines: t.split("\n").filter(function(x) { return x.trim() !== "" })})
                }
            }
            StudioTextArea {
                Layout.fillWidth: true
                label: "Address lines"
                text: (root.ltr.address_lines || []).join("\n")
                minHeight: 62
                onEdited: function(t) {
                    backend.updateLetterFromQml({address_lines: t.split("\n").filter(function(x) { return x.trim() !== "" })})
                }
            }
        }

        CollapsibleCard {
            Layout.fillWidth: true
            title: "Subject & Greeting"

            StudioTextField {
                Layout.fillWidth: true
                label: "Subject"
                text: root.ltr.title || ""
                onEdited: function(t) { backend.updateLetterFromQml({title: t}) }
            }
            StudioTextField {
                Layout.fillWidth: true
                label: "Opening"
                text: root.ltr.opening || ""
                onEdited: function(t) { backend.updateLetterFromQml({opening: t}) }
            }
        }

        Repeater {
            model: root.ltr.sections || []
            delegate: CollapsibleCard {
                required property var modelData
                required property int index
                Layout.fillWidth: true
                title: "Section " + (index + 1) + (modelData.heading ? " — " + modelData.heading : "")

                StudioTextField {
                    Layout.fillWidth: true
                    label: "Heading"
                    text: modelData.heading || ""
                    onEdited: function(t) {
                        var arr = (root.ltr.sections || []).slice()
                        arr[index] = Object.assign({}, arr[index], {heading: t})
                        backend.updateLetterFromQml({sections: arr})
                    }
                }
                StudioTextArea {
                    Layout.fillWidth: true
                    label: "Paragraphs"
                    text: (modelData.paragraphs || []).join("\n\n")
                    minHeight: 96
                    onEdited: function(t) {
                        var arr = (root.ltr.sections || []).slice()
                        var paras = t.split("\n\n").map(function(p) { return p.trim() }).filter(function(p) { return p !== "" })
                        arr[index] = Object.assign({}, arr[index], {paragraphs: paras})
                        backend.updateLetterFromQml({sections: arr})
                    }
                }
                StudioButton {
                    compact: true
                    variant: "danger"
                    text: "Remove section"
                    iconName: "trash"
                    onClicked: {
                        var arr = (root.ltr.sections || []).slice()
                        arr.splice(index, 1)
                        backend.updateLetterFromQml({sections: arr})
                    }
                }
            }
        }

        StudioButton {
            compact: true
            text: "Add section"
            iconName: "plus"
            onClicked: {
                var arr = (root.ltr.sections || []).slice()
                arr.push({heading: "New Section", paragraphs: [""]})
                backend.updateLetterFromQml({sections: arr})
            }
        }

        CollapsibleCard {
            Layout.fillWidth: true
            title: "Closing & Enclosures"

            StudioTextArea {
                Layout.fillWidth: true
                label: "Final paragraph"
                text: root.ltr.closing_paragraph || ""
                minHeight: 70
                onEdited: function(t) { backend.updateLetterFromQml({closing_paragraph: t}) }
            }
            StudioTextField {
                Layout.fillWidth: true
                label: "Closing formula"
                text: root.ltr.closing || ""
                onEdited: function(t) { backend.updateLetterFromQml({closing: t}) }
            }
            StudioTextField {
                Layout.fillWidth: true
                label: "Enclosures"
                text: root.ltr.enclosures || ""
                onEdited: function(t) { backend.updateLetterFromQml({enclosures: t}) }
            }
        }
    }
}
