"""Loaders for the bundled corpus and gold question set."""
import json
import os

_DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


def load_corpus(data_dir=None):
    path = os.path.join(data_dir or _DATA_DIR, "corpus.json")
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data["documents"]


def load_gold(data_dir=None):
    path = os.path.join(data_dir or _DATA_DIR, "gold.json")
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data["questions"]
