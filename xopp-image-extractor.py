import base64
import gzip
import os
import sys
import xml.etree.ElementTree as ET


def extract_images_from_xopp(xopp_file, output_dir):
    # Create the output directory if it doesn't exist
    os.makedirs(output_dir, exist_ok=True)

    # .xopp files are usually gzipped. Fallback to standard reading if not.
    try:
        with gzip.open(xopp_file, "rt", encoding="utf-8") as f:
            tree = ET.parse(f)
    except gzip.BadGzipFile:
        with open(xopp_file, "rt", encoding="utf-8") as f:
            tree = ET.parse(f)

    created = []
    try:
        for filename, img_bytes in iter_images(tree.getroot()):
            filepath = os.path.join(output_dir, filename)
            # Exclusive creation protects existing files, including links to the input.
            with open(filepath, "xb") as out_f:
                created.append((filepath, os.fstat(out_f.fileno())))
                out_f.write(img_bytes)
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


def iter_images(root):
    image_count = 1

    # Iterate through the document to find all image tags in order
    for img_tag in root.iter("image"):
        b64_data = img_tag.text
        if b64_data:
            # Decode the base64 string back into binary image data
            img_bytes = base64.b64decode(b64_data.strip())

            # Detect the image format using magic bytes (Xournal++ usually uses PNG)
            ext = ".png"
            if img_bytes.startswith(b"\xff\xd8\xff"):
                ext = ".jpg"
            elif img_bytes.startswith(b"GIF8"):
                ext = ".gif"

            # Format filename as image_001.png, image_002.jpg, ...
            filename = f"image_{image_count:03d}{ext}"
            yield filename, img_bytes
            image_count += 1


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(
            "Usage: python extract_xopp_images.py <path_to_xopp_file> <output_directory>"
        )
    else:
        extract_images_from_xopp(sys.argv[1], sys.argv[2])
