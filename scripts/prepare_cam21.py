"""Import the supplied Cambridge 21 PDF; preserve existing editions and history."""
from pathlib import Path
import hashlib,json,re,shutil,sys
import pymupdf
from mutagen import File

ROOT=Path(__file__).resolve().parents[1];LIB=ROOT/'library'
SOURCE=next(ROOT.glob('*/CAMBRIDGE-21/*.pdf'))
DOC=pymupdf.open(SOURCE)
READING=[[(17,18,[19,20]),(21,22,[23,24,25]),(26,27,[28,29])],
 [(39,40,[41,42]),(43,44,[45,46]),(47,48,[49,50,51])],
 [(61,62,[63,64]),(65,66,[67,68]),(69,70,[71,72])],
 [(82,83,[84,85]),(86,87,[88,89]),(90,91,[92,93,94])]]
LISTENING=[[[11],[12,13],[14,15],[16]],[[33],[34,35],[36,37],[38]],[[55],[56,57],[58,59],[60]],[[76],[77,78],[79,80],[81]]]
RKEY=[
'mining|education|notes|journals|Venice|canteen|friends|TRUE|NOT GIVEN|FALSE|NOT GIVEN|TRUE|TRUE|C|B|A|G|breath|questionnaire|wellbeing|depression|C|A|B|D|C|B|A|C|A|H|E|I|A|G|C|YES|NOT GIVEN|NO|YES',
'rats|visual|half|temperature|vivid|TRUE|FALSE|NOT GIVEN|FALSE|TRUE|FALSE|NOT GIVEN|NOT GIVEN|E|G|C|D|B|A|B|D|prosperity|whistles|bodies|ancestors|jewellery/jewelry|B|A|C|F|G|I|C|A|D|NO|NOT GIVEN|NO|YES|B',
'dust|blood|coat|horns|habitat|routes|streams|FALSE|FALSE|TRUE|NOT GIVEN|TRUE|NOT GIVEN|NOT GIVEN|FALSE|NOT GIVEN|TRUE|FALSE|lanes|boarding|wheelchairs|fuel|flood|smartcards|gates|queues|A|A|D|A|E|F|D|B|NO|NOT GIVEN|NOT GIVEN|YES|YES|NO',
'TRUE|FALSE|TRUE|NOT GIVEN|NOT GIVEN|FALSE|TRUE|cow dung|fermentation/fermentation process|pipes|time|money|price|I|J|H|B|E|F|NO|NOT GIVEN|YES|NO|C|D|D|G|J|I|C|A|E|NO|NOT GIVEN|NOT GIVEN|YES|B|C|D|A']
LKEY=[
'10/ten|weather|safety|discount|dictionary|certificate|towel|cafe/café|videos|lockers|A|B|A|A|A|C|C|A|B|C|B|D|C|E|G|B|F|H|A|E|metal/metals|slow|demand|equator|recycle|fungus|weather|strong|roots|soil',
'13 January/13th January/January 13/January 13th/13.01/13.1|48/forty-eight|pizza|India|mirror|6 April/6th April/April 6/April 6th/06.04/6.4|natural|67.50/sixty-seven fifty|shirt|hammer|B|E|C|D|F|B|D|A|H|E|B|E|C|D|A|C|C|D|F|A|pollution|tax|chocolate|timing|cost|rules|diving|vegan|wifi|videos',
'Northern|week|250/two hundred and fifty|voucher|window|books|blanket|dolphins|Drum|Italian|C|E|B|E|B|C|F|A|B|D|B|D|D|E|G|B|F|A|H|D|disease|ecosystem|holiday/holidays|pets|sugar|light|virus|behaviour/behavior|database|photograph',
'Leigh|motorbike|hairdresser|suit|laptop|Monday|coffee|books|plants|cinema|C|E|A|B|C|G|D|A|F|B|B|A|B|B|E|I|A|D|H|G|routine|trials|calming|pillows|anxiety|medication|awake|distraction|nature|volume']

def dump(path,value):
 path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def page(n):
 p=DOC[n-1]
 return p.get_text()

def image(n,top=35,bottom=None,slug='source'):
 p=DOC[n-1];name=f'cam21-{n}-{slug}.webp';target=LIB/'assets'/name
 if not target.exists():p.get_pixmap(matrix=pymupdf.Matrix(1.8,1.8),clip=pymupdf.Rect(0,top,p.rect.width,bottom or p.rect.height-35)).pil_save(str(target),format='WEBP')
 return {'url':'/library-assets/'+name,'page':n}

def tidy(s):
 s=re.sub(r'(?m)^\s*(?:Test\s*\d|Reading|Listening|READING|LISTENING)\s*$','',s)
 s=re.split(r'➔|➜|→',s)[0].strip()
 return re.sub(r'\n\s*\d{1,3}\s*$','',s).strip()

def options(s,letters='ABCDEFGHIJ'):
 pat=re.compile(r'(?m)^\s*(['+letters+r'])\s+(?=\S)');matches=list(pat.finditer(s));result=[]
 for i,m in enumerate(matches):
  result.append({'value':m[1],'label':re.sub(r'\s+',' ',s[m.end():matches[i+1].start() if i+1<len(matches) else len(s)]).strip()})
 return result

def groups(pages,ident,keys):
 chunks=[]
 for n in pages:
  text=tidy(page(n));matches=list(re.finditer(r'(?m)^\s*Questions?\s+(\d+)(?:\s*(?:[-–—]|and)\s*(\d+))?\s*$',text))
  # Part headers give an overview; subgroups carry the actual instructions.
  matches=[m for m in matches if not (m[1] in ('1','11','21','31') and int(m[2] or m[1])-int(m[1])==9 and 'PART' in text[:m.start()] and len(matches)>1)]
  if not matches:
   if chunks:chunks[-1]['text']+='\n'+text;chunks[-1]['pages'].append(n)
   continue
  if matches[0].start()>50 and chunks and not re.search(r'PART\s+\d',text[:matches[0].start()]):chunks[-1]['text']+='\n'+text[:matches[0].start()];chunks[-1]['pages'].append(n)
  for i,m in enumerate(matches):chunks.append({'lo':int(m[1]),'hi':int(m[2] or m[1]),'text':text[m.end():matches[i+1].start() if i+1<len(matches) else len(text)],'pages':[n]})
 result=[]
 for chunk in chunks:
  lo,hi,text=chunk['lo'],chunk['hi'],chunk['text'].strip()
  # Instruction references are never starts of question groups (regex above has no line anchor).
  if lo>hi or not all(str(n) in keys for n in range(lo,hi+1)):continue
  accepted=[keys[str(n)][0] for n in range(lo,hi+1)]
  kind='tfng' if all(v in ('TRUE','FALSE','NOT GIVEN') for v in accepted) else 'ynng' if all(v in ('YES','NO','NOT GIVEN') for v in accepted) else 'multi' if re.search(r'Choose\s+(?:TWO|THREE)\s+letters',text) else 'choice' if 'Choose the correct letter' in text else 'matching' if all(re.fullmatch('[A-J]',v) for v in accepted) else 'completion'
  g={'id':ident+f'-q{lo}-{hi}','type':kind,'heading':f'Questions {lo}–{hi}','instructions':text.split('\n\n')[0], 'body':'','questions':[], 'sourceImages':[image(n) for n in chunk['pages']]}
  starts=list(re.finditer(r'(?m)^\s*(\d{1,2})\s+(?=\S)',text));starts=[m for m in starts if lo<=int(m[1])<=hi]
  for number in range(lo,hi+1):
   m=next((m for m in starts if int(m[1])==number),None)
   end=next((x.start() for x in starts if m and x.start()>m.start()),len(text))
   tail=text[m.end():end].strip() if m else ''
   q={'number':number,'text':'' if kind=='completion' else re.sub(r'\s+',' ',tail)}
   if kind=='choice':
    q['options']=options(tail,'ABCD');q['text']=re.sub(r'\s+',' ',re.split(r'(?m)^\s*A\s+',tail)[0]).strip()
   g['questions'].append(q)
  if kind in ('multi','matching'):
   first=re.search(r'(?m)^\s*A\s+',text)
   if first:
    end=next((m.start() for m in starts if m.start()>first.start()),len(text))
    g['options']=options(text[first.start():end])
   else:g['options']=[]
   if kind=='multi':g['choose']=hi-lo+1;g['body']=text[:first.start()] if first else text
   if kind=='matching' and ('Which paragraph' in text or 'Which section' in text):
    r=re.search(r'\bA\s*[-–—]\s*([A-J])',text);last=r[1] if r else 'G'
    g['options']=[{'value':chr(c),'label':chr(c)} for c in range(65,ord(last)+1)]
    g['layout']={'kind':'matrix','matchingKind':'paragraphs','rows':[{'number':q['number'],'text':q['text']} for q in g['questions']]}
  if kind=='completion':
   limit=re.search(r'(ONE|TWO|THREE) WORD',text);g['wordLimit']={'ONE':1,'TWO':2,'THREE':3}.get(limit[1] if limit else 'ONE');g['allowNumber']='NUMBER' in text[:250]
   pat=re.compile(r'\b('+ '|'.join(str(n) for n in range(lo,hi+1))+r')\s*(?:£\s*)?(?:[.·…]\s*){3,}')
   content=[];last=0
   for m in pat.finditer(text):content.extend([text[last:m.start()],{'number':int(m[1])}]);last=m.end()
   content.append(text[last:])
   if sorted(x['number'] for x in content if isinstance(x,dict))==list(range(lo,hi+1)):
    g['layout']={'kind':'flow','variant':'notes','blocks':[{'tag':'p','content':content}]}
   else:g['body']=text
  # Directions stop before the first actual statement/options/title.
  cut=re.search(r'(?:for each answer\.|answer sheet\.|next to Questions[^.]*\.)',text)
  if cut:g['instructions']=text[:cut.end()].strip()
  result.append(g)
 return result

def reading():
 for tn,config in enumerate(READING,1):
  ident=f'cam21-test{tn}';answers={str(n):v.split('/') for n,v in enumerate(RKEY[tn-1].split('|'),1)}
  test={'id':ident,'book':21,'test':tn,'skill':'reading','title':f'Cambridge 21 · Test {tn}','version':'2026-11-18.1','verification':{'status':'draft','note':'Source extraction awaiting editorial audit'},'passages':[]}
  multi=[]
  for pn,(first,last,qs) in enumerate(config,1):
   text=tidy(page(first));body=re.split(r'(?:below\.|below:)',text,maxsplit=1)[-1].strip();title=body.splitlines()[0].strip();body=body[len(title):].strip()+'\n'+tidy(page(last))
   pars=[]
   for segment in re.split(r'\n(?=[A-G](?:\s*\n| [A-Z]))',body):
    label=re.match(r'^([A-G])(?:\s*\n| (?=[A-Z]))',segment)
    if label:segment=segment[label.end():]
    par={'id':f'p{pn}-para{len(pars)+1}','text':re.sub(r'\s+',' ',segment).strip()}
    if label:par['label']=label[1]
    pars.append(par)
   gs=groups(qs,f'cam21-t{tn}-p{pn}',answers)
   for g in gs:
    if g['type']=='multi':multi.append({'numbers':[q['number'] for q in g['questions']],'answers':[answers[str(q['number'])][0] for q in g['questions']]})
   test['passages'].append({'id':f'cam21-t{tn}-p{pn}','number':pn,'title':title,'paragraphs':pars,'groups':gs,'sourcePages':[{'file':SOURCE.relative_to(ROOT).as_posix(),'page':n} for n in (first,last)]})
  key={'answers':answers,'multi':multi,'provenance':{'source':SOURCE.relative_to(ROOT).as_posix(),'pdfPage':117+2*tn}}
  dump(LIB/'tests'/f'{ident}.json',test);dump(LIB/'keys'/f'{ident}.json',key)

def listening():
 for tn,config in enumerate(LISTENING,1):
  ident=f'cam21-listening-test{tn}';answers={str(n):v.split('/') for n,v in enumerate(LKEY[tn-1].split('|'),1)}
  test={'id':ident,'book':21,'test':tn,'skill':'listening','title':f'Cambridge 21 · Listening Test {tn}','version':'2026-11-18.1','verification':{'status':'draft','note':'Audio Part boundaries awaiting comparison'},'parts':[]}
  multi=[]
  for pn,pages in enumerate(config,1):
   gs=groups(pages,f'l-cam21-t{tn}-p{pn}',answers)
   for g in gs:
    if g['type']=='multi':multi.append({'numbers':[q['number'] for q in g['questions']],'answers':[answers[str(q['number'])][0] for q in g['questions']]})
   test['parts'].append({'id':f'l-cam21-t{tn}-p{pn}','number':pn,'title':f'Part {pn}','paragraphs':[],'groups':gs})
  dump(LIB/'listening/tests'/f'{ident}.json',test);dump(LIB/'listening/keys'/f'{ident}.json',{'answers':answers,'multi':multi,'provenance':{'source':SOURCE.relative_to(ROOT).as_posix(),'pdfPage':116+2*tn}})

if __name__=='__main__':reading();listening()
