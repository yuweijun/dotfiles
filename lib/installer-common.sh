#!/usr/bin/env bash
# Shared by the three entry points; compatible with macOS Bash 3.2.

log() { printf '\n%s\n' "$*"; }
die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

check_directory() {
  local path="$1"
  [[ "$path" == "$setup_home" ]] && return 0
  [[ "$path" == "$setup_home/"* ]] || die "Path outside installation home: $path"
  check_directory "$(dirname -- "$path")"
  [[ ! -L "$path" ]] || die "Linked directory requires manual migration before installation: $path"
  [[ ! -e "$path" || -d "$path" ]] || die "Expected a directory: $path"
}

ensure_directory() {
  check_directory "$1"
  mkdir -p -- "$1"
}

installer_init() {
  setup_home="${SETUP_HOME:-$HOME}"
  [[ "$setup_home" == /* && "$setup_home" != / ]] || die 'SETUP_HOME must be an absolute home-directory path other than /.'
  case "$(uname -s)" in
    Darwin|Linux) ;;
    *) die 'Supported platforms: macOS and Linux.' ;;
  esac
  mkdir -p -- "$setup_home"
  setup_home=$(cd -- "$setup_home" && pwd -P)
  [[ "$setup_home" != / ]] || die 'Refusing to install into /.'
  lock_dir="$setup_home/.dotfiles-install.lock"
  mkdir -- "$lock_dir" 2>/dev/null || die "Installation lock exists: $lock_dir. Remove it only after checking no installer is running."
  work_dir=''
  trap 'installer_cleanup' EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  trap 'printf "ERROR: Installation failed at line %s (status %s). Backups: %s\n" "$LINENO" "$?" "${backup_dir:-none}" >&2' ERR
  printf '%s\n' "$$" > "$lock_dir/pid"
  work_dir=$(mktemp -d "${TMPDIR:-/tmp}/dotfiles-install.XXXXXXXX")
  backup_dir=''
  # Preflight shared parents before downloads or configuration writes.
  local directory
  for directory in .config/nvim .local/bin .local/share/nvim/site .dotfiles-backups; do
    check_directory "$setup_home/$directory"
  done
}

installer_cleanup() {
  local status=$?
  trap - EXIT
  [[ -z "$work_dir" ]] || rm -rf -- "$work_dir"
  rm -f -- "$lock_dir/pid"
  rmdir -- "$lock_dir" 2>/dev/null || true
  exit "$status"
}

ensure_backup() {
  if [[ -z "$backup_dir" ]]; then
    ensure_directory "$setup_home/.dotfiles-backups"
    backup_dir=$(mktemp -d "$setup_home/.dotfiles-backups/$(date +%Y%m%d-%H%M%S).XXXXXXXX")
  fi
}

backup_path() {
  local dest="$1" relative
  [[ -e "$dest" || -L "$dest" ]] || return 0
  check_directory "$(dirname -- "$dest")"
  ensure_backup
  relative="${dest#"$setup_home/"}"
  [[ ! -e "$backup_dir/$relative" && ! -L "$backup_dir/$relative" ]] || die "Already backed up: $dest"
  mkdir -p -- "$(dirname -- "$backup_dir/$relative")"
  # Move the link itself, including broken/relative links, never its target.
  mv -- "$dest" "$backup_dir/$relative"
}

install_file() {
  local source="$1" dest="$2" mode="${3:-644}" stage relative
  [[ -f "$source" ]] || die "Missing configuration: $source"
  ensure_directory "$(dirname -- "$dest")"
  if [[ -f "$dest" && ! -L "$dest" ]] && cmp -s -- "$source" "$dest"; then
    [[ "$mode" != 755 || -x "$dest" ]] || chmod 755 "$dest"
    return 0
  fi
  stage=$(mktemp "$(dirname -- "$dest")/.dotfiles-stage.XXXXXXXX")
  if ! cp -- "$source" "$stage" || ! chmod "$mode" "$stage"; then
    rm -f -- "$stage"
    die "Cannot stage configuration: $dest"
  fi
  backup_path "$dest"
  if ! mv -- "$stage" "$dest"; then
    relative="${dest#"$setup_home/"}"
    if [[ -n "$backup_dir" && ( -e "$backup_dir/$relative" || -L "$backup_dir/$relative" ) ]]; then
      mv -- "$backup_dir/$relative" "$dest"
    fi
    rm -f -- "$stage"
    die "Cannot install configuration: $dest"
  fi
}

install_link() {
  local source="$1" dest="$2"
  [[ -e "$source" ]] || { log "NOTE: Missing $source; skipping $dest."; return 0; }
  ensure_directory "$(dirname -- "$dest")"
  if [[ -L "$dest" && "$(readlink -- "$dest")" == "$source" ]]; then
    return 0
  fi
  backup_path "$dest"
  ln -s -- "$source" "$dest"
}

# Old installers linked ~/.vim to the checkout. Copy it before writing caches
# or plugins, preserving both the original link and the repository contents.
prepare_vim_directory() {
  if [[ -L "$setup_home/.vim" ]]; then
    mkdir "$work_dir/vim-home"
    if [[ -d "$setup_home/.vim" ]]; then
      cp -RP "$setup_home/.vim/." "$work_dir/vim-home/"
    fi
    ensure_backup
    mkdir -p "$backup_dir/migrations"
    mv "$setup_home/.vim" "$backup_dir/migrations/.vim"
    mv "$work_dir/vim-home" "$setup_home/.vim"
  fi
  ensure_directory "$setup_home/.vim"
}

installer_summary() {
  log 'Installation finished. Optional components may have been skipped; see notes above.'
  if [[ -n "$backup_dir" ]]; then
    printf 'Previous configuration: %s\n' "$backup_dir"
  else
    printf '%s\n' 'No existing configuration needed a backup.'
  fi
}
