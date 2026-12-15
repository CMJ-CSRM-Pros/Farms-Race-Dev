"""Private checkpoint storage for the online game service."""
import hashlib
import os
import tempfile
from pathlib import Path


class CheckpointError(RuntimeError):
    pass


def checkpoint_key(recovery_code):
    if not isinstance(recovery_code, str) or not recovery_code.isascii() or not 1 <= len(recovery_code) <= 128:
        raise ValueError('Invalid recovery code.')
    return hashlib.sha256(recovery_code.encode('ascii')).hexdigest()


class FileCheckpointStore:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)

    def save(self, recovery_code, data):
        destination = self.directory / (checkpoint_key(recovery_code) + '.json')
        name = None
        try:
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=self.directory, delete=False) as file:
                name = file.name
                file.write(data)
                file.flush()
                os.fsync(file.fileno())
            os.replace(name, destination)
            name = None
        except OSError as error:
            raise CheckpointError('Could not write the saved game.') from error
        finally:
            if name is not None:
                try:
                    os.unlink(name)
                except FileNotFoundError:
                    pass

    def load(self, recovery_code):
        try:
            return (self.directory / (checkpoint_key(recovery_code) + '.json')).read_text(encoding='utf-8')
        except FileNotFoundError:
            raise
        except OSError as error:
            raise CheckpointError('Could not read the saved game.') from error


class BlobCheckpointStore:
    def __init__(self, account_url, container):
        from azure.identity import ManagedIdentityCredential
        from azure.storage.blob import BlobServiceClient

        self.credential = ManagedIdentityCredential(client_id=os.environ.get('AZURE_CLIENT_ID'))
        self.container = BlobServiceClient(account_url, credential=self.credential).get_container_client(container)

    def save(self, recovery_code, data):
        from azure.core.exceptions import AzureError

        try:
            self.container.upload_blob(checkpoint_key(recovery_code) + '.json', data.encode('utf-8'), overwrite=True)
        except AzureError as error:
            raise CheckpointError('Could not write the saved game.') from error

    def load(self, recovery_code):
        from azure.core.exceptions import AzureError, ResourceNotFoundError

        try:
            return self.container.download_blob(checkpoint_key(recovery_code) + '.json').readall().decode('utf-8')
        except ResourceNotFoundError as error:
            raise FileNotFoundError('Saved game not found.') from error
        except AzureError as error:
            raise CheckpointError('Could not read the saved game.') from error
