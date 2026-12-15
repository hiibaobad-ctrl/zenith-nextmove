from huggingface_hub import hf_hub_download
from pathlib import Path

destination = Path("data/raw")
destination.mkdir(parents=True, exist_ok=True)

for filename in ["train.parquet", "eval.parquet"]:
    print(f"\nDownloading {filename}...", flush=True)

    path = hf_hub_download(
        repo_id="Dingdong-Inc/FreshRetailNet-50K",
        filename=f"data/{filename}",
        repo_type="dataset",
        local_dir=str(destination),
    )

    size = Path(path).stat().st_size / 1024**2

    print(f"Completed: {path}")
    print(f"Size: {size:.2f} MB")

print("\nNEXTMOVE DATASET DOWNLOAD COMPLETE")
