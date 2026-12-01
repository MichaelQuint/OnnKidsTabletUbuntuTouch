"""Query this port's vendor Bluetooth controller over its public HIDL interface."""
import collections
import ctypes as C
import struct
import time

lib = C.CDLL("libgbinder.so.1")
glib = C.CDLL("libglib-2.0.so.0")
ptr, char, integer, uint = C.c_void_p, C.c_char_p, C.c_int, C.c_uint
size = C.c_size_t
callback_type = C.CFUNCTYPE(ptr, ptr, ptr, uint, uint, C.POINTER(integer), ptr)

def function(name, result, *arguments):
    f = getattr(lib, "gbinder_" + name)
    f.restype, f.argtypes = result, arguments
    return f

get_manager = function("servicemanager_new", ptr, char)
get_remote = function("servicemanager_get_service_sync", ptr, ptr, char, C.POINTER(integer))
get_client = function("client_new", ptr, ptr, char)
new_local = function("servicemanager_new_local_object", ptr, ptr, char, callback_type, ptr)
new_request = function("client_new_request", ptr, ptr)
put_object = function("local_request_append_local_object", ptr, ptr, ptr)
put_writer = function("local_request_init_writer", None, ptr, ptr)
put_vector = function("writer_append_hidl_vec", None, ptr, ptr, uint, uint)
request_call = function("client_transact_sync_reply", ptr, ptr, uint, ptr, C.POINTER(integer))
free_request = function("local_request_unref", None, ptr)
free_reply = function("remote_reply_unref", None, ptr)
read_int = function("remote_request_read_int32", integer, ptr, C.POINTER(integer))
get_reader = function("remote_request_init_reader", None, ptr, ptr)
get_vector = function("reader_read_hidl_vec", ptr, ptr, C.POINTER(size), C.POINTER(size))
new_reply = function("local_object_new_reply", ptr, ptr)
reply_int = function("local_reply_append_int32", ptr, ptr, uint)
glib.g_main_context_iteration.argtypes = [ptr, integer]
glib.g_main_context_iteration.restype = integer
queue = collections.deque()

@callback_type
def callback(obj, req, code, flags, status, user):
    if code == 1:
        value = integer(-1)
        if read_int(req, C.byref(value)):
            queue.append((1, value.value))
    elif code in (2, 3, 4):
        reader = (ptr * 8)()
        count, elem = size(), size()
        get_reader(req, reader)
        data = get_vector(reader, C.byref(count), C.byref(elem))
        if data and elem.value == 1 and count.value <= 65539:
            queue.append((code, C.string_at(data, count.value)))
    else:
        status[0] = -22
        return None
    status[0] = 0
    return reply_int(new_reply(obj), 0)

def next_event(deadline):
    while time.monotonic() < deadline:
        if queue:
            return queue.popleft()
        if not glib.g_main_context_iteration(None, 0):
            time.sleep(.003)
    return None, None

def transact(client, method, data=None):
    req = new_request(client)
    try:
        if method == 1:
            put_object(req, data)
        elif data is not None:
            writer = (ptr * 8)()
            buf = C.create_string_buffer(data)
            put_writer(req, writer)
            put_vector(writer, buf, len(data), 1)
        status = integer(-1)
        reply = request_call(client, method, req, C.byref(status))
        try:
            if not reply or status.value:
                raise RuntimeError(f"HIDL transaction {method} failed ({status.value})")
        finally:
            free_reply(reply)
    finally:
        free_request(req)

def command(client, opcode, params=b''):
    transact(client, 2, struct.pack("<HB", opcode, len(params)) + params)
    deadline = time.monotonic() + 4
    while True:
        code, event = next_event(deadline)
        if code is None:
            raise TimeoutError(f"HCI command 0x{opcode:04x}")
        if code == 2 and len(event) >= 6 and event[0] == 0x0e and int.from_bytes(event[3:5], 'little') == opcode:
            if event[5]:
                raise RuntimeError(f"HCI 0x{opcode:04x} status 0x{event[5]:02x}")
            return event[6:]

def main():
    iface = b"android.hardware.bluetooth@1.0::IBluetoothHci"
    manager = get_manager(b"/dev/hwbinder")
    status = integer(-1)
    remote = get_remote(manager, iface + b"/default", C.byref(status))
    if not remote: raise RuntimeError(f"Vendor Bluetooth service missing: {status.value}")
    client = get_client(remote, iface)
    local = new_local(manager, iface + b"Callbacks", callback, None)
    print("Found vendor HCI service", flush=True)
    try:
        transact(client, 1, local)
        event = next_event(time.monotonic()+12)
        if event != (1,0): raise RuntimeError(f"Controller initialization: {event}")
        print("Controller initialized", flush=True)
        command(client, 0x0c03)
        version = command(client, 0x1001)
        hci, revision, lmp, manufacturer, subversion = struct.unpack("<BHBHH", version)
        print(f"HCI version={hci} revision={revision} manufacturer={manufacturer} LMP={lmp}/{subversion}", flush=True)
        command(client, 0x0c01, bytes.fromhex("fffffbff07f8bf3d"))
        command(client, 0x2001, bytes.fromhex("1f00000000000000"))
        command(client, 0x200b, struct.pack('<BHHBB', 0, 0x40, 0x30, 0, 0))
        command(client, 0x200c, b'\x01\x00')
        try:
            seen = set()
            reports = 0
            until = time.monotonic()+8
            while time.monotonic()<until:
                typ, ev = next_event(until)
                if typ == 2 and len(ev) >= 13 and ev[:1] == b'\x3e' and ev[2] == 2:
                    reports += 1
                    seen.add(ev[5:12])
            print(f"Passive discovery: {reports} advertising events from {len(seen)} addresses", flush=True)
        finally:
            command(client, 0x200c, b'\x00\x00')
    finally:
        transact(client, 5)

if __name__ == "__main__":
    main()
