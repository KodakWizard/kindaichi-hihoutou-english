# Installing Kindaichi 1.1

You need your own Japanese PlayStation game, **SLPS-00601**, in BIN/CUE format. Keep your original files safe.

1. Extract **Kindaichi_Hihoutou_English_v1.1-Patch.zip**.
2. Open [Floating IPS](https://github.com/Sir-Walrus/Flips/releases) and choose **Apply Patch**.
3. Select **Kindaichi_Hihoutou_English_v1.1.bps**, then your clean Japanese **BIN**.
4. Save the result as **Kindaichi_Hihoutou_English_v1.1.bin**.
5. Keep it beside the included **Kindaichi_Hihoutou_English_v1.1.cue**, then open the CUE to play.

This full patch includes the subtitled movies and all current translations. Apply it to the original Japanese BIN, rather than over an earlier English patch. You don't need the Workbench or Python.

The CUE is a small text file telling the player which BIN to load. If you rename the patched BIN, edit the CUE's FILE line to match. No game image, emulator or BIOS is included.

If your patcher reports a source mismatch, check that you selected a clean SLPS-00601 BIN. [Ask for help](https://github.com/KodakWizard/kindaichi-hihoutou-english/issues) if you're stuck; please don't upload your game image.

## File checks

Original BIN: 682,458,672 bytes; SHA-1 `65f582ffe78b5fa55e45d0c163ba2e67a5b15e15`.

Patched BIN: 683,996,880 bytes; SHA-256 `e71bd14ed8b59180e00bbfc1d72da925481ef8ac4af7c3a705645f3ab2e5abb8`.

The BPS is replayed independently and checked with Floating IPS before publication.
