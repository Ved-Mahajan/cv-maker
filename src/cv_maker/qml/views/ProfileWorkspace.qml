import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."
import "../components"

RowLayout {
    id: root
    spacing: 0

    property string currentSection: "personal"
    property int selectedRecordIdx: 0
    readonly property var prof: backend.profileState

    readonly property var navItems: [
        {id: "personal", label: "Personal details"},
        {id: "summary", label: "About Me / Summary"},
        {id: "experience", label: "Work experience"},
        {id: "education", label: "Education"},
        {id: "projects", label: "Projects"},
        {id: "skills", label: "Skills"},
        {id: "languages", label: "Languages"},
        {id: "links", label: "Links"},
        {id: "certifications", label: "Certifications"},
        {id: "publications", label: "Publications"},
        {id: "conferences", label: "Conferences & talks"},
        {id: "awards", label: "Honours & awards"},
        {id: "volunteering", label: "Volunteering"},
        {id: "interests", label: "Interests"},
        {id: "letter", label: "Cover letter defaults"},
        {id: "targets", label: "Targets & Guardrails"},
        {id: "proof_points", label: "Proof Points"},
        {id: "voice_dna", label: "Voice DNA & Rules"}
    ]

    function stagePatch(patch) {
        var copy = Object.assign({}, root.prof, patch)
        backend.stageProfile(copy)
    }

    // Left 18-section Nav Rail
    Rectangle {
        Layout.preferredWidth: 220
        Layout.fillHeight: true
        color: Theme.bgSurface

        Rectangle { anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.right: parent.right; width: 1; color: Theme.borderSubtle }

        ScrollView {
            anchors.fill: parent
            anchors.margins: 10
            clip: true

            Column {
                width: parent.width
                spacing: 3

                Repeater {
                    model: root.navItems
                    delegate: Rectangle {
                        required property var modelData
                        width: parent.width
                        height: 32
                        radius: Theme.rSm
                        color: root.currentSection === modelData.id ? Theme.accentSoft : (navMa.containsMouse ? Theme.bgHover : "transparent")
                        Behavior on color { ColorAnimation { duration: Theme.fast } }

                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left
                            anchors.leftMargin: 10
                            text: modelData.label
                            font.pixelSize: 12
                            font.weight: root.currentSection === modelData.id ? Font.DemiBold : Font.Normal
                            color: root.currentSection === modelData.id ? Theme.accent : Theme.textPrimary
                        }

                        MouseArea {
                            id: navMa
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                root.currentSection = modelData.id
                                root.selectedRecordIdx = 0
                            }
                        }
                    }
                }
            }
        }
    }

    // Right: Section Editor + Sticky Save Bar
    ColumnLayout {
        Layout.fillWidth: true
        Layout.fillHeight: true
        spacing: 0

        ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentWidth: availableWidth
            clip: true

            ColumnLayout {
                width: Math.min(820, parent.width - 32)
                x: 16
                y: 16
                spacing: 12

                // PERSONAL
                ColumnLayout {
                    visible: root.currentSection === "personal"
                    Layout.fillWidth: true
                    spacing: 10
                    Text { text: "Personal details"; font.pixelSize: 18; font.weight: Font.DemiBold; color: Theme.textPrimary }

                    RowLayout {
                        spacing: 12
                        Rectangle {
                            width: 72; height: 72; radius: 36; color: Theme.bgSurface; border.width: 1; border.color: Theme.borderSubtle; clip: true
                            Image {
                                anchors.fill: parent; fillMode: Image.PreserveAspectCrop; cache: false
                                source: root.prof.personal && root.prof.personal.photo ? "image://userfile/photo?rev=" + root.prof.userImgRev : ""
                            }
                        }
                        StudioButton { compact: true; text: "Choose photo…"; onClicked: backend.chooseProfileImage("photo") }
                        StudioButton { compact: true; variant: "ghost"; text: "Remove"; onClicked: backend.clearProfileImage("photo") }
                    }

                    GridLayout {
                        columns: 2; columnSpacing: 12; rowSpacing: 10; Layout.fillWidth: true
                        StudioTextField { Layout.fillWidth: true; label: "First name *"; text: root.prof.personal ? root.prof.personal.first_name : ""; onEdited: function(t) { var p = Object.assign({}, root.prof.personal, {first_name: t}); root.stagePatch({personal: p}) } }
                        StudioTextField { Layout.fillWidth: true; label: "Last name *"; text: root.prof.personal ? root.prof.personal.last_name : ""; onEdited: function(t) { var p = Object.assign({}, root.prof.personal, {last_name: t}); root.stagePatch({personal: p}) } }
                        StudioTextField { Layout.fillWidth: true; Layout.columnSpan: 2; label: "Professional title *"; text: root.prof.personal ? root.prof.personal.headline : ""; onEdited: function(t) { var p = Object.assign({}, root.prof.personal, {headline: t}); root.stagePatch({personal: p}) } }
                        StudioTextField { Layout.fillWidth: true; label: "Email *"; text: root.prof.personal ? root.prof.personal.email : ""; onEdited: function(t) { var p = Object.assign({}, root.prof.personal, {email: t}); root.stagePatch({personal: p}) } }
                        StudioTextField { Layout.fillWidth: true; label: "Phone"; text: root.prof.personal ? root.prof.personal.phone : ""; onEdited: function(t) { var p = Object.assign({}, root.prof.personal, {phone: t}); root.stagePatch({personal: p}) } }
                        StudioTextField { Layout.fillWidth: true; label: "City *"; text: root.prof.personal ? root.prof.personal.city : ""; onEdited: function(t) { var p = Object.assign({}, root.prof.personal, {city: t}); root.stagePatch({personal: p}) } }
                        StudioTextField { Layout.fillWidth: true; label: "Country"; text: root.prof.personal ? root.prof.personal.country : ""; onEdited: function(t) { var p = Object.assign({}, root.prof.personal, {country: t}); root.stagePatch({personal: p}) } }
                    }
                }

                // SUMMARY / ABOUT ME
                ColumnLayout {
                    visible: root.currentSection === "summary"
                    Layout.fillWidth: true
                    spacing: 10
                    Text { text: "About Me / Profile summary"; font.pixelSize: 18; font.weight: Font.DemiBold; color: Theme.textPrimary }
                    StudioTextArea {
                        Layout.fillWidth: true; minHeight: 140
                        label: "About Me"
                        aiContext: "Master Profile About Me"
                        text: root.prof.summary || ""
                        placeholder: "2–4 sentences about your background and strengths…"
                        onEdited: function(t) { root.stagePatch({summary: t}) }
                    }
                }

                // EXPERIENCE (Master-Detail)
                ColumnLayout {
                    visible: root.currentSection === "experience"
                    Layout.fillWidth: true
                    spacing: 10
                    RowLayout {
                        Layout.fillWidth: true
                        Text { Layout.fillWidth: true; text: "Work experience"; font.pixelSize: 18; font.weight: Font.DemiBold; color: Theme.textPrimary }
                        StudioButton {
                            compact: true; text: "Add position"; iconName: "plus"
                            onClicked: {
                                var arr = (root.prof.experience || []).slice()
                                arr.push({title: "", employer: "", start: "2024-01", bullets: [], technologies: [], priority: 2})
                                root.stagePatch({experience: arr})
                                root.selectedRecordIdx = arr.length - 1
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true; spacing: 8
                        Repeater {
                            model: root.prof.experience || []
                            delegate: StudioButton {
                                required property var modelData
                                required property int index
                                compact: true
                                variant: root.selectedRecordIdx === index ? "primary" : "secondary"
                                text: (modelData.title || "New") + (modelData.employer ? " · " + modelData.employer : "")
                                onClicked: root.selectedRecordIdx = index
                            }
                        }
                    }

                    Rectangle {
                        id: expCard
                        visible: (root.prof.experience || []).length > 0 && root.selectedRecordIdx < (root.prof.experience || []).length
                        Layout.fillWidth: true
                        implicitHeight: expForm.implicitHeight + 24
                        radius: Theme.rLg; color: Theme.bgSurface; border.width: 1; border.color: Theme.borderSubtle

                        property var cur: (root.prof.experience || [])[root.selectedRecordIdx] || {}

                        ColumnLayout {
                            id: expForm; anchors.fill: parent; anchors.margins: 12; spacing: 10
                            GridLayout {
                                columns: 2; columnSpacing: 10; rowSpacing: 8; Layout.fillWidth: true
                                StudioTextField { Layout.fillWidth: true; label: "Job title *"; text: expCard.cur.title || ""; onEdited: function(t) { var a = root.prof.experience.slice(); a[root.selectedRecordIdx] = Object.assign({}, a[root.selectedRecordIdx], {title: t}); root.stagePatch({experience: a}) } }
                                StudioTextField { Layout.fillWidth: true; label: "Employer *"; text: expCard.cur.employer || ""; onEdited: function(t) { var a = root.prof.experience.slice(); a[root.selectedRecordIdx] = Object.assign({}, a[root.selectedRecordIdx], {employer: t}); root.stagePatch({experience: a}) } }
                                MonthYearPicker { label: "Start *"; value: expCard.cur.start || ""; onEdited: function(v) { var a = root.prof.experience.slice(); a[root.selectedRecordIdx] = Object.assign({}, a[root.selectedRecordIdx], {start: v}); root.stagePatch({experience: a}) } }
                                MonthYearPicker { label: "End"; value: expCard.cur.end || ""; onEdited: function(v) { var a = root.prof.experience.slice(); a[root.selectedRecordIdx] = Object.assign({}, a[root.selectedRecordIdx], {end: v}); root.stagePatch({experience: a}) } }
                            }
                            BulletListEditor {
                                Layout.fillWidth: true
                                bullets: expCard.cur.bullets || []
                                onChanged: function(b) { var a = root.prof.experience.slice(); a[root.selectedRecordIdx] = Object.assign({}, a[root.selectedRecordIdx], {bullets: b}); root.stagePatch({experience: a}) }
                            }
                            TagInput {
                                Layout.fillWidth: true; label: "Technologies"
                                tags: expCard.cur.technologies || []
                                onTagsEdited: function(t) { var a = root.prof.experience.slice(); a[root.selectedRecordIdx] = Object.assign({}, a[root.selectedRecordIdx], {technologies: t}); root.stagePatch({experience: a}) }
                            }
                        }
                    }
                }

                // TARGETS & GUARDRAILS (career-ops Pillar 2/8)
                ColumnLayout {
                    visible: root.currentSection === "targets"
                    Layout.fillWidth: true; spacing: 10
                    Text { text: "Targets, Work Auth & Guardrails"; font.pixelSize: 18; font.weight: Font.DemiBold; color: Theme.textPrimary }
                    TagInput {
                        Layout.fillWidth: true; label: "Countries where you already hold work authorization"
                        tags: root.prof.targets ? root.prof.targets.authorized_in : []
                        onTagsEdited: function(t) { var tg = Object.assign({}, root.prof.targets, {authorized_in: t}); root.stagePatch({targets: tg}) }
                    }
                    TagInput {
                        Layout.fillWidth: true; label: "Company blacklist (Evaluator blocks these before calling AI)"
                        tags: root.prof.targets ? root.prof.targets.company_blacklist : []
                        onTagsEdited: function(t) { var tg = Object.assign({}, root.prof.targets, {company_blacklist: t}); root.stagePatch({targets: tg}) }
                    }
                    TagInput {
                        Layout.fillWidth: true; label: "Dealbreakers"
                        tags: root.prof.targets ? root.prof.targets.dealbreakers : []
                        onTagsEdited: function(t) { var tg = Object.assign({}, root.prof.targets, {dealbreakers: t}); root.stagePatch({targets: tg}) }
                    }
                    StudioTextField {
                        Layout.fillWidth: true; label: "Target compensation"
                        text: root.prof.targets ? root.prof.targets.target_salary : ""
                        placeholder: "e.g. 90,000 EUR"
                        onEdited: function(t) { var tg = Object.assign({}, root.prof.targets, {target_salary: t}); root.stagePatch({targets: tg}) }
                    }
                }

                // PROOF POINTS (article-digest)
                ColumnLayout {
                    visible: root.currentSection === "proof_points"
                    Layout.fillWidth: true; spacing: 10
                    RowLayout {
                        Layout.fillWidth: true
                        Text { Layout.fillWidth: true; text: "Proof Points (Verified Deep Metrics)"; font.pixelSize: 18; font.weight: Font.DemiBold; color: Theme.textPrimary }
                        StudioButton {
                            compact: true; text: "Add proof point"; iconName: "plus"
                            onClicked: {
                                var arr = (root.prof.proof_points || []).slice()
                                arr.push({title: "Case study / project", url: "", metrics_and_facts: ""})
                                root.stagePatch({proof_points: arr})
                            }
                        }
                    }
                    Repeater {
                        model: root.prof.proof_points || []
                        delegate: CollapsibleCard {
                            required property var modelData
                            required property int index
                            Layout.fillWidth: true
                            title: modelData.title || "Proof point"
                            StudioTextField { Layout.fillWidth: true; label: "Title"; text: modelData.title || ""; onEdited: function(t) { var a = root.prof.proof_points.slice(); a[index] = Object.assign({}, a[index], {title: t}); root.stagePatch({proof_points: a}) } }
                            StudioTextArea { Layout.fillWidth: true; label: "Verified facts & metrics"; text: modelData.metrics_and_facts || ""; onEdited: function(t) { var a = root.prof.proof_points.slice(); a[index] = Object.assign({}, a[index], {metrics_and_facts: t}); root.stagePatch({proof_points: a}) } }
                        }
                    }
                }

                // VOICE DNA & HOUSE RULES
                ColumnLayout {
                    visible: root.currentSection === "voice_dna"
                    Layout.fillWidth: true; spacing: 10
                    RowLayout {
                        Layout.fillWidth: true
                        Text { Layout.fillWidth: true; text: "Voice DNA & Persistent House Rules"; font.pixelSize: 18; font.weight: Font.DemiBold; color: Theme.textPrimary }
                        StudioButton { compact: true; text: "Extract from Sample Letters"; iconName: "sparkles"; onClicked: backend.extractVoiceDna() }
                    }
                    StudioTextArea {
                        Layout.fillWidth: true; label: "Tone & cadence notes"
                        text: root.prof.voice_dna ? root.prof.voice_dna.tone_notes : ""
                        onEdited: function(t) { var v = Object.assign({}, root.prof.voice_dna, {tone_notes: t}); root.stagePatch({voice_dna: v}) }
                    }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 6
                        StudioTextField { id: newRule; Layout.fillWidth: true; placeholder: "Add house rule (e.g. Never reorder Education)…" }
                        StudioButton { compact: true; text: "Add rule"; onClicked: { backend.addHouseRule(newRule.text); newRule.text = "" } }
                    }
                    Repeater {
                        model: (root.prof.voice_dna && root.prof.voice_dna.house_rules) ? root.prof.voice_dna.house_rules : []
                        delegate: RowLayout {
                            required property string modelData
                            required property int index
                            Layout.fillWidth: true
                            Text { Layout.fillWidth: true; text: "• " + modelData; font.pixelSize: 12; color: Theme.textPrimary }
                            StudioButton { compact: true; variant: "ghost"; iconName: "trash"; onClicked: backend.removeHouseRule(index) }
                        }
                    }
                }

                // EDUCATION
                ColumnLayout {
                    visible: root.currentSection === "education"
                    Layout.fillWidth: true; spacing: 10
                    RowLayout {
                        Layout.fillWidth: true
                        Text { Layout.fillWidth: true; text: "Education"; font.pixelSize: 18; font.weight: Font.DemiBold; color: Theme.textPrimary }
                        StudioButton {
                            compact: true; text: "Add education"; iconName: "plus"
                            onClicked: {
                                var a = (root.prof.education || []).slice()
                                a.push({degree: "", institution: "", start: "2020-10", bullets: [], priority: 2})
                                root.stagePatch({education: a})
                            }
                        }
                    }
                    Repeater {
                        model: root.prof.education || []
                        delegate: CollapsibleCard {
                            required property var modelData
                            required property int index
                            Layout.fillWidth: true
                            title: (modelData.degree || "New Degree") + (modelData.institution ? " — " + modelData.institution : "")
                            GridLayout {
                                columns: 2; columnSpacing: 10; rowSpacing: 8; Layout.fillWidth: true
                                StudioTextField { Layout.fillWidth: true; label: "Degree *"; text: modelData.degree || ""; onEdited: function(t) { var a = root.prof.education.slice(); a[index] = Object.assign({}, a[index], {degree: t}); root.stagePatch({education: a}) } }
                                StudioTextField { Layout.fillWidth: true; label: "Institution *"; text: modelData.institution || ""; onEdited: function(t) { var a = root.prof.education.slice(); a[index] = Object.assign({}, a[index], {institution: t}); root.stagePatch({education: a}) } }
                                MonthYearPicker { label: "Start *"; value: modelData.start || ""; onEdited: function(v) { var a = root.prof.education.slice(); a[index] = Object.assign({}, a[index], {start: v}); root.stagePatch({education: a}) } }
                                MonthYearPicker { label: "End"; value: modelData.end || ""; onEdited: function(v) { var a = root.prof.education.slice(); a[index] = Object.assign({}, a[index], {end: v}); root.stagePatch({education: a}) } }
                                StudioTextField { Layout.fillWidth: true; label: "Grade"; text: modelData.grade || ""; onEdited: function(t) { var a = root.prof.education.slice(); a[index] = Object.assign({}, a[index], {grade: t}); root.stagePatch({education: a}) } }
                                StudioTextField { Layout.fillWidth: true; label: "Thesis"; text: modelData.thesis || ""; onEdited: function(t) { var a = root.prof.education.slice(); a[index] = Object.assign({}, a[index], {thesis: t}); root.stagePatch({education: a}) } }
                            }
                            BulletListEditor {
                                Layout.fillWidth: true
                                bullets: modelData.bullets || []
                                onChanged: function(b) { var a = root.prof.education.slice(); a[index] = Object.assign({}, a[index], {bullets: b}); root.stagePatch({education: a}) }
                            }
                            StudioButton { compact: true; variant: "danger"; text: "Remove"; iconName: "trash"; onClicked: { var a = root.prof.education.slice(); a.splice(index, 1); root.stagePatch({education: a}) } }
                        }
                    }
                }

                // PROJECTS
                ColumnLayout {
                    visible: root.currentSection === "projects"
                    Layout.fillWidth: true; spacing: 10
                    RowLayout {
                        Layout.fillWidth: true
                        Text { Layout.fillWidth: true; text: "Projects"; font.pixelSize: 18; font.weight: Font.DemiBold; color: Theme.textPrimary }
                        StudioButton {
                            compact: true; text: "Add project"; iconName: "plus"
                            onClicked: {
                                var a = (root.prof.projects || []).slice()
                                a.push({name: "", organisation: "", start: "2024-01", bullets: [], technologies: [], priority: 2})
                                root.stagePatch({projects: a})
                            }
                        }
                    }
                    Repeater {
                        model: root.prof.projects || []
                        delegate: CollapsibleCard {
                            required property var modelData
                            required property int index
                            Layout.fillWidth: true
                            title: modelData.name || "New Project"
                            GridLayout {
                                columns: 2; columnSpacing: 10; rowSpacing: 8; Layout.fillWidth: true
                                StudioTextField { Layout.fillWidth: true; label: "Name"; text: modelData.name || ""; onEdited: function(t) { var a = root.prof.projects.slice(); a[index] = Object.assign({}, a[index], {name: t}); root.stagePatch({projects: a}) } }
                                StudioTextField { Layout.fillWidth: true; label: "Organisation"; text: modelData.organisation || ""; onEdited: function(t) { var a = root.prof.projects.slice(); a[index] = Object.assign({}, a[index], {organisation: t}); root.stagePatch({projects: a}) } }
                            }
                            BulletListEditor {
                                Layout.fillWidth: true
                                bullets: modelData.bullets || []
                                onChanged: function(b) { var a = root.prof.projects.slice(); a[index] = Object.assign({}, a[index], {bullets: b}); root.stagePatch({projects: a}) }
                            }
                            StudioButton { compact: true; variant: "danger"; text: "Remove"; iconName: "trash"; onClicked: { var a = root.prof.projects.slice(); a.splice(index, 1); root.stagePatch({projects: a}) } }
                        }
                    }
                }

                // SKILLS
                ColumnLayout {
                    visible: root.currentSection === "skills"
                    Layout.fillWidth: true; spacing: 10
                    RowLayout {
                        Layout.fillWidth: true
                        Text { Layout.fillWidth: true; text: "Skills"; font.pixelSize: 18; font.weight: Font.DemiBold; color: Theme.textPrimary }
                        StudioButton {
                            compact: true; text: "Add category"; iconName: "plus"
                            onClicked: {
                                var a = (root.prof.skills || []).slice()
                                a.push({name: "New Category", skills: []})
                                root.stagePatch({skills: a})
                            }
                        }
                    }
                    Repeater {
                        model: root.prof.skills || []
                        delegate: CollapsibleCard {
                            required property var modelData
                            required property int index
                            Layout.fillWidth: true
                            title: modelData.name || "Category"
                            RowLayout {
                                Layout.fillWidth: true
                                StudioTextField { Layout.fillWidth: true; label: "Category name"; text: modelData.name || ""; onEdited: function(t) { var a = root.prof.skills.slice(); a[index] = Object.assign({}, a[index], {name: t}); root.stagePatch({skills: a}) } }
                                StudioButton { compact: true; variant: "ghost"; iconName: "trash"; onClicked: { var a = root.prof.skills.slice(); a.splice(index, 1); root.stagePatch({skills: a}) } }
                            }
                            TagInput {
                                Layout.fillWidth: true; label: "Skills"
                                tags: modelData.skills || []
                                onTagsEdited: function(t) { var a = root.prof.skills.slice(); a[index] = Object.assign({}, a[index], {skills: t}); root.stagePatch({skills: a}) }
                            }
                        }
                    }
                }

                // LANGUAGES
                ColumnLayout {
                    visible: root.currentSection === "languages"
                    Layout.fillWidth: true; spacing: 10
                    RowLayout {
                        Layout.fillWidth: true
                        Text { Layout.fillWidth: true; text: "Languages"; font.pixelSize: 18; font.weight: Font.DemiBold; color: Theme.textPrimary }
                        StudioButton {
                            compact: true; text: "Add language"; iconName: "plus"
                            onClicked: {
                                var a = (root.prof.languages || []).slice()
                                a.push({name: "English", level: "Fluent"})
                                root.stagePatch({languages: a})
                            }
                        }
                    }
                    Repeater {
                        model: root.prof.languages || []
                        delegate: RowLayout {
                            required property var modelData
                            required property int index
                            Layout.fillWidth: true; spacing: 8
                            StudioTextField { Layout.fillWidth: true; label: "Language"; text: modelData.name || ""; onEdited: function(t) { var a = root.prof.languages.slice(); a[index] = Object.assign({}, a[index], {name: t}); root.stagePatch({languages: a}) } }
                            StudioTextField { Layout.fillWidth: true; label: "Level *"; text: modelData.level || ""; onEdited: function(t) { var a = root.prof.languages.slice(); a[index] = Object.assign({}, a[index], {level: t}); root.stagePatch({languages: a}) } }
                            StudioButton { compact: true; variant: "ghost"; iconName: "trash"; onClicked: { var a = root.prof.languages.slice(); a.splice(index, 1); root.stagePatch({languages: a}) } }
                        }
                    }
                }

                // LINKS
                ColumnLayout {
                    visible: root.currentSection === "links"
                    Layout.fillWidth: true; spacing: 10
                    RowLayout {
                        Layout.fillWidth: true
                        Text { Layout.fillWidth: true; text: "Links"; font.pixelSize: 18; font.weight: Font.DemiBold; color: Theme.textPrimary }
                        StudioButton {
                            compact: true; text: "Add link"; iconName: "plus"
                            onClicked: {
                                var a = (root.prof.links || []).slice()
                                a.push({label: "LinkedIn", url: "https://"})
                                root.stagePatch({links: a})
                            }
                        }
                    }
                    Repeater {
                        model: root.prof.links || []
                        delegate: RowLayout {
                            required property var modelData
                            required property int index
                            Layout.fillWidth: true; spacing: 8
                            StudioTextField { Layout.fillWidth: true; label: "Label"; text: modelData.label || ""; onEdited: function(t) { var a = root.prof.links.slice(); a[index] = Object.assign({}, a[index], {label: t}); root.stagePatch({links: a}) } }
                            StudioTextField { Layout.fillWidth: true; aiEnabled: false; label: "URL"; text: modelData.url || ""; onEdited: function(t) { var a = root.prof.links.slice(); a[index] = Object.assign({}, a[index], {url: t}); root.stagePatch({links: a}) } }
                            StudioButton { compact: true; variant: "ghost"; iconName: "trash"; onClicked: { var a = root.prof.links.slice(); a.splice(index, 1); root.stagePatch({links: a}) } }
                        }
                    }
                }

                // CERTIFICATIONS
                ColumnLayout {
                    visible: root.currentSection === "certifications"
                    Layout.fillWidth: true; spacing: 10
                    RowLayout {
                        Layout.fillWidth: true
                        Text { Layout.fillWidth: true; text: "Certifications"; font.pixelSize: 18; font.weight: Font.DemiBold; color: Theme.textPrimary }
                        StudioButton {
                            compact: true; text: "Add certification"; iconName: "plus"
                            onClicked: {
                                var a = (root.prof.certifications || []).slice()
                                a.push({name: "", issuer: "", date: ""})
                                root.stagePatch({certifications: a})
                            }
                        }
                    }
                    Repeater {
                        model: root.prof.certifications || []
                        delegate: CollapsibleCard {
                            required property var modelData
                            required property int index
                            Layout.fillWidth: true
                            title: modelData.name || "New Certification"
                            GridLayout {
                                columns: 2; columnSpacing: 10; rowSpacing: 8; Layout.fillWidth: true
                                StudioTextField { Layout.fillWidth: true; label: "Name"; text: modelData.name || ""; onEdited: function(t) { var a = root.prof.certifications.slice(); a[index] = Object.assign({}, a[index], {name: t}); root.stagePatch({certifications: a}) } }
                                StudioTextField { Layout.fillWidth: true; label: "Issuer"; text: modelData.issuer || ""; onEdited: function(t) { var a = root.prof.certifications.slice(); a[index] = Object.assign({}, a[index], {issuer: t}); root.stagePatch({certifications: a}) } }
                                MonthYearPicker { label: "Date"; value: modelData.date || ""; onEdited: function(v) { var a = root.prof.certifications.slice(); a[index] = Object.assign({}, a[index], {date: v}); root.stagePatch({certifications: a}) } }
                            }
                            StudioButton { compact: true; variant: "danger"; text: "Remove"; iconName: "trash"; onClicked: { var a = root.prof.certifications.slice(); a.splice(index, 1); root.stagePatch({certifications: a}) } }
                        }
                    }
                }

                // PUBLICATIONS
                ColumnLayout {
                    visible: root.currentSection === "publications"
                    Layout.fillWidth: true; spacing: 10
                    RowLayout {
                        Layout.fillWidth: true
                        Text { Layout.fillWidth: true; text: "Publications"; font.pixelSize: 18; font.weight: Font.DemiBold; color: Theme.textPrimary }
                        StudioButton {
                            compact: true; text: "Add publication"; iconName: "plus"
                            onClicked: {
                                var a = (root.prof.publications || []).slice()
                                a.push({title: "", venue: "", date: "", url: "", role: ""})
                                root.stagePatch({publications: a})
                            }
                        }
                    }
                    Repeater {
                        model: root.prof.publications || []
                        delegate: CollapsibleCard {
                            required property var modelData
                            required property int index
                            Layout.fillWidth: true
                            title: modelData.title || "New Publication"
                            GridLayout {
                                columns: 2; columnSpacing: 10; rowSpacing: 8; Layout.fillWidth: true
                                StudioTextField { Layout.fillWidth: true; Layout.columnSpan: 2; label: "Title"; text: modelData.title || ""; onEdited: function(t) { var a = root.prof.publications.slice(); a[index] = Object.assign({}, a[index], {title: t}); root.stagePatch({publications: a}) } }
                                StudioTextField { Layout.fillWidth: true; label: "Venue / Journal"; text: modelData.venue || ""; onEdited: function(t) { var a = root.prof.publications.slice(); a[index] = Object.assign({}, a[index], {venue: t}); root.stagePatch({publications: a}) } }
                                StudioTextField { Layout.fillWidth: true; label: "Role / Authors"; text: modelData.role || ""; onEdited: function(t) { var a = root.prof.publications.slice(); a[index] = Object.assign({}, a[index], {role: t}); root.stagePatch({publications: a}) } }
                                MonthYearPicker { label: "Date"; value: modelData.date || ""; onEdited: function(v) { var a = root.prof.publications.slice(); a[index] = Object.assign({}, a[index], {date: v}); root.stagePatch({publications: a}) } }
                                StudioTextField { Layout.fillWidth: true; aiEnabled: false; label: "URL"; text: modelData.url || ""; onEdited: function(t) { var a = root.prof.publications.slice(); a[index] = Object.assign({}, a[index], {url: t}); root.stagePatch({publications: a}) } }
                            }
                            StudioButton { compact: true; variant: "danger"; text: "Remove"; iconName: "trash"; onClicked: { var a = root.prof.publications.slice(); a.splice(index, 1); root.stagePatch({publications: a}) } }
                        }
                    }
                }

                // CONFERENCES
                ColumnLayout {
                    visible: root.currentSection === "conferences"
                    Layout.fillWidth: true; spacing: 10
                    RowLayout {
                        Layout.fillWidth: true
                        Text { Layout.fillWidth: true; text: "Conferences & talks"; font.pixelSize: 18; font.weight: Font.DemiBold; color: Theme.textPrimary }
                        StudioButton {
                            compact: true; text: "Add conference"; iconName: "plus"
                            onClicked: {
                                var a = (root.prof.conferences || []).slice()
                                a.push({event: "", location: "", date: "", kind: "Talk", title: ""})
                                root.stagePatch({conferences: a})
                            }
                        }
                    }
                    Repeater {
                        model: root.prof.conferences || []
                        delegate: CollapsibleCard {
                            required property var modelData
                            required property int index
                            Layout.fillWidth: true
                            title: modelData.event || "New Conference"
                            GridLayout {
                                columns: 2; columnSpacing: 10; rowSpacing: 8; Layout.fillWidth: true
                                StudioTextField { Layout.fillWidth: true; label: "Event"; text: modelData.event || ""; onEdited: function(t) { var a = root.prof.conferences.slice(); a[index] = Object.assign({}, a[index], {event: t}); root.stagePatch({conferences: a}) } }
                                StudioTextField { Layout.fillWidth: true; label: "Location"; text: modelData.location || ""; onEdited: function(t) { var a = root.prof.conferences.slice(); a[index] = Object.assign({}, a[index], {location: t}); root.stagePatch({conferences: a}) } }
                                StudioTextField { Layout.fillWidth: true; label: "Kind (Talk / Poster)"; text: modelData.kind || ""; onEdited: function(t) { var a = root.prof.conferences.slice(); a[index] = Object.assign({}, a[index], {kind: t}); root.stagePatch({conferences: a}) } }
                                StudioTextField { Layout.fillWidth: true; label: "Talk Title"; text: modelData.title || ""; onEdited: function(t) { var a = root.prof.conferences.slice(); a[index] = Object.assign({}, a[index], {title: t}); root.stagePatch({conferences: a}) } }
                            }
                            StudioButton { compact: true; variant: "danger"; text: "Remove"; iconName: "trash"; onClicked: { var a = root.prof.conferences.slice(); a.splice(index, 1); root.stagePatch({conferences: a}) } }
                        }
                    }
                }

                // AWARDS
                ColumnLayout {
                    visible: root.currentSection === "awards"
                    Layout.fillWidth: true; spacing: 10
                    RowLayout {
                        Layout.fillWidth: true
                        Text { Layout.fillWidth: true; text: "Honours & awards"; font.pixelSize: 18; font.weight: Font.DemiBold; color: Theme.textPrimary }
                        StudioButton {
                            compact: true; text: "Add award"; iconName: "plus"
                            onClicked: {
                                var a = (root.prof.awards || []).slice()
                                a.push({title: "", issuer: "", date: "", description: ""})
                                root.stagePatch({awards: a})
                            }
                        }
                    }
                    Repeater {
                        model: root.prof.awards || []
                        delegate: CollapsibleCard {
                            required property var modelData
                            required property int index
                            Layout.fillWidth: true
                            title: modelData.title || "New Award"
                            GridLayout {
                                columns: 2; columnSpacing: 10; rowSpacing: 8; Layout.fillWidth: true
                                StudioTextField { Layout.fillWidth: true; label: "Title"; text: modelData.title || ""; onEdited: function(t) { var a = root.prof.awards.slice(); a[index] = Object.assign({}, a[index], {title: t}); root.stagePatch({awards: a}) } }
                                StudioTextField { Layout.fillWidth: true; label: "Issuer"; text: modelData.issuer || ""; onEdited: function(t) { var a = root.prof.awards.slice(); a[index] = Object.assign({}, a[index], {issuer: t}); root.stagePatch({awards: a}) } }
                            }
                            StudioTextArea { Layout.fillWidth: true; label: "Description"; text: modelData.description || ""; minHeight: 56; onEdited: function(t) { var a = root.prof.awards.slice(); a[index] = Object.assign({}, a[index], {description: t}); root.stagePatch({awards: a}) } }
                            StudioButton { compact: true; variant: "danger"; text: "Remove"; iconName: "trash"; onClicked: { var a = root.prof.awards.slice(); a.splice(index, 1); root.stagePatch({awards: a}) } }
                        }
                    }
                }

                // VOLUNTEERING
                ColumnLayout {
                    visible: root.currentSection === "volunteering"
                    Layout.fillWidth: true; spacing: 10
                    RowLayout {
                        Layout.fillWidth: true
                        Text { Layout.fillWidth: true; text: "Volunteering"; font.pixelSize: 18; font.weight: Font.DemiBold; color: Theme.textPrimary }
                        StudioButton {
                            compact: true; text: "Add volunteering"; iconName: "plus"
                            onClicked: {
                                var a = (root.prof.volunteering || []).slice()
                                a.push({role: "", organisation: "", start: "2023-01", bullets: []})
                                root.stagePatch({volunteering: a})
                            }
                        }
                    }
                    Repeater {
                        model: root.prof.volunteering || []
                        delegate: CollapsibleCard {
                            required property var modelData
                            required property int index
                            Layout.fillWidth: true
                            title: (modelData.role || "New Role") + (modelData.organisation ? " — " + modelData.organisation : "")
                            GridLayout {
                                columns: 2; columnSpacing: 10; rowSpacing: 8; Layout.fillWidth: true
                                StudioTextField { Layout.fillWidth: true; label: "Role"; text: modelData.role || ""; onEdited: function(t) { var a = root.prof.volunteering.slice(); a[index] = Object.assign({}, a[index], {role: t}); root.stagePatch({volunteering: a}) } }
                                StudioTextField { Layout.fillWidth: true; label: "Organisation"; text: modelData.organisation || ""; onEdited: function(t) { var a = root.prof.volunteering.slice(); a[index] = Object.assign({}, a[index], {organisation: t}); root.stagePatch({volunteering: a}) } }
                            }
                            BulletListEditor {
                                Layout.fillWidth: true
                                bullets: modelData.bullets || []
                                onChanged: function(b) { var a = root.prof.volunteering.slice(); a[index] = Object.assign({}, a[index], {bullets: b}); root.stagePatch({volunteering: a}) }
                            }
                            StudioButton { compact: true; variant: "danger"; text: "Remove"; iconName: "trash"; onClicked: { var a = root.prof.volunteering.slice(); a.splice(index, 1); root.stagePatch({volunteering: a}) } }
                        }
                    }
                }

                // INTERESTS
                ColumnLayout {
                    visible: root.currentSection === "interests"
                    Layout.fillWidth: true; spacing: 10
                    Text { text: "Interests"; font.pixelSize: 18; font.weight: Font.DemiBold; color: Theme.textPrimary }
                    TagInput {
                        Layout.fillWidth: true; label: "Interests"
                        tags: root.prof.interests || []
                        onTagsEdited: function(t) { root.stagePatch({interests: t}) }
                    }
                }

                // COVER LETTER DEFAULTS
                ColumnLayout {
                    visible: root.currentSection === "letter"
                    Layout.fillWidth: true; spacing: 10
                    Text { text: "Cover letter defaults"; font.pixelSize: 18; font.weight: Font.DemiBold; color: Theme.textPrimary }
                    StudioTextField { Layout.fillWidth: true; label: "Default salary expectation"; text: root.prof.letter ? root.prof.letter.salary : ""; onEdited: function(t) { var l = Object.assign({}, root.prof.letter, {salary: t}); root.stagePatch({letter: l}) } }
                    StudioTextField { Layout.fillWidth: true; label: "Default earliest start / notice"; text: root.prof.letter ? root.prof.letter.start_date : ""; onEdited: function(t) { var l = Object.assign({}, root.prof.letter, {start_date: t}); root.stagePatch({letter: l}) } }
                    StudioTextField { Layout.fillWidth: true; label: "Relocation note"; text: root.prof.letter ? root.prof.letter.relocation : ""; onEdited: function(t) { var l = Object.assign({}, root.prof.letter, {relocation: t}); root.stagePatch({letter: l}) } }
                }
            }
        }

        // Sticky Bottom Action Bar
        Rectangle {
            Layout.fillWidth: true
            height: 54
            color: Theme.bgSurface

            Rectangle { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: 1; color: Theme.borderSubtle }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 16
                anchors.rightMargin: 16
                spacing: 8

                Text {
                    Layout.fillWidth: true
                    text: root.prof.dirty ? "Unsaved profile changes" : "Profile synced"
                    font.pixelSize: 12
                    color: root.prof.dirty ? Theme.warning : Theme.textMuted
                }

                StudioButton { compact: true; text: "Backup .zip"; iconName: "download"; onClicked: backend.exportBackupZip() }
                StudioButton { compact: true; text: "Restore .zip"; iconName: "upload"; onClicked: backend.importBackupZip() }
                StudioButton { compact: true; text: "Import PDF…"; onClicked: backend.importProfilePdf() }
                StudioButton { compact: true; variant: "primary"; text: "Save Profile"; iconName: "check"; onClicked: backend.saveProfile() }
            }
        }
    }
}
