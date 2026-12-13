import {test,before,after} from 'node:test';
import assert from 'node:assert/strict';
import {createServer} from 'vite';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {readFile,readdir} from 'node:fs/promises';

let server,layouts,player,table,matching,transcript;
before(async()=>{
 server=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',optimizeDeps:{noDiscovery:true,include:[],entries:[]}});
 layouts=await server.ssrLoadModule('/ListeningLayouts.tsx');player=await server.ssrLoadModule('/ListeningPlayer.tsx');
 table=await server.ssrLoadModule('/QuestionLayouts.tsx');matching=await server.ssrLoadModule('/ListeningMatching.tsx');
 transcript=await server.ssrLoadModule('/ListeningTranscript.tsx');
});
after(async()=>{await server?.close();});
const noop=()=>{};
const props=g=>({group:g,attempt:{answers:{1:'first'},answerParts:{},annotations:[],flags:[]},editable:true,results:{},onAnswer:noop,onAnswerPart:noop,onFlag:noop,onFocus:noop,onAnnotation:noop});
const render=(c,p)=>renderToStaticMarkup(createElement(c,p));

test('Listening timeline respects trimmed audio boundaries and final checking time',()=>{
 const a={player:{part:2,position:5,phase:'audio',reviewRemaining:120},test:{passages:[1,2,3,4].map(number=>({number,audio:{duration:100,start:3,end:13}}))}};
 assert.equal(player.listeningRemaining(a),148);
 assert.equal(player.listeningRemaining({...a,player:{...a.player,phase:'check',reviewRemaining:17}}),17);
 assert.equal(player.clockText(0),'00:00');assert.equal(player.clockText(3601),'1:00:01');
});

test('Flow completion places editable inputs inside text, and locks them after submission',()=>{
 const g={id:'g',heading:'Questions 1–2',questions:[{number:1},{number:2}],layout:{kind:'flow',blocks:[{tag:'h3',content:['Form']},{tag:'p',content:['Name ',{number:1},' address ',{number:2}]}]}};
 const p=props(g);let html=render(layouts.ExtendedLayout,p);
 assert.equal((html.match(/<input/g)||[]).length,2);assert.match(html,/value="first"/);
 assert.equal(html.includes('answer-feedback correct'),false);assert.equal(html.includes('<img'),false);
 p.editable=false;p.results={1:{status:'correct',accepted:['first']}};
 html=render(layouts.ExtendedLayout,p);assert.equal((html.match(/<input[^>]*disabled/g)||[]).length,2);assert.match(html,/answer-feedback correct/);
});

test('Diagram labels are positioned in the diagram and retain answer numbers',()=>{
 const p=props({id:'map',heading:'Map',questions:[{number:1}],layout:{kind:'diagram',image:{url:'/library-assets/map.webp',page:1},labels:[{number:1,x:.3,y:.4,width:.2}]}});
 const html=render(layouts.ExtendedLayout,p);
 assert.match(html,/left:30%;top:40%;width:20%/);assert.match(html,/aria-label="Answer 1"/);assert.match(html,/map.webp/);
});

test('Start screen distinguishes simulation, full practice and Part practice',()=>{
 const html=render(player.ListeningStartModal,{test:{book:20,test:1,passages:[]},onClose:noop,onStart:noop});
 for(const label of ['Thi sát thật','Luyện cả đề','Luyện từng Part','nghe một lần','2 phút'])assert.ok(html.includes(label),label);
});

test('review audio remains playable even when the attempt was submitted before starting',()=>{
 const attempt={id:'review',status:'graded',mode:'exam',player:{phase:'ready',part:1,position:3,rate:1,sequence:0,loopA:null,loopB:null},test:{passages:[{number:1,title:'Part 1',audio:{url:'/library-audio/a.mp3',start:3,end:13,duration:13}}]}};
 const html=render(player.ListeningPlayer,{attempt,displayPart:1,receive:noop,flush:async()=>{},error:noop,onClock:noop,onTranscript:noop,onPlayingPart:noop});
 assert.match(html,/data-audio-resume/);assert.match(html,/aria-label="Play audio"/);
 assert.match(html,/delivery=2/);assert.match(html,/Playback speed/);assert.match(html,/Transcript/);
 assert.ok(!html.includes('class="audio-ready"'));
});

test('Transcript shows the first missed answer, its evidence and Vietnamese explanations',async()=>{
 const name='cam21-listening-test1.json';
 const [test,snapshot,study]=await Promise.all(['tests','transcripts','review'].map(async folder=>
  JSON.parse(await readFile(`library/listening/${folder}/${name}`,'utf8'))));
 const attempt={result:{rows:[
  {number:1,passage:1,status:'correct',answer:'10',accepted:['10','ten']},
  {number:2,passage:1,status:'incorrect',answer:'tides',accepted:['weather']},
 ]}};
 const p={attempt,part:test.parts[0],visibleParts:test.parts,changePart:noop,player:'Local audio'};
 const html=render(transcript.ListeningTranscript,{...p,transcript:{...snapshot,study}});
 assert.match(html,/Câu 2 · Dẫn chứng/);
 assert.match(html,/<mark>the weather, which is obviously really important<\/mark>/);
 assert.match(html,/Vì sao đúng\?/);
 assert.match(html,/thủy triều/);
 assert.match(html,/tides/);
 assert.match(html,/Đến đoạn được đánh dấu/);
 const old=render(transcript.ListeningTranscript,{...p,transcript:snapshot});
 assert.match(old,/Oyster Bay Sailing Club/);
 assert.doesNotMatch(old,/Vì sao đúng\?/);
 assert.match(old,/Dịch vụ đang chạy chưa trả dữ liệu dẫn chứng/);
 const mismatch=render(transcript.ListeningTranscript,{...p,transcript:{...snapshot,studyIssue:'question-version'}});
 assert.match(mismatch,/Bộ dẫn chứng dùng phiên bản câu hỏi hoặc khóa đáp án khác lượt làm này/);
 assert.doesNotMatch(mismatch,/Câu này chưa có đoạn dẫn chứng được xác định/);
});

test('all local Listening completions and diagrams render their numbered controls, with no grading feedback',async()=>{
 let count=0;
 for(const file of await readdir('library/listening/tests')){
  const test=JSON.parse(await readFile('library/listening/tests/'+file,'utf8'));
  for(const part of test.parts)for(const g of part.groups){
   if(!g.layout&&g.type!=='matching')continue;
   const component=g.layout?.kind==='table'?table.InteractiveTable:g.layout?layouts.ExtendedLayout:matching.ListeningMatching;
   const html=render(component,props(g));
   const numbers=[...new Set([...html.matchAll(/(?:<input|<select)[^>]+aria-label="Answer (\d+)/g)].map(m=>+m[1]))].sort((a,b)=>a-b);
   assert.deepEqual(numbers,g.questions.map(q=>q.number),g.id);
   assert.equal(html.includes('answer-feedback correct'),false,g.id);
   const locked=render(component,{...props(g),editable:false});
   assert.equal((locked.match(/<(?:input|select)[^>]*disabled/g)||[]).length,(html.match(/<(?:input|select)/g)||[]).length,g.id);
   count++;
  }
 }
 assert.equal(count,144);
});
