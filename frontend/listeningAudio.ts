import type {Attempt,AudioAsset,PlayerState} from './types';

export const clockText=(seconds:number)=>{
  const s=Number.isFinite(seconds)?Math.max(0,Math.ceil(seconds)):0;
  return (s>=3600?Math.floor(s/3600)+':':'')+String(Math.floor(s/60)%60).padStart(2,'0')+':'+String(s%60).padStart(2,'0');
};
export function audioBounds(asset:AudioAsset){return {start:asset.start??0,end:asset.end??asset.duration};}
export function clampPosition(asset:AudioAsset,position:number){
  const {start,end}=audioBounds(asset);
  return Number.isFinite(position)?Math.max(start,Math.min(end,position)):start;
}
export function listeningRemaining(a:Attempt,position=a.player?.position||0){
  const p=a.player!;
  if(p.phase==='check')return p.reviewRemaining;
  if(p.phase==='finished')return 0;
  return 120+a.test.passages.filter(u=>u.number>=p.part).reduce((sum,u)=>{
    const {start,end}=audioBounds(u.audio!);
    return sum+end-(u.number===p.part?clampPosition(u.audio!,position):start);
  },0);
}

/** Force browsers with an old MIME response cached to request the corrected delivery. */
export const audioSource=(url:string)=>url+(url.includes('?')?'&':'?')+'delivery=2';

export function acceptsPlayback(current:Attempt,remote:Attempt){
  if(current.id!==remote.id)return false;
  if(current.status==='graded'&&remote.status!=='graded')return false;
  if(current.status==='submitted'&&!['submitted','graded'].includes(remote.status))return false;
  return (remote.player?.sequence??0)>=(current.player?.sequence??0);
}

export function restorePosition(asset:AudioAsset,server:PlayerState,draft:unknown,strict:boolean,baselineSequence:number){
  const position=clampPosition(asset,server.position);
  if(!draft||typeof draft!=='object')return position;
  const d=draft as Partial<PlayerState>;
  if(d.part!==server.part||typeof d.position!=='number'||!Number.isFinite(d.position)||
      typeof d.sequence!=='number'||d.sequence<baselineSequence)return position;
  const local=clampPosition(asset,d.position);
  return strict?Math.max(position,Math.min(position+3,local)):local;
}

/** Network commands must finish in order; one rejected request cannot block recovery. */
export class PlayerCommandQueue {
  private tail:Promise<unknown>=Promise.resolve();
  pending=0;
  run<T>(task:()=>Promise<T>):Promise<T>{
    this.pending++;
    const result=this.tail.then(task).finally(()=>{this.pending--;});
    this.tail=result.catch(()=>{});
    return result;
  }
}

export function audioFailureMessage(code?:number){
  if(code===2)return 'Không tải được audio từ dịch vụ local. Kiểm tra app còn chạy rồi bấm Retry audio.';
  if(code===3)return 'Trình duyệt không giải mã được audio. Bấm Retry audio để tải lại file.';
  if(code===4)return 'Không mở được file audio hoặc định dạng không được hỗ trợ. Bấm Retry audio; nếu vẫn lỗi, chạy CHAN_DOAN.cmd.';
  return 'Audio bị gián đoạn. Vị trí đã được giữ; bấm Retry audio rồi Resume để tiếp tục.';
}
