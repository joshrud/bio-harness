/* Helpers that build the chat-first mock-ups. Each returns an HTML string from the page's own fixed text. */
(function(){var C=window.CH={};
C.pages=[
 ["01-classic","Chat with figure artifacts","The baseline: history and pinned on the left, figures arrive inside the reply."],
 ["02-activity-log","Activity log open","What the agent did and which datasets it read, in plain words."],
 ["03-artifact-open","Artifact opened beside chat","Click a figure to open it large next to the conversation."],
 ["04-sub-agents","Sub-agent threads","Parallel helpers each get their own thread you can open."],
 ["05-context","Context panel","See exactly which data, dictionary and style the assistant is using."],
 ["06-session-artifacts","Session artifacts","Every figure and table saved in this chat, in one shelf."],
 ["07-home","Home and history","Pinned chats, recent work and shortcuts before you start."],
 ["08-connect-data","Connect data in chat","Add a dataset by dropping a file or picking a source, no setup screen."],
 ["09-clarify","Clarifying question","The assistant asks before guessing, with one-tap answers."],
 ["10-restyle","Restyle without code","Journal presets, palettes and colour-blind checks on the figure."],
 ["11-versions","Figure versions","Earlier versions stay one click away inside the artifact."],
 ["12-table-artifact","Investigate a table","Filter, sort and download data without writing a query."],
 ["13-report","Report artifact","Several figures and the write-up as one document to export."],
 ["14-pinned-board","Pinned board","Pinned artifacts become a board that refreshes on new data."],
 ["15-slash","Shortcuts menu","Type / for actions like plot, download or connect."],
 ["16-audit","Audit trail","Full log for a study: every action, dataset and person, exportable."],
 ["17-share-review","Share and review","Send a chat to a colleague and comment on a figure."],
 ["18-phone","Phone","The same chat, history and artifacts on a phone."],
 ["19-dark","Dark theme, dense","Night mode for long sessions, more on screen."],
 ["20-upload-run","Upload and long run","Drop raw files, watch progress, keep chatting meanwhile."]];
C.sidebar=function(o){o=o||{};var h='<aside class="sb"><div class="brand"><i></i>bio-harness</div><div class="newc">New chat</div><div class="sbn"><b>Search chats</b><em>⌘K</em></div><div class="sbn"><b>Datasets</b><em>'+(o.nds||7)+'</em></div><div class="sbn"><b>Artifacts</b><em>'+(o.nart||42)+'</em></div>';
 h+='<div class="sbh">Pinned</div>'+(o.pinned||["IBD cohort, microbiome","BX-201 topline figures"]).map(function(p,i){return '<div class="sbn'+(o.active===p?' on':'')+'"><span class="pin"></span><b>'+p+'</b></div>';}).join("");
 h+='<div class="sbh">Recent</div>'+(o.recent||["Shannon diversity by diagnosis","KRAS variants for target review","Plate 42 ELISA, IC50","Flow donor 7 gating","Proteomics KO panel"]).map(function(p){var on=o.active===p;var s='<div class="sbn'+(on?' on':'')+'"><b>'+p+'</b></div>';if(on&&o.agents)s+=o.agents.map(function(a){return '<div class="ag '+a[1]+'">'+a[0]+'<em>'+(a[2]||"")+'</em></div>';}).join("");return s;}).join("");
 return h+'<div class="sbf"><i>JR</i><div>Josh<small>'+(o.org||"Translational sciences")+'</small></div></div></aside>';};
C.header=function(t,sub,btns){return '<header class="ch"><h1>'+t+(sub?'<small>'+sub+'</small>':'')+'</h1>'+(btns||[["Activity"],["Context"],["Share"]]).map(function(b){return '<span class="hb'+(b[1]?' on':'')+'">'+b[0]+(b[2]?'<span class="ct">'+b[2]+'</span>':'')+'</span>';}).join("")+'</header>';};
C.u=function(t){return '<div class="mu">'+t+'</div>';};
C.a=function(inner,steps){return '<div class="ma">'+(steps?'<span class="st">'+steps+' <u>View</u></span>':'')+inner+'</div>';};
C.art=function(o){var a=o.attrs||'';return '<div class="art"'+(o.style?' style="'+o.style+'"':'')+'><div class="arth"><span class="ic">'+(o.ic||"Fig")+'</span><b>'+o.title+(o.ver?'<small>'+o.ver+'</small>':'')+'</b><span class="sv">'+(o.saved===false?'':'✓ Saved to session')+'</span></div><div class="artb">'+(o.body||'<div class="fig" data-fig="'+o.fig+'" '+a+' data-w="'+(o.w||600)+'" data-h="'+(o.h||250)+'" style="height:'+(o.h||250)+'px"></div>')+'</div><div class="artf">'+(o.acts||["Open","Download PNG / PDF","Download data","Restyle","Pin"]).map(function(x,i){return '<span'+(i===0?' class="p"':'')+'>'+x+'</span>';}).join("")+'</div></div>';};
C.agents=function(list){return '<div class="agb">'+list.map(function(a){return '<div class="'+(a[1]||"")+'">'+a[0]+'<em>'+(a[2]||"")+'</em></div>';}).join("")+'</div>';};
C.composer=function(t,chips){return '<div class="cp"><div class="cpb"><div class="tx'+(t?'':' ph')+'">'+(t||"Ask about your data…")+'</div><div class="cpr">'+(chips||["+ Add data","Style: Nature","Datasets: 3"]).map(function(c){return '<span>'+c+'</span>';}).join("")+'<span class="go">↑</span></div></div></div>';};
C.main=function(head,msgs,comp){return '<main class="main">'+head+'<div class="thread"><div class="col">'+msgs+'</div></div>'+(comp===undefined?C.composer():comp)+'</main>';};
C.panel=function(tabs,on,body){return '<aside class="pn"><div class="pnh">'+tabs.map(function(t){return '<span'+(t===on?' class="on"':'')+'>'+t+'</span>';}).join("")+'<span class="x">✕</span></div><div class="pnb">'+body+'</div></aside>';};
C.log=function(rows){return rows.map(function(r){return '<div class="lg"><time>'+r[0]+'</time><b>'+r[1]+'</b><small>'+(r[2]||"")+'</small>'+(r[3]?'<div class="dt">▸ Technical details</div>':'')+(r[4]?'<div class="td">'+r[4]+'</div>':'')+'</div>';}).join("");};
C.ds=function(rows){return rows.map(function(r){return '<div class="dsr"><i style="background:'+(r[2]||'var(--acc)')+'"></i>'+r[0]+'<em>'+r[1]+'</em></div>';}).join("");};
C.pa=function(rows){return rows.map(function(r){return '<div class="pa"><div class="fig mini" data-fig="'+r[0]+'" '+(r[3]||'')+' data-w="144" data-h="104" data-ns="0" data-p="0"></div><div><b>'+r[1]+'</b><small>'+r[2]+'</small></div></div>';}).join("");};
C.app=function(cls,parts,style){return '<div class="app '+(cls||"")+'"'+(style?' style="'+style+'"':'')+'>'+parts.join("")+'</div>';};
C.render=function(id,html){var i=C.pages.findIndex(function(p){return p[0]===id;}),p=C.pages[i],n=C.pages.length,prev=C.pages[(i+n-1)%n],next=C.pages[(i+1)%n];
 document.body.innerHTML='<nav class="chnav"><a href="../chat.html">All chat mock-ups</a><b>'+(i+1)+' of '+n+' · '+p[1]+'</b><span>'+p[2]+'</span><a href="'+prev[0]+'.html" aria-label="Previous: '+prev[1]+'">← <i>'+prev[1]+'</i></a><a href="'+next[0]+'.html" aria-label="Next: '+next[1]+'"><i>'+next[1]+'</i> →</a></nav><div class="stg">'+html+'</div>';
 function fit(){var s=document.querySelector(".stg"),k=Math.min(1,document.documentElement.clientWidth/1280);s.style.zoom=k<1?k:"";}
 addEventListener("resize",fit);fit();BH.draw();
 document.addEventListener("keydown",function(e){if(e.key==="ArrowRight")location.href=next[0]+".html";if(e.key==="ArrowLeft")location.href=prev[0]+".html";});};
})();
