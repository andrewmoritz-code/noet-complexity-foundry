#!/usr/bin/env python3
"""
Reads a plain-English + parameter hunch JSON exported from the Visual Cockpit
and generates reproducible benchmark manifests for the GitHub Actions 20-shard runner.
"""
import json
import sys
from pathlib import Path

def main(manifest_path: str):
    data = json.loads(Path(manifest_path).read_text())
    print("=== NOET COMPLEXITY FOUNDRY — HUNCH MANIFEST ===")
    print(f"Title       : {data.get('title', 'Untitled Hunch')}")
    print(f"Plain Idea  : {data.get('plain_english_hypothesis', '')}")
    print(f"Experiment  : {data.get('experiment_lane', 'solitaire_roundtrip')}")
    print(f"Shards      : {data.get('shards', 20)}")
    print(f"Alpha Range : {data.get('alpha_min', 3.5)} -> {data.get('alpha_max', 5.0)}")

if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "benchmarks/default_hunch.json"
    main(target)
