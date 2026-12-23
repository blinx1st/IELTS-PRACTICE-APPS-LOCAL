import type { Attempt } from './types';

export function formatElapsed(seconds: number): string {
  const total = Math.max(0, Math.floor(seconds));
  const pad = (value: number) => String(value).padStart(2, '0');
  const hours = Math.floor(total / 3600);
  return (hours ? pad(hours) + ':' : '') + pad(Math.floor(total / 60) % 60) + ':' + pad(total % 60);
}

/** Use the same clock for submission, grading and history, including old attempts. */
export function timeSpent(a: Attempt, now = a.serverNow): string {
  const finished = a.status === 'submitted' || a.status === 'graded';
  const end = finished ? a.submittedAt : now;
  if (a.player) {
    const p = a.player;
    const live = !finished && p.running && p.lastCheckpointAt != null && now <= p.leaseUntil
      ? Math.max(0, now - p.lastCheckpointAt) : 0;
    return formatElapsed(p.elapsed + (p.phase === 'check' ? Math.min(live, p.reviewRemaining) : live));
  }
  if (a.duration != null) {
    // The deadline shifts on resume. Only a paused attempt relies on stored remaining time.
    const left = a.deadline != null && end != null ? a.deadline - end : a.remaining;
    if (left != null) return formatElapsed(a.duration - Math.max(0, left));
  }
  if (a.elapsedSeconds != null) {
    const live = a.elapsedStartedAt != null && end != null ? Math.max(0, end - a.elapsedStartedAt) : 0;
    return formatElapsed(a.elapsedSeconds + live);
  }
  // Earlier unlimited passage practice did not record pauses.
  return end == null ? '—' : '≈ ' + formatElapsed(end - a.startedAt);
}
