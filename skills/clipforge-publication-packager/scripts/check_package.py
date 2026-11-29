"""Verify a ClipForge publication ZIP without extracting its contents."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import stat
import sys
import zipfile


ENTRIES = {
    'video.mp4': 'video/mp4',
    'metadata.json': 'application/json',
    'thumbnail.png': 'image/png',
    'provenance.json': 'application/json',
}


def sha256(source):
    return hashlib.file_digest(source, 'sha256').hexdigest()


def verify(path, expected_sha=None):
    with path.open('rb') as source:
        archive_hash = sha256(source)
        if expected_sha and archive_hash != expected_sha.lower():
            raise ValueError('SHA-256 do ZIP difere do recibo.')
        with zipfile.ZipFile(source) as archive:
            names = archive.namelist()
            if len(names) != 5 or set(names) != {*ENTRIES, 'manifest.json'}:
                raise ValueError('Entradas do ZIP não correspondem ao contrato.')
            if any(stat.S_ISLNK(entry.external_attr >> 16) or entry.is_dir() for entry in archive.infolist()):
                raise ValueError('Entradas precisam ser arquivos comuns.')
            if archive.getinfo('manifest.json').file_size > 64 * 1024:
                raise ValueError('Manifesto excede 64 KiB.')
            manifest = json.loads(archive.read('manifest.json'))
            if manifest.get('contract') != 'clipforge.publication-package' or manifest.get('version') != 1 or manifest.get('destination') != 'manual_upload':
                raise ValueError('Contrato, versão ou destino do manifesto inválido.')
            review = manifest['editorialReview']
            if (review['decision'] != 'approved' or review['outputId'] != manifest['outputId']
                    or not all(review['checklist'].get(item) is True for item in ('copyright', 'factuality', 'thumbnail', 'metadata'))):
                raise ValueError('Falta aprovação editorial para a saída informada.')
            entries = manifest['files']
            if len(entries) != len(ENTRIES) or {item['path'] for item in entries} != set(ENTRIES):
                raise ValueError('Inventário do manifesto não corresponde às entradas do ZIP.')
            for item in entries:
                name = item['path']
                if item['mediaType'] != ENTRIES[name] or item['bytes'] != archive.getinfo(name).file_size:
                    raise ValueError(f'Tipo ou tamanho divergente para {name}.')
                with archive.open(name) as contents:
                    if sha256(contents) != item['sha256']:
                        raise ValueError(f'SHA-256 divergente para {name}.')
    return {'archiveSha256': archive_hash, 'revisionId': manifest['revisionId'], 'outputId': manifest['outputId'], 'files': sorted(ENTRIES)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path)
    parser.add_argument('--sha256')
    args = parser.parse_args()
    if args.sha256 and not re.fullmatch(r'[0-9a-fA-F]{64}', args.sha256):
        parser.error('--sha256 precisa conter 64 dígitos hexadecimais.')
    try:
        print(json.dumps(verify(args.path, args.sha256), ensure_ascii=False))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, zipfile.BadZipFile) as error:
        print(f'Falha de verificação. {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
