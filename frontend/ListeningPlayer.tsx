import {useState} from 'react';
import {Headphones} from 'lucide-react';
import {post} from './api';
import type {Attempt,TestCard} from './types';
import {Modal} from './Dialog';
import {StartOrientation} from './ExamSupport';

export function ListeningStartModal({test,onClose,onStart,onFamiliarise}:{test:TestCard;onClose:()=>void;onStart:(a:Attempt)=>void;onFamiliarise?:()=>void}){
  const [mode,setMode]=useState('exam'),[part,setPart]=useState(1),[busy,setBusy]=useState(false),[error,setError]=useState('');
  return <Modal title={`Cambridge ${test.book} · Test ${test.test}`} onClose={onClose} wide><div className="listening-start"><p className="muted">Chọn cách luyện Listening hôm nay. Audio chỉ chạy sau bước kiểm tra âm thanh.</p>{onFamiliarise&&<StartOrientation onOpen={onFamiliarise}/>}<div className="mode-options">{[{id:'exam',name:'Thi sát thật',text:'40 câu · nghe một lần · 1×'},{id:'full',name:'Luyện cả đề',text:'40 câu · audio tự do'},{id:'part',name:'Luyện từng Part',text:'10 câu · audio tự do'}].map(m=><button key={m.id} className={'mode '+(mode===m.id?'selected':'')} aria-pressed={mode===m.id} onClick={()=>setMode(m.id)}><Headphones/><strong>{m.name}</strong><small>{m.text}</small></button>)}</div>{mode==='part'&&<label className="practice-select">Chọn Part<select value={part} onChange={e=>setPart(+e.target.value)}>{test.passages.map(p=><option key={p.number} value={p.number}>Part {p.number} · {p.title}</option>)}</select></label>}<div className="info-box">{mode==='exam'?'Không tua hoặc dừng thủ công. Sau 4 Parts có 2 phút kiểm tra đáp án. Nếu có sự cố, app giữ vị trí và ghi nhận bài bị gián đoạn.':'Không giới hạn thời gian. Có Pause, chỉnh tốc độ 0,5–2×, tua và lặp đoạn A–B. Transcript mở sau khi chấm.'}</div>{error&&<p role="alert">{error}</p>}<div className="modal-actions"><button className="button secondary" disabled={busy} onClick={onClose}>Quay lại</button><button className="button" disabled={busy} onClick={()=>{setBusy(true);void post<Attempt>('/attempts',{testId:test.id,skill:'listening',mode:mode==='exam'?'exam':'practice',part:mode==='part'?part:null}).then(onStart).catch(e=>{setError(e.message);setBusy(false);});}}>{busy?'Đang mở…':'Mở bài Listening'}</button></div></div></Modal>;
}

export {clockText,listeningRemaining} from './listeningAudio';
export {ListeningPlayer} from './ListeningPlayback';
