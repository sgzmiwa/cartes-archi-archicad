"""Valider un paquet local. Import Tapir optionnel, uniquement dans une NOUVELLE copie."""
import argparse,json,sys
from pathlib import Path
from urllib import request
from site_local import need,load,xyz
def morph(v,idx,surfaces):
 polys=[]
 for f in v['faces']:
  r=f['boucles']
  q=dict(vertexIds=r[0],surfaceId=surfaces[f['surface']])
  if len(r)>1:q['holes']=[dict(vertexIds=x) for x in r[1:]]
  polys.append(q)
 return dict(id=v['id'],floorIndex=0,layerIndex=idx,basePoint=xyz([0,0,0]),
    body=dict(bodyType='Solid',edgeDefault='HardVisible',vertices=list(map(xyz,v['sommets'])),polygons=polys),
    textureProjectionType='Box',textureProjectionCoords=[xyz(p) for p in [[0,0,0],[1,0,0],[0,1,0],[0,0,1]]],
    cutLinePen=1,uncutLinePen=1,overheadLinePen=1)
def mesh(t,idx,surfaces):
 return dict(id=t['id'],floorIndex=0,level=0,layerIndex=idx,skirtType='SolidBodyWithSkirt',skirtLevel=t['jupe'],
   materialsChained=False,topMaterial=dict(overridden=True,attributeId=surfaces[t['surface']]),showLines=False,ridges='AllSmooth',
   polygonCoordinates=list(map(xyz,t['contour'])),sublines=[dict(coordinates=list(map(xyz,r))) for r in t['lignes']])
class AC:
 def __init__(self,port):
  need(19723<=port<=19743,'Port Archicad attendu')
  self.url=f'http://127.0.0.1:{port}/';self.client=request.build_opener(request.ProxyHandler({}))
 def post(self,cmd,**params):
  req=request.Request(self.url,json.dumps(dict(command=cmd,parameters=params)).encode(),{'Content-Type':'application/json'})
  with self.client.open(req,timeout=140) as r:d=json.load(r)
  need(d.get('succeeded'),str(d.get('error')));return d['result']
 def call(self,name,**kw):
  a=dict(commandNamespace='TapirCommand',commandName=name)
  d=self.post('API.ExecuteAddOnCommand',addOnCommandId=a,addOnCommandParameters=kw)['addOnCommandResponse']
  need('error' not in d,name+str(d.get('error')));return d
 def guard(self,target):
  info=self.call('GetProjectInfo')
  if target is None:                 # projet neuf, jamais enregistré
   need(info.get('isUntitled') and not info.get('isTeamwork'),'Le projet ouvert a changé');return
  need(info.get('projectPath') and Path(info['projectPath']).resolve()==target and not info.get('isTeamwork'),'Cible différente ou Teamwork')
def array(rows,n,key):
 need(len(rows)==n and all(r.get(key) for r in rows),str([x for x in rows if not x.get(key)])[:300]+' : réponse incomplète')
 return rows
def check_geom(v,expected,row,uv):
 need(row['id']==v['id'] and row['layerIndex']==expected['layerIndex'],'Identité ou calque inattendu')
 b=row['details']['body'];need(b['isClosed'],'Forme ouverte')
 need([p['surfaceId'] for p in b['polygons']]==[p['surfaceId'] for p in expected['body']['polygons']],'Affectation de face différente')
 need(len(uv)==len(v['faces']),'Nombre de projections différent')
 for f,q in zip(v['faces'],uv):
  pts=[v['sommets'][k] for k in f['boucles'][0]]
  normal=[sum(a[(i+1)%3]*b[(i+2)%3]-a[(i+2)%3]*b[(i+1)%3] for a,b in zip(pts,pts[1:]+pts[:1])) for i in range(3)]
  ax=[k for i,k in enumerate('xyz') if i!=max(range(3),key=lambda j:abs(normal[j]))]
  need('point' in q and max(abs(q['point'][k]-q[t]) for k,t in zip(ax,'uv'))<.00005,'Projection à recalibrer sur '+v['id'])
def same_surface(a,b):
 if a.get('name')!=b.get('name'):return False
 x,y=a.get('texture'),b.get('texture')
 if not y:return not x or not x.get('name')
 return bool(x) and x.get('name') in (y['name'],Path(y['name']).stem) and all(abs(x[k]-y[k])<.00001 for k in ('xSize','ySize','rotationAngle'))
def create(client,d,f,source,dest):
 # source=None : projet neuf jamais enregistré, il est enregistré directement sous dest.
 source=source.resolve(strict=True) if source else None;dest=dest.resolve()
 journal=dest.with_suffix('.import.json')
 need((source is None or source.suffix.lower()=='.pln') and dest.suffix.lower()=='.pln' and not dest.exists() and not journal.exists(),'PLN source enregistré et noms de sortie inédits requis')
 client.guard(source)
 volumes=d['volumes'];terrain=d.get('terrain');mats=d['surfaces']
 layers=sorted({v['calque'] for v in volumes+([terrain] if terrain else [])})
 for ty,names in [('Layer',layers),('Surface',[m['name'] for m in mats])]:
  data=client.call('GetAttributesByType',attributeType=ty)['attributes']
  need(not ({i['name'].casefold() for i in data}&{n.casefold() for n in names}),'Conflit de noms '+ty)
 for ty in ['Morph','Mesh','Wall','Roof','Slab','Object','Column','Beam','Stair']:
  need(not client.call('GetElementsByType',elementType=ty)['elements'],'Utiliser un fichier de départ vide, présence de '+ty)
 client.guard(source)
 need(client.call('SaveProject',projectPath=str(dest),overwrite=False).get('success'),'Copie non créée')
 def go(cmd,**kw):
  client.guard(dest);return client.call(cmd,**kw)
 def state(label):
  result['étape']=label
  journal.write_text(json.dumps(result,ensure_ascii=False,indent=2))
 result={'pln':str(dest),'origine':d['origine'],'repere':d['repere'],'elements':{}}
 client.guard(dest);state('copie')
 ld=[dict(name=n,isHidden=False,isLocked=False,intersectionGroupNr=0) for n in layers]
 array(go('CreateLayers',layerDataArray=ld,overwriteExisting=False)['attributeIds'],len(ld),'attributeId')
 ids={a['name']:a['index'] for a in go('GetAttributesByType',attributeType='Layer')['attributes']}
 files=sorted({m['texture']['name'] for m in mats if 'texture' in m})
 if files:
  paths=[dict(inputPath=str((f.parent/'maps'/n).resolve()),outputPath=n) for n in files]
  array(go('AddFilesToEmbeddedLibrary',files=paths,overwriteExisting=False)['executionResults'],len(files),'success')
 surfaces=[z['attributeId'] for z in array(go('CreateSurfaces',surfaceDataArray=mats,overwriteExisting=False)['attributeIds'],len(mats),'attributeId')]
 actual=go('GetSurfaces',attributeIds=[dict(attributeId=i) for i in surfaces])['surfaces']
 need(len(actual)==len(mats) and all(same_surface(a,b) for a,b in zip(actual,mats)),'Texture absente ou renommée')
 state('surfaces')
 for start in range(0,len(volumes),20):
  batch=volumes[start:start+20];models=[morph(v,ids[v['calque']],surfaces) for v in batch]
  els=array(go('CreateMorphs',morphsData=models)['elements'],len(batch),'elementId')
  for v,k in zip(batch,els):result['elements'][v['source']]=k['elementId']['guid']
  state('vérification des volumes')
  rows=go('GetDetailsOfElements',elements=els)['detailsOfElements']
  uvs=go('GetTextureCoordinates',elements=els)['textureCoordinates']
  need(len(rows)==len(uvs)==len(els),'Relecture incomplète')
  for v,model,row,uv in zip(batch,models,rows,uvs):check_geom(v,model,row,uv['bodies'][0]['polygons'])
 if terrain:
  m=mesh(terrain,ids[terrain['calque']],surfaces)
  gt=array(go('CreateMeshes',meshesData=[m])['elements'],1,'elementId')
  result['terrain']=gt[0]['elementId']['guid']
  row=go('GetDetailsOfElements',elements=gt)['detailsOfElements'][0]
  need(row['details']['topMaterial']['attributeId']==surfaces[terrain['surface']],'Texture terrain à vérifier')
 state('avant sauvegarde')
 need(go('SaveProject').get('success'),'Échec sauvegarde')
 client.guard(dest);state('enregistré, contrôle visuel à faire')
 print(dest,journal)
def main():
 a=argparse.ArgumentParser(description=__doc__)
 a.add_argument('site',type=Path);a.add_argument('--port',type=int)
 a.add_argument('--source',type=Path);a.add_argument('--copie',type=Path);a.add_argument('--creer',action='store_true')
 args=a.parse_args();d=load(args.site)
 if not args.creer:
  print('Contrôle hors ligne uniquement.');return
 need(args.source and args.copie and args.port,'Préciser --port --source et --copie')
 create(AC(args.port),d,args.site,args.source,args.copie)
if __name__=='__main__':main()
