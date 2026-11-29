#!/usr/bin/env python3
"""Source contracts for what a downloaded map, model, save or script may make the engine do.

Each check names the property a loader or handler has to keep: a count,
index or size taken from a file is held to the table it is used with before
anything is written through it. The properties were found missing in upstream's
audit of 10 November 2026; the comment beside each says what went wrong.

These are the engine's loaders. Upstream's audit also fixed its own game library
(the md5anim frame table, script error formats, float modulo, frame commands,
actor save order, the restored local client); Doom 3's game trees are id's
code and are not checked here.
"""

from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def read(relative_path: str) -> str:
    path = ROOT / relative_path
    if not path.is_file():
        raise AssertionError(f"Required file not found: {path}")
    return path.read_text(encoding="latin-1").replace("\r\n", "\n")


def require(text: str, token: str, context: str) -> None:
    if token not in text:
        raise AssertionError(f"Missing {token!r} in {context}")


def reject(text: str, token: str, context: str) -> None:
    if token in text:
        raise AssertionError(f"Unexpected {token!r} in {context}")


def require_before(text: str, first: str, second: str, context: str) -> None:
    require(text, first, context)
    require(text, second, context)
    if text.index(first) >= text.index(second):
        raise AssertionError(f"Expected {first!r} before {second!r} in {context}")


def function_body(source: str, signature: str, context: str) -> str:
    start = source.find(signature)
    if start < 0:
        raise AssertionError(f"Missing {signature!r} in {context}")
    opening = source.find("{", start + len(signature))
    depth = 0
    quote = ""
    index = opening
    while index < len(source):
        char = source[index]
        if quote:
            # braces inside string and character literals do not nest
            if char == "\\":
                index += 1
            elif char == quote:
                quote = ""
        elif source.startswith("//", index):
            index = source.find("\n", index)
            if index < 0:
                break
        elif source.startswith("/*", index):
            index = source.find("*/", index) + 1
            if index <= 0:
                break
        elif char in "\"'":
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return source[start : index + 1]
        index += 1
    raise AssertionError(f"Unbalanced body for {signature!r} in {context}")


def validate_models() -> None:
    md5 = read("src/renderer/Model_md5.cpp")
    # Vertices share weights, so their total is not bounded by the weight count.
    mesh = function_body(md5, "void idMD5Mesh::ParseMesh(", "md5mesh parser")
    require_before(mesh, "numWeightsForVertex[i] > 0x7fffffff / 32 - numWeights", "numWeights += numWeightsForVertex[i];",
                   "md5mesh weight total")
    # numJoints sizes a stack allocation.
    require_before(md5, "if ( num < 0 || num > 4096 ) {", "poseMat3 = ( idJointMat * )_alloca16(", "md5mesh joint count")

    md3 = read("src/renderer/Model_md3.cpp")
    # Every offset and count was used as the file gave it.
    require_before(md3, "!MD3_FileIsConsistent( (const byte *)buffer, size )", "pinmodel = (md3Header_t *)buffer;",
                   "MD3 consistency check before any use")
    consistent = function_body(md3, "static bool MD3_FileIsConsistent(", "MD3 consistency check")
    for token in (
        "ofsEnd > size",
        "surfaceEnd > ofsEnd - surfaceOffset",
        "sizeof( md3Shader_t ), surfaceEnd",
        "sizeof( md3Triangle_t ), surfaceEnd",
        "sizeof( md3XyzNormal_t ), surfaceEnd",
        "index < 0 || index >= numVerts",
    ):
        require(consistent, token, "MD3 consistency check")

    lwo = read("src/renderer/Model_lwo.cpp")
    # Point and polygon numbers were counted, linked and written through unchecked.
    in_range = function_body(lwo, "static int lwIndicesInRange( const lwPointList *point, const lwPolygonList *polygon, const lwVMap *vmap )\n",
                             "LWO index check")
    require(in_range, "polygon->pol[ i ].v[ j ].index >= point->count", "LWO polygon point range")
    require(in_range, "vmap->pindex[ i ] >= polygon->count", "LWO vertex map polygon range")
    assert lwo.count("if ( !lwIndicesInRange( &layer->point, &layer->polygon, layer->vmap )) goto Fail") == 2, \
        "both LWO readers check indices before their finishing passes"
    for reader_fail in ("goto Fail;\n      lwGetBoundingBox", "goto Fail2;\n   lwGetBoundingBox"):
        require(lwo, reader_fail, "LWO index check precedes the bounding box and normal passes")
    tags = function_body(lwo, "int lwGetPolygonTags(", "LWO polygon tags")
    require_before(tags, "if ( i < 0 || i >= plist->count ) return 0;", "plist->pol[ i ].surfIndex = j;", "LWO tag polygon range")


def validate_images() -> None:
    # The JPEG source copied a full buffer on every refill, whatever was left.
    source = read("src/external/jpeg-6/jdatasrc.c")
    fill = function_body(source, "fill_input_buffer (j_decompress_ptr cinfo)", "JPEG refill")
    require(fill, "size_t count = (size_t) (src->infileEnd - src->infile);", "JPEG refill bound")
    require(fill, "src->buffer[1] = (JOCTET) JPEG_EOI;", "JPEG end-of-image at end of data")
    reject(fill, "memcpy( src->buffer, src->infile, INPUT_BUF_SIZE );", "unbounded JPEG refill")
    require(read("src/imagetools/Image_files.cpp"), "jpeg_stdio_src(&cinfo, fbuffer, fbufferLength);", "JPEG source length")

    # A failed inner image program leaves *pic NULL with a size still set.
    program = read("src/imagetools/Image_program.cpp")
    body = program[program.index('if (!token.Icmp("scale")) {') : program.index("// if we are just parsing instead of loading or checking,")]
    assert body.count("if (pic && *pic) {") == 5 and "if (pic) {" not in body, "image operations skip a failed inner program"

    # A NaN index failed both range tests of a clamped table.
    # TableLookup forwards to the inline lookup in declTable.h.
    require(function_body(read("src/framework/DeclTable.cpp"), "float idDeclTable::TableLookup(", "table lookup"),
            "return TableLookupInline( index );", "table lookup")
    table = function_body(read("src/framework/declTable.h"), "ID_INLINE float idDeclTable::TableLookupInline(",
                          "inline table lookup")
    require(table, "} else if ( !( index > 0 ) ) {", "clamped table lookup with a NaN index")


def validate_maps() -> None:
    cm = read("src/cm/CollisionModel_files.cpp")
    edges = function_body(cm, "void idCollisionModelManagerLocal::ParseEdges(", "collision edges")
    require(edges, "model->edges[i].vertexNum[1] >= model->numVertices", "collision edge vertex range")
    polygons = function_body(cm, "void idCollisionModelManagerLocal::ParsePolygons(", "collision polygons")
    require_before(polygons, "if ( numEdges < 1 || numEdges > 65536 ) {", "p = AllocPolygon( model, numEdges );", "collision polygon edge count")
    require(polygons, "p->edges[i] <= -model->numEdges || p->edges[i] >= model->numEdges", "collision polygon edge range")
    brushes = function_body(cm, "void idCollisionModelManagerLocal::ParseBrushes(", "collision brushes")
    require_before(brushes, "if ( numPlanes < 1 || numPlanes > 65536 ) {", "b = AllocBrush( model, numPlanes );", "collision brush plane count")

    aas = read("src/aas/AASFile.cpp")
    boxes = function_body(aas, "bool idAASSettings::ParseBBoxes(", "AAS bounding boxes")
    require_before(boxes, "if ( numBoundingBoxes >= MAX_AAS_BOUNDING_BOXES ) {", "boundingBoxes[numBoundingBoxes++] = bounds;",
                   "AAS bounding box count")
    areas = function_body(aas, "bool idAASFileLocal::ParseAreas(", "AAS areas")
    require_before(areas, "reach->toAreaNum < 0 || reach->toAreaNum >= areas.Num()", "LinkReversedReachability();",
                   "AAS reachability target range")

    patch = function_body(read("src/idlib/mapfile.cpp"), "idMapPatch *idMapPatch::Parse(", "map patch")
    require_before(patch, "info[0] <= 1024.0f && info[1] >= 1.0f && info[1] <= 1024.0f", "new idMapPatch( info[0], info[1] )",
                   "map patch size")


def main() -> None:
    validate_models()
    validate_images()
    validate_maps()
    print("untrusted_file_bounds: ok")


if __name__ == "__main__":
    main()
