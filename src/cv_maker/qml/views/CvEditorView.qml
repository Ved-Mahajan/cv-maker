import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."
import "../components"

ScrollView {
    id: root
    contentWidth: availableWidth
    clip: true

    readonly property var cv: backend.cvState

    ColumnLayout {
        width: parent.width - 24
        x: 12
        y: 12
        spacing: 12

        // Title Reframing Review Banner (cv-title-check)
        Repeater {
            model: backend.atsSummary.titleChanges || []
            delegate: Rectangle {
                required property var modelData
                Layout.fillWidth: true
                implicitHeight: tcRow.implicitHeight + 16
                radius: Theme.rMd
                color: Theme.warningBg
                border.width: 1
                border.color: Theme.warning

                RowLayout {
                    id: tcRow
                    anchors.fill: parent
                    anchors.margins: 8
                    spacing: 8
                    StudioIcon { name: "alertTriangle"; size: 15; color: Theme.warning }
                    Text {
                        Layout.fillWidth: true
                        text: "Reframed title at " + modelData.employer + ": \"" + modelData.profileTitle + "\" -> \"" + modelData.tailoredTitle + "\""
                        font.pixelSize: 12
                        color: Theme.textPrimary
                        wrapMode: Text.Wrap
                    }
                    StudioButton {
                        compact: true
                        text: "Revert"
                        onClicked: backend.revertReframedTitle(modelData.id)
                    }
                }
            }
        }

        // Header & Summary
        CollapsibleCard {
            Layout.fillWidth: true
            title: "Header & Profile Summary"

            StudioTextField {
                Layout.fillWidth: true
                label: "Headline"
                text: root.cv.headline || ""
                onEdited: function(t) { backend.updateCvFromQml({headline: t}) }
            }

            StudioTextArea {
                Layout.fillWidth: true
                label: "Summary"
                text: root.cv.summary || ""
                minHeight: 80
                onEdited: function(t) { backend.updateCvFromQml({summary: t}) }
            }

            RowLayout {
                Layout.fillWidth: true
                StudioButton {
                    compact: true
                    text: "Sparkle Rewrite Summary"
                    iconName: "sparkles"
                    enabled: !backend.busy
                    onClicked: backend.rewriteCvSummary("Make it punchier and tailored to the target role.", root.cv.summary || "", "Summary")
                }
                StudioButton {
                    compact: true
                    text: "6-Sec HM Audit"
                    iconName: "search"
                    enabled: !backend.busy
                    onClicked: backend.runHmAudit()
                }
            }

            Rectangle {
                visible: !!(root.cv.hmAudit && root.cv.hmAudit.first_impression)
                Layout.fillWidth: true
                implicitHeight: hmTxt.implicitHeight + 16
                radius: Theme.rMd
                color: Theme.bgApp
                border.width: 1
                border.color: Theme.borderSubtle
                Text {
                    id: hmTxt
                    anchors.fill: parent
                    anchors.margins: 8
                    text: root.cv.hmAudit && root.cv.hmAudit.first_impression
                          ? "HM 6s Scan: " + root.cv.hmAudit.first_impression + "\nTop fix: " + (root.cv.hmAudit.top_fix || "")
                          : ""
                    font.pixelSize: 12
                    color: Theme.textPrimary
                    wrapMode: Text.Wrap
                }
            }
        }

        // Experience entries
        CollapsibleCard {
            Layout.fillWidth: true
            title: "Professional Experience"
            visible: (root.cv.experience || []).length > 0

            Repeater {
                model: root.cv.experience || []
                delegate: CollapsibleCard {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    title: modelData.label
                    checkable: true
                    checked: !!modelData.included
                    expanded: !!modelData.included
                    onToggled: function(inc) {
                        var arr = (root.cv.experience || []).slice()
                        arr[index] = Object.assign({}, arr[index], {included: inc})
                        backend.updateCvFromQml({experience: arr})
                    }

                    StudioTextField {
                        Layout.fillWidth: true
                        label: "Title override (optional)"
                        text: modelData.title || ""
                        placeholder: "(title as in profile)"
                        onEdited: function(t) {
                            var arr = (root.cv.experience || []).slice()
                            arr[index] = Object.assign({}, arr[index], {title: t})
                            backend.updateCvFromQml({experience: arr})
                        }
                    }

                    BulletListEditor {
                        Layout.fillWidth: true
                        showPriority: false
                        bullets: (modelData.bullets || []).map(function(b) { return {text: b, priority: 2} })
                        onChanged: function(newList) {
                            var arr = (root.cv.experience || []).slice()
                            arr[index] = Object.assign({}, arr[index], {bullets: newList.map(function(x) { return x.text })})
                            backend.updateCvFromQml({experience: arr})
                        }
                    }
                }
            }
        }

        // Projects
        CollapsibleCard {
            Layout.fillWidth: true
            title: "Projects"
            visible: (root.cv.projects || []).length > 0

            StudioTextField {
                Layout.fillWidth: true
                label: "Section title"
                text: root.cv.projectsTitle || ""
                placeholder: "Selected Projects"
                onEdited: function(t) { backend.updateCvFromQml({projectsTitle: t}) }
            }

            Repeater {
                model: root.cv.projects || []
                delegate: CollapsibleCard {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    title: modelData.label
                    checkable: true
                    checked: !!modelData.included
                    expanded: !!modelData.included
                    onToggled: function(inc) {
                        var arr = (root.cv.projects || []).slice()
                        arr[index] = Object.assign({}, arr[index], {included: inc})
                        backend.updateCvFromQml({projects: arr})
                    }
                    BulletListEditor {
                        Layout.fillWidth: true
                        showPriority: false
                        bullets: (modelData.bullets || []).map(function(b) { return {text: b, priority: 2} })
                        onChanged: function(newList) {
                            var arr = (root.cv.projects || []).slice()
                            arr[index] = Object.assign({}, arr[index], {bullets: newList.map(function(x) { return x.text })})
                            backend.updateCvFromQml({projects: arr})
                        }
                    }
                }
            }
        }

        // Education
        CollapsibleCard {
            Layout.fillWidth: true
            title: "Education"
            visible: (root.cv.education || []).length > 0

            Repeater {
                model: root.cv.education || []
                delegate: CollapsibleCard {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    title: modelData.label
                    checkable: true
                    checked: !!modelData.included
                    expanded: !!modelData.included
                    onToggled: function(inc) {
                        var arr = (root.cv.education || []).slice()
                        arr[index] = Object.assign({}, arr[index], {included: inc})
                        backend.updateCvFromQml({education: arr})
                    }
                    BulletListEditor {
                        Layout.fillWidth: true
                        showPriority: false
                        bullets: (modelData.bullets || []).map(function(b) { return {text: b, priority: 2} })
                        onChanged: function(newList) {
                            var arr = (root.cv.education || []).slice()
                            arr[index] = Object.assign({}, arr[index], {bullets: newList.map(function(x) { return x.text })})
                            backend.updateCvFromQml({education: arr})
                        }
                    }
                }
            }
        }

        // Skills & Interests
        CollapsibleCard {
            Layout.fillWidth: true
            title: "Skills & Interests"

            Repeater {
                model: root.cv.skills || []
                delegate: TagInput {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    label: modelData.category
                    tags: modelData.items || []
                    onTagsEdited: function(newTags) {
                        var arr = (root.cv.skills || []).slice()
                        arr[index] = Object.assign({}, arr[index], {items: newTags})
                        backend.updateCvFromQml({skills: arr})
                    }
                }
            }

            TagInput {
                Layout.fillWidth: true
                label: "Interests"
                tags: root.cv.interests || []
                onTagsEdited: function(newTags) { backend.updateCvFromQml({interests: newTags}) }
            }
        }
    }
}
