const $=s=>document.querySelector(s), $$=s=>Array.from(document.querySelectorAll(s))
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const icon=name=>`<i data-lucide="${name}"></i>`,icons=()=>lucide.createIcons()
const modes={
 Text:['type','Chat','Question answering','Translate','Code','Summarise'],
 Audio:['audio-lines','Text to speech','Speech to text'],
 Image:['image','Generate image','Inspect image'],
 Video:['video','Generate video','Narrated short','Summarise video']
}
const mediaTypes={'Speech to text':'.wav,.mp3,.m4a,.webm,.ogg,.flac','Inspect image':'.jpg,.jpeg,.png,.webp','Summarise video':'.mp4,.webm,.mov'}
const examples={
 Text:[['lightbulb','Explain a concept','Explain how a transformer uses attention with a simple real-world analogy.'],['code-xml','Write code','Write a Python function to traverse a matrix in spiral order. Include one test case.'],['languages','Translate text','Translate into Spanish and French: The sea is quiet before sunrise.']],
 Audio:[['mic','Intro narration','Welcome to PolyGen. Today we explore how artificial intelligence turns a few words into a moving scene.'],['radio','Podcast opening','This is Field Notes. Today we travel to the oldest forest in the world.'],['book-open','Short story','The last train rolled into the station. Only a red umbrella waited on the platform.']],
 Image:[['cat','Two friends','A cat and a dog in a park'],['rocket','Liftoff','A rocket flying in space'],['mountain','Alpine print','Layered mountains under an ember sun with birds']],
 Video:[['bird','Flight','A blue bird flying over the ocean'],['car','Night drive','A red car driving at night'],['square','Kinetic shapes','A purple square bouncing and rotating']]
}
let page='Studio',mode='Text',task='Chat',catalog={},selected=[],attachment=null,mediaURL='',turns=[],busy=false,timer,recorder,allHistory=[]
const pretty=m=>({'gemma3:1b':'Gemma 3 · 1B','llama3.2:1b':'Llama 3.2 · 1B','qwen3:4b':'Qwen 3 · 4B','af_heart':'Kokoro · Heart','af_bella':'Kokoro · Bella','am_michael':'Kokoro · Michael','am_fenrir':'Kokoro · Fenrir'}[m]||m)
function notify(msg){clearTimeout(timer);$('#toast').textContent=msg;timer=setTimeout(()=>$('#toast').textContent='',4100)}
function choices(t){
 return Object.entries(catalog).flatMap(([p,v])=>Object.entries(v.models).filter(([,tasks])=>tasks.includes(t)).map(([m])=>[p,m])).sort((a,b)=>Number(!['Studio','Ollama'].includes(a[0]))-Number(!['Studio','Ollama'].includes(b[0]))||Number(b[1]==='Quick English')-Number(a[1]==='Quick English')||Number(b[1]==='af_heart')-Number(a[1]==='af_heart'))
}
async function discover(refresh=false){
 try{
  const r=await fetch('/api/models'+(refresh?'?refresh=1':''))
  catalog=await r.json()
  const count=Object.values(catalog).filter(v=>Object.keys(v.models).length).length
  $('#online').textContent=count+' providers'
  $('.status').classList.toggle('on',count>0)
  $('#listing').innerHTML=Object.entries(catalog).sort((a,b)=>Object.keys(b[1].models).length-Object.keys(a[1].models).length).map(([p,v])=>`<div class="row"><b>${esc(p)}</b><span class="${v.status==='Ready'?'ready':'muted'}">${v.status==='Ready'?Object.keys(v.models).length+' models':esc(v.status)}</span></div>`).join('')
  renderPickers()
 }catch{notify('Cannot reach the local server. Run start.cmd.')}
}
function picker(id,ico,label,values,display=String){
 return `<label class="picker">${icon(ico)}<span>${esc(display(label))}</span>${icon('chevron-down')}<select aria-label="${id}" id="${id}">${values.map(v=>`<option value="${esc(v)}" ${v===label?'selected':''}>${esc(display(v))}</option>`).join('')}</select></label>`
}
function renderPickers(){
 const compare=page==='Compare',list=choices(task)
 let html=picker('Task','message-square',task,modes[mode].slice(1).filter(t=>!compare||choices(t).length>=3))+'<span class="divider"></span>'
 const providers=[...new Set(list.map(v=>v[0]))]
 for(let i=0;i<(compare?3:1);i++){
  let [p,m]=selected[i]||[]
  if(!list.some(([x,y])=>x===p&&y===m)&&!(p==='Auto'&&!compare))[p,m]=list[i]||list[0]||['Unavailable','No model']
  if(compare){
   const names=list.map(([a,b])=>a+' / '+b)
   html+=picker('Model'+i,'box',p+' / '+m,names,v=>v.startsWith('Ollama / ')?pretty(v.slice(9)):v)
  }else{
   html+=picker('Provider','layers',p,providers.length?[...providers,'Auto']:[],v=>v==='Auto'?'Auto · fastest local':v)
   if(p!=='Auto')html+=picker('Model','box',m,list.filter(([x])=>x===p).map(x=>x[1]),pretty)
  }
  selected[i]=[p,m]
 }
 $('#pickers').innerHTML=html
 $('#Task').parentElement.hidden=mode==='Audio'&&!compare
 $('#pickers .divider').hidden=mode==='Audio'&&!compare
 $('#Task').onchange=e=>{if(mediaTypes[e.target.value]||mediaTypes[task])$('#prompt').value='';changeTask(e.target.value)}
 if(compare)$$('#pickers select[id^=Model]').forEach((el,i)=>el.onchange=()=>{selected[i]=el.value.split(' / ');renderPickers()})
 else{
  $('#Provider').onchange=e=>{selected=[list.find(v=>v[0]===e.target.value)||['Auto','fastest']];renderPickers()}
  if($('#Model'))$('#Model').onchange=e=>{selected[0][1]=e.target.value;renderPickers()}
 }
 if(page!=='Compare')$('#run').innerHTML=(task==='Text to speech'?'Generate audio':task==='Speech to text'?'Transcribe':task.startsWith('Generate ')?task:'Generate')+icon('arrow-up-right')
 $('#run').disabled=busy||list.length<(compare?3:1)
 $('#hint').textContent=!list.length?'No compatible model connected. Check Providers or run setup.':
 task==='Narrated short'?'Local workflow · Type a short script or paste an article. Gemma condenses longer text, Kokoro narrates it and Motion Press renders an illustrated MP4.':
 task==='Text to speech'?(selected[0][1]==='Quick English'?'Fast synthetic voice. For more natural speech, select a Kokoro voice.':'Kokoro can take several minutes for long text. Select Quick English for faster playback.'):
 task.startsWith('Generate')&&selected[0][0]==='Studio'?'Local illustration · Name a subject, colour and setting. Try a blue bird flying, a boy waving or a bouncing red ball.'+(mode==='Video'?' 5 s · MP4':' PNG'):
 selected[0][0]==='Auto'?'Uses recent response times for this task, with a local default until timings are available.':
 task==='Inspect image'?'The local caption model may miss details. Colour swatches are measured from the uploaded pixels.':task==='Speech to text'?'Record up to two minutes of English. Stop, preview and press Transcribe.':task==='Summarise video'?'Uses three sampled frames and speech when available. Up to two minutes.':''
 if(task==='Speech to text')updateAudio()
 icons()
}
let capture=null
function updateAudio(){
 if(task!=='Speech to text'||!$('#rec'))return
 const active=!!capture
 $('#rec').disabled=busy||(active&&!recorder)
 $('#rec').classList.toggle('recording',active)
 $('#rec').innerHTML=active?icon('square')+(recorder?'Stop recording':'Waiting for permission'):icon('mic')+(attachment?'Record again':'Record audio')
 $('#cancelRec').hidden=!active
 $('#clock').hidden=!active
 $('.drop input').disabled=active||busy
 $('.drop').hidden=active
 $('#run').disabled=busy||active||!attachment||!choices(task).length
 $('#summary').disabled=$('#run').disabled
 if($('#remove'))$('#remove').disabled=busy||active
 icons()
}
function releaseMic(){
 const session=capture
 capture=null
 if(!session)return
 clearInterval(session.timer)
 if(recorder){
  recorder.onstop=null
  if(recorder.state==='recording')recorder.stop()
  recorder=null
 }
 session.stream?.getTracks().forEach(track=>track.stop())
 updateAudio()
}
window.addEventListener('pagehide',releaseMic)
function clearAttachment(){
 releaseMic()
 if(mediaURL)URL.revokeObjectURL(mediaURL)
 attachment=null;mediaURL='';$('#fileInfo').innerHTML=''
 if($('.drop input'))$('.drop input').value=''
 updateAudio()
}
function receive(file){
 if(!file||busy||capture)return
 if(file.size>47*1024*1024)return notify('Choose a file under 47 MB.')
 clearAttachment();attachment=file;mediaURL=URL.createObjectURL(file)
 const tag=mode==='Image'?'img':mode.toLowerCase()
 $('#fileInfo').innerHTML=`<div class="row"><span class="truncate">${esc(file.name)}</span><button id="remove">Remove</button></div><${tag} src="${mediaURL}" controls></${tag}>`
 $('#remove').onclick=clearAttachment
 updateAudio()
}
async function record(){
 if(busy)return
 if(recorder?.state==='recording'){
  recorder.stop()
  $('#rec').disabled=true
  return
 }
 if(capture)return
 if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder)return notify('Open this address in Chrome or Edge to record, or upload audio.')
 const session=capture={}
 $('#clock').textContent='00:00 / 02:00'
 document.querySelectorAll('audio,video').forEach(el=>el.pause())
 updateAudio()
 try{
  const stream=await navigator.mediaDevices.getUserMedia({audio:true})
  if(session!==capture){stream.getTracks().forEach(t=>t.stop());return}
  session.stream=stream
  const type=['audio/webm;codecs=opus','audio/ogg;codecs=opus','audio/mp4'].find(t=>MediaRecorder.isTypeSupported(t))
  const mic=recorder=new MediaRecorder(stream,type?{mimeType:type}:{})
  const chunks=[]
  mic.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)}
  mic.onerror=()=>{if(session===capture){releaseMic();notify('Recording failed. Try another microphone or upload audio.')}}
  mic.onstop=()=>{
   if(session!==capture)return
   releaseMic()
   if(!chunks.length)return notify('No audio captured. Try a longer recording.')
   const mime=chunks[0].type||mic.mimeType
   const ext=mime.includes('mp4')?'m4a':mime.includes('ogg')?'ogg':'webm'
   receive(new File(chunks,'recording.'+ext,{type:mime}))
   notify('Recording ready. Play it back or press Transcribe.')
  }
  mic.start()
  const start=performance.now()
  session.timer=setInterval(()=>{
   const secs=Math.floor((performance.now()-start)/1000)
   $('#clock').textContent=[Math.floor(secs/60),secs%60].map(v=>String(v).padStart(2,'0')).join(':')+' / 02:00'
   if(secs>=119&&mic.state==='recording')mic.stop()
  },200)
  updateAudio()
 }catch(error){
  if(session!==capture)return
  releaseMic()
  notify(error.name==='NotAllowedError'?'Allow microphone access in site settings, or open this address in Chrome or Edge.':'No microphone available. Check your input device or upload audio.')
 }
}

function changeTask(t){
 clearAttachment();task=t;selected=[]
 $('#summary').disabled=busy
 $('#voiceModes').hidden=mode!=='Audio'||page==='Compare'
 $$('#voiceModes button').forEach(button=>{
  button.setAttribute('aria-pressed',String(button.dataset.task===t))
  button.onclick=()=>{if(!busy&&task!==button.dataset.task){$('#prompt').value='';changeTask(button.dataset.task)}}
 })
 $('#summary').classList.toggle('active',t==='Summarise'||t==='Summarise video')
 $('#summary').hidden=false
 $('#prompt').placeholder=mediaTypes[t]?'Optional instructions…':t==='Summarise'?'Paste the text to summarise…':t==='Translate'?'Specify the target language and enter your text…':t==='Narrated short'?'Write a short scene or paste a story to condense and narrate…':t==='Text to speech'?'Write a script to narrate…':t.startsWith('Generate')?'Describe your subject, action and setting…':'What would you like to create?'
 $('#prompt').hidden=t==='Speech to text'
 $('#upload').hidden=!mediaTypes[t]
 $('#upload').innerHTML=''
 if(mediaTypes[t]){
  $('#upload').innerHTML=`<label class="drop">${icon('upload')} Choose or drop ${mode.toLowerCase()} <input hidden type=file accept="${mediaTypes[t]}"></label>`+(mode==='Audio'?'<div id=micBar><button id=rec class=primary>Record audio</button><span id=clock hidden></span><button id=cancelRec hidden>Cancel</button></div>':'')
  $('.drop input').onchange=e=>receive(e.target.files[0])
  $('.drop').ondragover=e=>{e.preventDefault();e.currentTarget.classList.add('over')}
  $('.drop').ondragleave=e=>e.currentTarget.classList.remove('over')
  $('.drop').ondrop=e=>{e.preventDefault();e.currentTarget.classList.remove('over');receive(e.dataTransfer.files[0])}
  if($('#rec')){$('#rec').onclick=record;$('#cancelRec').onclick=releaseMic}
 }
 $('#samples').hidden=!!mediaTypes[t]||t==='Summarise'||!!$('#results').children.length
 $('#samples').innerHTML='<div class="label">Try a prompt</div><div class="grid">'+examples[mode].map(([ico,title])=>`<button class="example">${icon(ico)}${title}${icon('arrow-up-right')}</button>`).join('')+'</div>'
 $$('.example').forEach((b,i)=>b.onclick=()=>{if(mode==='Text')changeTask(['Question answering','Code','Translate'][i]);$('#prompt').value=examples[mode][i][2];$('#prompt').focus()})
 renderPickers()
}
function setMode(m,t=modes[m][1]){
 mode=m
 $('#modes').innerHTML=Object.entries(modes).map(([name,[i]])=>`<button class="${m===name?'active':''}" ${page==='Compare'&&!modes[name].slice(1).some(t=>choices(t).length>=3)?'disabled title="Three compatible models required"':''}>${icon(i)}${name}</button>`).join('')
 $$('#modes button').forEach(b=>b.onclick=()=>{if(!busy){$('#prompt').value='';setMode(b.textContent)}})
 changeTask(t)
}
function reset(){
 turns=[];$('#results').innerHTML='';$('#prompt').value='';setMode('Text')
}
function navigate(dest){
 if(busy)return notify('Wait for the current generation to finish.')
 page=dest;document.title='PolyGen — '+page
 $$('nav button').forEach(el=>el.classList.toggle('active',el.dataset.page===page))
 const [name,desc,num]={Studio:['Model <em>Studio</em>','One workspace for text, audio, image and video.','01'],Compare:['<em>Compare</em>','One prompt, three models. Compare side by side.','02'],History:['Run <em>History</em>','Revisit your recent work on this device.','03']}[page]
 $('#headline').innerHTML=name+'<span>.</span>';$('#subtitle').textContent=desc;$('#kicker').textContent='Workspace / '+num
 $('#archive').hidden=page!=='History';$('#workspace').hidden=page==='History'
 $('#run').innerHTML=(page==='Compare'?'Compare':'Generate')+icon('arrow-up-right')
 reset();if(page==='History')historyPage()
}
function useText(text,m,t){
 if(busy)return
 navigate('Studio');setMode(m,t);$('#prompt').value=text;$('#prompt').focus()
}
function display(el,r){
 if(r.error){el.textContent=r.error;return}
 let media=''
 if(r.media){
  const tag=r.media.endsWith('mp4')?'video':/mp3|wav/.test(r.media)?'audio':'img'
  media=tag==='img'?`<img src="${esc(r.media)}" alt="${esc(r.prompt)}">`:`<${tag} src="${esc(r.media)}" controls playsinline></${tag}>`
 }
 const markup=DOMPurify.sanitize(marked.parse(r.text),{ALLOWED_TAGS:['p','h1','h2','h3','h4','h5','pre','code','strong','em','ul','ol','li','blockquote','br','table','tr','td','th','thead','tbody','hr','del'],ALLOWED_ATTR:[]})
 el.innerHTML=`<div class="row"><b>${esc(pretty(r.model))}</b><span class="tag">${r.auto?'Auto / ':''}${esc(r.provider)}</span></div>
 <div class="meta">${(r.ms/1000).toFixed(2)} s · ${r.units} ${r.unit} · ${r.cost==null?'Price unknown':'$'+Number(r.cost).toFixed(r.cost>0?4:2)} · ${r.words}${r.target?' / '+r.target:''} words</div>
 ${r.fallback.length?'<p>Fallback after '+esc(r.fallback.join(', '))+'</p>':''}
 ${media}${r.task==='Text to speech'?'<details><summary>Show narration text</summary><div class="content">'+markup+'</div></details>':'<div class="content">'+markup+'</div>'}
 ${r.notes?'<details><summary>Frame notes & transcript</summary>'+esc(r.notes)+'</details>':''}
 <div class="actions"><button data-action="copy">${icon('copy')}Copy</button>
 <button data-action="sum">${icon('align-left')}Summarise</button>
 <button data-action="speak">${icon('volume-2')}Narrate</button>
 <button data-action="movie">Make short</button>
 ${r.task==='Generate image'?'<button data-action="animate">Animate</button>':''}
 ${r.media?'<a download href="'+esc(r.media)+'">Download</a>':''}</div>`
 if(r.task==='Inspect image'&&r.text.includes('Dominant colours:')){
  const strip=document.createElement('div');strip.className='strip'
  for(const value of r.text.split('Dominant colours:').pop().match(/#[0-9a-f]{6}/ig)||[]){
   const block=document.createElement('button')
   block.style.backgroundColor=value;block.title='Copy '+value;block.setAttribute('aria-label',block.title)
   block.onclick=async()=>{await navigator.clipboard.writeText(value);notify(value+' copied')}
   strip.append(block)
  }
  el.querySelector('.content').append(strip)
 }
 el.querySelector('[data-action=movie]').onclick=()=>{if(busy)return;useText(r.text.slice(0,5000),'Video','Narrated short');generate()}
 el.querySelector('[data-action=copy]').onclick=async()=>{try{await navigator.clipboard.writeText(r.text);notify('Copied')}catch{notify('Select the result and press Ctrl+C.')}}
 el.querySelector('[data-action=sum]').onclick=()=>{if(busy)return;useText(r.notes||r.text,'Text','Summarise');generate()}
 if(r.task==='Text to speech')el.querySelector('[data-action=speak]').remove()
 else el.querySelector('[data-action=speak]').onclick=()=>{if(busy)return;useText(r.text,'Audio','Text to speech');generate()}
 if(el.querySelector('[data-action=animate]'))el.querySelector('[data-action=animate]').onclick=()=>{if(busy)return;useText(r.prompt,'Video','Generate video');generate()}
 icons()
}
async function generate(summariseInput=false){
 if(busy)return
 const prompt=task==='Speech to text'?'':$('#prompt').value.trim()
 if(mediaTypes[task]&&!attachment)return notify('Select a file first.')
 if($('#run').disabled)return notify('Select a connected model in Providers.')
 if(!mediaTypes[task]&&!prompt)return $('#prompt').focus()
 if(recorder?.state==='recording')return notify('Stop recording before generating.')
 const words=task==='Text to speech'&&!summariseInput?100:Number($('#words').value)
 if(!Number.isInteger(words)||words<25||words>500)return notify('Enter a word count from 25 to 500.')
 const compare=page==='Compare',picks=selected.slice(0,compare?3:1)
 if(compare&&new Set(picks.map(x=>x.join('/'))).size<3)return notify('Select three different models.')
 busy=true;$('#samples').hidden=true
 $$('#workspace button,#workspace select,#workspace textarea').forEach(b=>b.disabled=true)
 const group=document.createElement('div')
 group.className='grid'
 const title=document.createElement('div')
 title.className='label truncate';title.textContent=task+' / '+(prompt||attachment?.name)
 $('#results').prepend(title,group)
 const started=Date.now()
 setTimeout(()=>{if(busy)group.scrollIntoView({block:'nearest',behavior:'smooth'})},80)
 const results=await Promise.all(picks.map(async([provider,model])=>{
  const el=document.createElement('article');el.className='card';group.append(el)
  el.innerHTML=`<div class="loading"><img src="/static/mark.svg" alt="">${esc(pretty(model))} · <span>Starting…</span></div>`
  const elapsed=el.querySelector('.loading span')
  const clock=setInterval(()=>{elapsed.textContent=Math.round((Date.now()-started)/1000)+' s'},1000)
  const form=new FormData()
  for(let [k,v] of Object.entries({provider,model,task,prompt,words,stream:true,summariseInput:summariseInput===true,context:compare?'':turns.slice(-5).join('\n'),fallback:!compare&&$('#fallback').checked}))form.append(k,v)
  if(attachment)form.append('file',attachment)
  try{
   const response=await fetch('/api/run',{method:'POST',headers:{'X-PolyGen':'studio'},body:form})
   let data
   if(response.headers.get('Content-Type')?.startsWith('application/x-ndjson')){
    const reader=response.body.pipeThrough(new TextDecoderStream()).getReader()
    let pending=''
    const draft=document.createElement('div')
    draft.className='draft';el.append(draft)
    while(true){
     const {done,value}=await reader.read()
     if(done)break
     const lines=(pending+value).split('\n');pending=lines.pop()
     for(const line of lines){
      if(!line)continue
      const item=JSON.parse(line)
      if(item.result)data=item.result
      else if(Number.isInteger(item.part)){
       draft.innerHTML='<div class="row"><b>Rendering speech</b><span>Section '+item.part+' of '+item.total+'</span></div><progress aria-label="Narration progress" max="'+Number(item.total)+'" value="'+item.part+'"></progress>'
      }
      else if(item.delta===null)draft.textContent=''
      else draft.textContent+=item.delta
     }
    }
    if(!data)throw Error('No response')
   }else data=await response.json()
   display(el,data)
   if(!compare&&task.startsWith('Generate ')){
    title.scrollIntoView({block:'start',behavior:'smooth'})
    const preview=el.querySelector('video,img')
    if(preview)preview.onerror=()=>notify('Preview unavailable. Try Download or reopen this result in History.')
   }
   if(task==='Text to speech'&&data.media&&!compare){
    el.querySelector('audio')?.scrollIntoView({block:'nearest',behavior:'smooth'})
    notify('Narration ready. Press play to listen.')
   }
   if(!data.error&&task==='Chat'&&!compare)turns.push('User: '+prompt+'\nAssistant: '+data.text)
   return data.error?null:{el,data}
  }catch{el.textContent='Connection lost. Reopen start.cmd in the PolyGen folder, refresh this page and check History before retrying.';return null}
  finally{clearInterval(clock)}
 }))
 if(compare&&results.filter(Boolean).length>1){
  let best=results.filter(Boolean).sort((a,b)=>a.data.ms-b.data.ms)[0]
  best.el.querySelector('.tag').textContent='Fastest · '+best.data.provider
  best.el.querySelector('.tag').classList.add('ready')
 }
 busy=false
 $$('#workspace button,#workspace select,#workspace textarea').forEach(b=>b.disabled=false)
 if(compare)$$('#modes button').forEach(b=>b.disabled=!modes[b.textContent].slice(1).some(t=>choices(t).length>=3))
 if(summariseInput===true&&task!=='Summarise video'&&results[0]?.data){
  useText(results[0].data.text,'Text','Summarise');return generate()
 }
 if(results.some(Boolean)&&task==='Chat'&&!compare)$('#prompt').value=''
 title.scrollIntoView({behavior:'smooth',block:'nearest'})
 if(group.getBoundingClientRect().top>window.innerHeight*.65)title.scrollIntoView({behavior:'smooth',block:'start'})
}
async function historyPage(){
 let root=$('#archive')
 root.innerHTML='<input type="search" placeholder="Search prompts, results or models…" aria-label="Search history"><div id="entries"></div>'
 try{allHistory=await (await fetch('/api/history')).json()}catch{return notify('History unavailable')}
 if(page!=='History')return
 const filter=()=>{
  const q=$('#archive input').value.toLowerCase()
  const matches=allHistory.filter(r=>(r.task+' '+r.model+' '+r.prompt+' '+r.text).toLowerCase().includes(q))
  $('#entries').innerHTML=matches.map(r=>`<button class="history"><span class="tag">${esc(r.task)}</span><span class="truncate">${esc(r.prompt)}</span><span class="meta">${esc(pretty(r.model))} · ${new Date(r.time*1000).toLocaleString()}</span>${icon('arrow-up-right')}</button>`).join('')||'<p>No runs to show yet.</p>'
  $$('.history').forEach((b,i)=>b.onclick=()=>{
   let r=matches[i]
   navigate('Studio');setMode(Object.keys(modes).find(m=>modes[m].includes(r.task)),r.task)
   $('#prompt').value=r.prompt; if(r.target)$('#words').value=r.target
   selected=[[r.provider,r.model]];renderPickers()
   $('#samples').hidden=true;$('#results').innerHTML='<article class="card"></article>'
   display($('.card'),r);$('.card').scrollIntoView({block:'nearest'})
  })
  icons()
 }
 $('#archive input').oninput=filter;filter()
}
$$('nav button').forEach(b=>b.onclick=()=>navigate(b.dataset.page))
$('#reset').onclick=reset
$('#providers').onclick=()=>$('#panel').showModal()
$('#close').onclick=()=>$('#panel').close()
$('#refresh').onclick=async()=>{if(busy)return;await discover(true);notify('Providers refreshed')}
$('#summary').onclick=()=>{if(task==='Summarise'&&$('#prompt').value.trim())return generate();if(mediaTypes[task]){generate(true);return}if(task==='Summarise')setMode('Text');else{setMode('Text','Summarise');if($('#prompt').value.trim())generate()}}
$('#prompt').onkeydown=e=>{if((e.ctrlKey||e.metaKey)&&e.key==='Enter'){e.preventDefault();generate()}}
$('#run').onclick=()=>generate()
setMode('Text');discover()

