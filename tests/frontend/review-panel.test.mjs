import {test,before,after} from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createServer} from 'vite';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';

let server,panel,annotated,source,pack;
before(async()=>{
  server=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',optimizeDeps:{noDiscovery:true,include:[],entries:[]}});
  ({ReadingReviewPanel:panel}=await server.ssrLoadModule('/ReadingReview.tsx'));
  ({Annotated:annotated}=await server.ssrLoadModule('/Annotated.tsx'));
  source=JSON.parse(await readFile('library/tests/cam13-test4.json','utf8'));
  pack=JSON.parse(await readFile('library/explanations/cam13-test4.json','utf8'));
});
after(async()=>{await server?.close();});
const noop=()=>{},render=(component,props)=>renderToStaticMarkup(createElement(component,props));
const attempt=()=>({test:source,status:'graded',skill:'reading',result:{score:0,total:1,rows:[{number:31,passage:3,type:'matching',answer:'D',accepted:['B'],status:'incorrect'}]}});

test('review shows real inline context, selected/correct labels, rationale and expandable distractors',()=>{
  const data={available:true,version:pack.version,entries:{31:{...pack.entries['31'],answerFeedback:pack.entries['31'].optionExplanations.D}}};
  const html=render(panel,{attempt:attempt(),data,error:'',number:31,onQuestion:noop,onShowQuestion:noop,onEvidence:noop,onSummary:noop,onRetry:noop});
  assert.match(html,/D\. profits/);assert.match(html,/B\. security/);
  assert.ok(html.includes('unforgeable banknotes'));
  assert.ok(html.includes('[31] ______'));assert.ok(!html.includes('Gap 31'));
  assert.match(html,/<details><summary>Phân tích thêm<\/summary>/);
  assert.match(html,/Đến đoạn này/);
  assert.match(html,/Xem câu 31 trong bố cục đề/);
  assert.equal((html.match(/<input/g)||[]).length,0);
});

test('missing or failed review retains locked answer comparison and offers an explicit retry',()=>{
  const props={attempt:attempt(),number:31,onQuestion:noop,onShowQuestion:noop,onEvidence:noop,onSummary:noop,onRetry:noop};
  const missing=render(panel,{...props,data:{available:false,message:'Chưa có lời giải phù hợp.',entries:{}},error:''});
  assert.ok(missing.includes('Chưa có lời giải phù hợp.'));assert.ok(missing.includes('B. security'));
  const failed=render(panel,{...props,data:null,error:'Mất kết nối local'});
  assert.match(failed,/role="alert"/);assert.ok(failed.includes('Tải lại lời giải'));
});

test('source-key conflict is explicitly distinguished from a verified wrong answer',async()=>{
  const test=JSON.parse(await readFile('library/tests/cam20-test2.json','utf8'));
  const pack=JSON.parse(await readFile('library/explanations/cam20-test2.json','utf8'));
  const a={test,status:'graded',skill:'reading',result:{score:0,total:1,rows:[{number:30,passage:3,type:'ynng',answer:'NO',accepted:['NOT GIVEN'],status:'incorrect'}]}};
  const html=render(panel,{attempt:a,data:{available:true,entries:{30:{...pack.entries['30'],answerFeedback:pack.entries['30'].sourceWarning}}},error:'',number:30,onQuestion:noop,onShowQuestion:noop,onEvidence:noop,onSummary:noop,onRetry:noop});
  assert.ok(html.includes('Cần đối chiếu khóa nguồn'));
  assert.ok(html.includes('Đáp án theo khóa đã lưu'));
  assert.ok(!html.includes('Vì sao đáp án của bạn chưa đúng?'));
  assert.ok(!html.includes('Thông tin còn thiếu:'));
});

test('source evidence and a personal note/highlight coexist without changing text or annotations',()=>{
  const evidence=pack.entries['31'].evidence[0],par=source.passages[2].paragraphs.find(p=>p.id===evidence.paragraphId);
  const start=par.text.indexOf('unforgeable banknotes'),end=start+'unforgeable banknotes'.length;
  const annotations=[{id:'h',kind:'highlight',anchor:par.id,start,end,text:par.text.slice(start,end),color:'green'},{id:'n',kind:'note',anchor:par.id,start,end,text:par.text.slice(start,end),note:'Keep my note'}];
  const before=JSON.stringify(annotations);
  const html=render(annotated,{id:par.id,text:par.text,annotations,onEdit:noop,evidence:[evidence]});
  assert.ok(html.includes('review-evidence'));assert.ok(html.includes('highlight-color-green'));assert.ok(html.includes('note-anchor'));
  assert.equal(JSON.stringify(annotations),before);
  const withoutReview=render(annotated,{id:par.id,text:par.text,annotations,onEdit:noop});
  assert.ok(!withoutReview.includes('review-evidence'));assert.ok(withoutReview.includes('note-anchor'));
});
