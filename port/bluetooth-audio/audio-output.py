"""Expose a connected A2DP speaker as a normal PulseAudio stereo output."""
import contextlib
import os
import re
import selectors
import signal
import socket
import subprocess
import sys
import time


def pulse(*args):
    return subprocess.check_output(["pactl", *args], text=True).strip()


def move_inputs(source, destination):
    sinks = {row.split("\t")[1]: row.split("\t")[0] for row in pulse("list", "short", "sinks").splitlines()}
    for row in pulse("list", "short", "sink-inputs").splitlines():
        index, sink = row.split("\t")[:2]
        if sink == sinks.get(source):
            subprocess.run(["pactl", "move-sink-input", index, destination], check=False)


@contextlib.contextmanager
def output(rate):
    name = "onn_bluetooth_stereo"
    original = pulse("get-default-sink")
    module = pulse("load-module", "module-null-sink", "sink_name=" + name,
                   "sink_properties=device.description=Bluetooth_Stereo", "format=s16le",
                   "channels=2", "rate=" + str(rate))
    try:
        pulse("set-default-sink", name)
        move_inputs(original, name)
        with subprocess.Popen(["parec", "--raw", "--format=s16le", "--channels=2",
                               "--rate=" + str(rate), "--latency-msec=50", "--device=" + name + ".monitor"],
                              stdout=subprocess.PIPE) as recorder:
            try:
                yield recorder.stdout
            finally:
                recorder.terminate()
    finally:
        try:
            if pulse("get-default-sink") == name:
                pulse("set-default-sink", original)
            move_inputs(name, pulse("get-default-sink"))
        finally:
            pulse("unload-module", module)


def stream(sock, recording):
    with selectors.DefaultSelector() as events:
        events.register(sock, selectors.EVENT_READ)
        events.register(recording, selectors.EVENT_READ)
        while True:
            for key, _ in events.select():
                if key.fileobj == sock:
                    # The audio port sends a STOP line or closes when the transport disappears.
                    return
                data = os.read(recording.fileno(), 8192)
                if not data:
                    return
                sock.sendall(data)


def main():
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    while True:
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
                sock.connect(sys.argv[1])
                with sock.makefile("rb", buffering=0) as status:
                    while command := status.readline(48):
                        if not command.endswith(b"\n"):
                            raise ValueError("Incomplete audio status")
                        match = re.fullmatch(rb"READY (44100|48000)\n", command)
                        if match:
                            with output(int(match[1])) as recording:
                                stream(sock, recording)
        except (FileNotFoundError, ConnectionRefusedError):
            pass
        except (OSError, ValueError, subprocess.CalledProcessError) as error:
            print(f"Bluetooth audio output: {error}", file=sys.stderr, flush=True)
        time.sleep(1)


if __name__ == "__main__":
    main()
