"""Wallet security utilities."""
from cryptography.fernet import Fernet
from pathlib import Path
from loguru import logger
import os


class SecureWallet:
    """Secure wallet management with encryption."""

    @staticmethod
    def generate_encryption_key() -> bytes:
        """Generate a new encryption key.

        Returns:
            Encryption key bytes
        """
        return Fernet.generate_key()

    @staticmethod
    def encrypt_private_key(private_key: str, encryption_key: bytes, output_path: str = ".wallet.enc") -> bool:
        """Encrypt and save private key.

        Args:
            private_key: Private key to encrypt
            encryption_key: Encryption key
            output_path: Path to save encrypted key

        Returns:
            True if successful
        """
        try:
            f = Fernet(encryption_key)
            encrypted = f.encrypt(private_key.encode())

            with open(output_path, 'wb') as file:
                file.write(encrypted)

            logger.info(f"Private key encrypted and saved to {output_path}")
            return True

        except Exception as e:
            logger.error(f"Failed to encrypt private key: {e}")
            return False

    @staticmethod
    def decrypt_private_key(encryption_key: bytes, input_path: str = ".wallet.enc") -> str:
        """Decrypt private key from file.

        Args:
            encryption_key: Encryption key
            input_path: Path to encrypted key file

        Returns:
            Decrypted private key
        """
        try:
            f = Fernet(encryption_key)

            with open(input_path, 'rb') as file:
                encrypted = file.read()

            decrypted = f.decrypt(encrypted).decode()
            return decrypted

        except Exception as e:
            logger.error(f"Failed to decrypt private key: {e}")
            raise

    @staticmethod
    def check_wallet_safety(balance_eth: float, max_balance: float = 0.1) -> bool:
        """Check if wallet balance is safe for testing.

        Args:
            balance_eth: Current balance in ETH/MATIC
            max_balance: Maximum safe balance

        Returns:
            True if safe

        Raises:
            ValueError: If balance exceeds safe limit
        """
        if balance_eth > max_balance:
            raise ValueError(
                f"WARNING: Wallet balance too high ({balance_eth:.4f} MATIC)! "
                f"Please use a dedicated test wallet with < {max_balance} MATIC"
            )
        return True


def setup_secure_wallet():
    """Interactive setup for secure wallet."""
    print("=== Secure Wallet Setup ===\n")

    # Check if wallet already exists
    if Path(".wallet.enc").exists():
        print("Encrypted wallet already exists.")
        overwrite = input("Overwrite? (yes/no): ").lower()
        if overwrite != 'yes':
            print("Setup cancelled.")
            return

    # Get private key
    private_key = input("Enter your private key (0x...): ").strip()

    if not private_key.startswith('0x') or len(private_key) != 66:
        print("Invalid private key format. Should be 0x followed by 64 hex characters.")
        return

    # Generate encryption key
    encryption_key = SecureWallet.generate_encryption_key()

    # Encrypt and save
    if SecureWallet.encrypt_private_key(private_key, encryption_key):
        print(f"\n✓ Private key encrypted successfully!")
        print(f"\nEncryption key (save this securely!):")
        print(encryption_key.decode())
        print(f"\nAdd this to your .env file:")
        print(f"ENCRYPTION_KEY={encryption_key.decode()}")
        print(f"\nNOTE: Keep this key safe! You'll need it to decrypt your wallet.")
    else:
        print("Failed to encrypt private key.")


if __name__ == "__main__":
    setup_secure_wallet()
