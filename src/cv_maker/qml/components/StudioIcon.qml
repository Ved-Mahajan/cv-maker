import QtQuick
import QtQuick.Shapes
import "../Icons.js" as Icons

Item {
    id: root
    property string name: "check"
    property color color: "#111827"
    property int size: 16
    property real strokeWidth: 1.75

    implicitWidth: size
    implicitHeight: size
    width: size
    height: size

    Shape {
        anchors.centerIn: parent
        width: 24
        height: 24
        scale: root.size / 24.0
        transformOrigin: Item.Center
        preferredRendererType: Shape.CurveRenderer

        ShapePath {
            strokeWidth: root.strokeWidth
            strokeColor: root.color
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin

            Behavior on strokeColor {
                ColorAnimation { duration: 140; easing.type: Easing.OutQuad }
            }

            PathSvg {
                path: Icons.PATHS[root.name] || Icons.PATHS["check"]
            }
        }
    }
}
