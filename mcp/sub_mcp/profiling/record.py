"""Runs a command while a second program records, such as tcpdump: record.py RECORDER... -- COMMAND...

A step of a pipeline starts it, so it imports nothing of the server. It ends with the exit code of the command.
"""

import signal
import subprocess
import sys
import tempfile
import time

START_SECONDS = 5
END_SECONDS = 30  # ftrace writes its file only at the end
READY = {"tcpdump": "listening on", "trace-cmd": "Hit Ctrl^C", "bpftrace": "Attach"}  # what a recorder says when it has started


def text_of(file) -> str:
    file.seek(0)
    return file.read().decode(errors="replace")


def output_of(recorder: list[str]) -> str:
    """Return what the recorder has written into the file of its option -o. bpftrace says only there that it has started."""
    try:
        with open(recorder[recorder.index("-o") + 1], "rb") as file:
            return text_of(file)
    except (OSError, ValueError, IndexError):
        return ""


def main() -> int:
    split = sys.argv.index("--")
    recorder, command = sys.argv[1:split], sys.argv[split + 1 :]
    ready = next((text for name, text in READY.items() if recorder[0].endswith(name)), "")
    in_file = recorder[0].endswith("bpftrace")
    with tempfile.TemporaryFile() as messages:

        def started() -> bool:
            return ready in text_of(messages) or (in_file and ready in output_of(recorder))

        output = messages if ready else subprocess.DEVNULL
        recording = subprocess.Popen(recorder, stdin=subprocess.DEVNULL, stdout=output, stderr=messages)
        deadline = time.monotonic() + START_SECONDS
        # Another recorder than those in READY says nothing and only has to stay alive for a moment.
        while recording.poll() is None and (not ready or not started()) and time.monotonic() < deadline:
            time.sleep(0.05)
            if not ready:
                break
        if recording.poll() is not None:
            print(f"{recorder[0]} could not record: {text_of(messages).strip()}", file=sys.stderr)
            return 126
        if ready and not started():
            print(f"{recorder[0]} has not said in {START_SECONDS} s that it records, so the beginning can be missing.", file=sys.stderr)
        try:
            code = subprocess.run(command, stdin=subprocess.DEVNULL).returncode
        except OSError as exc:
            print(f"Cannot run {command[0]}: {exc.strerror}", file=sys.stderr)
            code = 127
        if "tcpdump" in recorder[0]:
            time.sleep(0.3)  # the last packets are still on their way to tcpdump
        recording.send_signal(signal.SIGINT)
        try:
            recording.wait(END_SECONDS)
        except subprocess.TimeoutExpired:
            recording.kill()
    return code if code >= 0 else 128 - code


if __name__ == "__main__":
    sys.exit(main())
