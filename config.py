import os
from pathlib import Path
import psycopg
from psycopg.rows import dict_row
from dotenv import load_dotenv

ROOT = Path(__file__).parent
load_dotenv(ROOT.parent / '.env')
SOURCES = {name.replace('_',' '): url for name,url in
           (line.split() for line in (ROOT/'sources.txt').read_text(encoding='utf-8-sig').splitlines() if line.strip())}

def limit(key, default):
    return int(os.getenv(key,default))

def connect():
    return psycopg.connect(os.environ['DATABASE_URL'], autocommit=True, row_factory=dict_row,
                           connect_timeout=10, prepare_threshold=None)

def lock(db, key):
    return db.execute('select pg_try_advisory_lock(%s) as acquired',(key,)).fetchone()['acquired']

