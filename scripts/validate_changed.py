#!/usr/bin/env python3
"""Ratchet validation of the specs a pull request changes.

Run it from the root of a spec registry (or pass ``--repo``). The full SDD
validator reports many errors on the historical specs of a registry
(``files_to_modify`` as strings, 3-digit task counters, ``layer`` values, ...).
Fixing them all is a separate job, but the problem must not grow. For every
``features/**/*.yaml`` file that the branch adds or modifies, this script
validates the file as it is now and, for modified files, as it was at the merge
base, and fails only on the errors that are NEW:

* modified or renamed file: errors that did not exist before (same field and
  message; list indexes are ignored), counted so a repeated error fails too;
* added file: every error, except the conventions listed in
  ``validate-changed.ignore`` (documented drift the registries follow on
  purpose until the schemas are aligned) or in the file of ``--ignore-file``.

Warnings never fail. Exit code: 0 ok, 1 new errors, 2 usage or environment
error.
"""

import argparse
import collections
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_IGNORE_FILE = SCRIPT_DIR / "validate-changed.ignore"
DEFAULT_VALIDATOR = SCRIPT_DIR / "validate_specs.py"
DEFAULT_SCHEMAS = SCRIPT_DIR.parent / "context" / "sdd-specs"
SPEC_PATH = re.compile(r"^features/.+\.ya?ml$")
# `ERROR <path> [<field>]: <message>`; the field may contain brackets.
ERROR_LINE = re.compile(r"^ERROR\s+(\S+)\s+\[(.*?)\]:\s+(.*)$")
INDEX = re.compile(r"\[\d+\]")


class UsageError(Exception):
    pass


def git(*args: str, cwd: Path) -> str:
    result = subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        raise UsageError(f"git {' '.join(args)} fallo: {result.stderr.strip()}")
    return result.stdout


def changed_specs(base: str, cwd: Path) -> tuple[str, list[tuple[str, str | None, str]]]:
    """Merge base and the changed spec files as (status, old path, new path)."""
    merge_base = git("merge-base", base, "HEAD", cwd=cwd).strip()
    out = git(
        "diff", "--name-status", "--find-renames", "--diff-filter=AMR",
        f"{merge_base}...HEAD", "--", "features/", cwd=cwd,
    )
    changes = []
    for line in out.splitlines():
        parts = line.split("\t")
        status = parts[0][0]
        if status == "R":
            old, new = parts[1], parts[2]
        else:
            old, new = None, parts[1]
        if SPEC_PATH.match(new):
            changes.append((status, old, new))
    return merge_base, changes


def run_validator(validator: Path, schemas: Path, files: list[Path], root: Path) -> list[tuple[str, str, str]]:
    """Errors of `files` as (path relative to `root`, normalized field, message)."""
    if not files:
        return []
    result = subprocess.run(
        [sys.executable, str(validator), "--schemas", str(schemas), "--quiet", *map(str, files)],
        capture_output=True, text=True, check=False,
    )
    if result.returncode not in (0, 1):
        raise UsageError(
            f"el validador fallo (exit {result.returncode}): "
            f"{(result.stderr or result.stdout).strip()}"
        )
    errors = []
    for line in result.stdout.splitlines():
        match = ERROR_LINE.match(line)
        if not match:
            continue
        path, field, message = match.groups()
        rel = os.path.relpath(path, root)
        errors.append((rel, INDEX.sub("[N]", field), message))
    if result.returncode == 1 and not errors:
        # A crashed validator also exits with 1: without this it would pass as "no errors".
        raise UsageError(
            "el validador salio con 1 sin reportar errores: "
            f"{(result.stderr or result.stdout).strip()}"
        )
    return errors


def load_ignore(path: Path | None) -> list[re.Pattern]:
    if path is None or not path.exists():
        return []
    patterns = []
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if line and not line.startswith("#"):
            patterns.append(re.compile(line))
    return patterns


def is_tolerated(error: tuple[str, str, str], patterns: list[re.Pattern]) -> bool:
    _, field, message = error
    text = f"{field}: {message}"
    return any(p.search(text) for p in patterns)


def find_new_errors(
    base: str, validator: Path, schemas: Path, ignore: list[re.Pattern], cwd: Path
) -> tuple[list[tuple[str, str, str]], int, int]:
    """(new errors, files checked, pre-existing errors tolerated)."""
    merge_base, changes = changed_specs(base, cwd)
    if not changes:
        return [], 0, 0

    head_errors = run_validator(validator, schemas, [cwd / new for _, _, new in changes], cwd)

    base_errors: list[tuple[str, str, str]] = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp_root = Path(tmp)
        base_files = []
        for status, old, new in changes:
            if status == "A":
                continue
            source = old or new
            target = tmp_root / new  # keep the NEW path so errors compare equal
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(git("show", f"{merge_base}:{source}", cwd=cwd))
            base_files.append(target)
        base_errors = run_validator(validator, schemas, base_files, tmp_root)

    added = {new for status, _, new in changes if status == "A"}
    previous = collections.Counter(base_errors)
    new_errors: list[tuple[str, str, str]] = []
    tolerated = 0
    for error in head_errors:
        if error[0] in added:
            if is_tolerated(error, ignore):
                tolerated += 1
            else:
                new_errors.append(error)
        elif previous[error] > 0:
            previous[error] -= 1
            tolerated += 1
        else:
            new_errors.append(error)
    return new_errors, len(changes), tolerated


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--base", default="origin/main", help="rama base del PR (por defecto origin/main)")
    parser.add_argument("--repo", default=".", help="raiz del registro de specs (por defecto el directorio actual)")
    parser.add_argument("--validator", default=str(DEFAULT_VALIDATOR),
                        help="validate_specs.py (por defecto el de este repositorio)")
    parser.add_argument("--schemas", default=str(DEFAULT_SCHEMAS),
                        help="directorio con los *.schema.yaml (por defecto los de este repositorio)")
    parser.add_argument("--ignore-file", default=str(DEFAULT_IGNORE_FILE),
                        help="convenciones toleradas en archivos nuevos")
    args = parser.parse_args(argv)

    repo = Path(args.repo).resolve()
    validator = Path(args.validator).resolve()
    schemas = Path(args.schemas).resolve()
    if not validator.is_file():
        print(f"No se encontro el validador: {validator}. Usa --validator.")
        return 2
    if not schemas.is_dir():
        print(f"No se encontraron los schemas: {schemas}. Usa --schemas.")
        return 2

    try:
        new_errors, checked, tolerated = find_new_errors(
            args.base, validator, schemas, load_ignore(Path(args.ignore_file)), repo
        )
    except UsageError as exc:
        print(f"Error: {exc}")
        return 2

    if checked == 0:
        print("Sin cambios en features/: nada que validar.")
        return 0
    print(f"Specs cambiadas: {checked} | errores nuevos: {len(new_errors)} | "
          f"errores previos o convenciones toleradas: {tolerated}")
    for path, field, message in new_errors:
        print(f"ERROR {path} [{field}]: {message}")
    if new_errors:
        print("Resultado: FALLO. Corrige los errores nuevos (los errores historicos no se exigen).")
        return 1
    print("Resultado: OK (no se agregaron errores).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
