// Stop old content scripts cleanly after a Chrome extension reload.
let heartbeatTimer = null;
let renderTimer = null;
let stopped = false;
function stopMonitoring() {
  if (stopped) return;
  stopped = true;
  if (heartbeatTimer !== null) clearInterval(heartbeatTimer);
  if (renderTimer !== null) clearInterval(renderTimer);
  document.removeEventListener('fullscreenchange', moveWarning);
  clearWarning();
}
function tick() {
  if (stopped) return;
  try {
    if (!chrome.runtime?.id) {
      stopMonitoring();
      return;
    }
    // sendMessage can throw synchronously if the extension context was
    // invalidated. A Promise catch alone cannot handle that case.
    Promise.resolve(chrome.runtime.sendMessage({type: 'tick'})).catch(error => {
      if (/context invalidated/i.test(String(error))) stopMonitoring();
    });
  } catch (error) {
    stopMonitoring();
  }
}

// Show a visible warning in the video page as a second notification channel.
let warning = null;
let message = null;
let count = null;
let deadline = 0;
function moveWarning() {
  if (!warning) return;
  const fullscreen = document.fullscreenElement;
  const target = fullscreen && fullscreen.tagName !== 'VIDEO' ? fullscreen : document.body;
  if (target && warning.parentNode !== target) target.appendChild(warning);
}
function clearWarning() {
  warning?.remove();
  warning = null;
  message = null;
  count = null;
  deadline = 0;
}
function renderWarning() {
  if (!warning) return;
  const seconds = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
  if (seconds === 0) {
    clearWarning();
    return;
  }
  count.textContent = seconds + (seconds === 1 ? ' second' : ' seconds');
  moveWarning();
}
function showWarning(seconds) {
  const nextDeadline = Date.now() + Math.max(1, Math.min(60, Number(seconds) || 60)) * 1000;
  if (!warning) {
    warning = document.createElement('div');
    warning.id = 'kids-screen-time-warning';
    warning.style.cssText = 'all:initial!important;position:fixed!important;top:50%!important;left:50%!important;transform:translate(-50%,-50%)!important;z-index:2147483647!important;pointer-events:none!important;width:min(850px,88vw)!important;';
    const shadow = warning.attachShadow({mode:'closed'});
    const panel = document.createElement('div');
    panel.setAttribute('role','alert');
    panel.style.cssText = 'font:400 18px/1.45 Arial,sans-serif;color:white;background:#AD1919;border:1px solid #D14C42;border-radius:18px;padding:17px 20px;box-shadow:0 5px 24px #0009;text-align:center;';
    const heading = document.createElement('div');
    heading.textContent = '⚠ KIDS SCREEN TIME WARNING';
    heading.style.cssText = 'font-size:16px;font-weight:700;margin-bottom:11px;';
    message = document.createElement('div');
    message.textContent = 'Video changed. Computer will hibernate in';
    count = document.createElement('div');
    count.style.cssText = 'font-size:28px;font-weight:700;margin-top:6px;';
    panel.append(heading, message, count);
    shadow.appendChild(panel);
    deadline = nextDeadline;
  } else {
    // Periodic responses must not extend the warning's countdown.
    deadline = Math.min(deadline, nextDeadline);
  }
  renderWarning();
}
try {
  chrome.runtime.onMessage.addListener(msg => {
    if (stopped) return;
    if (msg?.type === 'kids-warning') {
      if (msg.active) showWarning(msg.remaining);
      else clearWarning();
    }
  });
  document.addEventListener('fullscreenchange', moveWarning);
  heartbeatTimer = setInterval(tick, 2000);
  renderTimer = setInterval(renderWarning, 250);
  tick();
} catch {
  stopMonitoring();
}
