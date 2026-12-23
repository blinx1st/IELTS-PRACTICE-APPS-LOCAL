import {useCallback,useEffect,useRef,useState} from 'react';
import {Play,Pause,RotateCcw,Volume2,FileText,Headphones,SkipBack,SkipForward,LoaderCircle,RefreshCw,ArrowRight} from 'lucide-react';
import {api,ApiError} from './api';
import type {Attempt,PlayerState} from './types';
import {Modal} from './Dialog';
import {acceptsPlayback,audioBounds,audioFailureMessage,audioSource,clampPosition,clockText,listeningRemaining,PlayerCommandQueue,restorePosition} from './listeningAudio';
import './listening-player.css';

type Props={attempt:Attempt;displayPart:number;receive:(a:Attempt)=>void;flush:()=>Promise<void>;error:(s:string)=>void;onClock:(s:number)=>void;onTranscript?:()=>void;onPlayingPart:(part:number)=>void};
type Command=Record<string,unknown>;

async function playerRequest(id:string,payload:Command){
  const abort=new AbortController(),timeout=setTimeout(()=>abort.abort(),5000);
  try{return await api<Attempt>('/attempts/'+id+'/player',{method:'POST',body:JSON.stringify(payload),signal:abort.signal});}
  finally{clearTimeout(timeout);}
}

export function ListeningPlayer(props:Props){
  const {attempt:a,displayPart}=props;
  const callbacks=useRef(props);callbacks.current=props;
  const current=useRef(a);
  if((a.player?.sequence??0)>=(current.current.player?.sequence??0)||['submitted','graded'].includes(a.status))current.current=a;
  const media=useRef<HTMLAudioElement>(null),loadedPart=useRef<number|null>(null);
  const detachedPosition=useRef<{part:number;position:number}|null>(null);
  const attachMedia=useCallback((node:HTMLAudioElement|null)=>{
    const previous=media.current;
    if(previous&&previous!==node){
      if(loadedPart.current!==null&&previous.readyState>=1)detachedPosition.current={part:loadedPart.current,position:previous.currentTime};
      previous.pause();
    }
    media.current=node;
  },[]);
  const queue=useRef(new PlayerCommandQueue()),ownedRef=useRef(false),mounted=useRef(false),transition=useRef(false),recovering=useRef(false);
  const client=useRef(crypto.randomUUID()),lastSave=useRef(Date.now()),autoplay=useRef<number|null>(null);
  const restored=useRef(false),baseline=useRef(a.player!.sequence),draftKey='reading-room:player-draft:'+a.id;
  const readDraft=()=>{try{return JSON.parse(localStorage.getItem(draftKey)||'null') as unknown;}catch{return null;}};
  const recoveryDraft=useRef<unknown>(undefined);
  if(recoveryDraft.current===undefined)recoveryDraft.current=readDraft();
  const [position,setPosition]=useState(a.player!.position),[preview,setPreview]=useState<number|null>(null);
  const [volume,setVolume]=useState(.85),[busy,setBusy]=useState(false),[owned,setOwned]=useState(false),[playing,setPlaying]=useState(false);
  const [mediaState,setMediaState]=useState<'loading'|'ready'|'error'>('loading'),[issue,setIssue]=useState(''),[confirmPractice,setConfirmPractice]=useState(false),[loadEpoch,setLoadEpoch]=useState(0);
  const localPaused=useRef(true),buffering=useRef<ReturnType<typeof setTimeout>|null>(null);
  const ended=useRef(false);
  const readonly=['submitted','graded'].includes(a.status),strict=!readonly&&a.mode==='exam';
  const activePart=readonly?displayPart:a.player!.part,unit=a.test.passages.find(u=>u.number===activePart)!;
  const asset=unit.audio!,{start,end}=audioBounds(asset),sourceKey=`${a.id}:${activePart}:${readonly?'review':'active'}:${asset.url}:${loadEpoch}`;
  // Some VOL containers require several distant range reads for metadata.
  // Give the decoder one complete local Part, even during rapid Part changes.
  const localPart=a.testId?.startsWith('vol') && /^\/library-audio\/[a-f0-9]{64}\.(mp3|m4a)$/i.test(asset.url);
  const review=useRef({rate:1,loopA:null as number|null,loopB:null as number|null}),[reviewSettings,setReviewSettings]=useState(review.current);
  const clearBuffering=()=>{if(buffering.current){clearTimeout(buffering.current);buffering.current=null;}};
  const pauseLocally=()=>{media.current?.pause();localPaused.current=true;if(mounted.current)setPlaying(false);};
  const mediaPosition=()=>{const c=current.current,m=media.current;return loadedPart.current===c.player!.part&&m?.readyState?m.currentTime:detachedPosition.current?.part===c.player!.part?detachedPosition.current.position:c.player!.position;};
  const persist=()=>{try{const c=current.current;localStorage.setItem(draftKey,JSON.stringify({...c.player,position:mediaPosition()}));}catch{/* SQLite checkpoints remain available if storage is full. */}};
  const own=(value:boolean)=>{ownedRef.current=value;if(mounted.current)setOwned(value);};
  const accept=(response:Attempt)=>{
    current.current={...current.current,player:response.player,status:response.status,mode:response.mode,part:response.part,examTiming:response.examTiming,convertedFromExam:response.convertedFromExam,serverNow:response.serverNow};
    if(mounted.current)callbacks.current.receive(response);
  };
  const send=(action:string,extra:Command={})=>{
    const c=current.current,m=media.current,origin=c.player!.part;
    const position=c.player!.phase==='audio'||c.player!.phase==='ready'?
      loadedPart.current===origin&&m&&m.readyState>=1?m.currentTime:undefined:undefined;
    const payload={action,clientId:client.current,sourcePart:action==='claim'?undefined:origin,position,...extra};
    return queue.current.run(async()=>{
      // A queued event from the old media element must never overwrite the next track.
      if(!mounted.current||current.current.player!.part!==origin||['submitted','graded'].includes(current.current.status))return current.current;
      try{
        if(recovering.current&&!['claim','interrupt','release'].includes(action)){
          accept(await playerRequest(a.id,{...payload,action:'interrupt'}));recovering.current=false;
        }
        const response=await playerRequest(a.id,payload);
        if(!acceptsPlayback(current.current,response))return current.current;
        accept(response);own(true);lastSave.current=Date.now();
        if(action==='interrupt'||action==='release')recovering.current=false;
        if(action!=='claim'&&payload.position!==undefined)try{localStorage.removeItem(draftKey);}catch{}
        if(mounted.current&&['play','claim','seek','practice'].includes(action))setIssue('');
        return response;
      }catch(e){
        pauseLocally();persist();autoplay.current=null;
        const message=(e as Error).message;
        recovering.current=!(e instanceof ApiError&&e.status===409);
        if(e instanceof ApiError&&e.status===409)own(false);
        if(mounted.current)setIssue(message+' Audio đã dừng và giữ vị trí.');
        throw e;
      }
    });
  };
  const sendRef=useRef(send);sendRef.current=send;
  const loadedRef=useRef<(m:HTMLAudioElement)=>void>(()=>{});
  const fail=(message=audioFailureMessage(media.current?.error?.code))=>{
    const position=loadedPart.current===current.current.player!.part&&Number.isFinite(media.current?.currentTime)?media.current!.currentTime:undefined;
    clearBuffering();pauseLocally();autoplay.current=null;persist();setIssue(message);setMediaState('error');loadedPart.current=null;
    const c=current.current;
    if(!['submitted','graded'].includes(c.status)&&c.player!.running)void sendRef.current('interrupt',{position}).catch(()=>{});
  };
  const failRef=useRef(fail);failRef.current=fail;

  useEffect(()=>{
    mounted.current=true;
    if(!readonly)void sendRef.current('claim',{position:undefined}).catch(()=>own(false));
    const heartbeat=setInterval(()=>{
      const c=current.current;
      if(['submitted','graded'].includes(c.status)||!ownedRef.current||queue.current.pending||transition.current||buffering.current||recovering.current)return;
      // Never checkpoint an old element while a new Part is loading.
      if(c.player!.phase==='audio'&&loadedPart.current!==c.player!.part)return;
      void (async()=>{try{if(c.player!.phase==='check'&&c.player!.reviewRemaining<4)await callbacks.current.flush();await sendRef.current('checkpoint');}catch{}})();
    },2000);
    const release=()=>{
      const c=current.current;if(['submitted','graded'].includes(c.status)||!ownedRef.current)return;
      pauseLocally();persist();
      const position=mediaPosition();
      void fetch('/api/attempts/'+a.id+'/player',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'release',clientId:client.current,sourcePart:c.player!.part,position}),keepalive:true}).catch(()=>{});
    };
    window.addEventListener('pagehide',release);
    return()=>{release();mounted.current=false;clearInterval(heartbeat);clearBuffering();media.current?.pause();window.removeEventListener('pagehide',release);};
  },[a.id]);

  useEffect(()=>{
    loadedPart.current=null;setMediaState('loading');setIssue('');setPreview(null);setPlaying(false);localPaused.current=true;
    const controller=new AbortController(), node=media.current;
    let objectUrl:string|undefined;
    if(localPart && node){
      fetch(audioSource(asset.url),{signal:controller.signal,headers:{Range:'bytes=0-'},cache:'no-store'}).then(response=>{
        if(response.status!==206 && response.status!==200)throw new Error('Missing audio');
        return response.blob();
      }).then(blob=>{
        if(controller.signal.aborted || node!==media.current)return;
        if(!blob.size)throw new Error('Empty audio');
        objectUrl=URL.createObjectURL(blob);
        node.src=objectUrl;
      }).catch(()=>{
        if(!controller.signal.aborted && node===media.current)
          failRef.current('Không tải được audio của Part này. Kiểm tra dịch vụ local rồi bấm Retry audio.');
      });
    }
    if(readonly){autoplay.current=null;review.current={...review.current,loopA:null,loopB:null};setReviewSettings({...review.current});}
    // A network/file error can otherwise leave Start permanently waiting with no explanation.
    const timeout=setTimeout(()=>{if(loadedPart.current!==activePart)failRef.current('Audio tải quá lâu. Kiểm tra dịch vụ local rồi bấm Retry audio.');},8000);
    if(media.current&&media.current.readyState>=1)loadedRef.current(media.current);
    return()=>{
      controller.abort();
      if(objectUrl){
        // Stop any outstanding decoder reads before releasing the previous Part.
        if(node?.src===objectUrl){
          node.removeAttribute('src');
          node.load();
        }
        URL.revokeObjectURL(objectUrl);
      }
      clearTimeout(timeout);clearBuffering();
    };
  },[sourceKey]);

  useEffect(()=>{
    const tick=setInterval(()=>{
      const c=current.current,p=c.player!,m=media.current;
      const isLoaded=loadedPart.current===p.part,pos=isLoaded&&m?m.currentTime:p.position;
      if(m)setPosition(m.currentTime);
      const live=p.running&&!localPaused.current&&(p.phase==='check'||!!m&&!m.paused);
      const extra=live?Math.min(2,(Date.now()-lastSave.current)/1000):0;
      callbacks.current.onClock(c.mode==='exam'?(p.phase==='check'?Math.max(0,p.reviewRemaining-extra):listeningRemaining(c,pos)):p.elapsed+extra);
      if(live)persist();
    },250);
    return()=>clearInterval(tick);
  },[a.id]);

  useEffect(()=>{
    if(!readonly&&a.mode==='practice'&&!a.part&&ownedRef.current&&displayPart!==current.current.player!.part){
      pauseLocally();autoplay.current=null;transition.current=true;setBusy(true);
      void sendRef.current('seek',{part:displayPart,position:undefined}).catch(()=>{}).finally(()=>{transition.current=false;if(mounted.current)setBusy(false);});
    }
  },[displayPart,a.mode,readonly,owned,a.player!.part]);

  const startMedia=async(m:HTMLAudioElement)=>{
    let timeout:ReturnType<typeof setTimeout>|undefined;
    try{
      await Promise.race([m.play(),new Promise<never>((_,reject)=>{timeout=setTimeout(()=>{m.pause();reject(new Error('Audio chưa phát được. Bấm Retry audio rồi Resume.'));},7000);})]);
    }finally{clearTimeout(timeout);}
    if(m!==media.current){m.pause();return;}
    localPaused.current=false;setPlaying(true);
  };
  const loaded=(m:HTMLAudioElement)=>{
    if(m!==media.current)return;
    clearBuffering();loadedPart.current=activePart;ended.current=false;m.volume=volume;m.preservesPitch=true;
    let target=readonly?start:clampPosition(asset,current.current.player!.position);
    if(!readonly&&!restored.current){restored.current=true;target=restorePosition(asset,current.current.player!,recoveryDraft.current,strict,baseline.current);}
    m.currentTime=target;m.playbackRate=readonly?review.current.rate:current.current.player!.rate;
    setPosition(target);setPreview(null);setMediaState('ready');setIssue('');
    if(autoplay.current===activePart){
      autoplay.current=null;
      void startMedia(m).then(()=>sendRef.current('play')).catch(()=>{failRef.current('Không tự phát được Part tiếp theo. Bấm Resume để tiếp tục đúng vị trí.');});
    }
  };
  loadedRef.current=loaded;

  const play=async()=>{
    const c=current.current,m=media.current;if(!m||busy)return;
    setBusy(true);setIssue('');ended.current=false;
    try{
      if(readonly){if(m.currentTime>=end-.1)m.currentTime=start;await startMedia(m);return;}
      await callbacks.current.flush();
      if(c.mode==='practice'&&m.currentTime>=end-.1)m.currentTime=start;
      if(c.player!.phase!=='check'){
        if(loadedPart.current!==c.player!.part)throw new Error('Audio chưa tải xong. Chờ hoặc bấm Retry audio.');
        await startMedia(m);
      }
      await sendRef.current('play');localPaused.current=false;
    }catch(e){pauseLocally();if(mounted.current)setIssue((e as Error).message);}
    finally{if(mounted.current)setBusy(false);}
  };
  const pause=async()=>{
    setBusy(true);pauseLocally();
    try{if(!readonly){await callbacks.current.flush();await sendRef.current('pause');}}catch{}
    finally{if(mounted.current)setBusy(false);}
  };
  const finishPart=async(m:HTMLAudioElement)=>{
    const c=current.current;
    if(m!==media.current||transition.current||!strict||c.player!.phase!=='audio'||loadedPart.current!==c.player!.part)return;
    transition.current=true;pauseLocally();
    const next=c.test.passages.find(u=>u.number>c.player!.part);
    autoplay.current=next?.number??null;
    try{
      await callbacks.current.flush();const response=await sendRef.current('next',{position:end});
      if(response.player!.phase==='audio'&&mounted.current)callbacks.current.onPlayingPart(response.player!.part);
      else{autoplay.current=null;localPaused.current=false;}
    }catch{autoplay.current=null;}finally{transition.current=false;}
  };
  const seek=async(value:number)=>{
    const m=media.current;if(!m||strict||loadedPart.current!==activePart)return;
    m.currentTime=clampPosition(asset,value);setPosition(m.currentTime);setPreview(null);
    if(m.currentTime<end-.1)ended.current=false;
    if(!readonly)try{await sendRef.current('checkpoint');}catch{}
  };
  const commitSeek=()=>{if(preview!==null)void seek(preview);};
  const finishPractice=(m:HTMLAudioElement)=>{
    if(m!==media.current||ended.current)return;
    ended.current=true;pauseLocally();
    // Natural completion stops playback, but leaves questions visible and editable.
    if(!readonly)void sendRef.current('next',{position:end}).catch(()=>{});
  };
  const update=async(values:Partial<PlayerState>&{clearLoop?:boolean})=>{
    if(strict)return;setBusy(true);
    try{
      if(readonly){review.current={...review.current,...(values.clearLoop?{loopA:null,loopB:null}:{}),...values};setReviewSettings({...review.current});}
      else await sendRef.current('checkpoint',values);
      if(media.current&&values.rate)media.current.playbackRate=values.rate;
    }catch{}finally{if(mounted.current)setBusy(false);}
  };
  const waiting=()=>{
    if(readonly||transition.current||buffering.current||!current.current.player!.running||media.current?.seeking)return;
    buffering.current=setTimeout(()=>{buffering.current=null;if(media.current&&media.current.readyState<3)failRef.current();},3000);
  };
  const retryAudio=()=>{pauseLocally();autoplay.current=null;setIssue('');setMediaState('loading');loadedPart.current=null;setLoadEpoch(n=>n+1);};
  const reconnect=()=>{setBusy(true);void sendRef.current('claim',{position:undefined}).catch(()=>{}).finally(()=>{if(mounted.current)setBusy(false);});};
  const state=a.player!,settings=readonly?reviewSettings:state,running=state.running&&!localPaused.current;
  const checking=!readonly&&state.phase==='check',disabled=busy||(!readonly&&!owned)||(mediaState!=='ready'&&!checking);
  const visiblePosition=clampPosition(asset,preview??position),canControl=!strict&&!disabled;
  const command=(task:Promise<unknown>)=>void task.catch(()=>{});
  return <div className="listening-player listening-player-v2" aria-label="Listening audio controls" aria-busy={busy}>
    <audio key={sourceKey} ref={attachMedia} src={localPart?undefined:audioSource(asset.url)} preload="auto" onLoadedMetadata={e=>loaded(e.currentTarget)}
      onError={e=>{if(e.currentTarget===media.current&&!checking)fail();}} onStalled={waiting} onWaiting={waiting}
      onPlaying={()=>{clearBuffering();setPlaying(true);}} onPause={()=>setPlaying(false)}
      onEnded={e=>{const m=e.currentTarget;if(m!==media.current)return;if(strict)void finishPart(m);else{const s=readonly?review.current:current.current.player!;if(s.loopA!=null&&s.loopB!=null){m.currentTime=s.loopA;void startMedia(m).catch(()=>fail());}else finishPractice(m);}}}
      onTimeUpdate={e=>{
        const m=e.currentTarget;if(m!==media.current||loadedPart.current!==activePart)return;setPosition(m.currentTime);
        const s=readonly?review.current:current.current.player!;
        if(!strict&&!m.paused&&s.loopA!=null&&s.loopB!=null&&m.currentTime>=s.loopB){m.currentTime=s.loopA;return;}
        if(strict&&m.currentTime>=end-.05)void finishPart(m);
        else if(!strict&&m.currentTime>=end&&!m.paused)finishPractice(m);
      }}/>
    <div className="player-main">
      <div className="player-track"><Headphones size={20}/><span><strong>Audio · Part {activePart}</strong><small>{readonly?'Review audio':strict?'Simulation · 1×':'Practice · replay allowed'}</small></span></div>
      <button data-audio-resume className="button player-play" aria-label={playing&&!strict?'Pause audio':strict&&running?'Audio playing':'Play audio'} disabled={disabled||(strict&&running)} onClick={()=>command(playing&&!strict?pause():play())}>
        {busy||mediaState==='loading'&&!checking?<LoaderCircle className="spin" size={17}/>:playing&&!strict?<Pause size={17}/>:<Play size={17}/>}
        {strict&&running?'Playing':playing&&!strict?'Pause':readonly?'Play':state.phase==='ready'?'Start':checking?'Resume checking':'Resume'}
      </button>
      <div className="player-progress">
        {checking?<span className="player-checking">Check your answers · {clockText(state.reviewRemaining)} remaining</span>:strict?<progress aria-label="Audio progress" max={end-start} value={visiblePosition-start}/>:<div className="player-seek"><button aria-label="Back 5 seconds" disabled={!canControl} onClick={()=>command(seek(position-5))}><SkipBack size={16}/><span>5s</span></button><input type="range" aria-label="Audio position" aria-valuetext={clockText(visiblePosition-start)+' of '+clockText(end-start)} min={start} max={end} step="0.1" value={visiblePosition} disabled={!canControl} onChange={e=>setPreview(+e.target.value)} onPointerUp={commitSeek} onKeyUp={commitSeek} onBlur={commitSeek}/><button aria-label="Forward 5 seconds" disabled={!canControl} onClick={()=>command(seek(position+5))}><span>5s</span><SkipForward size={16}/></button></div>}
        {!checking&&<span className="audio-position">{clockText(visiblePosition-start)} <span>/ {clockText(end-start)}</span></span>}
      </div>
      {!strict&&<label className="player-speed">Speed<select aria-label="Playback speed" value={settings.rate} disabled={!canControl} onChange={e=>command(update({rate:+e.target.value}))}>{[.5,.75,1,1.25,1.5,1.75,2].map(rate=><option key={rate} value={rate}>{rate}×</option>)}</select></label>}
      <label className="audio-volume"><Volume2 size={17}/><input type="range" aria-label="Volume" min="0" max="1" step="0.05" value={volume} onChange={e=>{const value=+e.target.value;setVolume(value);if(media.current)media.current.volume=value;}}/></label>
    </div>
    <div className="player-details">
      <div className="player-status" role="status">{mediaState==='loading'&&!checking?'Loading local audio…':state.phase==='ready'&&!readonly?'Check your sound, then press Start.':checking?'Two-minute answer check':readonly?'Listen again and compare with your answers.':strict?running?'Listening once · audio keeps playing when you view another Part.':'Position saved · Resume when ready.':ended.current?'End of Part · replay or continue answering.':'Pause stops the audio and covers the questions.'}
        {strict&&displayPart!==activePart&&<button className="text-button" onClick={()=>callbacks.current.onPlayingPart(activePart)}>Viewing Part {displayPart} · Go to audio Part {activePart} <ArrowRight size={13}/></button>}
      </div>
      <div className="player-tools">
        {state.phase==='ready'&&!readonly&&<button className="text-button" onClick={()=>{const tone=new Audio('/audio-check.wav');tone.volume=volume;void tone.play().catch(e=>setIssue(e.message));}}>Test sound</button>}
        {!strict&&<div className="audio-loop" aria-label="Repeat audio segment"><span>Loop A–B</span><button disabled={!canControl} className={settings.loopA!=null?'set':''} aria-label="Set loop start A" title="Set loop start A" onClick={()=>command(update({loopA:position,clearLoop:settings.loopB!=null&&position>=settings.loopB}))}>A{settings.loopA!=null&&<small>{clockText(settings.loopA-start)}</small>}</button><button className={settings.loopB!=null?'set':''} title="Set loop end B" aria-label="Set loop end B" disabled={!canControl||settings.loopA==null||position<=settings.loopA+.25} onClick={()=>command(update({loopB:position}))}>B{settings.loopB!=null&&<small>{clockText(settings.loopB-start)}</small>}</button><button aria-label="Clear A–B loop" disabled={!canControl||settings.loopA==null} onClick={()=>command(update({clearLoop:true}))}><RotateCcw size={14}/></button></div>}
        {strict&&<button className="text-button" disabled={busy||!owned} onClick={()=>setConfirmPractice(true)}>Switch to practice</button>}
        {a.status==='graded'&&props.onTranscript&&<button className="text-button" onClick={props.onTranscript}><FileText size={15}/>Transcript</button>}
        {state.interrupted&&<span className="interruption-label">Đã gián đoạn ({state.interruptions})</span>}
      </div>
    </div>
    {(issue||mediaState==='error'||(!owned&&!readonly))&&<div className="player-issue" role="alert"><span>{issue||(mediaState==='error'?audioFailureMessage():'Đang kết nối bộ phát với dịch vụ local…')}</span><div>{(mediaState==='error'||!!issue&&mediaState==='ready')&&<button className="button secondary small" disabled={busy} onClick={retryAudio}><RefreshCw size={14}/>Retry audio</button>}{!owned&&!readonly&&<button className="button secondary small" disabled={busy} onClick={reconnect}>Reconnect</button>}</div></div>}
    {confirmPractice&&<Modal title="Switch to practice?" onClose={()=>setConfirmPractice(false)}><p>Your answers and audio position will be kept. Practice allows pause, seeking and replay. This attempt will be recorded as practice.</p><div className="modal-actions"><button className="button secondary" onClick={()=>setConfirmPractice(false)}>Keep simulation</button><button className="button" onClick={()=>{setConfirmPractice(false);command(sendRef.current('practice'));}}>Switch to practice</button></div></Modal>}
  </div>;
}
