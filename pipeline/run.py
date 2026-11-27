"""Ingesta reproducible, controles y exportación de datos energéticos."""
import argparse
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
import duckdb

SOURCE = 'https://catalog.ourworldindata.org/energy/owid_energy/owid_energy.csv'
METRICS = {'generation':'electricity_generation_twh', 'renewables':'renewables_electricity_share_pct', 'perCapita':'total_energy_per_capita_kwh', 'carbon':'electricity_carbon_intensity_gco2eq_per_kwh'}
REQUIRED = ['country','iso_code','year',*METRICS.values()]

def digest(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(path, data): Path(path).write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')

def download(url, path):
    with urlopen(Request(url,headers={'User-Agent':'Voltio-data-pipeline/1.0'}),timeout=90) as response, Path(path).open('wb') as target:
        total=0
        while chunk:=response.read(1024*1024):
            total+=len(chunk)
            if total>80*1024*1024: raise ValueError('La fuente supera el límite de 80 MB.')
            target.write(chunk)
    if total==0: raise ValueError('La fuente está vacía.')

def transform(source, output):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    with duckdb.connect() as db:
        db.read_csv(str(source),all_varchar=True).create_view('raw')
        columns=[c[0] for c in db.execute('DESCRIBE raw').fetchall()]
        missing=set(REQUIRED)-set(columns)
        if missing: raise ValueError('Columnas ausentes: '+', '.join(sorted(missing)))
        for column in ['year',*METRICS.values()]:
            invalid=db.execute(f'SELECT count(*) FROM raw WHERE "{column}" IS NOT NULL AND trim("{column}") != \'\' AND try_cast("{column}" AS DOUBLE) IS NULL').fetchone()[0]
            if invalid: raise ValueError(f'Valores no numéricos en {column}: {invalid}')
        invalid_years=db.execute('SELECT count(*) FROM raw WHERE try_cast(year AS DOUBLE) IS NULL OR NOT isfinite(try_cast(year AS DOUBLE)) OR try_cast(year AS DOUBLE) != trunc(try_cast(year AS DOUBLE))').fetchone()[0]
        if invalid_years: raise ValueError('Años ausentes o fraccionarios.')
        db.execute(Path(__file__).with_name('transform.sql').read_text(encoding='utf-8'))
        rows=db.execute('SELECT * FROM silver').fetchall(); names=[c[0] for c in db.description]
        records=[dict(zip(names,r)) for r in rows]
        if not records: raise ValueError('La capa Silver no contiene registros.')
        if db.execute('SELECT count(*) FROM (SELECT iso,year FROM silver GROUP BY ALL HAVING count(*)>1)').fetchone()[0]: raise ValueError('Duplicados por país y año.')
        for row in records:
            if not row['country']: raise ValueError('País sin nombre.')
            for field in METRICS:
                value=row[field]
                if value is not None and (not math.isfinite(value) or value<0 or (field=='renewables' and value>100.01)): raise ValueError(f'Métrica fuera de rango: {field}')
        quality={'status':'passed','raw_rows':db.execute('SELECT count(*) FROM raw').fetchone()[0], 'silver_rows':len(records),'countries':len({r['iso'] for r in records}),'years':[min(r['year'] for r in records),max(r['year'] for r in records)],'duplicates':0,'nulls':{m:sum(r[m] is None for r in records) for m in METRICS},'checks':['required_columns','numeric_types','integer_years','nonempty_result','unique_country_year','country_name','finite_nonnegative_metrics','share_bounds']}
        db.execute("COPY silver TO ? (FORMAT PARQUET, COMPRESSION ZSTD)",[str(output/'silver.parquet')])
        # Gold conserva huecos: el dashboard distingue null de cero y no interpola observaciones.
        save(output/'gold.json',{'schemaVersion':1,'metrics':{'generation':{'label':'Generación eléctrica','unit':'TWh'},'renewables':{'label':'Electricidad renovable','unit':'%'},'perCapita':{'label':'Energía por habitante','unit':'kWh/persona'},'carbon':{'label':'Intensidad de carbono','unit':'g CO₂eq/kWh'}},'countries':sorted([{'iso':iso,'name':next(r['country'] for r in records if r['iso']==iso)} for iso in {r['iso'] for r in records}],key=lambda c:c['name']),'rows':records})
        save(output/'quality.json',quality)
    return quality

def run():
    parser=argparse.ArgumentParser();parser.add_argument('--input');parser.add_argument('--output',default='artifacts/data');args=parser.parse_args()
    bronze=Path('artifacts/bronze');bronze.mkdir(parents=True,exist_ok=True)
    source=Path(args.input) if args.input else bronze/'source.csv'
    if not args.input: download(SOURCE,source)
    for suffix in ['codebook.csv','sources.csv']:
        download(SOURCE.replace('.csv','.'+suffix),bronze/suffix)
    quality=transform(source,args.output)
    output=Path(args.output)
    for name in ['codebook.csv','sources.csv']: (output/name).write_bytes((bronze/name).read_bytes())
    manifest={'schemaVersion':1,'source':SOURCE,'source_sha256':digest(source),'extracted_at':datetime.now(timezone.utc).isoformat(),'pipeline_version':'1.0.0','duckdb_version':duckdb.__version__,'source_bytes':source.stat().st_size,'source_rows':quality['raw_rows'],'silver_rows':quality['silver_rows'],'countries':quality['countries'],'years':quality['years'],'checks':quality['checks'],'license_note':'Our World in Data y proveedores originales. Consultar sources.csv y codebook.csv; conservar sus atribuciones.','files':{p.name:digest(p) for p in sorted(output.iterdir()) if p.name!='manifest.json' and p.is_file()}}
    save(output/'manifest.json',manifest);print(json.dumps(quality,ensure_ascii=False))

if __name__=='__main__': run()
