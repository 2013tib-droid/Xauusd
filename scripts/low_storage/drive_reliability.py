"""OA-NAT-03 and interrupted-transfer diagnostics on isolated synthetic lanes.

Every lane is its own owner-only private folder with its own OAuth grant, Drive folder
and synthetic window, so a new test window never touches the original diagnostic
installation. Commands are the ones of ``drive_diagnostic`` plus a read-only ``status``.

Optional, owner-approved extras:

* ``--trace PATH`` writes a sanitized JSON Lines record of every Drive exchange (kind,
  role, status, version, size, checksum prefix, byte ranges). It never records tokens,
  URLs, Drive IDs, e-mail addresses or file paths.
* ``--fault SPEC`` injects exactly one deterministic interruption into a synthetic
  upload: ``ACTION:ROLE:CHUNK[:BYTES]`` with ACTION ``cut`` (send BYTES of the body,
  then drop the connection), ``kill`` (send BYTES, then end the process, exit 75),
  ``drop`` (complete the request, then lose its response) or ``dropkill`` (complete
  the request, then end the process, exit 76). ROLE is ``one-byte``, ``multi-chunk``
  or ``publication``; CHUNK is the 0-based data request of that role in this process
  or ``final``.
"""
import argparse
from dataclasses import dataclass
import http.client
import json
import os
from pathlib import Path
import re
import socket
import ssl
import sys
import time
from urllib.parse import urlsplit

from . import drive_diagnostic as diagnostic
from .drive import API, CHUNK, UPLOAD, AuthorizationExpired, RemoteError, valid_journal_version
from .storage import canonical, drive_sha

LANES = ("a", "b", "c")
KILL_EXIT = 75
DROP_KILL_EXIT = 76
ROLES = ("empty", "one-byte", "multi-chunk", "publication")
FAULT_ACTIONS = ("cut", "kill", "drop", "dropkill")
FAULT_COMMANDS = ("upload", "interrupt", "resume")
SAFE_MESSAGES = {
    "Fault injection is limited to synthetic upload commands",
    "Separate explicit authorization required for this write",
    "Remote metadata conflicts with archive identity",
    "Remote object version differs from the pinned version",
    "Remote object changed during readback",
    "Remote object version did not settle",
    "Remote object version changed more than once while settling",
    "Remote metadata changed while settling",
    "A pinned archive object is never settled again",
    "Trace must be a new absolute file outside the lane folder",
    "Fault BYTES must be smaller than the planned request body",
}


def window_key():
    return drive_sha(canonical(diagnostic.FIXTURE))


def role_keys():
    key = window_key()
    keys = {drive_sha(canonical([key, role])): role for role in ROLES}
    keys[drive_sha(canonical([key, "reservation"]))] = "reservation"
    return keys


def lane_root(lane, base=None):
    if lane not in LANES:
        raise ValueError("Unknown synthetic lane")
    base = Path(base or os.environ["LOCALAPPDATA"]) / "XAUUSD QuantLab"
    return base / f"DriveOAuth-OA-NAT-03-{lane}"


# --------------------------------------------------------------------------- tracing


class Tracer:
    """Sanitized exchange log. Each event is flushed so a killed process keeps it."""

    def __init__(self, stream=None, *, clock=time.monotonic):
        self.stream, self.clock = stream, clock
        self.start = clock()
        self.events = []
        self.ids = {}
        self.sessions = {}
        self.keys = role_keys()

    def learn(self, state):
        """Map Drive IDs of this lane to roles from the saved local state."""
        if state.get("folder"):
            self.ids[state["folder"]] = "folder"
        for name in ("reservation", "pending_reservation"):
            if isinstance(state.get(name), dict) and state[name].get("id"):
                self.ids[state[name]["id"]] = "reservation"
        for role, file_id in ((state.get("plan") or {}).get("ids") or {}).items():
            self.ids[file_id] = role if role in ROLES else "other"
        for record in ((state.get("journal") or {}).get("objects") or {}).values():
            role = self.keys.get(record.get("key"))
            if role:
                self.ids[record["id"]] = role
                if record.get("session"):
                    self.sessions[record["session"]] = role

    def role_of(self, file_id):
        return self.ids.get(file_id, "other")

    def record(self, **event):
        for field in ("content_range", "server_range", "range"):
            if field in event and not re.fullmatch(r"bytes[ =](?:[0-9]+-[0-9]+|\*)(?:/(?:[0-9]+|\*))?",
                                                   str(event[field])):
                event[field] = None
        event = {"seq": len(self.events), "t_ms": round((self.clock() - self.start) * 1000), **event}
        self.events.append(event)
        if self.stream is not None:
            self.stream.write(json.dumps(event, sort_keys=True) + "\n")
            self.stream.flush()
        return event

    @staticmethod
    def kind(method, url, params):
        parsed = urlsplit(url)
        path = parsed.path
        if parsed.netloc != "www.googleapis.com":
            return "token" if "token" in path else "other-host"
        if method == "PUT":
            return "session-put"
        if path == urlsplit(UPLOAD).path:
            return f"upload-{(params or {}).get('uploadType', 'unknown')}"
        if path.endswith("/about"):
            return "about"
        if path.endswith("/generateIds"):
            return "allocate"
        if path.endswith("/permissions"):
            return "permissions"
        if path == urlsplit(f"{API}/files").path:
            return "create-folder" if method == "POST" else "list"
        if (params or {}).get("alt") == "media":
            return "media"
        return "metadata"

    def file_role(self, url):
        tail = urlsplit(url).path.rsplit("/", 1)[-1]
        if tail in ("permissions",):
            tail = urlsplit(url).path.rsplit("/", 2)[-2]
        return self.role_of(tail)

    def describe(self, info):
        if not isinstance(info, dict):
            return {}
        role = self.keys.get((info.get("appProperties") or {}).get("archiveKey"))
        if role and info.get("id"):
            self.ids[info["id"]] = role
        sha = info.get("sha256Checksum")
        def decimal(field):
            value = info.get(field)
            return value if re.fullmatch(r"[0-9]{1,20}", str(value)) else None

        trashed = info.get("trashed")
        return {"version": decimal("version"), "size": decimal("size"),
                "trashed": trashed if isinstance(trashed, bool) else None,
                "sha256_prefix": sha[:12] if re.fullmatch(r"[0-9a-fA-F]{64}", str(sha)) else None}


class TracingExchange:
    def __init__(self, inner, tracer):
        self.inner, self.tracer = inner, tracer

    def __call__(self, method, url, *, headers, params, document, data):
        tracer = self.tracer
        kind = tracer.kind(method, url, params)
        event = {"kind": kind, "method": method}
        if kind == "session-put":
            event["role"] = tracer.sessions.get(url, "other")
            event["content_range"] = headers.get("Content-Range")
            event["body_bytes"] = len(data or b"")
        elif kind in ("metadata", "media", "permissions"):
            event["role"] = tracer.file_role(url)
            if kind == "media":
                event["range"] = headers.get("Range")
        elif kind.startswith("upload-") and isinstance(document, dict):
            event["role"] = tracer.keys.get((document.get("appProperties") or {}).get("archiveKey"), "other")
            if document.get("id"):
                tracer.ids[document["id"]] = event["role"]
        try:
            response = self.inner(method, url, headers=headers, params=params, document=document, data=data)
        except Exception as error:
            tracer.record(**event, outcome=type(error).__name__)
            raise
        event["status"] = response.status
        if kind == "upload-resumable" and "location" in response.headers:
            tracer.sessions[response.headers["location"]] = event.get("role", "other")
        if kind == "session-put" and "range" in response.headers:
            event["server_range"] = response.headers["range"]
        if kind in ("metadata", "session-put", "upload-resumable", "upload-multipart") and response.document:
            event.update(tracer.describe(response.document))
        if kind == "media":
            event["content_range"] = response.headers.get("content-range")
            event["body_bytes"] = len(response.data)
        tracer.record(**event)
        return response


class TracingStore:
    """Forward to the real store and keep the tracer's role map current."""

    def __init__(self, store, tracer):
        self._store, self._tracer = store, tracer

    def load(self):
        state = self._store.load()
        self._tracer.learn(state)
        return state

    def save(self, state):
        self._store.save(state)
        self._tracer.learn(state)

    def __getattr__(self, name):
        return getattr(self._store, name)


# --------------------------------------------------------------------------- faults


@dataclass(frozen=True)
class FaultPlan:
    action: str
    role: str
    chunk: object
    cut: int = 0

    @classmethod
    def parse(cls, spec):
        parts = spec.split(":")
        if len(parts) not in (3, 4) or parts[0] not in FAULT_ACTIONS \
                or parts[1] not in ("one-byte", "multi-chunk", "publication"):
            raise ValueError("Invalid fault specification")
        chunk = parts[2] if parts[2] == "final" else int(parts[2])
        if chunk != "final" and chunk < 0:
            raise ValueError("Invalid fault chunk")
        cutting = parts[0] in ("cut", "kill")
        if cutting != (len(parts) == 4):
            raise ValueError("cut and kill need BYTES; drop and dropkill take none")
        cut = int(parts[3]) if cutting else 0
        if cutting and cut <= 0:
            raise ValueError("BYTES must be positive")
        return cls(parts[0], parts[1], chunk, cut)


def send_partial(url, headers, body, *, timeout=30, connection=None):
    """Send request headers and only ``body`` (a prefix), then abort the connection."""
    parsed = urlsplit(url)
    if connection is None:
        if any(os.environ.get(name) for name in ("HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy")):
            raise RemoteError("Fault injection refuses proxied connections")
        if (parsed.scheme, parsed.netloc) != ("https", "www.googleapis.com"):
            raise RemoteError("Fault injection needs the pinned HTTPS origin")
        connection = http.client.HTTPSConnection(parsed.hostname, 443, timeout=timeout,
                                                 context=ssl.create_default_context())
    try:
        connection.putrequest("PUT", parsed.path + (f"?{parsed.query}" if parsed.query else ""),
                              skip_accept_encoding=True)
        for name, value in headers.items():
            connection.putheader(name, value)
        connection.endheaders()
        connection.send(body)
        # Leave time for the prefix to leave the socket, then end the request stream early.
        time.sleep(1)
        try:
            connection.sock.shutdown(socket.SHUT_WR)
        except OSError:
            pass
    finally:
        connection.close()


class FaultExchange:
    """Inject one planned interruption into the session PUTs of one role."""

    def __init__(self, inner, plan, tracer, *, partial=send_partial, terminate=os._exit):
        self.inner, self.plan, self.tracer = inner, plan, tracer
        self.partial, self.terminate = partial, terminate
        self.counts = {}
        self.fired = False

    def due(self, url, headers, data):
        if self.fired or not data:
            return False
        role = self.tracer.sessions.get(url)
        if role != self.plan.role:
            return False
        index = self.counts.get(role, 0)
        self.counts[role] = index + 1
        if self.plan.chunk == "final":
            match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", headers.get("Content-Range", ""))
            return bool(match) and int(match[2]) + 1 == int(match[3])
        return index == self.plan.chunk

    def __call__(self, method, url, *, headers, params, document, data):
        if method != "PUT" or not self.due(url, headers, data):
            return self.inner(method, url, headers=headers, params=params, document=document, data=data)
        self.fired = True
        plan = self.plan
        if plan.action in ("cut", "kill"):
            if plan.cut >= len(data):
                raise RemoteError("Fault BYTES must be smaller than the planned request body")
            self.tracer.record(kind="fault", action=plan.action, role=plan.role,
                               content_range=headers.get("Content-Range"), sent_bytes=plan.cut)
            self.partial(url, headers, data[:plan.cut])
            if plan.action == "kill":
                self.tracer.record(kind="fault-exit", code=KILL_EXIT)
                self.terminate(KILL_EXIT)
            raise ConnectionError("Synthetic connection cut")
        response = self.inner(method, url, headers=headers, params=params, document=document, data=data)
        self.tracer.record(kind="fault", action=plan.action, role=plan.role,
                           content_range=headers.get("Content-Range"), lost_status=response.status)
        if plan.action == "dropkill":
            self.tracer.record(kind="fault-exit", code=DROP_KILL_EXIT)
            self.terminate(DROP_KILL_EXIT)
        raise ConnectionError("Synthetic response lost")


# --------------------------------------------------------------------------- state


def classify(state, remote):
    """Classify a lane from local state and read-only remote metadata.

    ``remote(file_id)`` returns Drive metadata or None. Nothing is written.
    """
    if not state.get("folder"):
        return {"window": "NO_FOLDER", "roles": {}}
    if not state.get("reservation_id"):
        return {"window": "NO_WINDOW", "roles": {}}
    plan = (state.get("plan") or {}).get("ids") or {}
    if not state.get("reservation") or not plan:
        return {"window": "RESERVATION_INCOMPLETE", "roles": {}}
    records = (state.get("journal") or {}).get("objects") or {}
    keys = {role: drive_sha(canonical([window_key(), role])) for role in ROLES}
    roles = {}
    for role in ROLES:
        record = records.get(keys[role])
        info = remote(plan[role]) if role in plan else None
        if record is not None and (not plan.get(role) or record.get("id") != plan[role]
                                     or record.get("key") != keys[role] or not valid_journal_version(record)):
            roles[role] = "journal-conflict"
        elif info is not None and record is not None and (
                info.get("id") != plan[role] or info.get("parents") != [state["folder"]]
                or (info.get("appProperties") or {}).get("archiveKey") != keys[role]
                or not re.fullmatch(r"[0-9]+", str(info.get("version")))
                or str(info.get("size")) != str(record["bytes"])
                or info.get("sha256Checksum") not in (None, record["sha256"])
                or info.get("trashed") is not False):
            roles[role] = "remote-conflict"
        elif record is None:
            roles[role] = "absent" if info is None else "unrecorded-remote"
        elif record.get("version"):
            if info is None:
                roles[role] = "pinned-missing"
            elif str(info.get("version")) != record["version"]:
                roles[role] = "pinned-version-drift"
            else:
                roles[role] = "pinned"
        elif info is None and record.get("settle_base") is not None:
            # Observed while settling (OA-NAT-03), then gone before its pin.
            roles[role] = "anchored-missing"
        elif info is not None:
            roles[role] = "remote-unpinned"
        elif record.get("session"):
            roles[role] = "session-open"
        else:
            roles[role] = "planned"
    values = set(roles.values())
    data_pinned = all(roles[role] == "pinned" for role in ROLES if role != "publication")
    if values & {"journal-conflict", "remote-conflict", "unrecorded-remote", "pinned-missing", "anchored-missing"} \
            or (state.get("published") and values != {"pinned"}):
        window = "INCONSISTENT"
    elif "pinned-version-drift" in values:
        window = "VERSION_DRIFT"
    elif data_pinned:
        published = state.get("published") and roles["publication"] == "pinned"
        window = "PUBLISHED" if published else "UPLOADED_NOT_PUBLISHED"
    elif "session-open" in values:
        window = "TRANSFER_INCOMPLETE"
    elif "remote-unpinned" in values:
        window = "UNCONFIRMED_REMOTE_COMPLETE"
    elif values == {"absent"}:
        window = "RESERVED"
    else:
        window = "TRANSFER_INCOMPLETE"
    return {"window": window, "roles": roles}


INCOMPLETE = {"TRANSFER_INCOMPLETE", "UNCONFIRMED_REMOTE_COMPLETE", "UPLOADED_NOT_PUBLISHED"}


def outcome(exit_code, before, after):
    """Name what one write command did, from its exit code and the lane state around it."""
    if exit_code in (KILL_EXIT, DROP_KILL_EXIT, 3):
        return "INTERRUPTED_AS_PLANNED"
    recovering = before in INCOMPLETE or before == "VERSION_DRIFT"
    if exit_code == 0:
        if after != "PUBLISHED":
            return "FALSE_SUCCESS"
        return "RECOVERY_SUCCEEDED" if recovering else "TRANSFER_SUCCEEDED"
    if after == "PUBLISHED" and before != "PUBLISHED":
        return "UNREPORTED_PUBLICATION"
    return "RECOVERY_FAILED" if recovering else "TRANSFER_FAILED"


def status(store, exchange, *, run_state=None):
    """Read-only lane classification with a bound, non-writing client."""
    state = run_state if run_state is not None else store.load()
    if not state or not state.get("token"):
        raise AuthorizationExpired("Lane is not authorized")
    from .drive import DriveConfig
    from .oauth_windows import TokenProvider, desktop_client

    client = desktop_client(store.client())
    if state.get("client_id") != client["installed"]["client_id"]:
        raise RemoteError("Original OAuth client required")

    def bound(token_provider):
        return diagnostic.BoundDrive(DriveConfig(state.get("folder") or "root", token_provider),
                                     exchange, state)

    def validate(token):
        diagnostic.account(bound(lambda: token), state["email"], state.get("owner"))

    provider = TokenProvider(store, state, client, exchange, validate)
    drive = bound(provider)
    diagnostic.account(drive, state["email"], state["owner"])
    if state.get("folder"):
        drive.verify_private()
    result = classify(state, drive.metadata)
    return "LANE_STATUS " + json.dumps(result, sort_keys=True, separators=(",", ":"))


# --------------------------------------------------------------------------- CLI


def refusal(error):
    """A refusal line that never carries paths, identifiers or endpoint payloads."""
    name = type(error).__name__
    message = str(error)
    if (isinstance(error, RemoteError) and type(error).__module__.startswith("scripts.low_storage")
            and message in SAFE_MESSAGES):
        return f"LANE_REFUSED class={name} reason={message}"
    return f"LANE_REFUSED class={name}"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--lane", required=True, choices=LANES)
    parser.add_argument("command", choices=("preflight", "authorize", "inspect", "provision", "upload",
                                           "interrupt", "resume", "refresh", "reconcile", "restore", "status"))
    parser.add_argument("--approve", choices=(*diagnostic.WRITE_GRANTS.values(), diagnostic.RESTORE_GRANT))
    parser.add_argument("--target")
    parser.add_argument("--trace", help="new JSON Lines file for the sanitized exchange trace")
    parser.add_argument("--fault", help="ACTION:ROLE:CHUNK[:BYTES], upload/interrupt/resume only")
    args = parser.parse_args(argv)
    trace_stream = None
    try:
        plan = FaultPlan.parse(args.fault) if args.fault else None
        if plan and args.command not in FAULT_COMMANDS:
            raise RemoteError("Fault injection is limited to synthetic upload commands")
        if args.command in diagnostic.WRITE_GRANTS and args.approve != diagnostic.WRITE_GRANTS[args.command]:
            raise RemoteError("Separate explicit authorization required for this write")
        from .http_transport import HttpsTransport
        from .oauth_windows import WindowsStore
        from .storage import Admission

        root = lane_root(args.lane)
        store = WindowsStore(root)
        admission = Admission(Path(os.environ["SystemDrive"] + "\\"), store.root, store.root, diagnostic.BUDGET, 0)
        if args.trace:
            trace_path = Path(args.trace)
            if not trace_path.is_absolute() or root in trace_path.resolve().parents:
                raise RemoteError("Trace must be a new absolute file outside the lane folder")
            trace_stream = trace_path.open("x", encoding="utf-8")
        tracer = Tracer(trace_stream)
        tracer.record(kind="start", lane=args.lane, command=args.command, fault=args.fault,
                      utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        traced_store = TracingStore(store, tracer)
        transport = HttpsTransport()
        if plan:
            transport = FaultExchange(transport, plan, tracer)
        exchange = TracingExchange(transport, tracer)
        if args.command == "preflight":
            print(diagnostic.run(args.command, traced_store, None, admission))
            return 0
        with store.locked():
            if args.command == "status":
                result = status(traced_store, exchange)
            else:
                if args.command in {"authorize", "reauthorize"} and not sys.stdin.isatty():
                    raise AuthorizationExpired("An interactive terminal is required")
                email = input("Expected Google account email (local only): ") if args.command == "authorize" else None
                result = diagnostic.run(args.command, traced_store, exchange, admission, grant=args.approve,
                                        expected_email=email, target=args.target)
            tracer.record(kind="result", result=result.split(" ", 1)[0])
            print(result)
    except diagnostic.Interrupted:
        print("SYNTHETIC_INTERRUPTED_RUN_RESUME")
        return 3
    except diagnostic.TokenEndpointUnavailable:
        print("TOKEN_ENDPOINT_UNAVAILABLE_RETRY", file=sys.stderr)
        return diagnostic.TOKEN_ENDPOINT_RETRY_EXIT
    except KeyboardInterrupt:
        print("CANCELLED", file=sys.stderr)
        return 2
    except Exception as error:
        print(refusal(error), file=sys.stderr)
        return 2
    finally:
        if trace_stream is not None:
            trace_stream.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
