# Dotfiles

Shell and editor configuration for macOS and Linux. Requires Git and Bash 3.2
or newer. Run installers as your normal user.

## Install

~~~sh
git clone git@github.com:yuweijun/dotfiles.git
cd dotfiles
./install.sh
~~~

If GitHub SSH is unavailable, clone with
`git clone https://github.com/yuweijun/dotfiles.git` instead.

Choose one installer:

| Installer | What it configures |
| --- | --- |
| `install.sh` | Oh My Zsh with Starship, shared Vim/Neovim settings, and missing vim-plug plugins. Installs missing tools and a Nerd Font when possible. |
| `min.install.sh` | Powerlevel10k for Zsh or Bash-it for Bash, plus server Vim settings. Preserves editor settings when `~/.after.vimrc` exists. |
| `huge.install.sh` | Powerlevel10k for Zsh or Bash-it for Bash, repository vim-plug settings, and tmux, mycli, fzf, dircolors and Alacritty configuration. Also sets up nvm, a local font and a Python virtual environment when available. |

The full profile selects `ZSH_THEME="powerlevel10k/powerlevel10k"` when the
theme and Oh My Zsh are available, and loads `~/.p10k.zsh`. Select a Nerd Font
in your terminal for prompt icons. Run `exec zsh` to load the Zsh configuration;
installers do not change your login shell.

~~~sh
./install.sh --skip-packages    # Skip tools/fonts; install missing plugins
./install.sh --offline         # No downloads or package installation
./huge.install.sh --skip-submodules --skip-packages
~~~

All installers accept `--offline` and `--help`. The minimal/full profiles
initialize submodules at the repository's recorded revisions unless
`--skip-submodules` is set. For the full profile, `--skip-packages` skips
font, nvm and Python environment setup.

Replaced configurations are backed up under `~/.dotfiles-backups/`; the
installer prints the location. Missing optional components are reported and
skipped. `SETUP_HOME=/absolute/path` redirects configuration writes, but does
not isolate package-manager operations.

## Git and downloads

Installer-managed clones and submodule initialization try SSH first, then each
HTTPS proxy in `GITHUB_PROXIES`, then direct HTTPS. No proxy is enabled by
default. File downloads use the HTTPS proxy order followed by the original URL.

~~~sh
GITHUB_PROXIES="https://your-proxy.example" ./install.sh
~~~

The main installer clones `junegunn/vim-plug` to obtain `plug.vim`. Existing
`plug.vim` files and plugin checkouts are reused, without updating plugins.

## Homebrew on macOS

`install.sh` uses an existing Homebrew installation or attempts to install it
with Homebrew's current installer. It installs missing tools through `brew`;
`--skip-packages` disables package and font installation. The minimal/full
profiles do not install Homebrew.

Optional GNU tools and terminal font:

~~~sh
brew install coreutils gnu-sed
brew install --cask font-hack-nerd-font
~~~

## Verify changes

~~~sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
shellcheck -x -P . install.sh min.install.sh huge.install.sh lib/*.sh
~~~
