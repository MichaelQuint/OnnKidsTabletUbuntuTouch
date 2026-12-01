"""Publish this tablet's audio adapter to the Ubuntu Touch system Bluetooth API."""
import os
import re
import socket
import sys
import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib

BLUEZ = "org.bluez"
ADAPTER = BLUEZ + ".Adapter1"
DEVICE = BLUEZ + ".Device1"
AGENT = BLUEZ + ".Agent1"
MANAGER = BLUEZ + ".AgentManager1"
BATTERY = BLUEZ + ".Battery1"
PROPS = "org.freedesktop.DBus.Properties"
OBJECTS = "org.freedesktop.DBus.ObjectManager"
HCI = "/org/bluez/hci0"
DEVICE_PATH = re.compile(HCI + r"/dev_(?:[0-9A-F]{2}_){5}[0-9A-F]{2}$")
OWNER = "org.freedesktop.DBus"


class Rejected(dbus.DBusException):
    _dbus_error_name = BLUEZ + ".Error.Rejected"


def remote(path, iface):
    return dbus.Interface(guest.get_object(BLUEZ, path, introspect=False), iface)


def call(path, iface, method, args, ok, err):
    remote(path, iface).get_dbus_method(method)(*args, reply_handler=ok, error_handler=err, timeout=125)


def authorized(sender):
    if int(host.get_unix_user(sender)) not in (0, 32011):
        raise Rejected("Only the tablet session may manage Bluetooth")


def visible(path, interfaces):
    if path == HCI:
        names = (ADAPTER,)
    elif DEVICE_PATH.fullmatch(str(path)):
        names = (DEVICE, BATTERY)
    elif path == "/org/bluez":
        names = (MANAGER,)
    else:
        names = ()
    return {name: props for name, props in interfaces.items() if name in names}


class Properties(dbus.service.Object):
    def __init__(self, path):
        super().__init__(host, path)
        self.path = path

    @dbus.service.method(PROPS, in_signature="ss", out_signature="v")
    def Get(self, iface, name):
        return objects[self.path][iface][name]

    @dbus.service.method(PROPS, in_signature="s", out_signature="a{sv}")
    def GetAll(self, iface):
        return objects[self.path].get(iface, {})

    @dbus.service.method(PROPS, in_signature="ssv", out_signature="", sender_keyword="sender",
                         async_callbacks=("ok", "err"))
    def Set(self, iface, name, value, ok, err, sender=None):
        authorized(sender)
        allow = {ADAPTER: ("Powered", "Alias", "Discoverable", "Pairable", "DiscoverableTimeout", "PairableTimeout"),
                 DEVICE: ("Trusted", "Blocked", "Alias")}
        if iface not in objects[self.path] or name not in allow.get(iface, ()):
            raise Rejected("Unsupported setting")
        call(self.path, PROPS, "Set", (iface, name, value), ok, err)

    @dbus.service.signal(PROPS, signature="sa{sv}as")
    def PropertiesChanged(self, iface, changed, invalid):
        pass


class Adapter(Properties):
    @dbus.service.method(ADAPTER, in_signature="", out_signature="", sender_keyword="sender",
                         async_callbacks=("ok", "err"))
    def StartDiscovery(self, ok, err, sender=None):
        authorized(sender)
        if discovery_clients:
            discovery_clients.add(sender)
            ok()
            return
        discovery_clients.add(sender)
        def failed(error):
            discovery_clients.discard(sender)
            err(error)
        call(HCI, ADAPTER, "StartDiscovery", (), ok, failed)

    @dbus.service.method(ADAPTER, in_signature="", out_signature="", sender_keyword="sender",
                         async_callbacks=("ok", "err"))
    def StopDiscovery(self, ok, err, sender=None):
        authorized(sender)
        if sender not in discovery_clients:
            ok()
            return
        discovery_clients.discard(sender)
        if discovery_clients:
            ok()
        else:
            call(HCI, ADAPTER, "StopDiscovery", (), ok, err)

    @dbus.service.method(ADAPTER, in_signature="a{sv}", out_signature="", sender_keyword="sender",
                         async_callbacks=("ok", "err"))
    def SetDiscoveryFilter(self, settings, ok, err, sender=None):
        authorized(sender)
        call(HCI, ADAPTER, "SetDiscoveryFilter", (settings,), ok, err)

    @dbus.service.method(ADAPTER, in_signature="", out_signature="as")
    def GetDiscoveryFilters(self):
        return remote(HCI, ADAPTER).GetDiscoveryFilters(timeout=4)

    @dbus.service.method(ADAPTER, in_signature="o", out_signature="", sender_keyword="sender",
                         async_callbacks=("ok", "err"))
    def RemoveDevice(self, device, ok, err, sender=None):
        authorized(sender)
        if not DEVICE_PATH.fullmatch(str(device)): raise Rejected("Unknown device")
        call(HCI, ADAPTER, "RemoveDevice", (device,), ok, err)


class Device(Properties):
    @dbus.service.method(DEVICE, in_signature="", out_signature="", sender_keyword="sender",
                         async_callbacks=("ok", "err"))
    def Pair(self, ok, err, sender=None):
        authorized(sender)
        if self.path in pairing_agents:
            raise Rejected("Pairing in progress")
        pairing_agents[self.path] = registered.get(sender, current_agent)
        def success():
            pairing_agents.pop(self.path, None)
            ok()
        def failure(error):
            pairing_agents.pop(self.path, None)
            err(error)
        call(self.path, DEVICE, "Pair", (), success, failure)

    @dbus.service.method(DEVICE, in_signature="", out_signature="", sender_keyword="sender",
                         async_callbacks=("ok", "err"))
    def CancelPairing(self, ok, err, sender=None):
        authorized(sender)
        call(self.path, DEVICE, "CancelPairing", (), ok, err)

    @dbus.service.method(DEVICE, in_signature="", out_signature="", sender_keyword="sender",
                         async_callbacks=("ok", "err"))
    def Connect(self, ok, err, sender=None):
        authorized(sender)
        call(self.path, DEVICE, "Connect", (), ok, err)

    @dbus.service.method(DEVICE, in_signature="", out_signature="", sender_keyword="sender",
                         async_callbacks=("ok", "err"))
    def Disconnect(self, ok, err, sender=None):
        authorized(sender)
        call(self.path, DEVICE, "Disconnect", (), ok, err)

    @dbus.service.method(DEVICE, in_signature="s", out_signature="", sender_keyword="sender",
                         async_callbacks=("ok", "err"))
    def ConnectProfile(self, uuid, ok, err, sender=None):
        authorized(sender)
        call(self.path, DEVICE, "ConnectProfile", (uuid,), ok, err)

    @dbus.service.method(DEVICE, in_signature="s", out_signature="", sender_keyword="sender",
                         async_callbacks=("ok", "err"))
    def DisconnectProfile(self, uuid, ok, err, sender=None):
        authorized(sender)
        call(self.path, DEVICE, "DisconnectProfile", (uuid,), ok, err)


class Manager(dbus.service.Object):
    @dbus.service.method(OBJECTS, in_signature="", out_signature="a{oa{sa{sv}}}")
    def GetManagedObjects(self):
        return objects

    @dbus.service.signal(OBJECTS, signature="oa{sa{sv}}")
    def InterfacesAdded(self, path, interfaces):
        pass

    @dbus.service.signal(OBJECTS, signature="oas")
    def InterfacesRemoved(self, path, interfaces):
        pass


# The guest can invoke only standard pairing prompts on an agent the tablet session registered.
class GuestAgent(dbus.service.Object):
    def forward(self, member, args, ok, err, sender):
        if sender != guest_owner: raise Rejected("Unknown sender")
        record = pairing_agents.get(args[0], current_agent) if args else current_agent
        if record is None or record[0] not in registered:
            raise Rejected("No active pairing agent")
        owner, path, _ = record
        method = host.get_object(owner, path, introspect=False).get_dbus_method(member, AGENT)
        method(*args, reply_handler=ok, error_handler=err, timeout=115)

    @dbus.service.method(AGENT, in_signature="o", out_signature="s", sender_keyword="sender", async_callbacks=("ok","err"))
    def RequestPinCode(self, device, ok, err, sender=None):
        self.forward("RequestPinCode", (device,), ok, err, sender)

    @dbus.service.method(AGENT, in_signature="os", out_signature="", sender_keyword="sender", async_callbacks=("ok","err"))
    def DisplayPinCode(self, device, pin, ok, err, sender=None):
        self.forward("DisplayPinCode", (device,pin), ok, err, sender)

    @dbus.service.method(AGENT, in_signature="o", out_signature="u", sender_keyword="sender", async_callbacks=("ok","err"))
    def RequestPasskey(self, device, ok, err, sender=None):
        self.forward("RequestPasskey", (device,), ok, err, sender)

    @dbus.service.method(AGENT, in_signature="ouq", out_signature="", sender_keyword="sender", async_callbacks=("ok","err"))
    def DisplayPasskey(self, device, key, entered, ok, err, sender=None):
        self.forward("DisplayPasskey", (device,key,entered), ok, err, sender)

    @dbus.service.method(AGENT, in_signature="ou", out_signature="", sender_keyword="sender", async_callbacks=("ok","err"))
    def RequestConfirmation(self, device, key, ok, err, sender=None):
        self.forward("RequestConfirmation", (device,key), ok, err, sender)

    @dbus.service.method(AGENT, in_signature="o", out_signature="", sender_keyword="sender", async_callbacks=("ok","err"))
    def RequestAuthorization(self, device, ok, err, sender=None):
        self.forward("RequestAuthorization", (device,), ok, err, sender)

    @dbus.service.method(AGENT, in_signature="os", out_signature="", sender_keyword="sender", async_callbacks=("ok","err"))
    def AuthorizeService(self, device, uuid, ok, err, sender=None):
        self.forward("AuthorizeService", (device,uuid), ok, err, sender)

    @dbus.service.method(AGENT, in_signature="", out_signature="", sender_keyword="sender", async_callbacks=("ok","err"))
    def Cancel(self, ok, err, sender=None):
        self.forward("Cancel", (), ok, err, sender)

    @dbus.service.method(AGENT, in_signature="", out_signature="", sender_keyword="sender")
    def Release(self, sender=None):
        if sender != guest_owner: raise Rejected("Unknown sender")


agent_path = "/org/onn/PairingAgent"
registered = {}
pairing_agents = {}
current_agent = None


def select_agent(record):
    global current_agent
    manager = remote("/org/bluez", MANAGER)
    if current_agent and (not record or current_agent[2] != record[2]):
        manager.UnregisterAgent(dbus.ObjectPath(agent_path), timeout=4)
        current_agent = None
    if record and current_agent is None:
        manager.RegisterAgent(dbus.ObjectPath(agent_path), record[2], timeout=4)
        manager.RequestDefaultAgent(dbus.ObjectPath(agent_path), timeout=4)
    current_agent = record


class Agents(Properties):
    @dbus.service.method(MANAGER, in_signature="os", out_signature="", sender_keyword="sender")
    def RegisterAgent(self, path, capability, sender=None):
        authorized(sender)
        if sender in registered: raise Rejected("Agent already registered")
        record = (sender, path, capability or "KeyboardDisplay")
        if record[2] not in ("DisplayOnly", "DisplayYesNo", "KeyboardOnly", "NoInputNoOutput", "KeyboardDisplay"):
            raise Rejected("Unsupported capability")
        if not registered: select_agent(record)
        registered[sender] = record

    @dbus.service.method(MANAGER, in_signature="o", out_signature="", sender_keyword="sender")
    def RequestDefaultAgent(self, path, sender=None):
        authorized(sender)
        record = registered.get(sender)
        if not record or record[1] != path: raise Rejected("Unknown agent")
        select_agent(record)

    @dbus.service.method(MANAGER, in_signature="o", out_signature="", sender_keyword="sender")
    def UnregisterAgent(self, path, sender=None):
        authorized(sender)
        record = registered.get(sender)
        if not record or record[1] != path: raise Rejected("Unknown agent")
        remove_agent(sender)


def remove_agent(sender):
    record = registered.pop(sender, None)
    if record and current_agent == record:
        select_agent(next(iter(registered.values()), None))


def owner_changed(name, old, new):
    if new or not name.startswith(":"): return
    if name in discovery_clients:
        discovery_clients.discard(name)
        if not discovery_clients:
            call(HCI, ADAPTER, "StopDiscovery", (), lambda: None, lambda _: None)
    remove_agent(name)


def added(path, values, emit=True):
    values = visible(path, values)
    if not values: return
    objects.setdefault(path, {}).update(values)
    if path not in exports:
        cls = Adapter if path == HCI else Agents if path == "/org/bluez" else Device
        exports[path] = cls(path)
    if emit: manager.InterfacesAdded(path, values)


def removed(path, names):
    if path not in objects: return
    names = [name for name in names if name in objects[path]]
    if not names: return
    for name in names: del objects[path][name]
    manager.InterfacesRemoved(path, names)
    if not objects[path]:
        exports.pop(path).remove_from_connection()
        del objects[path]


def changed(iface, updates, invalid, path=None):
    props = objects.get(path, {}).get(iface)
    if props is None: return
    props.update(updates)
    for name in invalid: props.pop(name, None)
    if iface == ADAPTER and updates.get("Powered") == False:
        discovery_clients.clear()
    exports[path].PropertiesChanged(iface, updates, invalid)


DBusGMainLoop(set_as_default=True)
host = dbus.SystemBus()
guest = dbus.bus.BusConnection("unix:path=" + sys.argv[1])
guest_owner = guest.get_name_owner(BLUEZ)
objects, exports, discovery_clients = {}, {}, set()
manager = Manager(host, "/")
agent = GuestAgent(guest, agent_path)
guest.add_signal_receiver(added, "InterfacesAdded", OBJECTS, bus_name=BLUEZ)
guest.add_signal_receiver(removed, "InterfacesRemoved", OBJECTS, bus_name=BLUEZ)
guest.add_signal_receiver(changed, "PropertiesChanged", PROPS, bus_name=BLUEZ, path_keyword="path")
host.add_signal_receiver(owner_changed, "NameOwnerChanged", OWNER, bus_name=OWNER)
for path, values in remote("/", OBJECTS).GetManagedObjects(timeout=8).items():
    added(path, values, False)
if HCI not in objects: raise RuntimeError("Bluetooth adapter is unavailable")
name = dbus.service.BusName(BLUEZ, bus=host, do_not_queue=True)
loop = GLib.MainLoop()
guest.call_on_disconnection(lambda _: loop.quit())
notify = os.environ.get("NOTIFY_SOCKET")
if notify:
    address = "\0" + notify[1:] if notify.startswith("@") else notify
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as status:
        status.sendto(b"READY=1", address)
print("Ubuntu Touch Bluetooth adapter ready", flush=True)
loop.run()
