import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Effects
import QtQuick.Layouts
import ".."
import "../components"

Rectangle {
    id: root
    color: Theme.bgCanvas

    Behavior on color { ColorAnimation { duration: Theme.fast } }

    readonly property var fitInfo: backend.previewKind === "letter" ? backend.letterFit : backend.cvFit
    readonly property string imgKind: backend.previewKind === "letter"
        ? "letter"
        : (backend.cvTemplate === "ats_single" ? "cv_ats" : "cv")

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 10

        // Floating Studio Preview Toolbar
        Rectangle {
            id: toolbarBox
            Layout.fillWidth: true
            implicitHeight: toolbarFlow.implicitHeight + 14
            radius: Theme.rLg
            color: Theme.bgSurface
            border.width: 1
            border.color: Theme.borderSubtle

            Flow {
                id: toolbarFlow
                x: 8
                y: 7
                width: toolbarBox.width - 16
                spacing: 8

                SegmentedPill {
                    compact: true
                    width: implicitWidth
                    height: implicitHeight
                    items: [{id: "cv", label: "CV"}, {id: "letter", label: "Letter"}]
                    currentId: backend.previewKind
                    onSelected: function(id) { backend.setPreviewKind(id) }
                }

                SegmentedPill {
                    compact: true
                    width: implicitWidth
                    height: implicitHeight
                    visible: backend.previewKind === "cv"
                    items: [{id: "two_column", label: "Two-Col"}, {id: "ats_single", label: "ATS 1-Col"}]
                    currentId: backend.cvTemplate
                    onSelected: function(id) { backend.setCvTemplate(id) }
                }

                StudioButton {
                    compact: true
                    width: implicitWidth
                    height: implicitHeight
                    visible: backend.previewKind === "cv"
                    text: backend.includePhoto ? "Photo: On" : "Photo: Off"
                    onClicked: backend.setIncludePhoto(!backend.includePhoto)
                }

                // ATS Score Pill
                Rectangle {
                    id: atsPill
                    implicitHeight: 28
                    implicitWidth: atsLbl.implicitWidth + 18
                    width: implicitWidth
                    height: implicitHeight
                    radius: 14
                    color: (backend.atsSummary.score || 0) >= 85 ? Theme.successBg : Theme.warningBg
                    Text {
                        id: atsLbl
                        anchors.centerIn: parent
                        text: "ATS " + (backend.atsSummary.score || 0) + " · " + (backend.atsSummary.grade || "—")
                        font.pixelSize: 11
                        font.weight: Font.Bold
                        color: (backend.atsSummary.score || 0) >= 85 ? Theme.success : Theme.warning
                    }
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: backend.openSheet("ats")
                    }
                }

                // 1-Page Fit Badge
                Rectangle {
                    id: fitPill
                    implicitHeight: 28
                    implicitWidth: Math.min(Math.max(120, toolbarFlow.width), fitLblText.implicitWidth + 18)
                    width: implicitWidth
                    height: implicitHeight
                    radius: 14
                    color: root.fitInfo.ok ? Theme.successBg : Theme.dangerBg

                    Text {
                        id: fitLblText
                        visible: false
                        text: root.fitInfo.label || "1 page"
                        font.pixelSize: 11
                        font.weight: Font.DemiBold
                    }

                    Text {
                        id: fitLbl
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.leftMargin: 9
                        anchors.rightMargin: 9
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideRight
                        text: root.fitInfo.label || "1 page"
                        font.pixelSize: 11
                        font.weight: Font.DemiBold
                        color: root.fitInfo.ok ? Theme.success : Theme.danger
                    }
                    MouseArea {
                        id: fitMa
                        anchors.fill: parent
                        hoverEnabled: true
                    }
                    ToolTip.visible: fitMa.containsMouse && fitLbl.truncated
                    ToolTip.text: root.fitInfo.label || ""
                }
            }
        }

        // Scrollable A4 / Letter Paper Canvas
        ScrollView {
            id: paperScroll
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true

            Column {
                width: Math.max(paperScroll.availableWidth, pageCol.width)
                padding: 16

                Column {
                    id: pageCol
                    anchors.horizontalCenter: parent.horizontalCenter
                    spacing: 16

                    Repeater {
                        model: backend.previewPageCount
                        delegate: Item {
                            required property int index
                            property real targetW: Math.max(280, (paperScroll.availableWidth - 48) * backend.zoomFactor)
                            width: targetW
                            height: img.implicitHeight > 0 && img.implicitWidth > 0
                                ? targetW * (img.implicitHeight / img.implicitWidth)
                                : targetW * 1.38

                            Rectangle {
                                id: sheetBg
                                anchors.fill: parent
                                color: "#ffffff"
                                radius: 3
                            }

                            MultiEffect {
                                source: sheetBg
                                anchors.fill: sheetBg
                                shadowEnabled: true
                                shadowBlur: 0.55
                                shadowColor: Theme.isDark ? "#88000000" : "#260f172a"
                                shadowVerticalOffset: 4
                            }

                            Image {
                                id: img
                                anchors.fill: parent
                                fillMode: Image.PreserveAspectFit
                                smooth: true
                                cache: false
                                source: "image://preview/" + root.imgKind + "/" + index + "?rev=" + backend.previewRevision
                                opacity: status === Image.Ready ? 1.0 : 0.65
                                Behavior on opacity { NumberAnimation { duration: 140; easing.type: Easing.OutQuad } }
                            }
                        }
                    }
                }
            }
        }

        // Bottom Zoom & Fit / Export Bar
        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            StudioButton { compact: true; iconName: "zoomOut"; onClicked: backend.setZoomFactor(backend.zoomFactor - 0.15) }
            Text {
                text: Math.round(backend.zoomFactor * 100) + "%"
                font.pixelSize: 12
                color: Theme.textSecondary
            }
            StudioButton { compact: true; iconName: "zoomIn"; onClicked: backend.setZoomFactor(backend.zoomFactor + 0.15) }
            StudioButton { compact: true; text: "Fit"; onClicked: backend.setZoomFactor(1.0) }

            Text {
                visible: backend.rendering
                text: "Rendering…"
                font.pixelSize: 12
                color: Theme.textMuted
            }

            Item { Layout.fillWidth: true }

            StudioButton {
                compact: true
                text: "Fit to 1 page"
                enabled: !backend.busy
                onClicked: backend.fitCurrent()
            }

            StudioButton {
                compact: true
                variant: "primary"
                text: "Export PDFs…"
                iconName: "download"
                enabled: backend.exportReady
                onClicked: backend.openSheet("export")
            }
        }
    }
}
