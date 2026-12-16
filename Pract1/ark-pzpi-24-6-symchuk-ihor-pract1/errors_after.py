from pathlib import Path


def load(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return ""
    except PermissionError as error:
        raise RuntimeError(f"Немає доступу до файлу {path}") from error
