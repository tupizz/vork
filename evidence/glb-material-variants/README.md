# GLB material variants

These files reproduce the size comparison for Vork's glTF exporter. `before/` contains the output of `d76dcca1470e`. `after/` contains the output of `2755c8453609`. Both directories contain GLBs written by the CLI. The PNGs are Blender renders of the corresponding twelve-color GLBs.

## Fixtures

| Input | Mesh nodes | Materials on those nodes |
| --- | ---: | ---: |
| `one-sphere.json` | 1 | 1 |
| `shared-material.json` | 12 | 1 |
| `color-variants.json` | 12 | 12 |

All three scenes reference a single authored sphere with a radius of 0.45, 64 segments and 32 rings. The twelve-node scenes have the same transforms. Each sphere exports 2,145 vertices and 3,968 triangles. The inputs use flat material colors with no textures, so the binary buffer contains just geometry. A material-only change affects a larger or smaller fraction of the total bytes in assets with other payloads.

## Re-export and measure

From this directory, pass the two Vork executables and a separate output directory. The reference measurements used debug builds of Vork 0.8.0, Rust 1.96.1, and macOS 27.2.1 on an Apple M5 Max. Export itself requires no camera or GPU for these fixtures.

```sh
python3 reproduce.py /path/to/baseline/vork /path/to/pr/vork ./results
```

To check the assets already in this directory, run `python3 measure.py .`. The script checks the GLB header, measures the full file and binary buffer, counts unique sets of accessor IDs, and hashes the bytes behind every vertex and index stream. It also verifies that the two control GLBs match byte for byte across revisions. `measurements.json` holds the reference results and SHA-256 digests.

## Import and render

Blender 5.2.1 LTS imported each GLB in a fresh process. The script checks the twelve object names, material assignments, base colors and node translations against the input scene. It records the full world matrices and a digest of local vertex coordinates and triangle indices for comparison between imports. Both renders use Cycles on the CPU, the same two area lights, camera, seed and 840 × 560 resolution. Any assertion failure makes the command exit with an error.

```sh
mkdir -p ./results
for side in before after; do
  blender --background --factory-startup --threads 4 --python-exit-code 1 \
    --python render_blender.py -- color-variants.json "$side/color-variants.glb" "./results/$side"
done
cmp ./results/before/blender-scene.json ./results/after/blender-scene.json
```

To compare the actual pixels across PNGs without including container metadata, use Pillow.

```sh
python3 - <<'PY'
from PIL import Image, ImageChops
before = Image.open("results/before/render.png").convert("RGB")
after = Image.open("results/after/render.png").convert("RGB")
assert before.size == after.size and ImageChops.difference(before, after).getbbox() is None
PY
```

## Validate the glTF files

The validator reads each GLB and follows buffer URIs for external glTF. It exits with an error for any Khronos validation error or warning. To regenerate both external glTF files, substitute the corresponding executable for each `vork` invocation.

```sh
mkdir -p ./results/gltf-before ./results/gltf-after
/path/to/baseline/vork export color-variants.json --out ./results/gltf-before/color-variants.gltf --allow-loss environment_lighting
/path/to/pr/vork export color-variants.json --out ./results/gltf-after/color-variants.gltf --allow-loss environment_lighting
npm install --no-save --package-lock=false gltf-validator@2.0.0-dev.3.10
node validate.cjs before/color-variants.glb after/color-variants.glb \
  ./results/gltf-before/color-variants.gltf ./results/gltf-after/color-variants.gltf
```

`validation.json` contains the reference reports. The unused-object entries at informational severity describe the sphere's UV coordinates, which the solid colors do not sample.
