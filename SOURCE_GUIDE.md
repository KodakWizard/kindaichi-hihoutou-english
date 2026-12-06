# Source guide

The BPS game patch is independent of the optional Workbench. See PATCHING_GUIDE.md.

- `tools/build_bps_patch.py`: standard BPS1 creation and replay verification.
- `tools/translation_editor.py` / `.html`: Workbench interface.
- `tools/setup_public_workbench.py`: reconstruct local baselines/catalogue from a user's clean disc.
- `tools/translation_source.py`: original source identification and conservative comment parsing.
- `tools/translation_build.py`, `script_allocator.py`, `patch_bin.py`: build planning and disc changes.
- `tools/wrap.py`, `choice_layout.py`: measured dialogue and choice layouts.
- `tools/clean_disc_patch.py`: clean-disc deltas used by optional Workbench setup.

The optional Workbench ZIP includes its runtime, source modules, English baseline,
measurements, file metadata and setup deltas. It creates its local source database
from the user's own disc. No private source database or extracted game assets are shipped.
The repository tools are a development reference; disc images remain local.

## Version 1.1.1

The English-only catalogue contains v90 plus the18 recovered KINDA translations retained by the user. All source IDs and hashes remain linked. The current subtitle set has238cues, including corrected DAI1.

Opening quotes attach to the following word. Dialogue advance drawing is suppressed independently of wait/input handling. Card messages and choices respect native sprite crop widths; island text uses opaque palette ink.

Workbench1.1.1 is a separate download on the same1.1 release. Fresh setup and an unchanged rebuild must reproduce the published game exactly; edited builds must preserve all14subtitled movies. The archive supplies its own runtime and reconstructs local baselines from the user's original disc.

See tools/movie_baseline.py for checksum-verified movie preservation, tools/package_release_workbench.py for packaging and tools/verify_release_workbench.py for fresh packaged-runtime verification.

Choice layout in1.1.1 uses measured whole-word wrapping and invisible spacing. Blankglyphs are omitted from the finite menu sprite pool; string and menu capacities are checked. Earlier metric profiles keep their original encoding. See choice_layout.py and test_choice_word_wrap.py.
