import logging
import os
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

logger = logging.getLogger("DebuggingVault")


class LocalVaultEncryption:
    def __init__(self, key_file: str = "execution/vault.key"):
        self.key_path = Path(key_file)
        self.cipher = self._load_or_create_key()

    def _load_or_create_key(self) -> Fernet:
        if self.key_path.exists():
            key = self.key_path.read_bytes().strip()
        else:
            key = Fernet.generate_key()
            self.key_path.parent.mkdir(parents=True, exist_ok=True)
            self.key_path.write_bytes(key)
            try:
                os.chmod(self.key_path, 0o600)
            except OSError:
                pass
            logger.info(f"U krijua çelësi i ri i sigurisë lokale (Vault Key) te {self.key_path}.")

        return Fernet(key)

    def encrypt_secret(self, secret_text: str) -> str:
        if not isinstance(secret_text, str) or not secret_text:
            raise ValueError("Teksti sekret për enkriptim nuk mund të jetë bosh.")

        encrypted_data = self.cipher.encrypt(secret_text.encode("utf-8"))
        return encrypted_data.decode("utf-8")

    def decrypt_secret(self, encrypted_text: str) -> str:
        if not isinstance(encrypted_text, str) or not encrypted_text.strip():
            raise ValueError("Teksti i enkriptuar nuk mund të jetë bosh.")

        try:
            decrypted_data = self.cipher.decrypt(encrypted_text.strip().encode("utf-8"))
            return decrypted_data.decode("utf-8")
        except InvalidToken as e:
            logger.error("Dekriptimi dështoi: token i pavlefshëm ose çelës i papërputhshëm.")
            raise ValueError("Dekriptimi dështoi: të dhëna të pavlefshme ose çelës i gabuar.") from e
        except UnicodeDecodeError as e:
            logger.error(f"Dekriptimi dështoi gjatë dekodimit UTF-8: {e}")
            raise ValueError("Të dhënat e dekriptuara nuk janë tekst i vlefshëm UTF-8.") from e


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    vault = LocalVaultEncryption()
    test_key = "binance_api_secret_12345"
    enc = vault.encrypt_secret(test_key)
    logger.info(f"Test Enkriptimi: {enc}")
    dec = vault.decrypt_secret(enc)
    logger.info(f"Test Dekriptimi: {dec}")
