#!/bin/sh
set -eu

fail() { echo "$*" >&2; exit 1; }
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
unset $(git rev-parse --local-env-vars)
git init -q --template= "$temp/with space"
cp -R .githooks "$temp/with space/"
cp package_system.py ruff.toml system.json "$temp/with space/"
cd "$temp/with space"
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
mkdir -p .git/hooks
echo custom > .git/hooks/pre-commit
if sh .githooks/install.sh 2>/dev/null; then fail "replaced a custom hook"; fi
grep -qx custom .git/hooks/pre-commit
rm .git/hooks/pre-commit
echo lfs > .git/hooks/pre-push
sh .githooks/install.sh
sh .githooks/install.sh
grep -qx lfs .git/hooks/pre-push

cat > justfile <<'FIXTURE'
pre-commit:
    @echo "staged recipe must not run" >&2
    @exit 1
FIXTURE
echo 'raise RuntimeError("must not run")' > package_system.py
echo 'raise RuntimeError("must not run")' > test_branch.py
git add justfile package_system.py test_branch.py system.json
cp system.json original
echo '{}' > system.json
git hook run pre-commit
grep -qx '{}' system.json
git add system.json
mv original system.json
if git hook run pre-commit 2>/dev/null; then fail "accepted invalid staged manifest"; fi
git add system.json
echo 'import os' > test_branch.py
git add test_branch.py
if git hook run pre-commit >/dev/null 2>&1; then fail "accepted invalid Python"; fi
git rm -q -f test_branch.py
echo 'trailing ' > whitespace
git add whitespace
if git hook run pre-commit >/dev/null 2>&1; then fail "accepted whitespace"; fi
git rm -q --cached whitespace
touch .env
git add -f .env
if git hook run pre-commit 2>/dev/null; then fail "accepted .env"; fi
git rm -q --cached .env
printf '%s%s\n' '-----BEGIN ' 'PRIVATE KEY-----' > note.txt
git add note.txt
if git hook run pre-commit 2>/dev/null; then fail "accepted a private key"; fi
git rm -q --cached note.txt
touch .env.example
git add .env.example
git hook run pre-commit
