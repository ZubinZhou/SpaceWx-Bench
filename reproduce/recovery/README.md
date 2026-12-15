# Recover the paper and numerical bundle

[Edit the manuscript](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/increment/joint/recovery/SpaceWx-Bench-KDD-2027-Editor.zip) · [Read the paper or use one download](https://github.com/ZubinZhou/SpaceWx-Bench/tree/ad6a11d11d82143c37cd1b36065602924f8da9a3/companions/increment/joint/paper) · [Replay instructions](https://github.com/ZubinZhou/SpaceWx-Bench/tree/4114525432a33cfea2a4f506e0cc511089d584c8/reproduce/final) · [Preservation files](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/increment/joint/recovery)

Use the [Article ZIP](https://github.com/ZubinZhou/SpaceWx-Bench/tree/ad6a11d11d82143c37cd1b36065602924f8da9a3/companions/increment/joint/paper) for normal scoring. This optional path rebuilds that exact ZIP, without using it as an input. It also produces a separate editor ZIP. The paper is unchanged. In the source embedded in the original article, a relative README link assumes the numerical package is open. The editor copy replaces that one README with a [standalone guide](EDITING.md). All 25 TeX files, six figures and three template files match.

## Keep the components

Use CPython 3.11. Keep `rebuild.py`, `test_rebuild.py`, `EDITING.md` and [sources.json](sources.json) together. The commands below run in the folder containing those files. Start with `python -IBS rebuild.py --list` to see the SHA-256, relative path and commit URL for each of 40 inputs. This prints locations without downloading anything. The two historical study ZIPs are components. Five files, including licenses and environment specifications, are recovered from the earlier paired study. The Article ZIP has 45 members including its manifest.

Choose one input route.

* **Existing repository.** Use a local Git repository containing both commits named in `sources.json`. The reader uses raw Git objects. The checked-out branch and working-tree line endings are immaterial. A shallow or partial clone may lack required objects.
* **Saved files.** Store each file at its listed relative path below a common folder, including the `main/` or `full-materials/` prefix. Preserve case and bytes. Use raw contents, without conversions to local line endings. Keep provider terms and source acknowledgments with the archive.

## Recover into an empty path

The destination must be new. For a local repository substitute its root for `REPO`.

```sh
python -IBS rebuild.py --git REPO restored
python -IBS test_rebuild.py --git REPO checks.json
```

For a set saved under `FILES` use the alternative commands below.

```sh
python -IBS rebuild.py --mirror FILES restored
python -IBS test_rebuild.py --mirror FILES checks.json
```

Check `restored/rebuilt.json`. The article SHA-256 must be `dbdbd61bb078fd168b47ad3ad26e0dde4341a5b68cf2a724460cb33b7cea6329`. Every component and inner member is checked before the outer digest. Compression libraries can affect archive bytes. If any check fails, do not label a repack as the original release. The separate test removes each component and alters it in memory, one at a time, for 80 rejection tests. It verifies the editor ZIP and compares every source member.

The scripts need neither a network download nor third-party Python packages. For the numerical replay, extract the recovered Article ZIP once and follow its README. For editing, upload only the editor ZIP to Overleaf.

This procedure protects a specified published edition if its components remain available. The two older ZIPs and the pinned Git files must themselves be retained. It cannot recreate an unavailable provider edition or recover actual times of receipt. The [D2 original-data procedure](https://github.com/ZubinZhou/SpaceWx-Bench/blob/ed2595ef466cc03c2fab6e33ce18bce2069d6163/reproduce/COVERAGE.md) remains separate.
