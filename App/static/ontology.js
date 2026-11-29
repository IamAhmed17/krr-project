'use strict';
const ontologyState={data:null,loading:false,tab:'classes',query:'',selected:{}};
const ontologyNames={classes:'Classes',object_properties:'Object properties',data_properties:'Data properties',rules:'Rules & constraints'};
const ontologyHelp={
  Functional:'Each subject has at most one value for this property.',
  'Inverse functional':'Each value has at most one subject for this property.',
  Asymmetric:'If A links to B, B cannot link back to A using this property.',
  Irreflexive:'An entity cannot link to itself using this property.',
  Symmetric:'A link from A to B also implies the reverse link.',
  Transitive:'A link from A to B and B to C also implies a link from A to C.',
  Reflexive:'Each individual is related to itself using this property.'
};

async function loadOntology(force=false){
  if(ontologyState.loading)return;
  if(ontologyState.data&&!force){renderOntology();return;}
  ontologyState.loading=true;$('#ontology-status').textContent='Loading the ontology…';
  try{
    ontologyState.data=await api('/api/ontology');
    const d=ontologyState.data;
    for(const [tab,name] of Object.entries({classes:'Compound',object_properties:'hasMeasurement',data_properties:'pIC50'}))
      ontologyState.selected[tab]=(d[tab].find(x=>x.name===name)||d[tab][0])?.id;
    $('#ontology-status').textContent=`${d.version} · Read only · Source: ${d.source}`;
    $('#ontology-stats').innerHTML=[['Classes',d.counts.classes],['Object properties',d.counts.object_properties],['Data properties',d.counts.data_properties],['Schema statements',d.counts.schema_triples]].map(([label,value])=>`<div><strong>${value}</strong><span>${label}</span></div>`).join('');
    renderOntology();
  }catch(e){$('#ontology-status').innerHTML=`${esc(e.message)} <button class="text-btn" data-ontology-retry>Retry</button>`;}
  finally{ontologyState.loading=false;}
}

function ontologyMatches(row){
  const text=[row.name,row.description,row.id,...(row.domains||[]).map(x=>x.name),...(row.ranges||[]).map(x=>x.name)].join(' ').toLowerCase();
  return ontologyState.query.toLowerCase().split(/\s+/).every(word=>text.includes(word));
}
function ontologyLink(term){
  const d=ontologyState.data,exists=[...d.classes,...d.object_properties,...d.data_properties].some(x=>x.id===term.id);
  return exists?`<button class="ontology-link" data-ontology-link="${esc(term.id)}">${esc(term.name)}</button>`:`<span>${esc(term.name)}</span>`;
}
function ontologyTerms(terms,empty='None declared'){
  return terms.length?terms.map(ontologyLink).join('<span class="ontology-separator"> · </span>'):`<span class="quiet">${esc(empty)}</span>`;
}
function renderOntology(){
  if(!ontologyState.data)return;
  const {data:d,tab}=ontologyState;
  $$('[data-ontology-tab]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.ontologyTab===tab)));
  $('#ontology-layout').classList.toggle('hidden',tab==='rules');
  $('#ontology-rules').classList.toggle('hidden',tab!=='rules');
  if(tab==='rules'){renderOntologyRules();return;}
  const rows=d[tab],matches=rows.filter(ontologyMatches);
  if(!matches.some(x=>x.id===ontologyState.selected[tab]))ontologyState.selected[tab]=matches[0]?.id;
  $('#ontology-list-heading').textContent=`${tab==='classes'?'Class hierarchy':ontologyNames[tab]} · ${matches.length} / ${rows.length}`;
  if(tab==='classes'){
    const byId=new Map(rows.map(x=>[x.id,x])),allowed=new Set(matches.map(x=>x.id));
    function includeParents(id,seen=new Set()){
      if(seen.has(id))return;seen.add(id);
      for(const parent of byId.get(id)?.parents||[])if(byId.has(parent.id)){allowed.add(parent.id);includeParents(parent.id,seen);}
    }
    matches.forEach(x=>includeParents(x.id));
    function branch(row,seen=new Set()){
      if(!allowed.has(row.id)||seen.has(row.id))return '';
      const next=new Set(seen);next.add(row.id);
      const children=rows.filter(x=>x.parents.some(p=>p.id===row.id));
      const nested=children.map(x=>branch(x,next)).join('');
      return `<li><button class="ontology-term ${row.id===ontologyState.selected[tab]?'selected':''}" data-ontology-id="${esc(row.id)}"><span class="ontology-node-dot"></span>${esc(row.name)}</button>${nested?`<ul>${nested}</ul>`:''}</li>`;
    }
    const roots=rows.filter(x=>!x.parents.some(parent=>byId.has(parent.id)));
    $('#ontology-list').innerHTML=matches.length?`<ul class="ontology-tree">${roots.map(x=>branch(x)).join('')}</ul>`:'<p class="empty-state">No matching classes.</p>';
  }else{
    $('#ontology-list').innerHTML=matches.length?matches.map(row=>`<button class="ontology-term ontology-property ${row.id===ontologyState.selected[tab]?'selected':''}" data-ontology-id="${esc(row.id)}"><strong>${esc(row.name)}</strong><span>${esc(row.domains.map(x=>x.name).join(', ')||'Any class')} → ${esc(row.ranges.map(x=>x.name).join(', ')||'No declared range')}</span></button>`).join(''):'<p class="empty-state">No matching properties.</p>';
  }
  renderOntologyDetail(rows.find(x=>x.id===ontologyState.selected[tab]));
}

function renderOntologyDetail(row){
  const box=$('#ontology-detail');
  if(!row){box.innerHTML='<p class="empty-state">Select another category or clear the search.</p>';return;}
  const isClass=ontologyState.tab==='classes';
  let html=`<span class="eyebrow">${isClass?'CLASS':row.kind==='object'?'OBJECT PROPERTY':'DATA PROPERTY'}</span><h2>${esc(row.name)}</h2><p class="ontology-uri">${esc(row.id)}</p>`;
  if(row.description)html+=`<p class="ontology-description">${esc(row.description)}</p>`;
  if(isClass){
    html+=`<dl class="ontology-fields"><div><dt>Subclass of</dt><dd>${ontologyTerms(row.parents,'Top-level class in this schema')}</dd></div><div><dt>Disjoint with</dt><dd>${ontologyTerms(row.disjoint_with)}</dd></div></dl>`;
    html+=`<div class="ontology-instance-counts"><div><strong>${fmt(row.explicit_instances)}</strong><span>Explicit type assertions</span></div><div><strong>${fmt(row.inferred_instances)}</strong><span>Members with inference</span></div></div><p class="ontology-footnote">The second count includes inherited class membership in the supplied reasoned graph.</p>`;
    if(row.restrictions.length)html+=`<h3>OWL restrictions</h3>${row.restrictions.map(r=>`<div class="ontology-axiom">${ontologyLink(r.property)} <code>${esc(r.operator)}</code> ${ontologyLink(r.value)}</div>`).join('')}`;
    html+=`<h3>Properties for this class</h3>${row.properties.length?`<ul class="ontology-applicable">${row.properties.map(p=>`<li>${ontologyLink(p.property)}<span>${p.kind==='object'?'Object':'Data'} property${p.inherited?' · inherited from '+esc(p.declared_on.map(x=>x.name).join(', ')):' · declared on this class'}</span></li>`).join('')}</ul>`:'<p class="quiet small">No property domain is declared on this class or its named parents.</p>'}`;
    if(row.examples.length)html+=`<h3>Example graph records</h3><div class="ontology-records">${row.examples.map(x=>`<button class="evidence-chip" data-node="${esc(x.id)}">${esc(x.short)} ${icon('arrow')}</button>`).join('')}</div>`;
  }else{
    html+=`<dl class="ontology-fields"><div><dt>Domain</dt><dd>${ontologyTerms(row.domains,'Any class · no domain declared')}</dd></div><div><dt>Range</dt><dd>${ontologyTerms(row.ranges,'No range declared')}</dd></div><div><dt>Subproperty of</dt><dd>${ontologyTerms(row.parent_properties)}</dd></div></dl>`;
    html+=`<h3>Characteristics</h3>${row.characteristics.length?row.characteristics.map(name=>`<div class="ontology-characteristic"><strong>${esc(name)}</strong><span>${esc(ontologyHelp[name]||'')}</span></div>`).join(''):'<p class="quiet small">No additional characteristic is asserted for this property.</p>'}`;
    if(row.chains.length)html+=`<h3>Property-chain rule</h3>${row.chains.map(chain=>`<div class="ontology-axiom">${chain.map(ontologyLink).join(' → ')}<br/><span>implies ${ontologyLink(row)}</span></div>`).join('')}`;
    if(row.examples.length)html+=`<h3>Examples from explicit data</h3><div class="ontology-examples">${row.examples.map(e=>`<div><button class="ontology-link" data-node="${esc(e.subject.id)}">${esc(e.subject.name)}</button><span>${esc(row.name)}</span>${e.object_id?`<button class="ontology-link" data-node="${esc(e.object_id)}">${esc(e.value)}</button>`:`<code>${esc(e.value)}</code>`}</div>`).join('')}</div>`;
  }
  box.innerHTML=html;
}

function renderOntologyRules(){
  const d=ontologyState.data,cards=[];
  for(const prop of d.object_properties.filter(ontologyMatches)){
    for(const chain of prop.chains)cards.push(`<article class="panel ontology-rule"><span class="eyebrow">PROPERTY CHAIN</span><h2>${esc(prop.name)}</h2><div class="ontology-axiom">${chain.map(ontologyLink).join(' → ')}<br/>implies ${ontologyLink(prop)}</div><p>${esc(prop.description)}</p></article>`);
    if(prop.parent_properties.length)cards.push(`<article class="panel ontology-rule"><span class="eyebrow">SUBPROPERTY INFERENCE</span><h2>${esc(prop.name)}</h2><p>A fact using ${ontologyLink(prop)} also supports ${ontologyTerms(prop.parent_properties)}.</p></article>`);
  }
  for(const cls of d.classes.filter(ontologyMatches))if(cls.restrictions.length)cards.push(`<article class="panel ontology-rule"><span class="eyebrow">CLASS RESTRICTION</span><h2>${esc(cls.name)}</h2>${cls.restrictions.map(r=>`<div class="ontology-axiom">${ontologyLink(r.property)} <code>${esc(r.operator)}</code> ${ontologyLink(r.value)}</div><p>The class has an existential target restriction. SHACL separately checks required source fields.</p>`).join('')}</article>`);
  const seen=new Set();
  for(const cls of d.classes.filter(ontologyMatches))for(const other of cls.disjoint_with){const key=[cls.id,other.id].sort().join('|');if(seen.has(key))continue;seen.add(key);cards.push(`<article class="panel ontology-rule"><span class="eyebrow">DISJOINT CLASSES</span><h2>${esc(cls.name)} and ${esc(other.name)}</h2><p>An individual cannot belong to both ${ontologyLink(cls)} and ${ontologyLink(other)} in a consistent ontology.</p></article>`);}
  $('#ontology-rules').innerHTML=`<div class="ontology-rules-intro"><h2>Rules from the ontology</h2><p>Subclass inheritance is visible in the class hierarchy. The rules below show declared property chains, subproperties and constraints. Functional means at most one value; two names are not automatically different individuals.</p></div><div class="ontology-rule-grid">${cards.join('')||'<p class="empty-state">No matching rules.</p>'}</div>`;
}

function selectOntologyTerm(id,related=false){
  const tab=['classes','object_properties','data_properties'].find(k=>ontologyState.data[k].some(x=>x.id===id));
  if(!tab)return;
  const row=ontologyState.data[tab].find(x=>x.id===id);
  if(related||tab!==ontologyState.tab||!ontologyMatches(row)){
    ontologyState.query='';
    $('#ontology-search').value='';
  }
  ontologyState.tab=tab;ontologyState.selected[tab]=id;renderOntology();
  if(innerWidth<760)$('#ontology-detail').scrollIntoView({behavior:'smooth',block:'start'});
}
document.addEventListener('click',e=>{
  const tab=e.target.closest('[data-ontology-tab]');
  if(tab&&ontologyState.data){ontologyState.tab=tab.dataset.ontologyTab;ontologyState.query='';$('#ontology-search').value='';renderOntology();}
  const term=e.target.closest('[data-ontology-id]');if(term)selectOntologyTerm(term.dataset.ontologyId);
  const link=e.target.closest('[data-ontology-link]');if(link)selectOntologyTerm(link.dataset.ontologyLink,true);
  if(e.target.closest('[data-ontology-retry]'))loadOntology(true);
});
$('#ontology-search').addEventListener('input',()=>{ontologyState.query=$('#ontology-search').value.trim();renderOntology();});
