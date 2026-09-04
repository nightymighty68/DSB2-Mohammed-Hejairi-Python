"""
Download the flower_photos dataset and split it into
./data/flower/{train,val,test}/<class_name>/*.jpg
using a stratified split (same class proportions in each split).
"""

import pathlib
import shutil
import tarfile
import urllib.request

from sklearn.model_selection import train_test_split

DATASET_URL = "https://storage.googleapis.com/download.tensorflow.org/example_images/flower_photos.tgz"
DOWNLOAD_PATH = pathlib.Path("flower_photos.tgz")
EXTRACT_DIR = pathlib.Path(".")          # tgz extracts to ./flower_photos/<class>/*.jpg
OUTPUT_DIR = pathlib.Path("./data/flower")

TRAIN_RATIO = 0.7
VAL_RATIO = 0.15
TEST_RATIO = 0.15  # must sum to 1.0 with the two above
SEED = 42


def download_dataset():
    if not DOWNLOAD_PATH.exists():
        print("Downloading dataset...")
        urllib.request.urlretrieve(DATASET_URL, DOWNLOAD_PATH)
    else:
        print("Archive already downloaded, skipping.")


def extract_dataset():
    src_dir = EXTRACT_DIR / "flower_photos"
    if not src_dir.exists():
        print("Extracting dataset...")
        with tarfile.open(DOWNLOAD_PATH) as tar:
            tar.extractall(EXTRACT_DIR)
    else:
        print("Dataset already extracted, skipping.")
    return src_dir


def split_dataset(src_dir):
    class_dirs = [d for d in src_dir.iterdir() if d.is_dir()]

    for class_dir in class_dirs:
        class_name = class_dir.name
        image_paths = sorted(class_dir.glob("*.jpg"))

        # Stratified split: split off train first, then split the remainder into val/test
        train_paths, remaining_paths = train_test_split(
            image_paths, train_size=TRAIN_RATIO, random_state=SEED
        )
        val_paths, test_paths = train_test_split(
            remaining_paths,
            train_size=VAL_RATIO / (VAL_RATIO + TEST_RATIO),
            random_state=SEED,
        )

        for split_name, paths in [("train", train_paths), ("val", val_paths), ("test", test_paths)]:
            split_class_dir = OUTPUT_DIR / split_name / class_name
            split_class_dir.mkdir(parents=True, exist_ok=True)
            for img_path in paths:
                shutil.copy(img_path, split_class_dir / img_path.name)

        print(f"{class_name}: {len(train_paths)} train, {len(val_paths)} val, {len(test_paths)} test")


if __name__ == "__main__":
    download_dataset()
    src_dir = extract_dataset()
    split_dataset(src_dir)
    print(f"\nDone. Data saved under: {OUTPUT_DIR.resolve()}")

    # --- Cleanup: remove raw download + extracted tree, keep only the split data ---
    import shutil as _shutil

    # 1. Remove the extracted flower_photos/ directory (the raw, unsplit images)
    if src_dir.exists():
        print(f"\nRemoving raw extracted data: {src_dir}")
        _shutil.rmtree(src_dir)

    # 2. Optionally remove the downloaded .tgz archive (set to False to keep it for re-runs)
    if DOWNLOAD_PATH.exists():
        print(f"Removing downloaded archive: {DOWNLOAD_PATH}")
        DOWNLOAD_PATH.unlink()