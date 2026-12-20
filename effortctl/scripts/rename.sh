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

# Placeholders neither occur in the tree nor contain the old name, so no
# substitution can match text an earlier substitution inserted.
pick_placeholder() {
    local p
    while :; do
        p="__rename_$(od -An -N8 -tx1 /dev/urandom | tr -d ' \n')__"
        [[ $p != *"$old"* && $p != *"$old_import"* ]] || continue
        grep -rIqF --exclude-dir=.git --exclude-dir=.venv --exclude-dir=__pycache__ \
            --exclude-dir=.pytest_cache --exclude-dir=.ruff_cache "$p" "$root" ||
            { printf '%s' "$p"; return; }
    done
}
ph_name=$(pick_placeholder)
ph_import=$(pick_placeholder)

if [[ $old == "$old_import" ]]; then
    # The old name has no hyphen, so one token covers both contexts: Python
    # imports, module paths and package paths use the import name; anything
    # else is the project and command name.
    sed_args=(
        -e "s/src\/$old_import/src\/$ph_import/g"
        -e "s/$old_import\./$ph_import./g"
        -e "s/from $old_import /from $ph_import /g"
        -e "s/^import $old_import\$/import $ph_import/"
        -e "s/$old/$ph_name/g"
    )
else
    sed_args=(
        -e "s/$old_import/$ph_import/g"
        -e "s/$old/$ph_name/g"
    )
fi

# Rewrite every text file in the tree (build caches and .git excluded).
while IFS= read -r -d '' f; do
    case $f in
        */.git/* | */.venv/* | */__pycache__/* | */.pytest_cache/* | */.ruff_cache/*) continue ;;
    esac
    grep -Iq . "$f" || continue
    sed -i "${sed_args[@]}" \
        -e "s/$ph_import/$new_import/g" \
        -e "s/$ph_name/$new/g" "$f"
done < <(find "$root" -type f -print0)

mv "$root/src/$old_import" "$root/src/$new_import"