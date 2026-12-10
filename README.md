# Install

Clone the repository, then choose a profile. Requires Bash 3.2 or newer on macOS
or Linux; run as your normal user. Package installation uses sudo when required.

~~~sh
git clone git@github.com:yuweijun/dotfiles.git
cd dotfiles
./install.sh
~~~

| Entry point | Configuration |
| --- | --- |
| `install.sh` | Oh My Zsh, Starship, shared Vim/Neovim configuration and 14 vim-plug plugins. Installs missing tools and a Nerd Font when possible. |
| `min.install.sh` | Repository shell configuration (Powerlevel10k for Zsh, Bash-it for Bash) and server Vim configuration. Keeps editor settings when `.after.vimrc` exists. |
| `huge.install.sh` | Repository shell and vim-plug configuration, plus tmux, mycli, fzf, dircolors and Alacritty. Sets up a local Nerd Font, pinned nvm and a Python virtual environment when missing. |

All entry points work from any directory, including paths with spaces. They do
not change your login shell. Run `--help` for options.

~~~sh
./install.sh --skip-packages    # Configure tools; still download missing plugins
./install.sh --offline         # Local configuration only; no downloads/packages
./min.install.sh --offline
./huge.install.sh --skip-submodules --skip-packages
SETUP_HOME=/absolute/test-home ./install.sh --offline
~~~

`--offline` works with all profiles. `--skip-submodules` is available for the
minimal/full profiles; otherwise they initialize submodules at the revisions
recorded by this repository. They never run `git checkout` across submodules.
`SETUP_HOME` redirects installer file writes; generated configurations use the
home of the user who later loads them. It does not sandbox package managers.

Existing configurations are moved into a unique directory under
`~/.dotfiles-backups/` before replacement. Regular files, directories and dangling
symlinks are preserved. Identical files and links are left unchanged. If `~/.vim`
is a link from an earlier installation, its contents are copied into a private
Vim directory; the original link is saved as `migrations/.vim` in the backup.
Other linked parent directories (for example, `~/.config`) require manual
migration; the installer stops instead of writing through them.

The installer prints the backup location. To restore a setting, move the new
file aside and move its corresponding backup to its original path. Restore
relative symlinks to their original location. Backups are never overwritten or
pruned automatically. A lock at `~/.dotfiles-install.lock` prevents overlapping
runs; after a hard termination, remove a stale lock only after confirming no
installer is running. Configuration errors exit nonzero and identify the failure;
optional download/package failures print notes and allow available components
to be configured. Installation is not an all-or-nothing transaction.

The full profile selects Powerlevel10k through Oh My Zsh with
`ZSH_THEME="powerlevel10k/powerlevel10k"` when both are available, and loads
your existing `~/.p10k.zsh` configuration.

The full profile preserves existing SSH policy and does not start an agent or
enable forwarding. It uses Python's built-in `venv`, without system-wide pip
installs. It uses vim-plug (`plug` remains an accepted legacy argument); run
`:PlugInstall` in Vim after installation. The old Vundle/Dein installer scripts
are not invoked. Missing repository components are reported and skipped, which
is useful for offline installs from a partial checkout.

Starship uses 24-bit colors when COLORTERM or terminfo reports true-color support,
otherwise ANSI 256 colors. Vim/Neovim use Molokai with termguicolors disabled.
Select a Nerd Font in your terminal for the intended icons.

`install.sh` downloads directly from GitHub by default. To use trusted proxy
prefixes, explicitly configure them; the original URL is the final fallback:

~~~sh
GITHUB_PROXIES="https://your-proxy.example https://another-proxy.example" ./install.sh
GITHUB_PROXIES="" ./install.sh
~~~

Installer Git clones try GitHub SSH first, then HTTPS through each configured
GITHUB_PROXIES prefix, then direct HTTPS. Recursive submodule initialization
uses the same order. Failed clone attempts use separate temporary directories.
File downloads also use the configured HTTPS proxy order.
The main installer bootstraps vim-plug by cloning junegunn/vim-plug in this
same order and copying plug.vim from the checkout. Existing plug.vim files and
plugin checkouts are reused; rerunning an installer does not update them.

Run installer regression tests without installing packages:

~~~sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
shellcheck -x install.sh min.install.sh huge.install.sh lib/installer-*.sh
~~~

# git submodule support problem for old git version

## update git on centos

### centos 6.5

    $ yum install -y http://opensource.wandisco.com/centos/6/git/x86_64/wandisco-git-release-6-1.noarch.rpm

### centos 7

    $ yum install -y http://opensource.wandisco.com/centos/7/git/x86_64/wandisco-git-release-7-2.noarch.rpm

### github unable to access SSL connect error

    $ yum update -y nss curl libcurl

### install new git vertion

    $ yum install -y git

# install homebrew on Mac OS X

    $ os/macosx.sh

# install GNU ls and sed for Mac OS X

    $ brew install coreutils gnu-sed

## optional for MacOS installing extra applications

    $ cd os
    $ brew bundle

## optional for MacOS import Terminal.app colorscheme

1. Double click on selected `Dark Pastel.terminal` file. It will open a new Terminal window with that color scheme, or execute those below commands in terminal:

    $ open os/macos-terminal-themes
    $ open 'Dark Pastel.terminal'

2. Set the scheme as the default one with Shell -> `Use Settings as Default`.
3. Change `Dark pastel` profile theme, text font using `Hack Nerd Font` and set font size as `16`.

## optional install karabiner config for MacOS

    $ brew cask install karabiner-elements
    $ config/karabiner.sh

## optional install hammerspoon config for MacOS

    $ brew cask install hammerspoon
    $ config/hammerspoon.sh

## optional install applications and screensavers for MacOS

    $ brwe tap "homebrew/cask"
    $ brew cask install iterm2
    $ brew cask install google-chrome
    $ brew cask install fliqlo clocksaver
    $ xattr -rc "$HOME/Library/Screen Savers"

## optional install fonts for MacOS

    $ brew tap "homebrew/cask-fonts"
    $ brew cask install font-dejavu-sans-mono-for-powerline
    $ brew cask install font-menlo-for-powerline
    $ brew cask install font-meslo-for-powerline
    $ brew cask install font-source-code-pro-for-powerline
    $ brew cask install font-meslo-nerd-font-mono
    $ brew cask install font-droid-sans-mono-for-powerline
    $ brew cask install font-fira-mono-for-powerline
    $ brew cask install font-fira-code
    $ brew cask install font-firacode-nerd-font-mono
    $ brew cask install font-fontawesome font-awesome-terminal-fonts

