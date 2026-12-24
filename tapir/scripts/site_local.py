"""Validation locale, sans écriture dans Archicad."""
import json, math
from collections import Counter
from pathlib import Path
from PIL import Image
def need(ok,msg):
 if not ok: raise ValueError(msg)
def xyz(p):return dict(zip('xyz',p))
def point(p):return isinstance(p,list) and len(p)==3 and all(type(k) in (float,int) and math.isfinite(k) for k in p)
def load(f):
 f=Path(f)
 d=json.loads(f.read_text(encoding='utf-8'))
 need(d['unite']=='m' and point(d['origine']) and d['repere'] and d['sources'],'Fournir origine, repère vertical et horizontal, source et unité m')
 need(0<d.get('seuil',.25)<=1,'Seuil invalide')
 mats=d['surfaces'];vol=d['volumes']
 need(len(vol)>0 and len(mats)>0,'Site incomplet')
 need(len({m['name'].casefold() for m in mats})==len(mats),'Surface en double')
 used=set()
 for m in mats:
  if 'texture' not in m:continue
  t=m['texture'];n=t['name']
  need(n==Path(n).name and not any(k in n for k in ('\\',':','/')) and Path(n).suffix.lower() in ('.jpg','.jpeg','.png'),'Image locale attendue')
  p=f.parent/'maps'/n
  need(p.resolve().parent==f.parent.resolve()/'maps' and p.is_file(),'Fichier absent ou hors du paquet '+n)
  with Image.open(p) as im:im.verify()
  need(0<t['xSize']<=10000 and 0<t['ySize']<=10000 and t.get('rotationAngle',0)==0,'Période ou angle de texture')
  used.add(n)
 ids=set();sources=set();count=photo=0
 for v in vol:
  name=v['id'];verts=v['sommets'];edges=Counter()
  need(name and v['calque'] and name not in ids and v['source'] and v['source'] not in sources,'Calque ou ID manquant ou doublon '+name)
  ids.add(name);sources.add(v['source'])
  need(len(verts)>=4 and all(point(p) and max(map(abs,p))<5000 for p in verts),'Coordonnées locales invalides '+name)
  for face in v['faces']:
   i=face['surface'];need(type(i)==int and 0<=i<len(mats) and face['boucles'],'Affectation '+name)
   photo+=int('texture' in mats[i]);count+=1
   for r in face['boucles']:
    need(len(r)>=3 and len(set(r))==len(r) and all(type(x)==int and 0<=x<len(verts) for x in r),'Contour '+name)
    edges.update(zip(r,r[1:]+r[:1]))
  need(edges and all(num==1 and edges[b,a]==1 for (a,b),num in edges.items()) and len({a for a,b in edges})==len(verts),'Coque ouverte ou arête multiple '+name)
 t=d.get('terrain')
 if t:
  need(t['calque'] and t['id'] not in ids and 0<=t['surface']<len(mats) and t['jupe']>0 and len(t['contour'])>=3 and t['contour'][0]!=t['contour'][-1],'Terrain incomplet')
  for l in [t['contour']]+t['lignes']:
   need(len(l)>=2 and all(point(p) and max(map(abs,p))<5000 for p in l),'Coordonnées terrain')
 print(f"{len(vol)} Formes, {count} faces, {photo} texturées, {len(mats)} surfaces, {len(used)} images, {int(bool(t))} terrain")
 return d
if __name__=='__main__':
 import sys
 load(sys.argv[1])
