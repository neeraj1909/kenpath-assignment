'use strict';

const $ = (selector) => document.querySelector(selector);
const root = document.documentElement.dataset.rootPath || '';
const labels = {
  intake: 'आवेदन जाँच', inquiry: 'जाँच और नोटिस', review: 'अधिकारी समीक्षा',
  returned_correction: 'सुधार का जवाब प्रतीक्षित', approved: 'स्वीकृत', rejected: 'अस्वीकृत',
  unknown: 'जानकारी उपलब्ध नहीं', verified: 'नोटिस से जुड़ी जाँच दर्ज',
  none: 'आपत्ति नहीं — दर्ज', present: 'आपत्ति दर्ज', resolved: 'आपत्ति के निस्तारण की जानकारी दर्ज',
  clear: 'स्थिति स्पष्ट — दर्ज', unclear: 'पुष्टि आवश्यक',
  created: 'काल्पनिक मामला जोड़ा', advance: 'अगले चरण पर भेजा', save: 'जाँच सहेजी',
  approve: 'स्वीकृति दर्ज', reject: 'अस्वीकृति दर्ज', return: 'भीतर की जाँच के लिए वापस',
  return_for_correction: 'सुधार के लिए वापसी दर्ज', record_resubmission: 'जवाब प्राप्त होने की जानकारी दर्ज',
  record_comparison: 'मिलान पर टिप्पणी दर्ज'
};
let selected = null;
let viewEpoch = 0;
let authEpoch = 0;
let queueEpoch = 0;
let resumeId = null;
let busy = false;
let newCaseDirty = false;
const drafts = new Map();

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function pretty(value) { return labels[value] || String(value || 'जानकारी उपलब्ध नहीं'); }
function showMessage(text) { $('#message').textContent = text || ''; }
function button(text, className, handler) {
  const node = el('button', text, className);
  node.type = 'button';
  node.addEventListener('click', handler);
  return node;
}
function block(title) {
  const section = el('section', null, 'block');
  section.append(el('h3', title));
  return section;
}
function addDatum(parent, title, value) {
  const box = el('div', null, 'datum');
  box.append(el('small', title), el('span', value || 'जानकारी उपलब्ध नहीं'));
  parent.append(box);
}
function field(parent, id, labelText, value, options, maxLength) {
  const label = el('label', labelText);
  label.htmlFor = id;
  const input = el(options ? 'select' : 'textarea');
  if (options) {
    for (const [key, name] of options) {
      const option = el('option', name);
      option.value = key;
      input.append(option);
    }
  } else if (maxLength) input.maxLength = maxLength;
  input.id = id;
  input.value = value || (options ? options[0][0] : '');
  parent.append(label, input);
  return input;
}
function showLogin(preserveDrafts = false) {
  authEpoch += 1;
  viewEpoch += 1;
  queueEpoch += 1;
  resumeId = preserveDrafts ? selected : null;
  selected = null;
  if (!preserveDrafts) {
    drafts.clear();
    $('#new-case-form').reset();
    $('#new-case-section').hidden = true;
    newCaseDirty = false;
  }
  $('#case-list').replaceChildren();
  $('#case-panel').replaceChildren(el('div', 'विवरण देखने के लिए कोई मामला चुनें।', 'empty'));
  $('#workspace').hidden = true;
  $('#logout').hidden = true;
  $('#login-view').hidden = false;
  $('#password').value = '';
}
function showWorkspace() {
  $('#login-view').hidden = true;
  $('#workspace').hidden = false;
  $('#logout').hidden = false;
}
async function request(path, options = {}, isCurrent = () => true) {
  const epoch = authEpoch;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 25000);
  let response;
  try {
    response = await fetch(root + path, {
      ...options,
      signal: controller.signal,
      headers: options.body ? {'Content-Type': 'application/json'} : {}
    });
    let data;
    try { data = await response.json(); }
    catch (_) { throw new Error('सेवा से सही जवाब नहीं मिला। फिर कोशिश करें।'); }
    if (!response.ok) {
      let authHandled = false;
      if (response.status === 401 && epoch === authEpoch && path !== '/api/login' && isCurrent()) {
        const wasLoggedIn = !$('#workspace').hidden;
        showLogin(wasLoggedIn);
        showMessage(wasLoggedIn ? 'सत्र समाप्त हुआ। फिर से लॉग इन करें; इस टैब में आपके बिना सहेजे बदलाव सुरक्षित हैं।' : '');
        authHandled = true;
      }
      const error = new Error(data.error || 'अनुरोध पूरा नहीं हुआ।');
      error.status = response.status;
      error.authHandled = authHandled;
      throw error;
    }
    return data;
  } catch (error) {
    if (error.name === 'AbortError') throw new Error('जवाब में समय लगा। रिकॉर्ड ताज़ा करके फिर कोशिश करें।');
    if (error instanceof TypeError) throw new Error('सेवा से संपर्क नहीं हो पाया। अपना कनेक्शन जाँचें।');
    throw error;
  } finally { clearTimeout(timer); }
}
function post(path, body) { return request(path, {method: 'POST', body: JSON.stringify(body)}); }
function setBusy(value) {
  busy = value;
  for (const node of document.querySelectorAll('#workspace button, #workspace input, #workspace textarea, #workspace select, #logout')) {
    if (value) {
      node.dataset.busyPrevious = node.disabled ? 'disabled' : 'enabled';
      node.disabled = true;
    } else if (node.dataset.busyPrevious) {
      node.disabled = node.dataset.busyPrevious === 'disabled';
      delete node.dataset.busyPrevious;
    }
  }
}
function dirtyDrafts() { return newCaseDirty || [...drafts.values()].some((draft) => draft.dirty || draft.comparisonDirty); }
window.addEventListener('beforeunload', (event) => {
  if (dirtyDrafts()) {
    event.preventDefault();
    event.returnValue = '';
  }
});
function draftFor(item) {
  let draft = drafts.get(item.id);
  if (draft && !draft.dirty && !draft.comparisonDirty && draft.version !== item.version) {
    drafts.delete(item.id);
    draft = null;
  }
  if (!draft) {
    draft = {version: item.version, notes: item.field_notes || '', notice: item.notice_status,
      objection: item.objection, consolidation: item.consolidation, reason: '', dirty: false,
      aiText: '', aiEdited: false, comparisonNote: '', comparisonDirty: false};
    drafts.set(item.id, draft);
  }
  return draft;
}
async function loadCases() {
  const epoch = authEpoch;
  const queueRequest = ++queueEpoch;
  let data;
  try {
    data = await request('/api/cases', {}, () => epoch === authEpoch && queueRequest === queueEpoch);
  } catch (error) {
    if (error.authHandled) throw error;
    if (epoch !== authEpoch || queueRequest !== queueEpoch) return false;
    throw error;
  }
  if (epoch !== authEpoch || queueRequest !== queueEpoch) return false;
  showWorkspace();
  const list = $('#case-list');
  list.replaceChildren();
  const allPending = data.cases.filter((item) => !['approved', 'rejected'].includes(item.status));
  const allCompleted = data.cases.filter((item) => ['approved', 'rejected'].includes(item.status));
  const stage = $('#stage-filter').value;
  const visible = (item) => stage === 'all' || item.status === stage;
  const pending = allPending.filter(visible);
  const completed = allCompleted.filter(visible);
  $('#case-count').textContent = `${allPending.length} लंबित · ${allCompleted.length} निर्णय`;
  for (const [title, cases] of [['लंबित मामले', pending], ['निर्णय दर्ज', completed]]) {
    const group = el('section', null, 'queue-group');
    group.append(el('h4', `${title} (${cases.length})`));
    if (!cases.length) group.append(el('p', 'कोई मामला नहीं।', 'muted'));
    for (const item of cases) {
      const row = button('', `case-row${selected === item.id ? ' active' : ''}`, () => openCase(item.id, true));
      row.setAttribute('aria-label', `${item.reference}, ${item.applicant}, ${pretty(item.status)}, ${item.priority}`);
      if (selected === item.id) row.setAttribute('aria-current', 'true');
      row.append(el('strong', item.applicant), el('span', `${item.reference} · ${item.village}`, 'muted'),
        el('span', pretty(item.status), 'row-status'), el('span', item.priority, 'row-priority'));
      group.append(row);
    }
    list.append(group);
  }
  return true;
}
async function openCase(id, focus = false, clearMessage = true) {
  if (busy) return;
  if (clearMessage) showMessage('');
  selected = id;
  const epoch = ++viewEpoch;
  const auth = authEpoch;
  const panel = $('#case-panel');
  panel.replaceChildren(el('p', 'मामला खुल रहा है…', 'muted'));
  try {
    const data = await request(`/api/cases/${encodeURIComponent(id)}`, {}, () => epoch === viewEpoch && auth === authEpoch);
    if (epoch !== viewEpoch || auth !== authEpoch) return;
    renderCase(data.case, data.events);
    if (focus) {
      const heading = $('#case-heading');
      heading.focus({preventScroll: true});
      if (window.matchMedia('(max-width: 760px)').matches) heading.scrollIntoView({block: 'start'});
    }
    loadCases().catch((error) => { if (auth === authEpoch) showMessage(error.message); });
  } catch (error) {
    if (epoch === viewEpoch && auth === authEpoch) {
      panel.replaceChildren(el('p', error.message, 'warning'));
      showMessage(error.message);
    }
  }
}
function eventTime(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value || '';
  return new Intl.DateTimeFormat('hi-IN', {dateStyle: 'medium', timeStyle: 'short'}).format(date);
}
function renderCase(item, events) {
  const panel = $('#case-panel');
  panel.replaceChildren();
  const epoch = viewEpoch;
  const auth = authEpoch;
  const draft = draftFor(item);
  const top = el('div', null, 'case-top');
  const heading = el('div');
  const title = el('h2', item.applicant);
  title.id = 'case-heading';
  title.tabIndex = -1;
  heading.append(el('p', item.reference, 'case-ref'), title);
  top.append(heading, el('span', pretty(item.status), 'pill'));
  panel.append(top);
  const steps = el('ol', null, 'steps');
  for (const [id, name] of [['intake', 'आवेदन जाँच'], ['inquiry', 'जाँच और नोटिस'], ['review', 'अधिकारी समीक्षा']]) {
    const step = el('li', name, item.status === id ? 'current' : '');
    if (item.status === id) step.setAttribute('aria-current', 'step');
    steps.append(step);
  }
  panel.append(steps);
  const info = el('div', null, 'grid');
  addDatum(info, 'गाँव', item.village);
  addDatum(info, 'गाटा / खसरा', item.plot);
  addDatum(info, 'दर्ज नोटिस जाँच', pretty(item.notice_status));
  addDatum(info, 'दर्ज आपत्ति', pretty(item.objection));
  addDatum(info, 'दर्ज चकबंदी स्थिति', pretty(item.consolidation));
  addDatum(info, 'ध्यान क्यों दें', item.priority);
  panel.append(info);
  if ('deed_plot' in item || 'record_plot' in item) {
    const comparison = block('दर्ज विवरण मिलान');
    comparison.append(el('p', 'ये विवरण उपयोगकर्ता ने दर्ज किए हैं; सरकारी अभिलेख से सत्यापन नहीं हुआ है।', 'muted'));
    const values = el('div', null, 'grid');
    addDatum(values, 'विलेख में दर्ज गाटा', item.deed_plot);
    addDatum(values, 'भूमि अभिलेख में दर्ज गाटा', item.record_plot);
    addDatum(values, 'विक्रेता', item.seller);
    addDatum(values, 'खरीदार', item.buyer);
    addDatum(values, 'रजिस्ट्री संख्या', item.registration_reference);
    addDatum(values, 'रजिस्ट्री दिनांक', item.registration_date);
    const outcome = {match: 'दोनों दर्ज संख्याएँ एक जैसी हैं।', different: 'दर्ज संख्याएँ अलग हैं; अधिकारी जाँच करें।', unknown: 'मिलान के लिए जानकारी अधूरी है।'};
    comparison.append(values, el('p', outcome[item.plot_comparison] || outcome.unknown, 'help'));
    if (['intake', 'inquiry', 'review'].includes(item.status)) {
      const note = field(comparison, 'comparison-note', 'मिलान पर अधिकारी की टिप्पणी', draft.comparisonNote, null, 2000);
      const status = el('p', '', 'inline-status');
      status.setAttribute('role', 'status');
      status.setAttribute('aria-live', 'polite');
      note.addEventListener('input', () => {
        draft.comparisonNote = note.value;
        draft.comparisonDirty = !!note.value;
        status.textContent = 'टिप्पणी अभी सहेजी नहीं गई है।';
      });
      const save = button('मिलान पर टिप्पणी दर्ज करें', 'secondary', async () => {
        if (busy) return;
        if (!note.value.trim()) {
          status.textContent = 'मिलान पर अपनी टिप्पणी लिखें।';
          note.focus();
          return;
        }
        if (draft.version !== item.version) {
          status.textContent = 'मामला बदल गया है। पहले नीचे दिए गए बदलाव जाँचें।';
          return;
        }
        setBusy(true);
        status.textContent = 'टिप्पणी दर्ज हो रही है…';
        try {
          const data = await post(`/api/cases/${encodeURIComponent(item.id)}/transition`, {
            version: item.version, action: 'record_comparison', reason: note.value.trim()
          });
          if (epoch !== viewEpoch || auth !== authEpoch) return;
          draft.version = data.case.version;
          draft.comparisonNote = '';
          draft.comparisonDirty = false;
          renderCase(data.case, data.events);
          showMessage('मिलान पर टिप्पणी दर्ज हो गई।');
          loadCases().catch((error) => showMessage(error.message));
        } catch (error) {
          if (epoch === viewEpoch && auth === authEpoch) {
            status.textContent = error.status === 409 ? `${error.message} आपकी टिप्पणी सुरक्षित है; मामला फिर खोलें।` : error.message;
          }
        } finally { setBusy(false); }
      });
      comparison.append(save, status);
    }
    panel.append(comparison);
  }
  panel.append(el('p', 'नोटिस का यह एक डेमो संकेत जारी करने, प्रकाशन, तामील या सुनवाई का अलग प्रमाण नहीं है। यह कानूनी अनुपालन का प्रमाण नहीं है।', 'muted help'));
  if (item.objection === 'present' || item.consolidation === 'unclear') {
    panel.append(el('p', 'दर्ज आपत्ति या चकबंदी की स्थिति की सक्षम अधिकारी से जाँच कराएँ। यह डेमो अधिकार-क्षेत्र तय नहीं करता।', 'warning'));
  }
  const docs = block('दर्ज स्रोत');
  if (Array.isArray(item.documents) && item.documents.length) {
    for (const document of item.documents) {
      const box = el('div', null, 'datum');
      box.append(el('strong', `स्रोत: ${document.label}`), el('p', document.text));
      docs.append(box);
    }
  } else docs.append(el('p', 'कोई जानकारी दर्ज नहीं है।', 'muted'));
  panel.append(docs);
  if (item.field_notes) {
    const saved = block('सहेजी गई जाँच टिप्पणी');
    saved.append(el('p', item.field_notes, 'saved-notes'));
    panel.append(saved);
  }
  if (events.some((event) => event.action === 'record_resubmission')) {
    panel.append(el('p', 'जवाब दर्ज होने पर दस्तावेज़ अपने आप नहीं बदलते। पुरानी जाँच फिर देखें और केवल काल्पनिक सुधार की जानकारी जाँच टिप्पणी में सहेजें।', 'warning'));
  }
  const isActive = ['intake', 'inquiry', 'review'].includes(item.status);
  if (isActive) {
    const ai = block('AI सहायता');
    ai.append(el('p', 'AI केवल सहेजी गई चुनी हुई जानकारी देखता है, बिना सहेजे बदलाव या इतिहास नहीं। ड्राफ्ट के तथ्य स्रोत से जाँचें; निर्णय अधिकारी का है।', 'muted'));
    const assistStatus = el('p', '', 'inline-status');
    assistStatus.setAttribute('role', 'status');
    assistStatus.setAttribute('aria-live', 'polite');
    const resultLabel = el('label', 'AI का ड्राफ्ट — जाँचें और बदलें');
    resultLabel.htmlFor = 'ai-draft';
    resultLabel.hidden = true;
    const result = el('textarea', null, 'ai-result');
    result.id = 'ai-draft';
    result.hidden = true;
    const resultNotice = el('p', 'ड्राफ्ट अपने आप सेव नहीं होता। जाँची हुई बात आवश्यक हो तो जाँच टिप्पणी में लिखें।', 'muted');
    resultNotice.hidden = true;
    if (draft.aiText) {
      result.value = draft.aiText;
      result.hidden = false;
      resultLabel.hidden = false;
      resultNotice.hidden = false;
    }
    result.addEventListener('input', () => {
      draft.aiText = result.value;
      draft.aiEdited = true;
      draft.dirty = true;
    });
    const assist = button('इस चरण में AI सहायता लें', 'secondary', async () => {
      if (busy) return;
      if (draft.aiEdited && !window.confirm('बदला हुआ AI ड्राफ्ट हट जाएगा। क्या नया ड्राफ्ट लें?')) return;
      assist.disabled = true;
      result.disabled = true;
      assistStatus.textContent = draft.dirty && item.status === 'inquiry' ? 'बिना सहेजे बदलाव AI को नहीं भेजे जाएँगे। सहायता तैयार हो रही है…' : 'सहायता तैयार हो रही है…';
      try {
        const data = await post(`/api/cases/${encodeURIComponent(item.id)}/assist`, {stage: item.status});
        if (epoch !== viewEpoch || auth !== authEpoch) return;
        assistStatus.textContent = (data.message || '') + (!data.available && !result.hidden ? ' नीचे पहले का ड्राफ्ट है।' : '');
        if (data.available) {
          result.hidden = false;
          resultLabel.hidden = false;
          resultNotice.hidden = false;
          result.value = data.text;
          draft.aiText = data.text;
          draft.aiEdited = false;
        }
      } catch (error) {
        if (epoch === viewEpoch && auth === authEpoch) {
          assistStatus.textContent = error.message + (!result.hidden ? ' नीचे पहले का ड्राफ्ट है; उसे दोबारा जाँचें।' : '');
        }
      } finally {
        if (epoch === viewEpoch && auth === authEpoch) {
          if (busy) {
            assist.dataset.busyPrevious = 'enabled';
            result.dataset.busyPrevious = 'enabled';
          } else {
            assist.disabled = false;
            result.disabled = false;
          }
        }
      }
    });
    ai.append(assist, assistStatus, resultLabel, result, resultNotice);
    const chatKey = `${item.status}:${item.version}`;
    if (draft.chatKey !== chatKey) {
      draft.chatKey = chatKey;
      draft.chat = [];
      draft.chatQuestion = '';
    }
    const chatHeading = el('h4', 'AI से सवाल पूछें');
    const chatHelp = el('p', 'केवल काल्पनिक जानकारी लिखें। बातचीत इसी टैब में है और सेव नहीं होती; चुने हुए सहेजे तथ्य और बातचीत AI सेवा को भेजे जाते हैं। हर उत्तर जाँचें।', 'muted');
    const chatLog = el('div', null, 'ai-chat');
    chatLog.setAttribute('aria-live', 'polite');
    const drawChat = () => {
      chatLog.replaceChildren();
      for (const message of draft.chat) {
        const row = el('div', null, 'datum');
        row.append(el('strong', message.role === 'user' ? 'आप' : 'AI'), el('p', message.text));
        chatLog.append(row);
      }
    };
    drawChat();
    const questionBox = el('div');
    const question = field(questionBox, 'ai-question', 'आपका सवाल', draft.chatQuestion, null, 1500);
    question.addEventListener('input', () => { draft.chatQuestion = question.value; });
    const chatStatus = el('p', '', 'inline-status');
    chatStatus.setAttribute('role', 'status');
    const ask = button('सवाल भेजें', 'secondary', async () => {
      const text = question.value.trim();
      if (!text || busy) { if (!text) chatStatus.textContent = 'पहले अपना सवाल लिखें।'; return; }
      ask.disabled = true;
      question.disabled = true;
      chatStatus.textContent = 'AI जवाब तैयार कर रहा है…';
      try {
        const data = await post(`/api/cases/${encodeURIComponent(item.id)}/assist`, {
          stage: item.status, question: text,
          history: draft.chat.slice(-6).map((message) => ({...message, text: message.text.slice(0, 1500)}))
        });
        if (epoch !== viewEpoch || auth !== authEpoch || draft.chatKey !== chatKey) return;
        if (!data.available) { chatStatus.textContent = data.message; return; }
        draft.chat.push({role: 'user', text}, {role: 'assistant', text: data.text});
        draft.chat = draft.chat.slice(-6);
        draft.chatQuestion = '';
        question.value = '';
        drawChat();
        chatStatus.textContent = 'उत्तर की जानकारी जाँचें।';
      } catch (error) {
        if (epoch === viewEpoch && auth === authEpoch) chatStatus.textContent = error.message;
      } finally {
        if (epoch === viewEpoch && auth === authEpoch) { ask.disabled = false; question.disabled = false; }
      }
    });
    ai.append(chatHeading, chatHelp, chatLog, questionBox, ask, chatStatus);
    panel.append(ai);
  }
  if (isActive || item.status === 'returned_correction') {
    const work = block('कार्यवाही दर्ज करें');
    const status = el('p', '', 'inline-status');
    status.id = 'work-status';
    status.setAttribute('role', 'status');
    status.setAttribute('aria-live', 'polite');
    const controls = [];
    const mismatch = (draft.dirty || draft.comparisonDirty) && draft.version !== item.version;
    if (mismatch) {
      const warning = el('p', 'मामला बदल गया है। आपके बिना सहेजे बदलाव सुरक्षित हैं। ऊपर की नई सहेजी जानकारी से मिलाएँ; सही होने पर ही उन्हें नए रिकॉर्ड पर लागू करने की तैयारी करें।', 'warning');
      const accept = button('जाँच ली — इन बदलावों का उपयोग करें', 'secondary', () => {
        draft.version = item.version;
        warning.remove();
        accept.remove();
        controls.forEach((control) => { control.disabled = false; });
        status.textContent = 'बदलाव अभी सहेजे नहीं गए हैं।';
      });
      work.append(warning, accept);
    }
    let notes, notice, objection, consolidation;
    if (item.status === 'inquiry') {
      work.append(el('p', 'केवल जाँची गई जानकारी दर्ज करें। अधूरी जानकारी को अज्ञात रहने दें।', 'muted'));
      notes = field(work, 'field-notes', 'जाँच टिप्पणी', draft.notes, null, 5000);
      notice = field(work, 'notice-status', 'नोटिस से जुड़ी डेमो जाँच', draft.notice, [['unknown', 'जानकारी उपलब्ध नहीं'], ['verified', 'नोटिस से जुड़ी जाँच दर्ज']]);
      work.append(el('p', 'यह एक सामान्य दर्ज जाँच है; इससे तामील या सुनवाई अपने आप सिद्ध नहीं होती।', 'muted help'));
      objection = field(work, 'objection-status', 'आपत्ति की स्थिति', draft.objection, [['unknown', 'जानकारी उपलब्ध नहीं'], ['none', 'आपत्ति नहीं — दर्ज'], ['present', 'आपत्ति दर्ज'], ['resolved', 'आपत्ति के निस्तारण की जानकारी दर्ज']]);
      work.append(el('p', 'निस्तारण दर्ज करने पर कारण या नई जाँच टिप्पणी आवश्यक है। पहले दर्ज आपत्ति को अनुपस्थित नहीं कर सकते।', 'muted help'));
      consolidation = field(work, 'consolidation-status', 'चकबंदी की स्थिति', draft.consolidation, [['unknown', 'जानकारी उपलब्ध नहीं'], ['clear', 'स्थिति स्पष्ट — दर्ज'], ['unclear', 'पुष्टि आवश्यक']]);
      const saveDraft = () => {
        draft.notes = notes.value;
        draft.notice = notice.value;
        draft.objection = objection.value;
        draft.consolidation = consolidation.value;
        draft.dirty = true;
        status.textContent = 'बदलाव अभी सहेजे नहीं गए हैं।';
      };
      for (const input of [notes, notice, objection, consolidation]) input.addEventListener('input', saveDraft);
    } else if (item.status === 'returned_correction') {
      work.append(el('p', 'यह केवल जानकारी दर्ज करता है। डेमो आवेदक को सूचना नहीं भेजता और कोई दस्तावेज़ प्राप्त या प्रतिस्थापित नहीं करता।', 'warning'));
    }
    let reason;
    if (item.status !== 'intake') {
      if (item.status === 'review') work.append(el('p', 'नामांतरण से स्वामित्व सिद्ध नहीं होता। अंतिम निर्णय अधिकारी का है।', 'muted help'));
      const reasonLabel = item.status === 'returned_correction' ? 'प्राप्त जवाब का विवरण (आवश्यक)' : item.status === 'review' ? 'निर्णय या वापसी का कारण (आवश्यक)' : 'कारण / टिप्पणी (वैकल्पिक; निस्तारण के लिए उपयोगी)';
      reason = field(work, 'decision-reason', reasonLabel, draft.reason, null, 2000);
      reason.addEventListener('input', () => { draft.reason = reason.value; draft.dirty = true; status.textContent = 'बदलाव अभी सहेजे नहीं गए हैं।'; });
    }
    if (draft.dirty && !mismatch) status.textContent = 'बदलाव अभी सहेजे नहीं गए हैं।';
    const actions = el('div', null, 'actions');
    const transition = async (action) => {
      if (busy) return;
      const requiredReason = ['approve', 'reject', 'return', 'return_for_correction', 'record_resubmission'].includes(action);
      if (requiredReason && !reason.value.trim()) {
        status.textContent = item.status === 'returned_correction' ? 'प्राप्त जवाब का विवरण लिखें।' : 'निर्णय या वापसी का कारण लिखें।';
        reason.focus();
        return;
      }
      if (draft.comparisonDirty && !window.confirm('मिलान पर टिप्पणी अभी सहेजी नहीं गई है और हट जाएगी। क्या कार्यवाही जारी रखें?')) return;
      if (draft.aiEdited && !window.confirm('बदला हुआ AI ड्राफ्ट अपने आप सहेजा नहीं जाएगा। क्या कार्यवाही जारी रखें?')) return;
      const payload = {version: item.version, action};
      if (reason) payload.reason = reason.value.trim();
      if (item.status === 'inquiry') Object.assign(payload, {field_notes: notes.value, notice_status: notice.value,
        objection: objection.value, consolidation: consolidation.value});
      setBusy(true);
      status.textContent = 'कार्यवाही दर्ज हो रही है…';
      try {
        const data = await post(`/api/cases/${encodeURIComponent(item.id)}/transition`, payload);
        if (epoch !== viewEpoch || auth !== authEpoch) return;
        drafts.delete(item.id);
        renderCase(data.case, data.events);
        const freshStatus = $('#work-status');
        if (freshStatus) freshStatus.textContent = 'कार्यवाही दर्ज हो गई।';
        else {
          const confirmation = el('p', 'कार्यवाही दर्ज हो गई।', 'inline-status');
          confirmation.setAttribute('role', 'status');
          $('#case-panel').prepend(confirmation);
        }
        loadCases().catch((error) => showMessage(error.message));
      } catch (error) {
        if (epoch === viewEpoch && auth === authEpoch) {
          const stale = error.status === 409 && error.message.includes('प्रकरण बदल गया है');
          status.textContent = stale ? `${error.message} आपके बदलाव सुरक्षित रहेंगे।` : error.message;
          if (stale) {
            controls.forEach((control) => {
              control.disabled = true;
              control.dataset.busyPrevious = 'disabled';
            });
            const reload = button('मामला फिर खोलें', 'secondary', () => openCase(item.id, true));
            status.after(reload);
          }
        }
      } finally { setBusy(false); }
    };
    const actionButton = (text, kind, action) => {
      const node = button(text, kind, () => transition(action));
      node.disabled = mismatch;
      controls.push(node);
      actions.append(node);
    };
    if (item.status === 'intake') actionButton('जाँच के लिए आगे भेजें', '', 'advance');
    if (item.status === 'inquiry') {
      actionButton('जाँच सहेजें', 'secondary', 'save');
      actionButton('समीक्षा के लिए आगे भेजें', '', 'advance');
    }
    if (item.status === 'review') {
      actionButton('स्वीकृति दर्ज करें', '', 'approve');
      actionButton('अस्वीकृति दर्ज करें', 'danger', 'reject');
      actionButton('भीतर की जाँच के लिए वापस करें', 'secondary', 'return');
      actionButton('सुधार के लिए वापसी दर्ज करें', 'secondary', 'return_for_correction');
      work.append(el('p', 'सुधार की वापसी केवल दर्ज होती है; डेमो कोई सूचना नहीं भेजता या दस्तावेज़ प्राप्त नहीं करता।', 'muted'));
    }
    if (item.status === 'returned_correction') actionButton('जवाब प्राप्त होने की जानकारी दर्ज करें', '', 'record_resubmission');
    work.append(actions, status);
    panel.append(work);
  }
  const history = block('कार्यवाही का इतिहास');
  const timeline = el('ol', null, 'history');
  for (const event of events || []) {
    const entry = el('li');
    entry.append(el('strong', pretty(event.action)), el('small', `${eventTime(event.created_at)} · ${event.actor}`), el('div', event.detail));
    timeline.append(entry);
  }
  if (!timeline.childElementCount) timeline.append(el('li', 'कोई कार्यवाही दर्ज नहीं है।'));
  history.append(timeline);
  panel.append(history);
}

$('#login-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  showMessage('');
  const submit = event.currentTarget.querySelector('button');
  submit.disabled = true;
  try {
    await post('/api/login', {username: $('#username').value, password: $('#password').value});
    // Discard responses that were sent before the new session existed.
    authEpoch += 1;
    viewEpoch += 1;
    queueEpoch += 1;
    $('#password').value = '';
    await loadCases();
    if (resumeId !== null) {
      const id = resumeId;
      resumeId = null;
      await openCase(id, true);
    }
  } catch (error) { showMessage(error.message); }
  finally { submit.disabled = false; }
});
$('#logout').addEventListener('click', async () => {
  if (busy || (dirtyDrafts() && !window.confirm('बिना सहेजे बदलाव हट जाएँगे। क्या बाहर जाना है?'))) return;
  const auth = authEpoch;
  const caseId = selected;
  // Pending reads must not replace the locked workspace with enabled controls.
  viewEpoch += 1;
  queueEpoch += 1;
  setBusy(true);
  let failed = false;
  try { await post('/api/logout', {}); showLogin(); showMessage('आप बाहर आ गए हैं।'); }
  catch (error) { failed = true; showMessage(error.message); }
  finally { setBusy(false); }
  if (failed && auth === authEpoch && !$('#workspace').hidden) {
    try {
      if (!await loadCases()) return;
      if (caseId !== null && selected === caseId) await openCase(caseId);
    } catch (error) { showMessage(error.message); }
  }
});
$('#refresh').addEventListener('click', async () => {
  if (busy) return;
  try { if (!await loadCases()) return; if (selected !== null) await openCase(selected); showMessage('सूची ताज़ा हो गई।'); }
  catch (error) { showMessage(error.message); }
});
$('#stage-filter').addEventListener('change', () => {
  loadCases().catch((error) => showMessage(error.message));
});
$('#open-case-form').addEventListener('click', () => {
  if (busy) return;
  $('#new-case-section').hidden = false;
  $('#new-case-heading').focus();
});
$('#new-case-form').addEventListener('input', () => { newCaseDirty = true; });
$('#cancel-case-form').addEventListener('click', () => {
  if (busy || (newCaseDirty && !window.confirm('बिना सहेजी जानकारी हट जाएगी। क्या रद्द करना है?'))) return;
  $('#new-case-form').reset();
  $('#new-case-section').hidden = true;
  $('#new-case-status').textContent = '';
  newCaseDirty = false;
  $('#open-case-form').focus();
});
$('#new-case-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  if (busy) return;
  const form = event.currentTarget;
  const values = Object.fromEntries(new FormData(form));
  if (!values.deed_plot.trim() && !values.record_plot.trim()) {
    $('#new-case-status').textContent = 'विलेख या भूमि अभिलेख में से कम से कम एक गाटा संख्या भरें।';
    $('#new-deed-plot').focus();
    return;
  }
  values.fictional_acknowledged = $('#new-fictional').checked;
  const auth = authEpoch;
  setBusy(true);
  $('#new-case-status').textContent = 'मामला जोड़ा जा रहा है…';
  let data;
  try {
    data = await post('/api/cases', values);
    if (auth !== authEpoch) return;
    form.reset();
    newCaseDirty = false;
    $('#new-case-section').hidden = true;
    $('#new-case-status').textContent = '';
  } catch (error) {
    if (auth === authEpoch) $('#new-case-status').textContent = error.message;
    return;
  } finally { setBusy(false); }
  showMessage('नया काल्पनिक मामला जोड़ा गया।');
  await openCase(data.case.id, true, false);
});
$('#new-case').addEventListener('click', async () => {
  if (busy) return;
  setBusy(true);
  let data;
  try {
    data = await post('/api/demo/cases', {});
  } catch (error) { showMessage(error.message); return; }
  finally { setBusy(false); }
  showMessage('नया काल्पनिक नमूना जोड़ा गया।');
  await openCase(data.case.id, true, false);
});
// Authentication configuration is public and the password form remains usable
// if the optional provider is unconfigured or temporarily unavailable.
fetch(root + '/api/auth/config').then((response) => response.ok ? response.json() : null)
  .then((config) => { if (config && config.google_enabled === true) $('#google-login').hidden = false; })
  .catch(() => {});
loadCases().catch((error) => {
  if (error.status !== 401) showMessage(error.message);
});
