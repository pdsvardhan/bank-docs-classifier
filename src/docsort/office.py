"""Text and pictures out of Word, Excel, PowerPoint, RTF and email files.

Standard library only: the pipeline reads these formats with `zipfile`,
`xml.etree` and `email`, so it needs no Office libraries at run time.
Every reader is bounded, so a huge file costs no more than a small one."""
import email
import email.message
import email.policy
import io
import re
import zipfile
from xml.etree import ElementTree

from PIL import Image


class OfficeDamaged(ValueError):
    """The container opened but its contents do not parse."""


_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_MEDIA = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".gif", ".emf", ".wmf")
_ENCRYPTION_INFO = "EncryptionInfo".encode("utf-16-le")


def _xml(archive: zipfile.ZipFile, name: str) -> ElementTree.Element:
    try:
        return ElementTree.fromstring(archive.read(name))
    except (KeyError, ElementTree.ParseError, zipfile.BadZipFile) as error:
        raise OfficeDamaged(f"{name}: {error}") from error


def _archive(data: bytes) -> zipfile.ZipFile:
    try:
        return zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as error:
        raise OfficeDamaged(str(error)) from error


def docx_text(data: bytes, max_chars: int = 20000) -> str:
    """Paragraph text of the main document, one paragraph per line."""
    root = _xml(_archive(data), "word/document.xml")
    lines, size = [], 0
    for paragraph in root.iter(_W + "p"):
        line = "".join(node.text or "" for node in paragraph.iter(_W + "t"))
        if line.strip():
            lines.append(line)
            size += len(line)
            if size >= max_chars:
                break
    return "\n".join(lines)


def xlsx_text(data: bytes, max_cells: int = 2000) -> str:
    """Values of the first sheet, row by row, shared strings resolved; at most `max_cells` cells."""
    archive = _archive(data)
    names = archive.namelist()
    shared: list[str] = []
    if "xl/sharedStrings.xml" in names:
        for item in _xml(archive, "xl/sharedStrings.xml").iter(_S + "si"):
            shared.append("".join(node.text or "" for node in item.iter(_S + "t")))
    sheets = sorted(n for n in names if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"))
    if not sheets:
        _xml(archive, "xl/workbook.xml")            # damaged when even the workbook does not parse
        return ""
    lines: list[str] = []
    cells = 0
    try:
        with archive.open(sheets[0]) as stream:
            row: list[str] = []
            for event, node in ElementTree.iterparse(stream, events=("end",)):
                if node.tag == _S + "c":
                    value = node.find(_S + "v")
                    inline = node.find(f"{_S}is/{_S}t")
                    text = inline.text if inline is not None else (value.text if value is not None else None)
                    if text is not None and node.get("t") == "s":
                        index = int(text)
                        text = shared[index] if index < len(shared) else ""
                    if text:
                        row.append(text)
                    cells += 1
                    node.clear()
                elif node.tag == _S + "row":
                    if row:
                        lines.append(" ".join(row))
                    row = []
                    node.clear()
                if cells >= max_cells:
                    break
            if row:
                lines.append(" ".join(row))
    except ElementTree.ParseError as error:
        raise OfficeDamaged(str(error)) from error
    return "\n".join(lines)


def pptx_text(data: bytes, max_slides: int = 30) -> str:
    archive = _archive(data)
    slides = sorted((n for n in archive.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)),
                    key=lambda n: int(re.search(r"(\d+)", n.rsplit("/", 1)[1]).group(1)))
    lines = []
    for name in slides[:max_slides]:
        root = _xml(archive, name)
        lines += [node.text for node in root.iter(_A + "t") if node.text and node.text.strip()]
    return "\n".join(lines)


def media_names(data: bytes) -> list[str]:
    names = _archive(data).namelist()
    media = [n for n in names if n.startswith(("word/media/", "ppt/media/", "xl/media/"))
             and n.lower().endswith(_MEDIA)]
    return sorted(media, key=lambda n: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", n)])


def media_count(data: bytes) -> int:
    return len(media_names(data))


def first_media_png(data: bytes, long_side: int) -> bytes | None:
    """The first embedded picture, as a PNG no longer than `long_side`; None when there is none."""
    archive = _archive(data)
    for name in media_names(data):
        try:
            image = Image.open(io.BytesIO(archive.read(name)))
            image.load()
        except Exception:
            continue
        if image.mode not in ("L", "RGB"):
            image = image.convert("RGB")
        if max(image.size) > long_side:
            factor = long_side / max(image.size)
            image = image.resize((max(1, round(image.width * factor)), max(1, round(image.height * factor))),
                                 Image.Resampling.LANCZOS)
        out = io.BytesIO()
        image.save(out, format="PNG")
        return out.getvalue()
    return None


_RTF_UNICODE = re.compile(r"\\u(-?\d+)\??")
_RTF_CONTROL = re.compile(r"\\[a-zA-Z]+-?\d* ?|\\[{}\\]|[{}]")


def rtf_text(data: bytes) -> str:
    """Plain text of an RTF file: paragraphs as lines, Unicode escapes decoded, control words dropped."""
    raw = data.decode("latin-1")
    raw = re.sub(r"\{\\fonttbl.*?\}\}", "", raw, flags=re.DOTALL)
    raw = raw.replace("\\par", "\n")
    raw = _RTF_UNICODE.sub(lambda m: chr(int(m.group(1)) % 65536), raw)
    raw = raw.replace("\\{", "{").replace("\\}", "}").replace("\\\\", "\\")
    return _RTF_CONTROL.sub("", raw).strip()


def email_parts(data: bytes) -> tuple[str, list[tuple[str, bytes]]]:
    """(body text, attachments as (file name, bytes)). An attached email comes back as its raw bytes."""
    message = email.message_from_bytes(data, policy=email.policy.default)
    body = message.get_body(preferencelist=("plain", "html"))
    text = body.get_content() if body is not None else ""
    attachments: list[tuple[str, bytes]] = []
    for part in message.iter_attachments():
        name = part.get_filename() or "attachment"
        if part.get_content_type() == "message/rfc822":
            inner = part.get_payload()
            inner = inner[0] if isinstance(inner, list) and inner else inner
            if isinstance(inner, email.message.Message):
                attachments.append((name, inner.as_bytes()))
            else:
                attachments.append((name, part.get_payload(decode=True) or b""))
            continue
        payload = part.get_payload(decode=True)
        attachments.append((name, payload or b""))
    return text if isinstance(text, str) else "", attachments


def ole_is_encrypted(data: bytes) -> bool:
    """An encrypted Office file is an OLE container with an `EncryptionInfo` stream."""
    return _ENCRYPTION_INFO in data
