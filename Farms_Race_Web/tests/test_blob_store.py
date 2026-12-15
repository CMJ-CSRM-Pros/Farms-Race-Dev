import importlib.util
import unittest
from unittest.mock import patch

from checkpoint_store import BlobCheckpointStore, CheckpointError, checkpoint_key


@unittest.skipUnless(importlib.util.find_spec('azure'), 'online Azure dependencies are not installed')
class BlobCheckpointTests(unittest.TestCase):
    def test_managed_identity_and_blob_errors(self):
        from azure.core.exceptions import AzureError, ResourceNotFoundError

        with patch.dict('os.environ', {'AZURE_CLIENT_ID': 'identity-id'}), \
                patch('azure.identity.ManagedIdentityCredential') as credential, \
                patch('azure.storage.blob.BlobServiceClient') as client:
            store = BlobCheckpointStore('https://storage.example', 'checkpoints')
            credential.assert_called_once_with(client_id='identity-id')
            container = client.return_value.get_container_client.return_value
            store.save('private-code', '{"ok":true}')
            container.upload_blob.assert_called_once_with(checkpoint_key('private-code') + '.json', b'{"ok":true}', overwrite=True)
            container.download_blob.return_value.readall.return_value = b'{"ok":true}'
            self.assertEqual(store.load('private-code'), '{"ok":true}')
            container.download_blob.side_effect = ResourceNotFoundError('missing')
            with self.assertRaises(FileNotFoundError):
                store.load('private-code')
            container.upload_blob.side_effect = AzureError('unavailable')
            with self.assertRaises(CheckpointError):
                store.save('private-code', '{}')


if __name__ == '__main__':
    unittest.main()
