#!/usr/bin/env bash
# Repository configuration profile; all writes use the shared safety helpers.
set -Eeuo pipefail
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=lib/installer-common.sh
source "$script_dir/lib/installer-common.sh"
# shellcheck source=lib/installer-profiles.sh
source "$script_dir/lib/installer-profiles.sh"
install_profile minimal "$@"
