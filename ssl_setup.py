#!/usr/bin/env python3
"""
Generate self-signed SSL certificate for HTTPS
"""

import subprocess
import os

def generate_ssl_cert():
    """Generate self-signed SSL certificate"""
    cert_dir = os.path.dirname(os.path.abspath(__file__))
    key_file = os.path.join(cert_dir, 'server.key')
    cert_file = os.path.join(cert_dir, 'server.crt')
    
    # Check if certificate already exists
    if os.path.exists(key_file) and os.path.exists(cert_file):
        print("SSL certificate already exists!")
        return key_file, cert_file
    
    # Generate self-signed certificate
    cmd = [
        'openssl', 'req', '-x509', '-newkey', 'rsa:4096',
        '-keyout', key_file,
        '-out', cert_file,
        '-days', '365',
        '-nodes',
        '-subj', '/C=AL/ST=Albania/L=Tirana/O=STOK/CN=localhost'
    ]
    
    try:
        subprocess.run(cmd, check=True, capture_output=True)
        print(f"SSL certificate generated successfully!")
        print(f"Key file: {key_file}")
        print(f"Cert file: {cert_file}")
        return key_file, cert_file
    except subprocess.CalledProcessError as e:
        print(f"Error generating SSL certificate: {e}")
        return None, None
    except FileNotFoundError:
        print("OpenSSL not found. Please install OpenSSL:")
        print("sudo apt-get install openssl")
        return None, None

if __name__ == "__main__":
    generate_ssl_cert()
