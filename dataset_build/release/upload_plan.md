# WP-INT — Hugging Face Upload & Release Plan: `pakistani-roman-urdu-asr` v1.0.0

Companion to `plan.md` (layout, formats, checksums, storage) and `manifest_schema.json`.
Repo: `<HF_ORG>/pakistani-roman-urdu-asr` (`repo_type="dataset"`), tag `v1.0.0`.
All steps run on the **Colab runtime** (`/content/work/...`) — never download data to the local PC. The local PC only receives tiny text artifacts (`release_record_v1.0.0.json`, validation/verification summaries).

---

## 1. Principles

1. **Private first, public last.** Create the repo private, upload everything, verify remote bytes against local checksums, run smoke tests, and only then flip to public and tag `v1.0.0`.
2. **Token is read implicitly** from the Hugging Face cache file or `HF_TOKEN` environment variable. It is never printed, echoed, logged, committed, passed as a CLI argument, or pasted into chat/issues/notebooks.
3. **Checksums last.** `checksums/` is uploaded only after data, manifests, splits, docs and card are on the Hub, so the repo never advertises a complete `SHA256SUMS` while files are missing. Verification compares the remote tree against `checksums/file_sizes.json`.
4. **Resumable, API-only uploads.** Use `huggingface_hub`'s `upload_large_folder` (chunked, parallel, resumable, no git/LFS setup). Do not `git push`; do not embed tokens in remotes.
5. **No force-push, no tag moves.** A published version is immutable; fixes ship as a new version (`plan.md` §2.2).

---

## 2. Token handling (hard rules)

### 2.1 Token type and scope

- Use a **fine-grained token** (recommended) limited to the owning org / `pakistani-roman-urdu-asr` repo with **write** access to repository contents (plus permission to create the repo), or a classic token with the `write` role if fine-grained repo creation is inconvenient.
- Never use an account password, an admin/owner token, or a token with access to unrelated orgs/repos.
- Token creation/rotation happens in the browser at `https://huggingface.co/settings/tokens` — not on the local PC and never shared with other agents or pasted into any file in this workspace.

### 2.2 Where the token lives (and how `huggingface_hub` finds it)

| Environment | Location | Notes |
|---|---|---|
| Colab runtime | `/root/.cache/huggingface/token` | Already present per `dataset_build/README.md`; `huggingface_hub` reads it automatically. Do not `cat`, `ls -l` with content, or copy it anywhere. |
| Colab Secrets (alternative) | Secret named `HF_TOKEN` → `google.colab.userdata.get("HF_TOKEN")` in-process only | Use only if the cache file is missing; call `login(token=..., add_to_git_credential=False)` and `del` the variable. |
| Local PC | `~/.cache/huggingface/token` | Not needed for uploads (uploads run on Colab). Never copy the Colab token to the local PC. |
| Environment variable | `HF_TOKEN` | Read automatically by `huggingface_hub`; never echo `env`/`printenv` on a machine where it is set. |

### 2.3 Hard rules (violation = stop and rotate token)

- Never run `cat`, `head`, `tail`, `echo`, `print`, `grep` (on token files), `type`, `Get-Content`, `env`, `printenv`, `set`, or `%env` in a way that displays the token or full environment.
- Never pass `--token`, `-t`, `token=...` on a command line (visible in process lists/shell history). Rely on the cache file / `HF_TOKEN` env var; `login(token=...)` only with a value read from Colab Secrets into a Python variable that is never printed.
- Never write the token into notebooks, scripts, `.env`, `build_info.json`, logs, commit messages, manifests, the dataset repo, or chat.
- Never print the full `whoami()` / `repo_info()` payloads that might include auth metadata; print only the username (`me["name"]`).
- Notebook hygiene: use Colab Secrets or the cached token; before sharing/exporting a notebook, **Runtime → Clear all outputs** (and never save outputs containing credentials); the token itself is never typed into a cell.
- Logs: upload logs (`/content/work/logs/*.log`) are text progress output only; `upload_release.py` must not log headers, tokens, or environment variables.
- Staging scan: `release_validate.py` scans every text file in the staging tree for `hf_` token patterns and `HF_TOKEN` assignments and fails the build if found (`plan.md` §10.B).

### 2.4 Auth check (prints only the username)

```python
# Cell 1 (Colab): authenticate without exposing the token
from huggingface_hub import HfApi, login

try:
    me = HfApi().whoami()                      # uses cached token file or HF_TOKEN env var
except Exception:
    # Only if no cached token / env var exists. Reads the Colab Secret in-process; never printed.
    from google.colab import userdata
    _tok = userdata.get("HF_TOKEN")
    login(token=_tok, add_to_git_credential=False)
    del _tok
    me = HfApi().whoami()

print("authenticated as:", me["name"])         # username only; never print me or the token
```

CLI equivalent (username only):

```bash
hf auth whoami 2>/dev/null || huggingface-cli whoami    # huggingface_hub >= 1.x uses `hf`; older uses `huggingface-cli`
```

If authentication fails: stop, fix the cache file/Colab Secret out-of-band (never paste the token into a cell or log), and re-run the check. If a token is ever displayed or written anywhere, treat it as leaked and follow §9.4.

---

## 3. Pre-flight checks (on Colab, before touching the Hub)

```bash
# 3.1 Tool versions + free disk
df -h /content
python -c "import huggingface_hub, datasets, pyarrow, soundfile; print('hf_hub', huggingface_hub.__version__, '| datasets', datasets.__version__, '| pyarrow', pyarrow.__version__, '| soundfile', soundfile.__version__)"

# 3.2 Local validation gate must be green (schema, INV-01..INV-17, checksum self-check, token scan, size budget)
python /content/work/scripts/release_validate.py \
  --repo /content/work/release_repo \
  --schema /content/work/inputs/manifest_schema.json --strict
(cd /content/work/release_repo && sha256sum -c checksums/SHA256SUMS --quiet && echo "local checksums OK")

# 3.3 Staging hygiene: exact expected file set, no .cache, no secrets
cd /content/work/release_repo
find . -type f | wc -l                                  # ~140 files (81 parquet + 34 tar + 4 manifests + splits/docs/stats/checksums)
find . -name '.cache' -o -name '*.tmp' -o -name '.DS_Store'   # must print nothing
python - <<'PY'
import json, re, pathlib
root = pathlib.Path(".")
files = json.loads((root / "checksums/file_sizes.json").read_text(encoding="utf-8"))
listed = {f["path"] for f in files}
on_disk = {p.as_posix().lstrip("./") for p in root.rglob("*") if p.is_file()}
extra = on_disk - listed - {"checksums/SHA256SUMS", "checksums/file_sizes.json"}
print("files:", len(on_disk), "| listed:", len(listed), "| unexpected:", sorted(extra))
assert not extra, "unexpected files in staging"
tok = re.compile(r"hf_[A-Za-z0-9]{20,}")
for p in root.rglob("*"):
    if p.is_file() and p.suffix in {".json", ".jsonl", ".md", ".txt", ".cff", ".py", ".yaml", ".yml"} and p.stat().st_size < 5_000_000:
        assert not tok.search(p.read_text(encoding="utf-8", errors="ignore")), f"token-like string in {p}"
print("staging token scan clean")
PY
```

Go/no-go checklist before upload:

| Check | Requirement |
|---|---|
| WP-QA gate report | PASS (or consensus-only test explicitly flagged for card/changelog) |
| `release_validate.py --strict` | exit code 0 |
| Local `sha256sum -c` | OK |
| Free disk on `/content` | ≥ 10 GB (upload cache/logs) |
| `huggingface_hub` version | ≥ 0.27 for `upload_large_folder` (latest 1.x recommended) |
| Repo name | `<HF_ORG>/pakistani-roman-urdu-asr` agreed with owner; does not already exist with content |
| Auth check (§2.4) | prints the expected HF username |
| Staging token scan | clean |

---

## 4. Step 1 — Create the private dataset repository

```python
# Cell 2 (Colab)
from huggingface_hub import HfApi

REPO_ID = "<HF_ORG>/pakistani-roman-urdu-asr"      # replace <HF_ORG> with the agreed org/user
STAGE   = "/content/work/release_repo"

api = HfApi()
api.create_repo(repo_id=REPO_ID, repo_type="dataset", private=True, exist_ok=True)
info = api.repo_info(repo_id=REPO_ID, repo_type="dataset")
print("repo:", info.id, "| private:", info.private, "| head:", info.sha)
```

- `private=True` is mandatory at creation. `exist_ok=True` makes a retry safe; if the repo already exists **with commits**, stop and confirm with the owner whether you are resuming a failed v1.0.0 upload or looking at an older release (never overwrite another release).
- Verify `info.private is True` before uploading anything.
- Optional CLI equivalent (reads token from cache/env, never pass `--token`): `hf repo create <HF_ORG>/pakistani-roman-urdu-asr --repo-type dataset --private` (older: `huggingface-cli repo create ... --type dataset --private`).

---

## 5. Step 2 — Upload the staging tree

### 5.1 Upload order

1. **Everything except `checksums/`**: `data/parquet/`, `data/wds/`, `manifests/`, `splits/`, `stats/`, `README.md`, `CHANGELOG.md`, `LICENSE`, `NOTICE.md`, `ATTRIBUTION.md`, `CITATION.cff`, `croissant.json`, `licenses/`.
2. **Verify** remote data + small files against local `checksums/file_sizes.json` (§6).
3. **`checksums/`** (`SHA256SUMS`, `file_sizes.json`) — uploaded last via `upload_folder` (small, seconds).
4. **Final parity check** (§6.1) — remote tree must equal `{paths in file_sizes.json} ∪ {checksums/SHA256SUMS, checksums/file_sizes.json}`.
5. Only then: public flip + tag (§7).

To keep `checksums/` out of step 1 without copying 17 GB, temporarily move the small `checksums/` directory aside (instant, same filesystem) and move it back before step 3:

```bash
mv /content/work/release_repo/checksums /content/work/checksums_hold
ls /content/work/checksums_hold      # SHA256SUMS  file_sizes.json
```

### 5.2 Method A (recommended): `upload_large_folder` (resumable, parallel, chunked)

Run in a background-safe way so a Colab cell timeout doesn't interrupt progress; the command is resumable — rerun the identical command after any disconnect and it skips already-uploaded files.

```python
# Cell 3 (Colab) — run after moving checksums/ aside (5.1)
import logging
from huggingface_hub import HfApi

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
api = HfApi()
api.upload_large_folder(
    repo_id=REPO_ID,
    folder_path=STAGE,                 # /content/work/release_repo (no checksums/ at this point)
    repo_type="dataset",
    num_workers=8,                     # 4-8 on Colab; lower if the runtime is unstable
    print_report=True,                 # progress report only; no credentials
)
```

CLI equivalent (log to file; token read implicitly from cache/env):

```bash
nohup hf upload-large-folder "<HF_ORG>/pakistani-roman-urdu-asr" /content/work/release_repo \
  --repo-type dataset --num-workers 8 > /content/work/logs/upload.log 2>&1 &
tail -f /content/work/logs/upload.log        # progress lines only; never contains the token
# older huggingface_hub: replace `hf` with `huggingface-cli`
```

Notes:

- If the installed `huggingface_hub` does not accept `num_workers`/`print_report`, call `api.upload_large_folder(repo_id=REPO_ID, folder_path=STAGE, repo_type="dataset")`.
- `upload_large_folder` may create local state directories (e.g. `.cache/` inside the staging folder or the HF cache). **Never upload them**: they are not in `file_sizes.json`, so the parity check (§6.1) will flag them. If any appear inside `STAGE`, delete them before proceeding and confirm they are not in `api.list_repo_files(...)`.
- No `.gitattributes` or git operations are needed; the Hub stores large files through LFS/Xet automatically.
- Expected duration: ~15–45 min for ~17.5 GB at 10–40 MB/s effective. Colab runtimes can disconnect; rerun the same call to resume. Keep the browser tab alive; do not edit files in `STAGE` while uploading.

### 5.3 Method B (fallback): per-directory `upload_folder`

Use if `upload_large_folder` is unavailable or you prefer directory-by-directory commits (e.g. upload WDS first, delete locally to save disk, then the rest):

```python
from huggingface_hub import HfApi
api = HfApi()

for path_in_repo in ["data/wds", "data/parquet", "manifests", "splits", "stats", "licenses"]:
    api.upload_folder(
        repo_id=REPO_ID, repo_type="dataset",
        folder_path=f"{STAGE}/{path_in_repo}", path_in_repo=path_in_repo,
        commit_message=f"release v1.0.0: {path_in_repo}",
    )
api.upload_folder(                                   # root-level files (README, CHANGELOG, LICENSE, ...)
    repo_id=REPO_ID, repo_type="dataset",
    folder_path=STAGE, path_in_repo="",
    allow_patterns=["README.md", "CHANGELOG.md", "LICENSE", "NOTICE.md", "ATTRIBUTION.md", "CITATION.cff", "croissant.json"],
    commit_message="release v1.0.0: docs and card",
)
```

`upload_folder` is not resumable per chunk for very large folders; it is fine per directory (≤ 10 GB) on a stable connection. After moving `checksums/` back, upload it:

```python
api.upload_folder(
    repo_id=REPO_ID, repo_type="dataset",
    folder_path=f"{STAGE}/checksums", path_in_repo="checksums",
    commit_message="release v1.0.0: checksums (uploaded last)",
)
```

### 5.4 Never upload

- `.cache/`, `__pycache__/`, `.DS_Store`, `*.tmp`, logs, notebooks, scripts, tokens, or any file not listed in `checksums/file_sizes.json` (or `checksums/*`).
- Local-only artifacts (`dataset_build/release/plan.md`, `upload_plan.md`, `release_record_*.json`, validation reports). The schema itself ships inside the repo as `manifests/schema/manifest_schema.json`.

---

## 6. Step 3 — Verify the remote repository

All checks below run **while the repo is still private** and before the tag is created. Save the machine-readable result to `/content/work/logs/remote_verification.json` and copy the small summary to the local PC as `dataset_build/release/validation_report_v1.0.0.json` (text only).

### 6.1 File-list parity and sizes

```python
# Cell 4 (Colab) — after moving checksums/ back into STAGE and uploading it (5.1 step 3)
import hashlib, json, os, random, tempfile
from pathlib import Path
from huggingface_hub import HfApi, hf_hub_download

STAGE = Path("/content/work/release_repo")
REPO_ID = "<HF_ORG>/pakistani-roman-urdu-asr"

def sha256_file(p: Path, chunk=1 << 20) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(chunk), b""):
            h.update(b)
    return h.hexdigest()

listed = json.loads((STAGE / "checksums/file_sizes.json").read_text(encoding="utf-8"))
expected = {f["path"]: {"bytes": f["bytes"], "sha256": f["sha256"]} for f in listed}
for p in ["checksums/SHA256SUMS", "checksums/file_sizes.json"]:
    expected[p] = {"bytes": os.path.getsize(STAGE / p), "sha256": sha256_file(STAGE / p)}

api = HfApi()
remote_files = set(api.list_repo_files(repo_id=REPO_ID, repo_type="dataset", revision="main"))
missing = sorted(set(expected) - remote_files)
unexpected = sorted(remote_files - set(expected))
print("remote files:", len(remote_files), "| expected:", len(expected), "| missing:", missing, "| unexpected:", unexpected)
assert not missing and not unexpected

info = api.repo_info(repo_id=REPO_ID, repo_type="dataset", revision="main", files_metadata=True)
size_mismatch, lfs_checked, lfs_mismatch = [], 0, []
for s in info.siblings:
    exp = expected[s.rfilename]
    if s.size != exp["bytes"]:
        size_mismatch.append((s.rfilename, s.size, exp["bytes"]))
    lfs = getattr(s, "lfs", None)
    if lfs is not None and getattr(lfs, "sha256", None):
        lfs_checked += 1
        if lfs.sha256 != exp["sha256"]:
            lfs_mismatch.append(s.rfilename)
print("size mismatches:", size_mismatch, "| lfs sha256 checked:", lfs_checked, "| lfs mismatches:", lfs_mismatch)
assert not size_mismatch and not lfs_mismatch
```

Pass criteria: `missing == []`, `unexpected == []`, no size mismatches, no LFS/Xet SHA-256 mismatches.

### 6.2 Content verification: all small files + random large shards + freeze hash

```python
# Cell 5 (Colab) — download and hash; delete each large download immediately
SMALL_LIMIT = 2 * 1024 * 1024            # verify every file <= 2 MB in full (manifests, splits, docs, stats, checksums, schema)
rng = random.Random(20261220)
large = sorted(p for p, m in expected.items() if m["bytes"] > SMALL_LIMIT and p.startswith("data/"))
small = sorted(p for p, m in expected.items() if m["bytes"] <= SMALL_LIMIT)
sample = rng.sample([p for p in large if p.startswith("data/parquet/")], 1) \
       + rng.sample([p for p in large if p.startswith("data/wds/")], 1) \
       + rng.sample(large, 1)            # 3 large shards: >=1 parquet, >=1 wds, 1 random
to_check = small + sorted(set(sample))
print("verifying", len(small), "small files +", len(set(sample)), "sampled large shards")

bad = []
with tempfile.TemporaryDirectory(dir="/content/work/tmp") as td:
    for rel in to_check:
        local = Path(hf_hub_download(repo_id=REPO_ID, filename=rel, repo_type="dataset",
                                     revision="main", local_dir=td))
        ok = local.stat().st_size == expected[rel]["bytes"] and sha256_file(local) == expected[rel]["sha256"]
        print(("OK  " if ok else "BAD "), rel)
        if not ok:
            bad.append(rel)
        if expected[rel]["bytes"] > SMALL_LIMIT:
            local.unlink()                # keep disk bounded
    assert not bad, f"remote content mismatches: {bad}"

    # (a) Verify WP-SPLIT freeze hash (romanurdu-split-freeze-v1) from the downloaded splits/split_freeze.sha256
    header, file_lines = {}, []
    for line in (Path(td) / "splits/split_freeze.sha256").read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            k, _, v = line[2:].partition("="); header[k] = v
        elif line.strip():
            digest, _, name = line.partition("  "); file_lines.append((name, digest))
    payload = (header["format"] + "\n" + header["config_sha256"] + "\n" + header["manifest_sha256"] + "\n"
               + header["audio_pairs_sha256"] + "\n" + header["speaker_map_sha256"] + "\n"
               + "".join(f"{d}  {n}\n" for n, d in sorted(file_lines)))
    upstream_freeze = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    assert upstream_freeze == header["freeze_hash"], "upstream freeze_hash mismatch"

    # (b) Verify release projection hash (split_freeze:v1) from downloaded split_assignments.parquet + manifests
    import pyarrow.parquet as pq
    t = pq.read_table(Path(td) / "splits/split_assignments.parquet",
                      columns=["clip_id", "split", "content_component_id"]).to_pylist()
    t.sort(key=lambda r: r["clip_id"].encode("utf-8"))
    canon = "split_freeze:v1\n" + "".join(f"{r['clip_id']}\t{r['split']}\t{r['content_component_id']}\n" for r in t)
    assignments_hash = hashlib.sha256(canon.encode("utf-8")).hexdigest()
    split_manifest = json.loads((Path(td) / "splits/split_manifest.json").read_text(encoding="utf-8"))
    assert upstream_freeze == split_manifest["split_freeze_sha256"]
    assert assignments_hash == split_manifest["split_assignments_sha256"]
    assert ("split_freeze_sha256: `" + upstream_freeze + "`") in (Path(td) / "CHANGELOG.md").read_text(encoding="utf-8")
    assert ("split_assignments_sha256: `" + assignments_hash + "`") in (Path(td) / "CHANGELOG.md").read_text(encoding="utf-8")
    # Download the four manifests (~0.2 GB total), verify their SHA-256, and check their triples
    man = []
    for sp in ["train", "dev", "test", "external_test"]:
        rel = f"manifests/clips.{sp}.jsonl"
        local = Path(hf_hub_download(repo_id=REPO_ID, filename=rel, repo_type="dataset",
                                     revision="main", local_dir=td))
        assert local.stat().st_size == expected[rel]["bytes"] and sha256_file(local) == expected[rel]["sha256"], rel
        for line in local.read_text(encoding="utf-8").splitlines():
            r = json.loads(line); man.append((r["clip_id"], r["split"], r["content_component_id"]))
    man.sort(key=lambda x: x[0].encode("utf-8"))
    assert man == [(r["clip_id"], r["split"], r["content_component_id"]) for r in t]
    print("split_freeze_sha256 verified:", upstream_freeze)
    print("split_assignments_sha256 verified:", assignments_hash)
```

Notes:

- Manifests are ~0.2 GB total and are downloaded in full here (they are the metadata source of truth). If runtime bandwidth is tight, verify `clips.test.jsonl` + `clips.external_test.jsonl` in full and sample 200 lines from `clips.train.jsonl` against the local copy — never skip the two split hashes or the small files.
- To verify **all** shards (optional, thorough, ~17.5 GB download): loop over `large`, download each to the temp dir, compare SHA-256, delete. This is only needed if the sample check or LFS metadata check raises doubt.

### 6.3 Functional smoke tests

```python
# Cell 6 (Colab) — local Parquet decode test (works while repo is private)
from datasets import load_dataset
from pathlib import Path

STAGE = Path("/content/work/release_repo")
for split in ["train", "dev", "test", "external_test"]:
    files = sorted(str(p) for p in (STAGE / "data/parquet").glob(f"{split}-*.parquet"))
    ds = load_dataset("parquet", data_files=files, split="train")
    row = ds[0]
    audio = row["audio"]                    # decoded dict/AudioDecoder if auto-cast worked, else struct {'bytes','path'}
    arr = audio.get("array") if isinstance(audio, dict) else getattr(audio, "array", None)
    sr  = audio.get("sampling_rate") if isinstance(audio, dict) else getattr(audio, "sampling_rate", None)
    assert row["split"] == split and row["schema_version"] == "1.0.0"
    assert row["sample_rate"] == 16000 and row["channels"] == 1 and row["duration_sec"] <= 28.0
    if arr is not None:                     # auto-cast to Audio worked: check decoded audio
        assert sr == 16000 and abs(len(arr) / 16000 - row["duration_sec"]) < 0.01
    else:                                   # fallback path: struct with raw FLAC bytes must still be present
        raw = audio["bytes"] if isinstance(audio, dict) else getattr(audio, "bytes", None)
        assert raw is not None and len(raw) > 0
    print(split, "rows:", len(ds), "| first:", row["clip_id"], "| tier:", row["label_tier"],
          "| decoded:", arr is not None)
```

```python
# Cell 7 (after public flip, §7) — streaming + WDS smoke tests against the Hub
from datasets import load_dataset
import webdataset as wds

stream = load_dataset(REPO_ID, split="test", streaming=True)       # auto-converted via README configs
row = next(iter(stream))
assert row["split"] == "test" and row["audio"]["sampling_rate"] == 16000
print("stream ok:", row["clip_id"], row["duration_sec"])

# WDS: adjust the shard range to the actual external_test/test shard count from stats/dataset_stats.json
url = f"https://huggingface.co/datasets/{REPO_ID}/resolve/main/data/wds/test-00000-of-00001.tar"
sample = next(iter(wds.WebDataset(url).to_tuple("flac", "json", "txt")))
print("wds ok:", sample[1]["clip_id"], sample[2][:60])
```

Additional checks before publishing:

- `croissant.json` parses as JSON and its listed files exist in `file_sizes.json` with matching hashes.
- `README.md` YAML front matter parses (`yaml.safe_load` on the block between the first two `---` lines) and lists exactly `train`, `dev`, `test`, `external_test` pointing at `data/parquet/<split>-*.parquet`.
- `api.repo_info(...).private is True` still holds.

### 6.4 Pass criteria (all must be true before §7)

| # | Check | Evidence |
|---|---|---|
| V1 | Remote file set == `{file_sizes.json paths} ∪ {checksums/SHA256SUMS, checksums/file_sizes.json}` | Cell 4 output |
| V2 | Every remote file size matches `file_sizes.json` | Cell 4 output |
| V3 | LFS/Xet SHA-256 matches where reported | Cell 4 output (`lfs_mismatch == []`) |
| V4 | All small files downloaded and SHA-256 verified | Cell 5 output |
| V5 | ≥ 3 sampled large shards (≥ 1 Parquet, ≥ 1 WDS) downloaded and SHA-256 verified | Cell 5 output |
| V6 | `split_freeze_sha256` (WP-SPLIT `romanurdu-split-freeze-v1`) recomputed from remote `splits/split_freeze.sha256`; `split_assignments_sha256` (`split_freeze:v1`) recomputed from remote `split_assignments.parquet` and matching the manifest triples; both equal `splits/split_manifest.json`, `CHANGELOG.md` | Cell 5 output |
| V7 | Parquet smoke test decodes 16 kHz mono audio, `duration_sec` consistent, all four splits present | Cell 6 output |
| V8 | Front matter + `croissant.json` valid; no `.cache/` or unexpected files remotely | Cells 4–6 + JSON/YAML checks |
| V9 | No token-like strings in remote text files | staging scan (§3.3) + Cell 5 re-hash of those files |

---

## 7. Step 4 — Publish: public flip, tag `v1.0.0`, release record

Only after WP-QA sign-off and all V1–V9 checks pass.

```python
# Cell 8 (Colab) — publish
import datetime, json
from huggingface_hub import HfApi

api = HfApi()

# 7.1 Flip to public (point of no return for visibility; content stays immutable)
api.update_repo_visibility(repo_id=REPO_ID, private=False, repo_type="dataset")

# 7.2 Tag the verified commit
api.create_tag(repo_id=REPO_ID, tag="v1.0.0", repo_type="dataset", revision="main")

# 7.3 Confirm tag resolves and record the commit SHA
refs = api.list_repo_refs(repo_id=REPO_ID, repo_type="dataset")
assert "v1.0.0" in [t.name for t in refs.tags]
tagged = api.repo_info(repo_id=REPO_ID, repo_type="dataset", revision="v1.0.0")
main = api.repo_info(repo_id=REPO_ID, repo_type="dataset", revision="main")
assert tagged.sha == main.sha
print("tag v1.0.0 ->", tagged.sha)
```

Notes:

- `create_tag` needs a recent `huggingface_hub` (≥ 0.24); if your version supports `message=`, pass `"Release v1.0.0: <core_hours> h core + <ext_hours> h locked external test"`. Do not delete/recreate tags once announced.
- If the tag already exists, stop: a published version is immutable. A fix is a new version (v1.0.1 / v1.1.0), never a moved tag.
- Flip visibility **before** creating the tag so the tagged revision is publicly loadable; if the flip succeeds but tagging fails, fix auth/version and create the tag without touching data.

Release record (write locally, small text, **no secrets** — `dataset_build/release/release_record_v1.0.0.json`):

```json
{
  "release_version": "1.0.0",
  "tag": "v1.0.0",
  "repo_id": "<HF_ORG>/pakistani-roman-urdu-asr",
  "repo_type": "dataset",
  "commit_sha": "<tagged.sha from Cell 8>",
  "split_freeze_sha256": "<WP-SPLIT freeze_hash: splits/split_freeze.sha256 # freeze_hash=...>",
  "split_assignments_sha256": "<release projection hash: splits/split_manifest.json>",
  "sha256sums_sha256": "<sha256 of checksums/SHA256SUMS>",
  "manifest_schema_version": "1.0.0",
  "published_at_utc": "2026-12-XXT00:00:00Z",
  "uploaded_by": "<me['name'] from §2.4>",
  "core_hours": 0.0,
  "core_clips": 0,
  "external_test_clips": 0,
  "notes": "test split: human-verified (tier H) | consensus-verified silver (blocker open)"
}
```

Generate it on Colab from the verified values and copy only this small JSON + the verification summary to the local PC (e.g. via the Drive `release_small/` folder or a text-only copy); never copy data, tokens, or logs containing credentials.

---

## 8. Step 5 — Post-release checks

- [ ] Public dataset page loads; card renders; YAML front matter shows license `cc-by-4.0`, languages `ur`, `en`, task `automatic-speech-recognition`.
- [ ] Dataset viewer / datasets-server finishes converting Parquet and shows exactly four splits: `train`, `dev`, `test`, `external_test` (no spurious configs from `manifests/` or `splits/`). Conversion can take a while for ~80k audio rows; if it errors, check front matter paths against actual shard names before changing anything (a README edit after tagging = new PATCH version).
- [ ] `load_dataset(REPO_ID, split="test", streaming=True)` and the WDS URL smoke test (Cell 7) pass against the public repo.
- [ ] `hf_hub_download(repo_id=REPO_ID, filename="checksums/SHA256SUMS", repo_type="dataset", revision="v1.0.0")` works and the file matches the local `SHA256SUMS` SHA-256 recorded in the release record.
- [ ] Tag `v1.0.0` visible on the Hub; commit SHA equals the release record.
- [ ] Local `dataset_build/release/release_record_v1.0.0.json` written and committed in the project's local notes (no secrets).
- [ ] Announce using the **tagged** link (`.../tree/v1.0.0`), with core hours/clips, tiers, sources, and the test-set status (human-verified vs consensus-only).

---

## 9. Rollback and incident handling

### 9.1 Bad or missing file discovered before public flip
Fix locally, regenerate checksums (if any file byte changed, `plan.md` §5.4), re-upload the affected files, re-run §6 verification. Nothing was public; no version bump needed.

### 9.2 Problem discovered after publish (wrong label, corrupt shard, missing file)
Do **not** force-push, delete the tag, or silently overwrite. Fix forward:
1. Prepare corrected staging for `v1.0.1` (metadata-only/doc fix) or `v1.1.0` (any audio/label/clip change), update `CHANGELOG.md`, regenerate checksums and freeze hash as applicable.
2. Upload to the same repo (still public), verify per §6, tag the new version, write a new release record.
3. Note in the changelog what was wrong and which version to use.

### 9.3 PII / rights complaint after publish
1. Immediately make the repo private: `api.update_repo_visibility(repo_id=REPO_ID, private=True, repo_type="dataset")`.
2. Identify affected clips (`clip_id`s), remove them from manifests/Parquet/WDS/splits/stats, regenerate checksums + freeze hash, publish a new version (PATCH/MINOR per `plan.md` §2.2) with a `### Security` changelog entry; notify the reporter and the project owner.
3. If removal is legally required to purge history, ask the org owner to delete the repo and re-upload the cleaned release as a new repo/version (only with explicit owner approval).

### 9.4 Token leak (token displayed, logged, committed, or shared)
1. Revoke the token immediately at `https://huggingface.co/settings/tokens` and issue a new fine-grained token.
2. Update the cache file / Colab Secret out-of-band (never paste the new token into chat/logs/notebook cells).
3. Audit: `api.list_repo_commits(repo_id=REPO_ID, repo_type="dataset")` and scan repo text files for token-like strings; clear notebook outputs; delete leaked logs.
4. If the token reached a public repo or public log: make the dataset repo private, remove the leaked content, and contact HF support if history purge is needed. Record the incident (without the token) in the project notes.

### 9.5 Colab disconnect mid-upload
Reconnect, re-run §2.4 auth check, re-run the identical `upload_large_folder` call (resumes; already-uploaded files are skipped), then continue from §6. Do not delete the staging tree or re-create the repo.

---

## 10. Re-release procedure (deltas only)

| Step | v1.0.1 (metadata/docs fix) | v1.1.0 (clips/labels added or changed) |
|---|---|---|
| Staging | rebuild with `--version 1.0.1` (same clips/splits/labels) | rebuild with `--version 1.1.0`, new freeze hash, new shard counts |
| Schema | unchanged (`schema_version` 1.0.0) | bump `manifest_schema.json` `version`/const if fields change |
| CHANGELOG | new `## [1.0.1]` section on top; freeze hash unchanged | new `## [1.1.0]` section with stats, freeze hash, added/removed/changed counts |
| Upload | `upload_large_folder` (changed files only are uploaded; removed files must be deleted explicitly via `create_commit` deletions) | same |
| Verify | §6 with new `file_sizes.json` | §6 with new `file_sizes.json` |
| Publish | tag `v1.0.1` (repo already public; no visibility flip) | tag `v1.1.0` |
| Record | `release_record_v1.0.1.json` | `release_record_v1.1.0.json` |

Removing files on the Hub requires explicit deletions (`HfApi.create_commit(..., operations=[CommitOperationDelete(path_in_repo=...), ...])`) — never leave stale shards from an older version in the repo, because they are not covered by the new `SHA256SUMS` and will fail parity check V1.

---

## 11. Troubleshooting

| Symptom | Likely cause | Action |
|---|---|---|
| `401 Unauthorized` / `Invalid credentials` | token missing, expired, or revoked | re-check §2.4; refresh cache/Colab Secret; never echo the token |
| `403 Forbidden` on `create_repo` | token lacks write/create rights on `<HF_ORG>` or name is taken | confirm org/name with owner; use a fine-grained token with write access to that org/repo |
| `404` / `Repository Not Found` on upload | wrong `repo_id`/`repo_type`, or token has no access to the private repo | verify `repo_type="dataset"`, exact `<HF_ORG>/pakistani-roman-urdu-asr`, token scope |
| `402`/quota/limit errors | org storage/quota limits | contact org admin; do not delete existing releases to make room |
| `upload_large_folder` missing / `TypeError` on args | older `huggingface_hub` | upgrade (`pip install -U huggingface_hub`); or use Method B (§5.3) |
| Upload stalls/timeouts | Colab network/runtime limits | rerun the same call (resumable); lower `num_workers` to 4; run in background with `nohup` + log |
| `.cache/` or extra files appear remotely | local upload state uploaded | delete locally, remove remotely with `CommitOperationDelete`, re-run parity check V1 |
| `unexpected` files in parity check | stale file from earlier attempt or missing local file | inspect `remote - expected`; delete stale remote files before tagging |
| Dataset viewer conversion fails / shows wrong splits | front matter missing/invalid, glob mismatch, or extra data-like files at root | fix README/config paths **before** tagging; re-upload README + regenerate checksums if pre-tag; post-tag = PATCH version |
| Tag creation fails (`already exists`, unsupported) | tag exists or old `huggingface_hub` | never delete a published tag; upgrade library; bump version for new release |
| `sha256sum -c` fails locally | staging edited after checksums | regenerate `checksums/` (`plan.md` §5.4), re-validate, re-upload changed files + checksums |

---

## 12. Quick reference (copy-paste order on Colab)

```bash
# 0) pre-flight: disk, versions, local validation, checksum self-check, staging scan (§3)
# 1) auth check: prints username only (§2.4)
# 2) create private repo (§4)
# 3) mv /content/work/release_repo/checksums /content/work/checksums_hold
# 4) upload everything else with upload_large_folder (§5.2); rerun if disconnected
# 5) mv /content/work/checksums_hold /content/work/release_repo/checksums
# 6) upload_folder for checksums/ (§5.3 last snippet)
# 7) verify remote: parity, sizes, LFS sha256, small files, sampled shards, freeze hash, smoke tests (§6)
# 8) WP-QA sign-off
# 9) flip public -> create_tag v1.0.0 -> confirm tag -> write local release_record_v1.0.0.json (§7)
# 10) post-release checks (§8)
```

Token rule in one line: **the token stays in `/root/.cache/huggingface/token` (or Colab Secrets / `HF_TOKEN`); it is never printed, echoed, passed on a command line, committed, logged, or pasted anywhere.**
