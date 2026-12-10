import os

OUTPUT_FILE = "full_codebase.txt"
EXCLUDE_DIRS = {"__pycache__", ".git", ".venv", "venv", ".pytest_cache"}
EXCLUDE_EXTENSIONS = {".pyc", ".pdf", ".json", ".sqlite", ".db"}

def export_project(root_dir):
    with open(OUTPUT_FILE, "w", encoding="utf-8") as out:
        out.write("=========================================\n")
        out.write("PROJECT TREE & CODEBASE EXPORT\n")
        out.write("=========================================\n\n")

        out.write("--- FOLDER STRUCTURE ---\n")
        for root, dirs, files in os.walk(root_dir):
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
            level = root.replace(root_dir, '').count(os.sep)
            indent = ' ' * 4 * level
            out.write(f"{indent}{os.path.basename(root)}/\n")
            sub_indent = ' ' * 4 * (level + 1)
            for f in files:
                ext = os.path.splitext(f)[1]
                if ext not in EXCLUDE_EXTENSIONS:
                    out.write(f"{sub_indent}{f}\n")
        
        out.write("\n\n=========================================\n")
        out.write("FILE CONTENTS\n")
        out.write("=========================================\n\n")

        for root, dirs, files in os.walk(root_dir):
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
            for file in files:
                ext = os.path.splitext(file)[1]
                if ext in EXCLUDE_EXTENSIONS or file == OUTPUT_FILE or file == "export_codebase.py":
                    continue

                file_path = os.path.join(root, file)
                rel_path = os.path.relpath(file_path, root_dir)

                out.write(f"\n{'='*80}\n")
                out.write(f"FILE: {rel_path}\n")
                out.write(f"{'='*80}\n\n")

                try:
                    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                        out.write(f.read())
                        out.write("\n")
                except Exception as e:
                    out.write(f"[Gabim gjatë leximit të skedarit: {e}]\n")

    print(f"Exporti përfundoi me sukses te: {OUTPUT_FILE}")

if __name__ == "__main__":
    export_project(os.getcwd())