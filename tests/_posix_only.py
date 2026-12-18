"""Daftar modul tes yang hanya bisa diimpor di POSIX (W-NAT-07).

`xauusd/data_pipeline/ingest.py` dan `tools/phase02b_int/publication.py` mengimpor
`fcntl` di tingkat modul. Keduanya dibekukan dan keputusan port Windows atau
Linux-only untuk W-NAT-07 masih milik owner, jadi kodenya tidak diubah di sini.
Di Windows, modul tes di bawah ini gagal pada saat koleksi (`ModuleNotFoundError:
fcntl`). `tests/conftest.py` mengecualikannya secara eksplisit hanya di Windows,
dan `tests/test_posix_only_isolation.py` memastikan daftar ini persis sama dengan
graf impor, bukan daftar pengecualian bebas.
"""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Path relatif terhadap tests/. Ubah hanya bila graf impor berubah; tes penjaga
# gagal bila daftar ini kurang atau lebih.
POSIX_ONLY = (
    "data_pipeline/test_pipeline.py",
    "data_pipeline/test_qa_resolution.py",
    "phase02b_int/test_integration.py",
    "phase02b_int_cal/test_calendar.py",
    "phase02b_int_iqa/test_iqa_calendar_gaps.py",
    "phase02b_int_iqa/test_iqa_engine_parity.py",
    "phase02b_int_iqa/test_iqa_publication.py",
    "phase02b_int_iqa/test_iqa_reconcile_schema.py",
)
POSIX_MODULES = ("fcntl",)


def _top_level_imports(tree):
    """Impor yang dieksekusi saat modul dimuat (bukan di dalam fungsi)."""
    stack = list(tree.body)
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            continue
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            yield node
        stack.extend(ast.iter_child_nodes(node))


def _find(name, search):
    parts = name.split(".")
    for base in search:
        for candidate in (base.joinpath(*parts).with_suffix(".py"),
                          base.joinpath(*parts, "__init__.py")):
            if candidate.is_file():
                return candidate
    return None


def _package_of(path):
    return list(path.relative_to(ROOT).parts[:-1])


def _imported_names(node, path):
    if isinstance(node, ast.Import):
        for alias in node.names:
            parts = alias.name.split(".")
            yield from (".".join(parts[:i]) for i in range(1, len(parts) + 1))
        return
    if node.level:
        package = _package_of(path)
        package = package[:len(package) - (node.level - 1)]
        base = ".".join(package + ([node.module] if node.module else []))
    else:
        base = node.module
    parts = base.split(".")
    yield from (".".join(parts[:i]) for i in range(1, len(parts) + 1))
    for alias in node.names:
        yield f"{base}.{alias.name}"


def reaches_posix_only(path, _seen=None):
    """True bila impor tingkat modul `path` (transitif) mencapai `fcntl`."""
    seen = set() if _seen is None else _seen
    path = path.resolve()
    if path in seen:
        return False
    seen.add(path)
    # Seperti pytest rootdir/prepend: direktori berkas tes ikut di sys.path.
    search = [path.parent, ROOT] if path.is_relative_to(ROOT / "tests") else [ROOT]
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in _top_level_imports(tree):
        for name in _imported_names(node, path):
            if name in POSIX_MODULES:
                return True
            found = _find(name, search)
            if found is not None and reaches_posix_only(found, seen):
                return True
    return False
