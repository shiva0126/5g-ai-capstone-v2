from __future__ import annotations

import argparse
import re
import shutil
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree as ET


NS_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
NS_CT = "http://schemas.openxmlformats.org/package/2006/content-types"

NS_WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_PIC = "http://schemas.openxmlformats.org/drawingml/2006/picture"


def qn(ns: str, local: str) -> str:
    return f"{{{ns}}}{local}"


def p_text(p: ET.Element) -> str:
    return "".join(t.text or "" for t in p.findall(".//w:t", {"w": NS_W}))


def escape_xml(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def make_caption_paragraph(text: str) -> ET.Element:
    p = ET.Element(qn(NS_W, "p"))
    r = ET.SubElement(p, qn(NS_W, "r"))
    rpr = ET.SubElement(r, qn(NS_W, "rPr"))
    ET.SubElement(rpr, qn(NS_W, "i"))
    t = ET.SubElement(r, qn(NS_W, "t"))
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    t.text = text
    return p


def _parse_svg_dims(svg_bytes: bytes) -> tuple[float, float]:
    # Try width/height="1200" "560" or with px.
    m_w = re.search(rb'\\bwidth="([0-9.]+)(px)?"', svg_bytes)
    m_h = re.search(rb'\\bheight="([0-9.]+)(px)?"', svg_bytes)
    if m_w and m_h:
        return float(m_w.group(1)), float(m_h.group(1))
    # Fallback to viewBox.
    m_vb = re.search(rb'\\bviewBox="([0-9.]+) ([0-9.]+) ([0-9.]+) ([0-9.]+)"', svg_bytes)
    if m_vb:
        return float(m_vb.group(3)), float(m_vb.group(4))
    return 1200.0, 600.0


def make_image_paragraph(*, rid: str, docpr_id: int, name: str, cx: int, cy: int) -> ET.Element:
    # Build a minimal inline drawing (common structure used by python-docx).
    p = ET.Element(qn(NS_W, "p"))
    r = ET.SubElement(p, qn(NS_W, "r"))
    drawing = ET.SubElement(r, qn(NS_W, "drawing"))

    inline = ET.SubElement(drawing, qn(NS_WP, "inline"), {"distT": "0", "distB": "0", "distL": "0", "distR": "0"})
    ET.SubElement(inline, qn(NS_WP, "extent"), {"cx": str(cx), "cy": str(cy)})
    ET.SubElement(inline, qn(NS_WP, "effectExtent"), {"l": "0", "t": "0", "r": "0", "b": "0"})
    ET.SubElement(inline, qn(NS_WP, "docPr"), {"id": str(docpr_id), "name": name})
    ET.SubElement(inline, qn(NS_WP, "cNvGraphicFramePr"))

    graphic = ET.SubElement(inline, qn(NS_A, "graphic"))
    gdata = ET.SubElement(graphic, qn(NS_A, "graphicData"), {"uri": "http://schemas.openxmlformats.org/drawingml/2006/picture"})

    pic = ET.SubElement(gdata, qn(NS_PIC, "pic"))
    nv = ET.SubElement(pic, qn(NS_PIC, "nvPicPr"))
    ET.SubElement(nv, qn(NS_PIC, "cNvPr"), {"id": "0", "name": name})
    ET.SubElement(nv, qn(NS_PIC, "cNvPicPr"))

    blip_fill = ET.SubElement(pic, qn(NS_PIC, "blipFill"))
    blip = ET.SubElement(blip_fill, qn(NS_A, "blip"), {qn(NS_R, "embed"): rid})
    # For SVG, Word is generally fine with plain blip. (If needed later: add a:extLst with SVG metadata.)
    stretch = ET.SubElement(blip_fill, qn(NS_A, "stretch"))
    ET.SubElement(stretch, qn(NS_A, "fillRect"))

    sppr = ET.SubElement(pic, qn(NS_PIC, "spPr"))
    xfrm = ET.SubElement(sppr, qn(NS_A, "xfrm"))
    ET.SubElement(xfrm, qn(NS_A, "off"), {"x": "0", "y": "0"})
    ET.SubElement(xfrm, qn(NS_A, "ext"), {"cx": str(cx), "cy": str(cy)})
    prst = ET.SubElement(sppr, qn(NS_A, "prstGeom"), {"prst": "rect"})
    ET.SubElement(prst, qn(NS_A, "avLst"))

    return p


def ensure_svg_content_type(ct_root: ET.Element) -> None:
    # Add: <Default Extension="svg" ContentType="image/svg+xml"/>
    for d in ct_root.findall(qn(NS_CT, "Default")):
        if d.get("Extension") == "svg":
            return
    ET.SubElement(ct_root, qn(NS_CT, "Default"), {"Extension": "svg", "ContentType": "image/svg+xml"})


def next_rid(rels_root: ET.Element) -> str:
    max_n = 0
    for rel in rels_root.findall(qn(NS_REL, "Relationship")):
        rid = rel.get("Id", "")
        m = re.match(r"rId(\\d+)$", rid)
        if m:
            max_n = max(max_n, int(m.group(1)))
    return f"rId{max_n + 1}"


def next_docpr_id(doc_root: ET.Element) -> int:
    max_id = 0
    for el in doc_root.findall(".//wp:docPr", {"wp": NS_WP}):
        try:
            max_id = max(max_id, int(el.get("id", "0")))
        except ValueError:
            pass
    return max_id + 1


@dataclass(frozen=True)
class EmbedSpec:
    anchor_text: str
    image_path: Path
    package_name: str
    caption: str
    # insert after the anchor paragraph


def embed(docx_in: Path, docx_out: Path, specs: list[EmbedSpec]) -> None:
    with zipfile.ZipFile(docx_in, "r") as zin:
        doc_xml = zin.read("word/document.xml")
        rels_xml = zin.read("word/_rels/document.xml.rels")
        ct_xml = zin.read("[Content_Types].xml")

        doc_root = ET.fromstring(doc_xml)
        rels_root = ET.fromstring(rels_xml)
        ct_root = ET.fromstring(ct_xml)

        ensure_svg_content_type(ct_root)

        body = doc_root.find("w:body", {"w": NS_W})
        if body is None:
            raise RuntimeError("word/document.xml missing w:body")

        # Preload images.
        imgs: dict[str, bytes] = {}
        dims: dict[str, tuple[float, float]] = {}
        for s in specs:
            b = s.image_path.read_bytes()
            imgs[s.package_name] = b
            dims[s.package_name] = _parse_svg_dims(b)

        docpr_id = next_docpr_id(doc_root)

        # We'll do one pass over paragraphs and insert where anchors match.
        children = list(body)  # preserve order; includes w:p and w:tbl
        new_children: list[ET.Element] = []

        # Map from anchor to list of specs (allow multiple inserts at same anchor).
        by_anchor: dict[str, list[EmbedSpec]] = {}
        for s in specs:
            by_anchor.setdefault(s.anchor_text.strip(), []).append(s)

        for child in children:
            new_children.append(child)
            if child.tag != qn(NS_W, "p"):
                continue
            t = p_text(child).strip()
            if t not in by_anchor:
                continue

            for s in by_anchor[t]:
                # Add relationship
                rid = next_rid(rels_root)
                ET.SubElement(
                    rels_root,
                    qn(NS_REL, "Relationship"),
                    {
                        "Id": rid,
                        "Type": "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image",
                        "Target": f"media/{s.package_name}",
                    },
                )

                # Compute size in EMU based on aspect ratio.
                w_px, h_px = dims[s.package_name]
                ratio = (h_px / w_px) if w_px > 0 else 0.5
                width_in = 6.2
                cx = int(width_in * 914400)
                cy = int(cx * ratio)
                max_cy = int(5.8 * 914400)  # avoid overly tall images on a page
                if cy > max_cy:
                    scale = max_cy / float(cy)
                    cx = int(cx * scale)
                    cy = max_cy

                new_children.append(make_caption_paragraph(s.caption))
                new_children.append(make_image_paragraph(rid=rid, docpr_id=docpr_id, name=s.package_name, cx=cx, cy=cy))
                docpr_id += 1

        # Replace body children.
        for c in list(body):
            body.remove(c)
        for c in new_children:
            body.append(c)

        out_ct = ET.tostring(ct_root, encoding="utf-8", xml_declaration=True)
        out_rels = ET.tostring(rels_root, encoding="utf-8", xml_declaration=True)
        out_doc = ET.tostring(doc_root, encoding="utf-8", xml_declaration=True)

        docx_out.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(docx_out, "w", compression=zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "word/document.xml":
                    zout.writestr(item, out_doc)
                elif item.filename == "word/_rels/document.xml.rels":
                    zout.writestr(item, out_rels)
                elif item.filename == "[Content_Types].xml":
                    zout.writestr(item, out_ct)
                else:
                    zout.writestr(item, data)

            # Add media
            for pkg_name, b in imgs.items():
                zout.writestr(f"word/media/{pkg_name}", b)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="in_path", type=Path, required=True)
    ap.add_argument("--out", dest="out_path", type=Path, required=True)
    ap.add_argument("--inplace", action="store_true", help="overwrite --in after writing a backup")
    args = ap.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    diagrams = repo_root / "docs" / "diagrams"

    specs = [
        EmbedSpec(
            anchor_text="Recommended: export `docs/diagrams/architecture.svg` to PNG and insert here.",
            image_path=diagrams / "architecture.svg",
            package_name="diagram_architecture.svg",
            caption="Figure: System Architecture (UI + API-2 + API-1 + Storage + Datasets)",
        ),
        EmbedSpec(
            anchor_text="Flowchart 1: End-to-end IDS pipeline",
            image_path=diagrams / "data_flow.svg",
            package_name="diagram_data_flow.svg",
            caption="Figure: Data Flow From CSV Input To Run Report And Evidence Pack",
        ),
        EmbedSpec(
            anchor_text="3.7 API-2 Database Schema (Conceptual)",
            image_path=diagrams / "db_schema.svg",
            package_name="diagram_db_schema.svg",
            caption="Figure: API-2 SQLite Schema (Conceptual)",
        ),
        EmbedSpec(
            anchor_text="Chapter 11: Lab Setup and Experiments (Evidence-Based)",
            image_path=diagrams / "lab_topology.svg",
            package_name="diagram_lab_topology.svg",
            caption="Figure: Lab Topology Narrative (Evidence-Based + Simulated Experiments)",
        ),
        EmbedSpec(
            anchor_text="Flowchart B1: Training pipeline",
            image_path=diagrams / "training_pipeline.svg",
            package_name="diagram_training_pipeline.svg",
            caption="Figure: Training Pipeline (Supervised + Semi-Supervised)",
        ),
        EmbedSpec(
            anchor_text="Flowchart B2: Run lifecycle",
            image_path=diagrams / "run_lifecycle.svg",
            package_name="diagram_run_lifecycle.svg",
            caption="Figure: Run Lifecycle (Inference / Evaluation)",
        ),
    ]

    if args.inplace:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        backup = args.in_path.with_name(f"{args.in_path.stem}_backup_{stamp}{args.in_path.suffix}")
        shutil.copy2(args.in_path, backup)
        embed(args.in_path, args.out_path, specs)
        shutil.copy2(args.out_path, args.in_path)
        print(f"[ok] wrote: {args.out_path}")
        print(f"[ok] overwrote: {args.in_path}")
        print(f"[ok] backup: {backup}")
        return

    embed(args.in_path, args.out_path, specs)
    print(f"[ok] wrote: {args.out_path}")


if __name__ == "__main__":
    main()

