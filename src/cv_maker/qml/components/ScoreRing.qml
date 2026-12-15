import QtQuick
import QtQuick.Shapes
import ".."

Item {
    id: root
    property real score: 0.0 // 0.0 to 5.0
    property int size: 58

    implicitWidth: size
    implicitHeight: size

    readonly property color ringColor: {
        if (score >= 4.0) return Theme.success
        if (score >= 3.0) return Theme.warning
        return Theme.danger
    }

    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer

        ShapePath {
            strokeWidth: 5
            strokeColor: Theme.bgTrack
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            PathAngleArc {
                centerX: root.size / 2
                centerY: root.size / 2
                radiusX: root.size / 2 - 5
                radiusY: root.size / 2 - 5
                startAngle: -90
                sweepAngle: 360
            }
        }

        ShapePath {
            strokeWidth: 5
            strokeColor: root.ringColor
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            PathAngleArc {
                centerX: root.size / 2
                centerY: root.size / 2
                radiusX: root.size / 2 - 5
                radiusY: root.size / 2 - 5
                startAngle: -90
                sweepAngle: Math.max(0, Math.min(360, (root.score / 5.0) * 360))
                Behavior on sweepAngle { NumberAnimation { duration: 360; easing.type: Easing.OutCubic } }
            }
        }
    }

    Text {
        anchors.centerIn: parent
        text: root.score.toFixed(1)
        font.pixelSize: Math.round(root.size * 0.28)
        font.weight: Font.Bold
        color: Theme.textPrimary
    }
}
