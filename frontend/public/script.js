const chatEl = document.getElementById('chat');
const formEl = document.getElementById('ask-form');
const inputEl = document.getElementById('question-input');
const sendBtn = document.getElementById('send-btn');

function addMessage(text, kind) {
  const div = document.createElement('div');
  div.className = `msg ${kind}`;
  div.textContent = text;
  chatEl.appendChild(div);
  chatEl.scrollTop = chatEl.scrollHeight;
  return div;
}

function addSources(container, sources) {
  if (!sources || sources.length === 0) return;
  const wrap = document.createElement('div');
  wrap.className = 'sources';
  sources.forEach((s) => {
    const chip = document.createElement('span');
    chip.className = 'source-chip';
    chip.textContent = `${s.type}: ${s.detail}`;
    wrap.appendChild(chip);
  });
  container.appendChild(wrap);
}

formEl.addEventListener('submit', async (e) => {
  e.preventDefault();
  const question = inputEl.value.trim();
  if (!question) return;

  addMessage(question, 'user');
  inputEl.value = '';
  sendBtn.disabled = true;

  const thinking = addMessage('Thinking...', 'bot');

  try {
    const resp = await fetch('/api/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question }),
    });
    const data = await resp.json();

    thinking.remove();

    if (!resp.ok) {
      addMessage(data.error || 'Something went wrong.', 'error');
      return;
    }

    const botMsg = addMessage(data.answer, 'bot');
    addSources(botMsg, data.sources);
  } catch (err) {
    thinking.remove();
    addMessage('Network error reaching the server.', 'error');
  } finally {
    sendBtn.disabled = false;
    inputEl.focus();
  }
});
