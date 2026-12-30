"""A finished job as an RO-Crate: its provenance in one zip file (#58).

The crate follows RO-Crate 1.1 and the Process Run Crate profile
(https://w3id.org/ro/wfrun/process/0.5): the root dataset mentions one
CreateAction (the run), whose instrument is the tool (a SoftwareApplication,
with the environment's lock file as its software requirement), whose object
is the inputs (PropertyValues), whose result is the outputs (Files, with
their SHA-256), whose agent is the user, with the start and end times and
whether it succeeded. The outputs are in outputs/, the logs in logs/.
"""

from __future__ import annotations

import json
import tempfile
import zipfile
from pathlib import PurePosixPath
from typing import IO, Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import ConflictError
from app.models.artifact import Artifact
from app.models.job import Job, JobEvent, JobInput, JobLog
from app.models.tool import Tool
from app.models.user import User
from app.storage import get_storage

FINISHED = ("succeeded", "failed", "timed_out", "cancelled")
CONTEXT = "https://w3id.org/ro/crate/1.1/context"
PROFILE = {
    "@id": "https://w3id.org/ro/wfrun/process/0.5",
    "@type": "CreativeWork",
    "name": "Process Run Crate",
    "version": "0.5",
}
STATUS = {"succeeded": "CompletedActionStatus"}


def _iso(value) -> str | None:
    return value.isoformat() if value else None


def _value(v: Any) -> Any:
    return v if isinstance(v, str | int | float | bool) else json.dumps(v, sort_keys=True)


def build(db: Session, job: Job) -> IO[bytes]:
    """The crate of a finished job, as a temporary zip file (rewound)."""
    if job.status not in FINISHED:
        raise ConflictError(f"The job is {job.status}: a crate is made once it has finished.")
    tool = db.get(Tool, job.tool_id)
    job_input = db.query(JobInput).filter(JobInput.job_id == job.id).first()
    artifacts = db.query(Artifact).filter(Artifact.job_id == job.id).all()
    user = db.get(User, job.user_id) if job.user_id else None
    env_event = (
        db.query(JobEvent)
        .filter(JobEvent.job_id == job.id, JobEvent.event_type == "env.resolved")
        .order_by(JobEvent.created_at.desc())
        .first()
    )

    # The licence of the crate's contents: RO_CRATE_LICENSE (a URL), or a note
    # that none was set.
    if settings.ro_crate_license:
        license_id = settings.ro_crate_license
        license_entity = {"@id": license_id, "@type": "CreativeWork", "name": license_id}
    else:
        license_id = "#license"
        license_entity = {
            "@id": license_id,
            "@type": "CreativeWork",
            "name": "No licence set",
            "description": "The deployment has not set RO_CRATE_LICENSE: ask its operator "
            "before reusing these contents.",
        }
    action_id = f"#run-{job.public_id}"
    tool_id = f"#tool-{tool.slug}" if tool else "#tool"
    graph: list[dict[str, Any]] = []
    files: list[dict[str, Any]] = []

    tool_entity: dict[str, Any] = {
        "@id": tool_id,
        "@type": "SoftwareApplication",
        "name": tool.name if tool else "unknown tool",
        "identifier": tool.slug if tool else None,
        "description": tool.description if tool else None,
    }
    if tool and tool.version:
        tool_entity["softwareVersion"] = tool.version
    if env_event and env_event.payload_json:
        env = env_event.payload_json
        if env.get("image"):
            name = f"{env.get('manager')} image {env['image']}"
        elif env.get("lock_file"):
            name = f"{env.get('manager')} environment ({env['lock_file']})"
        else:
            name = f"{env.get('manager')} ({env.get('jar') or env.get('binary') or 'tool'})"
        if env.get("environment"):
            name += f", {env['environment']}"
        # What pins the software: an image digest, a lock file, the jar or binary.
        sha = env.get("lock_sha256") or env.get("jar_sha256") or env.get("binary_sha256")
        identifier = env.get("image_digest") or (f"sha256:{sha}" if sha else None)
        entity = {"@id": "#environment", "@type": "SoftwareApplication", "name": name}
        if identifier:
            entity["identifier"] = identifier
        graph.append(entity)
        tool_entity["softwareRequirements"] = {"@id": "#environment"}
    graph.append({k: v for k, v in tool_entity.items() if v is not None})

    inputs = dict(job_input.input_json) if job_input and job_input.input_json else {}
    for name, value in inputs.items():
        graph.append(
            {
                "@id": f"#input-{name}",
                "@type": "PropertyValue",
                "name": name,
                "value": _value(value),
            }
        )

    names_used = set()
    for art in artifacts:
        name = PurePosixPath(art.file_name or art.id).name
        if name in names_used:
            name = f"{art.id}-{name}"
        names_used.add(name)
        path = f"outputs/{name}"
        files.append({"path": path, "artifact": art})
        entity = {"@id": path, "@type": "File", "name": art.logical_name or name}
        if art.size_bytes is not None:
            entity["contentSize"] = art.size_bytes
        if art.mime_type:
            entity["encodingFormat"] = art.mime_type
        if art.sha256:
            entity["identifier"] = f"sha256:{art.sha256}"
        graph.append(entity)

    logs: dict[str, str] = {}
    for log in db.query(JobLog).filter(JobLog.job_id == job.id).order_by(JobLog.chunk_index).all():
        logs[log.stream_type] = logs.get(log.stream_type, "") + (log.content or "")
    for stream in logs:
        graph.append(
            {
                "@id": f"logs/{stream}.txt",
                "@type": "File",
                "name": f"The job's {stream}",
                "encodingFormat": "text/plain",
            }
        )

    action: dict[str, Any] = {
        "@id": action_id,
        "@type": "CreateAction",
        "name": f"Job {job.public_id} of {tool.name if tool else 'a tool'}",
        "instrument": {"@id": tool_id},
        "object": [{"@id": f"#input-{n}"} for n in inputs],
        "result": [{"@id": f["path"]} for f in files],
        "actionStatus": "http://schema.org/" + STATUS.get(job.status, "FailedActionStatus"),
    }
    if _iso(job.started_at):
        action["startTime"] = _iso(job.started_at)
    if _iso(job.finished_at or job.cancelled_at):
        action["endTime"] = _iso(job.finished_at or job.cancelled_at)
    if job.status != "succeeded":
        action["error"] = job.failure_reason or f"The job ended as {job.status}."
    if user:
        graph.append(
            {
                "@id": f"mailto:{user.email}",
                "@type": "Person",
                "name": user.display_name or user.email,
                "email": user.email,
            }
        )
        action["agent"] = {"@id": f"mailto:{user.email}"}
    graph.append(action)

    root = {
        "@id": "./",
        "@type": "Dataset",
        "name": f"{settings.project_name} job {job.public_id}",
        "description": f"Provenance of job {job.public_id}: its inputs, tool, environment, "
        "outputs and logs.",
        "datePublished": _iso(job.finished_at or job.cancelled_at or job.created_at),
        "conformsTo": [{"@id": PROFILE["@id"]}],
        "license": {"@id": license_id},
        "mentions": [{"@id": action_id}],
        "hasPart": [{"@id": f["path"]} for f in files] + [{"@id": f"logs/{s}.txt"} for s in logs],
    }
    descriptor = {
        "@id": "ro-crate-metadata.json",
        "@type": "CreativeWork",
        "conformsTo": {"@id": "https://w3id.org/ro/crate/1.1"},
        "about": {"@id": "./"},
    }
    metadata = {"@context": CONTEXT, "@graph": [descriptor, root, PROFILE, license_entity, *graph]}

    out = tempfile.SpooledTemporaryFile(max_size=32 * 1024 * 1024)
    storage = get_storage()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("ro-crate-metadata.json", json.dumps(metadata, indent=2))
        for f in files:
            art = f["artifact"]
            if not art.storage_key:
                continue
            try:
                with storage.open(art.storage_key) as src, zf.open(f["path"], "w") as dst:
                    while chunk := src.read(1 << 16):
                        dst.write(chunk)
            except FileNotFoundError:
                continue
        for stream, text in logs.items():
            zf.writestr(f"logs/{stream}.txt", text)
    out.seek(0)
    return out
