pragma Singleton
import QtQuick

QtObject {
    property bool isDark: false

    // Spacing scale (4px grid)
    readonly property int sp4: 4
    readonly property int sp8: 8
    readonly property int sp12: 12
    readonly property int sp16: 16
    readonly property int sp20: 20
    readonly property int sp24: 24
    readonly property int sp32: 32

    // Corner radii
    readonly property int rSm: 6
    readonly property int rMd: 8
    readonly property int rLg: 10
    readonly property int rXl: 14

    // Motion durations (ms)
    readonly property int fast: 140
    readonly property int normal: 200
    readonly property int slow: 260

    // Semantic surface colors
    readonly property color bgApp: isDark ? "#0d0f12" : "#f4f5f7"
    readonly property color bgSurface: isDark ? "#15181e" : "#ffffff"
    readonly property color bgElevated: isDark ? "#1c2028" : "#ffffff"
    readonly property color bgTrack: isDark ? "#111318" : "#eceef3"
    readonly property color bgCanvas: isDark ? "#101216" : "#e6e8ee"
    readonly property color bgHover: isDark ? "#202530" : "#f3f4f6"

    // Borders
    readonly property color borderSubtle: isDark ? "#242933" : "#e5e7eb"
    readonly property color borderStrong: isDark ? "#343b49" : "#d1d5db"

    // Text
    readonly property color textPrimary: isDark ? "#f3f4f6" : "#111827"
    readonly property color textSecondary: isDark ? "#9ca3af" : "#4b5563"
    readonly property color textMuted: isDark ? "#6b7280" : "#6b7280"

    // Brand accent & semantic status
    readonly property color accent: isDark ? "#4f7df3" : "#1d4dc6"
    readonly property color accentHover: isDark ? "#3b6ae0" : "#173ea0"
    readonly property color accentSoft: isDark ? "#1c2a4a" : "#e8eefc"

    readonly property color success: isDark ? "#34d399" : "#067647"
    readonly property color successBg: isDark ? "#0d2b22" : "#dcfae6"
    readonly property color warning: isDark ? "#fbbf24" : "#b54708"
    readonly property color warningBg: isDark ? "#2d210b" : "#fffbeb"
    readonly property color danger: isDark ? "#f87171" : "#b42318"
    readonly property color dangerBg: isDark ? "#2e1214" : "#fef2f2"

    readonly property color scrim: isDark ? "#9e000000" : "#610f172a"
}
