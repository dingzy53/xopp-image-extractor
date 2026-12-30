# xopp-image-extractor

A lightweight Python script to extract embedded `<image>` elements (PNG, JPG, GIF) from [Xournal++ notebooks](https://github.com/xournalpp/xournalpp#file-format) into a specified directory. It expects a `<xournal>` root and skips the document preview and linked backgrounds.

## Features
* Extracts images in order of appearance.
* Detects PNG, JPEG and GIF by file signature and preserves the embedded bytes. The script stops on empty data, invalid base64 or an unknown signature. It does not decode or repair image pixels.
* Requires **no external dependencies** (uses standard Python libraries).
* Supports both gzipped and uncompressed `.xopp` files.

## Prerequisites
* A supported Python 3 release. Tested with Python 3.12 and 3.14.

## Usage

Run the script from your terminal with the input file and output directory as arguments:

```bash
python xopp-image-extractor.py "my notes.xopp" "saved images"
```

## Output format
Numbering continues across formats. For example, a PNG followed by a JPEG and a GIF produces `image_001.png`, `image_002.jpg` and `image_003.gif`.

Choose an empty directory for a new extraction. If an output name already exists, the script stops and removes files it created during that run. Existing files are preserved.

## Tests

Run `python -m unittest -v` from the repository. The tests use synthetic notebooks in temporary folders.
