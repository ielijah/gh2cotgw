"""Check staged Git objects and outgoing commits, including renamed copies."""
import base64
import fnmatch
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import zipfile


HOOKS = Path(__file__).resolve().parent
BEGIN = '# BEGIN private Ordo media'
END = '# END private Ordo media'
LIMIT = 128 * 1024 * 1024
VISUAL = {'.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp', '.avif', '.tiff',
          '.psd', '.mp4', '.webm', '.mkv', '.mov', '.avi', '.bin', '.dat',
          '.zip', '.7z', '.rar', '.pdf', '.html'}


def path_rules():
    text = (HOOKS.parent / '.gitignore').read_text('utf8')
    rules = text.split(BEGIN, 1)[1].split('\n', 1)[1].split(END, 1)[0]
    return [line.strip() for line in rules.splitlines() if line.strip() and not line.startswith('#')]


RULES = path_rules()


def private_path(path):
    parts = path.replace('\\', '/').lower().split('/')
    if any('ordo' in part or 'harem' in part for part in parts) and Path(parts[-1]).suffix in VISUAL:
        return True
    for rule in RULES:
        pattern = rule.strip('/').lower().split('/')
        if rule.startswith('/'):
            candidates = [parts[:len(pattern)]]
            if rule.endswith('/') and len(parts) <= len(pattern):
                continue
            if not rule.endswith('/') and len(parts) != len(pattern):
                continue
        elif rule.endswith('/'):
            candidates = [[part] for part in parts[:-1]]
        else:
            candidates = [parts[-1:]]
        if any(len(names) == len(pattern) and all(fnmatch.fnmatchcase(n, p)
               for n, p in zip(names, pattern)) for names in candidates):
            return True
    return False


def git(*args):
    return subprocess.check_output(['git', *args])


def entries(raw, oid_column=1):
    for row in raw.rstrip(b'\0').split(b'\0') if raw else []:
        meta, name = row.split(b'\t', 1)
        yield name.decode('utf8', 'surrogateescape'), meta.split()[oid_column].decode()


def tree(rev):
    return entries(git('ls-tree', '-rz', rev), oid_column=2)


def blob_id(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()


def check_public_patch(data):
    """The public IPS may only edit the original track, outside its eleven art slots."""
    inventory = json.loads((HOOKS.parent/'sega-cd/analysis/disc-inventory.json').read_text('utf8'))
    graphics = next(f for f in inventory['files'] if f['path'] == 'GH2GRP.DAT;1')
    first = (graphics['lba'] + 0x16b) * 2048
    last = first + 11 * 8192
    pos = 5
    if not data.startswith(b'PATCH'):
        raise ValueError('public data track requires a classic IPS')
    while data[pos:pos+3] != b'EOF':
        if pos + 5 > len(data):
            raise ValueError('incomplete public IPS record')
        offset = int.from_bytes(data[pos:pos+3], 'big')
        size = int.from_bytes(data[pos+3:pos+5], 'big')
        pos += 5
        if size:
            pos += size
        else:
            size = int.from_bytes(data[pos:pos+2], 'big')
            pos += 3
        if not size or pos > len(data) or offset + size > inventory['size'] or (offset < last and offset + size > first):
            raise ValueError('public IPS contains an invalid or protected data range')
    if pos + 3 != len(data):
        raise ValueError('public IPS contains trailing data')


class Inspector:
    def __init__(self):
        self.denied = set((HOOKS / 'ordo-media-ids.txt').read_text('ascii').split())
        self.scanned = set()
        self.public_patches = set()

    def payload(self, data, depth=0):
        if blob_id(data) in self.denied:
            return 'copy of private media'
        if data.startswith((b'OPNG', b'ORDO\x48\xe7')) or (b'\0' in data and
                any(marker in data for marker in (b'ORDOMOV.DAT', b'G2HAREM.DAT'))):
            return 'Ordo movie or disc resource'
        if data.startswith((b'7z\xbc\xaf\x27\x1c', b'Rar!\x1a\x07')):
            return 'archive contents cannot be verified'
        if zipfile.is_zipfile(io.BytesIO(data)):
            if depth >= 3:
                return 'archive nesting limit'
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                if sum(member.file_size for member in archive.infolist()) > LIMIT:
                    return 'archive exceeds inspection limit'
                for member in archive.infolist():
                    parts = member.filename.replace('\\', '/').split('/')
                    if any(private_path('/'.join(parts[i:])) for i in range(len(parts))):
                        return 'private archive member'
                    if self.payload(archive.read(member), depth + 1):
                        return 'private or unverifiable archive member'
        if b'base64' in data or (data.lstrip()[:1] in (b'{', b'[') and len(data) > 1024):
            for match in re.finditer(rb'[A-Za-z0-9+/]{128,}={0,2}', data):
                try:
                    decoded = base64.b64decode(match[0], validate=True)
                except ValueError:
                    continue
                if blob_id(decoded) in self.denied or decoded.startswith(b'OPNG'):
                    return 'embedded private media'
        return None

    def check(self, rows, inspect_content=False):
        for path, oid in rows:
            if private_path(path) or oid in self.denied:
                raise ValueError(f'private Ordo media: {path}')
            if path.lower() == 'sega-cd/patches/genghis-khan-ii-ru-public.ips' and oid not in self.public_patches:
                check_public_patch(git('cat-file', 'blob', oid))
                self.public_patches.add(oid)
            if not inspect_content or oid in self.scanned:
                continue
            self.scanned.add(oid)
            if git('cat-file', '-t', oid).strip() != b'blob':
                continue
            if int(git('cat-file', '-s', oid)) > LIMIT:
                raise ValueError(f'object exceeds inspection limit: {path}')
            data = git('cat-file', 'blob', oid)
            reason = self.payload(data)
            if reason:
                raise ValueError(f'{reason}: {path}')


def changed(rev=None):
    args = ['diff', '--cached'] if rev is None else ['diff-tree', '--root', '-m',
            '--no-commit-id', '-r', rev]
    raw = git(*args, '--no-renames', '--diff-filter=AMT', '--raw', '--no-abbrev', '-z')
    fields = iter(raw.rstrip(b'\0').split(b'\0') if raw else [])
    for header, path in zip(fields, fields):
        yield path.decode('utf8', 'surrogateescape'), header.split()[3].decode()


def main(mode):
    check = Inspector()
    if mode == 'index':
        check.check(entries(git('ls-files', '--stage', '-z')))
        check.check(changed(), True)
    elif mode == 'push':
        seen = set()
        for line in sys.stdin:
            _, local, _, remote = line.split()
            if not local.strip('0'):
                continue
            # Always check the target, even when it points back to an old commit.
            target = git('rev-parse', '--verify', local + '^{commit}').decode().strip()
            check.check(tree(target))
            args = [target, '^' + remote] if remote.strip('0') else [target, '--not', '--remotes']
            for commit in git('rev-list', *args).decode().splitlines():
                if commit not in seen:
                    seen.add(commit)
                    check.check(changed(commit), True)
    else:
        raise ValueError('expected index or push')


if __name__ == '__main__':
    try:
        main(sys.argv[1])
    except (ValueError, RuntimeError, OSError, zipfile.BadZipFile, subprocess.CalledProcessError) as error:
        sys.exit(f'Ordo media check blocked Git: {error}')
