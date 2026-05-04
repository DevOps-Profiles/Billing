import secrets
import string

def generate_license_key(length=24):
    """
    Generates a secure, high-entropy license key.
    Includes uppercase letters, digits, and avoids ambiguous characters.
    Example output format: ABCD-1234-EFGH-5678-IJKL
    """
    # Using secrets for cryptographically strong random numbers
    # Excluding ambiguous characters like O, 0, I, 1 for better readability
    alphabet = string.ascii_uppercase + string.digits
    alphabet = alphabet.translate(str.maketrans('', '', 'OI01'))
    
    key = ''.join(secrets.choice(alphabet) for _ in range(length))
    
    # Chunk the key for better readability (e.g., XXXX-XXXX-XXXX)
    chunk_size = 4
    return '-'.join(key[i:i+chunk_size] for i in range(0, len(key), chunk_size))
