import base64
from contextlib import contextmanager
import gzip
import os
import sys
import xml.etree.ElementTree as ET
import zlib


@contextmanager
def notebook_xml(xopp_file):
    # Detect compression before parsing. Let the XML parser handle the declared encoding.
    with open(xopp_file, "rb") as source:
        if source.peek(2).startswith(b"\x1f\x8b"):
            with gzip.GzipFile(fileobj=source, mode="rb") as stream:
                yield stream
        else:
            yield source


def extract_images_from_xopp(xopp_file, output_dir):
    created = []
    try:
        with notebook_xml(xopp_file) as stream:
            for filename, img_bytes in iter_images(stream):
                if not created:
                    os.makedirs(output_dir, exist_ok=True)
                filepath = os.path.join(output_dir, filename)
                # Exclusive creation protects existing files, including links to the input.
                with open(filepath, "xb") as out_f:
                    created.append((filepath, os.fstat(out_f.fileno())))
                    out_f.write(img_bytes)
        if not created:
            os.makedirs(output_dir, exist_ok=True)
    except BaseException:
        # Do not leave a partial extraction or remove a replacement made by another process.
        for filepath, original in created:
            try:
                if os.path.samestat(original, os.lstat(filepath)):
                    os.remove(filepath)
            except FileNotFoundError:
                pass
        raise

    print(f"Success! Extracted {len(created)} image(s) to the '{output_dir}' directory.")


def iter_images(stream):
    events = ET.iterparse(stream, events=("start", "end"))
    _, root = next(events)
    if root.tag != "xournal":
        raise ValueError("expected an Xournal++ notebook with a <xournal> root")
    index = 0
    for event, tag in events:
        if event == "start":
            continue
        if tag.tag != "image":
            tag.clear()
            continue
        index += 1
        # Xournal++ can wrap base64 across lines. Only whitespace may be ignored.
        text = "".join((tag.text or "").split())
        if not text or len(tag):
            raise ValueError(f"image {index}: expected embedded base64 data")
        tag.clear()
        try:
            data = base64.b64decode(text, validate=True)
        except ValueError as exc:
            raise ValueError(f"image {index}: invalid base64 data") from exc

        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            ext = ".png"
        elif data.startswith(b"\xff\xd8\xff"):
            ext = ".jpg"
        elif data.startswith((b"GIF87a", b"GIF89a")):
            ext = ".gif"
        else:
            raise ValueError(f"image {index}: expected a PNG, JPEG or GIF signature")
        yield f"image_{index:03d}{ext}", data


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    if len(sys.argv) != 3:
        print(f"Usage: python {os.path.basename(sys.argv[0])} INPUT.xopp OUTPUT_DIR", file=sys.stderr)
        sys.exit(2)
    try:
        extract_images_from_xopp(sys.argv[1], sys.argv[2])
    except (OSError, EOFError, zlib.error, ET.ParseError, LookupError, ValueError) as exc:
        sys.exit(f"Extraction failed: {exc}")
