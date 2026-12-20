"""Отдельная проба повторной доставки на синтетическом стенде этапа 7."""
from pathlib import Path
script = Path('lab/stage7.py').resolve()
source = script.read_text()
prefix = source.split('def browser():')[0]
line = next(s for s in prefix.splitlines() if s.startswith('  report=httpx.post'))
prefix = prefix.replace(line, line+'\n'+line.replace('report=', 'second=')+
                        '\n  print("TWO_IDS", report["id"] != second["id"],flush=True)')
scenario = source.split('\ntry:\n start(d)')[1].split('\n browser()')[0]
run = prefix+'\ntry:\n start(d)'+scenario+"""
 with closing(sqlite3.connect(d/'lesovod.db')) as c:
  print('ROWS',c.execute("SELECT COUNT(*) FROM raw_reports WHERE tip_raboty='photo'").fetchone()[0])
finally:
 if 'proc' in globals():stop()
 tmp.cleanup()
"""
exec(compile(run,str(script),'exec'),{'__file__':str(script)})
