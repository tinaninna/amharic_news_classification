# review_tool.py
# Run this to review 'uncertain' or any dataset folder quickly.
import os
import csv
import shutil

DATA_ROOT = "datasets"
INDEX_CSV = "index.csv"
CATEGORIES = ["sport", "economics", "accident", "tech", "other", "uncertain"]

def load_index():
    rows = {}
    if os.path.exists(INDEX_CSV):
        with open(INDEX_CSV, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for r in reader:
                rows[r['filename']] = r
    return rows

def update_index_note(filename, new_cat, note):
    # Simplest approach: append a new log row (keeps original index intact)
    with open("index_updates.csv", "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([filename, new_cat, note])

def review_folder(target_folder="uncertain"):
    folder = os.path.join(DATA_ROOT, target_folder)
    if not os.path.exists(folder):
        print("Folder not found:", folder)
        return
    files = sorted([f for f in os.listdir(folder) if f.endswith(".txt")])
    print(f"Reviewing {len(files)} files in {folder}\n")

    for fname in files:
        path = os.path.join(folder, fname)
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        print("="*60)
        print(f"File: {fname}\n")
        print(content[:4000])  # show beginning (adjust length)
        print("\n" + "-"*60)
        print("Choose category: 1)sport 2)economics 3)accident 4)tech 5)other 0)skip q)quit")
        choice = input("Choice: ").strip().lower()
        if choice == "q":
            print("Quitting review.")
            break
        if choice == "0":
            continue
        mapping = {"1":"sport","2":"economics","3":"accident","4":"tech","5":"other"}
        if choice in mapping:
            new_cat = mapping[choice]
            dest_folder = os.path.join(DATA_ROOT, new_cat)
            os.makedirs(dest_folder, exist_ok=True)
            shutil.move(path, os.path.join(dest_folder, fname))
            update_index_note(fname, new_cat, f"moved_by_reviewer to {new_cat}")
            print(f"Moved {fname} -> {new_cat}\n")
        else:
            print("Invalid choice, skipping.")

if __name__ == "__main__":
    print("Review tool. Default target folder: 'uncertain'")
    t = input("Enter target folder (press Enter for 'uncertain'): ").strip()
    if not t:
        t = "uncertain"
    review_folder(t)
