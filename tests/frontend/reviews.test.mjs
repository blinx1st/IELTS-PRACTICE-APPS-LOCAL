import test from 'node:test';
import assert from 'node:assert/strict';
import {evidenceSegments,reviewPrompt} from '../../frontend/review.ts';
import {annotatedSegments} from '../../frontend/annotations.ts';

const range=(start,end)=>({passageId:'p',paragraphId:'a',start,end,quote:'',kind:'support'});
test('evidence splits exact UTF-16 ranges without changing text',()=>{
  const text='😀 one two three',e=[range(3,6),range(11,16)];
  const result=evidenceSegments(text,0,e);
  assert.equal(result.map(s=>s.text).join(''),text);
  assert.deepEqual(result.filter(s=>s.evidence!==undefined).map(s=>s.text),['one','three']);
});
test('evidence preserves independent user colours and notes',()=>{
  const text='abcdefghij';
  const annotations=[{id:'h',anchor:'a',start:1,end:7,text:'bcdefg',kind:'highlight',color:'green'},{id:'n',anchor:'a',start:3,end:8,text:'defgh',kind:'note',note:'Keep me'}];
  const before=JSON.stringify(annotations);
  const segments=annotatedSegments('a',text,annotations);
  const rendered=segments.flatMap(s=>evidenceSegments(s.text,s.start,[range(2,9)]).map(e=>({...e,color:s.color,note:s.note})));
  assert.equal(rendered.map(s=>s.text).join(''),text);
  assert.equal(JSON.stringify(annotations),before);
  assert.ok(rendered.some(s=>s.evidence===0&&s.color==='green'&&s.note?.id==='n'));
  assert.ok(rendered.some(s=>s.evidence===undefined));
});
test('offset segments and a fourth overlapping mark do not extend evidence',()=>{
  const result=evidenceSegments('fghij',5,[range(3,8),range(6,7),range(7,9),range(5,6)]);
  assert.equal(result.map(s=>s.text).join(''),'fghij');
  assert.equal(result.at(-1).text,'j');assert.equal(result.at(-1).evidence,undefined);
});
test('inline review prompt retains actual sentence context instead of OCR Gap labels',()=>{
  const group={heading:'Summary',body:'Old OCR',questions:[{number:30,text:'Gap 30'},{number:31,text:'Gap 31'}],layout:{kind:'flow',blocks:[{tag:'p',content:['He improved ',{number:30},'. His printing increased ',{number:31},' of banknotes.']} ]}};
  assert.equal(reviewPrompt(group,31),'His printing increased [31] ______ of banknotes.');
  assert.equal(reviewPrompt({...group,layout:{kind:'table',rows:[{cells:[{content:['Section']},{content:['Store ',{number:31},' safely']}]}]}},31),'Section · Store [31] ______ safely');
});
