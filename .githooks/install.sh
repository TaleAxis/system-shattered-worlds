#!/bin/sh
set -eu

if git config --get core.hooksPath >/dev/null; then
    echo "Custom core.hooksPath set. Preserving the existing hook directory." >&2
    exit 1
fi
hook=$(git rev-parse --git-path hooks/pre-commit)
if [ -L "$hook" ] || { [ -e "$hook" ] && ! grep -qx '# TaleAxis pre-commit' "$hook"; }; then
    echo "Preserving existing $hook. Integrate it before installing." >&2
    exit 1
fi

# Record only tool directories for GUI clients, separately for each Git worktree.
dirs=
for tool in just python3 python ruff typos actionlint zizmor; do
    if path=$(command -v "$tool"); then
        case "$path" in
            /*) dir=$(dirname "$path") ;;
            *) continue ;;
        esac
        case ":$dirs:" in
            *":$dir:"*) ;;
            *) dirs="${dirs:+$dirs:}$dir" ;;
        esac
    fi
done
command -v just >/dev/null || { echo "Run mise exec -- just hooks" >&2; exit 1; }
mkdir -p "$(dirname "$hook")"
cp .githooks/pre-commit "$hook"
chmod +x "$hook"
printf '%s\n' "$dirs" > "$(git rev-parse --absolute-git-dir)/taleaxis-hooks.path"
echo "Installed $hook"
