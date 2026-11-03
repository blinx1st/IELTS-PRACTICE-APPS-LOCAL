import {useEffect,useState} from 'react';
import type {Attempt,ReadingReview as ReviewData,ReviewEvidence} from './types';
import {reviewPrompt} from './review';

export function ReadingReviewPanel({attempt:a,data,error,number,onQuestion,onShowQuestion,onEvidence,onSummary,onRetry}:{attempt:Attempt;data:ReviewData|null;error:string;number:number;onQuestion:(n:number)=>void;onShowQuestion:()=>void;onEvidence:(e:ReviewEvidence)=>void;onSummary:()=>void;onRetry:()=>void}){
  const rows=a.result!.rows,row=rows.find(r=>r.number===number)||rows[0];
  const [filter,setFilter]=useState<'needs'|'all'>(rows.some(r=>r.status!=='correct')?'needs':'all');
  useEffect(()=>{if(row.status==='correct')setFilter('all');},[number]);
  const visible=rows.filter(r=>filter==='all'||r.status!=='correct'),index=visible.findIndex(r=>r.number===row.number);
  const passage=a.test.passages.find(p=>p.number===row.passage)!,group=passage.groups.find(g=>g.questions.some(q=>q.number===row.number))!,question=group.questions.find(q=>q.number===row.number)!;
  const entry=data?.entries[row.number],options=question.options||group.options||(group.type==='tfng'?['TRUE','FALSE','NOT GIVEN'].map(value=>({value,label:value})):group.type==='ynng'?['YES','NO','NOT GIVEN'].map(value=>({value,label:value})):[]);
  const label=(value:string)=>{const option=options.find(o=>o.value===value);return option&&option.value!==option.label?`${value}. ${option.label}`:value||'Bỏ trống';};
  return <div className="reading-review" aria-label="Chữa bài Reading">
    <div className="review-summary"><strong>{a.result!.score}/{a.result!.total} câu đúng</strong><button onClick={onSummary} className="text-button">Tổng kết điểm</button></div>
    <div className="review-controls"><label>Lọc câu<select aria-label="Lọc câu chữa bài" value={filter} onChange={e=>{const next=e.target.value as 'needs'|'all';setFilter(next);if(next==='needs'&&row.status==='correct'){const target=rows.find(r=>r.status!=='correct');if(target)onQuestion(target.number);}}}><option value="needs">Cần ôn — sai và bỏ trống</option><option value="all">Tất cả</option></select></label><div className="review-step"><button aria-label="Câu chữa trước" disabled={index<=0} onClick={()=>onQuestion(visible[index-1].number)}>←</button><span>{index>=0?index+1:0}/{visible.length}</span><button aria-label="Câu chữa sau" disabled={index<0||index>=visible.length-1} onClick={()=>onQuestion(visible[index+1].number)}>→</button></div></div>
    {!visible.length&&<p>Không có câu sai hoặc bỏ trống. Chọn “Tất cả” để ôn lại đáp án đúng.</p>}
    {visible.length>0&&<article key={row.number} className="review-card">
      <div className="review-question-title"><h2>Câu {row.number}{row.groupNumbers&&<small> · Nhóm {row.groupNumbers.join('–')}</small>}</h2><span className={'answer-status '+(entry?.sourceWarning?'source-conflict':row.status)}>{entry?.sourceWarning?'Cần đối chiếu':row.status==='correct'?'Đúng':row.status==='blank'?'Bỏ trống':'Sai'}</span></div>
      <p className="review-prompt">{reviewPrompt(group,row.number)}</p><details className="review-question-instructions"><summary>Yêu cầu đề bài</summary><p className="review-instructions">{group.instructions}</p></details>
      <button className="text-button" onClick={onShowQuestion}>Xem câu {row.number} trong bố cục đề ↗</button>
      {entry?.sourceWarning&&<p className="review-source-warning" role="note"><strong>Cần đối chiếu khóa nguồn</strong><br/>{entry.sourceWarning}</p>}
      <dl className="review-answers"><div><dt>Bạn đã trả lời</dt><dd>{label(row.answer)}</dd></div><div><dt>{entry?.sourceWarning?'Đáp án theo khóa đã lưu':'Đáp án chấp nhận'}</dt><dd>{row.accepted.map(label).join(' / ')}</dd></div></dl>
      {error?<div role="alert"><p>{error}</p><button onClick={onRetry}>Tải lại lời giải</button></div>:!data?<p role="status">Đang mở lời giải…</p>:!entry?<p role="status">{data.message||'Chưa có lời giải phù hợp.'}</p>:<>
        <section><h3>{entry.sourceWarning?'Đối chiếu bài đọc và khóa':'Vì sao chọn đáp án này?'}</h3><p>{entry.explanation}</p>{entry.missingInformation&&!entry.sourceWarning&&<p><strong>Thông tin còn thiếu: </strong>{entry.missingInformation}</p>}</section>
        <section><h3>{entry.sourceWarning||row.status==='correct'?'Đối chiếu bài làm':row.status==='blank'?'Câu bạn bỏ trống':'Vì sao đáp án của bạn chưa đúng?'}</h3><p>{entry.answerFeedback}</p>{entry.multiFeedback&&<div className="review-multi"><p>Nhóm chọn nhiều: không xét thứ tự; mỗi lựa chọn chỉ tính một lần.</p><p>Đúng: {entry.multiFeedback.correct.map(label).join('; ')||'—'}</p><p>Còn thiếu: {entry.multiFeedback.missing.map(label).join('; ')||'—'}</p>{entry.multiFeedback.incorrect.length>0&&<p>Không phù hợp: {entry.multiFeedback.incorrect.map(label).join('; ')}</p>}</div>}</section>
        <section><h3>{entry.sourceWarning?'Dẫn chứng cần đối chiếu':entry.missingInformation?'Ngữ cảnh liên quan':'Dẫn chứng trong bài đọc'}</h3>{entry.evidence.map((e,i)=>{const par=passage.paragraphs.find(p=>p.id===e.paragraphId),words=e.quote.split(/\s+/),quote=words.length>65?words.slice(0,65).join(' ')+'…':e.quote;return <button key={i} className="review-quote" onClick={()=>onEvidence(e)}><span>Passage {passage.number} · {par?.label?'Đoạn '+par.label:'Đoạn '+(passage.paragraphs.findIndex(p=>p.id===e.paragraphId)+1)}{e.kind==='context'?' · Ngữ cảnh':''}</span><q>{quote}</q><small>{words.length>65?'Xem đầy đủ trong bài đọc':'Đến đoạn này'} ↗</small></button>;})}{entry.evidence.length===0&&<p>Bài đọc không cung cấp chi tiết đủ để khẳng định hoặc phủ định nhận định này.</p>}</section>
        {(entry.paraphrases.length>0||options.length>0)&&<details><summary>Phân tích thêm</summary>{entry.paraphrases.length>0&&<><h3>Cách diễn đạt tương đương</h3><dl className="review-paraphrases">{entry.paraphrases.map((pair,i)=><div key={i}><dt>{pair.question}</dt><dd>{pair.passage}</dd></div>)}</dl></>}{options.length>0&&<><h3>Đối chiếu các lựa chọn</h3>{options.map(o=><p key={o.value}><strong>{label(o.value)}</strong><br/>{entry.optionExplanations[o.value]}</p>)}</>}</details>}
      </>}
      <small className="review-provenance">Lời giải do ứng dụng biên soạn · {data?.version||'Offline'}</small>
    </article>}
  </div>;
}
