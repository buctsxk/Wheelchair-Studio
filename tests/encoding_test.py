from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import prepare as a, universal as u
# Force the actual Windows failure on all implicit text reads.
read=Path.read_text
def gbk_default(self,*args,**kwargs):
 if not args and kwargs.get('encoding') is None:kwargs['encoding']='gbk'
 return read(self,*args,**kwargs)
for enc in ('cp1252','utf-8-sig','utf-16','latin1'):
 with TemporaryDirectory() as td:
  root=Path(td);v=root/'Vehicles'/'Example';(v/'Model').mkdir(parents=True);bus=v/'test.bus';model=v/'Model/test.cfg';h=root/'Humans'/'aXYZ'/'person.hum';h.parent.mkdir(parents=True);h.touch();out=root/'export';out.mkdir()
  comment='// café “door”' if enc!='latin1' else '// café \x81'
  bus.write_bytes(('[model]\nModel\\test.cfg\n[varnamelist]\n1\nold.txt\n'+comment+'\n').encode(enc));model.write_bytes(('[mesh]\noriginal.o3d\n'+comment+'\n').encode(enc));before=(bus.read_bytes(),model.read_bytes())
  with patch.object(Path,'read_text',gbk_default),patch.object(a,'load_human',return_value=(a.chair(),[{}])):
   n,skip=u.export(root,bus,dict(mode='ramp'),[h],{},out)
  assert n==1 and not skip
  assert comment in a.readtext(next((out/'OMSI2/Vehicles/Example').glob('*.bus')))
  assert comment in a.readtext(next((out/'OMSI2/Vehicles/Example/Model').glob('*.cfg')))
  assert '— verify chair marker' in next((out/'OpenOMSI/plugins').glob('*.lua')).read_text(encoding='utf-8')
  assert before==(bus.read_bytes(),model.read_bytes())
  print(enc,'export with simulated GBK default PASS')
