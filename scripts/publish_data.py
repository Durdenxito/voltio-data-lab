"""Actualiza exclusivamente la rama data mediante la API Git de GitHub."""
import base64,json,os
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError

repo=os.environ['GITHUB_REPOSITORY'];token=os.environ['GITHUB_TOKEN']
def api(path,body=None,method=None):
    request=Request('https://api.github.com/repos/'+repo+'/'+path,data=json.dumps(body).encode() if body is not None else None,method=method,headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28','Content-Type':'application/json','User-Agent':'Voltio-publisher'})
    with urlopen(request,timeout=60) as response:return json.load(response)

try: parent=api('git/ref/heads/data')['object']['sha'];exists=True
except HTTPError as error:
    if error.code!=404:raise
    parent=api('git/ref/heads/main')['object']['sha'];exists=False
tree=[]
for file in sorted(Path('artifacts/data').iterdir()):
    if file.is_file():
        blob=api('git/blobs',{'content':base64.b64encode(file.read_bytes()).decode(),'encoding':'base64'})
        tree.append({'path':file.name,'mode':'100644','type':'blob','sha':blob['sha']})
tree_sha=api('git/trees',{'tree':tree})['sha']
commit=api('git/commits',{'message':'Actualiza datos energeticos validados','tree':tree_sha,'parents':[parent]})['sha']
if exists:api('git/refs/heads/data',{'sha':commit,'force':False},'PATCH')
else:api('git/refs',{'ref':'refs/heads/data','sha':commit})
print('Rama data publicada: '+commit)
