// Pause work when hidden. Resuming, manual refresh and storage events supersede
// older reads, including browser operations that do not support AbortSignal.
export function subscribe({page, events, interval, storageKey, read, publish}) {
  let active, timer;
  function cancel() {
    clearTimeout(timer);
    active?.abort();
  }
  async function update() {
    cancel();
    if (page.hidden) return;
    const request = new AbortController();
    active = request;
    const signal = AbortSignal.any([request.signal, AbortSignal.timeout(6000)]);
    const result = await read(signal);
    if (request.signal.aborted) return;
    publish(result);
    if (interval) timer = setTimeout(update, interval);
  }
  function changed(event) {
    if (event.key === storageKey || event.key === null) update();
  }
  page.addEventListener('visibilitychange', update);
  if (storageKey) events.addEventListener('storage', changed);
  update();
  return () => {
    cancel();
    page.removeEventListener('visibilitychange', update);
    events.removeEventListener('storage', changed);
  };
}

export const metrics = [
  {label:'Requirements', index:0, path:'discovery/activity'},
  {label:'Review queue', index:1, path:'review/activity'},
  {label:'Evaluation runs', index:5, path:'eval/activity'},
  {label:'Open tasks', index:6, path:'deployment/api/activity'}
];

export async function activity(api, signal) {
  const responses = await Promise.allSettled(metrics.map(m => api(m.path, {signal, cache:'no-store'})));
  return metrics.map((metric, i) => {
    const count = responses[i].value?.count;
    return {...metric, value:Number.isSafeInteger(count) && count >= 0 ? count : '—'};
  });
}
