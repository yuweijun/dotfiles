#!/usr/bin/env bash
# Kept in both repositories so each installer can run independently.
github_clone() {
  local repository="$1" destination="$2" ref="${3:-}" candidate stage proxy
  local candidates=() proxies=() args=(clone --depth=1 --progress)
  [[ ! -e "$destination" && ! -L "$destination" ]] || return 1
  repository="${repository#git@github.com:}"
  repository="${repository#https://github.com/}"
  candidates+=("git@github.com:$repository")
  read -r -a proxies <<< "${GITHUB_PROXIES-}"
  if [[ ${#proxies[@]} -gt 0 ]]; then
    for proxy in "${proxies[@]}"; do
      candidates+=("${proxy%/}/https://github.com/$repository")
    done
  fi
  candidates+=("https://github.com/$repository")
  [[ -z "$ref" ]] || args+=(--branch "$ref")
  for candidate in "${candidates[@]}"; do
    stage=$(mktemp -d "$(dirname -- "$destination")/.git-clone.XXXXXXXX") || return 1
    printf 'Cloning %s\n' "$candidate"
    if GIT_TERMINAL_PROMPT=0 \
      GIT_SSH_COMMAND="${GIT_SSH_COMMAND:-ssh -o BatchMode=yes -o ConnectTimeout=15 -o ServerAliveInterval=15 -o ServerAliveCountMax=2}" \
      git -c http.lowSpeedLimit=1024 -c http.lowSpeedTime=30 "${args[@]}" "$candidate" "$stage/repo"; then
      if git -C "$stage/repo" remote set-url origin "git@github.com:$repository" &&
        mv -- "$stage/repo" "$destination"; then
        rm -rf -- "$stage"
        return 0
      fi
    fi
    rm -rf -- "$stage"
    printf 'Clone attempt failed: %s\n' "$candidate" >&2
  done
  return 1
}

github_submodules() {
  local directory="$1" prefix proxy
  local prefixes=('git@github.com:') proxies=()
  read -r -a proxies <<< "${GITHUB_PROXIES-}"
  if [[ ${#proxies[@]} -gt 0 ]]; then
    for proxy in "${proxies[@]}"; do
      prefixes+=("${proxy%/}/https://github.com/")
    done
  fi
  prefixes+=('https://github.com/')
  for prefix in "${prefixes[@]}"; do
    printf 'Initializing submodules via %s\n' "$prefix"
    if GIT_TERMINAL_PROMPT=0 \
      GIT_SSH_COMMAND="${GIT_SSH_COMMAND:-ssh -o BatchMode=yes -o ConnectTimeout=15 -o ServerAliveInterval=15 -o ServerAliveCountMax=2}" \
      git -C "$directory" -c http.lowSpeedLimit=1024 -c http.lowSpeedTime=30 \
        -c "url.$prefix.insteadOf=https://github.com/" \
        -c "url.$prefix.insteadOf=git://github.com/" \
        -c "url.$prefix.insteadOf=git@github.com:" \
        submodule update --init --recursive; then
      return 0
    fi
  done
  return 1
}
