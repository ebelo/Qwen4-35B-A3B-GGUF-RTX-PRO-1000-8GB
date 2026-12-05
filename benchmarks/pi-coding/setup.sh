#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
source_repo=${1:-https://github.com/ebelo/local-agent-bench.git}
base=cdb7aa12762d03e6470023f0bf53b5100cf8d892
fix=9c1c65003972dd4e3f01dd356156d7ac8d2d7904
expected=2d297096700d3c0e09951b12d5b4d30f2cc3ac6a

if [[ -e fixture ]]; then
    printf '%s\n' 'fixture already exists. Use a fresh checkout to rebuild it.' >&2
    exit 1
fi
git init -q fixture
git -C fixture config core.autocrlf false
git -C fixture fetch -q --depth=1 "$source_repo" "$base" "$fix"
git -C fixture checkout -q --detach "$base"
git -C fixture show "$fix:tests/test_react.py" > fixture/tests/test_react.py
cat > fixture/check-bug.sh <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
python3 -m pytest -q tests/test_react.py
printf '%s\n' BENCHMARK_TESTS_PASSED
EOF
git -C fixture add --chmod=-x -- tests/test_react.py check-bug.sh

export GIT_AUTHOR_NAME='Benchmark fixture' GIT_COMMITTER_NAME='Benchmark fixture'
export GIT_AUTHOR_EMAIL='benchmark@example.invalid' GIT_COMMITTER_EMAIL='benchmark@example.invalid'
export GIT_AUTHOR_DATE='1796455729 +0100' GIT_COMMITTER_DATE='1796455729 +0100'
tree=$(git -C fixture write-tree)
commit=$(git -C fixture commit-tree "$tree" -p "$base" -m 'Expose historical ReAct regression test')
if [[ "$commit" != "$expected" ]]; then
    printf 'Fixture mismatch: expected %s, got %s\n' "$expected" "$commit" >&2
    exit 1
fi
git -C fixture checkout -q --detach "$commit"
printf 'Verified fixture %s\n' "$commit"

cd fixture
if output=$(bash check-bug.sh 2>&1); then
    printf '%s\n' 'Expected the regression to fail.' >&2
    exit 1
fi
printf '%s\n' "$output"
[[ "$output" == *'1 failed, 4 passed'* && "$output" == *"'INVALID_TOOL_SYNTAX' != 'PASS'"* ]]
