import {test} from 'node:test';
import assert from 'node:assert/strict';
import {formatElapsed, timeSpent} from '../../frontend/attemptTime.ts';

test('elapsed time uses whole seconds, including long sessions', () => {
  assert.equal(formatElapsed(0), '00:00');
  assert.equal(formatElapsed(3599.99), '59:59');
  assert.equal(formatElapsed(3661), '01:01:01');
});

test('timed reading uses the shifted deadline, not time since opening or grading', () => {
  const a = {duration:1200, deadline:1500, remaining:1200, status:'active', startedAt:100};
  assert.equal(timeSpent(a,375), '01:15');
  assert.equal(timeSpent({...a, status:'submitted', submittedAt:375},6000), '01:15');
  assert.equal(timeSpent({...a, deadline:null, remaining:1125, status:'submitted', submittedAt:450}), '01:15');
  assert.equal(timeSpent({...a, status:'graded', submittedAt:1500, autoSubmitted:true}), '20:00');
});

test('unlimited sessions freeze on submission, with an estimate for legacy attempts', () => {
  const a = {status:'graded', startedAt:100, submittedAt:500};
  assert.equal(timeSpent({...a, elapsedSeconds:90}, 900), '01:30');
  assert.equal(timeSpent(a, 900), '≈ 06:40');
  assert.equal(timeSpent({...a, status:'active', elapsedSeconds:90, elapsedStartedAt:600},650), '02:20');
});

test('listening time follows the session, not the playback position or review clock', () => {
  const player = {elapsed:75, position:150, running:true, lastCheckpointAt:100, leaseUntil:108};
  assert.equal(timeSpent({player, status:'active'},102), '01:17');
  assert.equal(timeSpent({player, status:'graded'},102), '01:15');
  assert.equal(timeSpent({player, status:'active'},1050), '01:15');
});
