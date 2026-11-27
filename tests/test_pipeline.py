import csv,json,tempfile,unittest
from pathlib import Path
import duckdb
from pipeline.run import REQUIRED,transform
from pipeline.build_site import build

class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.rows=[dict(zip(REQUIRED,['Peru','PER','2024','60','50','9000','250'])),dict(zip(REQUIRED,['Peru','PER','2023','0','','8500','260']))]
    def tearDown(self):self.temp.cleanup()
    def run_data(self, rows=None, columns=REQUIRED):
        source=self.root/'input.csv'
        with source.open('w',newline='',encoding='utf-8') as f:
            writer=csv.DictWriter(f,fieldnames=columns,extrasaction='ignore');writer.writeheader();writer.writerows(self.rows if rows is None else rows)
        return transform(source,self.root/'out')
    def test_valid_output_and_parquet(self):
        q=self.run_data();self.assertEqual(q['silver_rows'],2);self.assertEqual(q['nulls']['renewables'],1)
        with duckdb.connect() as d:self.assertEqual(d.execute('SELECT count(*) FROM read_parquet(?)',[str(self.root/'out/silver.parquet')]).fetchone()[0],2)
    def test_missing_is_not_zero(self):
        self.run_data();rows=json.loads((self.root/'out/gold.json').read_text())['rows'];self.assertIsNone(rows[0]['renewables']);self.assertEqual(rows[0]['generation'],0)
    def test_duplicate_keys_fail(self):
        with self.assertRaisesRegex(ValueError,'Duplicados'):self.run_data([self.rows[0],self.rows[0]])
    def test_missing_column_fails(self):
        with self.assertRaisesRegex(ValueError,'Columnas'):self.run_data(columns=REQUIRED[:-1])
    def test_invalid_numeric_fails(self):
        with self.assertRaisesRegex(ValueError,'no numéricos'):self.run_data([{**self.rows[0],'electricity_generation_twh':'mal'}])
    def test_negative_and_infinite_fail(self):
        for value in ['-1','NaN','Infinity']:
            with self.subTest(value=value),self.assertRaises(ValueError):self.run_data([{**self.rows[0],'electricity_generation_twh':value}])
    def test_share_bounds(self):
        with self.assertRaises(ValueError):self.run_data([{**self.rows[0],'renewables_electricity_share_pct':'101'}])
    def test_fractional_year_fails(self):
        for value in ['2024.5','NaN','Infinity']:
            with self.subTest(value=value),self.assertRaisesRegex(ValueError,'Años'):self.run_data([{**self.rows[0],'year':value}])
    def test_aggregates_and_old_years_excluded(self):
        q=self.run_data(self.rows+[{**self.rows[0],'iso_code':'OWID_WRL','country':'World'},{**self.rows[0],'year':'1980'}]);self.assertEqual(q['raw_rows'],4);self.assertEqual(q['silver_rows'],2)
    def test_empty_result_fails(self):
        with self.assertRaisesRegex(ValueError,'no contiene'):self.run_data([{**self.rows[0],'iso_code':''}])
    def test_deterministic_gold(self):
        self.run_data();first=(self.root/'out/gold.json').read_bytes();self.run_data();self.assertEqual(first,(self.root/'out/gold.json').read_bytes())
    def test_tampered_artifact_fails_before_build(self):
        out=self.root/'data';out.mkdir();(out/'quality.json').write_text('{"status":"passed"}');(out/'manifest.json').write_text('{"files":{"gold.json":"incorrect"}}');(out/'gold.json').write_text('{}')
        with self.assertRaisesRegex(ValueError,'Huella'):build(out,self.root/'site')

if __name__=='__main__':unittest.main()
