"""Installer regressions: temporary homes and no network access."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class InstallerSafetyTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('vim') or shutil.which('nvim'), 'Editor required')
    def test_editor_state_directories_are_created_in_installation_home(self):
        self.run_installer('install.sh', '--offline')
        login_home = self.base / 'login home'
        login_home.mkdir()
        env = dict(self.env, HOME=str(login_home))
        for editor in ('vim', 'nvim'):
            executable = shutil.which(editor)
            if not executable:
                continue
            with self.subTest(editor=editor):
                state = self.home / '.vim/tmp'
                if state.exists():
                    shutil.rmtree(state)
                config = self.home / ('.vimrc' if editor == 'vim' else '.config/nvim/init.vim')
                output = self.home / 'state-options'
                command = [executable, '-u', str(config), '-i', 'NONE']
                command += ['-n', '-es'] if editor == 'vim' else ['--headless']
                command += ["+call writefile([&undodir, &backupdir, &directory], '"
                            + str(output) + "')", '+qa!']
                for _ in range(2):
                    result = subprocess.run(command, env=env, capture_output=True,
                                            text=True, timeout=30)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertNotIn('Error detected', result.stderr)
                    for name in ('undo', 'backup', 'swap'):
                        self.assertTrue((state / name).is_dir())
                    self.assertEqual(output.read_text().splitlines(),
                                     [str(state.resolve() / name) + '//'
                                      for name in ('undo', 'backup', 'swap')])
                    self.assertFalse((login_home / '.vim').exists())

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='dotfiles tests ')
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.home = self.base / 'target home'
        self.home.mkdir()
        self.bin = self.base / 'bin'
        self.bin.mkdir()
        for name in ('git', 'curl', 'brew', 'sudo', 'apt-get', 'dnf', 'pacman'):
            self.stub(name, 'echo unexpected-network >> "$SETUP_HOME/network"; exit 99')
        for name in ('zsh', 'vim', 'nvim', 'starship'):
            self.stub(name, 'exit 0')
        self.env = dict(os.environ, SETUP_HOME=str(self.home), SHELL='/bin/zsh',
                        PATH=str(self.bin) + os.pathsep + os.environ['PATH'])

    def stub(self, name, body):
        path = self.bin / name
        path.write_text('#!/bin/bash\n' + body + '\n')
        path.chmod(0o755)

    def run_installer(self, name='install.sh', *args, success=True, root=ROOT):
        result = subprocess.run(['bash', str(root / name), *args], env=self.env,
                                cwd=self.base, capture_output=True, text=True, timeout=30)
        if success:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def stub_vim_plug_clone(self, mode='ssh'):
        self.stub('uname', 'echo Linux')
        self.env['TEST_PLUG_CLONE_MODE'] = mode
        self.env['GITHUB_PROXIES'] = 'https://proxy.example'
        self.stub('git', """
while [[ "$1" == -c ]]; do shift 2; done
[[ "$1" == clone ]] || exit 0
url="$4"
destination="$5"
mkdir -p "$destination/.git"
case "$url" in
  *junegunn/vim-plug.git)
    echo "$url" >> "$SETUP_HOME/plug-clones"
    if [[ "$TEST_PLUG_CLONE_MODE" == proxy && "$url" == git@* ]]; then
      exit 1
    fi
    if [[ "$TEST_PLUG_CLONE_MODE" != missing ]]; then
      echo '" vim-plug fixture' > "$destination/plug.vim"
    fi
    ;;
esac
""")

    def test_vim_plug_bootstrap_uses_ssh_and_reuses_existing_file(self):
        self.stub_vim_plug_clone()
        result = self.run_installer('install.sh', '--skip-packages')
        installed = self.home / '.vim/autoload/plug.vim'
        self.assertEqual(installed.read_text(), '" vim-plug fixture\n')
        attempts = self.home / 'plug-clones'
        self.assertEqual(attempts.read_text().splitlines(), ['git@github.com:junegunn/vim-plug.git'])
        self.assertNotIn('raw.githubusercontent.com/junegunn/vim-plug', result.stdout)
        self.assertFalse((self.home / 'network').exists())
        self.run_installer('install.sh', '--skip-packages')
        self.assertEqual(len(attempts.read_text().splitlines()), 1)

    def test_vim_plug_bootstrap_falls_back_to_https_proxy(self):
        self.stub_vim_plug_clone('proxy')
        self.run_installer('install.sh', '--skip-packages')
        self.assertEqual((self.home / 'plug-clones').read_text().splitlines(), [
            'git@github.com:junegunn/vim-plug.git',
            'https://proxy.example/https://github.com/junegunn/vim-plug.git'])
        self.assertEqual((self.home / '.vim/autoload/plug.vim').read_text(),
                         '" vim-plug fixture\n')

    def test_vim_plug_checkout_without_bootstrap_file_is_reported(self):
        self.stub_vim_plug_clone('missing')
        result = self.run_installer('install.sh', '--skip-packages')
        self.assertIn('vim-plug unavailable', result.stdout)
        self.assertFalse((self.home / '.vim/autoload/plug.vim').exists())

    def test_help_and_invalid_options_have_no_side_effects(self):
        for name in ('install.sh', 'min.install.sh', 'huge.install.sh'):
            self.assertIn('Usage:', self.run_installer(name, '--help').stdout)
            self.run_installer(name, '--unknown-option', success=False)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_offline_is_repeatable_and_preserves_dangling_symlinks(self):
        original = self.home / '.vimrc'
        original.symlink_to('missing-vimrc')
        self.run_installer('install.sh', '--offline')
        self.assertFalse((self.home / 'network').exists())
        backups = list((self.home / '.dotfiles-backups').glob('*/.vimrc'))
        self.assertEqual(len(backups), 1)
        self.assertTrue(backups[0].is_symlink())
        self.assertEqual(os.readlink(backups[0]), 'missing-vimrc')
        before = original.stat().st_mtime_ns
        self.run_installer('install.sh', '--offline')
        self.assertEqual(original.stat().st_mtime_ns, before)
        self.assertEqual(len(list((self.home / '.dotfiles-backups').glob('*/.vimrc'))), 1)
        self.assertFalse((self.home / '.dotfiles-install.lock').exists())

    def test_config_symlink_target_is_untouched(self):
        outside = self.base / 'outside-vimrc'
        outside.write_text('original contents')
        (self.home / '.vimrc').symlink_to(outside)
        self.run_installer('install.sh', '--offline')
        self.assertEqual(outside.read_text(), 'original contents')
        self.assertFalse((self.home / '.vimrc').is_symlink())

    def test_linked_parent_is_rejected_before_configuration_changes(self):
        outside = self.base / 'outside-config'
        outside.mkdir()
        (self.home / '.config').symlink_to(outside)
        (self.home / '.zshrc').write_text('keep me')
        self.run_installer('install.sh', '--offline', success=False)
        self.assertEqual(list(outside.iterdir()), [])
        self.assertEqual((self.home / '.zshrc').read_text(), 'keep me')

    def test_concurrent_install_is_rejected(self):
        (self.home / '.dotfiles-install.lock').mkdir()
        self.run_installer('install.sh', '--offline', success=False)
        self.assertTrue((self.home / '.dotfiles-install.lock').is_dir())
        self.assertFalse((self.home / '.vimrc').exists())

    def test_vim_directory_link_is_migrated_without_writing_to_checkout(self):
        outside = self.base / 'vim checkout'
        (outside / 'autoload').mkdir(parents=True)
        (outside / 'autoload/plug.vim').write_text('" original plugin manager\n')
        (self.home / '.vim').symlink_to(outside)
        self.run_installer('install.sh', '--offline')
        self.assertFalse((self.home / '.vim').is_symlink())
        self.assertTrue((self.home / '.vim/plugged').is_dir())
        self.assertFalse((outside / 'plugged').exists())
        self.assertEqual((outside / 'autoload/plug.vim').read_text(), '" original plugin manager\n')
        links = list((self.home / '.dotfiles-backups').glob('*/migrations/.vim'))
        self.assertEqual(len(links), 1)
        self.assertEqual(os.readlink(links[0]), str(outside))

    def test_neovim_lua_and_directory_conflicts_are_backed_up(self):
        config = self.home / '.config/nvim'
        config.mkdir(parents=True)
        (config / 'init.lua').write_text('-- my settings\n')
        (self.home / '.vimrc').mkdir()
        (self.home / '.vimrc/precious').write_text('keep me')
        self.run_installer('install.sh', '--offline')
        self.assertFalse((config / 'init.lua').exists())
        backups = self.home / '.dotfiles-backups'
        self.assertEqual(next(backups.glob('*/.config/nvim/init.lua')).read_text(), '-- my settings\n')
        self.assertEqual(next(backups.glob('*/.vimrc/precious')).read_text(), 'keep me')

    def test_unsupported_platform_has_no_configuration_side_effects(self):
        self.stub('uname', 'echo Unsupported')
        for name in ('install.sh', 'min.install.sh', 'huge.install.sh'):
            self.run_installer(name, '--offline', success=False)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_zsh_validation_failure_preserves_existing_rc(self):
        self.stub('zsh', 'exit 1')
        (self.home / '.zshrc').write_text('keep me')
        self.run_installer('install.sh', '--offline', success=False)
        self.assertEqual((self.home / '.zshrc').read_text(), 'keep me')
        self.assertFalse((self.home / '.dotfiles-install.lock').exists())

    def test_bash_profile_and_minimal_editor_opt_out(self):
        self.env['SHELL'] = '/bin/bash'
        (self.home / '.after.vimrc').write_text('custom editor setup')
        (self.home / '.vimrc').write_text('keep my editor')
        self.run_installer('min.install.sh', '--offline')
        self.assertEqual((self.home / '.vimrc').read_text(), 'keep my editor')
        self.assertIn('BASH_IT', (self.home / '.bashrc').read_text())
        self.assertFalse((self.home / 'network').exists())
        self.assertFalse((self.home / '.zshrc').exists())

    def test_failed_config_replacement_restores_original(self):
        (self.home / '.vimrc').write_text('keep me')
        self.stub('mv', '''
case "$*" in
  *dotfiles-stage*.vimrc) exit 1 ;;
esac
exec /bin/mv "$@"
''')
        self.run_installer('install.sh', '--offline', success=False)
        self.assertEqual((self.home / '.vimrc').read_text(), 'keep me')
        self.assertFalse((self.home / '.dotfiles-install.lock').exists())
        self.assertEqual(list(self.home.glob('.dotfiles-stage.*')), [])

    @unittest.skipUnless(shutil.which('zsh'), 'Zsh is required for theme validation')
    def test_full_profile_loads_powerlevel10k_through_oh_my_zsh(self):
        repo = self.base / 'repo with spaces'
        repo.mkdir()
        shutil.copy2(ROOT / 'huge.install.sh', repo / 'huge.install.sh')
        shutil.copytree(ROOT / 'lib', repo / 'lib')
        omz = repo / 'oh-my-zsh'
        omz.mkdir()
        (omz / 'oh-my-zsh.sh').write_text(
            '[[ -z "$ZSH_THEME" ]] || source "$ZSH_CUSTOM/themes/$ZSH_THEME.zsh-theme"\n')
        theme = repo / 'powerlevel10k'
        theme.mkdir()
        (theme / 'powerlevel10k.zsh-theme').write_text(
            '(( theme_loads += 1 ))\nPROMPT="powerlevel10k prompt"\n')
        (self.home / '.p10k.zsh').write_text('theme_config_loaded=yes\n')
        self.run_installer('huge.install.sh', '--offline', root=repo)
        self.run_installer('huge.install.sh', '--offline', root=repo)
        rc = (self.home / '.zshrc').read_text()
        self.assertIn('ZSH_THEME="powerlevel10k/powerlevel10k"', rc)
        self.assertEqual((self.home / '.config/zsh/omz-custom/themes/powerlevel10k').resolve(),
                         theme.resolve())
        env = dict(os.environ, HOME=str(self.home))
        result = subprocess.run([shutil.which('zsh'), '-dfc',
                                 'source "$HOME/.zshrc"; '
                                 '[[ $PROMPT == "powerlevel10k prompt" && '
                                 '$theme_loads == 1 && $theme_config_loaded == yes ]]'],
                                env=env, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_legacy_profiles_handle_spaces_and_existing_vim_directory(self):
        repo = self.base / 'repo with spaces'
        repo.mkdir()
        for name in ('min.install.sh', 'huge.install.sh'):
            shutil.copy2(ROOT / name, repo / name)
        if (ROOT / 'lib').exists():
            shutil.copytree(ROOT / 'lib', repo / 'lib')
        for name in ('vim/server.vimrc', 'vim/plug.vimrc', 'vim/linux.gvimrc',
                     'oh-my-zsh/oh-my-zsh.sh', 'powerlevel10k/powerlevel10k.zsh-theme',
                     'tmux/tmux.linux.conf', 'mycli/myclirc', 'mycli/my.vim'):
            path = repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('# fixture\n')
        (repo / 'vim/pack').mkdir()
        (self.home / '.vim').mkdir()
        (self.home / '.vim/precious').write_text('keep me')
        for name in ('min.install.sh', 'huge.install.sh'):
            self.run_installer(name, '--offline', root=repo)
            self.run_installer(name, '--offline', root=repo)
        self.assertEqual((self.home / '.vim/precious').read_text(), 'keep me')
        self.assertFalse((repo / 'vim/tmp').exists())
        self.assertFalse((self.home / 'network').exists())
        self.assertEqual((self.home / '.vimrc').resolve(), (repo / 'vim/plug.vimrc').resolve())


if __name__ == '__main__':
    unittest.main()
