"""Voice notes: secure audio recording/upload, draft linking on task/project creation, and visibility-checked streaming."""

import hashlib
import os
import secrets
import shutil
from pathlib import Path

from fastapi import Request, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, Forbidden, NotFound
from app.modules.audit import service as audit
from app.modules.org.models import Employee
from app.modules.rbac.policy import Principal
from app.modules.tasks import attachments as att
from app.modules.tasks.models import Project, Task, VoiceNote

VALID_PURPOSES = ("description", "special_note", "general")

# extension -> (mime type)
ALLOWED_AUDIO: dict[str, str] = {
    ".webm": "audio/webm",
    ".ogg": "audio/ogg",
    ".opus": "audio/opus",
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".mp4": "audio/mp4",
    ".3gp": "audio/3gpp",
    ".aac": "audio/aac",
    ".flac": "audio/flac",
}


def _valid_audio_signature(ext: str, data: bytes) -> bool:
    if len(data) < 4:
        return False
    if ext == ".webm":
        return data.startswith(b"\x1a\x45\xdf\xa3")
    if ext in (".ogg", ".opus"):
        return data.startswith(b"OggS")
    if ext == ".wav":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WAVE"
    if ext == ".mp3":
        return data.startswith(b"ID3") or (data[0] == 0xFF and (data[1] & 0xE0) == 0xE0)
    if ext in (".m4a", ".mp4", ".3gp"):
        return len(data) >= 8 and data[4:8] == b"ftyp"
    if ext == ".aac":
        return data.startswith(b"ADIF") or (data[0] == 0xFF and (data[1] & 0xF6) == 0xF0)
    if ext == ".flac":
        return data.startswith(b"fLaC")
    return False


def _extension_for(file: UploadFile) -> tuple[str, str]:
    name = att.clean_name(file.filename or "voice-note.webm")
    ext = os.path.splitext(name)[1].lower()
    if not ext and file.content_type:
        ct = file.content_type.split(";")[0].strip().lower()
        ct_map = {
            "audio/webm": ".webm",
            "video/webm": ".webm",
            "audio/ogg": ".ogg",
            "application/ogg": ".ogg",
            "audio/opus": ".opus",
            "audio/wav": ".wav",
            "audio/wave": ".wav",
            "audio/x-wav": ".wav",
            "audio/mpeg": ".mp3",
            "audio/mp3": ".mp3",
            "audio/mp4": ".m4a",
            "audio/x-m4a": ".m4a",
            "audio/3gpp": ".3gp",
            "video/3gpp": ".3gp",
            "audio/aac": ".aac",
            "audio/flac": ".flac",
        }
        ext = ct_map.get(ct, "")
        if ext:
            name = f"{name}{ext}"
    return name, ext


def serialize(db: Session, vn: VoiceNote, *, names: dict[int, str] | None = None) -> dict:
    if names is not None:
        uploader = names.get(vn.uploaded_by_user_id)
    else:
        uploader = db.scalar(select(Employee.full_name).where(Employee.user_id == vn.uploaded_by_user_id))
    return {
        "id": vn.id,
        "purpose": vn.purpose,
        "name": vn.original_name,
        "mime_type": vn.mime_type,
        "size_bytes": vn.size_bytes,
        "duration_seconds": vn.duration_seconds,
        "uploaded_by": uploader,
        "uploaded_by_user_id": vn.uploaded_by_user_id,
        "task_id": vn.task_id,
        "project_id": vn.project_id,
        "at": vn.created_at.isoformat() + "Z",
    }


def list_for_task(db: Session, task_id: int) -> list[dict]:
    rows = list(db.scalars(select(VoiceNote).where(VoiceNote.task_id == task_id).order_by(VoiceNote.id)))
    if not rows:
        return []
    uids = {r.uploaded_by_user_id for r in rows}
    names = dict(db.execute(select(Employee.user_id, Employee.full_name).where(Employee.user_id.in_(uids))).all())
    return [serialize(db, r, names=names) for r in rows]


def list_for_project(db: Session, project_id: int) -> list[dict]:
    rows = list(db.scalars(select(VoiceNote).where(VoiceNote.project_id == project_id).order_by(VoiceNote.id)))
    if not rows:
        return []
    uids = {r.uploaded_by_user_id for r in rows}
    names = dict(db.execute(select(Employee.user_id, Employee.full_name).where(Employee.user_id.in_(uids))).all())
    return [serialize(db, r, names=names) for r in rows]


async def save_upload(
    db: Session,
    p: Principal,
    file: UploadFile,
    request: Request,
    *,
    purpose: str = "description",
    duration_seconds: int | None = None,
    task_id: int | None = None,
    project_id: int | None = None,
) -> VoiceNote:
    from app.modules.tasks import projects as proj_mod
    from app.modules.tasks import service as task_service

    if purpose not in VALID_PURPOSES:
        raise AppError("INVALID_PURPOSE", f"Voice note purpose must be one of: {', '.join(VALID_PURPOSES)}", 422)
    if task_id is not None and project_id is not None:
        raise AppError("INVALID_TARGET", "Attach a voice note to either a task or a project", 422)

    target_task: Task | None = None
    target_project: Project | None = None
    company_id: int | None = p.employee.company_id if p.employee else None

    if task_id is not None:
        target_task = task_service.get_visible_task(db, p, task_id)
        can_add = (
            task_service.is_leadership(p)
            or task_service.can_manage(p, target_task, "task.edit")
            or p.has("task.create")
            or p.has("task.assign")
            or (p.employee is not None and target_task.assigned_by_id == p.employee.id)
        )
        if not can_add:
            raise Forbidden("You cannot attach voice notes to this task")
        company_id = target_task.company_id
    elif project_id is not None:
        target_project = proj_mod.visible_project(db, p, project_id)
        if not (proj_mod.is_leadership(p) or p.has("project.manage") or p.has("task.create")):
            raise Forbidden("You cannot attach voice notes to this project")
        company_id = target_project.company_id
    else:
        if not (p.has("task.create") or p.has("task.assign") or p.has("project.manage")):
            raise Forbidden("Only task or project assigners can record draft voice notes")

    name, ext = _extension_for(file)
    if ext not in ALLOWED_AUDIO:
        raise AppError("FILE_TYPE_NOT_ALLOWED", f"Allowed audio types: {', '.join(sorted(ALLOWED_AUDIO))}", 415)

    limit = get_settings().max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise AppError("FILE_TOO_LARGE", f"Audio files can be at most {get_settings().max_upload_mb} MB", 413)
    if not data:
        raise AppError("EMPTY_FILE", "The audio recording is empty", 422)
    if not _valid_audio_signature(ext, data):
        raise AppError("FILE_CONTENT_MISMATCH", "The file content does not match a valid audio format", 415)

    mime = ALLOWED_AUDIO[ext]
    key = secrets.token_hex(20)
    target = att.path_for(key)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)

    clean_dur = max(0, min(int(duration_seconds), 86400)) if duration_seconds is not None else None
    vn = VoiceNote(
        company_id=company_id,
        task_id=target_task.id if target_task else None,
        project_id=target_project.id if target_project else None,
        purpose=purpose,
        uploaded_by_user_id=p.user.id,
        original_name=name,
        stored_key=key,
        mime_type=mime,
        size_bytes=len(data),
        duration_seconds=clean_dur,
        sha256=hashlib.sha256(data).hexdigest(),
    )
    db.add(vn)
    db.flush()

    if target_task:
        audit.log(db, p.user.id, "TASK_VOICE_NOTE_ADDED", "task", target_task.id,
                  after={"voice_note_id": vn.id, "purpose": purpose, "name": name, "size": len(data)},
                  request=request, task_id=target_task.id)
    elif target_project:
        audit.log(db, p.user.id, "PROJECT_VOICE_NOTE_ADDED", "project", target_project.id,
                  after={"voice_note_id": vn.id, "purpose": purpose, "name": name, "size": len(data)},
                  request=request)
    return vn


def validate_draft_ids(db: Session, p: Principal, voice_note_ids: list[int], *, allow_task_id: int | None = None, allow_project_id: int | None = None) -> list[VoiceNote]:
    if not voice_note_ids:
        return []
    unique_ids = list(dict.fromkeys(voice_note_ids))
    rows = list(db.scalars(select(VoiceNote).where(VoiceNote.id.in_(unique_ids))))
    by_id = {r.id: r for r in rows}
    out: list[VoiceNote] = []
    for vid in unique_ids:
        vn = by_id.get(vid)
        if vn is None:
            raise AppError("INVALID_VOICE_NOTE", "Attached voice note was not found", 422)
        if vn.task_id is not None and vn.task_id != allow_task_id:
            raise AppError("INVALID_VOICE_NOTE", "Voice note is already linked to another task", 422)
        if vn.project_id is not None and vn.project_id != allow_project_id:
            raise AppError("INVALID_VOICE_NOTE", "Voice note is already linked to another project", 422)
        if vn.task_id is None and vn.project_id is None and vn.uploaded_by_user_id != p.user.id:
            raise Forbidden("You cannot attach another user's draft voice note")
        out.append(vn)
    return out


def clone_for_task(db: Session, p: Principal, task: Task, source_notes: list[VoiceNote], request: Request | None = None) -> list[VoiceNote]:
    """Create separate VoiceNote records with independent stored files when assigning a task to multiple people."""
    if not source_notes:
        return []
    clones: list[VoiceNote] = []
    for vn in source_notes:
        new_key = secrets.token_hex(20)
        src_path = att.path_for(vn.stored_key)
        dst_path = att.path_for(new_key)
        if src_path.exists():
            dst_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_path, dst_path)
        copy = VoiceNote(
            company_id=task.company_id,
            task_id=task.id,
            project_id=None,
            purpose=vn.purpose,
            uploaded_by_user_id=vn.uploaded_by_user_id,
            original_name=vn.original_name,
            stored_key=new_key,
            mime_type=vn.mime_type,
            size_bytes=vn.size_bytes,
            duration_seconds=vn.duration_seconds,
            sha256=vn.sha256,
        )
        db.add(copy)
        clones.append(copy)
    db.flush()
    audit.log(db, p.user.id, "TASK_VOICE_NOTE_ADDED", "task", task.id,
              after={"count": len(clones), "purposes": [v.purpose for v in clones]},
              request=request, task_id=task.id)
    return clones


def link_to_task(db: Session, p: Principal, task: Task, voice_notes: list[VoiceNote], request: Request | None = None) -> None:
    linked = []
    for vn in voice_notes:
        changed = vn.task_id != task.id
        vn.task_id = task.id
        vn.project_id = None
        vn.company_id = task.company_id
        if changed:
            linked.append(vn)
    db.flush()
    if linked:
        audit.log(db, p.user.id, "TASK_VOICE_NOTE_ADDED", "task", task.id,
                  after={"count": len(linked), "purposes": [v.purpose for v in linked]},
                  request=request, task_id=task.id)


def link_to_project(db: Session, p: Principal, project: Project, voice_notes: list[VoiceNote], request: Request | None = None) -> None:
    linked = []
    for vn in voice_notes:
        changed = vn.project_id != project.id
        vn.project_id = project.id
        vn.task_id = None
        vn.company_id = project.company_id
        if changed:
            linked.append(vn)
    db.flush()
    if linked:
        audit.log(db, p.user.id, "PROJECT_VOICE_NOTE_ADDED", "project", project.id,
                  after={"count": len(linked), "purposes": [v.purpose for v in linked]},
                  request=request)


def ensure_visible(db: Session, p: Principal, vn: VoiceNote) -> None:
    from app.modules.tasks import projects as proj_mod
    from app.modules.tasks import service as task_service

    if vn.task_id is not None:
        task_service.get_visible_task(db, p, vn.task_id)
        return
    if vn.project_id is not None:
        proj_mod.visible_project(db, p, vn.project_id)
        return
    if vn.uploaded_by_user_id != p.user.id and not p.is_owner:
        raise NotFound("Voice note")


def file_path(vn: VoiceNote) -> Path:
    path = att.path_for(vn.stored_key)
    if not path.exists():
        raise NotFound("Voice note")
    return path


def delete_voice_note(db: Session, p: Principal, vn: VoiceNote, request: Request | None = None) -> None:
    from app.modules.tasks import projects as proj_mod
    from app.modules.tasks import service as task_service

    if vn.task_id is not None:
        t = task_service.get_visible_task(db, p, vn.task_id)
        if not (task_service.is_leadership(p) or vn.uploaded_by_user_id == p.user.id):
            raise Forbidden("Only leadership or the uploader can remove this task voice note")
        audit.log(db, p.user.id, "TASK_VOICE_NOTE_REMOVED", "task", t.id,
                  before={"voice_note_id": vn.id, "name": vn.original_name}, request=request, task_id=t.id)
    elif vn.project_id is not None:
        pr = proj_mod.visible_project(db, p, vn.project_id)
        if not (proj_mod.is_leadership(p) or vn.uploaded_by_user_id == p.user.id):
            raise Forbidden("Only leadership or the uploader can remove this project voice note")
        audit.log(db, p.user.id, "PROJECT_VOICE_NOTE_REMOVED", "project", pr.id,
                  before={"voice_note_id": vn.id, "name": vn.original_name}, request=request)
    elif vn.uploaded_by_user_id != p.user.id:
        raise Forbidden("You can only remove your own draft voice notes")

    path = att.path_for(vn.stored_key)
    stored_key = vn.stored_key
    db.delete(vn)
    db.flush()
    still_referenced = db.scalar(select(VoiceNote.id).where(VoiceNote.stored_key == stored_key).limit(1)) is not None
    if not still_referenced:
        try:
            if path.exists():
                path.unlink()
        except OSError:
            pass
