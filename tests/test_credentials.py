import os
import unittest
import uuid
from unittest.mock import patch

import credential_store as store


@unittest.skipUnless(os.name == 'nt', 'Windows Credential Manager required')
class CredentialTests(unittest.TestCase):
    def test_persist_replace_and_delete_isolated_credential(self):
        # Never read or modify the user's application credential.
        with patch.object(store, 'TARGET', 'GroqAudio-test/' + uuid.uuid4().hex):
            try:
                self.assertEqual(store.load_key(), '')
                store.save_key(' fake-test-key ')
                self.assertEqual(store.load_key(), 'fake-test-key')
                store.save_key('replacement-test-key')
                self.assertEqual(store.load_key(), 'replacement-test-key')
                store.delete_key()
                self.assertEqual(store.load_key(), '')
                store.delete_key()
                with self.assertRaises(ValueError):
                    store.save_key(' ')
            finally:
                store.delete_key()
