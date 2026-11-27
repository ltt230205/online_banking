from urllib.parse import quote

from fastapi import Response

from app.domain.models.tai_lieu import ExportFile


def tra_tep(tep: ExportFile) -> Response:
    disposition = "inline" if tep.inline else "attachment"
    ascii_name = tep.filename.encode("ascii", "ignore").decode() or "export"
    return Response(
        content=tep.content, media_type=tep.media_type,
        headers={"Content-Disposition": f"{disposition}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(tep.filename)}"},
    )
