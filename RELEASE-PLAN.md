# Twisting Squares release plan

Ship the same Create, Play, and Print experience through GitHub Releases and a hosted Hugging Face Space. A first-time visitor can try a demo, replace both images, see the twist, and play without owning a printer or downloading a model. Print is a beta workflow for filament printers.

## 1. Establish the release baseline

- Add pinned developer tools to the project lockfile and a single check command for Ruff, ty, pytest, the JavaScript tests, and the production web build. Run the browser tests against a configured browser executable on CI.
- The initial inspection found 191 diagnostics with the installed ty alpha. Ruff and five JavaScript tests passed. Pytest collected 1,040 tests, of which 79 focused server, picture, and jigsaw tests were run and passed. Rebaseline on the pinned ty version, fix runtime defects first, then type the config, geometry, and route interfaces. Document any narrow third-party typing exceptions.
- Tag the prototype. Map experimental code to its UI, CLI, tests, and saved formats. Remove unreachable branches and duplicate controls. Keep prompt generation and research workflows available from source. Retain the readers and geometry needed for existing projects.

## 2. Make the digital puzzle usable from a fresh install

- Open Create with **Try an example** and **Use my pictures**. Bundle an attributed example from the tracked paintings. Show adjustable crops for A and B before creating a 4 × 4 diagonal V-ridge puzzle. Use full color for digital play.
- Turn the current batch, candidate selection, and save sequence into one **Create puzzle** action for uploaded pictures. Save the exact config and both views through one project operation shared by the UI and CLI. Publish the new revision only after its files are complete.
- Provide Picture A, Picture B, and twist controls beside the preview. Keep click-to-place, drag, rotation, and keyboard play. After solving, offer the adjusted hinged model used by the fit-test exporter. Give slow geometry work visible status and recoverable errors.

## 3. Match a print to the user's machine and spools

- On first opening **Print**, ask **Which printer are you using?** Provide a searchable maker/model list and a prominent **Generic / I’m not sure** choice. Bundle the catalog for offline use. Record a manufacturer or verified profile source and revision for every entry. Surface only models and bed shapes the exporter can lay out correctly.
- Prefill editable usable bed width, depth, build height, nozzle diameter, layer height, and simultaneous filament capacity. Ask separately about an installed color changer. A generic rectangular profile starts at 220 × 220 mm, 0.4 mm nozzle, 0.2 mm layers, and one filament. Mark these as estimates, allow immediate previews, and ask the user to confirm usable dimensions and build height before a fitted export. Remember the printer locally and snapshot the resolved settings in the puzzle.
- Ask **Which spools do you have?** Offer named color swatches and custom hex colors. Keep owned colors separate from usable slots. For example, someone with six spools and a four-slot changer should see the four selected spools and their slot assignments. With unknown spool colors, keep full-color play available and let the user try a clearly labeled sample palette.
- Reuse the existing CIELAB palette search and ridge-strip reducer. Choose a shared subset from the user's inventory, limited by the actual slots and the exporter's eight-color limit. Evaluate both views after enforcing printable feature width, layer height, and shared ridge tips. Rank feasible palettes by the worse view's average color error, then by the two-view mean. Use exhaustive search for small inventories and the existing bounded search for larger ones. Show both print previews beside the originals and let the user lock a spool or override the selection.
- Use one resolved print configuration for preview, part colors, plate layout, and slicer notes. Replace the hard-coded square bed and fixed layer-height assumptions throughout the supported export path. Check tile and pin envelopes against usable X, Y, and Z, including margins, and split plates as needed. Explain when even one piece cannot fit.
- Offer three explicitly named outputs: **Textured 3D preview (GLB)**, **Hinged jigsaw fit-test plates (one filament)**, and **Two-picture square-tile plates (multiple filaments)**. One-spool users can make a fit test and play the full-color digital puzzle. The adjusted hinged jigsaw needs a separate multicolor exporter before its pieces can carry both pictures in filament.

## 4. Distribute one application in two forms

- **GitHub Releases.** Build signed installers for Apple Silicon macOS and Windows 11 x64 on native runners, bundling the Python runtime, native geometry libraries, and built web assets. Launch on loopback, open the browser after startup, and provide a quit control. Save projects in the user's application data directory. Support opening a copy of an existing prototype project.
- **Hugging Face Space.** Run the same FastAPI app and web bundle in a Gradio Space on free ZeroGPU hardware, using only its CPU. Docker and plain CPU Spaces need a paid plan, so the Docker image is for self-hosting. Replace the prototype's shared default project with a private workspace per browser session for every upload, job, preview, and download. Bound concurrent geometry work and expire idle workspaces after 24 hours. Offer project download and reopen on both releases. Explain before upload that the Space processes pictures on the server and temporary work can disappear on restart.
- The two-picture and palette paths use CPU image processing. Keep optional prompt generation outside v1. If introduced later, the hosted worker can download a pinned, licensed model on demand and cache it separately from user images.
- Produce both releases from the same Git tag. Include the selected software license, dependency notices, and sample-art attribution. Build from an allowlist so private local pictures, research, candidates, and exports stay out of release artifacts.

## 5. Release gates

- Pass the pinned checks and full suite. On clean computers without development tools, install, launch offline, create from a bundled example and from uploads, play with the keyboard, quit, reopen, and export. Test portrait and landscape crops, missing files, port conflicts, and unavailable WebGL.
- Test a known profile, generic setup, a rectangular bed, a piece too tall or wide, one spool, duplicate colors, and six spools with four slots. Verify that exported materials use only selected colors, assignments match both previews, and every tile and pin fits its plate. Open representative 3MFs in the named supported slicers at actual size.
- Run two simultaneous hosted sessions, check that their pictures, jobs, and downloads stay private, and test expiration and restart recovery from a downloaded project. Verify that first-run creation makes no model download.
- Give the beta to first-time users. They should be able to create and play without instructions and identify which download their printer can make. Before promoting a print workflow beyond beta, physically verify its claims: print two adjacent adjusted tiles and their pin, check assembly and the full turn, then test a full sheet. Separately print a multicolor sample and compare both views with the palette preview.
