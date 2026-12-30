# xopp-image-extractor

A lightweight Python script to parse Xournal++ (`.xopp`) files and extract all embedded images (PNG, JPG, GIF) into a specified directory. 

## Features
* Extracts images in order of appearance.
* Automatically detects the image format (PNG, JPG, GIF).
* Requires **no external dependencies** (uses standard Python libraries).
* Supports both gzipped and uncompressed `.xopp` files.

## Prerequisites
* Python 3.x

## Usage

Run the script from your terminal with the input file and output directory as arguments:

```bash
python xopp-image-extractor.py "my notes.xopp" "saved images"
```

## Output format
`image_001.png`, `image_001.jpg`, ...

Choose an empty directory for a new extraction. If an output name already exists, the script stops and removes files it created during that run. Existing files are preserved.
