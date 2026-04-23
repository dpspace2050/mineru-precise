"""MinerU Precise API: upload local file, poll, download zip with images."""

import requests
import time
import os
import sys
import zipfile
import io

TOKEN = os.environ.get("MINERU_API_TOKEN", "")
BASE_URL = "https://mineru.net/api/v4"
FILE_PATH = r"C:\Users\13056\Downloads\义务教育教科书·数学七年级下册.pdf"
OUTPUT_DIR = r"C:\Users\13056\mineru-downloads\math7b-precise"
MODEL = "vlm"

def main():
    if not TOKEN:
        print("ERROR: MINERU_API_TOKEN not set")
        sys.exit(1)

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {TOKEN}",
    }

    # Step 1: Get upload URL
    print("[1/4] Requesting upload URL...")
    data = {
        "files": [{"name": os.path.basename(FILE_PATH), "data_id": "math7b"}],
        "model_version": MODEL,
        "language": "ch",
        "enable_formula": True,
        "enable_table": True,
    }
    resp = requests.post(f"{BASE_URL}/file-urls/batch", headers=headers, json=data)
    result = resp.json()
    print(f"  Response: code={result.get('code')}, msg={result.get('msg')}")

    if result.get("code") != 0:
        print(f"  ERROR: {result}")
        sys.exit(1)

    batch_id = result["data"]["batch_id"]
    file_urls = result["data"]["file_urls"]
    print(f"  batch_id: {batch_id}")
    print(f"  upload_url: {file_urls[0][:80]}...")

    # Step 2: Upload file
    print(f"[2/4] Uploading {os.path.basename(FILE_PATH)}...")
    with open(FILE_PATH, "rb") as f:
        upload_resp = requests.put(file_urls[0], data=f)
    print(f"  Upload status: {upload_resp.status_code}")
    if upload_resp.status_code not in (200, 201):
        print(f"  ERROR: Upload failed - {upload_resp.text[:200]}")
        sys.exit(1)

    # Step 3: Poll for result
    print("[3/4] Polling for result...")
    start = time.time()
    timeout = 600  # 10 min for a large PDF
    while time.time() - start < timeout:
        resp = requests.get(f"{BASE_URL}/extract-results/batch/{batch_id}", headers=headers)
        result = resp.json()
        extract_results = result.get("data", {}).get("extract_result", [])
        elapsed = int(time.time() - start)

        for r in extract_results:
            state = r.get("state", "unknown")
            if state == "done":
                zip_url = r.get("full_zip_url", "")
                print(f"  [{elapsed}s] Done! zip_url: {zip_url[:80]}...")
                download_and_extract(zip_url)
                return
            elif state == "failed":
                print(f"  [{elapsed}s] FAILED: {r.get('err_msg')}")
                sys.exit(1)
            else:
                progress = r.get("extract_progress", {})
                pages = progress.get("extracted_pages", "?")
                total = progress.get("total_pages", "?")
                print(f"  [{elapsed}s] state={state} pages={pages}/{total}")

        time.sleep(5)

    print(f"Timeout after {timeout}s. Check batch_id: {batch_id}")

def download_and_extract(zip_url):
    print("[4/4] Downloading zip...")
    resp = requests.get(zip_url, stream=True)
    total = int(resp.headers.get("content-length", 0))
    print(f"  Zip size: {total / 1024 / 1024:.1f} MB")

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    zip_path = os.path.join(OUTPUT_DIR, "result.zip")

    downloaded = 0
    with open(zip_path, "wb") as f:
        for chunk in resp.iter_content(chunk_size=8192):
            f.write(chunk)
            downloaded += len(chunk)
            if total and downloaded % (1024 * 1024) < 8192:
                print(f"  Downloaded: {downloaded / 1024 / 1024:.1f}/{total / 1024 / 1024:.1f} MB")

    print(f"  Extracting to {OUTPUT_DIR}...")
    with zipfile.ZipFile(zip_path, "r") as z:
        z.extractall(OUTPUT_DIR)
        names = z.namelist()
        print(f"  Extracted {len(names)} files:")
        for name in names[:20]:
            print(f"    {name}")
        if len(names) > 20:
            print(f"    ... and {len(names) - 20} more")

    # Clean up zip
    os.remove(zip_path)
    print(f"  Removed temp zip.")
    print(f"\nDone! Output at: {OUTPUT_DIR}")

if __name__ == "__main__":
    main()
