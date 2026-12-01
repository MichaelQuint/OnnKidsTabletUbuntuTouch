#!/usr/bin/python3
"""Connect the Lomiri power indicator to the WM891S rear camera's HIDL torch."""
from contextlib import ExitStack, contextmanager
import ctypes as C
import os
import signal
import subprocess
import sys

lib = C.CDLL("libgbinder.so.1")
ptr, string, integer = C.c_void_p, C.c_char_p, C.c_int

def binder(name, result, *args):
    func = getattr(lib, "gbinder_" + name)
    func.restype, func.argtypes = result, args
    return func

manager_new = binder("servicemanager_new", ptr, string)
service = binder("servicemanager_get_service_sync", ptr, ptr, string, C.POINTER(integer))
client_new = binder("client_new", ptr, ptr, string)
request_new = binder("client_new_request", ptr, ptr)
add_string = binder("local_request_append_hidl_string", ptr, ptr, string)
add_int = binder("local_request_append_int32", ptr, ptr, C.c_uint32)
call = binder("client_transact_sync_reply", ptr, ptr, C.c_uint32, ptr, C.POINTER(integer))
init_reader = binder("remote_reply_init_reader", None, ptr, ptr)
read_int = binder("reader_read_int32", integer, ptr, C.POINTER(integer))
read_bool = binder("reader_read_bool", integer, ptr, C.POINTER(integer))
read_object = binder("reader_read_object", ptr, ptr)
free_req = binder("local_request_unref", None, ptr)
free_reply = binder("remote_reply_unref", None, ptr)
free_object = binder("remote_object_unref", None, ptr)
free_client = binder("client_unref", None, ptr)
free_manager = binder("servicemanager_unref", None, ptr)

@contextmanager
def transact(client, method, append=None, value=None):
    request = request_new(client)
    reply = None
    try:
        if append:
            append(request, value)
        status = integer(-1)
        reply = call(client, method, request, C.byref(status))
        if not reply or status.value:
            raise RuntimeError(f"Camera binder call {method} failed ({status.value})")
        reader = (ptr * 6)()
        init_reader(reply, reader)
        for interface in ("HIDL", "camera"):
            code = integer(-1)
            if not read_int(reader, C.byref(code)) or code.value:
                raise RuntimeError(f"{interface} returned {code.value} for call {method}")
        yield reader
    finally:
        free_reply(reply)
        free_req(request)

@contextmanager
def rear_camera():
    # HAL versions and device name reported by the stock vendor provider.
    api = b"android.hardware.camera.provider@2.4::ICameraProvider"
    manager = manager_new(b"/dev/hwbinder")
    provider = device = None
    try:
        status = integer(-1)
        remote = service(manager, api + b"/internal/0", C.byref(status))
        if not remote:
            raise RuntimeError(f"Rear camera provider unavailable ({status.value})")
        provider = client_new(remote, api)
        with transact(provider, 4) as reader:
            supported = integer()
            if not read_bool(reader, C.byref(supported)) or not supported.value:
                raise RuntimeError("Camera provider does not support the torch")
        with transact(provider, 6, add_string, b"device@3.6/internal/0") as reader:
            remote = read_object(reader)
            if not remote:
                raise RuntimeError("Rear camera interface unavailable")
            device = client_new(remote, b"android.hardware.camera.device@3.2::ICameraDevice")
            free_object(remote)
        yield device
    finally:
        free_client(device)
        free_client(provider)
        free_manager(manager)

def set_torch(device, enabled):
    with transact(device, 3, add_int, int(enabled)):
        print("Rear torch " + ("on" if enabled else "off"), flush=True)

def stop(signum, frame):
    raise SystemExit(0)

def main():
    signal.signal(signal.SIGTERM, stop)
    if sys.argv[1:] == ["--check"]:
        with rear_camera():
            return
    if sys.argv[1:]:
        raise SystemExit("Expected --check or socket-activated operation")

    with ExitStack() as connections:
        device = None
        on = False
        try:
            while data := os.read(0, 64):
                for byte in data:
                    if byte not in b"01":
                        continue
                    try:
                        if device is None:
                            device = connections.enter_context(rear_camera())
                        requested = byte == ord("1")
                        set_torch(device, requested)
                        on = requested
                    except RuntimeError as error:
                        print(error, file=sys.stderr, flush=True)
                        if on and device is not None:
                            try:
                                set_torch(device, False)
                            except RuntimeError as off_error:
                                print(off_error, file=sys.stderr, flush=True)
                        connections.close()
                        device = None
                        on = False
                        # Ayatana updates its toggle after writing into the FIFO.
                        # Restore its initial off state if the HAL refused the write.
                        subprocess.run(["systemctl", "--user", "--no-block", "try-restart",
                                        "ayatana-indicator-power.service"], check=False)
        finally:
            if on and device is not None:
                set_torch(device, False)

if __name__ == "__main__":
    main()
