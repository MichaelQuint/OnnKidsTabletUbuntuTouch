"""Connect the board's Bluetooth HAL to a local H4 serial port."""
import ctypes as C
import os
import socket
import sys
import time
from gi.repository import GLib
import radio_check as hal

sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
deadline = time.monotonic() + 15
while True:
    try:
        sock.connect(sys.argv[1])
        break
    except (FileNotFoundError, ConnectionRefusedError):
        if time.monotonic() >= deadline: raise
        time.sleep(.1)
iface = b"android.hardware.bluetooth@1.0::IBluetoothHci"
sm = hal.get_manager(b"/dev/hwbinder")
status = hal.integer(-1)
deadline = time.monotonic() + 45
while True:
    service = hal.get_remote(sm, iface + b"/default", C.byref(status))
    if service:
        break
    if time.monotonic() >= deadline:
        raise RuntimeError("Vendor Bluetooth service unavailable")
    time.sleep(1)
client = hal.get_client(service,iface)
loop = GLib.MainLoop()
pending = bytearray()
counters = [0, 0]

@hal.callback_type
def handle(obj, req, code, flags, result, _):
    reply = hal.callback(obj, req, code, flags, result, None)
    if hal.queue:
        typ, data = hal.queue.popleft()
        if typ == 1:
            print("HCI initialization status",data, flush=True)
            if data != 0: loop.quit()
        else:
            try:
                # The WM891S advertises LMP Sync Train but rejects Read Sync Train Parameters.
                if typ == 2 and len(data) >= 16 and data[0] == 0x0e and data[3:7] == bytes.fromhex("04100002"):
                    data = data[:8] + bytes([data[8] & ~0x04]) + data[9:]
                sock.sendall(bytes([{2:4,3:2,4:3}[typ]]) + data)
                counters[1] += 1
            except OSError:
                loop.quit()
    return reply

def read_serial(fd, condition):
    try:
        data = sock.recv(65536)
        if not data:
            loop.quit()
            return False
        pending.extend(data)
        while pending:
            typ = pending[0]
            header = {1:4, 2:5, 3:4}.get(typ)
            if not header: raise ValueError(f"Unknown H4 packet type {typ}")
            if len(pending) < header: break
            length = int.from_bytes(pending[3:header], "little")
            if len(pending) < header + length: break
            frame = bytes(pending[1:header+length])
            del pending[:header+length]
            if typ == 1 and os.getenv("ONN_HCI_TRACE"):
                print("command", hex(int.from_bytes(frame[:2],"little")), flush=True)
            hal.transact(client, {1:2,2:3,3:4}[typ], frame)
            counters[0] += 1
    except (OSError, RuntimeError, ValueError) as error:
        print(error, file=sys.stderr, flush=True)
        loop.quit()
        return False
    return True

local = hal.new_local(sm, iface+b"Callbacks", handle, None)
watch = GLib.io_add_watch(sock.fileno(), GLib.PRIORITY_DEFAULT, GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, read_serial)
try:
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, 15, lambda: loop.quit() or False)
    hal.transact(client,1,local)
    loop.run()
finally:
    hal.transact(client,5)
    sock.close()
    print("H4 frames sent/received", *counters, flush=True)
