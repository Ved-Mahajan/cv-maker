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

    function isSectionVisible(key) {
        var hidden = root.cv.hiddenSections || []
        return hidden.indexOf(key) === -1
    }

    function setSectionVisible(key, visible) {
        var hidden = (root.cv.hiddenSections || []).slice()
        var idx = hidden.indexOf(key)
        if (visible && idx >= 0) {
            hidden.splice(idx, 1)
        } else if (!visible && idx === -1) {
            hidden.push(key)
        }
        backend.updateCvFromQml({hiddenSections: hidden})
    }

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

        // 1. Header (Name & Headline)
        CollapsibleCard {
            Layout.fillWidth: true
            title: "Header (Name & Headline)"

            StudioTextField {
                Layout.fillWidth: true
                label: "Display Name (optional override)"
                text: root.cv.nameOverride || ""
                placeholder: root.cv.defaultName || "Name as in Master Profile"
                onEdited: function(t) { backend.updateCvFromQml({nameOverride: t}) }
            }

            StudioTextField {
                Layout.fillWidth: true
                label: "Headline"
                text: root.cv.headline || ""
                onEdited: function(t) { backend.updateCvFromQml({headline: t}) }
            }

            StudioButton {
                compact: true
                text: "6-Sec HM Audit"
                iconName: "search"
                enabled: !backend.busy
                onClicked: backend.runHmAudit()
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

        // 2. About Me / Profile Summary
        CollapsibleCard {
            Layout.fillWidth: true
            title: "About Me / Profile Summary"
            checkable: true
            checked: root.isSectionVisible("summary")
            expanded: root.isSectionVisible("summary")
            onToggled: function(inc) { root.setSectionVisible("summary", inc) }

            StudioTextField {
                Layout.fillWidth: true
                label: "Section Heading"
                text: root.cv.summaryTitle || ""
                placeholder: "Profile (or type e.g. About Me)"
                onEdited: function(t) { backend.updateCvFromQml({summaryTitle: t}) }
            }

            StudioTextArea {
                Layout.fillWidth: true
                label: "About Me"
                aiContext: "About Me / Profile Summary"
                text: root.cv.summary || ""
                placeholder: "2–4 concise sentences introducing your background and strengths…"
                minHeight: 88
                onEdited: function(t) { backend.updateCvFromQml({summary: t}) }
            }

            RowLayout {
                Layout.fillWidth: true
                StudioButton {
                    compact: true
                    text: "Save to Master Profile"
                    iconName: "check"
                    onClicked: backend.syncSummaryToProfile()
                }
            }
        }

        // 3. Contact
        CollapsibleCard {
            Layout.fillWidth: true
            title: "Contact"
            subtitle: root.cv.contactCustomized ? "Custom lines" : "From Master Profile"
            checkable: true
            checked: root.isSectionVisible("contact")
            expanded: false
            onToggled: function(inc) { root.setSectionVisible("contact", inc) }

            Repeater {
                model: root.cv.contactLines || []
                delegate: RowLayout {
                    required property string modelData
                    required property int index
                    Layout.fillWidth: true
                    spacing: 6
                    StudioTextField {
                        Layout.fillWidth: true
                        aiContext: "Contact line #" + (index + 1)
                        text: modelData
                        placeholder: "Email, phone, address, or [Label](https://…)"
                        onEdited: function(t) {
                            var arr = (root.cv.contactLines || []).slice()
                            arr[index] = t
                            backend.updateCvFromQml({contactLines: arr})
                        }
                    }
                    StudioButton {
                        compact: true
                        variant: "ghost"
                        iconName: "trash"
                        onClicked: {
                            var arr = (root.cv.contactLines || []).slice()
                            arr.splice(index, 1)
                            backend.updateCvFromQml({contactLines: arr})
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 6
                StudioButton {
                    compact: true
                    text: "Add contact line"
                    iconName: "plus"
                    onClicked: {
                        var arr = (root.cv.contactLines || []).slice()
                        arr.push("")
                        backend.updateCvFromQml({contactLines: arr})
                    }
                }
                StudioButton {
                    compact: true
                    variant: "ghost"
                    text: "Reset from Profile"
                    visible: !!root.cv.contactCustomized
                    onClicked: backend.resetCvContactLines()
                }
            }
        }

        // 4. Professional Experience
        CollapsibleCard {
            Layout.fillWidth: true
            title: "Professional Experience"
            checkable: true
            checked: root.isSectionVisible("experience")
            expanded: root.isSectionVisible("experience")
            onToggled: function(inc) { root.setSectionVisible("experience", inc) }

            Text {
                visible: (root.cv.experience || []).length === 0
                text: "No experience entries in Master Profile yet."
                font.pixelSize: 12
                color: Theme.textMuted
            }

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
                        sectionContext: modelData.label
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

        // 5. Selected Projects
        CollapsibleCard {
            Layout.fillWidth: true
            title: "Selected Projects"
            checkable: true
            checked: root.isSectionVisible("projects")
            expanded: root.isSectionVisible("projects") && (root.cv.projects || []).length > 0
            onToggled: function(inc) { root.setSectionVisible("projects", inc) }

            StudioTextField {
                Layout.fillWidth: true
                label: "Section title"
                text: root.cv.projectsTitle || ""
                placeholder: "Selected Projects"
                onEdited: function(t) { backend.updateCvFromQml({projectsTitle: t}) }
            }

            Text {
                visible: (root.cv.projects || []).length === 0
                text: "No projects in Master Profile yet."
                font.pixelSize: 12
                color: Theme.textMuted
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
                    StudioTextField {
                        Layout.fillWidth: true
                        label: "Project title override (optional)"
                        text: modelData.title || ""
                        placeholder: modelData.label
                        onEdited: function(t) {
                            var arr = (root.cv.projects || []).slice()
                            arr[index] = Object.assign({}, arr[index], {title: t})
                            backend.updateCvFromQml({projects: arr})
                        }
                    }
                    BulletListEditor {
                        Layout.fillWidth: true
                        showPriority: false
                        sectionContext: modelData.label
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

        // 6. Education
        CollapsibleCard {
            Layout.fillWidth: true
            title: "Education"
            checkable: true
            checked: root.isSectionVisible("education")
            expanded: root.isSectionVisible("education") && (root.cv.education || []).length > 0
            onToggled: function(inc) { root.setSectionVisible("education", inc) }

            Text {
                visible: (root.cv.education || []).length === 0
                text: "No education entries in Master Profile yet."
                font.pixelSize: 12
                color: Theme.textMuted
            }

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
                    StudioTextField {
                        Layout.fillWidth: true
                        label: "Degree override (optional)"
                        text: modelData.title || ""
                        placeholder: "(degree as in profile)"
                        onEdited: function(t) {
                            var arr = (root.cv.education || []).slice()
                            arr[index] = Object.assign({}, arr[index], {title: t})
                            backend.updateCvFromQml({education: arr})
                        }
                    }
                    BulletListEditor {
                        Layout.fillWidth: true
                        showPriority: false
                        sectionContext: modelData.label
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

        // 7. Selected Publications
        CollapsibleCard {
            Layout.fillWidth: true
            title: "Selected Publications"
            subtitle: (root.cv.publications || []).length + " item(s)"
            checkable: true
            checked: root.isSectionVisible("publications")
            expanded: root.isSectionVisible("publications") && (root.cv.publications || []).length > 0
            onToggled: function(inc) { root.setSectionVisible("publications", inc) }

            StudioTextField {
                Layout.fillWidth: true
                label: "Section title"
                text: root.cv.publicationsTitle || ""
                placeholder: "Selected Publications"
                onEdited: function(t) { backend.updateCvFromQml({publicationsTitle: t}) }
            }

            RowLayout {
                visible: (root.cv.publications || []).length === 0
                Layout.fillWidth: true
                Text { Layout.fillWidth: true; text: "No publications in Master Profile yet."; font.pixelSize: 12; color: Theme.textMuted }
                StudioButton { compact: true; text: "Open Profile"; onClicked: backend.setWorkspace("profile") }
            }

            Repeater {
                model: root.cv.publications || []
                delegate: CollapsibleCard {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    title: modelData.label
                    checkable: true
                    checked: !!modelData.included
                    expanded: !!modelData.included
                    onToggled: function(inc) {
                        var arr = (root.cv.publications || []).slice()
                        arr[index] = Object.assign({}, arr[index], {included: inc})
                        backend.updateCvFromQml({publications: arr})
                    }
                    StudioTextField {
                        Layout.fillWidth: true
                        label: "Title override"
                        text: modelData.title || ""
                        placeholder: modelData.placeholderTitle || ""
                        onEdited: function(t) {
                            var arr = (root.cv.publications || []).slice()
                            arr[index] = Object.assign({}, arr[index], {title: t})
                            backend.updateCvFromQml({publications: arr})
                        }
                    }
                    StudioTextField {
                        Layout.fillWidth: true
                        label: "Venue / Journal override"
                        text: modelData.subtitle || ""
                        placeholder: modelData.placeholderSubtitle || ""
                        onEdited: function(t) {
                            var arr = (root.cv.publications || []).slice()
                            arr[index] = Object.assign({}, arr[index], {subtitle: t})
                            backend.updateCvFromQml({publications: arr})
                        }
                    }
                    StudioTextField {
                        Layout.fillWidth: true
                        label: "Author / Role note"
                        text: modelData.text || ""
                        placeholder: modelData.placeholderText || ""
                        onEdited: function(t) {
                            var arr = (root.cv.publications || []).slice()
                            arr[index] = Object.assign({}, arr[index], {text: t})
                            backend.updateCvFromQml({publications: arr})
                        }
                    }
                }
            }
        }

        // 8. Volunteering
        CollapsibleCard {
            Layout.fillWidth: true
            title: "Volunteering"
            subtitle: (root.cv.volunteering || []).length + " item(s)"
            checkable: true
            checked: root.isSectionVisible("volunteering")
            expanded: root.isSectionVisible("volunteering") && (root.cv.volunteering || []).length > 0
            onToggled: function(inc) { root.setSectionVisible("volunteering", inc) }

            Text {
                visible: (root.cv.volunteering || []).length === 0
                text: "No volunteering entries in Master Profile yet."
                font.pixelSize: 12
                color: Theme.textMuted
            }

            Repeater {
                model: root.cv.volunteering || []
                delegate: CollapsibleCard {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    title: modelData.label
                    checkable: true
                    checked: !!modelData.included
                    expanded: !!modelData.included
                    onToggled: function(inc) {
                        var arr = (root.cv.volunteering || []).slice()
                        arr[index] = Object.assign({}, arr[index], {included: inc})
                        backend.updateCvFromQml({volunteering: arr})
                    }
                    StudioTextField {
                        Layout.fillWidth: true
                        label: "Role override (optional)"
                        text: modelData.title || ""
                        placeholder: modelData.label
                        onEdited: function(t) {
                            var arr = (root.cv.volunteering || []).slice()
                            arr[index] = Object.assign({}, arr[index], {title: t})
                            backend.updateCvFromQml({volunteering: arr})
                        }
                    }
                    BulletListEditor {
                        Layout.fillWidth: true
                        showPriority: false
                        sectionContext: modelData.label
                        bullets: (modelData.bullets || []).map(function(b) { return {text: b, priority: 2} })
                        onChanged: function(newList) {
                            var arr = (root.cv.volunteering || []).slice()
                            arr[index] = Object.assign({}, arr[index], {bullets: newList.map(function(x) { return x.text })})
                            backend.updateCvFromQml({volunteering: arr})
                        }
                    }
                }
            }
        }

        // 9. Honours & Awards
        CollapsibleCard {
            Layout.fillWidth: true
            title: "Honours & Awards"
            subtitle: (root.cv.awards || []).length + " item(s)"
            checkable: true
            checked: root.isSectionVisible("awards")
            expanded: root.isSectionVisible("awards") && (root.cv.awards || []).length > 0
            onToggled: function(inc) { root.setSectionVisible("awards", inc) }

            Text {
                visible: (root.cv.awards || []).length === 0
                text: "No awards in Master Profile yet."
                font.pixelSize: 12
                color: Theme.textMuted
            }

            Repeater {
                model: root.cv.awards || []
                delegate: CollapsibleCard {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    title: modelData.label
                    checkable: true
                    checked: !!modelData.included
                    expanded: !!modelData.included
                    onToggled: function(inc) {
                        var arr = (root.cv.awards || []).slice()
                        arr[index] = Object.assign({}, arr[index], {included: inc})
                        backend.updateCvFromQml({awards: arr})
                    }
                    StudioTextField {
                        Layout.fillWidth: true
                        label: "Title override"
                        text: modelData.title || ""
                        placeholder: modelData.placeholderTitle || ""
                        onEdited: function(t) {
                            var arr = (root.cv.awards || []).slice()
                            arr[index] = Object.assign({}, arr[index], {title: t})
                            backend.updateCvFromQml({awards: arr})
                        }
                    }
                    StudioTextArea {
                        Layout.fillWidth: true
                        label: "Description override"
                        text: modelData.text || ""
                        placeholder: modelData.placeholderText || ""
                        minHeight: 58
                        onEdited: function(t) {
                            var arr = (root.cv.awards || []).slice()
                            arr[index] = Object.assign({}, arr[index], {text: t})
                            backend.updateCvFromQml({awards: arr})
                        }
                    }
                }
            }
        }

        // 10. Technical Skills
        CollapsibleCard {
            Layout.fillWidth: true
            title: "Technical Skills"
            checkable: true
            checked: root.isSectionVisible("skills")
            expanded: root.isSectionVisible("skills")
            onToggled: function(inc) { root.setSectionVisible("skills", inc) }

            Repeater {
                model: root.cv.skills || []
                delegate: ColumnLayout {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    spacing: 6
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        StudioTextField {
                            Layout.fillWidth: true
                            label: "Category"
                            text: modelData.category || ""
                            onEdited: function(t) {
                                var arr = (root.cv.skills || []).slice()
                                arr[index] = Object.assign({}, arr[index], {category: t})
                                backend.updateCvFromQml({skills: arr})
                            }
                        }
                        StudioButton {
                            compact: true
                            variant: "ghost"
                            iconName: "trash"
                            onClicked: {
                                var arr = (root.cv.skills || []).slice()
                                arr.splice(index, 1)
                                backend.updateCvFromQml({skills: arr})
                            }
                        }
                    }
                    TagInput {
                        Layout.fillWidth: true
                        label: (modelData.category || "Skills") + " items"
                        tags: modelData.items || []
                        onTagsEdited: function(newTags) {
                            var arr = (root.cv.skills || []).slice()
                            arr[index] = Object.assign({}, arr[index], {items: newTags})
                            backend.updateCvFromQml({skills: arr})
                        }
                    }
                }
            }

            StudioButton {
                compact: true
                text: "Add skill category"
                iconName: "plus"
                onClicked: {
                    var arr = (root.cv.skills || []).slice()
                    arr.push({category: "Tools", items: []})
                    backend.updateCvFromQml({skills: arr})
                }
            }
        }

        // 11. Languages
        CollapsibleCard {
            Layout.fillWidth: true
            title: "Languages"
            subtitle: (root.cv.languages || []).length + " language(s)"
            checkable: true
            checked: root.isSectionVisible("languages")
            expanded: false
            onToggled: function(inc) { root.setSectionVisible("languages", inc) }

            Repeater {
                model: root.cv.languages || []
                delegate: RowLayout {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    spacing: 6
                    StudioTextField {
                        Layout.fillWidth: true
                        label: "Language"
                        text: modelData.name || ""
                        onEdited: function(t) {
                            var arr = (root.cv.languages || []).slice()
                            arr[index] = Object.assign({}, arr[index], {name: t})
                            backend.updateCvFromQml({languages: arr})
                        }
                    }
                    StudioTextField {
                        Layout.fillWidth: true
                        label: "Level"
                        text: modelData.level || ""
                        placeholder: "Native / C1 / Fluent"
                        onEdited: function(t) {
                            var arr = (root.cv.languages || []).slice()
                            arr[index] = Object.assign({}, arr[index], {level: t})
                            backend.updateCvFromQml({languages: arr})
                        }
                    }
                    StudioButton {
                        compact: true
                        variant: "ghost"
                        iconName: "trash"
                        onClicked: {
                            var arr = (root.cv.languages || []).slice()
                            arr.splice(index, 1)
                            backend.updateCvFromQml({languages: arr})
                        }
                    }
                }
            }

            StudioButton {
                compact: true
                text: "Add language"
                iconName: "plus"
                onClicked: {
                    var arr = (root.cv.languages || []).slice()
                    arr.push({name: "English", level: "Fluent"})
                    backend.updateCvFromQml({languages: arr})
                }
            }
        }

        // 12. Certifications
        CollapsibleCard {
            Layout.fillWidth: true
            title: "Certifications"
            subtitle: (root.cv.certifications || []).length + " item(s)"
            checkable: true
            checked: root.isSectionVisible("certifications")
            expanded: false
            onToggled: function(inc) { root.setSectionVisible("certifications", inc) }

            Text {
                visible: (root.cv.certifications || []).length === 0
                text: "No certifications in Master Profile yet."
                font.pixelSize: 12
                color: Theme.textMuted
            }

            Repeater {
                model: root.cv.certifications || []
                delegate: CollapsibleCard {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    title: modelData.label
                    checkable: true
                    checked: !!modelData.included
                    expanded: !!modelData.included
                    onToggled: function(inc) {
                        var arr = (root.cv.certifications || []).slice()
                        arr[index] = Object.assign({}, arr[index], {included: inc})
                        backend.updateCvFromQml({certifications: arr})
                    }
                    StudioTextField {
                        Layout.fillWidth: true
                        label: "Name override"
                        text: modelData.title || ""
                        placeholder: modelData.placeholderTitle || ""
                        onEdited: function(t) {
                            var arr = (root.cv.certifications || []).slice()
                            arr[index] = Object.assign({}, arr[index], {title: t})
                            backend.updateCvFromQml({certifications: arr})
                        }
                    }
                    StudioTextField {
                        Layout.fillWidth: true
                        label: "Extra note"
                        text: modelData.text || ""
                        onEdited: function(t) {
                            var arr = (root.cv.certifications || []).slice()
                            arr[index] = Object.assign({}, arr[index], {text: t})
                            backend.updateCvFromQml({certifications: arr})
                        }
                    }
                }
            }
        }

        // 13. Conferences & Talks
        CollapsibleCard {
            Layout.fillWidth: true
            title: "Conferences & Talks"
            subtitle: (root.cv.conferences || []).length + " item(s)"
            checkable: true
            checked: root.isSectionVisible("conferences")
            expanded: false
            onToggled: function(inc) { root.setSectionVisible("conferences", inc) }

            Text {
                visible: (root.cv.conferences || []).length === 0
                text: "No conferences in Master Profile yet."
                font.pixelSize: 12
                color: Theme.textMuted
            }

            Repeater {
                model: root.cv.conferences || []
                delegate: CollapsibleCard {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    title: modelData.label
                    checkable: true
                    checked: !!modelData.included
                    expanded: !!modelData.included
                    onToggled: function(inc) {
                        var arr = (root.cv.conferences || []).slice()
                        arr[index] = Object.assign({}, arr[index], {included: inc})
                        backend.updateCvFromQml({conferences: arr})
                    }
                    StudioTextField {
                        Layout.fillWidth: true
                        label: "Event override"
                        text: modelData.title || ""
                        placeholder: modelData.placeholderTitle || ""
                        onEdited: function(t) {
                            var arr = (root.cv.conferences || []).slice()
                            arr[index] = Object.assign({}, arr[index], {title: t})
                            backend.updateCvFromQml({conferences: arr})
                        }
                    }
                    StudioTextField {
                        Layout.fillWidth: true
                        label: "Talk / Poster note"
                        text: modelData.text || ""
                        onEdited: function(t) {
                            var arr = (root.cv.conferences || []).slice()
                            arr[index] = Object.assign({}, arr[index], {text: t})
                            backend.updateCvFromQml({conferences: arr})
                        }
                    }
                }
            }
        }

        // 14. Interests
        CollapsibleCard {
            Layout.fillWidth: true
            title: "Interests"
            checkable: true
            checked: root.isSectionVisible("interests")
            expanded: false
            onToggled: function(inc) { root.setSectionVisible("interests", inc) }

            TagInput {
                Layout.fillWidth: true
                label: "Interests"
                tags: root.cv.interests || []
                onTagsEdited: function(newTags) { backend.updateCvFromQml({interests: newTags}) }
            }
        }
    }
}
