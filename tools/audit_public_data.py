"""Read-only triage всех достижимых Git blobs. Отчет только в ignored runtime.

Не сертификат очистки: бинарные DWG/изображения требуют отдельного просмотра.
Содержимое совпадений и значения секретов в отчет не записываются.
"""
import collections
import io
import json
from pathlib import Path
import re
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'runtime/public-audit'

def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)

PATTERNS = {
    'private_key': rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',
    'github_token': rb'\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})\b',
    'aws_access_id': rb'\bAKIA[0-9A-Z]{16}\b',
    'credential_assignment_candidate': rb'(?i)(?:password|passwd|api_key|secret|access_token)\s*[=:]\s*[\x22\x27][^\x22\x27\r\n]{8,}[\x22\x27]',
    'personal_absolute_path': rb'(?i)[a-z]:[\\/]+(?:Users|_WORK)[\\/]',
    'private_network': rb'\b(?:192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3})\b',
    'email_candidate': rb'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}',
}

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    objects = git('-c', 'core.quotePath=false', 'rev-list', '--objects', '--all').decode('utf-8').splitlines()
    names = {line.split(' ', 1)[0]: line.split(' ', 1)[1] if ' ' in line else '' for line in objects}
    sizes = subprocess.run(['git', 'cat-file', '--batch-check=%(objectname) %(objecttype) %(objectsize)'],
                           input=('\n'.join(names)+'\n').encode(), stdout=subprocess.PIPE, cwd=ROOT, check=True).stdout.decode().splitlines()
    blobs = [(row.split()[0], int(row.split()[2])) for row in sizes if row.split()[1] == 'blob']
    head = {}
    for row in git('ls-tree', '-r', '-z', 'HEAD').split(b'\0'):
        if row:
            meta, path = row.split(b'\t', 1)
            head.setdefault(meta.split()[2].decode(), []).append(path.decode('utf-8'))
    rows = []
    proc = subprocess.Popen(['git', 'cat-file', '--batch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, cwd=ROOT)
    for oid, size in blobs:
        entry = {'oid': oid, 'historical_path': names[oid], 'head_paths': head.get(oid, []), 'bytes': size, 'flags': []}
        if size > 25_000_000:
            entry['flags'].append('oversize_not_content_scanned')
            rows.append(entry)
            continue
        proc.stdin.write((oid+'\n').encode()); proc.stdin.flush()
        header = proc.stdout.readline()
        data = proc.stdout.read(size); proc.stdout.read(1)
        suffix = Path(names[oid]).suffix.lower()
        if suffix in ('.dwg', '.dxf', '.pdf', '.' + 'docm', '.docx', '.xls', '.xlsx', '.xlsm', '.png', '.jpg', '.jpeg'):
            entry['flags'].append('document_or_image_requires_review')
        if any(s in names[oid].lower() for s in ('questionnaire-index', 'questionnaire-mapping', 'corpus-inventory', '/etalon/', '/cases/')):
            entry['flags'].append('project_or_fixture_candidate')
        payload = data
        if suffix in ('.' + 'docm', '.docx', '.xlsx', '.xlsm'):
            try:
                with zipfile.ZipFile(io.BytesIO(data)) as archive:
                    entries = [x for x in archive.infolist() if x.filename.endswith(('.xml', '.rels'))]
                    if sum(x.file_size for x in entries) > 40_000_000:
                        entry['flags'].append('office_xml_too_large')
                    else:
                        payload = b'\n'.join(archive.read(x) for x in entries)
            except Exception:
                entry['flags'].append('office_extraction_failed')
        if suffix == '.pdf':
            try:
                import fitz
                with fitz.open(stream=data, filetype='pdf') as doc:
                    payload = ('\n'.join(page.get_text() for page in doc)+'\n'+json.dumps(doc.metadata)).encode('utf-8')
            except Exception:
                entry['flags'].append('pdf_extraction_failed')
        for label, expression in PATTERNS.items():
            if re.search(expression, payload):
                entry['flags'].append(label)
        if entry['flags']:
            rows.append(entry)
    proc.stdin.close(); proc.wait()
    summary = {'head': git('rev-parse', 'HEAD').decode().strip(),
               'reachable_commits': int(git('rev-list', '--all', '--count')),
               'reachable_blobs': len(blobs), 'flagged_blob_versions': len(rows),
               'head_flagged_paths': sum(len(x['head_paths']) for x in rows),
               'categories': dict(collections.Counter(flag for row in rows for flag in row['flags'])),
               'limits': ['candidate detection, not confirmed secrets', 'DWG/image semantics not inspected', 'unreachable objects/reflogs not scanned', 'remote issues/releases/actions outside Git require separate audit']}
    (OUT/'manifest.json').write_text(json.dumps({'classification': 'private', 'purpose': 'public release audit', 'publication_status': 'not_for_git'}, indent=2), encoding='utf-8')
    (OUT/'findings.json').write_text(json.dumps({'summary': summary, 'findings': rows}, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
