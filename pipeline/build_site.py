import argparse
import hashlib
import json
import shutil
from pathlib import Path

def build(data, output):
    data,output=Path(data),Path(output)
    manifest=json.loads((data/'manifest.json').read_text(encoding='utf-8'))
    if json.loads((data/'quality.json').read_text(encoding='utf-8'))['status']!='passed':raise ValueError('Validaciones sin aprobar.')
    for name,sha in manifest['files'].items():
        if Path(name).name!=name:raise ValueError('Nombre de artefacto inválido.')
        if hashlib.sha256((data/name).read_bytes()).hexdigest()!=sha:raise ValueError('Huella incorrecta: '+name)
    if output.exists():
        # Destino fijo y validado dentro del checkout antes de limpiar el build.
        if output.resolve()!=Path('dist').resolve():raise ValueError('El destino debe ser dist/.')
        shutil.rmtree(output)
    shutil.copytree('web',output);shutil.copytree(data,output/'data',ignore=shutil.ignore_patterns('.git'))
    (output/'.nojekyll').touch()

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',default='artifacts/data');args=p.parse_args();build(args.data,'dist')
