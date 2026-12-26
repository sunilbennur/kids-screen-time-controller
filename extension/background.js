importScripts('config.js');
const endpoint = 'http://127.0.0.1:47632/observe';
const VALID = /^[A-Za-z0-9_-]{11}$/;
function videoId(raw) {
  try {
    const url = new URL(raw);
    let id = null;
    if (url.hostname === 'youtu.be') {
      id = url.pathname.split('/')[1];
    } else if (url.hostname === 'youtube.com' || url.hostname.endsWith('.youtube.com')) {
      if (url.pathname === '/watch') id = url.searchParams.get('v');
      else if (/^\/(shorts|live|embed)\//.test(url.pathname)) id = url.pathname.split('/')[2];
    }
    return id && VALID.test(id) ? id : null;
  } catch { return null; }
}

// Session-scoped, top-level HTTP(S) navigation only. Leave subresources alone.
const RULE_IDS = [476321, 476322];
let currentRules = null;
async function applyAllowlist(domains) {
  const next = JSON.stringify(domains);
  if (next === currentRules) return;
  const rules = domains.length ? [
    {id: RULE_IDS[0], priority: 1, action: {type: 'block'},
     condition: {regexFilter: '^https?://', resourceTypes: ['main_frame']}},
    {id: RULE_IDS[1], priority: 2, action: {type: 'allow'},
     condition: {requestDomains: domains, resourceTypes: ['main_frame']}}
  ] : [];
  await chrome.declarativeNetRequest.updateSessionRules({removeRuleIds: RULE_IDS, addRules: rules});
  currentRules = next;
}
let chain = Promise.resolve();
let pending = 0;
function observe(eventId = null) {
  if (pending >= 8 || (!eventId && pending > 0)) return;
  pending++;
  const eventAt = Date.now() / 1000;
  chain = chain.catch(() => {}).then(async () => {
    try {
      const [tab] = await chrome.tabs.query({active: true, lastFocusedWindow: true});
      const active = videoId(tab?.url);
      const response = await fetch(endpoint, {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-Kids-Token': BRIDGE_TOKEN},
        body: JSON.stringify({active, event: eventId, observedAt: Date.now()/1000, eventAt}),
        signal: AbortSignal.timeout(5000)
      });
      if (!response.ok) throw new Error('Bridge request failed');
      const data = await response.json();
      await applyAllowlist(Array.isArray(data.allowlist) ? data.allowlist : []);
      const badge = data.mode === 'violation' ? '!' : data.mode === 'armed' ? 'ON' : data.mode === 'waiting' ? 'WAIT' : '';
      await chrome.action.setBadgeText({text: badge});
      await chrome.action.setBadgeBackgroundColor({color: data.mode === 'violation' ? '#B91C1C' : '#087E56'});
      await chrome.action.setTitle({title: 'Kids No Switch: ' + data.mode});
      // Keep the browser banner as fallback unless the native banner reports ready.
      if (tab?.id != null) {
        chrome.tabs.sendMessage(tab.id, {
          type: 'kids-warning',
          active: data.mode === 'violation' && !data.nativeWarning,
          remaining: data.remainingSeconds || 60
        }).catch(() => {});
      }
    } catch {
      await applyAllowlist([]).catch(() => {});
      await chrome.action.setBadgeText({text: ''});
      await chrome.action.setTitle({title: 'Kids No Switch: local timer offline'});
    }
  }).finally(() => { pending--; });
}
chrome.tabs.onUpdated.addListener((tabId, change) => {
  if (change.url) {
    const id = videoId(change.url);
    if (id) observe(id);
    else observe();
  }
});
chrome.tabs.onActivated.addListener(async ({tabId}) => {
  try { observe(videoId((await chrome.tabs.get(tabId)).url)); } catch {}
});
chrome.windows.onFocusChanged.addListener(() => observe());
chrome.runtime.onMessage.addListener((message) => {
  if (message?.type === 'tick') observe();
});
chrome.action.onClicked.addListener(() => observe());
chrome.runtime.onInstalled.addListener(() => {
  chrome.alarms.create('check', {periodInMinutes: 0.5});
  observe();
});
chrome.runtime.onStartup.addListener(() => {
  chrome.alarms.create('check', {periodInMinutes: 0.5});
  observe();
});
chrome.alarms.onAlarm.addListener(alarm => {
  if (alarm.name === 'check') observe();
});
