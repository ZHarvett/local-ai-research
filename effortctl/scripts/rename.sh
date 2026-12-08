#!/usr/bin/env bash
# Rename this project: package directory, project and command names, imports and
# every textual mention under the project root. Usage: scripts/rename.sh NEWNAME
set -euo pipefail

die() { echo "rename: $*" >&2; exit 1; }

[[ $# -eq 1 ]] || die "usage: rename.sh NEWNAME"
new=$1
[[ $new =~ ^[a-z][a-z0-9-]{1,38}$ ]] || die "invalid name '$new' (want ^[a-z][a-z0-9-]{1,38}$)"

root=$(cd "$(dirname "$0")/.." && pwd)
old=$(sed -n 's/^name = "\(.*\)"$/\1/p' "$root/pyproject.toml" | head -n1)
[[ -n $old ]] || die "cannot read the project name from $root/pyproject.toml"
[[ $old != "$new" ]] || die "project is already called '$new'"

old_import=${old//-/_}
new_import=${new//-/_}
[[ -d $root/src/$old_import ]] || die "package directory src/$old_import not found"

# Rewrite every text file in the tree (build caches and .git excluded).
while IFS= read -r -d '' f; do
    case $f in
        */.git/* | */.venv/* | */__pycache__/* | */.pytest_cache/* | */.ruff_cache/*) continue ;;
    esac
    grep -Iq . "$f" || continue
    sed -i -e "s/$old_import/$new_import/g" -e "s/$old/$new/g" "$f"
done < <(find "$root" -type f -print0)

mv "$root/src/$old_import" "$root/src/$new_import"