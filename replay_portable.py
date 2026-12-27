"""Non-destructive local replay of the frozen household energy data audit."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
SOURCE_SHA='9f84b46ade8a2d8e1286ec4b2b6c2987a45a755c59f263be3b3b3d10dfbda3ff'
MANIFEST_SHA='54b46152a1f37b8ecf465aba65574b2dcf60dfd5bd0834e38421d69728cab48e'
NAMES={'daily_coverage.csv','mask_results.csv','metrics.json','monthly_coverage.csv'}


def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for data in iter(lambda:f.read(1024*1024),b''):h.update(data)
    return h.hexdigest()


def require_source(path):
    if not path.is_file() or digest(path)!=SOURCE_SHA:
        raise ValueError('An exact original source ZIP is required; no file is downloaded by this runner')


def output_path(root,path):
    root=root.resolve();path=path.resolve()
    if path.exists() or path==root:raise ValueError('Use a new, nonexistent output directory')
    if root in path.parents:
        relative=path.relative_to(root)
        if relative.parts[0]!='replay' or len(relative.parts)<2:
            raise ValueError('Inside the checkout, use a new subdirectory of ignored replay/')
        if (root/'.git').exists():
            tracked=subprocess.check_output(['git','ls-files','--',str(relative)],cwd=root)
            if tracked:raise ValueError('Output would overlap tracked paths')
            ignored=subprocess.run(['git','check-ignore','-q','--',str(relative)],cwd=root)
            if ignored.returncode:raise ValueError('Output inside checkout must be Git-ignored')
    return path


def historical_hashes(root):
    manifest=root/'REPLAY_HASHES.txt'
    if digest(manifest)!=MANIFEST_SHA:raise ValueError('Original replay manifest changed')
    expected={}
    for line in manifest.read_text().splitlines():
        sha,path=line.split()
        p=Path(path)
        if p.parent!=Path('results') or p.name in expected:raise ValueError('Unexpected historical manifest entry')
        expected[p.name]=sha
    if set(expected)!=NAMES:raise ValueError('Incomplete historical manifest')
    if digest(root/'results'/'metrics.json')!=expected['metrics.json']:
        raise ValueError('Original published metrics JSON changed')
    return expected


def exact_local_replay(first,second,names=NAMES):
    if {p.name for p in first.iterdir()}!=names or {p.name for p in second.iterdir()}!=names:
        raise ValueError('Unexpected local output inventory')
    hashes={}
    for name in sorted(names):
        a,b=first/name,second/name
        if not a.is_file() or not b.is_file() or a.read_bytes()!=b.read_bytes():
            raise ValueError(f'Local replay differs: {name}')
        hashes[name]=digest(a)
    return hashes


def canonical_json(value):return (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()


def metrics_identity(reference,candidate,local_python):
    """Allow only the exactly documented Python-version metadata difference."""
    if reference==candidate:return 'exact_bytes'
    a=json.loads(reference);b=json.loads(candidate)
    if not isinstance(a,dict) or not isinstance(b,dict):raise ValueError('Unexpected metrics JSON')
    if canonical_json(a)!=reference or canonical_json(b)!=candidate:raise ValueError('Unexpected metrics JSON representation')
    if type(a.get('python')) is not str or type(b.get('python')) is not str or b['python']!=local_python or b['python']==a['python']:
        raise ValueError('Metrics difference is not the recorded local Python version')
    replaced=dict(b);replaced['python']=a['python']
    if canonical_json(replaced)!=reference:raise ValueError('Metrics differ beyond the documented Python-version field')
    return 'exact_except_python_version'


def compare_historical(reference_metrics,first,expected,local_python):
    hashes={name:digest(first/name) for name in sorted(expected)}
    for name in sorted(set(expected)-{'metrics.json'}):
        if hashes[name]!=expected[name]:raise ValueError(f'Historical CSV differs: {name}')
    if digest(reference_metrics)!=expected['metrics.json']:raise ValueError('Historical reference metrics changed')
    identity=metrics_identity(reference_metrics.read_bytes(),(first/'metrics.json').read_bytes(),local_python)
    return {'all_local_files_sha256':hashes,'historical_csv_exact':True,'historical_metrics_identity':identity,
            'all_historical_bytes_exact':hashes==expected,'reference_python':json.loads(reference_metrics.read_text())['python'],
            'local_python':local_python}


def exit_status(report,require_linux_reference):
    return 2 if require_linux_reference and not report['all_historical_bytes_exact'] else 0


def run(root,source,output,strict=False):
    source=source.resolve();output=output_path(root,output);require_source(source)
    expected=historical_hashes(root);output.mkdir(parents=True,exist_ok=False)
    first=output/'first';second=output/'second'
    for stage in (first,second):
        subprocess.run([sys.executable,str(root/'study.py'),str(source),str(stage)],cwd=root,check=True)
        if stage==first:subprocess.run([sys.executable,str(root/'audit_strict.py'),str(source),str(stage)],cwd=root,check=True)
    exact=exact_local_replay(first,second)
    report=compare_historical(root/'results'/'metrics.json',first,expected,sys.version.split()[0])
    if exact!=report['all_local_files_sha256']:raise ValueError('Output changed after local replay')
    report.update({'local_replay_byte_identical':True,'strict_complete_coverage_audit_passed':True,'source_zip_sha256':SOURCE_SHA,
                   'historical_manifest_sha256':MANIFEST_SHA,'require_linux_reference':strict})
    (output/'verification.json').write_bytes(canonical_json(report))
    print('Local replay and strict coverage audit passed. Historical CSV files match exact bytes.')
    if report['all_historical_bytes_exact']:print('All historical file bytes match.')
    else:print('Only the metrics JSON Python-version field differs; all numerical and other fields match exactly.')
    if exit_status(report,strict):print('Exact Linux-reference byte identity was explicitly required and not achieved.',file=sys.stderr)
    return exit_status(report,strict)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,default=ROOT/'data/source.zip');p.add_argument('--output',type=Path,required=True);p.add_argument('--require-linux-reference',action='store_true');a=p.parse_args()
    try:raise SystemExit(run(ROOT,a.source,a.output,a.require_linux_reference))
    except (OSError,ValueError,subprocess.CalledProcessError) as exc:
        print(f'Replay failed: {exc}',file=sys.stderr);raise SystemExit(1) from None
