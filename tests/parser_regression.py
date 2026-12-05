from pathlib import Path
from tempfile import TemporaryDirectory
from cabin_floor import load
from Patch_existing import generate
import zipfile, hashlib, sys

def run():
    with TemporaryDirectory() as td:
        root=Path(td); v=root/'Vehicles'/'MAN';v.mkdir(parents=True)
        bus=v/'EN92_WCU_test.bus';bus.write_text('[paths]\npaths.cfg\n[passengercabin]\ncabin.cfg\n')
        paths='[pathpnt]\nx\ny\nz\n[pathlink]\nnum1\nnum2\n[pathpnt]\n1.2\n4\n.65\n[pathpnt]\n0\n4\n.7\n[pathpnt]\n1.2\n0\n.5\n[pathpnt]\n0\n0\n.58\n[pathlink]\n0\n1\n[pathlink_oneway]\n2\tcomment\n3\n'
        cabin='[entry] definiert Eingang\nnum Nr. des Pathpoints\n[exit]\nnum\t\tanalog für Ausgang\n###################################\n[entry]\n0\n[exit]\n2\t\tHintertür\n[entry]\n2\n'
        (v/'paths.cfg').write_bytes(paths.encode('cp1252'));(v/'cabin.cfg').write_bytes(cabin.encode('cp1252'))
        expected=[dict(door=[1.2,4.,.65],index=0,neighbors=[[0.,4.,.7]]),dict(door=[1.2,0.,.5],index=2,neighbors=[[0.,0.,.58]])]
        assert load(bus)==expected,load(bus)
        for enc in ('utf-8-sig','utf-16','latin1'):
            (v/'cabin.cfg').write_bytes(cabin.encode(enc));assert load(bus)==expected
        if len(sys.argv)>1:
            with zipfile.ZipFile(sys.argv[1]) as z: old=z.read(next(n for n in z.namelist() if n.endswith('/core.lua'))).decode()
            plugin=root/'WCU_test.lua';plugin.write_text('local PROFILE={["bus"]="vehicles/man/en92_wcu_test.bus"}\nlocal POOL={{1}}\n'+old,encoding='utf-8')
            before=plugin.read_bytes();dest,n=generate(bus,plugin,root/'out');assert n==2 and 'PROFILE.cabinDoors=' in dest.read_text(encoding='utf-8');assert plugin.read_bytes()==before
        (v/'cabin.cfg').write_text('[exit]\ninvalid\n[entry]\n2\n')
        try:load(bus)
        except ValueError as e:assert 'invalid [exit]' in str(e)
        else:raise AssertionError('malformed real door accepted')
        (v/'cabin.cfg').write_text('[exit]\nnum\n')
        try:load(bus)
        except ValueError:pass
        else:raise AssertionError('template counted as real door')
    print('PASS: exact num template, real indices, path numbering, one-way links, four encodings, invalid records, Lua generation when R8 supplied')
if __name__=='__main__':run()
