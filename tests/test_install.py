import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class InstallerTests(unittest.TestCase):
    def run_helpers(self, body):
        source = (ROOT / 'install.sh').read_text()
        helpers = (ROOT / 'lib/git-clone.sh').read_text() + '\n' + source[source.index('github_proxies='):source.index('run_privileged()')]
        with tempfile.TemporaryDirectory() as directory:
            env = dict(os.environ, COLORTERM='', TERM='xterm-256color',
                       GITHUB_PROXIES='https://proxy-one https://proxy-two', TEST_DIR=directory)
            result = subprocess.run(['bash', '-c', 'set -euo pipefail\n'
                                     'log() { :; }\noffline=false\nwork_dir="$TEST_DIR"\n'
                                     + helpers + '\n' + body],
                                    env=env, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)

    def test_truecolor_detection(self):
        self.run_helpers('''
infocmp() { printf '%s\\n' 'xterm, colors#256,'; }
tput() { echo 256; }
! terminal_supports_truecolor
COLORTERM=truecolor; terminal_supports_truecolor
COLORTERM=24bit; terminal_supports_truecolor
COLORTERM=; TERM=xterm-direct; terminal_supports_truecolor
TERM=xterm-256color
infocmp() { printf '\\tTc,\\n'; }; terminal_supports_truecolor
infocmp() { printf '\\tRGB,\\n'; }; terminal_supports_truecolor
infocmp() { return 1; }; tput() { echo 16777216; }; terminal_supports_truecolor
tput() { return 1; }; ! terminal_supports_truecolor
''')

    def test_git_uses_ssh_without_http_proxies_and_preserves_existing_repo(self):
        self.run_helpers("""
git() {
  while [[ "$1" == -c ]]; do shift 2; done
  [[ "$1" == clone ]] || return 0
  local url="$4" dest="$5"
  printf '%s\\n' "$url" >> "$TEST_DIR/attempts"
  [[ ! -e "$dest" ]]
  mkdir -p "$dest/.git"
  [[ "$url" == git@github.com:org/repo.git ]]
}
git_clone git@github.com:org/repo.git "$TEST_DIR/repo"
[[ -d "$TEST_DIR/repo/.git" ]]
[[ "$(cat "$TEST_DIR/attempts")" == git@github.com:org/repo.git ]]
! git_clone git@github.com:org/repo.git "$TEST_DIR/repo"
[[ "$(wc -l < "$TEST_DIR/attempts")" -eq 1 ]]
[[ -d "$TEST_DIR/repo/.git" ]]
""")

    def test_git_cleans_failed_clone(self):
        self.run_helpers("""
git() {
  while [[ "$1" == -c ]]; do shift 2; done
  mkdir -p "$5/.git"
  return 1
}
! git_clone git@github.com:org/repo.git "$TEST_DIR/failed"
[[ ! -e "$TEST_DIR/failed" ]]
[[ -z "$(find "$TEST_DIR" -name '.git-clone.*' -print)" ]]
""")

    def test_clone_ssh_then_proxies_then_direct_https(self):
        self.run_helpers("""
git() {
  while [[ "$1" == -c ]]; do shift 2; done
  [[ "$1" == clone ]] || return 0
  [[ ! -e "$5" ]]
  echo "$4" >> "$TEST_DIR/attempts"
  mkdir -p "$5/.git"
  [[ "$4" == https://github.com/org/repo.git ]]
}
git_clone git@github.com:org/repo.git "$TEST_DIR/repo"
expected=$'git@github.com:org/repo.git\\nhttps://proxy-one/https://github.com/org/repo.git\\nhttps://proxy-two/https://github.com/org/repo.git\\nhttps://github.com/org/repo.git'
[[ "$(cat "$TEST_DIR/attempts")" == "$expected" ]]
[[ -d "$TEST_DIR/repo/.git" ]]
[[ -z "$(find "$TEST_DIR" -name '.git-clone.*' -print)" ]]
""")

    def test_submodules_fall_back_from_ssh_to_proxy(self):
        self.run_helpers("""
git() {
  echo "$*" >> "$TEST_DIR/attempts"
  [[ "$*" == *url.https://proxy-one/https://github.com/.insteadOf=https://github.com/* ]]
}
github_submodules "$TEST_DIR"
[[ "$(wc -l < "$TEST_DIR/attempts")" -eq 2 ]]
[[ "$(head -n 1 "$TEST_DIR/attempts")" == *url.git@github.com:.insteadOf=https://github.com/* ]]
""")

    def test_disabled_proxies_and_non_github_urls(self):
        self.run_helpers('''
[[ "$(github_urls https://example.com/org/repo.git)" == https://example.com/org/repo.git ]]
github_proxies=()
[[ "$(github_urls https://github.com/org/repo.git)" == https://github.com/org/repo.git ]]
''')

    def test_download_proxy_fallback(self):
        self.run_helpers('''
curl() {
  local url='' out=''
  while [[ $# -gt 0 ]]; do
    case "$1" in
      https://*) url="$1" ;;
      -o) shift; out="$1" ;;
    esac
    shift
  done
  echo "$url" >> "$TEST_DIR/attempts"
  echo partial > "$out"
  [[ "$url" == https://raw.githubusercontent.com/org/repo/main/file ]]
}
download https://raw.githubusercontent.com/org/repo/main/file "$TEST_DIR/file"
[[ "$(wc -l < "$TEST_DIR/attempts")" -eq 3 ]]
''')

    @unittest.skipUnless(shutil.which('vim'), 'Vim is required for generated config validation')
    def test_generated_configs_for_both_color_modes(self):
        for truecolor in (True, False):
            with self.subTest(truecolor=truecolor), tempfile.TemporaryDirectory() as directory:
                home = Path(directory) / 'home'
                binaries = Path(directory) / 'bin'
                binaries.mkdir()
                autoload = home / '.vim/autoload'
                autoload.mkdir(parents=True)
                (autoload / 'plug.vim').write_text('''
function! plug#begin(...)
  command! -nargs=+ Plug echo <args>
endfunction
function! plug#end()
endfunction
''')
                for name, script in {
                    'uname': 'echo Linux',
                    'starship': 'exit 0',
                    'git': '''
while [ "$1" = -c ]; do shift 2; done
if [ "$1" = clone ]; then
  echo "$4" >> "$SETUP_HOME/clones"
  mkdir -p "$5/.git"
fi
''',
                    'curl': 'exit 1',
                    'infocmp': 'exit 1',
                    'tput': 'echo 256',
                }.items():
                    path = binaries / name
                    path.write_text('#!/usr/bin/env bash\n' + script + '\n')
                    path.chmod(0o755)
                env = dict(os.environ, SETUP_HOME=str(home),
                           PATH=str(binaries) + os.pathsep + os.environ['PATH'],
                           COLORTERM='truecolor' if truecolor else '', TERM='xterm-256color',
                           GITHUB_PROXIES='https://proxy-one https://proxy-two')
                if truecolor:
                    fonts = home / '.local/share/fonts/TestNerd'
                    fonts.mkdir(parents=True)
                    (fonts / 'Test.ttf').write_text('font marker')
                result = subprocess.run(['bash', str(ROOT / 'install.sh'), '--skip-packages'],
                                        cwd=directory, env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
                config = (home / '.config/starship.toml').read_text()
                self.assertIn('bg:#9A348E' if truecolor else 'bg:164', config)
                self.assertEqual('#9A348E' in config, truecolor)
                vimrc = (home / '.vimrc').read_text()
                self.assertEqual(vimrc.count("  Plug '"), 14)
                self.assertIn('silent! colorscheme molokai', vimrc)
                self.assertNotIn('\nset termguicolors\n', vimrc)
                clones = (home / 'clones').read_text().splitlines()
                self.assertTrue(all(url.startswith('git@github.com:') for url in clones))
                self.assertEqual(len(list((home / '.vim/plugged').iterdir())), 14)
                result = subprocess.run(['vim', '-Nu', str(home / '.vimrc'), '-n', '-es',
                                         '-i', 'NONE', '+qa!'], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
