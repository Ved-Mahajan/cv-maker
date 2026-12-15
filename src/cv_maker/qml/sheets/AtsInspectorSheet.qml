import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."
import "../components"

ModalSheet {
    id: root
    title: "Zero-LLM ATS Parseability Inspector"
    open: backend.activeSheet === "ats"
    maxWidth: 620
    maxHeight: 540
    onClosed: backend.closeSheet()

    readonly property var ats: backend.atsSummary

    RowLayout {
        Layout.fillWidth: true; spacing: 14
        Rectangle {
            width: 64; height: 64; radius: 32
            color: (root.ats.score || 0) >= 85 ? Theme.successBg : Theme.warningBg
            Text {
                anchors.centerIn: parent
                text: (root.ats.score || 0) + " " + (root.ats.grade || "")
                font.pixelSize: 16; font.weight: Font.Bold
                color: (root.ats.score || 0) >= 85 ? Theme.success : Theme.warning
            }
        }
        Column {
            Layout.fillWidth: true; spacing: 3
            Text { text: "Deterministic PDF Text-Layer Audit"; font.pixelSize: 14; font.weight: Font.DemiBold; color: Theme.textPrimary }
            Text { text: (root.ats.charCount || 0) + " selectable characters extracted via pypdf."; font.pixelSize: 12; color: Theme.textSecondary }
        }
    }

    ScrollView {
        Layout.fillWidth: true; Layout.fillHeight: true; clip: true
        ColumnLayout {
            width: parent.width; spacing: 8

            Repeater {
                model: root.ats.issues || []
                delegate: Rectangle {
                    required property var modelData
                    Layout.fillWidth: true; implicitHeight: issTxt.implicitHeight + 14; radius: Theme.rMd
                    color: modelData.severity === "critical" ? Theme.dangerBg : Theme.bgApp
                    border.width: 1; border.color: Theme.borderSubtle
                    Text {
                        id: issTxt; anchors.fill: parent; anchors.margins: 7
                        text: "[" + modelData.severity.toUpperCase() + "] (-" + modelData.deduction + ") " + modelData.message
                        font.pixelSize: 12; color: Theme.textPrimary; wrapMode: Text.Wrap
                    }
                }
            }

            Repeater {
                model: root.ats.lints || []
                delegate: Rectangle {
                    required property var modelData
                    Layout.fillWidth: true; implicitHeight: lnTxt.implicitHeight + 14; radius: Theme.rMd
                    color: Theme.warningBg; border.width: 1; border.color: Theme.warning
                    Text {
                        id: lnTxt; anchors.fill: parent; anchors.margins: 7
                        text: "Payload lint (" + modelData.code + "): " + modelData.message
                        font.pixelSize: 12; color: Theme.textPrimary; wrapMode: Text.Wrap
                    }
                }
            }

            Rectangle {
                visible: !!root.ats.keywordCoverage
                Layout.fillWidth: true; implicitHeight: kwCol.implicitHeight + 16; radius: Theme.rMd
                color: Theme.bgApp; border.width: 1; border.color: Theme.borderSubtle
                ColumnLayout {
                    id: kwCol; anchors.fill: parent; anchors.margins: 8; spacing: 4
                    Text {
                        text: root.ats.keywordCoverage ? "JD Keyword Coverage: " + root.ats.keywordCoverage.coveragePct + "%" : ""
                        font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.textPrimary
                    }
                    Text {
                        Layout.fillWidth: true
                        text: root.ats.keywordCoverage && root.ats.keywordCoverage.missing.length
                              ? "Missing: " + root.ats.keywordCoverage.missing.join(", ")
                              : "All extracted JD keywords covered."
                        font.pixelSize: 12; color: Theme.textSecondary; wrapMode: Text.Wrap
                    }
                }
            }
        }
    }

    RowLayout {
        Layout.fillWidth: true
        Item { Layout.fillWidth: true }
        StudioButton { variant: "primary"; text: "Done"; onClicked: backend.closeSheet() }
    }
}
