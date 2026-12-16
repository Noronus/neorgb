import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

Flickable {
    id: page
    property var win
    readonly property var st: win.st
    readonly property var orgb: ((st.config || {}).openrgb) || ({})
    contentHeight: col.implicitHeight + 56
    clip: true
    WheelScroll { flick: page }

    ColumnLayout {
        id: col
        x: 28; y: 28
        width: Math.min(page.width - 56, 860)
        spacing: Theme.gap

        Text { text: qsTr("Einstellungen"); color: Theme.text; font.pixelSize: 26; font.weight: Font.Bold }

        Card {
            Layout.fillWidth: true
            title: qsTr("Sprache")
            Row {
                spacing: 8
                Chip { text: "Deutsch"; selected: backend.language === "de"; onClicked: backend.setLanguage("de") }
                Chip { text: "English"; selected: backend.language === "en"; onClicked: backend.setLanguage("en") }
            }
        }

        Card {
            Layout.fillWidth: true
            title: qsTr("Andere RGB-Geräte über OpenRGB")
            subtitle: qsTr("Mainboard (Aura), RAM, Tastatur und Maus laufen über einen OpenRGB-Server. Die Corsair-Hubs bleiben bei NeoRGB.")
            Column {
                width: parent.width; spacing: 10
                NSwitch { text: qsTr("OpenRGB-Geräte einbinden"); checked: !!page.orgb.enabled; onToggled: backend.call("set_openrgb", { enabled: checked }) }
                NSwitch { text: qsTr("OpenRGB-Server selbst starten (ohne Corsair-Hubs)"); checked: page.orgb.spawn !== false; onToggled: backend.call("set_openrgb", { spawn: checked }) }
                Text { text: qsTr("Änderungen hier greifen nach einem Neustart des Dienstes."); color: Theme.faint; font.pixelSize: 12 }
            }
        }

        Card {
            id: haCard
            Layout.fillWidth: true
            readonly property var cfg: ((st.config || {}).homeassistant) || ({})
            readonly property var live: st.ha || ({})
            readonly property var test: live.test || null
            function save() {
                var p = { url: haUrl.text, entities: haEnt.text }
                if (haToken.text.length > 0) p.token = haToken.text
                backend.call("set_homeassistant", p)
                haToken.text = ""
            }
            title: qsTr("Home Assistant: Raumlicht blitzt mit")
            subtitle: qsTr("Wird der Bildschirm kurz sehr hell (Strobo, Lichtstrahlen in Rave-Videos), schaltet NeoRGB diese Lichter mit. Danach bekommen sie ihren alten Zustand zurück.")
            Column {
                width: parent.width; spacing: 10
                NSwitch { text: qsTr("Raumlicht blitzt mit dem Bildschirm"); checked: !!haCard.cfg.enabled
                    enabled: !!haCard.cfg.url && !!haCard.cfg.has_token && (haCard.cfg.entities || []).length > 0
                    onToggled: backend.call("set_homeassistant", { enabled: checked }) }
                GridLayout {
                    width: parent.width; columns: 2; columnSpacing: 24; rowSpacing: 8
                    Text { text: qsTr("Adresse"); color: Theme.muted; font.pixelSize: 13 }
                    TextField {
                        id: haUrl
                        Layout.fillWidth: true; Layout.preferredHeight: 34
                        text: haCard.cfg.url || ""
                        placeholderText: "http://homeassistant.local:8123"; placeholderTextColor: Theme.faint
                        color: Theme.text; font.pixelSize: 13
                        background: Rectangle { radius: 9; color: Theme.panel; border.color: haUrl.activeFocus ? Theme.accent : Theme.line }
                        onAccepted: haCard.save()
                    }
                    Text { text: qsTr("Token"); color: Theme.muted; font.pixelSize: 13 }
                    TextField {
                        id: haToken
                        Layout.fillWidth: true; Layout.preferredHeight: 34
                        echoMode: TextInput.Password
                        placeholderText: haCard.cfg.has_token ? qsTr("gespeichert, zum Ändern neu eintragen") : qsTr("Langlebiges Zugriffstoken (Profil → Sicherheit)")
                        placeholderTextColor: Theme.faint
                        color: Theme.text; font.pixelSize: 13
                        background: Rectangle { radius: 9; color: Theme.panel; border.color: haToken.activeFocus ? Theme.accent : Theme.line }
                        onAccepted: haCard.save()
                    }
                    Text { text: qsTr("Lichter"); color: Theme.muted; font.pixelSize: 13 }
                    TextField {
                        id: haEnt
                        Layout.fillWidth: true; Layout.preferredHeight: 34
                        text: (haCard.cfg.entities || []).join(", ")
                        placeholderText: "switch.licht_1, light.decke"; placeholderTextColor: Theme.faint
                        color: Theme.text; font.pixelSize: 13
                        background: Rectangle { radius: 9; color: Theme.panel; border.color: haEnt.activeFocus ? Theme.accent : Theme.line }
                        onAccepted: haCard.save()
                    }
                    Text { text: qsTr("Schwelle"); color: Theme.muted; font.pixelSize: 13 }
                    NSlider { Layout.fillWidth: true; from: 5; to: 100; stepSize: 1; suffix: " %"; value: haCard.cfg.threshold || 54
                        onPressedChanged: if (!pressed) backend.call("set_homeassistant", { threshold: value }) }
                    Text { text: qsTr("Blitze pro Sekunde höchstens"); color: Theme.muted; font.pixelSize: 13 }
                    NSlider { Layout.fillWidth: true; from: 1; to: 20; stepSize: 1; value: haCard.cfg.max_rate || 10
                        onPressedChanged: if (!pressed) backend.call("set_homeassistant", { max_rate: value }) }
                }
                Row {
                    spacing: 10
                    NButton { text: qsTr("Speichern"); primary: true; onClicked: haCard.save() }
                    NButton { text: qsTr("Verbindung testen")
                        onClicked: backend.call("test_homeassistant", { url: haUrl.text, token: haToken.text, entities: haEnt.text }) }
                }
                Text {
                    visible: !!haCard.test
                    width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 12
                    color: haCard.test && haCard.test.ok ? Theme.muted : Theme.bad
                    text: !haCard.test ? "" : !haCard.test.ok ? qsTr(haCard.test.error || "")
                        : qsTr("Verbunden") + " · " + Object.keys(haCard.test.entities || {}).map(function (k) {
                              var e = haCard.test.entities[k]
                              return e.state === "missing" ? qsTr("%1 gibt es nicht").arg(k) : e.name + " (" + e.state + ")" }).join(", ")
                }
                Row {
                    visible: !!haCard.live.active
                    spacing: 10
                    Rectangle {
                        width: 160; height: 8; radius: 4; color: Theme.line; anchors.verticalCenter: parent.verticalCenter
                        Rectangle { width: parent.width * Math.min(1, haCard.live.level || 0); height: parent.height; radius: 4
                            color: haCard.live.on ? "#ffffff" : Theme.accent }
                        Rectangle { x: parent.width * (haCard.cfg.threshold || 54) / 100 - 1; y: -3; width: 2; height: 14; color: Theme.text }
                    }
                    Text { color: Theme.muted; font.pixelSize: 12
                        text: qsTr("Bild %1 % · Licht %2 · %3 Blitze").arg(Math.round((haCard.live.level || 0) * 100))
                              .arg(haCard.live.on ? qsTr("an") : qsTr("aus")).arg(haCard.live.flashes || 0) }
                }
                Text {
                    visible: !!haCard.live.active
                    text: qsTr("Blitzt nur bei kurzen Spitzen über die Schwelle. Lange helle Stellen lassen das Licht aus.")
                    color: Theme.faint; font.pixelSize: 12; width: parent.width; wrapMode: Text.WordWrap
                }
                Text {
                    visible: !!(haCard.live.error || haCard.live.screen_error)
                    width: parent.width; wrapMode: Text.WordWrap; color: Theme.bad; font.pixelSize: 12
                    text: qsTr(haCard.live.error || haCard.live.screen_error || "")
                }
            }
        }

        Card {
            Layout.fillWidth: true
            title: qsTr("Beleuchtung")
            GridLayout {
                width: parent.width; columns: 2; columnSpacing: 24
                Text { text: qsTr("Bilder pro Sekunde"); color: Theme.muted; font.pixelSize: 13; Layout.fillWidth: true }
                NSlider { Layout.preferredWidth: 300; from: 10; to: 60; stepSize: 5; value: ((st.config || {}).lighting || {}).fps || 30
                    onPressedChanged: if (!pressed) backend.call("set_lighting", { fps: value }) }
            }
        }

        Card {
            Layout.fillWidth: true
            title: qsTr("Dienst")
            subtitle: qsTr("neorgbd läuft im Hintergrund und regelt auch ohne dieses Fenster.")
            Column {
                width: parent.width; spacing: 8
                Text { text: qsTr("Läuft seit %1 min").arg(Math.round((st.uptime || 0) / 60)); color: Theme.muted; font.pixelSize: 13 }
                Row {
                    spacing: 10
                    NButton { text: qsTr("Dienst neu starten"); onClicked: backend.restartDaemon() }
                    NButton { text: qsTr("Ausschalten bis zum Neustart"); danger: true; onClicked: backend.stopDaemon() }
                }
                Text { text: qsTr("Neu starten lädt auch den OpenRGB-Server neu. Ausgeschaltet regelt die AIO nach ihrer gespeicherten Kurve, bis zum nächsten Login.")
                    color: Theme.faint; font.pixelSize: 12; width: parent.width; wrapMode: Text.WordWrap }
                Text { text: qsTr("Autostart: systemctl --user enable --now neorgbd"); color: Theme.text; font.family: "monospace"; font.pixelSize: 13 }
                Text { text: qsTr("Konfiguration: ~/.config/neorgb/config.json"); color: Theme.text; font.family: "monospace"; font.pixelSize: 13 }
            }
        }

        Card {
            Layout.fillWidth: true
            title: qsTr("Über")
            Text { text: qsTr("NeoRGB %1 · GPL-3.0-or-later · Protokolle nach liquidctl, OpenLinkHub und OpenRGB").arg(backend.version); color: Theme.muted; font.pixelSize: 13 }
        }
    }
}
