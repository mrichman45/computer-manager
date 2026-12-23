import QtQuick

Sheet {
    title: "Sound and camera"
    widest: 820
    Card {
        title: "Camera"
        visible: app.sw("camera").available
        SwitchLine {
            key: "camera"
            name: "Camera"
            about: app.isMsi ? (info.on ? "Apps can use the camera. Fn+F6 also switches it." : "Off. While it's blocked here, Fn+F6 can't bring it back.")
                   : info.on ? "Apps can use the camera, unless the switch on the laptop's side is off." : "Off, also after a restart. Apps can't see the camera."
        }
    }
    Card {
        title: "Sound"
        visible: app.sw("rtx_audio").available || app.sw("speaker_tuning").available
        SwitchLine { key: "rtx_audio"; visible: info.available; name: "RTX HDMI audio"
            about: "Sound through a monitor or TV on the HDMI port. While it's on, the RTX stays awake and uses more battery." }
        SwitchLine { key: "speaker_tuning"; visible: info.available; name: "Speaker tuning"
            about: "MSI's correction for the built-in speakers: less boom and harshness, clearer treble. Headphones are left alone." }
    }
}
