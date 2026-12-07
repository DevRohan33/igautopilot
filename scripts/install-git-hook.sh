#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
# Run the personal-data check before every commit in this clone.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
cat > .git/hooks/pre-commit <<'HOOK'
#!/usr/bin/env bash
exec bash scripts/check-no-personal-data.sh
HOOK
chmod +x .git/hooks/pre-commit
echo "pre-commit hook installed: every commit is checked for personal data."
