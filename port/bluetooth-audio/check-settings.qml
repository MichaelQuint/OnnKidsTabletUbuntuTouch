import QtQuick 2.12
import Lomiri.SystemSettings.Bluetooth 1.0
Item {
    LomiriBluetoothPanel { id: panel }
    Repeater { id: nearby; model: panel.disconnectedDevices; delegate: Item {} }
    Timer { interval: 1500; running: true; onTriggered: { console.log("ONN_PANEL powered", panel.powered); panel.startDiscovery(); } }
    Timer { interval: 12000; running: true; onTriggered: { console.log("ONN_PANEL discovering", panel.discovering, "available devices", nearby.count); panel.stopDiscovery(); } }
    Timer { interval: 15500; running: true; onTriggered: { console.log("ONN_PANEL discovery stopped", !panel.discovering); Qt.quit(); } }
}
