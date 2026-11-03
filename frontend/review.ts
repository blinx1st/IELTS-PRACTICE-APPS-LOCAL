import type {ReviewEvidence,Group} from './types';

export function reviewPrompt(group:Group,number:number){
  const layout=group.layout;
  const plain=(content:(string|{number:number;part?:number})[])=>content.map(x=>typeof x==='string'?x:`[${x.number}${x.part===undefined?'':'.'+(x.part+1)}] ______`).join('');
  if(layout?.kind==='flow'){
    const blocks=layout.blocks.filter(b=>b.content.some(x=>typeof x!=='string'&&x.number===number));
    if(blocks.length){
      const text=blocks.map(b=>plain(b.content)).join('\n');
      return text.split(/(?<=[.!?])\s+(?=[A-Z‘“])/).filter(sentence=>sentence.includes('['+number+']')||sentence.includes('['+number+'.')).join(' ')||text;
    }
  }
  if(layout?.kind==='table'){
    const rows=layout.rows.filter(r=>r.cells.some(c=>c.content.some(x=>typeof x!=='string'&&x.number===number)));
    if(rows.length)return rows.map(r=>r.cells.map(c=>plain(c.content)).join(' · ')).join('\n');
  }
  return group.questions.find(q=>q.number===number)?.text||group.body||group.heading;
}

/** Intersect review ranges with a rendered annotation segment; offsets stay UTF-16. */
export function evidenceSegments(text:string,start:number,evidence:ReviewEvidence[]){
  const end=start+text.length;
  const relevant=evidence.map((e,index)=>({...e,index})).filter(e=>e.start<end&&e.end>start);
  const points=[...new Set([start,end,...relevant.flatMap(e=>[Math.max(start,e.start),Math.min(end,e.end)])])].sort((a,b)=>a-b);
  return points.slice(0,-1).map((point,i)=>({start:point,text:text.slice(point-start,points[i+1]-start),evidence:relevant.find(e=>e.start<=point&&e.end>=points[i+1])?.index}));
}
