"""
Tools for a person to look at lottery data files.
Robert Furuglyas 2026-12-12
In loving memory of Patricia Furuglyas
"""

# Imports
import csv
from pathlib import Path

from ingest import RAW_DIR


# Functions
def choose(options: list[Path], prompt: str) -> Path:
    """Show numbered options, ask the user to pick one, return it."""
    while True:
        print()
        print(prompt)
        for number, item in enumerate(options, start=1):
            print(f"{number}. {item.name}")
        answer = input("Pick a number: ")
        try:
            choice = int(answer)
        except ValueError:
            print()
            print(f"*** Please pick a number between 1 and {len(options)}. ***")
            continue
        if 1 <= choice <= len(options):
            return options[choice -1]
        print()
        print(f"*** Please pick a number between 1 and {len(options)}. ***")

def list_folders(path: Path) -> list[Path]:
    """Return the folders inside path."""
    folders = []
    for item in path.iterdir():
        if item.is_dir():
            folders.append(item)
    return folders

def list_files(folder: Path) -> list[Path]:
    """Return the CSV files inside folder."""
    files = []
    for item in folder.iterdir():
        if item.is_file() and item.suffix == ".csv":
            files.append(item)
    return files

def preview(path: Path, n: int) -> None:
    """Print the first n rows of a CSV file."""
    with open(path, newline="") as f:
        reader = csv.reader(f)
        for count, row in enumerate(reader):
            if count == n:
                break
            print(row)

# Entry point
if __name__ == "__main__":
    folder = choose(list_folders(RAW_DIR), "Please pick lottery data to explore:")
    file = choose(list_files(folder), "Pick a file to explore:")
    print()
    preview(file, 5)