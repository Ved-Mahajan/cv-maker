import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."

Column {
    id: root
    property string label: ""
    property string value: "" // "YYYY-MM" or "YYYY" or ""

    signal edited(string newValue)

    spacing: 4

    readonly property var months: ["—", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

    function parseYear() {
        var m = (value || "").match(/^(\d{4})/)
        return m ? parseInt(m[1], 10) : 0
    }
    function parseMonth() {
        var m = (value || "").match(/^\d{4}-(\d{2})$/)
        return m ? parseInt(m[1], 10) : 0
    }

    function emitValue(y, m) {
        if (!y || y < 1950) {
            value = ""
        } else if (m > 0) {
            value = y + "-" + (m < 10 ? "0" + m : "" + m)
        } else {
            value = "" + y
        }
        edited(value)
    }

    Text {
        visible: root.label !== ""
        text: root.label
        font.pixelSize: 12
        font.weight: Font.Medium
        color: Theme.textSecondary
    }

    RowLayout {
        spacing: 6
        ComboBox {
            id: monthCb
            model: root.months
            currentIndex: root.parseMonth()
            implicitWidth: 88
            implicitHeight: 34
            onActivated: {
                var y = root.parseYear() || 2024
                root.emitValue(y, currentIndex)
            }
        }
        SpinBox {
            id: yearSpin
            from: 1949
            to: 2100
            value: root.parseYear() || 1949
            implicitWidth: 100
            implicitHeight: 34
            textFromValue: function(val) { return val === 1949 ? "—" : "" + val }
            onValueModified: root.emitValue(value, monthCb.currentIndex)
        }
    }
}
