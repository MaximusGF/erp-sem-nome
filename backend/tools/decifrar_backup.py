"""Decifra um backup do ERP (.enc) e confere o SHA-256, para restaurar fora da aplicação (recuperação de desastre).

Uso (precisa da mesma ENCRYPTION_KEY da instalação que gerou o backup):
    ENCRYPTION_KEY=... python tools/decifrar_backup.py /backups/backup_diario_automatico_20261029_020001.dump.enc \
        [--sha256 <hash registrado na tela de backups>] [--saida /tmp/erp.dump]

Depois, num PostgreSQL 16 vazio:
    createdb -U erp erp_restaurado
    pg_restore --no-owner --no-privileges -U erp -d erp_restaurado /tmp/erp.dump
"""
import argparse
import base64
import hashlib
import os
import sys
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("arquivo", type=Path)
    p.add_argument("--sha256", help="hash SHA-256 do arquivo cifrado, para conferir antes de decifrar")
    p.add_argument("--saida", type=Path, help="arquivo de saída (padrão: o mesmo nome sem .enc)")
    a = p.parse_args()
    chave = os.getenv("ENCRYPTION_KEY")
    if not chave:
        print("Defina ENCRYPTION_KEY (a mesma da instalação que gerou o backup).", file=sys.stderr)
        return 2
    dados = a.arquivo.read_bytes()
    if a.sha256:
        calculado = hashlib.sha256(dados).hexdigest()
        if calculado != a.sha256.lower():
            print(f"SHA-256 não confere: esperado {a.sha256}, calculado {calculado}", file=sys.stderr)
            return 1
        print("SHA-256 conferido.")
    fernet = Fernet(base64.urlsafe_b64encode(hashlib.sha256(chave.encode()).digest()))
    try:
        claro = fernet.decrypt(dados)
    except InvalidToken:
        print("Não foi possível decifrar: ENCRYPTION_KEY diferente da usada no backup ou arquivo corrompido.",
              file=sys.stderr)
        return 1
    saida = a.saida or a.arquivo.with_suffix("")
    saida.write_bytes(claro)
    print(f"Backup decifrado em {saida} ({len(claro)} bytes).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
