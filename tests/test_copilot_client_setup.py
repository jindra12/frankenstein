import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/copilot-client-setup.sh'


class CopilotClientSetupTests(unittest.TestCase):
    @staticmethod
    def executable(path, content):
        path.write_text(content)
        path.chmod(0o755)

    def test_existing_copilot_is_reinstalled_and_chonk_is_configured(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            home = root / 'home'
            home.mkdir()
            prefix = root / 'npm-prefix'
            (prefix / 'bin').mkdir(parents=True)
            fake_bin = root / 'fake-bin'
            fake_bin.mkdir()
            log = root / 'npm.log'

            self.executable(fake_bin / 'node', '#!/usr/bin/env bash\necho v22.0.0\n')
            self.executable(fake_bin / 'npm', '''#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$FAKE_NPM_LOG"
case "${1:-}" in
  --version) echo 9.2.0 ;;
  view) echo 1.0.0 ;;
  prefix) echo "$FAKE_NPM_PREFIX" ;;
  install) exit 0 ;;
esac
''')
            self.executable(prefix / 'bin/copilot', '''#!/usr/bin/env bash
if [[ "${1:-}" == "--version" ]]; then
  echo "GitHub Copilot CLI 1.0.0"
fi
exit 0
''')
            self.executable(fake_bin / 'curl', '''#!/usr/bin/env bash
printf '%s\\n' '{"data":[{"id":"chonk"}]}'
''')

            environment = os.environ.copy()
            environment.update(
                HOME=str(home),
                FAKE_NPM_LOG=str(log),
                FAKE_NPM_PREFIX=str(prefix),
                PATH=f'{prefix}/bin:{fake_bin}:/usr/local/bin:/usr/bin:/bin',
            )
            for _ in range(2):
                result = subprocess.run(
                    ['bash', str(SCRIPT)], env=environment,
                    text=True, capture_output=True,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

            installs = [line for line in log.read_text().splitlines()
                        if line.startswith('install ')]
            self.assertEqual(len(installs), 2)
            self.assertTrue(all('--force' in line for line in installs))
            self.assertTrue(all(line.endswith('@github/copilot') for line in installs))

            config = json.loads((home / '.copilot/providers.json').read_text())
            identifiers = {model['id'] for model in config['models']}
            self.assertTrue({'chonk', 'chonk-256k', 'chonk-deep'} <= identifiers)


if __name__ == '__main__':
    unittest.main()
