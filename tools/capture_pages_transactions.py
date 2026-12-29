"""Verify fixed, local finite Brainfuck transaction histories against both native CLI tiers."""
import importlib.util, json, pathlib, subprocess, sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("transaction_oracle",ROOT/"tests/integration/test_native_transactions.py")
oracle=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=oracle
spec.loader.exec_module(oracle)
OBS=[(op,0) for op in (20,21,22,23,24,25,4,5)]
CASES={
 "zero":[(4,0),(1,0),(2,0),(3,255),(6,0)],
 "savepoint":[(1,0),(2,12),(3,34),(10,0),(2,99),(9,0),(11,0),(12,0),(6,0)],
 "rollback":[(1,0),(2,7),(6,0),(1,0),(2,0),(3,8),(7,0)],
 "rejection":[(2,123),(1,0),(10,0),(10,0),(11,0),(12,0),(11,0),(7,0),(6,0)],
}
def main():
 source, output=sys.argv[1:]
 receipts=[]
 layout=oracle.verify_static_layout(oracle.PROGRAM.read_text())
 assert layout.minimum==0 and layout.maximum<=23 and layout.final==0
 for name, records in CASES.items():
  stages=[]
  for i in range(len(records)+1):
   prefix=records[:i]+OBS
   wire=bytes(x for p in prefix for x in p)+b"\x00"
   want=oracle.expected(prefix)
   for tier in (0,1):
    r=subprocess.run([str(oracle.BINARY),"run",str(oracle.PROGRAM),f"--tier={tier}"],input=wire,capture_output=True,timeout=5,check=True)
    assert r.stdout==want,(name,i,tier)
   stages.append(list(want))
  receipts.append({"id":name,"records":records,"stages":stages})
 pathlib.Path(output).write_text(json.dumps({"schema":"obelisk-pages-v1","source":source,"cases":receipts,
  "instructions":layout.instructions,"loops":layout.loops},indent=2,sort_keys=True)+"\n")
if __name__=="__main__": main()
