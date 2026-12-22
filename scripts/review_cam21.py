"""Apply source-led Cambridge 21 corrections and package full-test audio as Part ranges."""
from pathlib import Path
import hashlib,json,re,shutil,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts.prepare_cam21 import DOC,SOURCE,LIB,dump
from scripts.cam21_reading import review_group, passage, VERSION
from scripts.prepare_book_layouts import blocks_for
from mutagen import File
from backend.scoring import grade
from backend.presentation import signature

BANKS={
 ('r',4,14):['basic outlook','employment opportunities','wealthy visitors','distant country','primary objective','similar advantages','thriving economy','nearby district','dense population','new immigrants'],
 ('r',1,31):['national governments','agricultural developments','less wealthy nations','untrained workers','small-scale cultivation','outdated methods','financial controls','migrant workers','powerful individuals and businesses'],
 ('r',2,30):['reliability','funding','skills','prejudices','computers','equality','framework','confidentiality','approval'],
 ('r',4,27):['educational use','rare materials','inferior makes','product exchange','necessary skills','international markets','challenging task','memorable object','internet purchase','numerous problems'],
 ('l',4,24):['This could cause unnecessary anxiety.','This would be especially beneficial for city residents.','This would be challenging for young people.','This would have environmental benefits.','This could encourage creativity.','This could lead to social problems.','This could enable retired people to share a project.','This would help some people but cause problems for others.','This would suit both existing and new members of a household.']}
TIMES=[[49.2,458.5,898.5,1309,1772.3],[43,498.5,861,1301,1681],[43,425,832,1218,1701.8],[38,421.5,848.5,1232.5,1600.5]]
def rich(s):return [({'number':int(x[1:-1])} if re.fullmatch(r'\{\d+\}',x) else x) for x in re.split(r'(\{\d+\})',s) if x]
def table(rows,widths):return {'kind':'table','columnWidths':widths,'rows':[{'cells':[{'header':i==0,'content':rich(cell)} for cell in row]} for i,row in enumerate(rows)]}
TABLES={('l',1,1):table([['Name of course','What you learn','Cost','Other information'],['Taster day','Introduction to sailing','£120 if booking one place','Small groups (max {1} people)'],['Level 1','Basic theory e.g. understanding the {2} and tides\nBasic sailing skills including {3}','£200\n{4} available for club members\nAll inclusive (plus a useful {5})','A {6} at the end of the course for all participants']],[20,31,26,23]),
 ('l',2,1):table([['Course','Date','Cost','Notes'],['Vietnamese food','{1}','£59','Information on herbs. No places at present.'],['Bread making','20 March','£{2}','Extra charge for ingredients. Make white bread, sourdough and {3}.'],['Face massage','23 February','£35','Teacher trained in {4}. Bring a {5}.'],['Candle making','{6}','£52','Only {7} ingredients. Candles can be presents.'],['Silk painting','18 May','£{8}','Bring an apron or old {9}.'],['DIY for beginners','24 February','£125','Use a drill, saw and {10}. Put up a shelf.']],[24,17,14,45]),
 ('r',2,1):table([['','Research findings','Comment'],
   ['Humans','humans experience REM sleep and non-REM sleep\n• in REM sleep, the eyes and muscles move',''],
   ['{1}','similar brain patterns were observed when active and sleeping','indicative of dreaming'],
   ['Pigeons','when sleeping, pigeons displayed activity in parts of the brain that deal with {2} input','may have been dreaming of flying'],
   ['Whales and dolphins',"still have {3} their brain awake when they sleep\n• don't experience REM sleep, as this could affect their sensitivity to {4}",'their dreams are probably not very {5}']],[24,44,32])}

def main(reading_only=False):
 if not reading_only:
  manifest=json.loads((LIB/'listening/audio-manifest.json').read_text(encoding='utf8'))
  manifest['tracks']=[t for t in manifest['tracks'] if t['book']!=21]
  scripts='\n'.join(DOC[i].get_text() for i in range(97,117))
  markers=list(re.finditer(r'(?m)^PART\s+([1-4])\s*$',scripts));assert len(markers)==16
 report=[]
 registry=json.loads((LIB/'presentation.json').read_text(encoding='utf8'))
 for skill in ('r',) if reading_only else ('r','l'):
  for tn in range(1,5):
   base=LIB if skill=='r' else LIB/'listening';ident=f'cam21-'+('listening-' if skill=='l' else '')+f'test{tn}';path=base/'tests'/f'{ident}.json'
   t=json.loads(path.read_text(encoding='utf8'));key=json.loads((base/'keys'/path.name).read_text(encoding='utf8'));key['id']=ident
   for unit in t.get('passages',t.get('parts',[])):
    if skill=='r':
     from scripts.prepare_cam21 import image
     unit['sourceImages']=[image(p['page']) for p in unit['sourcePages']]
     t['version']=VERSION
     unit['title'],unit['paragraphs']=passage(DOC,unit['sourcePages'][0]['page'],unit['number'])
    for g in unit['groups']:
     lo=g['questions'][0]['number'];tag=(skill,tn,lo)
     if tag in BANKS:g['options']=[{'value':chr(65+i),'label':s} for i,s in enumerate(BANKS[tag])]
     if g['type'] in ('multi','matching') and g.get('options'):
      seen=set();g['options']=[o for o in g['options'] if not(o['value'] in seen or seen.add(o['value']))]
      # OCR sometimes sees footer marks as extra option letters.
      letters=re.search(r'\bA\s*[-–—]\s*([A-J])',g['instructions'])
      if letters:g['options']=[o for o in g['options'] if o['value']<=letters[1]]
     if skill=='l' and tn==2 and lo==15:
      g['options']=[{'value':c,'label':c} for c in 'ABCDEFGHI']
      for q,label in zip(g['questions'],['Exhibition','Baths','Tools','Vehicles','Ponies','Education centre']):q['text']=label
      g['layout']={'kind':'diagram','image':g['sourceImages'][0],'labels':[{'number':n,'x':.37,'y':(633+(n-15)*25.8-35)/772,'width':.15} for n in range(15,21)]}
     if tag in TABLES:
      g['layout']=TABLES[tag];g['body']=''
      g['layout']['caption']={('l',1,1):'Oyster Bay Sailing Club Courses',('l',2,1):'One-day classes at Steynford College',('r',2,1):'Research into sleep and dreaming'}[tag]
     if g['type']=='matching' and 'summary' in g['instructions'].lower():
      # Read complete source text, then remove the bank below the paragraph.
      page=g['sourceImages'][0]['page'];s=DOC[page-1].get_text();s=re.split(r'Questions?\s+\d+(?:\s*[-–—]\s*\d+)?',s,maxsplit=1)[-1]
      banks=list(re.finditer(r'(?m)^\s*A\s+',s))
      if banks:s=s[:banks[-1].start()]
      s=re.split(r'(?m)^Questions?\s+\d+',s)[0]
      content=[];last=0
      for m in re.finditer(r'\b('+ '|'.join(str(q['number']) for q in g['questions'])+r')\s*(?:[.·…]\s*){3,}',s):
       content.extend([s[last:m.start()],{'number':int(m[1])}]);last=m.end()
      content.append(s[last:]);g['layout']={'kind':'flow','variant':'summary','blocks':[{'tag':'p','content':content}]}
     if g['type']=='completion' and g.get('layout',{}).get('kind')=='flow' and len(g['layout']['blocks'])==1:
      # Preserve source words while removing duplicated instructions from the flow.
      content=g['layout']['blocks'][0]['content'];content[0]=re.sub(r'^.*?(?:answer sheet\.|for each answer\.)\s*','',content[0],flags=re.S)
     # Ensure statement text cannot contain a trailing option bank or source footer.
     for q in g['questions']:
      q['text']=re.split(r'List of People|List of people|➔',q['text'])[0].strip()
     if g['type'] in ('tfng','ynng','choice'):
      m=re.search(r'(?m)^\s*'+str(lo)+r'\s+',g['instructions'])
      if m:g['instructions']=g['instructions'][:m.start()].strip()
     if skill=='r':review_group(g,rich)
     if g.get('layout'):
      g['layout']['presentationVersion']=3
      layout=g['layout']
      if layout['kind']=='flow':
       for i,b in enumerate(layout['blocks']):
        b['anchors']=[f'{g["id"]}-flow-{i}-{j}' if isinstance(x,str) else '' for j,x in enumerate(b['content'])];b['offsets']=[0]*len(b['content'])
      if layout['kind']=='table':
       for ri,row in enumerate(layout['rows']):
        for ci,cell in enumerate(row['cells']):
         cell['blocks']=[{'tag':'p','content':cell['content'],'anchors':[f'{g["id"]}-cell-{ri}-{ci}-{j}' if isinstance(x,str) else '' for j,x in enumerate(cell['content'])],'offsets':[0]*len(cell['content'])}]
         if tag==('r',2,1) and ri and ci==1:
          cell['blocks']=blocks_for({'tag':'li','content':cell['content']},f"{g['id']}-cell-{ri}-{ci}",table=True)
      registry['groups'][g['id']]={'baseSha256':signature(g),'layout':g['layout'],'previousLayoutSha256':[]}
    if skill=='l':
     pn=unit['number'];f=next(ROOT.glob(f'*/CAMBRIDGE-21/*/*{tn}.mp3'));sha=hashlib.sha256(f.read_bytes()).hexdigest();dest=LIB/'audio'/(sha+'.mp3')
     if not dest.exists():shutil.copyfile(f,dest)
     proof=f'preparation/listening/cam21-test{tn}-timeline.json'
     cache=ROOT/f'tmp/cam21/audio{tn}.json'
     data=json.loads((cache if cache.exists() else LIB/proof).read_text())
     if isinstance(data,dict):
      assert data['audioSha256']==sha,'Audio changed: re-verify timeline'
      data=data['segments']
     dump(LIB/proof,{'audioSha256':sha,'segments':data,'method':'Local tiny.en; PDF audioscript topic comparison'})
     audio={'url':'/library-audio/'+dest.name,'sha256':sha,'duration':round(File(f).info.length,3),'start':TIMES[tn-1][pn-1],'end':TIMES[tn-1][pn], 'source':f.relative_to(ROOT).as_posix(),'verification':{'status':'verified','proof':proof,'method':'Full recording ASR compared with supplied PDF audioscript; Part timeline retained, paper transfer instructions excluded.'}}
     unit['audio']=audio;manifest['tracks'].append({'book':21,'test':tn,'part':pn,**audio})
   numbers=[q['number'] for u in t.get('passages',t.get('parts',[])) for g in u['groups'] for q in g['questions']]
   errors=[]
   if numbers!=list(range(1,41)):errors.append('Question sequence '+str(numbers))
   for u in t.get('passages',t.get('parts',[])):
    for g in u['groups']:
     for q in g['questions']:
      opts=q.get('options',g.get('options',[]))
      if g['type'] in ('choice','matching','multi') and not all(v in {o['value'] for o in opts} for v in key['answers'][str(q['number'])]):errors.append('Options '+str(q['number']))
     if g.get('layout',{}).get('kind')=='flow':
      blanks=[x['number'] for b in g['layout']['blocks'] for x in b['content'] if isinstance(x,dict)]
      if sorted(blanks)!=[q['number'] for q in g['questions']]:errors.append('Blanks '+g['id'])
   result=grade(t,key,{n:v[0] for n,v in key['answers'].items()},numbers)
   if result['score']!=40:errors.append('Canonical '+str(result['score']))
   report.append({'id':ident,'errors':errors,'canonicalScore':result['score']})
   t['verification']={'status':'draft' if errors else 'verified','note':'Embedded PDF text, printed key, native controls and source reference checked; no offline explanations authored for this edition.'}
   dump(path,t);dump(base/'keys'/path.name,key)
   override=LIB/'preparation'/('overrides' if skill=='r' else 'listening/overrides/tests')/path.name
   dump(override,t)
   if skill=='l':
    shutil.copyfile(base/'keys'/path.name,LIB/'preparation/listening/overrides/keys'/path.name)
    parts={}
    for pn in range(1,5):
     ix=(tn-1)*4+pn-1;parts[str(pn)]=scripts[markers[ix].end():markers[ix+1].start() if ix+1<len(markers) else len(scripts)].strip()
    dump(base/'transcripts'/path.name,{'parts':parts,'provenance':{'source':SOURCE.relative_to(ROOT).as_posix(),'method':'embedded PDF audioscript'}})
    shutil.copyfile(base/'transcripts'/path.name,LIB/'preparation/listening/overrides/transcripts'/path.name)
 if not reading_only:
  dump(LIB/'listening/audio-manifest.json',manifest)
  dump(LIB/'preparation/cam21-import-report.json',report)
 dump(LIB/'presentation.json',registry)
 print(json.dumps(report))

if __name__=='__main__':main('--reading-only' in sys.argv)
