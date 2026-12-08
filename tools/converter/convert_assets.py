#!/usr/bin/env python3
"""Convert a folder of artwork (SVG/PNG/JPEG/WebP) into print-ready JPGs and a multi-page PDF."""
from __future__ import annotations
import argparse, io, json, re, sys, zipfile
from pathlib import Path
from PIL import Image, ImageOps
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
RASTER_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
SVG_EXTENSION = ".svg"
def safe_stem(path: Path) -> str:
    value = re.sub(r"[^A-Za-z0-9._-]+", "-", path.stem).strip("-._")
    return value or "artwork"
def load_artwork(path: Path, width: int, height: int) -> Image.Image:
    if path.suffix.lower() == SVG_EXTENSION:
        import cairosvg
        png = cairosvg.svg2png(url=str(path), output_width=width, output_height=height)
        source = Image.open(io.BytesIO(png))
    elif path.suffix.lower() in RASTER_EXTENSIONS:
        source = Image.open(path)
    else:
        raise ValueError(f"Unsupported input format: {path.name}")
    source = ImageOps.exif_transpose(source).convert("RGBA")
    fitted = ImageOps.contain(source, (width, height), method=Image.Resampling.LANCZOS)
    canvas_image = Image.new("RGB", (width, height), "white")
    canvas_image.paste(fitted, ((width-fitted.width)//2, (height-fitted.height)//2), fitted)
    return canvas_image
def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--width", type=int, default=1800)
    parser.add_argument("--height", type=int, default=1200)
    parser.add_argument("--page-width", type=float, default=6.0)
    parser.add_argument("--page-height", type=float, default=4.0)
    parser.add_argument("--quality", type=int, default=92)
    args = parser.parse_args()
    if not args.input.is_dir(): parser.error(f"Input directory does not exist: {args.input}")
    if not 1 <= args.quality <= 95: parser.error("--quality must be between 1 and 95")
    sources = sorted(p for p in args.input.rglob("*") if p.is_file() and p.suffix.lower() in RASTER_EXTENSIONS | {SVG_EXTENSION})
    if not sources:
        print(f"No supported artwork found in {args.input}", file=sys.stderr); return 2
    args.output.mkdir(parents=True, exist_ok=True)
    jpg_dir = args.output / "jpg"; jpg_dir.mkdir(parents=True, exist_ok=True)
    page_size = (args.page_width*inch, args.page_height*inch)
    pdf = canvas.Canvas(str(args.output/"collection.pdf"), pagesize=page_size, pageCompression=1)
    manifest=[]
    for index, source_path in enumerate(sources, start=1):
        image=load_artwork(source_path,args.width,args.height)
        filename=f"{index:02d}-{safe_stem(source_path)}.jpg"
        jpg_path=jpg_dir/filename
        image.save(jpg_path,"JPEG",quality=args.quality,optimize=True,progressive=True)
        pdf.drawImage(str(jpg_path),0,0,width=page_size[0],height=page_size[1],preserveAspectRatio=False); pdf.showPage()
        manifest.append({"page":index,"source":str(source_path.relative_to(args.input)),"jpg":filename,"pixel_size":[args.width,args.height],"pdf_page_inches":[args.page_width,args.page_height]})
    pdf.save()
    with zipfile.ZipFile(args.output/"jpg-files.zip","w",compression=zipfile.ZIP_DEFLATED,compresslevel=8) as archive:
        for jpg_path in sorted(jpg_dir.glob("*.jpg")): archive.write(jpg_path,arcname=jpg_path.name)
    (args.output/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    print(f"Converted {len(sources)} source file(s)")
    return 0
if __name__ == "__main__": raise SystemExit(main())