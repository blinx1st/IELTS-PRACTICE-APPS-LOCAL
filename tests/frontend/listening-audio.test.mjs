import test from 'node:test';
import assert from 'node:assert/strict';
import {acceptsPlayback,audioFailureMessage,audioSource,clampPosition,PlayerCommandQueue,restorePosition} from '../../frontend/listeningAudio.ts';

test('playback requests are serial, including a pending Part switch and a failing request',async()=>{
  const queue=new PlayerCommandQueue(),events=[];
  let unblock;
  const first=queue.run(async()=>{events.push('checkpoint');await new Promise(resolve=>{unblock=resolve;});events.push('saved');});
  const second=queue.run(async()=>{events.push('switch');throw new Error('offline');});
  const failure=assert.rejects(second,/offline/);
  const third=queue.run(async()=>{events.push('reconnect');return 'restored';});
  await Promise.resolve();assert.deepEqual(events,['checkpoint']);assert.equal(queue.pending,3);
  unblock();await first;await failure;assert.equal(await third,'restored');
  assert.deepEqual(events,['checkpoint','saved','switch','reconnect']);assert.equal(queue.pending,0);
});

test('browser draft is read before claim and restores only the correct Part and current generation',()=>{
  const asset={start:67,end:448,duration:448},server={part:1,position:80,sequence:12};
  assert.equal(restorePosition(asset,server,{part:1,position:90,sequence:11},false,12),80);
  assert.equal(restorePosition(asset,{...server,sequence:13},{part:1,position:90,sequence:12},false,12),90);
  assert.equal(restorePosition(asset,server,{part:2,position:90,sequence:12},false,12),80);
  assert.equal(restorePosition(asset,server,{part:1,position:NaN,sequence:12},false,12),80);
  assert.equal(restorePosition(asset,server,{part:1,position:10000,sequence:12},false,12),448);
});

test('strict restoration never rewinds or skips more than a checkpoint tolerance',()=>{
  const asset={start:67,end:448,duration:448},server={part:1,position:80,sequence:12};
  assert.equal(restorePosition(asset,server,{part:1,position:78,sequence:12},true,12),80);
  assert.equal(restorePosition(asset,server,{part:1,position:100,sequence:12},true,12),83);
  assert.equal(clampPosition(asset,0),67);assert.equal(clampPosition(asset,Infinity),67);
});

test('late checkpoints cannot roll back submission, grading or a newer player sequence',()=>{
  const current={id:'same',status:'active',player:{sequence:10}};
  assert.equal(acceptsPlayback(current,{...current,player:{sequence:9}}),false);
  assert.equal(acceptsPlayback(current,{...current,player:{sequence:11}}),true);
  assert.equal(acceptsPlayback({...current,status:'submitted'},{...current,player:{sequence:11}}),false);
  assert.equal(acceptsPlayback({...current,status:'graded'},{...current,status:'submitted',player:{sequence:11}}),false);
  assert.equal(acceptsPlayback({...current,status:'submitted'},{...current,status:'graded',player:{sequence:11}}),true);
});

test('audio reload requests a fresh MIME response and load errors provide recovery instructions',()=>{
  assert.equal(audioSource('/library-audio/file.mp3'),'/library-audio/file.mp3?delivery=2');
  assert.equal(audioSource('/library-audio/file.mp3?x=1'),'/library-audio/file.mp3?x=1&delivery=2');
  for(const code of [2,3,4])assert.match(audioFailureMessage(code),/Retry audio/);
});
