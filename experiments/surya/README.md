# AlphaSolar-Bench Surya historical replay v0.1

This companion requires the AlphaSolar-Bench v1.1.0 release candidate. It regenerates both Surya readouts from native core-SDO pairs and the original Wind and OMNI scalar inputs. Each issue uses the registered image acquisition time. Each fold fits PCA to distinct training images before fitting a Ridge model to labelled training issues. Predictions use only the prior frames and scalar windows. C1 forecasts the local Wind field magnitude at +72 h and C2 forecasts Kyoto Dst at +24 h.

## Environment and data

Linux x86_64, Python 3.10.19 and one BF16-capable NVIDIA GPU. The acceptance machine used one A10, CUDA 12.4 and PyTorch 2.5.1. Install the official matching CUDA build and the listed dependencies in a clean environment. The reference readouts use the v1.1.0 Python 3.9 environment for C1 and the Python 3.11 environment for C2. Check CPU RAM, shared memory and disk. Three decoding workers alone need over 5 GiB of shared memory for the two-frame tensors. Allow at least 20 GiB of system RAM and 140 GB of storage for the public cache.

    python -m pip install torch==2.5.1 torchvision==0.20.1 --index-url https://download.pytorch.org/whl/cu124
    python -m pip install -r requirements-inference.txt

Extract the v1.1.0 benchmark to KIT. Run its benchmark.py reproduce command to generate REPLAY and its exact public scalar inputs SOURCE. Fresh downloads from v1.1.0 use REPLAY/r2/public_downloads/exact. PY39 and PY311 are absolute paths to the appropriate interpreters. Set GPU to an available CUDA device index or UUID. The following command downloads or revalidates every external input, verifies the model source, computes new features and generates two uniform submission CSVs and score receipts. Choose a new RUN directory and either a new IMAGE_CACHE or the cache created by this companion.

    python -B reproduce.py --benchmark KIT --benchmark-run REPLAY --scalar-source SOURCE --image-cache IMAGE_CACHE --python-c1 PY39 --python-c2 PY311 --run RUN --gpu GPU

Input downloads require public network access once. They total about 129.02 GB across 232 NetCDF files and 1.8 GB for the checkpoint. The acquisition checks fix each object by SHA-256, ETag, size and key. Each archive timestamp supplies an early and late frame separated by one hour. The images have 13 native channels at 4096 × 4096 pixels. The lookup in folds.json.gz labels each training and held-out issue with its image timestamp, year and training deadline. Full files, learned vectors, scalar targets and checkpoints are obtained or computed locally.

To validate availability without acquiring all data, run the following one-byte conditional range check.

    python -B fetch_surya_assets.py --probe object_checks.json --workers 8

For split-host use, copy the complete feature JSON directory from the GPU run, unpack this companion next to KIT and run the same readout on the CPU machine. The feature hashes in input_manifest.json verify the resulting little-endian float32 vectors against historical references. Alternative numerical implementations may produce different embeddings and will fail this strict check.

    PY39 -B readout.py --task c1 --kit KIT --run REPLAY --source SOURCE --features FEATURES --out C1_NEW
    PY311 -B readout.py --task c2 --kit KIT --run REPLAY --source SOURCE --features FEATURES --out C2_NEW

## Protocol

The project extractor uses published coefficients and float64 preprocessing intermediates, then casts to float32. The official HelioSpectFormer returns 65,536 final-layer tokens at width 1,280. The extractor averages the token axis in float32 under BF16 autocast. C1 and C2 each fit PCA with 16 components and standardize the concatenated scalar and PCA inputs before Ridge with alpha 1. Train and test times are checked against the v1.1.0 roster. Results can be matched against the historical absolute prediction tolerance of 0.00001 nT.

2023 and 2024 have distinct training and test anchor times within each fold. All 38 C1 and 723 C2 included 2025 test issues reuse the 2024-10-28 anchor, also used at 12 C1 and 192 C2 training issues within that fold. Report year-specific coverage with the pooled score. The availability of the archived image versions postdates the corresponding issues. The common coverage is 346/491 for C1 and 6,058/8,055 for the public C2 population. This readout targets historical archive replay.

## Sources

- The native input release and archive are published by NASA and IBM. [core-SDO](https://huggingface.co/datasets/nasa-ibm-ai4science/core-sdo)
- The frozen model, configuration and scaling coefficients are from this revision. [Surya-1.0](https://huggingface.co/nasa-ibm-ai4science/Surya-1.0/tree/5cc4b5386d5f78fda3896b1389589d4e173bf212)
- The implementation uses this upstream revision. [NASA-IMPACT Surya](https://github.com/NASA-IMPACT/Surya/tree/78b827e4c9e01343210d4c896d6e915c0e03003e)

The external observations, model materials and their terms are provided by their respective publishers. The companion contains project-authored code, input locators and checksums, a training/holdout mapping, environment specifications and documentation.
