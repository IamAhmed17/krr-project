'use strict';
const $ = (q, root = document) => root.querySelector(q);
const $$ = (q, root = document) => [...root.querySelectorAll(q)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const icon = name => `<svg aria-hidden="true"><use href="#i-${name}"/></svg>`;
const short = s => String(s ?? '').split(/[#/]/).pop();
const fmt = n => Number(n).toLocaleString();
const state = {health:null, view:'chat', messages:[], conversations:[], conversationId:crypto.randomUUID(), busy:false, retrieval:null, tab:'evidence', queryId:'Q01', queryData:null, catalog:[], graph:null, graphEntity:'CHEMBL39451', zoom:1, evalResult:null, evalTimer:null};
try { state.conversations = JSON.parse(localStorage.getItem('neurolead.conversations') || '[]'); } catch {}

async function api(url, options = {}) {
  const r = await fetch(url, {...options, headers:{'Content-Type':'application/json',...options.headers}});
  let data;
  try { data = await r.json(); } catch { throw new Error('The server returned an unreadable response.'); }
  if (!r.ok) {
    const detail = data.detail;
    const e = new Error(typeof detail === 'string' ? detail : detail?.message || 'The request could not be completed.');
    e.retrieval = detail?.retrieval; e.status = r.status; throw e;
  }
  return data;
}
function toast(text) { $('#toast').textContent = text; $('#toast').classList.add('visible'); clearTimeout(toast.timer); toast.timer=setTimeout(()=>$('#toast').classList.remove('visible'),4500); }
function switchView(view, preserveGraph=false) {
  state.view=view; $$('.view').forEach(x=>x.classList.toggle('active',x.id===`view-${view}`));
  $$('.nav-item').forEach(x=>x.classList.toggle('active',x.dataset.view===view));
  $('#page-name').textContent = {chat:'Research chat',explorer:'Graph explorer',ontology:'Ontology',queries:'Query lab',evaluation:'Evaluation',guide:'How to use',about:'Project & sources'}[view];
  $('#sidebar').classList.remove('open');
  if(view==='explorer') { searchEntities(); if(!preserveGraph) loadGraph(state.graphEntity); }
  if(view==='queries' && !state.queryData) loadQuery(state.queryId);
  if(view==='evaluation') loadEvaluation();
  if(view==='about') loadAbout();
  if(view==='ontology') loadOntology();
}
document.addEventListener('click', e => {
  const modeButton=e.target.closest('[data-answer-mode]'); if(modeButton) setAnswerMode(modeButton.dataset.answerMode);
  const demo=e.target.closest('[data-demo-mode]'); if(demo && !state.busy) { setAnswerMode(demo.dataset.demoMode); switchView('chat'); $('#question').value='Which observations lack assay provenance in the imported graph?'; $('#question').focus(); }
  const guideTrace=e.target.closest('[data-guide-trace]'); if(guideTrace) { state.graphEntity=guideTrace.dataset.guideTrace; switchView('explorer'); }
  const mobileTab=e.target.closest('[data-mobile-tab]'); if(mobileTab && ['evidence','query','context'].includes(mobileTab.dataset.mobileTab)) { state.tab=mobileTab.dataset.mobileTab;renderEvidence();refreshMobileEvidence(); }
  const nav=e.target.closest('[data-view]'); if(nav) switchView(nav.dataset.view);
  const suggestion=e.target.closest('[data-question]'); if(suggestion) { $('#question').value=suggestion.dataset.question; submitQuestion(); }
  const trace=e.target.closest('[data-trace]'); if(trace && state.retrieval) { openEvidencePath(state.retrieval.paths,Number(trace.dataset.trace)); }
  const node=e.target.closest('[data-node]'); if(node) { state.graphEntity=node.dataset.node; switchView('explorer'); }
});
$('#menu-toggle').addEventListener('click',()=>$('#sidebar').classList.toggle('open'));
$('#refresh-health').addEventListener('click',()=>loadHealth(true));
async function loadHealth(notify=false) {
  try {
    const data=await api('/api/health'); state.health=data;
    $('#graph-status').innerHTML=`<i></i>${esc(data.graph.backend)} connected`;
    $('#graph-status').classList.remove('offline');
    $('#hero-stats').innerHTML=`<span>${fmt(data.graph.compounds)} compound records</span><span>${fmt(data.graph.measurements)} observations</span><span>${fmt(data.graph.explicit_triples)} explicit triples</span>`;
    $('#model-caption').textContent=data.llm.ready ? `${data.llm.model} · Connected` : 'Model offline · Graph retrieval is available';
    $('#guide-model-status').textContent=data.llm.ready ? `LLM connected: ${data.llm.model}. Both answer modes use this model; KG + RAG also supplies retrieved graph evidence.` : 'LLM offline. You can inspect the graph, queries, and saved evaluation now. Connect the model before trying either chat mode.';
    if(notify) toast(data.llm.ready ? 'Graph and language model are connected.' : 'Graph connected. Start or configure the language model.');
  } catch(e) { $('#graph-status').innerHTML='<i></i>Server unavailable'; $('#graph-status').classList.add('offline'); $('#model-caption').textContent='Cannot reach the application server'; $('#guide-model-status').textContent='The application server is unavailable. Reconnect before running the demonstration.'; if(notify)toast(e.message); }
}
function updateModeUI() {
  const grounded=$('#chat-mode').value==='kg_grounded';
  $$('[data-answer-mode]').forEach(b=>{b.setAttribute('aria-pressed',String(b.dataset.answerMode===$('#chat-mode').value)); b.disabled=state.busy;});
  $('#mode-title').textContent=grounded?'KG + RAG · Answer with graph evidence':'LLM only · Answer without graph retrieval';
  $('#mode-description').textContent=grounded?'Retrieve BACE1 facts and reasoning paths, then ask the LLM to explain them with evidence citations.':'Ask the same language model using its learned knowledge. Our graph, SPARQL results, and evidence are not supplied.';
  const steps=grounded?['Question','Graph retrieval','LLM','Answer + evidence']:['Question','LLM','Generated answer'];
  $('#mode-flow').innerHTML=steps.map(esc).map(s=>`<span>${s}</span>`).join('<b aria-hidden="true">→</b>');
  $('#composer-source').textContent=grounded?'KG + RAG · Your BACE1 graph':'LLM only · No graph context';
}
function setAnswerMode(mode) {
  if(!['kg_grounded','llm_only'].includes(mode)||state.busy)return;
  $('#chat-mode').value=mode;state.retrieval=null;$('#mobile-evidence')?.remove();updateModeUI();renderEvidence();
}
function renderRecent() {
  $('#recent-list').innerHTML=state.conversations.length ? state.conversations.slice(0,5).map(c=>`<button class="recent-item" data-conversation="${esc(c.id)}">${esc(c.title)}</button>`).join('') : '<p class="quiet small">Your research starts here.</p>';
}
$('#recent-list').addEventListener('click',e=>{
  const button=e.target.closest('[data-conversation]'); if(!button || state.busy)return;
  const c=state.conversations.find(x=>x.id===button.dataset.conversation); if(!c)return;
  state.conversationId=c.id; state.messages=c.messages; state.retrieval=[...c.messages].reverse().find(m=>m.retrieval)?.retrieval || null;
  renderMessages(); renderEvidence(); switchView('chat');
});
function saveConversation() {
  if(!state.messages.length)return;
  const old=state.conversations.findIndex(x=>x.id===state.conversationId); if(old>=0)state.conversations.splice(old,1);
  const messages=state.messages.slice(-12).map(m=>({...m, retrieval:m.retrieval?{...m.retrieval,rows:m.retrieval.rows.slice(0,50),cached_sample:m.retrieval.rows.length>50}:null}));
  state.conversations.unshift({id:state.conversationId,title:state.messages.find(m=>m.role==='user')?.content || 'Research conversation',messages});
  state.conversations=state.conversations.slice(0,5);
  try { localStorage.setItem('neurolead.conversations',JSON.stringify(state.conversations)); } catch { /* Conversation remains in memory if browser storage is full. */ }
  renderRecent();
}
$('#new-chat').addEventListener('click',()=>{if(state.busy)return;state.messages=[];state.conversationId=crypto.randomUUID();state.retrieval=null;renderMessages();renderEvidence();switchView('chat');$('#question').focus();});
function formatAnswer(text) {
  return esc(text).replace(/\*\*([^*]+)\*\*/g,'<strong>$1</strong>').replace(/\[(E\d+)\]/g,'<button class="evidence-chip citation" data-citation="$1">$1</button>');
}
function renderMessages() {
  $('#welcome').classList.toggle('hidden',state.messages.length>0);
  $('#messages').innerHTML=state.messages.map((m,index)=>m.role==='user' ? `<article class="message user"><div class="user-bubble">${esc(m.content)}</div></article>` : `<article class="message assistant"><div class="assistant-heading"><span class="assistant-logo">${icon('graph')}</span><strong>NeuroLead</strong><span>${esc(m.generation?.mode==='llm_only'?'LLM only':m.generation?'KG + RAG':'Evidence retrieval')}</span></div>${m.retrieval?.readable_facts?.length?`<details class="graph-fact-summary" ${m.warnings?.length?'open':''}><summary>Verified graph result · ${esc(m.retrieval.plan.title)}</summary><div>${m.retrieval.readable_facts.map(line=>`<p>${esc(line)}</p>`).join('')}</div></details>`:''}<div class="generated-label">${m.generation?'Generated explanation':'Connection / retrieval status'}</div><div class="answer-text">${formatAnswer(m.content)}</div>${m.warnings?.length?`<div class="message-warning">${m.warnings.map(esc).join('<br>')}</div>`:''}<div class="message-meta">${m.retrieval?`<button class="evidence-chip inspect" data-message="${index}">${icon('graph')}${m.retrieval.evidence.length} evidence entries</button><button class="evidence-chip results-button" data-message="${index}">${fmt(m.retrieval.total_rows)} result rows</button>`:''}${(m.generation?.evidence_ids||[]).map(id=>`<button class="evidence-chip citation" data-citation="${esc(id)}">${esc(id)}</button>`).join('')}${m.generation?`<span class="quiet">${esc(m.generation.model)} · ${(m.generation.elapsed_ms/1000).toFixed(1)}s</span>`:''}<button class="icon-btn copy-answer" data-message="${index}" aria-label="Copy answer">${icon('copy')}</button></div></article>`).join('');
  if(state.busy)$('#messages').insertAdjacentHTML('beforeend',`<div class="message" id="pending"><div class="assistant-heading"><span class="assistant-logo">${icon('graph')}</span><strong>NeuroLead</strong></div><div class="pending"><span class="spinner"></span><span id="pending-text">${$('#chat-mode').value==='kg_grounded'?'Retrieving graph evidence…':'Asking the language model without graph context…'}</span></div></div>`);
  requestAnimationFrame(()=>{$('#chat-scroll').scrollTop=$('#chat-scroll').scrollHeight;});
}
$('#messages').addEventListener('click',async e=>{
  const b=e.target.closest('[data-message]'); if(b) {
    const m=state.messages[Number(b.dataset.message)];
    if(b.classList.contains('copy-answer')){await navigator.clipboard.writeText(m.content);toast('Answer copied.');return;}
    state.retrieval=m.retrieval;state.tab='evidence';renderEvidence();
    if(innerWidth<=650) { showMobileEvidence(m.retrieval); }
  }
  const citation=e.target.closest('[data-citation]'); if(citation) { state.tab='evidence';renderEvidence(); const target=$(`[data-evidence="${citation.dataset.citation}"]`);target?.scrollIntoView({behavior:'smooth',block:'center'}); if(innerWidth<=650)showMobileEvidence(state.retrieval); }
});
function showMobileEvidence(r) {
  const existing=$('#mobile-evidence'); if(existing){existing.remove();return;}
  state.retrieval=r;state.tab='evidence';renderEvidence();
  const box=document.createElement('div');box.id='mobile-evidence';box.className='panel';box.style.cssText='position:fixed;inset:85px 15px 20px;z-index:50;overflow:auto;padding:20px;background:white;box-shadow:0 0 0 100vmax #153f3866';
  box.innerHTML=`<div class="panel-heading"><strong>Retrieved evidence</strong><button class="icon-btn" id="close-mobile-evidence" aria-label="Close evidence">${icon('close')}</button></div><div class="tabs" role="tablist" aria-label="Mobile evidence inspector"><button class="tab" role="tab" data-mobile-tab="evidence">Evidence</button><button class="tab" role="tab" data-mobile-tab="query">SPARQL</button><button class="tab" role="tab" data-mobile-tab="context">Context</button></div><div id="mobile-evidence-content"></div>`;
  document.body.append(box);$('#close-mobile-evidence').onclick=()=>box.remove();refreshMobileEvidence();
}
function refreshMobileEvidence() {
  const content=$('#mobile-evidence-content');if(!content)return;
  content.innerHTML=$('#evidence-body').innerHTML;
  $$('[data-mobile-tab]').forEach(b=>{const selected=b.dataset.mobileTab===state.tab;b.classList.toggle('active',selected);b.setAttribute('aria-selected',String(selected));});
}
async function submitQuestion() {
  const question=$('#question').value.trim();if(question.length<2||state.busy)return;
  const history=state.messages.slice(-8).map(m=>({role:m.role,content:m.content.slice(0,5000)}));
  const mode=$('#chat-mode').value;
  state.retrieval=null;state.tab='evidence';state.messages.push({role:'user',content:question});state.busy=true;$('#send').disabled=true;$('#question').value='';$('#question').style.height='auto';updateModeUI();renderEvidence();renderMessages();
  const payload={question,history,mode};
  try {
    if(mode==='kg_grounded') {
      state.retrieval=await api('/api/retrieve',{method:'POST',body:JSON.stringify(payload)});renderEvidence();
      if($('#pending-text'))$('#pending-text').textContent='Evidence retrieved. Generating the explanation…';
    } else if($('#pending-text'))$('#pending-text').textContent='Asking the language model without graph context…';
    const result=await api('/api/chat',{method:'POST',body:JSON.stringify(payload)});
    state.retrieval=result.retrieval;
    state.messages.push({role:'assistant',content:result.generation.answer,generation:result.generation,retrieval:result.retrieval,warnings:result.generation.warnings});
  } catch(e) {
    if(e.retrieval)state.retrieval=e.retrieval;
    state.messages.push({role:'assistant',content:e.message,retrieval:mode==='kg_grounded'?state.retrieval:null,warnings:['No LLM answer was produced. Any displayed evidence is retrieved graph data.']});
  } finally {state.busy=false;$('#send').disabled=false;updateModeUI();renderMessages();renderEvidence();saveConversation();}
}
$('#chat-form').addEventListener('submit',e=>{e.preventDefault();submitQuestion();});
$('#question').addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();submitQuestion();}});
$('#question').addEventListener('input',()=>{$('#question').style.height='auto';$('#question').style.height=Math.min($('#question').scrollHeight,130)+'px';});
$('#export-chat').addEventListener('click',()=>{if(!state.messages.length){toast('Start a conversation first.');return;}const b=new Blob([JSON.stringify({exported_at:new Date().toISOString(),messages:state.messages},null,2)],{type:'application/json'});const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='neurolead-conversation.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);});

$$('.tab').forEach(b=>b.addEventListener('click',()=>{state.tab=b.dataset.tab;renderEvidence();}));
function traceHTML(path) {
  return `<div class="trace-chain">${path.edges.map((edge,index)=>`${index===0?`<button class="trace-node" data-node="${esc(edge.subject)}">${esc(short(edge.subject))}</button>`:''}<div class="trace-edge">${esc(edge.label)}</div><button class="trace-node" data-node="${esc(edge.object)}">${esc(short(edge.object))}</button>`).join('')}</div>${path.conclusion?`<p style="margin-top:10px">Inferred: ${esc(path.conclusion.subject_label)} → ${esc(path.conclusion.label)} → ${esc(path.conclusion.object_label)}</p>`:''}`;
}
function evidenceHTML(r) {
  if(!r)return '<div class="empty-state">No evidence retrieved yet.</div>';
  if(r.status==='insufficient_evidence')return `<div class="evidence-summary"><strong>Insufficient graph evidence</strong><p>${esc(r.reason)}</p></div>`;
  let html=`<div class="evidence-summary"><strong>${esc(r.plan.title)}</strong><p>${fmt(r.total_rows)} result rows · ${r.retrieval_ms} ms retrieval<br>${esc(r.plan.method)}</p></div>`;
  r.evidence.forEach((e,index)=>{
    html+=`<article class="evidence-card" data-evidence="${esc(e.id)}"><header><span class="evidence-id">${esc(e.id)}</span>${esc(e.title)}</header><span class="kind-tag ${e.kind==='explicit'?'explicit':''}">${esc(e.kind.replace('_',' '))}</span>`;
    if(index===0) {
      const f=e.facts;const hidden=new Set(['results','representative_rows','entity','query','operation']);
      if(r.readable_facts)html+='<div style="margin-top:12px">'+r.readable_facts.map(line=>`<p style="margin:9px 0">${esc(line)}</p>`).join('')+'</div>';else html+='<div style="margin-top:10px">'+Object.entries(f).filter(([k])=>!hidden.has(k)).map(([k,v])=>`<p style="margin:7px 0"><strong style="font-size:8px;color:#72885e">${esc(k.replaceAll('_',' '))}</strong><br>${esc(v===null?'No activity cutoff':typeof v==='object'?JSON.stringify(v):v)}</p>`).join('')+'</div>';
    } else if(r.paths[index-1])html+=traceHTML(r.paths[index-1])+`<button class="text-btn" data-trace="${index-1}">Open this evidence path ${icon('arrow')}</button>`;
    html+=`<p style="margin-top:12px;font-size:8px">${esc(e.source)}<br>${esc(e.file)}</p></article>`;
  });
  if(r.rows.length)html+=`<details class="evidence-card"><summary style="font-size:10px;cursor:pointer">Retrieved table (${fmt(r.total_rows)} rows)</summary><div class="table-scroll" style="margin-top:12px">${tableHTML(r.rows.slice(0,25),r.columns)}</div><p>${r.cached_sample?'Restored conversation contains a saved sample. Run the question again for live results.':r.rows.length>25?'First 25 rows shown. Full current retrieval is included when you export this conversation.':'All retrieved rows shown.'}</p></details>`;
  return html;
}
const emptyInspector=$('#evidence-body').innerHTML;
function renderEvidence() {
  $$('.tab').forEach(x=>x.classList.toggle('active',x.dataset.tab===state.tab));
  $('#evidence-count').textContent=state.retrieval?.evidence.length || 0;
  if(!state.retrieval){$('#evidence-body').innerHTML=$('#chat-mode').value==='llm_only'?'<div class="evidence-empty"><h3>LLM only: no graph retrieval</h3><p>This mode does not run a graph query or supply graph evidence to the model. Switch to KG + RAG to inspect retrieved facts, SPARQL, and model context.</p><button class="text-btn" data-view="guide">How the modes differ →</button></div>':emptyInspector;return;}
  const r=state.retrieval;
  if(state.tab==='evidence')$('#evidence-body').innerHTML=evidenceHTML(r);
  else if(state.tab==='query')$('#evidence-body').innerHTML=`<p class="quiet small">Executed at question time. Only validated entity IDs and numerical parameters are inserted.</p><pre class="code-block">${esc(r.sparql || 'No query was executed: insufficient graph scope.')}</pre>`;
  else $('#evidence-body').innerHTML=`<p class="quiet small">This is the graph context passed to the language model.${r.context_truncated?' Long context was truncated as indicated below.':''}</p><pre class="code-block">${esc(r.context)}</pre>`;
}
function tableHTML(rows, columns=null) {
  if(!rows.length)return '<div class="empty-state">No matching rows in the selected graph.</div>';
  columns=columns || [...new Set(rows.flatMap(r=>Object.keys(r)))];
  const cell=value=>String(value||'').startsWith('https://w3id.org/neurolead/resource/')?`<button class="node-link" data-node="${esc(value)}">${esc(short(value))}</button>`:esc(value??'—');
  return `<table><thead><tr>${columns.map(c=>`<th>${esc(c)}</th>`).join('')}</tr></thead><tbody>${rows.map(r=>`<tr>${columns.map(c=>`<td>${cell(r[c])}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
}

let searchTimer;
$('#entity-search').addEventListener('input',()=>{clearTimeout(searchTimer);searchTimer=setTimeout(searchEntities,180);});
$('#entity-kind').addEventListener('change',searchEntities);
async function searchEntities() {
  try {const rows=await api(`/api/entities?search=${encodeURIComponent($('#entity-search').value)}&kind=${encodeURIComponent($('#entity-kind').value)}`);$('#entity-list').innerHTML=rows.length?rows.map(n=>`<button class="entity-item ${n.id===state.graphEntity?'selected':''}" data-entity="${esc(n.id)}"><strong>${esc(n.short)}</strong><span>${esc(n.kind)} · ${esc(n.label)}</span></button>`).join(''):'<div class="empty-state">No matching record.</div>';}catch(e){toast(e.message);}
}
$('#entity-list').addEventListener('click',e=>{const b=e.target.closest('[data-entity]');if(b)loadGraph(b.dataset.entity);});
$('#graph-depth').addEventListener('change',()=>loadGraph(state.graphEntity));
$('#graph-zoom-in').onclick=()=>{state.zoom=Math.min(2.5,state.zoom*1.2);drawGraph();};
$('#graph-zoom-out').onclick=()=>{state.zoom=Math.max(.45,state.zoom/1.2);drawGraph();};
$('#graph-fit').onclick=()=>{state.zoom=1;drawGraph();};
async function loadGraph(entity) {
  state.graphEntity=entity;
  try {
    const [graph,detail]=await Promise.all([api(`/api/graph?entity=${encodeURIComponent(entity)}&depth=${$('#graph-depth').value}`),api(`/api/entity?uri=${encodeURIComponent(entity)}`)]);
    state.graph=graph;state.zoom=1;
    $('#graph-title').textContent=detail.short;$('#graph-subtitle').textContent=`${graph.nodes.length} entities · ${graph.edges.length} explicit relationships`;
    drawGraph();renderDetail(detail);$$('.entity-item').forEach(b=>b.classList.toggle('selected',b.dataset.entity===entity));
  }catch(e){toast(e.message);}
}
function drawGraph() {
  if(!state.graph)return;const {nodes,edges}=state.graph;
  const cols={compound:0,measurement:1,profile:1,assay:2,target:3,publication:3,organism:4,dataset:4,class:4};
  const groups={};nodes.forEach(n=>{const c=cols[n.kind]??4;(groups[c]??=[]).push(n);});
  const h=Math.max(440,...Object.values(groups).map(g=>g.length*85+70));const w=1080;const pos={};
  Object.entries(groups).forEach(([col,group])=>group.forEach((n,i)=>{pos[n.id]={x:85+Number(col)*225,y:(i+1)*h/(group.length+1)};}));
  const colors={compound:'#447d6f',measurement:'#bc9161',profile:'#8b9a67',assay:'#718baf',target:'#8f7c9a',publication:'#8f7c9a',organism:'#8b9a67',dataset:'#83967d',class:'#8994a3'};
  const paths=edges.map(e=>{const a=pos[e.subject],b=pos[e.object];if(!a||!b)return '';const dx=(b.x-a.x)*.45 || 70;const d=`M ${a.x+45} ${a.y} C ${a.x+45+dx} ${a.y}, ${b.x-45-dx} ${b.y}, ${b.x-45} ${b.y}`;return `<g><path d="${d}" fill="none" stroke="#cbd7c4" stroke-width="1.2" marker-end="url(#arrow)"/><text x="${(a.x+b.x)/2}" y="${(a.y+b.y)/2-7}" text-anchor="middle" fill="#9aaa8c" font-size="9" stroke="#fcfdfb" stroke-width="3" paint-order="stroke">${esc(e.label)}</text></g>`;}).join('');
  const circles=nodes.map(n=>{const p=pos[n.id],c=colors[n.kind]||'#859777';return `<g class="graph-node" data-graph-node="${esc(n.id)}" tabindex="0" role="button" aria-label="Inspect ${esc(n.short)}" style="cursor:pointer"><rect x="${p.x-66}" y="${p.y-23}" width="132" height="46" rx="9" fill="white" stroke="${c}" stroke-width="${n.id===state.graphEntity?'2':'1'}"/><circle cx="${p.x-53}" cy="${p.y-8}" r="3" fill="${c}"/><text x="${p.x-44}" y="${p.y-5}" fill="${c}" font-size="8">${esc(n.kind.toUpperCase())}</text><text x="${p.x}" y="${p.y+12}" text-anchor="middle" fill="#54674c" font-size="10">${esc(n.short.length>20?n.short.slice(0,18)+'…':n.short)}</text></g>`;}).join('');
  const vw=w/state.zoom,vh=h/state.zoom;
  $('#graph-canvas').innerHTML=`<svg viewBox="${(w-vw)/2} ${(h-vh)/2} ${vw} ${vh}" aria-label="Knowledge graph relationships"><defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M 0 1 L 7 4 L 0 7" fill="none" stroke="#c0cfb7" stroke-width="1.1"/></marker></defs>${paths}${circles}</svg>`;
  const svg=$('#graph-canvas>svg');let dragging=null;
  svg.addEventListener('pointerdown',e=>{if(e.target.closest('[data-graph-node]'))return;dragging={x:e.clientX,y:e.clientY,box:[...svg.viewBox.baseVal? [svg.viewBox.baseVal.x,svg.viewBox.baseVal.y,svg.viewBox.baseVal.width,svg.viewBox.baseVal.height]:[0,0,w,h]]};svg.setPointerCapture(e.pointerId);});
  svg.addEventListener('pointermove',e=>{if(!dragging)return;const rect=svg.getBoundingClientRect(),b=dragging.box;svg.setAttribute('viewBox',`${b[0]-(e.clientX-dragging.x)*b[2]/rect.width} ${b[1]-(e.clientY-dragging.y)*b[3]/rect.height} ${b[2]} ${b[3]}`);});
  svg.addEventListener('pointerup',()=>dragging=null);svg.addEventListener('pointercancel',()=>dragging=null);
  svg.addEventListener('click',async e=>{const n=e.target.closest('[data-graph-node]');if(n){try{renderDetail(await api(`/api/entity?uri=${encodeURIComponent(n.dataset.graphNode)}`));}catch(err){toast(err.message);}}});
  svg.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();e.target.dispatchEvent(new MouseEvent('click',{bubbles:true}));}});
}
function renderDetail(d) {
  $('#entity-detail').innerHTML=`<div style="display:flex;justify-content:space-between;gap:15px"><div><h3>${esc(d.label)}</h3><span class="uri">${esc(d.id)}</span></div><button class="text-btn" id="ask-entity">Ask about this record ${icon('arrow')}</button></div><div class="property-grid">${d.properties.map(p=>`<div><dt>${esc(p.label)}</dt><dd>${esc(p.object)}</dd></div>`).join('')}</div><div class="message-meta" style="padding-left:0">${d.source?`<span class="quiet small">Source: ${esc(d.source.file)} · Record ${esc(d.source.record)}${d.source.csv_row?' · CSV row '+d.source.csv_row:''}</span>`:''}${d.types.map(t=>`<span class="evidence-chip">${esc(t)}</span>`).join('')}<button class="text-btn" id="center-entity">Center graph here</button></div>`;
  $('#ask-entity').onclick=()=>{$('#question').value=`Show the evidence for ${d.short}`;switchView('chat');submitQuestion();};
  $('#center-entity').onclick=()=>loadGraph(d.id);
  if(['compound','measurement','assay'].includes(d.kind)) {
    const actions=document.createElement('div');actions.className='message-meta';actions.style.paddingLeft='0';
    actions.innerHTML='<button class="evidence-chip" id="trace-publication">Trace to publications</button><button class="evidence-chip" id="trace-target">Trace to targets</button>';
    $('#entity-detail').append(actions);
    const trace=async destination=>{try{const r=await api('/api/reason',{method:'POST',body:JSON.stringify({entity:d.id,destination})});if(!r.paths.length){toast('No explicit path to that destination exists in this snapshot.');return;}openEvidencePath(r.paths,0,r.total_paths);}catch(e){toast(e.message);}};
    $('#trace-publication').onclick=()=>trace('publication');$('#trace-target').onclick=()=>trace('target');
  }

}


function openEvidencePath(paths,index=0,total=null) {
  state.graph=paths[index];state.zoom=1;switchView('explorer',true);drawGraph();
  $('#graph-title').textContent='Verified reasoning path';
  $('#graph-subtitle').textContent=`${paths[index].hops} hops · Path ${index+1} of ${total||paths.length} · Every edge is explicit`;
  $('#entity-detail').innerHTML=`<h3>Complete evidence path</h3><p class="quiet small">Intermediate entities are retained. This is graph traversal, not a predicted relationship.</p>${traceHTML(paths[index])}<div class="message-meta" style="padding-left:0"><button class="text-btn" id="path-previous" ${index===0?'disabled':''}>Previous path</button><button class="text-btn" id="path-next" ${index+1>=paths.length?'disabled':''}>Next path</button><button class="text-btn" id="path-reset">Return to neighborhood</button></div>`;
  $('#path-previous').onclick=()=>openEvidencePath(paths,index-1,total);$('#path-next').onclick=()=>openEvidencePath(paths,index+1,total);$('#path-reset').onclick=()=>loadGraph(state.graphEntity);
}

async function loadCatalog(){state.catalog=await api('/api/catalog');$('#query-list').innerHTML=state.catalog.map(c=>`<button class="query-item" data-query="Q${c.id.slice(2)}"><span>Q${c.id.slice(2)}</span><div>${esc(c.question)}</div></button>`).join('');}
$('#query-list').addEventListener('click',e=>{const b=e.target.closest('[data-query]');if(b)loadQuery(b.dataset.query);});
async function loadQuery(id) {
  state.queryId=id;$('#run-query').disabled=true;
  try {const r=await api(`/api/queries/${id}?infer=${$('#query-infer').checked}`);state.queryData=r;$('#query-title').textContent=id;$('#query-question').textContent=r.question+(r.graph_scope?' '+r.graph_scope:'');$('#query-code').textContent=r.sparql;$$('.query-item').forEach(b=>b.classList.toggle('active',b.dataset.query===id));renderQueryResults(0);}catch(e){toast(e.message);}finally{$('#run-query').disabled=false;}
}
function renderQueryResults(page) {
  const r=state.queryData;if(!r)return;const size=25,total=r.rows.length,start=page*size;
  $('#query-result-count').textContent=`${fmt(total)} rows · inference ${r.infer?'enabled':'disabled'}`;
  $('#query-results').innerHTML=`<div class="table-scroll">${tableHTML(r.rows.slice(start,start+size))}</div><div class="table-footer"><span>${total?start+1:0}–${Math.min(start+size,total)} of ${fmt(total)} rows</span><span class="pager"><button id="query-prev" ${page===0?'disabled':''}>Previous</button><button id="query-next" ${start+size>=total?'disabled':''}>Next</button></span></div>`;
  $('#query-prev').onclick=()=>renderQueryResults(page-1);$('#query-next').onclick=()=>renderQueryResults(page+1);
}
$('#run-query').onclick=()=>loadQuery(state.queryId);$('#query-infer').onchange=()=>loadQuery(state.queryId);
$('#copy-query').onclick=async()=>{if(state.queryData){await navigator.clipboard.writeText(state.queryData.sparql);toast('SPARQL copied.');}};

async function loadEvaluation(){try{const data=await api('/api/evaluation');state.evalResult=data.result;renderEvaluation(data);if(data.progress.state==='running'&&!state.evalTimer)state.evalTimer=setInterval(loadEvaluation,3500);if(data.progress.state!=='running'&&state.evalTimer){clearInterval(state.evalTimer);state.evalTimer=null;}}catch(e){toast(e.message);}}
function assessmentHTML(a){
  let html=a.scope==='concept'?'<strong>General concept checks</strong><br>':'';
  html+=a.checks.map(c=>`${c.passed?'✓':'×'} ${esc(c.label)}`).join('<br>');
  if(a.graph_application_checks)html+='<br><strong>Graph illustration checks</strong><br>'+a.graph_application_checks.map(c=>`${c.passed?'✓':'×'} ${esc(c.label)}`).join('<br>');
  return html;
}
function renderEvaluation(data) {
  const result=data.result,s=result?.summary,p=data.progress;const running=p.state==='running';$('#run-evaluation').disabled=running||data.can_run===false;
  $('#run-evaluation').title=data.run_note||'';
  let hostingNote=$('#evaluation-hosting-note');
  if(!hostingNote){hostingNote=document.createElement('p');hostingNote.id='evaluation-hosting-note';hostingNote.className='quiet small';$('#evaluation-metrics').before(hostingNote);}
  hostingNote.textContent=[data.run_note,result?.question_set_note,result?.scoring_note].filter(Boolean).join(' ');hostingNote.hidden=!hostingNote.textContent;
  $('#evaluation-progress').classList.toggle('hidden',!running&&p.state!=='failed');
  $('#evaluation-progress').innerHTML=p.state==='failed'?`Experiment stopped: ${esc(p.error)}. Completed outputs are preserved.`:`${esc(p.current || 'Preparing')} · ${esc(p.phase || '')} · ${p.completed} / ${p.total} questions<div class="progress-track"><div style="width:${p.completed/p.total*100}%"></div></div>`;
  const metric=(label,value,caption,accent=false)=>`<div class="metric ${accent?'accent':''}"><div class="metric-label">${label}</div><div class="metric-value">${value??'—'}${value!=null?'<small>/ 10</small>':''}</div><div class="metric-caption">${caption}</div></div>`;
  $('#evaluation-metrics').innerHTML=metric('LLM-ONLY CORRECT',s?.correct_a,'Without graph context')+metric('KG-GROUNDED CORRECT',s?.correct_b,'With retrieved graph evidence',true)+metric('LLM-ONLY EVIDENCE',s?.evidence_a,'Graph-backed citations')+metric('KG-GROUNDED EVIDENCE',s?.evidence_b,'Retrieved citations available',true);
  if(!result){$('#evaluation-table').innerHTML='<div class="empty-state">Run the paired experiment to record actual answers.<br>No demonstration scores are prefilled.</div>';return;}
  const badge=(b)=>`<span class="score-pill ${b?'':'fail'}">${b?'Yes':'No'}</span>`;
  $('#evaluation-table').innerHTML=`<div class="table-scroll" style="max-height:none"><table><thead><tr><th>Question</th><th>Correct · A / B</th><th>Evidence · A / B</th><th>Inspect</th></tr></thead><tbody>${result.items.map((x,i)=>`<tr class="evaluation-row" data-eval="${i}" tabindex="0"><td><strong>${esc(x.cq)}</strong><br>${esc(x.question)}</td><td>${badge(x.assessment_a.correct)} / ${badge(x.assessment_b.correct)}</td><td>${badge(x.assessment_a.evidence_available)} / ${badge(x.assessment_b.evidence_available)}</td><td>↗</td></tr><tr class="hidden" id="eval-detail-${i}"><td colspan="4" style="padding:0"><div class="comparison-detail"><div class="comparison-grid"><div class="comparison-box"><h3>A · LLM only</h3><p>${esc(x.llm_only.answer)}</p><div class="rubric-list">${assessmentHTML(x.assessment_a)}</div></div><div class="comparison-box"><h3>B · KG-grounded</h3><p>${esc(x.kg_grounded.answer)}</p><div class="rubric-list">${assessmentHTML(x.assessment_b)}</div><button class="text-btn" data-eval-evidence="${i}">Inspect retrieved evidence ${icon('arrow')}</button></div></div><details style="margin-top:15px"><summary class="quiet small">Expected answer and generation settings</summary><pre class="code-block" style="margin-top:10px">${esc(JSON.stringify({expected:x.expected_answer,model:result.model,temperature:result.temperature,seed:result.seed,max_tokens:result.max_tokens},null,2))}</pre></details></div></td></tr>`).join('')}</tbody></table></div><div class="table-footer">${esc(result.model)} · temperature ${result.temperature} · seed ${result.seed} · ${esc(new Date(result.created_at).toLocaleString())}</div>`;
}
$('#evaluation-table').addEventListener('click',e=>{const b=e.target.closest('[data-eval]');if(b)$(`#eval-detail-${b.dataset.eval}`).classList.toggle('hidden');const evidence=e.target.closest('[data-eval-evidence]');if(evidence){state.retrieval=state.evalResult.items[Number(evidence.dataset.evalEvidence)].retrieval;renderEvidence();switchView('chat');if(innerWidth<=650)showMobileEvidence(state.retrieval);}});
$('#run-evaluation').onclick=async()=>{try{await api('/api/evaluation/run',{method:'POST'});loadEvaluation();}catch(e){toast(e.message);}};
async function loadReasoning(){try{const data=await api('/api/reasoning');$('#reasoning-results').innerHTML=data.checks.length?`<div class="reasoning-checks">${data.checks.map(c=>`<div class="reasoning-check"><strong>${esc(c.query)} · ${c.hops} hops ${c.passed?'✓':'×'}</strong><span>${c.path_answers} traversal answers<br>${c.reference_answers} reference answers</span></div>`).join('')}<div class="reasoning-check"><strong>Witness checks ${data.all_path_edges_explicit&&data.removed_edge_negative_control?'✓':'×'}</strong><span>Every edge exists<br>Removed-edge negative control</span></div></div>`:'<div class="empty-state">Run Source/evaluate_iteration2.py to save traversal validation.</div>';}catch(e){toast(e.message);}}
async function loadAbout(){try{const m=await api('/api/method'),g=state.health?.graph,l=state.health?.llm;$('#about-content').innerHTML=`<div class="about-grid"><article class="panel about-card"><h2>A graph-first research assistant.</h2><p>NeuroLead connects BACE1 compound records, observations, assays, targets and publications. It retrieves evidence at question time and asks the model to explain that evidence.</p><div class="architecture"><span>Question</span><b>→</b><span>Graph retrieval</span><b>→</b><span>Reasoning paths</span><b>→</b><span>LLM</span><b>→</b><span>Answer + evidence</span></div><div class="connection-state"><span>Graph backend</span><strong>${esc(g?.backend || 'Loading')}</strong></div><div class="connection-state"><span>Language model</span><strong>${esc(l?.display_model || l?.model || 'Not configured')}</strong></div><div class="connection-state"><span>Model connection</span><strong>${l?.ready?'Connected':'Offline'}</strong></div><div class="connection-state"><span>Knowledge model</span><strong>${g?.classes || '—'} classes · ${g?.object_properties || '—'} object properties</strong></div></article><article class="panel about-card"><h2>Reasoning you can inspect.</h2><p><strong>${esc(m.selected_option)}</strong></p><p>${esc(m.planner)}. ${esc(m.reasoning)}</p><p>${esc(m.retrieval)} ${esc(m.generation)}</p><p>Solid paths show explicit graph edges. Schema-derived conclusions are labeled separately. Generated text is always presented as a model response.</p></article><article class="panel about-card"><h2>Scope and limitations</h2><ul>${m.limits.map(x=>`<li>${esc(x)}</li>`).join('')}</ul></article><article class="panel about-card"><h2>Source snapshot</h2><p>MoleculeNet BACE: 1,513 compound records.<br>ChEMBL: 100 observations, 93 compounds, 12 assays and 8 publications.<br>Target: human BACE1, CHEMBL4822.</p><p>The source archives and their checksums are retained in Dataset. The model is not given access to the web during local generation.</p><p>Team krr-42-neurolead<br>Muhammad Ahmed · 24i-2536<br>Muzzammil Yasin · 24i-0115</p></article><article class="panel about-card" style="grid-column:1/-1"><h2>Research and implementation references</h2>${m.references.map(r=>`<div class="source-reference"><a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">${esc(r.title)} ↗</a><small>${esc(r.authors)} · ${r.year}</small><p>${esc(r.used_for)}</p></div>`).join('')}</article></div>`;}catch(e){toast(e.message);}}

updateModeUI();renderRecent();loadHealth();loadCatalog().catch(e=>toast(e.message));loadReasoning();
