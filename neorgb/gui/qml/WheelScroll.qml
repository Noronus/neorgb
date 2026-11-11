import QtQuick

// Qt's own wheel scrolling in a Flickable moves only a few pixels per notch.
// This scrolls a fixed, comfortable step per notch and follows touchpads 1:1.
// On Wayland a mouse wheel also reports a small pixelDelta, so the device is
// told apart by the scroll phase: only touchpad gestures have one.
WheelHandler {
    required property Flickable flick
    property real step: 160          // pixels per wheel notch
    property real touchpadScale: 2.0 // touchpad pixels -> page pixels
    target: null
    acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
    onWheel: function (ev) {
        var gesture = ev.phase !== Qt.NoScrollPhase
        var dy
        if (gesture && ev.pixelDelta.y !== 0)
            dy = ev.pixelDelta.y * touchpadScale
        else
            dy = ev.angleDelta.y / 120 * step
        var maxY = Math.max(0, flick.contentHeight - flick.height)
        flick.cancelFlick()
        flick.contentY = Math.max(0, Math.min(maxY, flick.contentY - dy))
        ev.accepted = true
    }
}
