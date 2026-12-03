"""Measure paired Vork exports. Run with Python 3 and pass the evidence directory."""
import hashlib
import json
from pathlib import Path
import struct
import sys

root = Path(sys.argv[1])


def inspect(path):
    raw = path.read_bytes()
    magic, version, length = struct.unpack_from("<4sII", raw)
    assert (magic, version, length) == (b"glTF", 2, len(raw))
    size, kind = struct.unpack_from("<I4s", raw, 12)
    assert kind == b"JSON"
    doc = json.loads(raw[20:20 + size])
    start = 28 + size
    padded_size, kind = struct.unpack_from("<I4s", raw, start - 8)
    assert kind == b"BIN\x00" and len(raw) == start + padded_size
    assert len(doc["buffers"]) == 1
    blob = raw[start:start + doc["buffers"][0]["byteLength"]]

    def payload(index):
        accessor = doc["accessors"][index]
        view = doc["bufferViews"][accessor["bufferView"]]
        assert not accessor.get("byteOffset") and "byteStride" not in view
        offset = view.get("byteOffset", 0)
        data = blob[offset:offset + view["byteLength"]]
        assert len(data) == view["byteLength"]
        return hashlib.sha256(data).hexdigest()

    primitives = [p for mesh in doc["meshes"] for p in mesh["primitives"]]
    encoded = {tuple(sorted((name, i) for name, i in {**p["attributes"], "indices": p["indices"]}.items()))
               for p in primitives}
    digest_sets = {tuple((name, payload(i)) for name, i in group) for group in encoded}
    assert len(digest_sets) == 1
    return {
        "file_bytes": len(raw), "bin_bytes": len(blob), "file_sha256": hashlib.sha256(raw).hexdigest(),
        "nodes_with_mesh": sum("mesh" in n for n in doc["nodes"]), "mesh_definitions": len(doc["meshes"]),
        "material_bindings": len({p["material"] for p in primitives}), "accessors": len(doc["accessors"]),
        "encoded_geometry_copies": len(encoded), "streams_sha256": dict(next(iter(digest_sets))),
    }


results = {}
for name in ("one-sphere", "shared-material", "color-variants"):
    before, after = [inspect(root / side / (name + ".glb")) for side in ("before", "after")]
    assert before["streams_sha256"] == after["streams_sha256"]
    assert after["encoded_geometry_copies"] == 1
    for field in ("nodes_with_mesh", "mesh_definitions", "material_bindings"):
        assert before[field] == after[field]
    if name != "color-variants":
        assert before["file_sha256"] == after["file_sha256"]
    results[name] = {"before": before, "after": after, "saved_bytes": before["file_bytes"] - after["file_bytes"]}
print(json.dumps(results, indent=2))
