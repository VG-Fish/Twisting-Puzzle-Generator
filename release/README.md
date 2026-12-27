# Twisting Squares release guide

## Check the source

Run this from `twist-puzzle/` with Node.js and uv installed.

```sh
uv run --locked --group generate python check.py
```

The command runs the pinned Ruff, ty and pytest, installs the locked web dependencies, and runs the JavaScript tests and production build. Set `CHROME` to the Chrome or Chromium executable for the browser tests. CI configures that path and requires it. The generation dependencies are included in source checks so ty can resolve their imports. The release bundles use CPU image processing and omit the generation dependencies. The ZIP and browser checks cover the release entry point.

Tag `prototype-2026-12-25` records the starting prototype. The new release uses a single create operation from FastAPI and the CLI.

```sh
uv run --locked --no-dev python -m core.project projects/my-release-project --example
uv run --locked --no-dev python -m core.project projects/my-release-project --pictures a.jpg b.jpg
uv run --locked --no-dev python -m server.release --open-prototype projects/default
```

The CLI uses centered crops. To open a prototype candidate, select a finished V-ridge candidate before starting the release copy. The original project remains in its existing directory. By default, the desktop app stores the active project and its revisions in Application Support on macOS or Local AppData on Windows. **Download project** saves a portable archive with the exact geometry settings, both cropped views, the jigsaw seed, and any saved print setup. **Open project or model** on Create restores saved projects and displays print ZIPs, 3MFs and GLBs in the browser. On Print, **Preview** shows a download in 3D first, and **View a downloaded model** opens a saved ZIP, 3MF or GLB. Model files stay in the browser on both pages.

## Prototype entry points and saved files

| Workflow | Source entry points | Files and tests |
| --- | --- | --- |
| Prompt generation, image experiments, and candidate history | `python -m server.app`, `generate.batch`, `generate.score` | `config.json`, `chosen.json`, `inputs/`, `candidates/`. Tests in `test_batch.py`, `test_server_pictures.py`, `test_generate.py`, and `test_fit.py`. |
| Flat, saw-blade, lid and two-ink modes | Prototype editor, `export.glb`, `export.proof`, `export.filament` | GLB, PDF and 3MF. Geometry and viewer tests in `test_glb.py`, `test_ridges.py`, `test_lid.py`, `test_inks.py`, and `test_viewer.py`. |
| Experiments and cap trials | Prototype `/experiments`, `python -m research.cap_test`, `python -m research.cap_optics` | Local research reports, meshes and print files. Tests in `test_cap_test.py` and `test_server.py`. |
| Diagonal V-ridge jigsaw and print fit | Release Create, Play and Print, prototype Play and Layers, `export.jigsaw` | Portable project ZIP, GLB and 3MF. Tests in `test_release.py`, `test_jigsaw.py`, and `test_filament_print.py`. |

The release consumes completed V-ridge prototype candidates, including their exact grid, ridge and hinge settings. Other prototype formats remain available through their source entry points.

## Package and deploy a beta

The workflow runs from a `v*` Git tag. It checks and builds the same revision for Apple Silicon macOS, Windows 11 x64, and the Gradio Space. It also builds and checks the Docker image. The native bundles include Python, geometry libraries, sample art, attribution and third-party dependency notices. GitHub Releases marks the installers as prerelease.

Configure a GitHub Actions `release` environment with these settings.

| Target | Variables | Secrets |
| --- | --- | --- |
| macOS | `APPLE_APPLICATION_ID`, `APPLE_INSTALLER_ID` | `APPLE_CERTIFICATES` containing base64 P12 identities, `APPLE_CERT_PASSWORD`, `APPLE_ID`, `APPLE_TEAM_ID`, `APPLE_NOTARY_PASSWORD` |
| Windows | | `WINDOWS_CERTIFICATE` containing a base64 PFX, `WINDOWS_CERT_PASSWORD` |
| Hugging Face | `HF_SPACE` containing the existing Gradio Space owner/name | `HF_TOKEN` scoped to write that Space |

The macOS workflow signs the app and installer and staples the notarization ticket. The Windows workflow signs the launcher and installer with timestamped Authenticode signatures. [Apple notarization](https://developer.apple.com/documentation/security/customizing-the-notarization-workflow). [Windows SignTool](https://learn.microsoft.com/en-us/windows/win32/seccrypto/signtool).

### Hugging Face Space

Free accounts can host two Gradio Spaces on ZeroGPU. Docker and plain CPU Spaces need a paid plan. `release/zerogpu/app.py` lets Gradio start the server and passes every request to the same hosted application. Nothing requests a GPU, so visitors spend no quota.

Create the Space once, then stage and upload it from `twist-puzzle/`. The staging step builds the web page and runs the hinge clearance check for the default 4 × 4 puzzle, which takes over a minute, so visitors skip that wait. It also adds `docs/images/social.jpg` as the picture shown when somebody shares the link.

```sh
hf repos create OWNER/twisting-squares --type space --space-sdk gradio --flavor zero-a10g --env GRADIO_SSR_MODE=false --private
uv run --locked --no-dev python ../release/stage_zerogpu.py /tmp/twisting-space
hf upload OWNER/twisting-squares /tmp/twisting-space . --repo-type space
```

A release publish makes the Space match the tagged files and removes anything else in it.

### Container for self-hosting

```sh
docker build -t twisting-squares .
docker run --rm -p 127.0.0.1:7860:7860 twisting-squares
```

For session testing, connect through HTTPS so the browser sends the Secure workspace cookie. If a browser drops that cookie, as phones can inside the frame on huggingface.co, the page carries the same token in a header or address instead. Either way, hosted mode uses one application process, one worker for pictures and one for geometry, and isolated ephemeral folders. It keeps up to 1,000 workspaces. They expire after 24 hours idle, or after 30 minutes when the Space is full. Use a fresh session or reopen a downloaded ZIP after a restart. [ZeroGPU hosting limits](https://huggingface.co/docs/hub/spaces-zerogpu).

## Printer list

`core/printer_catalog.py` comes from OrcaSlicer's machine profiles at a tagged release. It keeps 0.4 mm models with a plain rectangular bed. Printers with a blocked corner or a different area per nozzle, such as the Bambu Lab X1 Carbon and P1S, are left out because the plate layout uses the whole rectangle. Their owners can choose the generic setup and enter a usable size. To update the list, check out a newer OrcaSlicer release and run `uv run python ../release/printers.py CHECKOUT TAG`.

## README pictures

`release/pictures.js` remakes the pictures in `docs/images/` from the running app, using the bundled paintings. It needs Chrome and `img2webp`, which comes with [WebP](https://developers.google.com/speed/webp/download). Build the web page first, then run these from `twist-puzzle/` in two terminals. The temporary `--data` folder keeps your own puzzle safe.

```sh
uv run --locked --no-dev python -m server.release --no-browser --port 8931 --data "$(mktemp -d)"
node ../release/pictures.js http://127.0.0.1:8931
```

## Release acceptance

- On clean Apple Silicon and Windows 11 x64 machines, install the signed package and disconnect the internet. Create from the example and from portrait and landscape uploads, play with the keyboard, quit, relaunch, reopen a project and export. Check an occupied explicit port, missing files and the 2D fallback with WebGL unavailable.
- Open hinged fit-test 3MFs in Cura. Open representative multipart square-tile 3MFs in Bambu Studio, OrcaSlicer and PrusaSlicer. Compare dimensions at 100% scale, part-slot assignments, pins and plate margins with both print previews.
- In the deployed Space, use two independent browser sessions concurrently, try each other's preview and download URLs, then reopen a downloaded project after a restart. Verify the first creation makes no model download.
- Watch first-time users create and play, then ask which download their printer can make. Before promoting print beyond beta, physically test two adjacent adjusted tiles and a pin over the full twist, then a full sheet. Print a separate multicolor sample and compare both views to the palette preview.
