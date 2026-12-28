import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import feedback
from common import save


class Feedback(unittest.TestCase):
    def test_old_favorites_and_notes_are_restored_under_the_new_slug(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            recipes = root / 'recipes'
            recipes.mkdir()
            (recipes / 'cream-cheese-cookies.html').touch()
            redirects = root / '_redirects'
            redirects.write_text('/recipes/img-0440 /recipes/cream-cheese-cookies 301\n')
            file = root / 'feedback.json'
            earlier = dict(recipe='img-0440', context='Earlier note',
                           id='ba2dcee0-c8de-4128-bd34-161635779046', writer='', credit='', contributor='')
            current = dict(earlier, recipe='cream-cheese-cookies', context='Current note',
                           id='56eaecaf-2608-4fcc-b66a-33496a488234')
            save(file, dict(favorites=['img-0440','cream-cheese-cookies'],
                            notes={'img-0440':earlier,'cream-cheese-cookies':current}, received=[]))
            with patch.multiple(feedback, FILE=file, RECIPES=recipes, REDIRECTS=redirects):
                state = feedback.load()
                self.assertEqual(state['favorites'], ['cream-cheese-cookies'])
                self.assertEqual(state['notes'], {'cream-cheese-cookies':current})
                self.assertEqual(state['received'], [dict(earlier,recipe='cream-cheese-cookies')])
                feedback.update(dict(type='favorite',recipe='img-0440',selected=False))
                self.assertEqual(feedback.load()['favorites'], [])

    @unittest.skipUnless(shutil.which('node'), 'Node is required by Wrangler')
    def test_failed_note_export_keeps_previous_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            npx = root / 'npx'
            npx.write_text('#!/bin/sh\nprintf "%s\\n" "$FAIRMONT_TEST_EXPORT"\nexit "$FAIRMONT_TEST_STATUS"\n')
            npx.chmod(0o700)
            snapshot = root / 'notes.json'
            snapshot.write_text('previous snapshot')
            command = ['sh', str(ROOT / 'scripts/export-d1-notes.sh'), str(snapshot)]
            env = dict(os.environ, PATH=f'{root}:{os.environ["PATH"]}')
            for status, value in [('42','partial response'),('0','invalid JSON'),('0','[{"success":false}]')]:
                result = subprocess.run(command, env=dict(env, FAIRMONT_TEST_STATUS=status,
                                                          FAIRMONT_TEST_EXPORT=value), capture_output=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(snapshot.read_text(), 'previous snapshot')
            result = subprocess.run(command, env=dict(env, FAIRMONT_TEST_STATUS='0',
                                                      FAIRMONT_TEST_EXPORT='[{"success":true,"results":[]}]'),
                                    capture_output=True, check=True)
            self.assertIn(b'Saved hosted family notes snapshot', result.stdout)
            self.assertEqual(snapshot.read_text(), '[{"success":true,"results":[]}]\n')
            self.assertEqual(list(root.glob('notes.json.tmp.*')), [])
