import {useEffect,useRef,useState,type ReactNode} from 'react';
import {ArrowDownToLine,Check,Languages} from 'lucide-react';
import type {Attempt,ListeningTranscript as TranscriptData,Passage} from './types';
import {reviewPrompt} from './review';
import './listening-transcript.css';

type Props = {
  attempt:Attempt;
  transcript:TranscriptData;
  part:Passage;
  visibleParts:Passage[];
  changePart:(part:number)=>void;
  player:ReactNode;
};

function emphasize(text:string,keywords:string[]){
  if(!keywords.length)return text;
  const pattern=[...keywords].sort((a,b)=>b.length-a.length).map(word=>word.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join('|');
  const matches=RegExp(`(?<![\\p{L}\\p{N}])(${pattern})(?![\\p{L}\\p{N}])`,'giu');
  return text.split(matches).map((piece,i)=>i%2?<mark key={i}>{piece}</mark>:piece);
}

export function ListeningTranscript({attempt,transcript,part,visibleParts,changePart,player}:Props){
  const rows=attempt.result?.rows.filter(row=>row.passage===part.number)??[];
  const [selected,setSelected]=useState<number|null>(null);
  const [language,setLanguage]=useState<'both'|'en'|'vi'>('both');
  const pane=useRef<HTMLDivElement>(null);
  const row=rows.find(r=>r.number===selected)??rows.find(r=>r.status!=='correct')??rows[0];
  const group=part.groups.find(g=>g.questions.some(q=>q.number===row?.number));
  const question=group?.questions.find(q=>q.number===row?.number);
  const options=question?.options?.length?question.options:group?.options??[];
  const label=(value:string)=>{const option=options.find(o=>o.value===value);return option?.label&&option.label!==value?`${value}. ${option.label}`:value;};
  const entry=row&&transcript.study?.entries[row.number];
  const segments=transcript.study?.parts[part.number];
  const evidence=entry?.evidence??[];
  const hasSource=entry?.kind==='referenced';
  const meaningList=entry?.meanings.filter(({en,vi})=>vi&&en.toLowerCase()!==vi.toLowerCase())??[];
  const glossary=entry?.glossary??[];
  const meanings=[...glossary,...meaningList.filter(({en})=>!glossary.some(word=>word.en.toLowerCase()===en.toLowerCase()))];

  function goToLine(index:number){
    const container=pane.current;
    const target=container?.querySelector<HTMLElement>(`[data-transcript-line="${index}"]`);
    if(container&&target){
      const offset=target.getBoundingClientRect().top-container.getBoundingClientRect().top;
      container.scrollTo({top:container.scrollTop+offset-12,behavior:'auto'});
    }
  }

  useEffect(()=>{
    if(evidence.length&&segments)goToLine(evidence[0]);
    else pane.current?.scrollTo({top:0});
  },[part.number,row?.number,entry,segments]);

  const notice=transcript.provenance?.transcriptNotice||(
    transcript.provenance?.reconstructedFromProvidedAudio?.parts.includes(part.number)
      ?'Một phần transcript được khôi phục từ audio và có thể khác bản in.' : '');
  const messages={
    'transcript-version':'Bản chép của lượt làm này khác bản dùng để đánh dấu dẫn chứng.',
    'question-version':'Bộ dẫn chứng dùng phiên bản câu hỏi hoặc khóa đáp án khác lượt làm này.',
    unavailable:'App chưa tải được dữ liệu dẫn chứng của đề này.',
  };
  const studyNotice=transcript.studyIssue?messages[transcript.studyIssue]:!transcript.study
    ?'Dịch vụ đang chạy chưa trả dữ liệu dẫn chứng. Hãy dừng rồi mở lại app để nạp bản cập nhật.'
    :'';

  return <div className="listening-study">
    <div className="transcript-player">{player}</div>
    <div className="listening-study-toolbar">
      <nav aria-label="Phần bài nghe" className="transcript-parts">
        {visibleParts.map(unit=><button key={unit.number} className={unit.number===part.number?'selected':''} aria-pressed={unit.number===part.number} onClick={()=>{setSelected(null);changePart(unit.number);}}>Part {unit.number}</button>)}
      </nav>
      {segments&&<label className="transcript-language"><Languages size={16}/><span className="sr-only">Ngôn ngữ transcript</span><select value={language} onChange={e=>setLanguage(e.target.value as typeof language)}><option value="both">Anh – Việt</option><option value="en">Tiếng Anh</option><option value="vi">Tiếng Việt</option></select></label>}
    </div>
    <nav className="transcript-question-nav" aria-label="Chọn câu để chữa">
      {rows.map(r=><button key={r.number} className={r.status} aria-pressed={r.number===row?.number} aria-label={`Câu ${r.number}, ${r.status==='correct'?'đúng':r.status==='blank'?'bỏ trống':'sai'}`} onClick={()=>{setSelected(r.number);if(r.number===row?.number&&evidence.length)goToLine(evidence[0]);}}>{r.number}</button>)}
    </nav>
    {studyNotice&&<p className="info-box" role="status">{studyNotice}</p>}
    <div className="listening-study-grid">
      <div ref={pane} className="transcript-lines" tabIndex={0} aria-label="Lời thoại bài nghe">
        {notice&&<p className="info-box">{notice}</p>}
        {segments?segments.map((segment,index)=>{
          const focus=evidence.includes(index);
          return <div key={index} data-transcript-line={index} className={'transcript-line'+(focus?' evidence':'')}>
            {focus&&<span className="transcript-evidence-label">Câu {row?.number} · {entry?.kind==='explained'?'Dẫn chứng':hasSource?'Đoạn đối chiếu':'Đoạn gợi ý'}</span>}
            {language!=='vi'&&<p lang="en">{focus?emphasize(segment.en,entry?.keywords??[]):segment.en}</p>}
            {language!=='en'&&<p lang="vi" className="transcript-translation">{segment.vi||'Chưa có bản dịch cho đoạn này.'}</p>}
          </div>;
        }):<div className="transcript-text">{transcript.parts[part.number]||'Transcript chưa có cho Part này.'}</div>}
      </div>
      {row&&group&&<aside className="transcript-explanation" aria-label={`Chữa câu ${row.number}`}>
        <h3>Câu {row.number}{row.groupNumbers&&<small> · Nhóm {row.groupNumbers.join('–')}</small>}</h3>
        <p className="transcript-question-text" lang="en">{reviewPrompt(group,row.number)}</p>
        <dl className="transcript-answers">
          <div><dt>Bạn trả lời</dt><dd>{row.answer?label(row.answer):'Bỏ trống'}</dd></div>
          <div><dt><Check size={14}/> Đáp án {row.groupNumbers?'của nhóm':'chấp nhận'}</dt><dd>{row.accepted.map(label).join(row.groupNumbers?' · ':' / ')}</dd></div>
        </dl>
        {entry?.note&&<section><h4>{entry.kind==='explained'?'Vì sao đúng?':'Cách nhận ra đáp án'}</h4><p>{entry.note}</p></section>}
        {!!entry?.keywords?.length&&<section><h4>{entry.kind==='explained'||hasSource?'Từ khóa trong lời thoại':'Từ khớp trong lời thoại'}</h4><div className="transcript-keywords">{entry.keywords.map(word=><span key={word} lang="en">{word}</span>)}</div></section>}
        {!!evidence.length&&<div className="transcript-jumps">{evidence.map((index,i)=><button key={index} onClick={()=>goToLine(index)}><ArrowDownToLine size={13}/> Đến đoạn {evidence.length>1?i+1:'được đánh dấu'}</button>)}</div>}
        {!studyNotice&&!entry?.note&&<p className="muted">{entry?.kind==='exact'?'Đoạn đánh dấu chứa từ hoặc số trùng đáp án. Hãy đọc cả lượt thoại để đối chiếu ngữ cảnh.':entry?.kind==='suggested'?'Đoạn gợi ý dựa trên từ trùng với lựa chọn đúng. Đối chiếu ngữ cảnh trước khi kết luận.':'Câu này chưa có đoạn dẫn chứng được xác định.'}</p>}
        {!!meanings.length&&<section><h4>Nghĩa tiếng Việt</h4><dl className="transcript-meanings">{meanings.map(({en,vi})=><div key={en}><dt lang="en">{en}</dt><dd>{vi}</dd></div>)}</dl></section>}
        {entry?.reference&&<a className="transcript-reference" href={entry.reference} target="_blank" rel="noreferrer">Nguồn đối chiếu (mở trang web)</a>}
      </aside>}
    </div>
    {segments&&<p className="transcript-study-notice">Bản dịch tự động để tham khảo. Giữ nguyên đáp án tiếng Anh khi làm bài.</p>}
  </div>;
}
